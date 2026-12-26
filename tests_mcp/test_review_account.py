"""OpenAI's review account, entered and played as its page says.

``docs/chatgpt-app/review/review-account.md`` tells the owner what to enter,
``positive-test-cases.md`` what a reviewer then sees. Until 2026-12-23 nobody
had played the five cases on that account: it held a rent although case 5
saves one, a one-time payment ChatGPT cannot enter, and no groceries before
the month although case 4 asks for six months of them. Here both tables are
read from the page, every step is done through ChatGPT's tools, and every
figure either page shows is compared with MITA's answer.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from tests_mcp.conftest import structured
from tests_mcp.test_forget_us_state import call, key

REPO = Path(__file__).resolve().parents[1]
REVIEW = REPO / "docs" / "chatgpt-app" / "review"
ACCOUNT = (REVIEW / "review-account.md").read_text()
CASES = (REVIEW / "positive-test-cases.md").read_text()
DEMO = (REVIEW / "demo-script.md").read_text()
PACKAGE = json.loads((REPO / "plugin/mita/plugin.template.json").read_text())
CALENDAR = (REPO / "app/mcp/ui/financial_calendar.html").read_text()

ENTERED, REVIEWED = 14, 20  # January 2027
OWN_BUDGETS = [
    {"label": "Groceries", "amount": "400.00", "replaces": ["groceries"]},
    {"label": "Dining out", "amount": "220.00", "replaces": ["dining out"]},
    {"label": "Clothing", "amount": "150.00", "replaces": ["clothing"]},
    {"label": "Gas", "amount": "120.00", "replaces": ["transport gas"]},
    {"label": "Entertainment", "amount": "80.00", "replaces": ["entertainment events"]},
]
WHEN = [
    {
        "line": "Groceries",
        "kind": "planned",
        "frequency": "weekly",
        "weekdays": ["wednesday"],
    },
    *({"line": b["label"], "kind": "flexible"} for b in OWN_BUDGETS[1:]),
]
PAYMENTS = [
    ("Car insurance", "95.00", "insurance", 18),
    ("Car loan", "270.00", "transportation", 26),
    ("StreamFlix", "15.99", "subscriptions", 28),
]


def january(day: int, month: int = 1) -> datetime:
    """Noon in Chicago."""
    return datetime(2027, month, day, 18, 0, tzinfo=timezone.utc)


def usd(amount: str) -> str:
    return f"${float(amount):,.2f}"


def table(page: str, *header: str):
    """The rows under a Markdown table's header, indented or not."""
    lines = [line.strip() for line in page.splitlines()]
    start = lines.index("| " + " | ".join(header) + " |") + 2
    rows = []
    for line in lines[start:]:
        if not line.startswith("|"):
            return rows
        rows.append([cell.strip() for cell in line.strip("|").split("|")])
    return rows


def package_cases(kind: str):
    review = PACKAGE["extensions"]["com.openai"]["review"]
    return review["test_cases"][kind]


async def enter(mcp, seed):
    """Steps 1 to 6 of the page, on the day the page names."""
    user = await seed.user(
        currency="USD", tz="UTC", income=None, onboarded=False, country="ZZ"
    )
    m = mcp.at(january(ENTERED))
    token = m.token(user)
    profile = {
        "country": "US",
        "us_state": "US-IL",
        "timezone": "America/Chicago",
        "currency": "USD",
        "household_size": 2,
        "monthly_net_income": "4200.00",
        "monthly_savings_target": "300.00",
    }
    await call(m, token, "update_financial_profile", profile)
    for name, amount, category, day in PAYMENTS:
        await call(
            m,
            token,
            "add_recurring_expense",
            {
                "name": name,
                "amount": amount,
                "category": category,
                "recurrence": "monthly",
                "day_of_month": day,
                "idempotency_key": key(),
            },
        )
    answered = [
        {"topic": "regular_payments", "answer": "described"},
        {"topic": "everyday_spending", "answer": "described"},
    ]
    earlier = [
        {"date": day, "amount": amount, "category": "groceries"}
        for day, amount in table(ACCOUNT, "Date", "Amount")
    ]
    this_month = [
        {"date": day, "category": category, "amount": amount, "merchant": merchant}
        for day, category, amount, merchant in table(
            ACCOUNT, "Date", "Category", "Amount", "Merchant"
        )
    ]
    assert (len(earlier), len(this_month)) == (5, 8)
    for expenses in (earlier, this_month):
        recorded = await call(
            m,
            token,
            "add_transactions",
            {"expenses": expenses, "idempotency_key": key()},
        )
        assert recorded["status"] == "recorded"
    await call(m, token, "update_financial_profile", {"setup_answers": answered})
    draft = await call(
        m,
        token,
        "preview_monthly_budget",
        {"budget_lines": OWN_BUDGETS, "spending_patterns": WHEN},
    )
    # nothing left to ask before the yes
    assert draft["warnings"] == []
    assert draft["personalization"]["save_needs_choice"] is False
    saved = await call(
        m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]}
    )
    assert saved["status"] == "saved"
    goal = await call(
        m,
        token,
        "create_savings_goal",
        {
            "title": "Emergency fund",
            "target_amount": "3000.00",
            "already_saved": "900.00",
            "category": "emergency_fund",
            "idempotency_key": key(),
        },
    )
    return user, m, token, draft, goal


