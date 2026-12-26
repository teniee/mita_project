# User budget lines in ChatGPT (F-11) — 2026-10-28

Scope: the ChatGPT plugin only. When the user gives their own monthly amount
for something — "Fuel €200", "Cigarettes €200", "Cat food €60" — MITA keeps
it exactly and allocates only the money that is left. ChatGPT understands the
words; MITA does the money. No new category, no taxonomy, no mobile change.

## Model

* **A user line is an ordinary plan line** under the key `"my:" + label`
  (`app/services/core/engine/user_budget_lines.py`): `daily_plan.category`
  for its amounts, `transactions.category` for the expenses recorded against
  it. The ledger, rollover, forecast, calendar and status treat it like any
  other line. The label is the user's own words (≤ 40 characters; the same
  name in any letter case is the same line); the key is its stable id.
* **`mcp_budget_lines`** (migration `0040`, one MCP-owned table, cascades with
  the user) keeps only `replaces`: which of MITA's own engine lines the user's
  line takes the place of (`transport gas` for their "Fuel"). ChatGPT chooses
  it in the conversation; MITA never interprets the words. It is what keeps a
  month rebuilt later (a new conversation, next month) from budgeting the same
  spending twice. The same choice decides where an expense counts
  (`app/services/expense_lines.py`, rule 3): recorded under MITA's name, it
  comes out of the user's line. This works for Fuel and gas.
  When an "Art fair" budget replaces Entertainment, a museum ticket also
  reduces that budget. Since 2.14.0 MITA shows the link in the preview,
  the expense response (`counts_on`) and the calendar (`also_counts`).
  ChatGPT should link only equivalent kinds of spending. Separating the two
  meanings is planned for a later change (`release-2.14/` §4 and §11).
* **The engine** (`generate_budget_from_answers`): user lines exact, their
  replaced lines left out, MITA's lines from the money left — scaled down only,
  as before. Bills + savings + user lines over the income → `PlanDoesNotFit`
  with every part named; nothing is shrunk. Without user lines the engine is
  unchanged (pinned by tests).
* **Later the income may fall or a payment grow** (since 2.13.2): the user's
  line keeps its amount in the saved month and in every month MITA opens. MITA
  says how much is missing, and what is left to spend is never more than the
  income leaves (`income_shortfall`, `behavioral-budget.md` §3.2).
* **Bills (R3)**: untouched. A user line is not an expense category a payment
  can be saved under, so it is never held as a bill; rent and saved payments
  are held as before.
* **Redistribution** (`realtime_rebalancer`, two conditions): a user line is
  never a donor, and an overspend in it is not covered from other lines — its
  monthly total stays what the user set; the overspend stays visible. The month
  has that much less all the same, so what can still be spent on the other
  budgets is less by it, in proportion, and MITA says why once (`available`,
  `used_elsewhere_say`, 2.14.0).

## Tools

* `preview_monthly_budget(month, budget_lines=[{label, amount?, amount_is?,
  replaces?}], remove_lines=[...])`: the month from the stated facts, keeping the month's
  saved user lines (or, for a month without a plan, the latest month's), plus
  the requested ones. Every allocation has `source` (`set_by_you` /
  `calculated_by_mita`) and user lines their `replaces`; `changes` lists what
  differs from a saved plan; since 2.13.2 a user line named like a MITA line is
  that line (below). The draft token is `bd2_…` (AES-SIV, bound to the user)
  when it carries lines; `bd1_` otherwise, as before.
* `save_monthly_budget`: saves exactly the reviewed plan and the lines'
  `replaces`; returns `set_by_you`.
* `add_transaction`, `add_transactions` items, `update_transaction`:
  `budget_line` (name or `my:` id) instead of `category` records the expense
  against the user's line. Recording under a standard category while the user
  has lines adds a note naming them.
* `get_budget_status` and the calendar lines carry `source`.
* `get_spending_history` and `list_transactions` asked for a category count the
  user's own line that takes its place, by a code ("groceries"), MITA's name
  ("Fuel") or the line's own name ("Cigarettes"); an overview shows the two as
  one row. Until 2026-12-23 they answered from MITA's category alone. A line
  that covers more than the category asked for is named in a note, never split.

## What the amount is (2.13.2, 2026-12-23)

"Matcha, $5 every working day" and "matcha, $115 a month" are the same money in
December 2026 and not in January 2027. The user means one of two things:

| | `amount_is` | A new month |
|---|---|---|
| A limit for every month | `monthly_limit`, with `amount` | The same amount |
| What the purchases cost | `purchases`, without an amount: the price and the days are in `spending_patterns` | Counted again: 23 purchases in December, 21 in January, 20 in February |

* **MITA never chooses.** An amount that is exactly what this month's purchases
  cost, while another month would cost something else, is kept and asked about
  once (`warnings`, or `carried_over.question` in a new month). An amount that is
  something else than the purchases is a limit and nothing is asked. Where every
  month costs the same (four times a month, on the 15th) there is nothing to ask.
* The answer is saved with the plan (`plan_json["_mita_amount_v1"]` on the line's
  rows) and goes on with the line into later months. No migration.
* `purchases` needs a price and days, and a purchase in the month. An `amount`
  sent with it has to be what they cost; otherwise MITA asks which is right.
* "Make it a limit", said about a month that costs something else than the one
  before, needs the amount: MITA names both.
* MITA's own lines (coffee, groceries) with a price and days always count their
  purchases. "Coffee, no more than $115 a month" is a line of the user's own with
  a limit.

## One spending, one line (2.13.2)

A budget once held $200.00 for the user's "Fuel" beside MITA's own Fuel, and an
expense recorded as fuel used only one of them. In a preview:

| The user's line | What MITA does |
|---|---|
| Has exactly the name or the code of one of MITA's lines ("Fuel", "groceries") | It is that line; MITA leaves its own out and says so once |
| Has `replaces` | That decides, also against the name |
| Is a word for several lines ("Food", "Transport", "Gas", "Shopping", "Insurance") | Both stay; MITA asks which ones it covers |
| Is one of two lines of their own for the same line of MITA's | Both stay; MITA asks |
| Has the name of a regular payment due this month, or of the rent or the mortgage | Refused: the money is in the budget already. Link the expense, or give the line another name |
| Is "Savings" beside a savings target | Refused, for the same reason |
| Is of the same kind as a payment, under another name | Kept; MITA asks once whether it is the same money |

MITA's own suggestion with the very name of a payment due this month is left out,
and `assumptions` says so. A name in another language is not interpreted: ChatGPT
sends `replaces`. A saved plan that has such a double keeps it until the user
saves the month again.

## Deploy

`0040` (new table only) from the operator machine, then the `mcp_budget_lines`
grant in `scripts/mcp/mcp_service_role.sql`, then MCP 2.4.0. Rollback: re-pin
2.3.0 (it ignores the table); `alembic downgrade 0039` drops it — the lines
stay in plans and ledger as amounts, only `replaces` is lost.

## Post-submission (not in this change)

* Re-timing a user line's overspend within its own later days (today it stays
  on the day; the monthly total is right).
* The app (mobile) showing user lines by label and recording against them;
  the app's "Auto redistribution" switch (it sends `auto_redistribution`, the
  API stores `redistribution_enabled`, nothing reads it); the batch
  redistributor (not scheduled anywhere) does not know user lines.
* A "set by you" tag in the calendar widget (the data carries `source`).
* Editing one line without rebuilding MITA's lines (today a preview rebuilds
  MITA's part from the stated facts, as it always did).
* `list_transactions` filter by user line.
