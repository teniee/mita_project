# MITA 2.12.0 — US launch, en-US only (owner briefs 2026-12-18 and 2026-12-19)

Branch `feat/chatgpt-release-2.12` from `10df1ea`, draft PR
[#289](https://github.com/teniee/mita_project/pull/289) (stacked on #288).
Nothing merged; production, Flutter, publication and submission untouched.

## Status by layer (2026-12-19)

| Layer | Status |
|---|---|
| Local implementation | **PASS** — full `tests_mcp` with rendered checks and axe on `17510264`: **1,154 passed**, none skipped (27 min; 1,149 on `8f731eb9` + the fingerprint, routing and USD tests) |
| GitHub | **PASS** — CI on `17510264` (run 50484430086): Backend 1,346 passed; MCP security gate 254 passed; MCP full suite with the rendered calendar 1,153 passed + 1 skipped — the stale-cache render, whose earlier template the shallow clone lacked; the final commit fetches it in CI and makes that render required (its run: PR #289) |
| Direct remote MCP (local server, real OAuth sign-ups) | **PASS** — `scripts/mcp/smoke_release_212.py` 173/173 |
| Staging | **BLOCKED** — the temporary SSH key was refused by the session's permission system; nothing read or changed; staging serves `38a3e6f` (2.11.0) |
| Real ChatGPT web / iOS | **BLOCKED** — needs 2.12.0 on staging |
| Publication readiness | **NO-GO** — staging, real ChatGPT, decision U-1, the owner's OpenAI items |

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
  gross household income; groceries, dining out and clothing from BLS CE
  2025 × the state's BEA price level × household size; fuel has no
  verified figure.
* **Setup** — each topic judged on its own; one saved bill no longer
  finishes the setup; an old plan no longer hides questions.
* **Calendar v8** — periods drawn apart from amounts; en-US and USD; a
  date asked about opens its day; earlier addresses (v7, v5) serve the
  current component.
* **Build fingerprint** — `/health` names commit, schema, component, tools
  and instructions; `scripts/mcp/build_fingerprint.py` compares a
  deployment with a checkout.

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
| `../review/release-notes.md` | The submitted release notes (2.12.0) |
| `../review/calendar-v8/` | Renders of the component (fictional data, not ChatGPT) |

## Open

* **Staging access** (`owner-steps.md` §1) — the owner's decision.
* **U-1** (`owner-steps.md` §2) — US amounts are refused from 1 January
  2027, while the release notes describe them.
* **Rent 700** — UNKNOWN until the read-only run on staging.
* **Fuel** — no verified BLS 2025 figure; never fabricated.
* **`planned_per_day`** — the even pace (e.g. 200 ÷ 31 = 6.45) is still a
  field of `get_calendar_month.categories`, described as analysis only and
  never drawn; removing it is an owner decision.
* **"No date yet" beside periods** — a wording point seen in the renders
  (`../review/calendar-v8/README.md`).