async def pay_the_insurance(mcp, user):
    """Step 7, on the day the payment is due."""
    m = mcp.at(january(PAYMENTS[0][3]))
    token = m.token(user)
    saved = await call(m, token, "get_recurring_expenses")
    [ref] = [
        payment["obligation_ref"]
        for payment in saved["scheduled_recurring"]
        if payment["merchant"] == "Car insurance"
    ]
    paid = await call(
        m,
        token,
        "add_transaction",
        {"amount": "95.00", "obligation_ref": ref, "idempotency_key": key()},
    )
    assert paid["transactions"][0]["paid_obligation"]["name"] == "Car insurance"


async def test_the_account_reads_what_its_page_says(mcp, seed):
    _user, m, token, draft, goal = await enter(mcp, seed)
    summary = await call(m, token, "get_financial_summary")
    figures = dict(table(ACCOUNT, "What", "Figure"))
    assert figures == {
        "Plan for the month": usd(draft["plan_total"]),
        "of it saved bills": usd(draft["fixed_obligations_total"]),
        "of it savings": usd(draft["savings_allocation"]),
        "of it the user's own five budgets": usd(draft["user_set_total"]),
        "Income not planned": usd(draft["unallocated"]),
        "Spent this month": usd(summary["spent_total"]),
        "Emergency fund": f"{usd(goal['saved_amount'])} of {usd(goal['target_amount'])}",
    }
    assert summary["planned_total"] == draft["plan_total"]
    # MITA has no open question about it, on the day and at the review
    state = (await call(m, token, "get_setup_status"))["state"]
    assert (state["next_action"], state["questions"]) == ("ready", [])
    month = await call(m, token, "get_calendar_month")
    assert month["windows"]["earlier_spending_question"] is None
    # every expense counted on a budget: none is spending without a plan
    assert {c["category"] for c in month["categories"] if c["spent"] != "0.00"} == {
        f"my:{b['label']}" for b in OWN_BUDGETS
    }


async def test_the_five_positive_cases_on_it(mcp, seed):
    """In the order a reviewer plays them, on January 20, 2027. Every figure
    the page shows for a case is MITA's, and none is missing."""
    user, *_ = await enter(mcp, seed)
    await pay_the_insurance(mcp, user)
    m = mcp.at(january(REVIEWED))
    token = m.token(user)
    shown = {row[0]: row[1] for row in table(CASES, "#", "What MITA answers")}
    assert sorted(shown) == ["1", "2", "3", "4", "5"]

    def on_page(case: str, *amounts: str) -> None:
        wanted = [usd(amount) for amount in amounts]
        found = re.findall(r"\$[\d,]+\.\d\d", shown[case])
        assert found == wanted, (case, found, wanted)

    # 1. I spent $36.80 at Kroger on groceries today.
    added = await call(
        m,
        token,
        "add_transaction",
        {
            "amount": "36.80",
            "category": "groceries",
            "merchant": "Kroger",
            "idempotency_key": key(),
        },
    )
    [expense] = added["transactions"]
    assert (expense["date"], expense["category_label"]) == ("2027-01-20", "Groceries")
    budgets = {
        line["category"]: line
        for line in (await call(m, token, "get_budget_status"))["categories"]
    }
    groceries = budgets["my:Groceries"]
    assert "groceries" not in budgets  # it counts on the user's own budget
    on_page(
        "1",
        expense["amount"],
        added["month_to_date_spent"],
        groceries["remaining"],
        groceries["planned"],
    )

    # 2. I earn $4,200 net a month and want to save $500. Build my budget …
    await call(
        m,
        token,
        "update_financial_profile",
        {"monthly_net_income": "4200.00", "monthly_savings_target": "500.00"},
    )
    draft = await call(m, token, "preview_monthly_budget")
    [change] = draft["changes"]
    assert (change["category_label"], draft["schedule_changes"]) == ("Savings", [])
    assert draft["personalization"]["level"] == "personalized"
    assert draft["personalization"]["save_needs_choice"] is False
    on_page(
        "2",
        change["before"],
        change["after"],
        draft["fixed_obligations_total"],
        draft["user_set_total"],
        draft["unallocated"],
    )

    # 3. Show my financial calendar for this month.
    calendar = structured(await m.call(token, "show_financial_calendar", {}))
    summary = calendar["summary"]
    assert summary["total_planned"] == "1650.99"  # the preview saved nothing
    month = await call(m, token, "get_calendar_month")
    # the first screen, budget by budget, in the order it is read
    rows = [(h["category_label"], h["when"]) for h in month["highlights"]]
    assert rows == [
        ("Gas", "through Jan 20"),
        ("Groceries", "Wed, Jan 27"),
        ("Dining out", "left"),
        ("Clothing", "left"),
        ("Entertainment", "left"),
    ]
    purchases = [
        (day["date"][8:], item["category_label"], item["amount"])
        for day in month["suggestions"]["days"]
        for item in day["items"]
    ]
    # today's groceries are bought (case 1), so what is left is for the 27th
    # at the price they planned, never the whole rest on one Wednesday
    assert purchases == [("27", "Groceries", "100.00")]
    groceries = next(c for c in month["categories"] if c["category"] == "my:Groceries")
    [dated] = [
        line
        for line in month["suggestions"]["lines"]
        if line["category"] == "my:Groceries"
    ]
    assert dated["held_reason"] == "not_used"
    bills = {bill["name"]: bill for bill in month["bills"]}
    assert {name: bill["date"][8:] for name, bill in bills.items()} == {
        "Car insurance": "18",
        "Car loan": "26",
        "StreamFlix": "28",
    }
    assert bills["Car insurance"]["outstanding"] == "0.00"
    on_page(
        "3",
        summary["left_to_spend"],
        summary["everyday_spent"],
        summary["everyday_planned"],
        month["ahead"]["spent_today"],
        summary["commitments_reserved"],
        summary["savings_set_aside"],
        *(h["amount"] for h in month["highlights"]),
        groceries["available"],
        dated["held"],
        bills["Car loan"]["amount"],
        bills["StreamFlix"]["amount"],
        bills["Car insurance"]["amount"],
    )
    assert f"{summary['days_left']} days left" in shown["3"]

    # 4. How have my grocery expenses changed over the last six months?
    history = await call(
        m, token, "get_spending_history", {"months": 6, "category": "groceries"}
    )
    assert history["complete_months"] == 5
    trend = history["trend"]
    assert f"{trend['change_percent']} %" in shown["4"]
    on_page(
        "4",
        *(x["total_spent"] for x in history["months"]),
        trend["earlier_average"],
    )

    # 5. My rent is $1,400 every month on the first. Also, I want to save …
    rent = await call(
        m,
        token,
        "add_recurring_expense",
        {
            "name": "Rent",
            "amount": "1400.00",
            "category": "rent",
            "recurrence": "monthly",
            "day_of_month": 1,
            "idempotency_key": key(),
        },
    )
    assert rent["next_due_date"] == "2027-02-01"
    goal = await call(
        m,
        token,
        "create_savings_goal",
        {
            "title": "Savings",
            "target_amount": "5000.00",
            "target_date": "2027-06-30",
            "idempotency_key": key(),
        },
    )
    assert goal["reserved_in_budget_plan"] is True
    on_page(
        "5",
        rent["amount"],
        goal["target_amount"],
        goal["required_monthly_contribution"],
    )


