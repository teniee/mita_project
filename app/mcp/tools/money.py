"""Pilot tools for voluntary, reported facts. No movement of funds."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal, Optional
from uuid import uuid4

from mcp.server.mcpserver import Context, MCPServer
from mcp_types import CallToolResult
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.db.models import Checkpoint, MoneyRequest, Receipt
from app.mcp.auth.scopes import FINANCE_READ, FINANCE_WRITE
from app.mcp.crypto import request_digest
from app.mcp.errors import ValidationError
from app.mcp.queries import plan
from app.mcp.queries.cash import boundary, require_pilot, summary, value
from app.mcp.runtime import McpRuntime
from app.mcp.schemas import CashOut
from app.mcp.tools.common import (
    NO_MONEY_MOVEMENT,
    READ_ONLY_DISCLAIMER,
    read_only_annotations,
    tool_meta,
    write_annotations,
)
from app.mcp.tools.inputs import IdempotencyKey, money
from app.mcp.writes.transactions import resolve_day
from app.services.core.engine.expense_tracker import local_day_of, lock_user_ledger

Amount = money(
    "Amount already received, in profile currency.", maximum=Decimal("999999999999.99")
)
Savings = money(
    "Savings included in the reported amount. Use zero only when already separate or none.",
    allow_zero=True,
    maximum=Decimal("999999999999.99"),
)
Balance = Annotated[
    Decimal,
    Field(
        ge=Decimal("-999999999999.99"),
        le=Decimal("999999999999.99"),
        decimal_places=2,
        allow_inf_nan=False,
    ),
]
Kind = Literal["pay", "refund", "other"]
Ref = Annotated[str, Field(min_length=10, max_length=96)]
Version = Annotated[int, Field(ge=1)]
PILOT = (
    " Synthetic pilot only. Never infer facts, dates or savings. " + NO_MONEY_MOVEMENT
)


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ref: str
    version: int
    kind: Literal["balance", "pay", "refund", "other"]
    amount: str
    day: date
    currency: str
    cancelled: bool
    complete: Optional[bool] = None
    included_savings: Optional[str] = None
    instant: Optional[datetime] = None


class MoneyChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["saved", "corrected", "cancelled", "replayed"]
    entry: Entry
    cash: CashOut


class MoneyHistory(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entries: list[Entry]
    more: bool
    cash: CashOut


def current(s, ctx):
    y, m = ctx.today.year, ctx.today.month
    view = plan.month_plan(s, ctx, y, m)
    forecast = None
    if view.generated:
        forecast = plan.plan_forecast(
            ctx,
            y,
            m,
            view,
            plan.month_spent(s, ctx, y, m, view),
            plan.commitments_from(s, ctx, y, m, view),
        )
    return summary(s, ctx, forecast, view)


def entry(keys, row):
    is_check = isinstance(row, Checkpoint)
    return Entry(
        ref=keys.money_ref(row.user_id, "bal" if is_check else "inc", row.id),
        version=row.version,
        kind="balance" if is_check else row.kind,
        amount=value(row.amount),
        currency=row.currency,
        day=row.day,
        cancelled=row.cancelled_at is not None,
        complete=row.complete if is_check else None,
        included_savings=value(row.included_savings) if is_check else None,
        instant=row.checked_at if is_check else row.received_at,
    )


def owned(s, ctx, model, uid):
    if uid is not None:
        row = s.scalar(
            select(model).where(model.user_id == ctx.user_id, model.id == uid)
        )
        if row is not None:
            return row
    raise ValidationError(
        "No matching record. Check get_money_history for the reference."
    )


def edit(s, ctx, call, model, ref, version):
    uid = call.data_keys.money_id(
        ctx.user_id, "bal" if model == Checkpoint else "inc", ref
    )
    row = owned(s, ctx, model, uid)
    if row.version != version or row.cancelled_at is not None:
        raise ValidationError(
            "This record changed. Read get_money_history and confirm the current version."
        )
    row.version += 1
    return row


def arrival(s, ctx, now, row, day, instant, was_included):
    row.day = resolve_day(ctx, day)
    if instant is not None:
        if (
            not instant.tzinfo
            or instant > now
            or local_day_of(instant, ctx.timezone) != day
        ):
            raise ValidationError(
                "Use the actual receipt time with its UTC offset on the stated local day."
            )
        instant = instant.astimezone(timezone.utc)
    row.received_at = instant
    row.boundary_id, row.included = boundary(s, ctx, day, was_included, instant)


def register(server: MCPServer, runtime: McpRuntime):
    async def write(tool, host, key, model, params, apply):
        async def body(session, ctx, call):
            def run(s):
                require_pilot(ctx)
                lock_user_ledger(s, ctx.user_id)
                key_hash = request_digest(key)
                digest = call.data_keys.money_request(ctx.user_id, key, tool, *params)
                old = s.get(MoneyRequest, (ctx.user_id, key_hash))
                if old:
                    if old.request_hash != digest:
                        raise ValidationError(
                            "This request key was already used for different data. Nothing changed."
                        )
                    row = owned(s, ctx, model, old.resource_id)
                    status = "replayed"
                else:
                    row, status = apply(s, ctx, call)
                    s.flush()
                    s.add(
                        MoneyRequest(
                            user_id=ctx.user_id,
                            key_hash=key_hash,
                            request_hash=digest,
                            resource_id=row.id,
                        )
                    )
                    s.flush()
                result = MoneyChange(
                    status=status,
                    entry=entry(call.data_keys, row),
                    cash=current(s, ctx),
                )
                s.commit()
                return result

            return await session.run_sync(run)

        return await runtime.execute_write(tool, FINANCE_WRITE, body, ctx=host)

    def register_write(name, title, description, destructive=False):
        return server.tool(
            name=name,
            title=title,
            description=description + PILOT,
            annotations=write_annotations(
                title, destructive=destructive, idempotent=True
            ),
            meta=tool_meta(FINANCE_WRITE, "Checking your entry…", "Checked your entry"),
        )

    @server.tool(
        name="get_money_history",
        title="Review reported balances and receipts",
        description="Read reported balances and actual income, with references and versions for corrections. Use offset to read older entries."
        + PILOT
        + " "
        + READ_ONLY_DISCLAIMER,
        annotations=read_only_annotations("Review reported balances and receipts"),
        meta=tool_meta(
            FINANCE_READ, "Checking reported amounts…", "Checked reported amounts"
        ),
    )
    async def get_money_history(
        ctx: Context, offset: Annotated[int, Field(ge=0, le=1000000)] = 0
    ) -> Annotated[CallToolResult, MoneyHistory]:
        def read(s, user):
            require_pilot(user)
            rows = []
            for model in (Receipt, Checkpoint):
                rows.extend(
                    s.scalars(
                        select(model)
                        .where(model.user_id == user.user_id)
                        .order_by(model.recorded_at.desc(), model.id.desc())
                        .limit(offset + 21)
                    )
                )
            ordered = sorted(rows, key=lambda x: (x.recorded_at, x.id), reverse=True)[
                offset : offset + 21
            ]
            return MoneyHistory(
                entries=[entry(runtime.data_keys, x) for x in ordered[:20]],
                more=len(ordered) > 20,
                cash=current(s, user),
            )

        return await runtime.execute("get_money_history", FINANCE_READ, read, ctx=ctx)

    @register_write(
        "set_money_on_hand",
        "Record a balance check",
        "Record a newly reported current balance. Ask if complete across all spendable accounts and how much savings it includes. Cash alone is partial unless confirmed. Differences never create expenses. Pass previous_ref from the latest active check after the first.",
    )
    async def set_money_on_hand(
        ctx: Context,
        amount: Balance,
        complete: bool,
        included_savings: Savings,
        idempotency_key: IdempotencyKey,
        previous_ref: Optional[Ref] = None,
    ) -> Annotated[CallToolResult, MoneyChange]:
        def apply(s, user, call):
            prev = s.scalar(
                select(Checkpoint)
                .where(
                    Checkpoint.user_id == user.user_id,
                    Checkpoint.cancelled_at.is_(None),
                )
                .order_by(Checkpoint.checked_at.desc(), Checkpoint.recorded_at.desc())
                .limit(1)
            )
            if (
                call.data_keys.money_ref(user.user_id, "bal", prev.id) if prev else None
            ) != previous_ref:
                raise ValidationError(
                    "A different balance check is current. Review get_money_history and confirm the new total."
                )
            if included_savings > max(0, amount):
                raise ValidationError(
                    "Savings included in this total cannot exceed it."
                )
            row = Checkpoint(
                id=uuid4(),
                user_id=user.user_id,
                day=user.today,
                zone=user.timezone,
                checked_at=call.now,
                amount=amount,
                complete=complete,
                currency=user.currency,
                included_savings=included_savings,
            )
            s.add(row)
            return row, "saved"

        return await write(
            "set_money_on_hand",
            ctx,
            idempotency_key,
            Checkpoint,
            (value(amount), complete, value(included_savings), previous_ref),
            apply,
        )

    @register_write(
        "cancel_balance_check",
        "Cancel a balance check",
        "Cancel the exact referenced check only after explicit user confirmation. Recomputes the balance from the remaining history.",
        True,
    )
    async def cancel_balance_check(
        ctx: Context,
        ref: Ref,
        version: Version,
        confirmed: bool,
        idempotency_key: IdempotencyKey,
    ) -> Annotated[CallToolResult, MoneyChange]:
        def apply(s, user, call):
            if not confirmed:
                raise ValidationError(
                    "Confirm cancellation before changing a balance check."
                )
            row = edit(s, user, call, Checkpoint, ref, version)
            row.cancelled_at = call.now
            return row, "cancelled"

        return await write(
            "cancel_balance_check",
            ctx,
            idempotency_key,
            Checkpoint,
            (ref, version, confirmed),
            apply,
        )

    @register_write(
        "record_income",
        "Record an actual receipt",
        "Only for money actually received. Use the actual local day, optional offset-aware received_at and kind. Never record expected pay or transfers within the user's own money. Confirm included_in_balance for a same-day check.",
    )
    async def record_income(
        ctx: Context,
        amount: Amount,
        day: date,
        kind: Kind,
        idempotency_key: IdempotencyKey,
        received_at: Optional[datetime] = None,
        included_in_balance: Optional[bool] = None,
    ) -> Annotated[CallToolResult, MoneyChange]:
        def apply(s, user, call):
            row = Receipt(
                id=uuid4(),
                user_id=user.user_id,
                amount=amount,
                currency=user.currency,
                kind=kind,
            )
            arrival(s, user, call.now, row, day, received_at, included_in_balance)
            s.add(row)
            return row, "saved"

        return await write(
            "record_income",
            ctx,
            idempotency_key,
            Receipt,
            (value(amount), day, kind, received_at, included_in_balance),
            apply,
        )

    @register_write(
        "correct_income",
        "Correct an actual receipt",
        "Correct one reported receipt using its reference and current version. Confirm the new date and whether a same-day balance included it. Cancel only at the user's explicit request.",
        True,
    )
    async def correct_income(
        ctx: Context,
        ref: Ref,
        version: Version,
        idempotency_key: IdempotencyKey,
        amount: Optional[Amount] = None,
        day: Optional[date] = None,
        kind: Optional[Kind] = None,
        received_at: Optional[datetime] = None,
        included_in_balance: Optional[bool] = None,
        cancel: bool = False,
    ) -> Annotated[CallToolResult, MoneyChange]:
        def apply(s, user, call):
            row = edit(s, user, call, Receipt, ref, version)
            modifying = any(
                x is not None
                for x in (day, amount, kind, received_at, included_in_balance)
            )
            if modifying == cancel:
                raise ValidationError(
                    "Choose either cancellation or the fields to correct."
                )
            if cancel:
                row.cancelled_at = call.now
                return row, "cancelled"
            if row.currency != user.currency:
                raise ValidationError(
                    "A receipt in another currency can only be cancelled and recorded again."
                )
            if amount is not None:
                row.amount = amount
            if kind is not None:
                row.kind = kind
            if (
                (day and day != row.day)
                or received_at is not None
                or included_in_balance is not None
            ):
                arrival(
                    s,
                    user,
                    call.now,
                    row,
                    day or row.day,
                    received_at,
                    included_in_balance,
                )
            return row, "corrected"

        return await write(
            "correct_income",
            ctx,
            idempotency_key,
            Receipt,
            (
                ref,
                version,
                value(amount),
                day,
                kind,
                received_at,
                included_in_balance,
                cancel,
            ),
            apply,
        )
