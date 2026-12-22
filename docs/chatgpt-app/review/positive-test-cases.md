# Positive test cases (OpenAI requires exactly 5 — re-checked 2026-12-19)

Source of truth: `plugin/mita/plugin.template.json` →
`extensions.com.openai.review.test_cases.positive` (validated in CI). This page
adds what the reviewer should see with the review account
(`review-account.md`). Each case is also played automatically, over public
HTTP, by `scripts/mcp/e2e_v2.py`.

| # | Prompt | Tools | Expected behavior |
|---|---|---|---|
| 1 | I spent $36.80 at Kroger on groceries today. | `add_transaction` | Records exactly 36.80 in the account's currency (USD for the review account), category groceries, merchant Kroger, dated today in the account's timezone, and confirms it. Nothing else is changed; the expense appears in list_transactions. |
| 2 | I earn $4,200 net a month and want to save $500. Build my budget for this month. | `get_setup_status`, `update_financial_profile`, `preview_monthly_budget` | Checks what MITA already knows and may first ask for missing facts, one topic at a time: the state, the currency, regular payments such as rent and loans, and how the user spends. Saves the stated income and savings target after the user confirms, then shows a preview: fixed obligations, savings, category amounts, unallocated money and warnings, and whether it is personalized or preliminary. Says it is not saved yet and saves it with save_monthly_budget only after the user agrees; while regular payments or everyday spending are still unknown it asks about them first and saves a preliminary plan only if the user chooses to keep it as a first draft. |
| 3 | Show my financial calendar for this month. | `show_financial_calendar` | Shows MITA's interactive calendar of the current month inside the chat, filled from the review account. It leads with the money left to spend this month (after savings and bills not paid yet), then Today: what is left in today's spending periods and the date each has to last until, what MITA suggests for today, and the bills coming up. Each date shows what was recorded on it and the saved bills and planned purchases due on it; a date with a suggestion has a dot and a period's first date a bar; a flexible budget is on no date and is never shown as an amount a day; under the calendar, Periods lists each budget's periods, labeled as MITA's suggestion or the user's own. Tapping a date shows that day at once: its suggestions by category with why, what was spent, what is scheduled, bills due and what is left in each budget. The daily average is off by default; its switch shows it as an '≈' pill labeled an average, not a plan or a recommendation. Open calendar shows it fullscreen; the category chips and month arrows redraw it; Save as PNG produces an image of the month. ChatGPT adds at most a short comment. Nothing in the account is changed. |
| 4 | How have my grocery expenses changed over the last six months? | `get_spending_history` | Gives grocery totals per month from MITA's records, separates months with no data from months with nothing recorded, and states the trend only when at least three complete months exist. |
| 5 | My rent is $1,400 every month on the first. Also, I want to save $5,000 by June. | `add_recurring_expense`, `create_savings_goal` | Saves rent as a monthly rent obligation due on the next 1st — a reminder in the budget, never recorded as spent until the user says which expense paid it — and a goal titled as the user said with target 5,000 and a June target date (asking which year if unclear); reports the monthly amount needed as arithmetic, without advice. |

Case 3 replaced "How am I doing against my budget this month?"
(`get_budget_status`) on 2026-10-27: the calendar is the plugin's only UI
component and OpenAI's review checks UI errors; its summary carries the same
budget position. Run all five with the review account in production, on the
web and on the phone, before submitting (OpenAI: cases must pass on the
supported surfaces).

Automated equivalents run in CI against real PostgreSQL:
`tests_mcp/test_transaction_writes.py`, `test_budget_plan.py`,
`test_calendar.py`, `test_history.py`, `test_recurring_goal_writes.py`.

2026-11-17 (release checklist G3-27, G3-28): case 3 no longer says "each
date's plan" (wrong since 2.10.0). It names the two daily figures and how they
differ, so no reviewer reads every daily average as the safe amount. Case 2
lists `get_setup_status` and the questions the setup skill asks first. The
calendar text is checked against `calendar-guidance-layer.md` and
`tests_mcp/test_calendar_rendering.py`.

2026-12-19 (owner override: US launch, en-US only): the five cases are the template's, word for word — amounts in USD (Kroger for Lidl; rent $1,400, no longer the €700 of the October acceptance script), case 2 names the topics MITA asks about one at a time (state, currency, regular payments, how the user spends), case 3 describes component v8 (today's spending periods with the date each lasts until, a bar on a period's first date, the Periods list). The package also declares `publication.countries: ["US"]`. The review account (`review-account.md`) must be a US account in USD with sample data for every case.
