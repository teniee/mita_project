# MITA 2.12.0 — evidence matrix (owner brief 2026-12-19)

Status words: **PASS** (run and passed), **FAIL** (run and failed, or known
untrue), **BLOCKED** (could not be run, reason given), **NOT RUN**.
Layers: **Local** = this checkout on a local PostgreSQL 15 (fictional
accounts only); **CI** = GitHub Actions on the pushed commit; **Staging** =
`mita-mcp-staging` over public HTTPS; **ChatGPT** = real ChatGPT web / iOS.
Commits: implementation `8f731eb9` (full `tests_mcp` with rendered checks
1,149 passed; CI green, run 50463245335); `0d1fa1a3` adds the build
fingerprint test and the staging smoke; the docs commit adds no code. The
final counts on the last commit are in `README.md`.

Staging is still 2.11.0 (`38a3e6f`, deployment `f3af946d`): its `/health`
names no build (`build_fingerprint.py` → every field DIFF, 2026-12-19). The
staging operation stopped before any access: registering the temporary SSH
key was refused by the operator's permission system (`rent-700.md`,
`README.md`). Nothing on staging was read or changed.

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
| BLS consumer-unit group by national fifths, apart from the state's | `test_us_spending.py`, `us-economics.md` | PASS | PASS |
| CA and MS at $78,000 (CA 2nd fifth, MS 4th; groceries 331 / 304, dining out 204 / 193, clothing 85 / 78) | `test_us_spending_amounts.py::test_california_and_mississippi_at_78000_before_tax` | PASS | PASS |
| Two income groups in one state (CA $45k / $150k: groceries 306 / 384) | `::test_two_income_groups_in_one_state` | PASS | PASS |
| One person vs a family of four (CA: 331 vs 662) | `::test_one_person_and_a_family_of_four` | PASS | PASS |
| Car owner vs no car | `::test_a_car_owner_and_someone_without_a_car` | PASS | PASS |
| A user-set 200 stays 200 | `::test_a_fuel_limit_the_user_set_stays_200` | PASS | PASS |
| BEA price level once, sources / years / fallback reasons on every figure | `amount_basis` in the preview; `us-economics.md` | PASS | PASS |
| Fuel figure | no verified BLS 2025 figure (not on FRED; bls.gov HTTP 403) — never fabricated | BLOCKED | — |
| US amounts after 31 Dec 2026 | refused by design (`prices_not_carried_forward`, `app/regional/us_spending.py`): 2025 dollars are not carried forward — **owner decision U-1** (`README.md`) | FAIL for a 2027 launch | — |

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
| Each setup topic on its own (unknown / partial / none / answered / skipped); one bill never completes setup; an old plan never hides questions | `test_setup_state_matrix.py`, `test_release_212_defects.py::test_an_old_plan_is_not_a_finished_setup` | PASS | PASS | BLOCKED |
| Clean first session, partial profile, returning user, reconnect | `test_setup_state_matrix.py::test_through_the_tools_and_across_a_reconnect`; smoke (reconnect) | PASS | PASS | BLOCKED |
| Direct remote MCP (real OAuth sign-up over HTTP) | `smoke_release_212.py` against a local server: 173/173 | PASS | — | — |
| Packaged plugin | `build_plugin.py --check`, `test_plugin_package.py` | PASS | PASS | — |
| Showing saves nothing; save once, show once; never a ChatGPT-made calendar; on a render failure read again, never write again | server instructions + skill (`test_tool_contract.py::test_showing_the_calendar_is_never_a_yes_and_a_save_shows_it_once`, added 2026-12-19: no test pinned them before); reads write nothing (`::test_a_read_writes_nothing_and_is_deterministic`); writes replay by idempotency key | PASS (texts, tools) | PASS | BLOCKED |
| en-US throughout (sign-in page, component, texts, USD examples) | `test_auth_ui.py`, rendered tests, `test_plugin_package.py` | PASS | PASS | BLOCKED |
| Active periods, 320 / 390 px and desktop, light and dark, export, axe | rendered `test_the_calendar_draws_periods_apart_from_amounts`; in USD for a California household `test_a_us_household_sees_dollars_and_us_dates` (a component forced to EUR fails it) | PASS | PASS | BLOCKED |
| Empty states, filters, export | rendered `test_the_rendered_calendar_keeps_activity_and_guidance_apart` | PASS | PASS | BLOCKED |
| Focus date, two calendars in one chat, an earlier (cached) template | rendered `test_two_calendars_a_date_asked_about_and_an_earlier_template`; `test_calendar.py` (v7 / v5 addresses) | PASS | PASS (until `17510264` the earlier-template render was skipped in CI's shallow clone; the final commit fetches `38a3e6f` and requires it) | BLOCKED |
| Real iOS | browser emulation does not prove it | — | — | BLOCKED |

Screenshots (fictional data, not ChatGPT): `../review/calendar-v8/`.

## 5. The disputed rent 700

| Check | Evidence | Status |
|---|---|---|
| Provenance on staging (read-only) | key registration refused; nothing read | BLOCKED → verdict **UNKNOWN** (`rent-700.md`) |
| `review_recurring_expense` / `apply_recurring_expense_review`: not_mine, stop_from, change_from, corrections, undo, retries, stale reviews, linked payments, two users | `test_obligation_review.py` (8 tests); smoke 173/173 locally | PASS local + CI; staging BLOCKED |
| The saved plan's reserve shown until a corrected plan is saved | `::test_not_mine_keeps_the_saved_reserve_until_a_corrected_plan` | PASS |
| A disputed payment never counted as paid | same, and `::test_a_partial_payment_stays_paid_after_a_denial` | PASS |

## 6. Testing and staging

| Check | Evidence | Status |
|---|---|---|
| The ten defects reproduced first | `defects.md`: 10 failed on `10df1ea`, pass on the branch | PASS |
| Full `tests_mcp` with rendered checks after all edits | `README.md` (counts) | PASS |
| CI | `README.md` (runs) | PASS |
| Backup, rollback rehearsal, migration 0047, grants | `staging-preflight.md` | BLOCKED (no access) |
| Deploy; SHA, `/health`, serverInfo, tools/list, resources/list, schema revision, widget URI, HTML fingerprint | `build_fingerprint.py` (local: MATCH; staging: every field DIFF — 2.11.0) | BLOCKED |
| The four new tools, calendar, onboarding, lifecycle, isolation, reconnect through real MCP | `smoke_release_212.py` 173/173 against a local server | PASS local; staging BLOCKED |
| Real ChatGPT web and iOS | needs 2.12.0 on staging | BLOCKED (`owner-steps.md`) |

## 7. Report and release decision

| Check | Evidence | Status |
|---|---|---|
| OpenAI requirements rechecked | `openai-recheck-2026-12-19.md` | PASS |
| Docs, release notes, rollback, evidence | this folder; `../review/release-notes.md` | PASS |
| Publication readiness | staging, real ChatGPT, U-1 and the owner's OpenAI items open | **NO-GO** |
