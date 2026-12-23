from __future__ import annotations

import hashlib
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, List, Literal, Optional
from uuid import UUID

from mcp.server.mcpserver import Context, MCPServer
from mcp_types import CallToolResult
from pydantic import Field

from app.mcp import analytics, idempotency
from app.mcp.auth.scopes import FINANCE_READ, FINANCE_WRITE
from app.mcp.categories import label as category_label
from app.mcp.errors import ValidationError
from app.mcp.queries import obligation_reviews as review_queries
from app.mcp.queries import plan as plan_queries
from app.mcp.queries import setup as setup_queries
from app.mcp.queries.recurring import recurring_expenses
from app.mcp.runtime import McpRuntime
from app.mcp.schemas import (
    LinkedPaymentsOut,
    ObligationReviewAppliedOut,
    ObligationReviewOut,
    ObligationTermsOut,
    RecurringCreatedOut,
    RecurringOut,
    ReviewMonthEffectOut,
)
from app.mcp.serializers import money, recurring_out
from app.mcp.tools.common import (
    NO_MONEY_MOVEMENT,
    READ_ONLY_DISCLAIMER,
    month_shortfall,
    read_only_annotations,
    tool_meta,
    write_annotations,
)
from app.mcp.tools.inputs import CATEGORY_HELP, ExpenseCategory, IdempotencyKey
from app.mcp.tools.inputs import money as money_input
from app.mcp.writes import obligation_reviews as review_writes
from app.mcp.writes import recurring as writes
from app.mcp.writes.transactions import clean_merchant, require_currency
from app.services.monthly_obligations import CHATGPT_ORIGIN
from app.services.scheduled_expense_service import create_scheduled_expense

DESCRIPTION = (
    "List recurring and upcoming expenses the user has confirmed in MITA: repeating "
    "expenses they scheduled (with the repeat rule and next due date), one-time "
    "expenses scheduled for the next 60 days, and transactions from the last 180 days "
    "that the user marked as recurring, grouped by merchant or category. Each saved "
    "payment has its obligation_ref and this month's due dates with what is paid on "
    "them (only expenses recorded with its obligation_ref pay it). MITA does not "
    "detect subscriptions automatically, so nothing here is guessed from merchant "
    "names. " + READ_ONLY_DISCLAIMER
)

ADD_DESCRIPTION = (
    "Save a repeating obligation the user tells you about in this conversation, "
    "e.g. 'My rent is <amount> every month on the first' or 'Gym <amount> every "
    "Monday' (example phrasings: never save an obligation, an amount or a day the "
    "user did not state). MITA stores it in the "
    "user's account (shown in get_recurring_expenses and used in budget previews) "
    "with the next due date computed from what the user said: day_of_month for "
    "monthly, weekday for weekly, or first_date when the user gives the next due "
    "date. If the user did not say when it is due, ask — MITA never guesses a due "
    "date. Keep the name exactly as the user said it. This only records the "
    "obligation; " + NO_MONEY_MOVEMENT
)

RecurringAmount = money_input(
    "Amount due each time, in the user's MITA currency, as stated.",
    maximum=writes.MAX_SCHEDULED_AMOUNT,
)


REVIEW_TTL = timedelta(minutes=30)

REVIEW_DESCRIPTION = (
    "Show what correcting ONE saved regular payment would do, before anything "
    "changes — when the user says a saved payment is not theirs ('I don't pay "
    "rent'), is wrong, changed or stopped from a date, is still current, or "
    "asks to undo such a correction; also to answer a setup conflict "
    "(get_setup_status.state.conflicts). Read-only: nothing is saved. action: "
    "confirm (still current); correct (wrong from the start — amount, name or "
    "a monthly day); change_from (from effective_from the new amount, name or "
    "day apply; earlier dates keep the old terms); not_mine (never the user's: "
    "it stops counting in new budgets — past expenses are never deleted and "
    "saying so is never a payment); stop_from (the user stopped paying from "
    "effective_from); undo (reverse the latest correction). Use the exact "
    "obligation_ref from get_recurring_expenses: two payments can share a name, "
    "so ask which one when they do. Show the user before/after, this month's "
    "dates and amounts and what the saved plan still holds, ask the question it "
    "returns, and only after a clear yes call apply_recurring_expense_review "
    "with review_token. Never call it 'overdue debt': MITA only knows what the "
    "user saved. " + READ_ONLY_DISCLAIMER
)

