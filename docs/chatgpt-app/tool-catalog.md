# MITA in ChatGPT — tool catalog (2.14.0, 30 tools)

From the live tool list (`app/mcp/tools`), checked against 2.14.0 on
2026-12-25; the semantics column is pinned by
`tests_mcp/test_tool_contract.EXPECTED`. Every tool: identity from
the OAuth token only, undeclared arguments rejected, `openWorldHint` false,
"MITA cannot initiate, execute or facilitate payments or money transfers" in
its description, and an output schema. Every category in a result comes with
`category_label`, MITA's one display name for it (`app/mcp/categories.py`).

**Confirmation.** ChatGPT asks the user before write tools; `destructiveHint`
(overwrite, delete, or a send that cannot be taken back) makes that an
explicit approval. Justifications per tool: `review/annotation-justifications.md`. The tools themselves
add their own guards: corrections need the expense's `ref`, a budget is saved
only from a signed preview, feedback only on explicit request.

## Read (`readOnlyHint` true — run in a READ ONLY transaction)

| Tool | Purpose | Inputs | Scope |
|---|---|---|---|
| `get_profile` | which MITA account is connected: opaque id, display name (when set), masked e-mail — exactly OpenAI's profile schema (`openai/profile` tool; since 2026-10-27 no currency/timezone: those are in `get_setup_status`) | — | profile:read |
| `get_setup_status` | what MITA already knows, what is missing, plan/records counts, next step; since 2.7.0 `spending` (how the user buys, line by line; lines without a stated pattern; MITA lines that do not apply) and the optional step `describe_spending`; since 2.8 `onboarding` (derived stage, preliminary/personalized readiness, topic states, next and optional questions — a returning user is never asked again) and `region` (the confirmed country and its source, the regional switch, ChatGPT's approximate country only as a suggestion); since 2.13.2 a note names what the user described that this month's saved plan does not hold, and the next step is `review_budget` when the plan asks for more than the income (`income_shortfall`) | — | profile:read |
| `get_financial_summary` | one month: income stated, plan, spent, remaining, top 3 categories; since 2.13.2 `left_to_spend` and `income_shortfall` (below) | year, month | finance:read |
| `list_transactions` | expenses for a range with opaque `ref`s; keyset paging (`next_cursor`) | start_date, end_date, category, merchant, limit, cursor | finance:read |
| `get_spending_breakdown` | spending by category for a range | start_date, end_date | finance:read |
| `get_budget_status` | plan vs actual per category; today's figures; since 2.13.2 spending the budget has no line for is `unplanned_spending` with no source and no percentage, whatever money other budgets covered it with; `left_to_spend` and `income_shortfall`; since 2.14.0 the one amount to give for a budget is `available`, with its `limit` and `adjustment` (limit − spent + adjustment = available), and `used_elsewhere_say` says once why the budgets have less than their own amounts | year, month | finance:read |
| `get_budget_forecast` | month-end projection at the current pace; safe daily amount, never counting money set aside for savings, goals or investments (`savings_set_aside`) or the money the month's bills still need (`commitments_reserved`, since 2026-10-25); since 2.13.2 never more than the monthly income leaves (`not_covered_by_income`), and never `on_track` with an `income_shortfall`; since 2.14.0 `average_from_today` (what is left ÷ `days_left`, today included) beside `safe_daily_limit` (the same money ÷ the days after today), a budget's pace counts the days its plan covers (a plan's first two days give none), and a note names the bills already paid that are in `status` and the projection | year, month | finance:read |
| `get_recurring_expenses` | scheduled obligations and expenses marked recurring (never inferred); since 2.7.0 each saved payment's `obligation_ref` and this month's due dates with what linked expenses paid | — | finance:read |
| `get_goals` | savings goals with deterministic projection (goals cannot be changed from ChatGPT) | status | finance:read |
| `get_spending_history` | up to 12 local months, per-category totals, completeness, trend (≥ 3 complete months) | months, category, end_month | finance:read |
| `get_financial_climate` | compact factual overview: averages, pace vs earlier months, plan adherence, late-month share, obligations, goals | months | finance:read |
| `get_regional_context` | 2.8: official statistics for the user's confirmed country from MITA's own copy (no live lookup) — consumer price inflation by category (Eurostat HICP for EU/EFTA/candidates, OECD CPI elsewhere), price levels vs the EU average (Eurostat PPP), household spending shares (Eurostat HBS), yearly inflation (World Bank), and since M3 the average EUR per kWh households pay for electricity and gas (Eurostat, half-yearly; `topic=prices`); each with source, period, unit, licence, limitation and `stale`; since 2.9 `spending_references` (topic household_spending or none): what households in the country spend a month on food at home, clothing, home energy and fuel, per adult or as a household range, in the user's own currency only, low confidence, or `insufficient_data` with a reason (`regional-recommendations.md`); `no_country` / `turned_off` / `unavailable` | topic, category | finance:read |
| `preview_monthly_budget` | a budget draft from stated facts and MITA's engine, keeping the user's own budget lines exactly (`budget_lines`: their label and amount, and which MITA lines they `replace`; `source: set_by_you`) and allocating only the money left; since 2.7.0 each saved payment on its own line and every line laid out by how the user buys (`spending_patterns` overrides; planned purchases on real dates, flexible budgets with daily guidance, `not_applicable` MITA lines left out); a plan over the income is refused with every part named (since 2.12 a savings goal too: it is never lowered to fit); since 2.9 each line's `recommendation` (evidence order: the user's amount, their history, a stated pattern, a verified local price — none exists —, a national reference, MITA's rules; never applied) and a `recommendations` summary; since 2.12 `personalization.save_needs_choice` while a required topic is unknown, and averages only with `include_averages`; since 2.13 `schedule_changes` (each line whose dates or frequency differ from the saved plan, with one sentence; a bill only when its own dates moved), `carried_over` (the user's own lines this month continues, with one question about the unclear ones) and `only_this_month` on a budget line (a one-time cost); since 2.13.2 `described_not_budgeted`: what the user described that has no amount yet, each with its question (`remove_lines` answers "no"; what is a saved payment is named as that in `assumptions`), `amount_is` on a budget line (`monthly_limit`: the same amount every month; `purchases`, without an amount: what each month's own purchases cost, from the price and days in `spending_patterns`; asked about when an amount can be either), and one line for one spending (a line of the user's own with exactly the name of one of MITA's is that line; a word for several lines or a payment of the same kind is asked about; the name of a payment that is due, or "Savings" beside a savings target, is refused); since 2.14.0 it says which other spending will count on a budget whose name does not say so ("Art fair (Entertainment)"), or no longer will; returns a signed `draft_token`; **saves nothing** | month, budget_lines, remove_lines, spending_patterns, include_averages | finance:read |
| `get_calendar_month` | the month as data, date by date: what is scheduled on each date (planned purchases and bills due — a flexible budget is a monthly limit on no date, since 2.10.0), its spending and state, budget lines in groups (commitments / set aside / everyday), saved bills by date with their state (paid — from linked expenses only, since 2.7.0 — / overdue / due today / upcoming / later), planned purchases and flexible guidance (since 2.7.0) and `reminders` (bills due within 5 days, today or overdue), a summary with what is left to spend; since 2.11 `suggestions` (what to spend on which date, from the user's words or records), since 2.12 `windows` (spending periods) and `today_summary`, averages only with `include_averages`; since 2.13.2 a line's `spending_type` `unplanned` for spending with no budget line (`legacy` is only a line of a month laid out before 2.7.0); since 2.14.0 `highlights` (what matters now, one row per budget, at most one question), `ahead` (today, tomorrow, the rest of the week, the next bills, purchases and paydays), each budget's `limit`, `available`, `adjustment` and `also_counts`, `summary.used_elsewhere_say` and `income_say`, `average_from_today` with `days_left`, and per date what is `still_to_come`, what was `paid_here` though planned for another date, and `moved_by_payments`; callable by the calendar component | year, month, include_averages | finance:read |
| `get_spending_now` | the one answer to "how much can I spend today?": today's periods and suggested purchases with the date each has to last until, what is held for bills, savings and ended periods; without a saved plan only what was spent (since 2.12); since 2.14.0 `average_from_today` beside `average`, both only when the user asks for an average | include_average | finance:read |
| `review_recurring_expense` | what correcting one saved payment would change (confirm, correct, changed from a date, stopped from a date, not mine, undo), before and after, with a sealed `review_token`; **stores nothing** (since 2.12) | obligation_ref, action, amount, name, day_of_month, effective_from | finance:read |
| `show_financial_calendar` | **the only tool bound to a UI component**: shows the interactive calendar (`ui://mita/financial-calendar-v10.html` since 2.14.0: what is left to spend, what each budget still has, what is coming, two weeks or the whole month, the picked date; earlier addresses v9, v8, v7 and v5 serve the same component); figures from the account, never from arguments; short view for the model, the month for the component (`_meta`) | year, month, focus_date, category | finance:read |

**A budget the income does not cover (2.13.2).** `income_shortfall` is not null
when the month's saved budget asks for more than the monthly income on file: the
income fell, a payment grew, a goal was added. It holds what the budget asks for,
what is missing, how much of that a new preview finds by itself (MITA lowers only
its own suggestions) and how much only the user can find, a sentence to say first
and a question. It is in the budget, the calendar, the forecast, the summary,
`get_spending_now`, `get_setup_status`, and in the answer of every tool that
changes an income, a payment or a goal. `left_to_spend` is the one figure of
money left, and the budgets' `available` amounts never add up to more (below).
Rule and examples: `release-2.13.2/README.md`, section 5.

**One amount for each budget (2.14.0).** `limit` is what the budget said, `spent`
what was spent on it, `available` what can still be spent: that is the figure to
give. `adjustment` is the difference: below 0, what other spending, the bills or
the income took from it; above 0, what other budgets cover. The reason is said
once for the month (`used_elsewhere_say`: "Easel went €3.00 over, so your other
budgets have €3.00 less to spend."), with the figures behind it in
`used_elsewhere_because`. `remaining` stays as it was, the budget's own rest: it is
not the amount to give. `available` is null for a bill, money set aside and a month
that has ended. Rule and examples: `release-2.14/README.md`.

## Write

| Tool | Purpose | Destructive | Idempotent | How retries are safe | Scope |
|---|---|---|---|---|---|
| `update_financial_profile` | save stated income (since 2.13.2 also 0, when the user has none), currency, timezone, household size, savings target; since 2.8 the confirmed country (ISO code; never a city, address or coordinates), income regularity, pay frequency and days, minimum monthly income for variable income, the regional switch and `setup_answers` (`none` / `described` / `skipped`); since 2.11 `children_under_14`; since 2.12 the US state and, only if the user wants, the household's yearly income before tax (`forget_household_gross_annual_income` removes that income alone; since 2.13.1 `forget_us_state` removes the state alone, never together with a new `us_state`) | yes (overwrites; forgets on request) | yes | same values, or nothing left to forget → `unchanged` | finance:write |
| `save_spending_patterns` | save how the user buys for each line: planned (frequency + days), flexible, or a MITA line that does not apply; never changes a saved plan (`plans_to_review`, since 2.13.2 also a plan without a budget for a line described here); asks at once for the price or amount MITA cannot budget without — since 2.7.0 | yes (overwrites a line's pattern) | yes | same patterns → `unchanged` | finance:write |
| `add_transaction` | record one expense, under a category or a budget line (`budget_line`: one of the user's own, since 2.13.2 also MITA's Coffee or Flights when the month's budget has it), or as the payment of a saved payment (`obligation_ref`, since 2.7.0: the only thing that pays a bill); since 2.14.0 every recorded expense names the user's own budget it came out of (`counts_on`), and a note says it when the budget has another name | no | yes | `idempotency_key` → `already_recorded` | finance:write |
| `add_transactions` | record up to 25 expenses, all or nothing | no | yes | `idempotency_key` | finance:write |
| `update_transaction` | correct amount/category/date/merchant of one expense (`ref`); link it to the saved payment it paid (`obligation_ref`, `""` unlinks) | yes | yes | same fields → `unchanged` | finance:write |
| `delete_transaction` | soft-delete one expense (`ref`) | yes | yes | second call → `already_deleted` | finance:write |
| `save_monthly_budget` | save exactly the reviewed draft (`draft_token`); may replace the month's plan; since 2.12 a preliminary plan only with the user's choice (`preliminary_confirmed`) | yes | yes | same draft → `already_saved` | finance:write |
| `set_spending_windows` | the user's answer about the spending periods of one budget line this month: accept MITA's proposal, their own periods, a limit with no dates, reject, reset; never the line's money (since 2.12) | yes (overwrites the earlier answer) | yes | same answer → `unchanged` | finance:write |
| `apply_recurring_expense_review` | apply exactly the correction `review_recurring_expense` showed (`review_token`); deletes nothing, never counts as a payment; undo restores it (since 2.12) | yes (overwrites or cancels a saved payment) | yes | `idempotency_key`; a stale review is refused | finance:write |
| `add_recurring_expense` | save a repeating obligation with a computed next due date | no | yes | `idempotency_key` | finance:write |
| `create_savings_goal` | create a goal with the user's exact title; a target date sets the monthly amount aside; the goal cannot be changed afterwards | no | yes | `idempotency_key` | finance:write |
| `submit_feedback` | send the user's feedback to the MITA team (explicit request only) | yes (a sent message cannot be taken back; since 2026-10-27) | yes | `idempotency_key` | feedback:write |
| `set_usage_analytics` | turn usage statistics on/off (off deletes linked usage data) | yes | yes | same value → same state | profile:write |

`idempotentHint` is true for the create tools only because their arguments
include an `idempotency_key`: calling again with the same arguments has no
further effect (`app/mcp/idempotency.py`). The key is scoped by user,
operation and the hashed ChatGPT conversation; the same key with different
data is refused; nothing is ever deduplicated by content.

## UI component (MCP Apps)

`show_financial_calendar` carries `_meta.ui.resourceUri` (and ChatGPT's alias
`openai/outputTemplate`); `get_calendar_month` and `list_transactions` declare
`_meta.ui.visibility: ["model", "app"]` so the component may call them through
the host. The component is read-only, loads nothing and connects nowhere
(empty CSP allowlist). Details: `financial-calendar.md`.

## Never offered

Transfers, payments, trading, bank connections, receipt-image upload or OCR,
changing or deleting a goal (no monthly contribution, target date or added
money after creation) or an obligation, deleting the account (in the app only),
another user's data, raw analytics.
