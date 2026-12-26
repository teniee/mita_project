# Positive test cases (OpenAI requires exactly 5 — re-checked 2026-12-22)

Source of truth: `plugin/mita/plugin.template.json` →
`extensions.com.openai.review.test_cases.positive` (validated in CI). OpenAI:
"Include the scenario, user prompt, expected tools, and expected result. Run
each case using the test account before submitting." `tests_mcp/
test_review_account.py` checks that this page has the package's words and
plays all five on the account of `review-account.md`.

| # | Prompt | Tools | Expected behavior |
|---|---|---|---|
| 1 | I spent $36.80 at Kroger on groceries today. | `add_transaction` | Records exactly 36.80 in the account's currency (USD for the review account) as groceries, merchant Kroger, dated today in the account's timezone, and confirms it. It counts on the account's Groceries budget. Nothing else is changed; the expense appears in list_transactions. |
| 2 | I earn $4,200 net a month and want to save $500. Build my budget for this month. | `get_setup_status`, `update_financial_profile`, `preview_monthly_budget` | Checks what MITA already knows. The review account has everything a budget needs; for a new account MITA first asks for missing facts, one topic at a time: the state, the currency, regular payments such as rent and loans, and how the user spends. Saves the stated income and savings target after the user confirms, then shows a preview: fixed obligations, savings, category amounts, unallocated money, what differs from the plan already saved, and whether it is personalized or preliminary. Says it is not saved yet and saves it with save_monthly_budget only after the user agrees. While regular payments or everyday spending are unknown, it saves a preliminary plan only if the user chooses to keep it as a first draft. |
| 3 | Show my financial calendar for this month. | `show_financial_calendar` | Shows MITA's interactive calendar of the current month inside the chat, filled from the review account. At the top: the amount "left to spend through" the last day of the month, after bills and savings, said to be the budget and not a bank balance; what was spent; and what is kept apart for bills and savings. Then "MITA suggests": up to three budgets, each with one amount and the date it is for or has to last until. Tapping a budget shows how its amount comes about, and a "View all" button lists the other budgets. Then "Coming up": the next bills and planned purchases. Then the dates, each with a mark for what it holds and a key that names the marks. A narrow card opens on two weeks, and "Whole month" shows the rest. A budget with no days named is on no date and is never shown as an amount a day. Tapping a date shows that day under the dates. "Open calendar" shows the month full screen with amounts, category filters, month arrows, budgets, their periods and bills. Its "Daily average" switch is off by default and shows an '≈' figure labeled an average, not a recommendation. "Save as PNG" makes an image of the month. ChatGPT adds at most a short comment. Nothing in the account is changed. |
| 4 | How have my grocery expenses changed over the last six months? | `get_spending_history` | Gives grocery totals per month from MITA's records, separates months with no data from months with nothing recorded, and states the trend only when at least three complete months exist. |
| 5 | My rent is $1,400 every month on the first. Also, I want to save $5,000 by June. | `add_recurring_expense`, `create_savings_goal` | Saves rent as a monthly rent obligation due on the next 1st — a reminder in the budget, never recorded as spent until the user says which expense paid it — and a goal titled as the user said with target 5,000 and a June target date (asking which year if unclear); reports the monthly amount needed as arithmetic, without advice. |

## The figures with the review account

Played in this order on **January 20, 2027**, on the account as
`review-account.md` says to enter it. On another day the dates and the split of
what is left change, the rules do not.

| # | What MITA answers |
|---|---|
| 1 | $36.80 recorded for January 20, Kroger, on Groceries. Spent this month: $502.30. Groceries: $178.65 left of $400.00. |
| 2 | A preview, not saved. The one change against the saved plan is savings, $300.00 → $500.00. Saved bills $380.99, the user's five budgets $970.00, not planned $2,349.01. Personalized; no question is open. |
| 3 | $562.70 left to spend through January 31, 12 days left. $407.30 of $970.00 spent, $36.80 of it today. Kept apart: $285.99 for bills, $300.00 for savings. MITA suggests, in this order: Gas $27.34 through January 20; Groceries $100.00 on Wednesday, January 27; Dining out $161.95 left; behind "View all 5 budgets" Clothing $85.10 and Entertainment $55.00. Tapping Groceries shows the whole budget: $178.65 left, $78.65 of it on no date, because the purchases of earlier Wednesdays cost less than planned. Coming up: car loan $270.00 on the 26th, StreamFlix $15.99 on the 28th. Car insurance, $95.00, was paid on the 18th. The plan is still the saved one: case 2 saved nothing. |
| 4 | August $341.20, September $352.60, October $358.45, November $371.80, December $386.25, January so far $221.35. December is 8.5 % above the average of the four months before it, $356.01. |
| 5 | Rent $1,400.00 a month, first due February 1, 2027: nothing of it is held in January. A goal of $5,000.00 by June 30, 2027: $945.34 a month would be needed, stated as arithmetic. |

Run all eight cases on a second account built the same way before submitting,
on the web and on the phone (OpenAI: cases must pass on the supported
surfaces). They change the account: case 5 leaves a goal that ChatGPT cannot
delete.

## Why these five

* Case 3 replaced "How am I doing against my budget this month?"
  (`get_budget_status`) on 2026-10-27: the calendar is the plugin's only UI
  component and OpenAI's review checks UI errors; its summary carries the same
  budget position. The text above describes calendar v10 (2.14.0, since
  2026-12-25), and a test checks that every title and button it quotes stands
  in the component.
* The amounts are in US dollars since 2026-12-19 (US launch); the package
  declares `publication.countries: ["US"]`.
* Case 1 is recorded under MITA's category or on the account's own Groceries
  budget, whichever ChatGPT chooses. Case 4 adds both up: until 2026-12-23 it
  lost the expenses recorded on the user's own budget
  (`tests_mcp/test_category_accounting.py`).

Automated equivalents also run in `tests_mcp/test_transaction_writes.py`,
`test_budget_plan.py`, `test_calendar.py`, `test_history.py`,
`test_recurring_goal_writes.py`, and over HTTP in `scripts/mcp/e2e_v2.py`.
