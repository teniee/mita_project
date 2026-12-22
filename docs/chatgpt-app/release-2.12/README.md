# MITA 2.12.0 — US launch, en-US only (owner briefs 2026-12-18, 2026-12-19 and the finish brief of 2026-12-20)

Branch `feat/chatgpt-release-2.12` from `10df1ea`, draft PR
[#289](https://github.com/teniee/mita_project/pull/289) (stacked on #288).
Nothing merged; production, Flutter, publication and submission untouched.

## Status by layer (2026-12-21, after the independent review of `70f4085b`)

> **Update, 2026-12-22.** Staging has run 2.12.0 (`e17c252d`) with migration
> 0047 since 2026-12-21, 19:33 UTC (deployment
> `d1d279fe-9805-4bca-a07b-b660da7f13e3`). Checked from outside on 2026-12-22:
> `build_fingerprint.py` says MATCH on commit, schema, component, tools and
> instructions. The staging and real-ChatGPT rows
> below are corrected; the other rows are as they were written. Work goes on
> in 2.13: `../release-2.13/README.md`.

The independent review of `70f4085b` found six issues, R-1 … R-6, and
closed P-1. All are fixed, each reproduced first; see
`review-2026-12-21.md`.

The new release candidate is
**`e17c252d949e91d646e8c62d935b3c81a550b32e`**, the first commit after
`144987c6` that changes code. CI run 50869215166 on that exact SHA is
green. The rows below describe it. Where a row names `70f4085b`, it is the
evidence of the previous candidate, kept for history.


| Layer | Status |
|---|---|
| Local implementation (new candidate, 2026-12-21) | **PASS** — full `tests_mcp` on the new candidate's tree: **1,240 passed**, none failed, skipped or in error. That is 1,228 in four parallel groups on four databases, plus the rendered calendar with axe (12 passed). Lint passes (the MCP gate, plus black, isort and ruff over the whole repo), bandit reports 0 issues, and `build_plugin.py --check` is valid. The review's tests fail on the previous candidate's code (`144987c6`): 17 of the 18 MCP tests, 3 of the 4 backend ones, and the 3 tests updated deliberately. The two tests of kept behaviour pass on both |
| Local implementation (`70f4085b`) | **PASS** — full `tests_mcp` on the candidate's tree: **1,221 passed**, none failed or skipped. That is the rendered calendar file with axe (Chromium and WebKit, 12 passed), plus the rest in four parallel groups (1,209 passed). Lint passes: the MCP gate and the repo-wide black, isort and ruff. The backend tests that import the shared engine pass (215). `build_plugin.py --check` is valid. Migration 0047 up → down to 0046 → up on a scratch database |
| GitHub (new candidate) | **PASS** on `e17c252d`: run 50869215166. Backend 1,350 passed, with black, isort, ruff and bandit clean. MCP: lint, bandit and pip-audit clean, and the plugin package is valid; security gate 254; full suite with the rendered calendar 1,240, none skipped. The image was built, and the container end-to-end passed 61/61 checks, before and after a restart, with its log scans clean. Mobile passed. `e17c252d` is the release candidate. Later commits change only Markdown and `docs/`: the workflow skips them by design (`paths-ignore`), and the MCP image copies only `app/` and the lock, so they ship the same build |
| GitHub (`70f4085b`, previous candidate) | **PASS** on `70f4085b`: run 50599335249. Backend 1,346 passed; MCP security gate 254; MCP full suite with the rendered calendar 1,221, none skipped; MCP image and container end-to-end; Mobile. `70f4085b` was the release candidate until the review of 2026-12-21. Later commits change only Markdown and `docs/`; the workflow skips such pushes by design (`paths-ignore`), and the MCP image copies only `app/` and the lock, so they ship the same build |
| Direct remote MCP (new candidate, 2026-12-21) | **PASS** — a local server built from `e17c252d` and connected as the least-privilege `mita_mcp` role, with real OAuth sign-ups of two fictional US accounts. `build_fingerprint.py`: MATCH on commit, schema 0047, component, 30 tools, and the tools and instructions SHA-256. `smoke_release_212.py`: **181/181**, and both accounts were deleted. The server log has 214 records, all INFO: no privilege error and no warning |
| Direct remote MCP (`70f4085b`, local server, real OAuth sign-ups) | **PASS** — against a local server built from `70f4085b`. Re-run on `f61c56e9`, which adds documents only, with the server as `mita_mcp`: fingerprint MATCH (the same component, tools and instructions SHA-256), 181/181. `build_fingerprint.py`: MATCH. `scripts/mcp/smoke_release_212.py`: **181/181**, and **181/181** again with the server connected as the least-privilege `mita_mcp` role, whose grants come from `mcp_service_role.sql`; its log has no privilege error and no warning. The smoke's own scenario also runs in process at 8 run dates (`test_smoke_release_212_dates.py`) |
| Staging | **DEPLOYED** on 2026-12-21 at 19:33 UTC, deployment `d1d279fe`, schema 0047. The fingerprint matches `e17c252d` (2026-12-22, 06:12 UTC). The deployment and the migration were made after this document's last entry, so it holds no record of their steps (backup, restore test, grants). See `../staging.md` |
| Real ChatGPT web / iOS | **Partly run by the owner** on staging 2.12.0: a new account from zero, the questions, a saved budget, and MITA's suggestions in the calendar (owner brief of 2026-12-22). The full script and an iPhone run are not recorded. The current script is `../release-2.13/owner-steps.md` |
| Publication readiness | **NO-GO**. Open: the acceptance of 2.13 in real ChatGPT and the owner's items in `../release-2.13/owner-steps.md` §3 |

## What changed

* **"How much can I spend today?"** — `get_spending_now`: what is left in
  today's periods and until when, bills and savings held first; no plan →
  only what was spent, budget figures null.
* **Spending periods** — `set_spending_windows`, migration 0047: MITA
  proposes periods for a budget with no named days (a week each for
  groceries or fuel, one per paycheck when paid twice a month), from the day
  a mid-month plan was first saved; earlier spending counts and is asked
  about once; accept / change / reject / reset / monthly limit only.
* **Saved-payment review** — `review_recurring_expense` /
  `apply_recurring_expense_review`, migration 0047: not mine, stopped from,
  changed from, corrected; previewed, applied once, undone; never paid;
  the saved plan's reserve kept until a corrected plan is saved.
* **United States** — state income fifth (Census ACS 2025) from a stated
  gross household income; estimates for groceries and clothing, dining out
  by BLS's own income group (lower limits $32,623 / $60,056 / $99,007 /
  $160,635), and fuel (BLS's 2025 workbook, Table 1101) only on a fuel line
  the user confirmed — BLS CE 2025 × the state's BEA price level ×
  household size; 2027 provisional (2025 dollars), refused from 2028.
* **Finish brief (2026-12-20)** — what MITA says about today is one set of
  sentences in the chat, the calendar and "How much can I spend today?";
  no average a day unless asked (`include_averages`); a budget in periods
  is never also "no date yet"; a preliminary plan only by the user's choice
  (`preliminary_confirmed`), a savings target at or above the income asked
  about, never zeroed; a number a month said mid-month asked once, in the
  calendar too; the smoke valid on any run date.
* **Setup** — each topic judged on its own; one saved bill no longer
  finishes the setup; an old plan no longer hides questions.
* **Calendar v8** — periods drawn apart from amounts; en-US and USD; a
  date asked about opens its day; earlier addresses (v7, v5) serve the
  current component.
* **Build fingerprint** — `/health` names commit, schema, component, tools
  and instructions; `scripts/mcp/build_fingerprint.py` compares a
  deployment with a checkout.
* **Independent review of `70f4085b` (2026-12-21)** —
  `review-2026-12-21.md`:
  * a savings goal is never lowered to fit, app-wide (`PlanDoesNotFit`);
  * a cap never raises a purchase date (each purchase keeps its weight);
  * the user's periods and "limit only" win over a habit and over the
    reserve default;
  * every two weeks counts from the next date the user gave;
  * a number of purchases no month can hold is asked about;
  * accepted periods MITA now proposes differently are asked about again;
  * the gross income can be forgotten alone (P-1).

## Documents

| File | What |
|---|---|
| `evidence-matrix.md` | Every check of the brief with its evidence and status |
| `owner-steps.md` | The owner's decisions (staging access, U-1) and the real ChatGPT script, web and iOS |
| `defects.md` | The ten defects reproduced before their fixes |
| `rent-700.md` | The disputed rent: verdict UNKNOWN, what is known, the read-only run ready |
| `us-economics.md` | Sources and worked figures (California, Mississippi, $78,000) |
| `spending-periods.md` | How periods are proposed and kept |
| `staging-preflight.md` | The staging operation, written before any access |
| `rollback.md` | Code, schema and data rollback |
| `openai-recheck-2026-12-19.md` | OpenAI's current requirements, rechecked |
| `privacy-disclosure.md` | What the privacy policy must add for 2.12 (state, gross income, periods, reviews); P-1 done for the income, P-1b (the state alone) open |
| `review-2026-12-21.md` | The independent review of `70f4085b`: R-1 … R-6 and P-1, each with before and after, its tests, root cause and changed files |
| `../review/release-notes.md` | The submitted release notes (2.12.0) |
| `../review/demo-script.md` | The demo recording script (2.12.0, en-US, a fictional California household) |
| `../review/review-account.md` | The synthetic review / demo account plan |
| `../review/calendar-v8/` | Renders of the component (fictional data, not ChatGPT) |

## Open

* Staging access: closed. 2.12.0 is deployed and 0047 is applied
  (2026-12-21).
* **Rent 700**: UNKNOWN until the read-only run on staging (`rent-700.md`).
* **The transient `get_setup_status` −32603**: the cause is UNKNOWN. Staging's
  retained logs (Dec 13–20) record no failed call: 8 calls, all ok, no error
  record and no 5xx. If it happens again, note the UTC time; the server log
  then shows whether the call reached MITA. Staging's logs did show a
  different failure that 2.12 fixes: reads of the old v5 calendar address on
  Dec 18 ("Unknown resource").
* **Real ChatGPT web and iOS**: the script of 2.13
  (`../release-2.13/owner-steps.md`).
* **Privacy** (`privacy-disclosure.md`): the policy wording is to be
  published. P-1 is done (the gross income can be forgotten alone,
  2026-12-21). P-1b, forgetting the state alone, is the owner's decision.
* Resolved on 2026-12-20:
  * U-1, by the provisional policy;
  * Fuel, from the workbook, on confirmed lines;
  * `planned_per_day`, null unless asked;
  * "No date yet" beside periods: never the same money twice.