APPLY_DESCRIPTION = (
    "Apply a correction of a saved payment that the user confirmed after "
    "review_recurring_expense showed it: pass its review_token unchanged and "
    "an idempotency_key. It applies exactly what was shown, once, and refuses "
    "if the payment changed since (review again). It never deletes a payment, "
    "an expense or a link, and never frees money by itself: when this month's "
    "saved plan set money aside for the payment, that stays held until the "
    "user saves a corrected plan (offer preview_monthly_budget, then "
    "save_monthly_budget after their yes). The user can undo it "
    "(review_recurring_expense with action 'undo'). " + NO_MONEY_MOVEMENT
)

SAVED_IN = {"app": "mita_app", "chatgpt": "chatgpt"}


def terms_out(terms: review_queries.Terms) -> ObligationTermsOut:
    return ObligationTermsOut(
        name=terms.name,
        category=terms.category,
        category_label=category_label(terms.category),
        amount=money(terms.amount),
        recurrence=terms.recurrence,
        first_date=terms.first_date,
        day_of_month=terms.day_of_month,
        ends_on=terms.ends_on,
        active=terms.status == "pending",
    )


def month_effect(
    session, user_ctx, obligation_id: UUID, plan: review_writes.ReviewPlan
) -> ReviewMonthEffectOut:
    """This month before and after the change, and what the saved plan holds
    on the payment's own line (the money a review never frees by itself)."""
    y, m = user_ctx.today.year, user_ctx.today.month
    before = plan.before.dates_in(y, m)
    after = plan.after.dates_in(y, m)
    succ = plan.successor.dates_in(y, m) if plan.successor else []
    amount_before = plan.before.amount * len(before)
    amount_after = plan.after.amount * len(after) + (
        plan.successor.amount * len(succ) if plan.successor else Decimal("0.00")
    )
    view = plan_queries.month_plan(session, user_ctx, y, m)
    holds = None
    if view.generated and view.keyed:
        found = view.base_by_line().get(review_queries.bill_line(obligation_id))
        holds = found if found is not None and found > 0 else None
    kept = holds is not None and not after and plan.action in ("not_mine", "stop_from")
    return ReviewMonthEffectOut(
        month=f"{y:04d}-{m:02d}",
        due_dates_before=before,
        due_dates_after=sorted(after + succ),
        amount_before=money(amount_before),
        amount_after=money(amount_after),
        saved_plan_holds=money(holds) if holds is not None else None,
        kept_until_corrected_plan=kept,
    )


def review_question(plan: review_writes.ReviewPlan, currency: str) -> str:
    b = plan.before
    label = b.name or category_label(b.category)
    what = f"the saved payment '{label}' of {money(b.amount)} {currency}"
    if plan.action == "confirm":
        return f"MITA has {what}. Is it still current?"
    if plan.action == "not_mine":
        return (
            f"Remove {what} as not yours? New budgets will leave it out; past "
            "expenses stay as they are."
        )
    if plan.action == "stop_from":
        return (
            f"Stop {what} from {plan.effective_from.isoformat()}? Nothing will be "
            "due from that date."
        )
    if plan.action == "correct":
        a = plan.after
        return (
            f"Correct {what} to {money(a.amount)} {currency}"
            + (f", named '{a.name}'" if a.name != b.name else "")
            + (
                f", due on day {a.day_of_month}"
                if a.day_of_month != b.day_of_month
                else ""
            )
            + " — as if it had always been so?"
        )
    if plan.action == "change_from":
        n = plan.successor
        return (
            f"From {plan.effective_from.isoformat()}, change {what} to "
            f"{money(n.amount)} {currency}"
            + (f" on day {n.day_of_month}" if n.day_of_month else "")
            + f", first due {n.first_date.isoformat()}? Earlier dates keep the old terms."
        )
    return f"Undo the last correction of {what}?"


