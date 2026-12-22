# MITA 2.13.0 — evidence matrix (owner brief 2026-12-22)

**PASS**: run and passed. **FAIL**: run and failed. **NOT RUN**: not done,
with the reason. A result counts only for the layer it was run on:

* **Local**: this code on a local PostgreSQL 15, fictional accounts, the
  clock fixed at the dates each test names.
* **CI**: GitHub Actions on the exact candidate commit.
* **Staging**: `mita-mcp-staging` over public HTTPS, fictional accounts made
  for the check and deleted after it.
* **ChatGPT**: the real ChatGPT, web or iOS. Only the owner can run it.
  Chromium and WebKit on a computer are browser emulation, not an iPhone.

Candidate: **`374da23aa745df435c4a4422a5abb23f926fbc6b`**. CI: [run 50989038770](https://github.com/teniee/mita_project/actions/runs/50989038770), green.
Commits before it: `aed70c4b` (calculation), `59e70975` and `309ad280`
(calendar), `d7ace687` (release checks).

## 1. The starting point

| Check | Evidence | Local | CI | Staging |
|---|---|---|---|---|
| Staging ran 2.12.0 before this work: `e17c252d`, schema 0047, calendar v8, 30 tools | `build_fingerprint.py --expect-commit e17c252d…` on 2026-12-22 at 06:12 UTC: MATCH on all nine fields. Deployment `d1d279fe-9805-4bca-a07b-b660da7f13e3` | — | — | PASS |
| 0047 not applied again; nothing reset, force-pushed or merged | No migration in this release; branch history | PASS | — | PASS |
| A new account goes from zero to a budget and a calendar; an account that has a budget is not asked again | `test_setup_state_matrix.py`, `test_setup_one_decision.py`; smoke `onboarding`, `a_preliminary_plan_needs_a_choice`, reconnect. The owner did it by hand on staging 2.12 before this brief | PASS | PASS | PASS |

## 2. The preview's explanation

| Check | Evidence | Local | CI | Staging |
|---|---|---|---|---|
| A schedule change is named line by line; no bill is blamed when none moved; `changes` holds money only | `test_preview_schedule_changes.py` (11 cases; 10 failed on `e17c252d`); smoke `a_schedule_alone_is_named` | PASS | PASS | PASS |
| Fuel $50, limit → 4 times a month; Coffee $62, limit → every day | `defects.md` D-1, D-1b: the exact words before and after | PASS | PASS | — |
| Proposed dates before today are never taken for purchases | `::test_past_proposed_dates_are_never_taken_for_purchases` | PASS | PASS | — |

## 3. The two product situations

| Check | Evidence | Local | CI | Staging |
|---|---|---|---|---|
| A. The user's own line and the MITA line it replaces: one purchase, one line, the later choice wins | `test_line_patterns.py` (20 cases; 17 failed on `e17c252d`) | PASS | PASS | — |
| B. A plan begun on December 22 and the January preview: amounts exact, listed once, one question | `test_month_carry_over.py` (8 cases; 7 failed on `e17c252d`); smoke `next_month_periods` | PASS | PASS | PASS |
| New storage | None needed; a proposal for later is in `defects.md`, "Storage" | — | — | — |

## 4. The calendar (component v9)

Measured with eight suggestions and one deadline, px from the top of the card:

| Width | Month ends, v8 | Month ends, v9 | Card, v8 | Card, v9 |
|---|---|---|---|---|
| 320 | 1,774 / 1,757 | 464 / 461 | 3,758 / 3,720 | 905 / 897 |
| 390 | 1,429 / 1,416 | 465 / 462 | 3,173 / 3,142 | 814 / 807 |
| 430 | 1,403 / 1,391 | 471 / 469 | 3,073 / 3,044 | 820 / 814 |
| 1280 | 1,156 / 1,147 | 471 / 469 | 2,638 / 2,615 | 820 / 814 |

(Chromium / WebKit.) Pictures before and after: `../review/calendar-v9/`.

| Check | Evidence in `test_calendar_v9_rendering.py` | Local | CI | Staging |
|---|---|---|---|---|
| The whole month within the first 600 px at 390 px; two suggestions, then "View all 8 suggestions"; one deadline said once | `test_the_month_and_two_suggestions_come_before_the_whole_list` | PASS | PASS | PASS |
| Today, the picked date and each mark told apart; the legend names only what is visible | `test_today_a_picked_date_and_the_legend_are_told_apart` | PASS | PASS | — |
| Different deadlines and the user's own periods never mixed or added up | `test_deadlines_and_whose_periods_are_never_mixed` | PASS | PASS | — |
| Each of the 31 dates shows its own day | `test_each_date_of_the_month_shows_its_own_day` | PASS | PASS | — |
| Logo and colours from the Figma brand file, layout from the owner's concept | `test_the_saved_image_has_mitas_logo_and_no_dashes`; the palette in the component; logo only in the exported image and the plugin icons (OpenAI's guidelines ask for no logo in the card) | PASS | PASS | — |

