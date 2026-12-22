"""The owner's acceptance examples (final release sprint, 2026-12-09):
spending opportunities follow how the user spends — never a monthly budget
divided by the days of the month.

"MITA must behave like a personal financial assistant, not a calculator that
divides everything by 30." Every example below goes through the real MCP
tools (preview → save → get_calendar_month) for a fictional account in
Sofia on Tuesday 1 December 2026 (Saturdays: 5, 12, 19, 26). Each fails if
an equal daily split comes back: €200 of fuel as 31 × 6.45, €120 of
entertainment as 3.87 a day, €100 of clothes as 3.23, €320 of groceries as
10.32.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import pytest

from tests_mcp.test_economic_personalization import call, person, save

D = Decimal
DAYS_IN_DECEMBER = 31


def daily_split(amount: str) -> str:
    """What dividing the month's money by its days would give (forbidden)."""
    return str((D(amount) / DAYS_IN_DECEMBER).quantize(D("0.01"), ROUND_HALF_UP))


def own_line(label: str, amount: str, replaces: str) -> dict:
    return {"label": label, "amount": amount, "replaces": [replaces]}


async def december(mcp, seed, lines, patterns=()):
    _user, m, token = await person(mcp, seed, income=1500)
    args = {"budget_lines": list(lines)}
    if patterns:
        args["spending_patterns"] = list(patterns)
    draft = await call(m, token, "preview_monthly_budget", args)
    await save(m, token, draft)
    return m, token, draft, await call(m, token, "get_calendar_month")


def suggested(month, line):
    return [
        (day["date"], item["amount"], item["source"])
        for day in month["suggestions"]["days"]
        for item in day["items"]
        if item["category"] == line
    ]


def line_of(month, line):
    return {x["category"]: x for x in month["suggestions"]["lines"]}[line]


def never_a_daily_split(month, line, amount):
    """The regression guard: no suggestion is the month's money ÷ its days,
    and a line never has a suggestion on (almost) every day."""
    found = suggested(month, line)
    assert daily_split(amount) not in {a for _d, a, _s in found}, found
    assert len(found) <= 8, found  # never one a day
    days_with_money = [
        d for d in month["days"] if any(x[0] == line for x in d.get("lines") or [])
    ]
    assert len(days_with_money) <= 8


async def test_fuel_every_saturday_is_four_saturdays_of_50(mcp, seed):
    m, token, draft, month = await december(
        mcp,
        seed,
        [own_line("Fuel", "200.00", "transport gas")],
        [
            {
                "line": "Fuel",
                "kind": "planned",
                "frequency": "weekly",
                "weekdays": ["saturday"],
            }
        ],
    )
    fuel = {a["category"]: a for a in draft["category_allocations"]}["my:Fuel"]
    assert [(p["date"], p["amount"]) for p in fuel["purchases"]] == [
        ("2026-12-05", "50.00"),
        ("2026-12-12", "50.00"),
        ("2026-12-19", "50.00"),
        ("2026-12-26", "50.00"),
    ]
    assert suggested(month, "my:Fuel") == [
        ("2026-12-05", "50.00", "stated"),
        ("2026-12-12", "50.00", "stated"),
        ("2026-12-19", "50.00", "stated"),
        ("2026-12-26", "50.00", "stated"),
    ]
    assert (
        fuel["cadence"]["detail"] == "4 purchases this month on the days the user named"
    )
    never_a_daily_split(month, "my:Fuel", "200.00")


async def test_fuel_twice_a_month_is_two_proposed_dates_of_100(mcp, seed):
    _m, _t, draft, month = await december(
        mcp,
        seed,
        [own_line("Fuel", "200.00", "transport gas")],
        [
            {
                "line": "Fuel",
                "kind": "planned",
                "frequency": "times_per_month",
                "times_per_month": 2,
            }
        ],
    )
    fuel = {a["category"]: a for a in draft["category_allocations"]}["my:Fuel"]
    # no day named: MITA PROPOSES the dates and says so; the user's yes to
    # the preview confirms them (nothing is dated before the save)
    assert [(p["date"], p["amount"], p["proposed"]) for p in fuel["purchases"]] == [
        ("2026-12-08", "100.00", True),
        ("2026-12-24", "100.00", True),
    ]
    assert fuel["cadence"]["source"] == "proposed"
    assert suggested(month, "my:Fuel") == [
        ("2026-12-08", "100.00", "proposed"),
        ("2026-12-24", "100.00", "proposed"),
    ]
    never_a_daily_split(month, "my:Fuel", "200.00")


