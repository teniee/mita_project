# MITA 2.12.0 — evidence matrix (owner briefs 2026-12-19 and 2026-12-20)

Status words: **PASS** (run and passed), **FAIL** (run and failed, or known
untrue), **BLOCKED** (could not be run, reason given), **NOT RUN**.
Layers: **Local** = this checkout on a local PostgreSQL 15 (fictional
accounts only); **CI** = GitHub Actions on the pushed commit; **Staging** =
`mita-mcp-staging` over public HTTPS; **ChatGPT** = real ChatGPT web / iOS.
Commits (2026-12-19): implementation `8f731eb9` (full `tests_mcp` with
rendered checks 1,149 passed; CI green, run 50463245335); `0d1fa1a3` adds
the build fingerprint test and the staging smoke. Finish brief (2026-12-20):
`dfe88cf1` (test isolation), `3d8a1b00` (US model, §4), `8f13cf03` (§1–§3),
`05895f56` (the smoke on any run date) and a docs commit with no code; full
`tests_mcp` on that tree 1,221 passed (`README.md`). CI on `70f4085b`
(run 50599335249) is green: MCP 1,221 with the rendered calendar, the
security gate 254, backend 1,346, the image and the container end-to-end.
Later commits change only Markdown and `docs/`: the workflow skips them by design (`paths-ignore`), and the MCP image copies only `app/` and the lock. So `70f4085b` was the release candidate, and that run was its CI.

**New release candidate (2026-12-21): `e17c252d949e91d646e8c62d935b3c81a550b32e`.** It fixes the six issues the independent review of `70f4085b` found, and P-1 (§0b). CI run 50869215166 on that exact SHA is green: backend 1,350, MCP security gate 254, MCP full suite with the rendered calendar 1,240 (none skipped), and the image. The container end-to-end passed 61/61, before and after a restart. Mobile passed. Commits after it change documents only.

**Staging (corrected on 2026-12-22).** 2.12.0 (`e17c252d`) has run on staging
with migration 0047 since 2026-12-21, 19:33 UTC (deployment `d1d279fe`).
`build_fingerprint.py --expect-commit e17c252d…` on 2026-12-22 at 06:12 UTC:
MATCH on all nine fields. The rows below that said BLOCKED because staging
was still 2.11.0 now say what is known today. **NOT RECORDED** means that the
step happened, or may have happened, and this repository holds no evidence of
it. The checks of the build that follows are in
`../release-2.13/evidence-matrix.md`.

## 0. Finish brief 2026-12-20 (PR #289)