## 5. Acceptance

| Check | Evidence | Local | CI | Staging |
|---|---|---|---|---|
| Full MCP suite, 320 / 390 / 430 / 1280 px, light and dark, Chromium and WebKit, axe | 1,294 tests: 26 rendered ones, run on the candidate, and 1,268 others, run on `d7ace687` (the candidate changes only the component and its rendered tests after it). CI ran all 1,294 on the candidate, none skipped | PASS | PASS | — |
| A month of six weeks; eight periods with one deadline; different deadlines; large sums; long names; no plan; begun mid-month; errors; overdue; two open calendars | the 14 tests of the file above | PASS | PASS | — |
| Nothing cut, no sideways scroll, no console error, no axe violation | every rendered check asks for it (`fits`, `no_console_error`, `accessible`). Also measured apart from the tests: 320 views (eight months, ten widths from 320 to 1280 px, two engines, card and open calendar), with the system font and with Verdana: 0 cut | PASS | PASS | PASS |
| 5,200 / 5,000 / 500 with no lines of the user's own: refused, 300.00 over, the goal unchanged | `test_review_212_findings.py::test_the_preview_refuses_savings_that_bills_leave_no_room_for`, `app/tests/test_savings_never_lowered.py`; smoke `a_goal_is_never_lowered` | PASS | PASS | PASS |
| Fuel 200, days unknown: 42 → 45 → deleted leaves 158, 155, 200 in the status, forecast, summary, calendar and today's answer | `test_spending_windows_tools.py::test_every_surface_agrees_after_each_change`, `test_us_spending_cases.py`; smoke `expense_lifecycle` | PASS | PASS | PASS |
| Kept: the 50 % donor ceiling | `test_money_consistency.py::test_overspending_a_flexible_line_takes_from_later_dates_today`, `app/tests/test_transactions_crud_integration.py::test_create_runs_rebalance_once_and_preserves_donor_cap` | PASS | PASS | — |
| Kept: uncovered when no line is left ahead | `test_money_consistency.py::test_overspending_on_the_last_day_stays_uncovered` | PASS | PASS | — |
| Kept: `spent_before_start` | `test_spending_windows.py::test_spending_before_the_plan_began_still_counts` | PASS | PASS | — |
| Every tool over HTTP with real sign-ups, the server connected as the least-privilege `mita_mcp` | `smoke_release_212.py` 193/193, `calendar_widget_review.py --axe` 90/90, `e2e_v2.py` 86/86 on the candidate; accounts deleted | PASS | container e2e PASS | PASS: 193/193, 90/90, 86/86 |
| An account made on 2.12.0, after the update, and the way back | Two local servers on one database, a fictional account. Up: every field of seven reads the same, the old connection still works, no setup questions again, then 2.13's own writes (63 checks). Back to 2.12.0 and up again: the same money (62 checks, `../release-2.12/rollback.md`) | PASS | — | PASS: the update, 63/63. No way back was needed |

Older rendered tests changed only where they pinned the old card
(`test_calendar_rendering.py`). The small squares hold marks now, so an amount
is read in the date's label and in its day. A folded list is opened before it
is read. A date ahead is a plain outline, not a dashed one. What each test
asserts about the content did not change, and the cached-template check now
covers 2.12's component as well as 2.11's.