async def test_fuel_with_no_known_frequency_stays_a_monthly_envelope(mcp, seed):
    _m, _t, draft, month = await december(
        mcp, seed, [own_line("Fuel", "200.00", "transport gas")]
    )
    assert suggested(month, "my:Fuel") == []
    fuel = line_of(month, "my:Fuel")
    assert (
        fuel["remaining"],
        fuel["suggested"],
        fuel["held"],
        fuel["held_reason"],
    ) == (
        "200.00",
        "0.00",
        "200.00",
        "no_cadence",
    )
    # MITA asks; it never invents a day or a daily amount
    assert fuel["cadence"]["question"] == (
        "How often do you usually spend on fuel (every Saturday, twice a week…), "
        "and on which days?"
    )
    never_a_daily_split(month, "my:Fuel", "200.00")


async def test_entertainment_twice_a_month_on_saturdays_is_two_of_60(mcp, seed):
    _m, _t, _draft, month = await december(
        mcp,
        seed,
        [own_line("Entertainment", "120.00", "entertainment events")],
        [
            {
                "line": "Entertainment",
                "kind": "planned",
                "frequency": "times_per_month",
                "times_per_month": 2,
                "weekdays": ["saturday"],
            }
        ],
    )
    assert suggested(month, "my:Entertainment") == [
        ("2026-12-12", "60.00", "stated"),
        ("2026-12-26", "60.00", "stated"),
    ]
    never_a_daily_split(month, "my:Entertainment", "120.00")


async def test_entertainment_with_no_known_frequency_gets_a_question(mcp, seed):
    _m, _t, _draft, month = await december(
        mcp, seed, [own_line("Entertainment", "120.00", "entertainment events")]
    )
    assert suggested(month, "my:Entertainment") == []
    line = line_of(month, "my:Entertainment")
    assert (line["held"], line["held_reason"]) == ("120.00", "no_cadence")
    assert line["cadence"]["question"] == (
        "How many times a month do you usually spend on entertainment, and on "
        "which days (weekends, Fridays…)?"
    )
    never_a_daily_split(month, "my:Entertainment", "120.00")


async def test_clothes_once_a_month_is_one_purchase_of_100(mcp, seed):
    _m, _t, draft, month = await december(
        mcp,
        seed,
        [own_line("Clothes", "100.00", "clothing")],
        [
            {
                "line": "Clothes",
                "kind": "planned",
                "frequency": "times_per_month",
                "times_per_month": 1,
            }
        ],
    )
    assert suggested(month, "my:Clothes") == [("2026-12-16", "100.00", "proposed")]
    clothes = {a["category"]: a for a in draft["category_allocations"]}["my:Clothes"]
    assert clothes["cadence"]["detail"].startswith("1 purchase this month on dates")
    never_a_daily_split(month, "my:Clothes", "100.00")


async def test_clothes_on_a_date_the_user_picks(mcp, seed):
    _m, _t, _draft, month = await december(
        mcp,
        seed,
        [own_line("Clothes", "100.00", "clothing")],
        [
            {
                "line": "Clothes",
                "kind": "planned",
                "frequency": "monthly",
                "days_of_month": [19],
            }
        ],
    )
    assert suggested(month, "my:Clothes") == [("2026-12-19", "100.00", "stated")]


async def test_groceries_four_times_a_month_are_four_of_80(mcp, seed):
    _m, _t, _draft, month = await december(
        mcp,
        seed,
        [own_line("Groceries", "320.00", "groceries")],
        [
            {
                "line": "Groceries",
                "kind": "planned",
                "frequency": "times_per_month",
                "times_per_month": 4,
            }
        ],
    )
    assert suggested(month, "my:Groceries") == [
        ("2026-12-04", "80.00", "proposed"),
        ("2026-12-12", "80.00", "proposed"),
        ("2026-12-20", "80.00", "proposed"),
        ("2026-12-28", "80.00", "proposed"),
    ]
    never_a_daily_split(month, "my:Groceries", "320.00")


async def test_what_can_i_spend_this_saturday_and_on_what(mcp, seed):
    """'How much can I spend this Saturday, and on what?' — the answer is on
    the date, by category, from the user's own habits, inside what is left."""
    m, token, _draft, month = await december(
        mcp,
        seed,
        [
            own_line("Fuel", "200.00", "transport gas"),
            own_line("Entertainment", "120.00", "entertainment events"),
        ],
        [
            {
                "line": "Fuel",
                "kind": "planned",
                "frequency": "weekly",
                "weekdays": ["saturday"],
            },
            {
                "line": "Entertainment",
                "kind": "planned",
                "frequency": "times_per_month",
                "times_per_month": 2,
                "weekdays": ["saturday"],
            },
        ],
    )
    on = {d["date"]: d["items"] for d in month["suggestions"]["days"]}
    assert [(i["category_label"], i["amount"]) for i in on["2026-12-12"]] == [
        ("Entertainment", "60.00"),
        ("Fuel", "50.00"),
    ]
    assert [(i["category_label"], i["amount"]) for i in on["2026-12-05"]] == [
        ("Fuel", "50.00")
    ]
    # a weekday has none; suggestions never exceed what is safe to spend
    assert "2026-12-07" not in on
    assert D(month["suggestions"]["total"]) <= D(month["summary"]["left_to_spend"])
    # the model reads the same: what to say for a date comes from these
    shown = (await m.call(token, "show_financial_calendar", {})).content[0].text
    assert (
        "Next dated: Dec 5 Fuel €50.00; Dec 12 Entertainment €60.00; "
        "Dec 12 Fuel €50.00." in shown
    )
    # a line with dates never gets periods for the same money (§3)
    assert "for Fuel through" not in shown
    assert "for Entertainment through" not in shown
    assert "never a budget divided by days" in shown


