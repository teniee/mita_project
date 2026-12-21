# MITA 2.12.0 — the defects of the 2026-12-18 brief, reproduced first

Each defect is a fictional account driven through the real MCP tools
(`tests_mcp/test_release_212_defects.py`, written BEFORE its fix, commit
`efbba33b`). Re-run on 2026-12-19 against a worktree of the snapshot
`10df1ea` (the file copied in, the local test database at 0047 — additive,
ignored by that code): **10 failed, each on its own assertion**. On the
release branch they pass (full `tests_mcp` on `8f731eb9`: 1,149 passed).

| # | Defect (brief) | Test | On `10df1ea` | Fixed by |
|---|---|---|---|---|
| D-1 | An old plan skipped the setup questions (§3) | `test_an_old_plan_is_not_a_finished_setup` | `next_questions: []` with a plan from November | only THIS month's plan establishes a user; `setup_state_out` (849220f7, 87aa6cc9) |
| D-1 | A preliminary plan read as a bare "ready" (§3) | `test_a_preliminary_plan_is_never_a_bare_ready` | no readiness beyond `*_set` flags | `state.readiness` / `stop_reason` (849220f7) |
| D-2 | No history, no dates: every line held, no visible period (§3, C1) | `test_no_history_still_gives_visible_proposed_windows` | 1,517.50 held, `days: []` | MITA's proposed periods (4edff83e, 3b116fad) |
| D-4 | No plan and spending read as −360.00 (§3, C5) | `test_no_plan_and_spending_is_no_false_minus` | remaining computed against no plan | null budget figures without a plan (849220f7) |
| D-5 | A saved payment the user never had could not be corrected (§3, §4) | `test_a_saved_payment_can_be_reviewed_and_corrected` | no review tool in `tools/list` | `review_recurring_expense` / `apply_recurring_expense_review`, 0047 (4edff83e) |
| D-6 | The brief's own example amounts in write-tool descriptions (§4) | `test_write_tools_carry_no_example_amounts` | `update_financial_profile` carried them | placeholders only (849220f7) |
| D-7 | The build could not be identified from outside (§2) | `test_health_names_the_build` | `/health` without a build | `/health.build` (849220f7); checked by `test_build_info.py`, `build_fingerprint.py` |
| D-8 | No US state, no household income before tax (§3, §6) | `test_a_us_state_and_gross_household_income_can_be_stated` | the tool rejected both arguments (validation errors) | `us_state`, `household_gross_annual_income`, 0047 (4edff83e) |
| D-9 | No single answer to "how much can I spend today?" (§3, §7.8) | `test_one_answer_to_how_much_today` | no `get_spending_now` | `get_spending_now` (4edff83e) |
| D-10 | The forecast's method said a bill is paid once recorded (§7.9) | `test_the_forecast_method_follows_the_link_rule` | "… recorded as an expense." | the method states the link rule (849220f7) |

Numbering as in the test file's section headers (the brief lists the
defects without numbers; the file has no D-3 and two tests under D-1).

The independent review of the release candidate `70f4085b` (2026-12-21)
found six more issues, R-1 … R-6, and closed the privacy item P-1. Each was
reproduced by real calls and pinned by a test that failed before. See
`review-2026-12-21.md`.