async def test_the_next_months_take_the_budgets_over(mcp, seed):
    """ "Keep it current": February asks once whether January's amounts are
    monthly limits, because January's plan began mid-month, and March asks
    nothing. Saved on the 1st, neither leaves a purchase date behind."""
    user, *_ = await enter(mcp, seed)
    asked = {}
    for number, wednesdays in ((2, "03 10 17 24"), (3, "03 10 17 24 31")):
        m = mcp.at(january(1, month=number))
        token = m.token(user)
        before = await call(m, token, "get_calendar_month")
        assert before["plan_status"] == "not_generated"  # reading creates nothing
        draft = await call(m, token, "preview_monthly_budget")
        assert {
            line["category_label"]: line["amount"]
            for line in draft["category_allocations"]
        } == {budget["label"]: budget["amount"] for budget in OWN_BUDGETS}
        # the one thing to say is what the month takes over
        assert not [w for w in draft["warnings"] if "continue in this month" not in w]
        asked[number] = (draft["carried_over"] or {}).get("question")
        await call(
            m, token, "save_monthly_budget", {"draft_token": draft["draft_token"]}
        )
        month = await call(m, token, "get_calendar_month")
        days = [day["date"][8:] for day in month["suggestions"]["days"]]
        assert days == wednesdays.split()
        assert month["windows"]["earlier_spending_question"] is None
    assert "a limit for a whole month" in asked[2]
    assert asked[3] is None


@pytest.mark.parametrize("kind", ["positive", "negative"])
def test_every_page_plays_the_packages_cases(kind):
    """The prompts a reviewer types, the owner's page and the demo video are
    the ones in the package, word for word."""
    for case in package_cases(kind):
        page = (
            CASES
            if kind == "positive"
            else (REVIEW / "negative-test-cases.md").read_text()
        )
        assert case["prompt"] in page, case["prompt"]
        assert case["expected_behavior"] in page, case["prompt"]
        assert case["prompt"] in " ".join(DEMO.split()), case["prompt"]


def test_the_calendar_case_names_what_the_calendar_shows():
    """Case 3 once described the calendar of the version before. Every control
    or title it quotes stands in the released component."""
    [case] = [
        c
        for c in package_cases("positive")
        if c["tools_triggered"] == "show_financial_calendar"
    ]
    quoted = re.findall(r'"([^"]+)"', case["expected_behavior"])
    assert {"MITA suggests", "Coming up", "Open calendar", "Save as PNG"} <= set(quoted)
    for words in quoted:
        assert words in CALENDAR, words
