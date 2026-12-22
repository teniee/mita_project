"""Regular payments and everyday spending, each on its own (owner brief
2026-12-19, §4): unknown, partly known, none, answered/described and skipped,
with and without this month's plan. One known bill never completes the
setup; a legacy plan never hides a question; a skip or an answer is never
asked again. Pure model checks, then the same through the real tools."""

from __future__ import annotations

from datetime import datetime, timezone
from itertools import product

import pytest

from app.mcp.queries import setup as q
from tests_mcp.conftest import structured

# How each state of each topic is produced from stored facts.
PAYMENTS = {
    "unknown": dict(recurring_expense_count=0, answer=None),
    "partially_known": dict(recurring_expense_count=1, answer=None),
    "none": dict(recurring_expense_count=0, answer="none"),
    "answered": dict(recurring_expense_count=2, answer="described"),
    "skipped": dict(recurring_expense_count=0, answer="skipped"),
}
# A payment saved after an earlier "none" is partly known again; a skip
# stays a skip even with a payment saved.
PAYMENTS_EXTRA = {
    ("partially_known", "none_then_saved"): dict(
        recurring_expense_count=1, answer="none"
    ),
    ("skipped", "skipped_with_one"): dict(recurring_expense_count=1, answer="skipped"),
}
SPENDING = {
    "unknown": dict(spending_patterns_count=0, own_lines_count=0, answer=None),
    "partially_known": dict(spending_patterns_count=1, own_lines_count=0, answer=None),
    "described": dict(spending_patterns_count=1, own_lines_count=1, answer="described"),
    "skipped": dict(spending_patterns_count=0, own_lines_count=0, answer="skipped"),
}
OPEN = ("unknown", "partially_known")


def state(payments: dict, spending: dict, *, plan: bool) -> q.SetupState:
    answers = {}
    if payments["answer"]:
        answers[q.TOPIC_REGULAR_PAYMENTS] = payments["answer"]
    if spending["answer"]:
        answers[q.TOPIC_EVERYDAY_SPENDING] = spending["answer"]
    return q.SetupState(
        income_set=True,
        currency_set=True,
        timezone_set=True,
        household_size_set=True,
        savings_preference_set=True,
        monthly_plan_exists=plan,
        transaction_count=0,
        recurring_expense_count=payments["recurring_expense_count"],
        savings_goal_count=0,
        months_of_history=0,
        spending_patterns_count=spending["spending_patterns_count"],
        answers=answers,
        own_lines_count=spending["own_lines_count"],
        any_plan_saved=plan,
    )


@pytest.mark.parametrize(
    "pay,spend,plan", list(product(PAYMENTS, SPENDING, (False, True)))
)
def test_each_topic_is_judged_on_its_own(pay, spend, plan):
    s = state(PAYMENTS[pay], SPENDING[spend], plan=plan)
    assert s.topic_state(q.TOPIC_REGULAR_PAYMENTS) == pay
    assert s.topic_state(q.TOPIC_EVERYDAY_SPENDING) == spend
    # either topic open is enough (the old rule needed both unknown)
    assert s.needs_answers == (pay in OPEN or spend in OPEN)
    personalized = pay in ("answered", "none") and spend == "described"
    assert s.budget_readiness == ("personalized" if personalized else "preliminary")
    open_required = [
        topic
        for topic, value in (
            (q.TOPIC_REGULAR_PAYMENTS, pay),
            (q.TOPIC_EVERYDAY_SPENDING, spend),
        )
        if value in OPEN
    ]
    assert s.unknown_required_topics == open_required
    questions, _optional = s.open_topics()
    required_asked = [t for t in questions if t in q.PERSONALIZED_REQUIRES]
    # a skip or an answer is never asked again — with or without a plan
    assert required_asked == open_required
    if not plan:
        expected = (
            "ask_about_obligations"
            if pay in OPEN
            else "describe_spending" if spend in OPEN else "build_budget"
        )
        assert s.suggested_next_step == expected
    else:
        # a plan saved without the answers (a legacy plan included) never
        # hides what is still open: "refine my plan" asks only that
        assert s.stage == q.STAGE_ESTABLISHED
        assert s.suggested_next_step == (
            "refine_plan" if open_required else "record_expenses"
        )


@pytest.mark.parametrize("expected,case", list(PAYMENTS_EXTRA))
def test_a_payment_saved_after_none_and_a_skip_with_one(expected, case):
    s = state(PAYMENTS_EXTRA[(expected, case)], SPENDING["described"], plan=False)
    assert s.topic_state(q.TOPIC_REGULAR_PAYMENTS) == expected


def test_one_known_bill_never_completes_the_setup():
    s = state(PAYMENTS["partially_known"], SPENDING["described"], plan=False)
    assert s.needs_answers is True
    assert s.budget_readiness == "preliminary"
    assert s.suggested_next_step == "ask_about_obligations"


# --- the same through the real tools -------------------------------------------

DEC_19 = datetime(2026, 12, 19, 15, 0, tzinfo=timezone.utc)


async def call(m, token, tool, arguments=None):
    result = await m.call(token, tool, arguments or {})
    assert not result.is_error, result.content[0].text
    return structured(result)


async def test_through_the_tools_and_across_a_reconnect(mcp, seed):
    user = await seed.user(currency="USD", tz="UTC", income=None, country="ZZ")
    m = mcp.at(DEC_19)
    token = m.token(user)
    await call(
        m,
        token,
        "update_financial_profile",
        {
            "monthly_net_income": "4000.00",
            "currency": "USD",
            "timezone": "America/Chicago",
            "household_size": 1,
            "monthly_savings_target": "0",
        },
    )
    await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": "Phone",
            "amount": "40.00",
            "category": "utilities",
            "recurrence": "monthly",
            "day_of_month": 28,
            "idempotency_key": "matrix-phone",
        },
    )
    status = await call(m, token, "get_setup_status")
    st = status["state"]
    assert (st["readiness"], st["stop_reason"], st["next_action"]) == (
        "preliminary",
        "needs_answers",
        "ask_about_obligations",
    )
    asked = {x["topic"]: x["question"] for x in st["questions"]}
    assert asked["regular_payments"].startswith("Besides the regular payments")
    await call(
        m,
        token,
        "update_financial_profile",
        {
            "setup_answers": [
                {"topic": "regular_payments", "answer": "described"},
                {"topic": "everyday_spending", "answer": "skipped"},
            ]
        },
    )
    # a new connection (reconnect): the same state, nothing asked again
    fresh = m.token(user)
    again = await call(m, fresh, "get_setup_status")
    st = again["state"]
    assert st["stop_reason"] is None
    assert st["next_action"] == "build_budget"
    assert {"regular_payments", "everyday_spending"} <= set(st["answered_topics"])
    assert not {x["topic"] for x in st["questions"]} & {
        "regular_payments",
        "everyday_spending",
    }