## 6. Staging

2.13.0 was deployed on 2026-12-22 at 07:07 UTC, after CI was green on that
exact commit. Every check was run from outside over public HTTPS, with
fictional accounts made for it. The calendar was drawn in Chromium and WebKit
on a computer, by MITA's own review page. That is not ChatGPT and not an
iPhone.

| Step | Result |
|---|---|
| Before | 07:05 UTC: 2.12.0, `e17c252d`, schema 0047, deployment `d1d279fe`; `build_fingerprint.py` from a checkout of that commit: MATCH on all nine fields. No staged change, no TCP proxy, one replica. Nobody had changed staging since the check of 06:12 UTC |
| Access | The owner allowed one temporary SSH key, `mita-staging-212`, for this check and this deployment (brief §6). No key was registered before. It was needed for three things the CLI and HTTPS cannot do: deleting the test accounts, comparing every account's rows before and after, and the OAuth checks that make their own user. The way in was SSH through the Postgres container, never a TCP proxy |
| Database | Read only: alembic 0047, 23 accounts, a digest of every account's rows. The rights of `mita_mcp` are the same as `mcp_service_role.sql` gives (39 entries compared), so 0047 was applied with its grants. No migration was run |
| An account on the old build | 07:06 UTC, still on 2.12.0: a fictional US account signed up through the page (Fuel $200, $42 spent, $158 left; $585 left to spend) and a separate OAuth connection (34 checks) |
| Deployment | The service's source was pinned to `374da23aa745df435c4a4422a5abb23f926fbc6b` at 07:07:04 UTC, and `/health` answered with the new build at 07:07:31. Deployment `531b7c3b-ff70-4acc-a1ae-7f0cbea2b111`, SUCCESS. No migration |
| Build | `build_fingerprint.py --expect-commit 374da23a…`: MATCH on all nine fields (2.13.0, schema 0047, component v9 `b314ad7a…`, payload 3, 30 tools) |
| Across the deployment | The account made on 2.12.0, read by 2.13.0: every field of seven reads is the same, the old connection still works, no setup questions again, and the v8, v7 and v5 addresses open the new calendar. Then 2.13's own writes on it. **63/63**. The separate OAuth connection after the restart: **24/24** |
| Release smoke | `smoke_release_212.py`: **193/193**. Among them: Fuel 200 leaves 158, 155 and 200 on every surface; 5,200 / 5,000 / 500 is refused, 300.00 over, and the goal is still 500; a new schedule is named and no bill is blamed |
| Calendar | `calendar_widget_review.py --axe`: **90/90**. Chromium and WebKit, 320 to 1280 px, light and dark: nothing cut, no console error, no axe violation; the saved image. Picture: `../review/calendar-v9/staging-390.png` |
| Every tool, two people, reconnect | `e2e_v2.py`: **86/86** |
| Refusals | `staging_failure_modes.py`: **25/25**, the per-IP limits included |
| Logs | 07:07 to 07:10 UTC, 619 records: 614 info and 5 warnings that the checks cause on purpose (3 refused registrations, 2 replayed refresh tokens). No error, no 5xx answer, no address, token or amount. The copy was deleted |
| Clean-up | Every account made for the checks was deleted. The same 23 accounts before and after, every account's rows identical by digest, the owner's included. 47 rows of usage statistics remain; none is tied to an account or a session |
| Access removed | 07:13 UTC: the key was removed from Railway by its fingerprint, from the agent and from this Mac. The list of keys is empty, as it was before. No TCP proxy on either service |

To go back: connect the source again with
`e17c252d949e91d646e8c62d935b3c81a550b32e`. The schema is the same, 0047:
never a database downgrade. Rehearsed locally on 2026-12-22
(`../release-2.12/rollback.md`).

## 7. Real ChatGPT

| Check | Status |
|---|---|
| Web, a new chat with the owner's account | NOT RUN: `owner-steps.md` §1 |
| iPhone, the ChatGPT app | NOT RUN: `owner-steps.md` §2 |