async def test_a_default_budget_suggests_nothing_it_was_not_told(mcp, seed):
    """A new user's first budget (MITA's own lines, nothing said about how
    they spend): no line is dated, none is a daily amount — MITA asks."""
    _user, m, token = await person(mcp, seed, income=1500)
    saved = await save(m, token, await call(m, token, "preview_monthly_budget"))
    # the save says which lines have no days and that MITA should ask
    note = next(n for n in saved["notes"] if n.startswith("No purchase days are known"))
    assert "Fuel" in note and "Groceries" in note
    assert "Healthcare" not in note and "Medical insurance" not in note  # reserves
    assert "never present one of them as an amount a day" in note
    month = await call(m, token, "get_calendar_month")
    assert month["suggestions"]["days"] == []
    asked = [
        line["category"]
        for line in month["suggestions"]["lines"]
        if line["held_reason"] == "no_cadence"
    ]
    assert "transport gas" in asked and "groceries" in asked
    for line in month["suggestions"]["lines"]:
        assert line["held"] == line["remaining"]  # every cent held, none dated
    shown = (await m.call(token, "show_financial_calendar", {})).content[0].text
    # no day was named: MITA proposes periods, says they are its own and why,
    # and never a daily amount (owner brief 2026-12-20, §1 — this said "MITA
    # suggests nothing for today" while the calendar showed MITA's periods)
    assert "suggests nothing for today" not in shown
    assert (
        "No purchase has a date this month: no days were named for these "
        "budgets, so MITA splits them into periods instead." in shown
    )
    assert (
        "MITA suggests €16.88 for Fuel through Dec 7. Your monthly Fuel limit "
        "is €67.50." in shown
    )
    assert "kept as a reserve with no date (€105.00)" in shown


@pytest.mark.parametrize("amount", ["200.00", "120.00", "100.00", "320.00"])
def test_the_forbidden_figures(amount):
    """The figures the owner named as unacceptable, as the guard computes them."""
    assert (
        daily_split(amount)
        == {
            "200.00": "6.45",
            "120.00": "3.87",
            "100.00": "3.23",
            "320.00": "10.32",
        }[amount]
    )


def test_first_contact_and_the_rule_are_in_the_server_instructions():
    """In ChatGPT developer mode (no plugin package: no starter prompts, no
    onboarding skill) the server instructions are what ChatGPT reads on
    first contact. OpenAI documents no way to prefill the empty composer
    (submission page re-read 2026-12-09), so the examples are offered in
    ChatGPT's first answer."""
    from app.mcp.server import INSTRUCTIONS

    text = " ".join(INSTRUCTIONS.split())
    for example in (
        "Build my monthly budget",
        "Show my financial calendar",
        "How much can I spend today?",
        "What can I spend this weekend?",
        "Add an expense",
        "Show my upcoming bills",
    ):
        assert example in text, example
    assert "never a budget divided by the days of the month" in text
    # 2.12 (owner brief 2026-12-18, §5): the first greeting's four choices and
    # what MITA does not see or do; one answer for "how much today"
    for choice in (
        "Set up my budget",
        "Open my calendar",
        "Record an expense",
        "How it works",
    ):
        assert choice in text, choice
    assert "does not see their bank balance and makes no payments" in text
    assert "'How much can I spend today?' has one answer, get_spending_now" in text


def test_the_preview_never_offers_a_budget_divided_by_days_as_advice():
    """The preview still carries per_day (an arithmetic even split) for a user
    who asks for a daily average; its published words forbid presenting it
    as what to spend on a day (independent review 2026-12-10, finding 5)."""
    from app.mcp.schemas import BudgetPreviewOut  # noqa: F401  (import check)
    from app.mcp.schemas import AllocationOut

    fields = AllocationOut.model_fields
    per_day = fields["per_day"].description
    rounded = fields["per_day_rounded"].description
    assert "Never present it as what the user can spend on a day" in per_day
    assert "never as what to spend on a day" in rounded
    assert "for a short summary" not in rounded