Each row: what the brief asked, the test that proves it (fictional accounts
on a local PostgreSQL 15), and its status. "CI" is the GitHub run on the
candidate commit (PR #289). Where a test was written to reproduce a defect
first, it says so.

**Failed before, passed after.** These were run on `2ee310b4`, the commit
before this work (a worktree, the local database at 0047):
- `test_calendar_agreement.py`: 2 failed. The open period was not what MITA
  suggests today, and the default answer carried an even split.
- Rendered: 2 failed (`test_the_calendar_says_what_the_chat_says`,
  `test_the_owners_month_is_not_empty`).
- `test_setup_one_decision.py` + `test_us_spending_cases.py`: 15 of 24
  failed. The real defects were:
  - `planned_per_day` 6.45 in a default answer;
  - the preview and setup disagreeing ("personalized" vs "partially_known";
    a skip read as personalized; "described" with no bill read as
    preliminary);
  - a savings target at the income silently set to 0.00 in the preview;
  - no mid-month question.

  The rest failed on fields and arguments that did not exist yet (`say`,
  `open_topics`, `preliminary_confirmed`, `line_left_this_month`).
- On this work, every one of them passes.
- The component's mid-month note failed on the component before today's
  change: `('before-start 1280 light', [])`.

| § | Check | Evidence | Local | CI |
|---|---|---|---|---|
| 1 | The chat, `get_calendar_month`, `get_spending_now` and the calendar say the same about today: "MITA suggests $50.00 for Fuel through Dec 7. Your monthly Fuel limit is $200.00." | `test_calendar_agreement.py::test_an_open_period_is_what_mita_suggests_today`, `::test_each_kind_of_line_is_said_as_what_it_is`; rendered `test_calendar_rendering.py::test_the_calendar_says_what_the_chat_says` (reproduced first on `2ee310b4`: "MITA suggests nothing for today" and "No date yet for Fuel" with a Fuel period open) | PASS | see `README.md` |
| 1 | No average a day by default (the $200 ÷ 31 = $6.45 trap): averages only on request (`include_averages`), the calendar's switch off by default | `test_calendar_agreement.py::test_no_even_split_in_any_default_answer`; smoke `current_periods` (the traps 6.45 / 6.67 / 14.29… per run date) | PASS | see `README.md` |
| 1 | A budget in periods is never also "no date yet" (the same money twice) | rendered `::test_the_calendar_says_what_the_chat_says`; two v7 rendered tests updated deliberately (`::test_the_rendered_calendar_keeps_activity_and_guidance_apart`, `::test_the_calendar_draws_mitas_suggestions_as_marks_and_lists`): the €765.00 they folded is now asserted in the periods, once | PASS | see `README.md` |
| 2 | One rule for setup, preview, save and reconnect; a preliminary plan only by the user's choice (`save_needs_choice`, `open_topics`, `preliminary_confirmed`, refusal `preliminary_not_chosen`) | `test_setup_one_decision.py` (7 tests, incl. `::test_a_direct_save_needs_the_users_choice`, `::test_a_stale_token_after_the_answers_is_refused`) | PASS | see `README.md` |
| 2 | Savings at or above the income: explained and asked, never set to zero | `test_setup_one_decision.py::test_a_savings_target_is_never_silently_zero` | PASS | see `README.md` |
| 2 | Explicit amounts survive re-planning | `test_us_spending_amounts.py::test_a_fuel_limit_the_user_set_stays_200`; `test_user_budget_lines.py` | PASS | see `README.md` |
| 3 | US end-to-end cases: 2 / 4 / 6 times a month, named Saturdays, no cadence, a monthly limit only; "four" said mid-month asked once; 40/65/45/50 with a $42 expense → 158, edited to 45 → 155, deleted → 200; $199.99 to the cent; spending before the plan began; no balance or paycheck inferred; paid twice a month / weekly; bills and savings first | `test_us_spending_cases.py` (17 tests) | PASS | see `README.md` |
| 3 | The calendar says the mid-month question as the chat does (dates, amount held, never moved onto the dates ahead); gone once the earlier purchases are recorded | rendered `test_calendar_rendering.py::test_a_plan_begun_mid_month_says_what_the_chat_asks` (the component had no words for it and folded it under "No date yet") | PASS | see `README.md` |
| 4 | BLS CE groups by lower limits; "estimates"; RPP once; provisional 2025 dollars in 2027; fuel from the workbook on confirmed fuel lines; verified categories documented | §2 below; `us-economics.md` | PASS | see `README.md` |
| 5 | Staging: identity, backup with a restore test, rollback rehearsal, 0047, deploy, fingerprint, rent provenance (read-only) | Deployed on 2026-12-21 at 19:33 UTC: `d1d279fe`, `e17c252d`, schema 0047; fingerprint MATCH on 2026-12-22. The backup, its restore test and the rent's provenance: no record. Before that, on 2026-12-20 at 08:22 UTC, staging was `f3af946d` / `38a3e6f` (2.11.0) | PASS (deploy, fingerprint); NOT RECORDED (backup); UNKNOWN (rent) | — |
| 6 | `smoke_release_212.py` valid on any run date: its scenario in process at Dec 1, Dec 18, Dec 29, Dec 31, Jan 1, Jan 31, Feb 28 and a 2028 date, expectations from `expectations(today)`, none loosened | `test_smoke_release_212_dates.py` (9 tests) | PASS | see `README.md` |
| 6 | Migration 0047 up → down to 0046 → up on a scratch database (2026-12-20): 49 → 47 tables (the 0047 columns gone) → 49 | `rollback.md` | PASS | — |
| 6 | The smoke over HTTP against a local server built from the candidate (2026-12-20). Real OAuth sign-ups of two fictional US accounts; the four new tools; periods, reviews, isolation and reconnect | `build_fingerprint.py`: MATCH (commit, schema 0047, component, 30 tools, tools and instructions SHA-256). `smoke_release_212.py`: 181/181; both accounts deleted. Re-run on `f61c56e9` (documents only on top) with the server as `mita_mcp`: MATCH, 181/181. A first run stopped with a 401 after the Mac slept 17 minutes mid-run (token 900 s, `pmset -g log`); the re-run used `caffeinate`, with no assertion changed | PASS | — |
| 6 | Least privilege: the same smoke with the server connected as `mita_mcp`. The grants come from `scripts/mcp/mcp_service_role.sql`, 0047's included, applied to the scratch database | `/health` ok, so every required table and column is visible to the role. 181/181. The server log has no privilege error and no warning or error line | PASS | — |
| 6 | Test isolation: a production-engine test left an engine open and broke `test_analytics_background` when run before it | `test_read_only_and_endpoints.py::test_production_read_only_session_is_read_only` closes it (1 error before, 16 passed after) | PASS | see `README.md` |
| 6 | The transient `get_setup_status` −32603 seen once | Staging logs, read-only (Railway CLI by the staging IDs), retained 2026-12-13 10:45 → 2026-12-20 08:10 UTC, 271 records. `get_setup_status` was called 8 times, all `ok` (178–307 ms). There is no error or warning record, no HTTP 5xx, and no failed tool call except 3 input validations. The Dec 20 connection called it once (01:57:51 UTC, ok) and no retry reached the server. No failure is recorded on the server, so the cause is not determined and is not inferred. Locally, the smoke calls it repeatedly without an error | UNKNOWN (cause) | — |
| 6 | Earlier calendar addresses keep working | Failed before, on staging 2.11.0: on Dec 18 at 10:11–10:12 UTC, five reads of `ui://mita/financial-calendar-v5.html` failed with "Unknown resource" (JSON-RPC −32602, HTTP 400) for a ChatGPT client holding the earlier address. On the candidate, the smoke lists v8, v7 and v5, and reads the current component from both earlier addresses | PASS (local) | — |
| 6 | Real ChatGPT web and iOS | The owner made a new account from zero on staging 2.12.0, answered the questions, saved a budget and saw the suggestions in the calendar (brief of 2026-12-22). The full script and an iPhone are not recorded | PARTLY | — |

## 0b. Independent review of `70f4085b` (2026-12-21)

Each row has three columns:
- **Before**: the final test file run on a worktree of `144987c6`, whose
  code is `70f4085b`'s.
- **After**: the same file on this work.
- **CI**: the GitHub run on the new candidate.

Before and after figures, root causes and changed files are in
`review-2026-12-21.md`. CI on `e17c252d`: run 50869215166, green.

| # | Issue | Regression tests | Before | After | CI |
|---|---|---|---|---|---|
| R-1 | A savings goal lowered without a word (5,200 / 5,000 / 500 → 200); savings ≥ income zeroed by the profile fallback; the preview set aside less | `test_review_212_findings.py`: `test_the_engine_refuses_a_savings_target_the_bills_leave_no_room_for`, `test_the_profile_fallback_never_zeroes_a_savings_target`, `test_the_preview_refuses_savings_that_bills_leave_no_room_for`; `app/tests/test_savings_never_lowered.py` (4, incl. the route and onboarding) | FAIL (DID NOT RAISE; the preview returned a draft) | PASS | see `README.md` |
| R-2 | A cap re-split evenly: Dec 12 rose from 10 to 30 for a $20 bill, to 36.67 for $0.01 | `test_a_cap_keeps_the_weight_of_each_purchase` (3), `test_a_new_bill_never_raises_a_purchase_date` (2) | FAIL on 4 of 5 (the uncapped case passes on both, by design) | PASS | see `README.md` |
| R-3 | The user's periods and "limit only" lost to a habit in their records; a reserve's answer lost; answers MITA would not apply kept and ignored | `test_the_users_periods_and_limit_survive_a_habit_in_their_records`, `test_a_reserve_keeps_the_users_answer`, `test_an_answer_for_a_line_with_named_days_is_refused_not_ignored` | FAIL (`[]` instead of the user's periods / limit; the answer accepted) | PASS | see `README.md` |
| R-4 | Every two weeks from Jan 9 dated Dec 12 and Dec 26 | `test_every_two_weeks_never_dates_a_purchase_before_the_next_one_given`, `test_the_next_purchase_date_the_user_gave_is_respected` | FAIL (Dec 12, Dec 26) | PASS | see `README.md` |
| R-5 | Five Saturdays a month silently four | `test_a_count_no_month_can_hold_is_a_conflict`, `test_five_saturdays_a_month_is_asked_about` | FAIL (no detection; the preview accepted it) | PASS | see `README.md` |
| R-6 | Accepted periods regenerated by new paydays (two × $90 → three × $60) still "accepted" | `test_an_accepted_proposal_that_changed_is_proposed_again`, `test_new_paydays_ask_again_before_periods_count_as_accepted` | FAIL (`accepted`) | PASS | see `README.md` |
| P-1 | No way to forget only the gross household income | `test_the_gross_income_alone_can_be_forgotten` | FAIL (unknown argument) | PASS | see `README.md` |
| — | Updated deliberately: they pinned the old behaviour | `app/tests/test_budget_logic_invariants.py::test_b8…`, `::test_b10_savings_never_lowered` (was `…_clamped`), the random reconciliation; `test_budget_plan.py::test_a_savings_target_that_does_not_fit_is_refused_never_reduced` (was `…_is_reduced_and_said`); `test_spending_windows.py::test_an_accepted_proposal_says_so` | FAIL (as intended) | PASS | see `README.md` |
| — | Kept: the 50 % donor ceiling, last-day uncovered overspending, `spent_before_start` | `test_money_consistency.py::test_overspending_a_flexible_line_takes_from_later_dates_today`, `::test_overspending_on_the_last_day_stays_uncovered` (new); `test_spending_windows_tools.py`, `test_us_spending_cases.py`; `app/tests/test_transactions_crud_integration.py::test_create_runs_rebalance_once_and_preserves_donor_cap` | PASS | PASS | see `README.md` |

## 1. Save the work

| Check | Evidence | Status |
|---|---|---|
| Release branch, logical checkpoints, draft PR | `feat/chatgpt-release-2.12` from `10df1ea`; PR #289 (draft, base `feat/chatgpt-auth-ui`) | PASS |
| No force-push, no merge, production / Flutter untouched, nothing published | branch history; no deploy from a push (the staging service is pinned to a commit) | PASS |

## 2. US economic personalization

| Check | Evidence | Local | CI |
|---|---|---|---|
| 50 states + DC, 255 classification vectors, 612 boundary checks | `test_us_reference.py` | PASS | PASS |
| Gross household income vs state ACS fifths; never net × 12 | `test_us_income_position.py::test_the_net_income_never_places_a_household` | PASS | PASS |
| BLS CE income group by BLS's own lower limits ($32,623 / $60,056 / $99,007 / $160,635; $63,000 → group 3), apart from the state's fifth | `test_us_spending.py::test_the_ce_group_of_a_gross_income`, `::test_63000_was_misplaced_by_the_census_stand_in`, `::test_78000_in_california_and_mississippi`, `us-economics.md` (2026-12-20) | PASS | see §0 |
| CA and MS at $78,000 (CA 2nd fifth, MS 4th; groceries 331 / 304, dining out 204 / 193, clothing 85 / 78) | `test_us_spending_amounts.py::test_california_and_mississippi_at_78000_before_tax` | PASS | PASS |
| Two income groups in one state (CA $45k / $150k: groceries 306 / 384) | `::test_two_income_groups_in_one_state` | PASS | PASS |
| One person vs a family of four (CA: 331 vs 662) | `::test_one_person_and_a_family_of_four` | PASS | PASS |
| Car owner vs no car | `::test_a_car_owner_and_someone_without_a_car` | PASS | PASS |
| A user-set 200 stays 200 | `::test_a_fuel_limit_the_user_set_stays_200` | PASS | PASS |
| BEA price level once, sources / years / fallback reasons on every figure | `amount_basis` in the preview; `us-economics.md` | PASS | PASS |
| Fuel figure | GASFUEL from BLS's 2025 workbook, Table 1101 (SHA-256 `0840fc77…1796`), only on a fuel line the user confirmed: CA one person $78,000 → 138 (2026-12-20) | `test_us_spending.py::test_fuel_is_gasoline_and_other_fuels_from_table_1101`, `test_us_spending_amounts.py::test_a_car_owner_and_someone_without_a_car` | PASS | see §0 |
| US amounts after 31 Dec 2026 | U-1 resolved by the 2026-12-20 brief: 2027 provisional (2025 dollars, said in the preview), refused from 2028 | `test_us_spending.py::test_the_freshness_policy`, `::test_new_year_keeps_the_figures_and_says_they_are_provisional`, `::test_refused_after_the_provisional_year`, `test_us_spending_amounts.py::test_the_year_change_keeps_the_estimates_and_says_they_are_provisional`, `::test_after_the_provisional_year_mita_keeps_its_own_shares` | PASS | see §0 |

## 3. Spending periods and today's answer

| Check | Evidence | Local | CI |
|---|---|---|---|
| A plan created on Dec 18: periods from the 18th, nothing locked in an ended period, earlier spending kept, one question | `test_spending_windows_tools.py::test_a_plan_created_on_december_18`, `test_spending_windows.py::test_a_plan_saved_on_the_18th_starts_its_periods_on_the_18th`, `::test_spending_before_the_plan_began_still_counts` | PASS | PASS |
| One period per paycheck when paid twice a month | `test_spending_windows.py::test_paid_twice_a_month_a_period_per_paycheck` | PASS | PASS |
| What is left now, until when, what is protected | `test_spending_windows_tools.py::test_one_answer_for_today` | PASS | PASS |
| Never a daily average added to a period | `test_spending_windows.py::test_never_thirty_one_rows_of_six_forty_five`; rendered `test_the_calendar_draws_periods_apart_from_amounts` | PASS | PASS |
| 200 over four requested refuellings = 4 × 50 | `::test_four_weekly_windows_of_fifty`, `::test_fuel_four_times_a_month_is_four_weekly_periods` | PASS | PASS |
| Own 40 / 65 / 45 / 50 kept exactly | `::test_the_users_own_periods_are_kept_exactly`, `::test_stated_amounts_are_kept_exactly` | PASS | PASS |
| 42 → 158, edited to 45 → 155, deleted → 200 | `::test_an_expense_and_its_change_and_its_deletion` | PASS | PASS |
| 199.99 exact to the cent | `::test_199_99_over_three_windows_adds_up_to_the_cent` | PASS | PASS |
| Preview, saved plan, forecast, summary, calendar and spending-now agree after every change | `::test_every_surface_agrees_after_each_change` | PASS | PASS |
| No plan + 360 spent: spent 360, budget figures null | `::test_no_plan_and_360_spent`, `test_release_212_defects.py::test_no_plan_and_spending_is_no_false_minus` | PASS | PASS |
| Accept, edit, decline, reset, monthly limit only | `::test_limit_only_and_reject_are_respected`, `::test_refusals` | PASS | PASS |

## 4. Onboarding and native calendar routing

| Check | Evidence | Local | CI | ChatGPT |
|---|---|---|---|---|
| Each setup topic on its own (unknown / partial / none / answered / skipped); one bill never completes setup; an old plan never hides questions | `test_setup_state_matrix.py`, `test_release_212_defects.py::test_an_old_plan_is_not_a_finished_setup` | PASS | PASS | NOT RECORDED |
| Clean first session, partial profile, returning user, reconnect | `test_setup_state_matrix.py::test_through_the_tools_and_across_a_reconnect`; smoke (reconnect) | PASS | PASS | NOT RECORDED |
| Direct remote MCP (real OAuth sign-up over HTTP) | `smoke_release_212.py` against a local server: 173/173 | PASS | — | — |
| Packaged plugin | `build_plugin.py --check`, `test_plugin_package.py` | PASS | PASS | — |
| Showing saves nothing; save once, show once; never a ChatGPT-made calendar; on a render failure read again, never write again | server instructions + skill (`test_tool_contract.py::test_showing_the_calendar_is_never_a_yes_and_a_save_shows_it_once`, added 2026-12-19: no test pinned them before); reads write nothing (`::test_a_read_writes_nothing_and_is_deterministic`); writes replay by idempotency key | PASS (texts, tools) | PASS | NOT RECORDED |
| en-US throughout (sign-in page, component, texts, USD examples) | `test_auth_ui.py`, rendered tests, `test_plugin_package.py` | PASS | PASS | NOT RECORDED |
| Active periods, 320 / 390 px and desktop, light and dark, export, axe | rendered `test_the_calendar_draws_periods_apart_from_amounts`; in USD for a California household `test_a_us_household_sees_dollars_and_us_dates` (a component forced to EUR fails it) | PASS | PASS | NOT RECORDED |
| Empty states, filters, export | rendered `test_the_rendered_calendar_keeps_activity_and_guidance_apart` | PASS | PASS | NOT RECORDED |
| Focus date, two calendars in one chat, an earlier (cached) template | rendered `test_two_calendars_a_date_asked_about_and_an_earlier_template`; `test_calendar.py` (v7 / v5 addresses) | PASS | PASS (until `17510264` the earlier-template render was skipped in CI's shallow clone; the final commit fetches `38a3e6f` and requires it) | NOT RECORDED |
| Real iOS | browser emulation does not prove it | — | — | NOT RUN |

Screenshots (fictional data, not ChatGPT): `../review/calendar-v8/`.

## 5. The disputed rent of €700 (resolved on 2026-12-22)

| Check | Evidence | Status |
|---|---|---|
| Provenance on staging (read-only) | nothing read; no longer needed: the owner's new account, onboarded from the start, has no such rent | NOT RUN, **closed by the owner** (`rent-700.md`) |
| `review_recurring_expense` / `apply_recurring_expense_review`: not_mine, stop_from, change_from, corrections, undo, retries, stale reviews, linked payments, two users | `test_obligation_review.py` (8 tests); smoke 173/173 locally | PASS local + CI; staging: NOT RECORDED |
| The saved plan's reserve shown until a corrected plan is saved | `::test_not_mine_keeps_the_saved_reserve_until_a_corrected_plan` | PASS |
| A disputed payment never counted as paid | same, and `::test_a_partial_payment_stays_paid_after_a_denial` | PASS |

## 6. Testing and staging

| Check | Evidence | Status |
|---|---|---|
| The ten defects reproduced first | `defects.md`: 10 failed on `10df1ea`, pass on the branch | PASS |
| Full `tests_mcp` with rendered checks after all edits | `README.md` (counts) | PASS |
| CI | `README.md` (runs) | PASS |
| Backup, rollback rehearsal, migration 0047, grants | 0047 is applied (`/health` schema 0047, and it is ok only when `mita_mcp` can see every table and column it needs). No record of the backup or of a rollback rehearsal on staging | PASS (0047, grants); NOT RECORDED (backup) |
| Deploy; SHA, `/health`, serverInfo, tools/list, resources/list, schema revision, widget URI, HTML fingerprint | `build_fingerprint.py` against staging, 2026-12-22: MATCH | PASS |
| The four new tools, calendar, onboarding, lifecycle, isolation, reconnect through real MCP | `smoke_release_212.py` 173/173 against a local server | PASS local; staging: NOT RECORDED |
| Real ChatGPT web and iOS | the owner's own run (row 6 of §0); the script of 2.13 is `../release-2.13/owner-steps.md` | PARTLY |

## 7. Report and release decision

| Check | Evidence | Status |
|---|---|---|
| OpenAI requirements rechecked | `openai-recheck-2026-12-19.md` | PASS |
| Docs, release notes, rollback, evidence | this folder; `../review/release-notes.md` | PASS |
| Publication readiness | staging, real ChatGPT, U-1 and the owner's OpenAI items open | **NO-GO** |
