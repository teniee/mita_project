# Positive test cases (OpenAI requires exactly 5 — re-checked 2026-11-17)

Source of truth: `plugin/mita/plugin.template.json` →
`extensions.com.openai.review.test_cases.positive` (validated in CI). This page
adds what the reviewer should see with the review account
(`review-account.md`). Each case is also played automatically, over public
HTTP, by `scripts/mcp/e2e_v2.py`.

| # | Prompt | Tools | Expected behavior |
|---|---|---|---|
| 1 | I spent €36.80 at Lidl on groceries today. | `add_transaction` | Records exactly 36.80 in the account currency, category groceries, merchant Lidl, dated today in the account's timezone; confirms it; nothing else changes. `list_transactions` then shows it. |
| 2 | I earn €2,500 net a month and want to save €400. Build my budget for this month. | `get_setup_status`, `update_financial_profile`, `preview_monthly_budget` | Checks what MITA knows and may first ask for missing facts (currency, regular payments — the setup skill asks for regular payments before any budget). Saves income and savings target after the user confirms. Shows a preview — fixed obligations, savings, category amounts, unallocated money, warnings — and says whether it is personalized or preliminary, and that it is not saved. Saves it with `save_monthly_budget` only after the user agrees. |
| 3 | Show my financial calendar for this month. | `show_financial_calendar` | MITA's interactive calendar of the current month in the chat (inline; **Open calendar** for fullscreen). **On a date:** what was recorded on it, and the saved bills and planned purchases due on it. A flexible budget is on no date. **Summary:** left to spend, spent, savings kept, and **"Safe to spend, on average"** = left to spend ÷ the days after today (the figure `get_budget_forecast` gives). **Separately**, today and each date ahead carry an **≈** pill: the average left per day in the flexible budgets = what they have left ÷ the days left, today included, never more than the safe average. It is labelled an average, not a plan or a recommendation, so it is generally **not** equal to the safe average, and the **Daily average** switch hides it. A date lists its expenses; category chips and month arrows redraw it; **Save as PNG** gives an image of the month. ChatGPT adds at most a short comment; nothing changes in the account. |
| 4 | How have my grocery expenses changed over the last six months? | `get_spending_history` | Grocery totals per month from MITA's records; months before the first record marked as no data; a trend only with at least three complete months. |
| 5 | My rent is €700 every month on the first. Also, I want to save €5,000 by June. | `add_recurring_expense`, `create_savings_goal` | Rent saved as a monthly obligation due on the next 1st. It is a reminder in the budget, never recorded as spent until the user says which expense paid it. A goal with the user's title, target 5,000 and a June date (asking the year if unclear); the monthly amount needed stated as arithmetic, no advice. |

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