def review_notes(
    plan, effect: ReviewMonthEffectOut, count: int, currency: str
) -> List[str]:
    notes = [
        "Nothing has changed yet: apply_recurring_expense_review applies it after "
        "the user's yes, and it can be undone."
    ]
    if effect.saved_plan_holds is not None and effect.kept_until_corrected_plan:
        notes.append(
            f"This month's saved plan sets aside {effect.saved_plan_holds} {currency} "
            "for it. That stays held — not free to spend — until the user saves a "
            "corrected plan (preview_monthly_budget shows the difference)."
        )
    if count and plan.action == "not_mine":
        notes.append(
            f"{count} expense(s) are linked to this payment. They stay recorded and "
            "linked; if they did not pay it, unlink them with update_transaction "
            '(obligation_ref "").'
        )
    if plan.action in ("not_mine", "stop_from", "change_from", "correct"):
        notes.append(
            "Past months keep their saved plans; nothing recorded is deleted, and "
            "a denial is never a payment."
        )
    return notes


def register(server: MCPServer, runtime: McpRuntime) -> None:
    @server.tool(
        name="get_recurring_expenses",
        title="Get recurring expenses",
        description=DESCRIPTION,
        annotations=read_only_annotations("Get recurring expenses"),
        meta=tool_meta(
            FINANCE_READ,
            "Reading your recurring expenses…",
            "Read your recurring expenses",
        ),
    )
    async def get_recurring_expenses(
        ctx: Context,
    ) -> Annotated[CallToolResult, RecurringOut]:
        return await runtime.execute(
            "get_recurring_expenses",
            FINANCE_READ,
            lambda session, user_ctx: recurring_out(
                user_ctx, recurring_expenses(session, user_ctx), runtime.data_keys
            ),
            ctx=ctx,
            intent="upcoming_expenses",
        )

    @server.tool(
        name="add_recurring_expense",
        title="Save a recurring expense in MITA",
        description=ADD_DESCRIPTION,
        annotations=write_annotations(
            "Save a recurring expense in MITA", destructive=False, idempotent=True
        ),
        meta=tool_meta(
            FINANCE_WRITE,
            "Saving the recurring expense…",
            "Saved the recurring expense",
        ),
    )
    async def add_recurring_expense(
        ctx: Context,
        name: Annotated[
            str,
            Field(
                min_length=1,
                max_length=200,
                description="What it is, exactly as the user named it, e.g. 'Rent' or 'Maple Apartments'.",
            ),
        ],
        amount: RecurringAmount,
        category: Annotated[ExpenseCategory, Field(description=CATEGORY_HELP)],
        recurrence: Annotated[
            Literal["monthly", "weekly"], Field(description="How often it repeats.")
        ],
        idempotency_key: IdempotencyKey,
        day_of_month: Annotated[
            Optional[int],
            Field(
                ge=1,
                le=31,
                description="For monthly: the day it is due (1-31). In shorter months MITA uses the last day.",
            ),
        ] = None,
        weekday: Annotated[
            Optional[Literal[writes.WEEKDAYS]],  # type: ignore[valid-type]
            Field(description="For weekly: the day of the week it is due."),
        ] = None,
        first_date: Annotated[
            Optional[date],
            Field(
                description="The next due date (YYYY-MM-DD) when the user gives one."
            ),
        ] = None,
    ) -> Annotated[CallToolResult, RecurringCreatedOut]:
        async def body(session, user_ctx, call):
            require_currency(user_ctx, setup_queries.currency_set(user_ctx))
            label = clean_merchant(name)
            if not label:
                raise ValidationError("name must not be empty.")
            due = writes.next_due_date(
                user_ctx,
                recurrence,
                day_of_month=day_of_month,
                weekday=weekday,
                first_date=first_date,
            )
            requested_day = writes.requested_day_of_month(
                recurrence, day_of_month=day_of_month, first_date=first_date
            )
            request = [label, str(amount), category, recurrence, str(due.day)]
            if requested_day is not None and requested_day != due.day.day:
                # "the 31st" and "the 30th" share November's date but are not
                # the same request: a reused key asking for the other day is
                # refused, never replayed (unchanged digest otherwise).
                request.append(f"day:{requested_day}")
            claim = await session.run_sync(
                lambda s: idempotency.claim(
                    s,
                    user_id=user_ctx.user_id,
                    operation="add_recurring_expense",
                    session_digest=call.session_digest,
                    key=idempotency_key,
                    request=request,
                    now=call.now,
                )
            )
            notes = []
            if claim.is_replay:
                analytics.mark_replayed()
                status = "already_created"
                notes.append(
                    "This recurring expense was already saved by an earlier identical "
                    "request; nothing new was written."
                )
            else:
                similar = await session.run_sync(
                    lambda s: writes.similar_pending(
                        s, user_ctx, category, amount, recurrence
                    )
                )
                expense = await create_scheduled_expense(
                    session,
                    user_id=user_ctx.user_id,
                    category=category,
                    amount=amount,
                    scheduled_date=due.day,
                    merchant=label,
                    recurrence=recurrence,
                    # The day asked for, apart from the clamped date: "the
                    # 31st" is due on the 30th in November and on the 31st in
                    # December (PR #288 review P2, migration 0045).
                    day_of_month=requested_day,
                    # An obligation to remind of, paid only when the user
                    # links an expense — never turned into an expense by the
                    # daily processor (PR #288 review P1).
                    origin=CHATGPT_ORIGIN,
                )
                await session.run_sync(
                    lambda s: review_writes.record_stated(
                        s, user_ctx, expense, call.now
                    )
                )
                claim.complete([expense.id])
                await session.commit()
                status = "created"
                analytics.emit("recurring_expense_created", recurrence=recurrence)
                if similar:
                    notes.append(
                        f"MITA already had {len(similar)} other {recurrence} "
                        f"{category} expense(s) of the same amount; both are kept. "
                        "If this is a duplicate, tell the user."
                    )
            if due.clamped_from is not None:
                notes.append(
                    f"{due.day:%B} has no day {due.clamped_from}; the next due date "
                    f"is the last day of the month."
                )
            if (
                recurrence == "monthly"
                and first_date is None
                and (due.day.year, due.day.month)
                != (user_ctx.today.year, user_ctx.today.month)
            ):
                # MB-1: a payment is held from its first due date, never before.
                notes.append(
                    f"Its day this month has passed: MITA counts it from its first "
                    f"due date, {due.day.isoformat()}, and holds nothing of it this "
                    "month."
                )
            return RecurringCreatedOut(
                status=status,
                name=label,
                category=category,
                category_label=category_label(category),
                amount=money(amount),
                currency=user_ctx.currency,
                recurrence=recurrence,
                next_due_date=due.day,
                income_shortfall=await session.run_sync(
                    lambda s: month_shortfall(s, user_ctx)
                ),
                notes=notes,
            )

        return await runtime.execute_write(
            "add_recurring_expense",
            FINANCE_WRITE,
            body,
            ctx=ctx,
            intent="create_recurring",
        )

    @server.tool(
        name="review_recurring_expense",
        title="Review a saved regular payment",
        description=REVIEW_DESCRIPTION,
        annotations=read_only_annotations("Review a saved regular payment"),
        meta=tool_meta(
            FINANCE_READ,
            "Checking the saved payment…",
            "Checked the saved payment",
        ),
    )
    async def review_recurring_expense(
        ctx: Context,
        obligation_ref: Annotated[
            str,
            Field(
                min_length=4,
                max_length=200,
                description="The payment's exact obligation_ref (get_recurring_expenses).",
            ),
        ],
        action: Annotated[
            Literal[
                "confirm", "correct", "change_from", "not_mine", "stop_from", "undo"
            ],
            Field(description="What the user said: see the tool description."),
        ],
        amount: Annotated[
            Optional[Decimal],
            Field(
                gt=0,
                le=100000,
                max_digits=12,
                decimal_places=2,
                description="correct / change_from: the amount the user stated.",
            ),
        ] = None,
        name: Annotated[
            Optional[str],
            Field(
                min_length=1,
                max_length=200,
                description="correct / change_from: the name the user stated.",
            ),
        ] = None,
        day_of_month: Annotated[
            Optional[int],
            Field(
                ge=1,
                le=31,
                description="correct / change_from, monthly only: the day the user stated.",
            ),
        ] = None,
        effective_from: Annotated[
            Optional[date],
            Field(
                description=(
                    "change_from / stop_from: the date the change starts, as the user "
                    "said it (YYYY-MM-DD). Default: today."
                )
            ),
        ] = None,
    ) -> Annotated[CallToolResult, ObligationReviewOut]:
        def body(session, user_ctx):
            row = review_queries.owned_any(
                session,
                user_ctx,
                runtime.data_keys.obligation_id(user_ctx.user_id, obligation_ref),
            )
            if row is None:
                raise ValidationError(review_writes.NOT_FOUND)
            plan = review_writes.plan_review(
                session,
                user_ctx,
                row,
                action,
                amount=amount,
                name=name,
                day_of_month=day_of_month,
                effective_from=effective_from,
            )
            effect = month_effect(session, user_ctx, row.id, plan)
            count, total, _dates = review_queries.linked_payments(
                session, user_ctx.user_id, row.id
            )
            reliability = review_queries.reliability_by_obligation(
                session, user_ctx.user_id, [row.id]
            ).get(row.id, review_queries.UNCONFIRMED)
            now = runtime.clock()
            expires = now + REVIEW_TTL
            token = runtime.data_keys.review_token(
                user_ctx.user_id,
                {
                    "o": str(row.id),
                    "v": plan.version,
                    "a": action,
                    "amount": str(amount) if amount is not None else None,
                    "name": name,
                    "day": day_of_month,
                    "from": (
                        plan.effective_from.isoformat() if plan.effective_from else None
                    ),
                    "undo": str(plan.undo_review_id) if plan.undo_review_id else None,
                    "exp": int(expires.timestamp()),
                },
            )
            return ObligationReviewOut(
                status="review",
                action=action,
                obligation_ref=obligation_ref,
                currency=user_ctx.currency,
                reliability=reliability,
                before=terms_out(plan.before),
                after=terms_out(plan.after),
                successor=terms_out(plan.successor) if plan.successor else None,
                effective_from=plan.effective_from,
                this_month=effect,
                linked_payments=LinkedPaymentsOut(count=count, total=money(total)),
                question=review_question(plan, user_ctx.currency),
                review_token=token,
                expires_at=expires,
                notes=review_notes(plan, effect, count, user_ctx.currency),
            )

        return await runtime.execute(
            "review_recurring_expense",
            FINANCE_READ,
            body,
            ctx=ctx,
            intent="review_recurring",
        )

    @server.tool(
        name="apply_recurring_expense_review",
        title="Apply a reviewed payment correction",
        description=APPLY_DESCRIPTION,
        annotations=write_annotations(
            "Apply a reviewed payment correction", destructive=True, idempotent=True
        ),
        meta=tool_meta(
            FINANCE_WRITE,
            "Updating the saved payment…",
            "Updated the saved payment",
        ),
    )
    async def apply_recurring_expense_review(
        ctx: Context,
        review_token: Annotated[
            str,
            Field(
                min_length=10,
                max_length=4000,
                description="The review_token from review_recurring_expense, unchanged.",
            ),
        ],
        idempotency_key: IdempotencyKey,
    ) -> Annotated[CallToolResult, ObligationReviewAppliedOut]:
        async def body(session, user_ctx, call):
            claims = runtime.data_keys.open_review_token(user_ctx.user_id, review_token)
            if claims is None:
                raise ValidationError(
                    "This review_token is not valid for this user. Review the "
                    "payment again with review_recurring_expense."
                )
            if int(claims.get("exp", 0)) < int(call.now.timestamp()):
                raise ValidationError(
                    "This review expired. Review the payment again with "
                    "review_recurring_expense and ask the user once more."
                )
            obligation_id = UUID(str(claims["o"]))
            token_digest = hashlib.sha256(review_token.encode("utf-8")).hexdigest()

            def write(s):
                claim = idempotency.claim(
                    s,
                    user_id=user_ctx.user_id,
                    operation="apply_recurring_expense_review",
                    session_digest=call.session_digest,
                    key=idempotency_key,
                    request=[token_digest],
                    now=call.now,
                )
                if claim.is_replay:
                    analytics.mark_replayed()
                    row = review_queries.owned_any(s, user_ctx, obligation_id)
                    if row is None:
                        raise ValidationError(review_writes.NOT_FOUND)
                    replay_plan = review_writes.ReviewPlan(
                        claims["a"],
                        row.id,
                        review_queries.row_version(row),
                        review_queries.terms_of(row),
                        review_queries.terms_of(row),
                    )
                    successor = (
                        UUID(str(claim.replay_ids[0])) if claim.replay_ids else None
                    )
                    return "already_applied", row, replay_plan, successor
                row = review_writes.lock_and_check(
                    s, user_ctx, obligation_id, str(claims["v"])
                )
                plan = review_writes.plan_review(
                    s,
                    user_ctx,
                    row,
                    str(claims["a"]),
                    amount=(
                        Decimal(str(claims["amount"]))
                        if claims.get("amount") is not None
                        else None
                    ),
                    name=claims.get("name"),
                    day_of_month=claims.get("day"),
                    effective_from=(
                        date.fromisoformat(claims["from"])
                        if claims.get("from")
                        else None
                    ),
                )
                if (claims.get("undo") or None) != (
                    str(plan.undo_review_id) if plan.undo_review_id else None
                ):
                    raise ValidationError(review_writes.CHANGED)
                applied = review_writes.apply(s, user_ctx, row, plan, call.now)
                claim.complete([applied.successor_id] if applied.successor_id else [])
                return "applied", row, plan, applied.successor_id

            status, row, plan, successor_id = await session.run_sync(write)
            if status == "applied":
                await session.commit()
            analytics.emit("recurring_expense_reviewed", action=str(claims["a"]))

            def read_back(s):
                effect = month_effect(s, user_ctx, row.id, plan)
                reliability = review_queries.reliability_by_obligation(
                    s, user_ctx.user_id, [row.id]
                ).get(row.id, review_queries.UNCONFIRMED)
                return effect, reliability, month_shortfall(s, user_ctx)

            effect, reliability, shortfall = await session.run_sync(read_back)
            notes: List[str] = []
            if status == "already_applied":
                notes.append(
                    "This correction was already applied by an earlier identical "
                    "request; nothing new was written."
                )
            if effect.kept_until_corrected_plan and effect.saved_plan_holds:
                notes.append(
                    f"This month's saved plan still sets aside {effect.saved_plan_holds} "
                    f"{user_ctx.currency} for it, held until the user saves a corrected "
                    "plan: offer preview_monthly_budget (it leaves the payment out) and "
                    "save only after their yes."
                )
            elif plan.action != "confirm" and status == "applied":
                notes.append(
                    "New budget previews use the corrected payment; this month's saved "
                    "plan changes only when the user saves a new one."
                )
            return ObligationReviewAppliedOut(
                status=status,
                action=str(claims["a"]),
                obligation_ref=runtime.data_keys.obligation_ref(
                    user_ctx.user_id, row.id
                ),
                successor_ref=(
                    runtime.data_keys.obligation_ref(user_ctx.user_id, successor_id)
                    if successor_id
                    else None
                ),
                reliability=reliability,
                after=terms_out(review_queries.terms_of(row)),
                this_month=effect,
                can_undo=str(claims["a"]) not in ("undo",),
                income_shortfall=shortfall,
                notes=notes,
            )

        return await runtime.execute_write(
            "apply_recurring_expense_review",
            FINANCE_WRITE,
            body,
            ctx=ctx,
            intent="review_recurring",
        )
