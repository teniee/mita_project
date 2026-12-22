# Tool annotation justifications (MCP 2.13.1: the same 30 tools and values as 2.12.0)

OpenAI's guidelines say annotation justifications are no longer required,
while the submission-error list still has `justification_required`, and since
2026-11 lists "a justification for each value on every MCP tool" among the
final-submission checks (re-read 2026-11-17; release checklist G3-34, G3-36).
Re-diffed against `tests_mcp/test_tool_contract.EXPECTED` on 2026-11-17. If the portal asks, paste the text
below. The values are the server's own (`tests_mcp/test_tool_contract.EXPECTED`);
a justification never overrides them (developers.openai.com/plugins/deploy/app-review).

Facts that hold for every tool:

* **openWorldHint false**: every tool works only on the signed-in user's own
  MITA account (identity from the OAuth token; no tool accepts a user, e-mail
  or account argument). No tool reaches the public internet, a third party or
  an arbitrary recipient.
* **Read tools** run inside a database transaction set `READ ONLY` that is
  always rolled back; they create, change and delete nothing. Like every call,
  they are counted in MITA's own operational statistics (pseudonymous only
  for users who opted in); that is not a change to the user's data.

## Read tools — readOnlyHint true, destructiveHint false, openWorldHint false

| Tool | readOnlyHint true because |
|---|---|
| `get_profile` | Returns the connected profile's opaque id, display name and masked e-mail. |
| `get_setup_status` | Reports which profile facts are saved and what is missing, and the derived onboarding stage; reading ChatGPT's approximate location stores nothing. |
| `get_financial_summary` | Totals one month from the user's recorded expenses and saved plan. |
| `list_transactions` | Lists the user's own recorded expenses for a date range. |
| `get_spending_breakdown` | Totals the user's expenses by category. |
| `get_budget_status` | Compares the saved plan with recorded spending. |
| `get_budget_forecast` | Computes a month-end projection and the safe daily amount from saved data. |
| `get_recurring_expenses` | Lists the user's saved regular payments. |
| `get_goals` | Lists the user's savings goals with a deterministic projection. |
| `get_spending_history` | Aggregates up to 12 months of the user's expenses. |
| `get_financial_climate` | Summarizes the user's recent months from saved data. |
| `get_regional_context` | Reads MITA's own stored copy of official statistics for the user's confirmed country; calls no provider and changes nothing. `openWorldHint` false: a bounded catalog MITA ingests on a schedule, not a web search. |
| `preview_monthly_budget` | Computes a budget draft and returns a signed token holding only the month and a digest; nothing is stored. Saving is a separate, destructive tool (`save_monthly_budget`). |
| `get_calendar_month` | Returns the month date by date from saved plan rows and expenses. |
| `show_financial_calendar` | Renders the calendar component from the same read query; takes no figures as arguments. The component itself can call only `get_calendar_month` and `list_transactions`. |
| `get_spending_now` | The one answer to "how much can I spend today?": reads the same calendar month as `get_calendar_month` (the periods open today, the purchases dated today, bills and savings held) inside a read-only transaction; stores nothing, not even MITA's proposed periods. (2.12) |
| `review_recurring_expense` | Shows what correcting one saved regular payment would do (before/after, this month's dates and amounts, what the saved plan still holds) and returns a sealed token naming that exact change; nothing is stored. Applying it is a separate, destructive tool (`apply_recurring_expense_review`). (2.12) |

## Write tools — readOnlyHint false, openWorldHint false

| Tool | destructiveHint | Why |
|---|---|---|
| `update_financial_profile` | **true** | Overwrites the previous value of each field sent (income, currency, timezone, household size, savings target; since 2.8 also the confirmed country, the income schedule, the regional switch and setup answers — "skipped" for the region clears the stored country and, since 2.13.1, the US state and the household's yearly income that belong to it). On the user's request it deletes one optional US fact: the household's yearly income (`forget_household_gross_annual_income`) or, since 2.13.1, the state (`forget_us_state`); asking twice changes nothing. Only what the user stated or asked for is sent. It does not change a saved budget. |
| `save_spending_patterns` | **true** | Overwrites the earlier spending pattern of each line sent (how the user buys for it: on known days, flexible, or a MITA line that does not apply); only what the user stated is sent. It never changes a saved monthly plan — the user previews and saves a month to apply it. Saving the same patterns again changes nothing. |
| `add_transaction` | false | Inserts one new expense; nothing the user entered is deleted or overwritten. MITA then recomputes this month's **derived** layer, its automatic redistribution: the visible daily amounts of other lines. That layer is never stored as the user's plan. It is rebuilt from the reviewed base plan and the ledger on every change (`rebuild_month_plan`), so it holds no information of its own that could be lost. Deleting the expense yields exactly the earlier figures. An `idempotency_key` makes a retried call a no-op. (Open owner decision G3-44: keep false on this basis, recommended, or mark it destructive and accept a confirmation on every expense.) |
| `add_transactions` | false | Same as `add_transaction` for up to 25 new expenses, all or none. |
| `update_transaction` | **true** | Overwrites fields of an existing expense, identified by its opaque reference, including which saved regular payment it paid (`obligation_ref`; an empty string removes the link). |
| `delete_transaction` | **true** | Removes an expense from every total (soft delete; there is no undo tool). |
| `save_monthly_budget` | **true** | Replaces the month's saved plan with the reviewed draft, only if the draft is still unchanged. |
| `add_recurring_expense` | false | Creates a new saved regular payment; nothing existing is changed. It records no expense, and MITA never turns it into one: it is paid only by an expense the user links to it (the legacy scheduled-expense processor works only on rows made in the mobile app; `scheduled-obligations-safety.md`). |
| `apply_recurring_expense_review` | **true** | Overwrites or cancels the user's own saved regular payment exactly as `review_recurring_expense` showed it and the user confirmed: correct its terms, end it from a date (a successor starts for a change), cancel it as not theirs, or undo the latest correction. It never deletes a payment, an expense or a link, and refuses if the payment changed after the review; an `idempotency_key` makes a retried call a no-op. (2.12) |
| `set_spending_windows` | **true** | Overwrites (or, with `reset`, deletes) the user's own earlier answer about the spending periods of one budget line this month — accept MITA's proposal, their own periods, a limit with no dates, or reject. It never changes the line's money or the saved plan, records no expense and creates no payment; the same answer sent again changes nothing (`unchanged`). (2.12) |
| `create_savings_goal` | false | Creates a new goal; with a target date it adds that goal's own set-aside rows to the remaining days of the current month. No existing goal or plan line is overwritten. |
| `submit_feedback` | **true** | Sends the user's own words to the MITA team; a sent message cannot be taken back. Only on the user's explicit request, after confirming the wording. The recipient is fixed (MITA's team, stored in MITA's database), so openWorldHint stays false. |
| `set_usage_analytics` | **true** | Turning statistics off deletes the usage records already linked to the user. |

`idempotentHint` is true for every tool: read tools change nothing; the
create tools take an `idempotency_key` (same key and arguments → no further
effect); updates, deletes and saves of identical values report `unchanged`,
`already_deleted` or `already_saved`.
