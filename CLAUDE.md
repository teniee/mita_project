# Mita Finance — Project Guide for Claude

## What is this project
The product: MITA in ChatGPT (`app/mcp/`), the server of the mobile app (`app/`) and
the mobile app itself (`mobile_app/`), both paused. **Only MITA in ChatGPT is
launched** (the owner, 2026-12-24). Where everything is: `docs/release/README.md`.

## The website is on another branch
https://mitafinance.com is made on `website-launch-pages`, with a `CLAUDE.md` of its
own, and is not published yet. `index.html` in this folder is the landing page of
March 2026. Nothing publishes it, and nobody works on it.

**There is no waitlist any more** (the owner, 2026-12-24, for good): no form, no
invitations, no places in a queue, on no page. Never build on `app/api/waitlist/` or
repair it; it goes when the app's server is worked on again, and that server stays off
until then, because the route is open to everybody. The addresses it once collected were
deleted from the app's old database on 2026-12-25; a copy made before that goes away on
2027-01-11. Restoring that copy would bring them back.

## Brand guidelines
All brand files are in `F:/adata/MITA FINANCE/brand/` (26 PNG files).

### Brand colors (EXACT — do not deviate)
| Variable     | Hex       | Role                        |
|--------------|-----------|-----------------------------|
| `--navy`     | `#193C57` | Primary text & anchor color |
| `--yellow`   | `#FFD25F` | PRIMARY accent (CTA, energy)|
| `--teal`     | `#14B8A6` | Success, savings, positive  |
| `--purple`   | `#6B73FF` | Secondary accent            |
| `--red`      | `#F44336` | Alerts, logo quadrant       |
| `--teal-l`   | `#CCFBF1` | Light teal backgrounds      |
| `--bg`       | `#FFF8F0` | Page background (warm cream)|

### Approved gradients
- Navy → Yellow: `#193C57 → #FFD25F`
- Red → Teal: `#F44336 → #14B8A6`
- Purple → Yellow: `#6B73FF → #FFD25F`

### Typography
- `'Manrope'` — PRIMARY font (UI headlines, financial figures, dashboards)
- `'Sora'` — SECONDARY font (marketing body text, section content)
- `'Space Mono'` — financial data, numbers, position counters

### Logo mark
4-quadrant grid (2×2), each quadrant a solid rounded square:
- Top-left: Red `#F44336` (M)
- Top-right: Purple `#6B73FF` (I)
- Bottom-left: Teal `#14B8A6` (T)
- Bottom-right: Yellow `#FFD25F` (A)

> The Figma **Brand Guidelines** (`512WdjnhPJXM8jeHKcg4g8`) are authoritative
> where they differ from this section: the background variable is `#FFF9F0`
> (the Flutter theme agrees), and each module of the logomark is a
> letter-shaped geometric form, not a rounded square. Use the master vectors,
> never a redraw. Inventory: `docs/brand/AUTH-UI-DESIGN.md`.

### Background
**LIGHT:** warm cream. NOT dark. Glass cards use white `rgba(255,255,255,0.72)` with
navy borders.

### Brand personality
Confident but not loud. Structured. Calm. Forward-thinking. Never financial jargon or fear language.

## Backend deployment (Railway) — verified 2026-08-23

The FastAPI backend in `app/` deploys to Railway, project **Mita Finance**
(`d44d0580-3476-4e46-bc4c-b2d95dac64cd`), environment **production**
(`d4970d5d-3c58-4be7-b64e-5c05d359de3b`), service **mita-production**
(`b6cebfcc-201f-4e00-8b12-a8119cbef5a9`).

- Source: GitHub `teniee/mita_project`, branch `main`. Auto-deploy enabled,
  no watch patterns, no root directory, no check-suite gating.
- Start command: `bash start.sh`, which runs `alembic upgrade head` before
  launching uvicorn and **aborts startup in production if the migration
  fails** — every deploy is also a migration.
- Public URL: `https://mita-production-production.up.railway.app`
  (`GET /health` is the liveness endpoint).

Release invariant: push to `main` -> Railway builds exactly that commit ->
deployment becomes active. Verify the deployed SHA against GitHub `main`
after every release.

## Backend packages are pinned, all of them (added 2026-12-22)

`requirements.txt` names every package a build installs, the ones brought in by
others too, each with one version. Rules:

- **Raise a version here, with the packages it needs**, then run the suite.
  `app/tests/test_requirements_pinned.py` fails when a package is missing or
  the tests run on other versions. `greenlet` must stay named: SQLAlchemy asks
  for it only below Python 3.13, and without it there is no async engine.
- **Python 3.12 everywhere** (`runtime.txt` for Railpack, the Dockerfile, CI).
  Not `.python-version`: pyenv would read it on the owner's Mac.
- **FastAPI stays below 0.137** while `fastapi-limiter` 0.1.6 reads
  `app.routes` as a flat list. `strict_content_type=False` keeps the API
  reading a JSON body sent without a Content-Type, as it always did.
- PyJWT, cryptography, Starlette and python-multipart have the same versions
  as `requirements-mcp.lock`: raise them together.
- **A known vulnerability fails Backend CI** (step "Dependency audit", both
  public databases) and the weekly `security.yml`. Raise the version, or ignore
  the one number there with a written reason why MITA is not affected. Never
  drop the step or end an audit with `|| true`.
- What was found, what is left and why: `docs/security/dependency-audit-2026-12-22.md`.
- **A red pin test is about the environment, not the code.** On 2026-12-23 the
  whole suite passed (1,412) on a clean Python 3.12 with `requirements-dev.txt`,
  while `.venv-api` on the owner's Mac (Python 3.11, the packages of before the
  update) failed two of `test_requirements_pinned.py`. Make the environment
  again; never loosen the test.

## Tests stay inside the project (added 2026-12-23)

A shell turned the name of a test into `/`, and pytest walked the owner's whole
disk and wrote into another program. `scripts/dev/project_tests_only.py` is a
pytest plugin against that: a run that is given a path outside a checkout of
MITA, or is started outside one without a path, is refused before a folder is
read. No setting of ours can do it: pytest looks for `pytest.ini` next to the
path it is given.

- **Run the script once with the Python of every environment you make**
  (`.venv-api/bin/python scripts/dev/project_tests_only.py`). Until then a line
  above the tests' output says that it is missing.
- **zsh:** `"$F[10]"` is one letter of F. Write `"${F}[10]"`.
- Its own tests never give a pytest the real `/`
  (`app/tests/test_project_tests_only.py`).

## Monthly plan rollover — invariant (added 2026-09-03)

`daily_plan` rows are materialized **lazily, on read**, by
`app/services/monthly_plan_service.py::ensure_month_plan(db, user_id, year, month)`.

Onboarding only ever wrote its own month. Nothing created the next one, so on
the 1st of every month an account went blank at once: `/calendar/saved` returned
an empty list, the dashboard fell through to its `monthly_income / 30`
placeholder ("$0 of $0"), and affordability answered "no budget set".

**Correctness must not depend on a scheduler.** Nothing periodic runs in
production — `start.sh` launches uvicorn only, and `scripts/rq_scheduler.py` has
no worker starting it. A cron job may be added later to warm months ahead of the
first read, but only as an optimization: `ensure_month_plan` is idempotent, so
running it never, twice, or concurrently with a user request gives the same
result.

Rules for anyone touching this:

- **One boundary.** Read paths call `ensure_month_plan_safe` /
  `ensure_month_plan_async` / `ensure_months_span_async`. Never re-implement
  "if the month is missing, generate it" in a router.
- **Not a second budget algorithm.** Totals come from the user's own last
  persisted month (what a line's purchases cost is counted again, see below), or
  from `generate_budget_from_answers`; layout comes from
  `distribute_budget_over_days` — except the user's saved bills, placed in
  full on their due dates (`monthly_obligations.dated_obligations` →
  `bills_on_due_dates`, the reviewed budget's rule; owner decision
  2026-11-02); rows are written by `save_calendar_for_user`; spend is accrued
  by `rebuild_month_plan`. All canonical.
- **Never guard on "does the month have rows".** `rebuild_month_plan` creates
  `planned_amount = 0` rows tagged `_mita_transaction_generated_v1` for spend
  with no plan behind it, and the rebalancer can credit one to a non-zero
  amount. `GoalBudgetSyncService` writes `goal_savings` rows too. Guard on a
  real allocation — that is what `month_has_plan` does.
- **Roll forward the BASE plan.** `_mita_realtime_adjustment_v1` records an
  in-month rebalance and `_mita_bill_timing_v1` a bill's money moved to the
  date it was paid (`bill_timing`); both are backed out before a month is
  carried forward or rebuilt; otherwise a one-off overspend or an early bill
  would permanently reshape every later month. A row is a real allocation by
  its BASE amount (`_budget_rows`): a due-date row emptied by an early payment
  still is one.
- **Serialize with `lock_user_ledger`.** The same per-user
  `pg_advisory_xact_lock` every ledger mutation takes — a second lock would
  deadlock. The mobile app fires several budget reads in one `Future.wait` on
  cold start, so the race is the normal case.
- **Write midnight UTC, never a NULL category.** `uq_daily_plan_user_date_category`
  is on the raw timestamptz and PostgreSQL treats NULLs as distinct, so either
  mistake silently creates a duplicate parallel month.
- **Money conserves to the cent.** `split_amount_exactly` in
  `app/services/core/engine/calendar_engine.py` replaced per-day `round(x/n, 2)`,
  which drifted by up to ±0.10 per category. `_materialize_month` refuses to
  commit a month whose daily rows do not re-sum to their allocation.

- **A price and days are counted again, an amount is carried** (2.13.2,
  `counted_purchases.count_again`). A $5 coffee every working day is $115.00 in
  December 2026, $105.00 in January, $100.00 in February. Only what was MITA's
  count moves: a MITA line the user gave a price and days for, and a line of
  their own when they said so. A limit, an amount nobody explained and a count
  somebody changed since stay to the cent. Fewer purchases only free money;
  more are counted in full (the user gave the price and the days), and without
  an income on file no line grows. A month that is there is never counted again.
- **A payment due in the new month has a line of its own there**, its first
  month too. Until 2.13.2 a month after one without any payment had no line for
  it and held its money out of the other lines': 365.00 left to spend instead
  of 1,605.00.
- **A month the income does not cover** (the owner's decision of 2026-12-23,
  2.13.2; one rule in `app/services/core/engine/income_fit.py`):
  - **What is left to spend is never more than the income leaves** after the
    spending, savings and unpaid bills. `compute_forecast` alone works it out
    (`not_covered`), for every month that has not ended, saved ones too. Any
    new figure of "left" comes from `left_to_spend` or is capped by it; never
    from the plan minus what was spent. The app's routes, and the sentences it
    sends, take it from `month_forecast.app_month`: `left_of` for one budget or
    one date of it, `day_budget` for a whole date.
  - **MITA never lowers** a payment, savings, what goals reserve, or an amount
    the user set. Only `ENGINE_BUCKETS` lines give way, only in a month MITA
    opens itself (`lower_suggestions`), down to 0 and no further than needed:
    first what MITA suggested, all by the same share, last what it counted from
    the user's price and days, as in the reviewed budget.
  - **What is still missing is an `IncomeShortfall`, to the cent**, and equals
    what a preview refuses the same facts with. With one, a forecast is never
    `on_track` or `no_data`, and the next step is never `ready`. Every answer
    that says what is left carries it (`income_shortfall`), with the sentence of
    `today_words` first.
  - **What MITA lowered is on the month's first plan row** (`LOWERED_KEY`), so
    the next month starts from the old amounts again. A user's save replaces the
    rows, and the stamp goes with them.
  - **A saved month keeps every row.** Only what is read about it changes.
  - **An income of 0 is an income when somebody said so** (the app's onboarding,
    or ChatGPT); the 0 of a new account is "not known", and an unknown income
    limits nothing and lacks nothing (`income_on_file`).

Regressions: `app/tests/test_monthly_plan_rollover.py`,
`app/tests/test_counted_purchases.py`, `app/tests/test_income_shortfall.py`,
`tests_mcp/test_purchases_month_to_month.py`,
`tests_mcp/test_income_no_longer_covers.py`.

## Calendar day budget — invariant (added 2026-09-03)

For a selected date D, the day-details summary card and its Category Breakdown
must both derive from the SAME persisted plan:

    day_budget    == SUM(daily_plan.planned_amount for D)
    day_remaining == day_budget - day_spent

The screen showed `Budget $79.00` with `$0 / $0` categories on 2026-08-04,
2026-08-05 and 2026-08-18 — three days whose real plans sum to $49.11, $409.11
and $49.11. The $79 came from `POST /calendar/shell`: a monthly total divided
by a hardcoded 30 days, so every day of the month carried the same figure.

Rules:

- **The card sums the categories.** `_headerLimit` in
  `calendar_day_details_screen.dart` is the sum of `_dayCategories`; it must
  never read an independent `limit` field.
- **Never invent categories.** `_generateDefaultCategoryBreakdown()` (four
  hardcoded names at 40/25/20/15 % of the day limit) was deleted. No
  allocation → `_buildNoPlanState`, not a fabricated split.
- **A preview is not a budget.** `/calendar/shell` days are tagged
  `is_preview: true` (`ApiService._transformCalendarData`); the saved calendar
  tags `is_preview: false` (`mergeSavedCalendarDay`). A preview day yields no
  day budget and is labelled as an estimate.
- **Render cents.** `toStringAsFixed(0)` displayed a real $0.30 allocation as
  "$0", which is what made a planned day look unplanned. Use `formatMoney`.
- **Shell weights are fractions.** `_as_fraction()` in
  `app/api/calendar/routes.py` accepts both 0.15 and 15; `num_days` is the real
  month length, never a hardcoded 30.

Regressions: `mobile_app/test/screens/calendar_day_details_consistency_test.dart`
and `TestDayBudgetEqualsCategorySum` in `app/tests/test_monthly_plan_rollover.py`.

## Never invent the user's standing (cohort, challenges, leaderboard)

`ApiService` methods used to swallow their own exception and return hardcoded
sample data. Because the API layer never rethrew, the honest empty/error states
already written upstream were **unreachable dead code**:

- `getCohortInsights()` returned `cohort_size 1247`, `your_rank 312`,
  `percentile 75` plus four invented peer "insights". Shown on Insights
  (`CohortInsightsWidget`) and during onboarding
  (`OnboardingPeerComparisonScreen`) — a brand-new user was told they ranked
  312nd of 1247 people. The onboarding screen's own honest `catch` could never
  fire, because the call never threw.
- `getAvailableChallenges()` returned "Meal Prep Master" / "No-Spend Weekend" /
  "Subscription Audit", each with a fabricated `participants`, `success_rate`
  and a cash `reward_amount` — joinable offers backed by no real money.
- `getLeaderboard()` returned "BudgetNinja" and friends, ranking the user
  against people who do not exist.
- `CohortInsightsWidget._getDefaultCohortData()` was a *second* fabrication
  layer that would have re-introduced the invented cohort even after
  `ApiService` was made honest. Fixing only the API layer moves the lie
  downstream — both had to change together.

Rules:

- **An API failure is not data.** A failed call reports unavailability
  (`error` + `null` fields, or an empty list). It never returns a plausible
  sample. `getPeerComparison()` is the reference shape.
- **Fix the layer that swallows.** An honest empty state upstream is dead code
  if the service beneath it never fails. When adding an empty state, verify the
  path that reaches it can actually happen.
- **A null cohort renders the empty state.** `asInt(null) == 0` drives
  `CohortInsightsWidget`'s existing "nothing to rank against" card; an empty
  list drives `challenges_screen`'s "No challenges available right now" and the
  leaderboard's "No leaderboard standings yet."

Regression: `mobile_app/test/no_fabricated_personal_data_test.dart` fails if any
of the fabricated literals return.

## Never invent a verdict: peer comparisons and financial ratings

A second sweep found the same fabrication pattern in four more places. All of
them share one shape: **a failure path that returns a plausible answer instead
of admitting it has none**, which also makes the honest empty state upstream
unreachable.

### Peer comparisons (`social_comparison_service.dart`)

`generateSocialInsights()` fell back to `_generateFallbackPeerData()` — a
hardcoded table of per-income-tier peer averages (2200 / 3200 / 4800 / 7500 /
12000) and cohort sizes (1500 / 2200 / 3100 / 1800 / 800) — whenever the peer
API reported an error. `ApiService.getPeerComparison()` returns an honest
`{'error': ...}` envelope on *any* failure, so that fallback fired on every
failure, and `_generateComparisonText()` then told the user "You spend 12% more
than similar users" against a peer group that was a constant in the file.
`_extractPeerData()` also defaulted a missing peer savings rate to `0.15` and a
missing cohort to `1000` people, so even a *successful* response missing those
fields produced confident comparisons.

This was not confined to a peer widget. The text travels:

    EnhancedMasterBudgetEngine._generatePersonalizedInsights
      -> personalizedInsights
      -> EnhancedProductionBudgetEngine.intelligentInsights
      -> BudgetAdapterService.getEnhancedBudgetSuggestions() suggestions[].message
      -> BudgetProvider.budgetSuggestions
      -> daily_budget_screen "AI Budget Suggestions" card

Rules:

- **Guard once, share it.** `hasSufficientPeerData()` now lives in
  `utils/peer_data.dart` so services and widgets apply the same test;
  `peer_comparison_widgets.dart` re-exports it for existing imports.
- **No peers, no claim.** An insufficient cohort or a failed call returns an
  empty insight list. The two master-engine consumers are already guarded
  (`if (socialInsights.isNotEmpty)` and `socialInsights.take(1)`), so an empty
  list produces no text — that is what closes the chain above.
- **Never default a peer statistic.** A field the server did not send is
  absent, and the insight that needs it is skipped.

### Financial rating (`ai_personal_finance_profiler.py`)

`generate_financial_rating()` returned `{"rating": "B", "risk": "moderate",
"summary": "User spending is generally steady..."}` when GPT was unavailable or
its answer did not parse. `save_ai_snapshot()` persists that straight into
`AIAnalysisSnapshot`, and the app renders it as an AI assessment of the user's
own finances. It now returns `None` for all three. The resilience requirement
is unchanged — it still must not raise, so the endpoint degrades rather than
500ing.

`main_screen._buildSnapshotPreview()` printed `Rating: B` for any snapshot
whose rating was null (`asString(..., fallback: 'B')`) — exactly what the
backend stored. It now requires a real rating and summary, matching
`insights_screen._buildAISnapshotCard()`, which already did.

### Weekly trend (`/ai/weekly-insights`)

The endpoint's `except` branch returned `"trend": "stable"` (plus two generic
recommendations) whenever `AIFinancialAnalyzer` threw. `insights_screen` read
it with `fallback: 'stable'` and drew `_buildTrendIndicator` — an arrow and a
"Stable" badge — so a failed analysis was presented as a finding about which
way the user's spending was moving. Both sides now use null, and the badge is
only drawn for a real trend.

This one also hid a broken test: `test_get_weekly_insights` patched
`app.services.ai_financial_analyzer.AIFinancialAnalyzer`, but
`app/api/ai/routes.py` binds that name at import, so the route kept using the
real analyzer, raised against the mock session, and fell into the degraded
branch. The test passed only because that branch hardcoded `"stable"`. Patch
where the name is looked up (`app.api.ai.routes.AIFinancialAnalyzer`).

### `budgetSuggestions` producer/consumer contract

`insights_screen` and `main_screen` read `confidence`, `intelligent_insights`
and `category_insights`. No producer emits any of them
(`BudgetAdapterService` emits `confidence_level`; `/budget/suggestions` emits
`suggestions` / `total_potential_savings` / `priority_areas`), so both blocks
were dead. **Do not "fix" this by mapping `confidence_level` onto
`confidence`** — the blocks derived a health score and letter grade from
budget-engine confidence (`(confidence * 100).round()`,
`_getGradeFromConfidence`). Engine confidence describes how sure the allocator
is about its own arithmetic, not the user's financial health. Both blocks were
deleted.

Item shape differs between producers too: the adapter emits `message`, the
backend emits `text`. `daily_budget_screen` read only `message` and fell back
to `suggestion.toString()`, rendering the raw Dart map into the card.

### A failed analysis is not a finding (AI + behaviour endpoints)

The same shape appeared across six endpoints. Each answered a caught exception
with a plausible payload:

| Endpoint | Invented |
|---|---|
| `/api/ai/financial-health-score` | `score 50`, `grade "C"`, every component `50` |
| `/api/ai/goal-analysis` | `on_track: True` |
| `/api/ai/spending-prediction` | `trend: "stable"` |
| `/api/ai/weekly-insights` | `trend: "stable"` |
| `/api/behavior/analysis` | `behavioral_score: 0.5` |
| `/api/behavior/patterns` | `dominant_pattern: "balanced"` |

`on_track: True` is the sharpest: a failed analysis telling the user their goal
is on track is a false reassurance about their own money. The health score is
the most reachable: `insights_screen` already renders "Add more transactions to
calculate your financial health score" when score/grade are null, and this
payload is precisely why that guard never fired.

Rules:

- **Degrade, don't invent.** These endpoints must keep answering 200 — a broken
  analyzer must not 500 the screen — but every *finding* field is null/empty
  and an `error` key says so. Zeroes that are genuinely zero
  (`confidence: 0.0`, `predicted_amount: 0.0`) stay.
- **Patch where the name is looked up.** `test_get_weekly_insights` and
  `test_get_financial_health_score` both patched
  `app.services.ai_financial_analyzer.AIFinancialAnalyzer` while
  `app/api/ai/routes.py` binds that name at import. The route kept the real
  analyzer, raised against the mock session, and fell into the degraded
  branch — so both tests were green without ever reaching the analyzer they
  claimed to exercise, asserting instead on the hardcoded `"stable"` and
  `50`/`"C"`. Patch `app.api.ai.routes.AIFinancialAnalyzer`.
- **No hardcoded timestamps.** `/api/ai/spending-patterns` reported
  `analysis_date: "2025-01-29T00:00:00Z"` — a fixed past date presented as when
  the analysis ran.

Regression: `app/tests/test_no_fabricated_verdicts.py`.

Regressions: `mobile_app/test/services/social_comparison_no_fabricated_peers_test.dart`,
`mobile_app/test/budget_suggestions_contract_test.dart`, and the updated
assertions in `app/tests/test_client_error_report_and_sync_session.py`.

## Making a producer honest can expose a dishonest consumer

Fixing `getCohortInsights()` to report `cohort_size: null` / `percentile: null`
instead of the invented 1247 / 75 did not finish the job — it moved the problem
downstream. `onboarding_peer_comparison_screen` read those with `?? 0`, so a
brand-new user was then told, mid-onboarding:

    Connect with 0 other Middle users
    You're in the 0th percentile of your peer group! This means you're
    already doing better than most users with similar income levels.

Two separate faults, one exposed and one pre-existing:

- `?? 0` printed the absence instead of suppressing the card. The peer-group
  card is now gated on `_cohortSize > 0`, the percentile line on a non-null
  percentile, and the Peer Insights / Recommendations cards on non-empty lists
  (a heading with no rows under it is not a card).
- The congratulation was **unconditional**: a user in the 10th percentile was
  told they were "already doing better than most users with similar income
  levels". It is now stated only when the percentile supports it.

`as List<String>?` on a JSON-decoded `List<dynamic>` returns null, so real peer
insights could silently vanish. The accessors read every element as a string.

In the service itself, two claims outran the data. The API sends **one
statistic, not a distribution** (a mean at the time; since #282 a rounded
median and never a mean), so nothing there can establish a ranking:
"You're ahead of most peers in your tier" became "well above the average for
your income tier", and "increase your savings rate by 2-3%" — a figure nothing
computed — now points at the average instead.
`SocialComparisonService._calculatePercentile()` is a ratio band, not a
distribution percentile; it exists only to pick a sentence.
`SocialComparisonInsight.percentile` is never rendered. **Keep it that way**
unless the API starts sending a real distribution.

Rule: after removing a fabricated value, grep for every consumer of that field.
A producer that starts telling the truth will surface every `?? 0`, `?? 50` and
`as List<String>?` that was relying on it to lie.

Regression: the `onboarding never states a cohort standing it does not have`
and `no peer claim outruns the data behind it` groups in
`mobile_app/test/no_fabricated_personal_data_test.dart`.

## The dashboard reports the persisted plan, including when it is zero

`GET /api/dashboard` had two surviving `monthly_income / 30` placeholders. The
rollover work removed the one that fired when a month had not been
materialized; these fired when a **day** had no allocation, which is a normal
state, not an error.

`distribute_budget_over_days()` gives `behavior == "spread"` categories to
`weekday_days` only, so a Saturday or Sunday legitimately carries no
`daily_plan` rows. On those days the dashboard answered:

- `daily_targets`: `monthly_income / 30` split across four hardcoded categories
  (Food & Dining 35 %, Transportation 25 %, Entertainment 20 %, Shopping 20 %)
  — the same invented breakdown deleted from the calendar day-details screen.
  For the test user that is a $173.33 daily budget nothing had planned, which
  the user could then overspend against.
- the week strip: `result.scalar() or (monthly_income / 30)`, where `or` also
  swallows a real `0.00`, so a day planned at zero was scored `good` / `warning`
  / `over` against a placeholder.

Rules:

- **No allocation is an answer.** An empty `today_plans` yields
  `daily_targets: []`; `main_screen._buildBudgetTargets()` already renders an
  empty state for it. `ensure_months_span_async()` runs first, so an empty day
  means the day is genuinely unallocated, not that the month is missing.
- **`or` is not a null check on money.** Use `is not None`; `0.00` is a real
  budget, and a day with none is `neutral` — it cannot be over or under.

This also explains a class of flaky test: three
`TestReadPathsMaterializeTheMonth` cases asserted that today carries a non-zero
budget, so they passed Monday–Friday and failed every Saturday and Sunday. They
now assert that each endpoint reports **this day's persisted allocation**,
whatever it is, and that an unallocated day reports no targets rather than the
placeholder. Do not restore a "today must have a budget" assertion — it encodes
the weekday shape of one seed plan, not an invariant.

Regression: `TestReadPathsMaterializeTheMonth` in
`app/tests/test_monthly_plan_rollover.py` (fails if either placeholder returns).

## Never measure against an invented budget, or invent account facts

`EnhancedMasterBudgetEngine.calculateEnhancedDailyBudget()` step 3 read
`userProfile['dailyBudget'] ?? 50.0` and `userProfile['monthlyBudget'] ?? 1500.0`.
`EnhancedProductionBudgetEngine._convertOnboardingToProfile()` emits
`monthlyIncome` / `incomeTier` / `goals` / `habits` and **no budget key at
all**, so on every live call the spending-velocity analysis ran against a
constant $50 day and $1500 month regardless of what the user earns or plans.

That is not cosmetic. The result feeds straight back into the user's own
number — `adjustedBudget = velocityAdjustment.adjustedDailyBudget` — and its
recommendations reach the Daily Budget screen via `_generateRecommendations`
-> `intelligentInsights` -> `BudgetAdapterService` `suggestions[].message`.

Nothing at that point can supply a real baseline: step 3 runs *before* the base
budget is calculated (step 2 passes `0.0, // Will be set after base
calculation`). The step is therefore skipped unless a real budget is known —
`velocityAdjustment` is nullable and every consumer already guards on null. A
wrong adjustment to someone's daily budget is worse than no adjustment.
**Restore this step by threading the real budget in, never by reinstating a
default.**

`user_profile_screen` stated three invented facts about the account: a
placeholder `user@mita.finance` shown as the user's own email, a
`profile_completion ?? 85`, and a join date of "30 days ago" fabricated
whenever `member_since` failed to parse. Each is now hidden when unknown.

Checked and left alone (unreachable — backlog, not blockers):
`ContextualNudgeService._personalizeMessage()` fills `{amount}`/`{days}`/
`{percentage}` with 50/5/75, which would render "75% of users in your income
tier save more than you this month" — but `suggestedNudge` is
`PersonalizedNudge? get suggestedNudge => null`, so `contextualNudge` is never
non-null and no nudge reaches the UI. `CalendarFallbackService` (194 lines
generating a month of fake `spent` amounts) has no production callers.
`ResilientGPTService.categorize_expense` returns `confidence: 50` on a 0–1 scale
the UI multiplies by 100, but has no production callers either.

Regression: the added groups in
`mobile_app/test/no_fabricated_personal_data_test.dart`.

## One bad row must not blank the whole list

`TransactionService.getTransactions()` mapped every row through
`TransactionModel.fromJson` inside a single `.map()`. `fromJson` hard-casts
`id` / `category` / `amount` and `DateTime.parse`s `spent_at` / `created_at`,
so one row missing any of them threw out of the map, the surrounding `catch`
rethrew, and the user lost **every** transaction rather than one. Rows are now
parsed individually; a row that fails is logged and skipped.

That payload is reachable, not hypothetical. In `alembic/0001_initial`:

    sa.Column("spent_at", sa.DateTime(), index=True)
    sa.Column("created_at", sa.DateTime())

Neither carries `nullable=False` nor a `server_default` (line 86 of the same
migration uses `server_default=sa.func.now()` for another table, so the pattern
was known). `Transaction.spent_at` / `.created_at` / `.currency` rely on
SQLAlchemy's **Python-side** `default=`, which only applies when the ORM builds
the object — any insert that bypasses it writes NULL. `TxnOut` then declares
`spent_at: datetime` and `created_at: datetime` as non-Optional, so a NULL row
fails Pydantic serialization and 500s the whole list endpoint.

**Open recommendation (not applied):** give those three columns `nullable=False`
plus a `server_default`, after backfilling any NULLs. That is a NOT NULL
migration on a populated production table — it needs a lock and a backfill, so
it is a deliberate release decision, not something to slip into a bug-fix
branch. No current code path writes NULL (no `bulk_insert_mappings`,
`bulk_save_objects` or raw INSERT on `transactions` exists), so this is latent
robustness, not an active defect.

Regression: `mobile_app/test/services/transaction_parse_isolation_test.dart`
drives the real Dio through a fake adapter and fails if a broken row again
takes the intact ones with it.

### The diagnostic must not carry the row

The first version of the skip logged `'Skipping unparseable transaction: $e'`.
That sends the user's money off the device. Dart's `FormatException` embeds its
input in `toString()`:

    double.parse('1234.56USD')          -> FormatException: Invalid double
                                           1234.56USD
    DateTime.parse('2026-13-99 x')      -> FormatException: Invalid date format
                                           2026-13-99 x

`logError` forwards to Firebase Crashlytics in release builds, and
`LoggingService.log()` stores `_maskPII(error.toString())` — so any object
handed to it is stringified and shipped. `_maskPII` matches emails, cards,
phones, SSNs, IBANs, tokens and password fields; an **amount**, a merchant, a
description or a note matches none of them and would be reported verbatim.
(A `_TypeError` from a failed `as` cast carries only type names and is safe —
but the two `parse` calls are the reachable NULL/garbage cases, so the
exception can never be logged.)

Rules:

- **Classify, never quote.** `_describeParseFailure(row, error)` in
  `transaction_service.dart` checks the row against the schema
  `TransactionModel.fromJson` requires and reports **field names and Dart
  runtime type names only** — `amount is a String that is not a number`,
  `spent_at is not an ISO-8601 date`, `category is int, expected String`. When
  nothing in the row explains the failure it falls back to
  `error.runtimeType`, which is also just a type name. No value, ever.
- **The index locates the row, the id identifies the user.** Failures are
  keyed by position (`#3`), not by `transactions.id`. The id is user-linked
  and adds nothing the position does not.
- **One report per load, not one per row.** A page where every row is
  malformed would otherwise emit up to `limit` (100) Crashlytics non-fatals
  from a single screen open. The per-row detail is aggregated into one
  `logError`.
- **Not silent.** It is reported at **error** level so it reaches Crashlytics —
  a malformed server payload is an operator-visible event — with the stack
  trace of the first failure and `TransactionParseException(dropped, total)`,
  a value-free stand-in whose `toString()` is counts only.

**Partial responses are not surfaced to the user, deliberately.**
`TransactionProvider` has `TransactionState.{initial,loading,loaded,error}` and
a single `errorMessage`; there is no partial-results state, and none was added.
A load that drops rows reports `loaded` with the rows that parsed. The rest of
the history stays usable and no error banner appears — an alarming message
about a payload the user cannot act on is worse than a short list. The signal
for a dropped row is the Crashlytics report, which is where it can actually be
acted on. If a partial-results state is ever wanted, it belongs in
`TransactionProvider` alongside `errorMessage`, not in the service.

Regression: the `never reaches the log` / `is reported, not silent` /
`not used as the diagnostic key` / `one report, not one per row` cases in the
same file. Reinstating `'#$i $e'` in place of the classifier fails three of
them.

## A real cohort does not imply a per-category comparison

`hasSufficientPeerData()` gates the peer widgets on the endpoint reporting a
cohort and an overall peer figure (`peer_average` at the time; `peer_median`
since #282, which stopped publishing a mean). That closed the no-peers case. It
did not close the layer beneath it.

`SpendingTrendsComparisonWidget` draws one row per spending category, and each
row read `peerData['categories'][c]['peer_average']` — a key
`/api/cohort/peer_comparison` **never sends**. Its success branch returns ten
keys (`your_spending`, `peer_average`, `peer_median`, `percentile`,
`comparison`, `savings_potential`, `peer_count`, `income_bracket`,
`analysis_period_days`, `note`) and no `categories` map at all. Every row therefore
fell through to:

    ?? userAmount * 1.15

So for a user **with a genuine cohort**, the "Peers" figure beside each
category was their own spending plus 15 %, and because
`isUserBetter = userAmount < peerAmount` compares a number against itself
times 1.15, it was true for every category, always — a green thumbs-up on
every line of the card, derived from nothing. Reached from
`insights_screen.dart:169` -> `ApiService.getPeerComparison()` ->
`insights_screen.dart:489`.

`PeerSpendingInsightsWidget` next door had the same fallback with `* 1.2`. It
has no callers, but the constant is worse there: `(u - 1.2u) / 1.2u` does not
depend on `u`, so `getPeerComparisonMessage` rendered "You spend 17 % less on
{category} than other {tier}s" for every category and every user.

Rules:

- **A guard at the envelope is not a guard at the field.** `peer_count > 0`
  says a cohort exists; it says nothing about whether the server priced any
  particular category. Check the field you are about to render, not the
  envelope around it.
- **No per-category fallback.** A category the server did not price is not
  shown. If no category is priced, the card does not render — a "Spending vs
  Peers" heading over rows built from the user's own numbers is worse than no
  card.
- **Watch for a comparison against a scaled copy of the same input.** Any
  `x` vs `x * k` comparison has a constant answer. It will look like a finding
  and always say the same thing.

Note the test that let this through: `renders the comparison when peers really
exist` asserted `find.text('Spending vs Peers')` and nothing else, so it stayed
green while the fabricated `$230` sat directly beneath that heading. Assert on
the number, not the heading.

Regression: the `with a real cohort but no per-category peer data` and
`PeerSpendingInsightsWidget` groups in
`mobile_app/test/widgets/peer_comparison_no_peers_test.dart`. Reinstating
either multiplier fails two of them.

## Crashlytics receives failure structure, never the user's data

`LoggingService` forwards error/critical entries to Crashlytics in non-debug
builds, and Crashlytics is on whenever Firebase is configured — which the
release build is, because Firebase is what enables push (`main.dart` calls
`setCrashlyticsCollectionEnabled(true)` unconditionally once it initialises).
`_sendToCrashlytics` used to copy every `extra` value into a custom key with
`toString()`, and `_maskPIIInMap` only rewrites **String** values, so numbers
and nested Maps went out unchanged. Reproduced on efbde78 through the real
AddExpenseScreen: saving an expense offline sent `extra_amount = 42.17` and
`extra_category = Food & Dining`. `expense_state_service` sent the whole
expense Map; the Dio interceptor sent every error response body as
`extra_errorData` (the 422 for an amount over the cap echoes
`provided_amount`).

The contract (`lib/utils/crash_report_sanitizer.dart`):

- `_sendToCrashlytics` takes a `CrashReport`, never the `LogEntry`, so it
  cannot reach raw `extra` even by accident. `crashReportFor(entry)` builds it.
- `extra` is **allow-listed** (`kCrashSafeExtraKeys`: status code, operation,
  error type, severity, retry flag, attempt counts, endpoint path, stack
  trace...). Allowed values pass only as `bool`, `int` or scrubbed `String`;
  a `double`, Map, List or any other object is dropped even under an allowed
  key. Dropped keys are counted (`extra_redacted_count`), not named. `url` /
  `endpoint` are reduced to the path. Adding a key to the allow-list is a
  privacy decision.
- Free text (the message, the error string, allowed String values) goes
  through `scrubCrashText`: sensitive key/value pairs in JSON or Dart
  `Map.toString()` dumps, e-mail addresses (including the local mask's
  `da***@domain`), Bearer headers, JWTs and long random tokens, URL query
  strings, currency amounts, decimals, grouped thousands and integers of 4+
  digits are removed; HTTP status codes, small counts and stack-trace
  structure survive. Bounded to 1000 chars.
- No user identifier is attached: the `setUserIdentifier(extra['user_id'])`
  path is gone.
- The call sites still pass `amount` etc. in `extra`; that stays in local
  history and debug console only. Do not "fix" them one by one instead of at
  the sink — `financial_error_service` spreads caller-supplied context maps
  into `extra`, so no call-site list is complete.

Residual, deliberately not closed: uncaught errors (`FlutterError.onError`,
`PlatformDispatcher.onError` in `main.dart`) go to Crashlytics directly as
crash reports, not through LoggingService. A bare integer of 1-3 digits with
no currency symbol inside free text is kept (it is indistinguishable from a
status code or count).

Regression: `test/utils/crash_report_sanitizer_test.dart` (every value type,
nested structures, exception strings, the backend's real 422 bodies, query
strings, tokens, the removed identifier, and the diagnostics that must
survive) and `test/services/crashlytics_no_financial_values_test.dart` (the
three leaking call-site shapes through the real LoggingService).

## An aggregate over one person is that person's data

`/api/cohort/peer_comparison` compared the caller against everyone within
±20 % of the caller's **own** income and published `peer_average`,
`peer_median`, `percentile`, `comparison` and `savings_potential` as soon as
**one** of them had spent anything.

Reproduced against the real route: a victim on $7,777/month with expenses of
$111.11 and $222.22 made the endpoint answer another account with

    peer_average = 333.33, peer_median = 333.33, peer_count = 1

— that victim's exact 30-day spending, relabelled as a cohort statistic.
Sweeping the caller's own (writable, `PATCH /api/users/me`) income and reading
`peer_count` located another user's income to within a rounding error. README.md
calls this feature "anonymized peer comparison" and PRIVACY_POLICY.md says peer
data is "aggregated and anonymized".

### A minimum cohort size is not enough on its own

The first fix (fixed tiers, k = 10, `peer_count` rounded down to a multiple of
10) was broken by adversarial review. All of the following were reproduced
against it, not argued:

- **The caller's own spending was a search probe.** `percentile` ranked the
  caller against the *raw* totals. Stepping one's own spending and watching the
  rank move recovered **every** member's exact 30-day total (200/200 simulated
  cohorts of 10–30, ~640 queries each). `comparison` and `savings_potential`
  were computed against the raw median, so the flip point (or `your_spending −
  savings_potential`) gave the median to the cent.
- **The odd-n median was one member's exact total.**
- **A rounded count still moves.** `19 → 20` is visible, and then
  `20·avg' − 19·avg` is the joiner's exact spending (500/500).
- **Rounding a mean does not hide it.** With ONE extra account in the tier, the
  attacker steps that account's spending a cent at a time, finds two rounding
  edges of the published mean, and gets the cohort's exact size and exact sum —
  at every increment tried, $10 through $250. A mean is linear in every member;
  deterministic rounding of a linear statistic is invertible by anyone who
  controls one input.

### The contract (`_peer_comparison_payload`, app/api/cohort/routes.py)

- **Nothing below 10 contributing peers** (`MIN_PEER_COHORT`). The count is of
  peers who actually spent in the window — a tier of 50 where one person spent
  is a cohort of one. Suppressed answers use the existing
  `insufficient_peer_data` envelope and are identical whether the tier has 0 or
  9 contributors.
- **One statistic: `peer_median`** = `median_low` of the contributors' totals,
  rounded half-up to `PEER_MEDIAN_INCREMENT` ($100). `median_low` is always a
  single member's figure, never the mean of two: against a caller who controls
  one input it behaves as a clamp, so the most it gives away is the neighbouring
  member's $100 bucket. An interpolated median is linear in that input and
  gives it away exactly. Do not make the increment finer to "improve accuracy" —
  it is the only thing between the median and a real member's total. At $100
  the published median is within 0.2–1.8 % of the true one across the tiers.
- **`peer_average` and `percentile` are always null.** Neither can be published
  from a deterministic system without re-opening the attacks above.
- **`comparison` and `savings_potential` use the PUBLISHED median** and the
  caller's own spending only. They are arithmetic on what the response already
  says, so sweeping one's own spending reveals nothing more.
- **`peer_count` is the constant 10** ("at least 10") whenever anything is
  published. It is a floor, not a size — clients must not display or reuse it
  as a sample size (`SocialComparisonService` no longer does).
- **The cohort is a fixed income tier**, monthly `(0, 3000]`, `(3000, 4800]`,
  `(4800, 7200]`, `(7200, 12000]`, `(12000, ∞)` from the pinned `US` ladder. An
  income of 0, negative or NULL is in no tier. `_peer_tier()` and the SQL filter
  read the same Decimal bounds with the same `>` / `<=`, so an exact edge
  (3000.00) belongs to exactly one tier. The caller **can** choose which of the
  five tiers to look at by editing income — that is five fixed cohorts, each
  showing what every member of it sees — but cannot slide a window past one
  person. The region is pinned; `user.region` is client-settable.

Mobile: `hasSufficientPeerData()` keys on `peer_median`, and
`PeerComparisonCard` shows "Peer Median" plus the server's `note` and no
percentile. Requiring `percentile != null` there would tell a user with a real
cohort that not enough people have joined.

### Residual — not closed, do not claim otherwise

What a single account can learn FROM THE RESPONSE is proven to be a function
of the tier's $100-rounded contributor totals and of whether there are at
least 10 of them (rounding half-up is monotone, so it commutes with taking an
order statistic). One account never observes a cohort that contains itself.
Response TIMING adds a coarse head-count of the tier (see Timing below). What
is left:

- **Multiple accounts — the main residual.** Registration is open (5 per hour
  per client, no email-verification gate on authenticated routes). Accounts
  placed in a tier can:
  - learn the exact number of real contributors at ANY size: below 10 as the
    number of extra contributing accounts it takes to make the tier publish,
    and at 10 or more by adding accounts with a huge total until `median_low`
    lands on one of them (n + 1 such accounts; reproduced for every n from 10
    to 60);
  - move which member `median_low` lands on, and so read every real member's
    $100 bucket;
  - with 9 contributing accounts beside a lone real member, plus a 10th
    account to ask (the caller is never in its own cohort), publish that
    member's 30-day spending to ±$50 — and then watch that bucket, and the
    member's arrival/departure, over time.

  Nothing finer than the $100 bucket is recoverable from any one response,
  however many accounts are used. Over time, the moment a watched member's
  bucket changes, combined with outside knowledge of one of their
  transactions, could narrow it further (plausible, not reproduced).
  Closing this needs contributor eligibility (verified email, account age,
  spending on several distinct days) or registration controls. That is a
  product decision and is not in this change. Do not describe the feature as
  anonymous against a multi-account attacker.
- **The median is an order statistic.** Every response says, in effect,
  "one member of this tier spent roughly $X". It is unlinked to an identity and
  coarse, but it is about a real person.
- **Temporal, single account.** One account sees the rounded median and the
  publish/suppress flag change over time: that something changed, not whose
  or by how much. (With extra accounts, see above; for timing, see below.)
- **Timing — a tier head-count, not amounts.** `_peer_spending_by_user` is
  one query that always runs. The old "look up members, skip if none" path
  made an empty tier measurably faster, and `X-Response-Time-MS` is on every
  response, so one caller could tell that a single person had an income in a
  tier with no contributors; that single person is no longer distinguishable.
  But the timing is NOT tier-independent. PostgreSQL picks this query's join
  from its statistics estimate of how many users hold an income in the tier:
  nested loop for an empty or near-empty tier, hash join with a scan of
  `transactions` once there are around eight income holders (on a 750-user,
  9k-transaction table; the point moves with table size and follows the next
  ANALYZE, which autovacuum runs by itself). Locally that is ~4 ms against
  ~7 ms with zero contributors and a byte-identical body — reproduced
  through the real PATCH and GET routes by one account. So one account can
  learn, per tier, whether it holds more than a handful of income holders;
  extra accounts can move the count across the flip point and read it
  exactly. It is a head-count of the tier, never a member's amount or who
  they are. Response time also grows with a tier's transaction volume.
  Removing the channel needs a tier-independent query (aggregate every tier
  on each request, or cache it, and pick the caller's tier in Python — a
  cost that grows with all users' 30-day transactions) or dropping the
  response-time headers (global middleware; network timing remains). Neither
  is in this change. Do not reintroduce a short-circuit.
- NaN/Infinity: `PATCH /users/me` accepts both (500, but the value is
  committed); such a caller gets no comparison, and PostgreSQL counts such a
  peer in the top tier. A NaN/infinite spending total is skipped rather than
  counted. Input validation on `UserUpdateIn` is the real fix, elsewhere.
- `/api/cohort/insights` reads no peer data. `UserPreference.peer_comparison`
  (default False, settable via `/behavior/preferences`) is not consulted
  here; if it was meant as data-sharing consent, that is a separate decision.

Regression: `app/tests/test_cohort_peer_anonymity.py` — exact cohorts of
0/1/9/10/11/19/20 against the real route and the shipped constant, the
threshold in every one of the five tiers, every tier edge against a
hand-written table, the region pin, one-query-always (in the helper, and
through the route: the same SQL, headers and body for an empty tier, a
non-contributing member and nine contributors), and the oracle/differencing
properties. The DB tests run in a rolled-back transaction that hides every
other suite's users, so cohorts are exact — do not replace that with a
threshold monkeypatched relative to whatever the shared database holds (that
version passed against the vulnerable endpoint). 32 distinct production
mutations (threshold and k in any tier, tier filter and edges, region, count,
mean, median, percentile, raw-median comparison, sliding window, contributor
counting, the empty-tier short-circuit, non-finite totals) each fail it, and
so do 14 of the final reviewer's 15 (a route-level membership pre-check and
a count leaked in a header included). The survivor drops NaN/Infinity-income
peers from the top tier, which leaks nothing. The route test pins the work,
not the timing (see Timing above). Mobile: `peer_comparison_no_peers_test.dart`
and `social_comparison_no_fabricated_peers_test.dart`.

## An income tier is not a health score

`GET /api/ai/financial-health-score` answered an account with **no
transactions at all** with the income tier's *expectation* threshold,
presented as that person's own score. `_get_budgeting_threshold` returns
`70 + {low -5, lower_middle -2, middle 0, upper_middle +3, high +5}` — what
someone in that tier is expected to achieve — and the no-data branch of
`AIFinancialAnalyzer.calculate_financial_health_score()` published it as
`score`, ran it through `_score_to_grade`, copied it into four components and
added `trend: "stable"`.

Reproduced on `562a3a8` through the real route, on accounts whose ledger was
empty:

    monthly income  2500 -> score 68, grade "C+"
    monthly income  5000 -> score 73, grade "C"
    monthly income  9000 -> score 73, grade "C"
    monthly income 20000 -> score 75, grade "C"

    components: {budgeting, saving, debt_management, spending_efficiency}
                all equal to that one number

The component names are the tell: the real calculation below it produces
`budgeting` / `spending_efficiency` / `saving_potential` / `consistency`, and
never `saving` or `debt_management`. The number moved only with income — the
same user, with the same (empty) ledger, was a "C" on $5,000 and a "C" on
$20,000 because the tier bonus differed.

`insights_screen._buildFinancialHealthCard` renders "Add more transactions to
calculate your financial health score" only when score/grade are null. This
branch is why that guard never fired: the server always filled them in.

### The contract

- **No usable ledger data -> no assessment.** `score`, `grade` and `trend` are
  null, `components` is `{}`, and `status: "insufficient_data"` says why.
  "No usable data" is what `_load_spending_data` returns nothing for: no
  transactions, only soft-deleted ones, or only ones older than its 6-month
  window. Guidance (`improvements`) is still offered — advice is not a verdict.
- **Do not substitute a replacement figure.** Not the tier threshold, not a
  "neutral" 50, not the last known score. Every other no-data path in this
  analyzer already answers empty / `confidence: 0.0`; this one now matches.
- **Sparse is not insufficient.** One real transaction is measured, not
  suppressed. The fix removes fabrication, it does not add a minimum-activity
  gate — adding one would be a product decision, not a correction.
- **The failure envelope is unchanged**: a raised analyzer still answers 200
  with nulls and an `error` key, so the screen degrades rather than 500s.
- Mobile keys on `hasFinancialHealthScore()` (`utils/health_score_data.dart`),
  which requires a non-null score AND grade and rejects
  `status: "insufficient_data"` outright. It lives beside the rule it mirrors,
  `hasSufficientPeerData()`, so a later `?? 75` cannot put a grade back on the
  card — a `75` / `"B+"` default is what #278 already had to remove once.

Not touched here, and deliberately: `_calculate_health_trend` returns
`"stable"` for any ledger under 60 transactions (a separate finding);
`PredictiveAnalyticsWidget` defaults this endpoint's absent `risk_level` to
`"moderate"`, but the widget has no callers in `lib/` and renders nowhere.

Regression: `app/tests/test_health_score_insufficient_data.py` (16 cases,
real route and real DB in a rolled-back transaction) and
`mobile_app/test/utils/health_score_data_test.dart`. Restoring the tier
baseline fails 10 of the backend cases; a fixed 50/"C" fails 9; dropping
`status` alone fails 8. On the client, ignoring `status` fails 1 and treating
any envelope as an assessment fails 5.

## Android release build: R8 and Play Core

CI builds only a debug APK, so nothing gated the minified release build. On
960d146 `flutter build appbundle --release` (Flutter 3.35.4, the CI pin)
failed in `:app:minifyReleaseWithR8` on 11 missing
`com.google.android.play.core.*` classes. Every reference comes from Flutter's
deferred-components embedding: `PlayStoreDeferredComponentManager` is built
only by `FlutterPlayStoreSplitApplication`, which nothing constructs unless the
manifest names it as the Application class. MITA's merged release manifest
uses `android.app.Application` and the app has no deferred components; a scan
of every release class input found no other Play Core reference (Firebase and
plugins included). The blanket `-keep class io.flutter.** { *; }` rules in
`proguard-rules.pro` keep those unused classes, which is what makes R8 resolve
their references.

`proguard-rules.pro` therefore ends with `-dontwarn com.google.android.play.core.**`.
Do not remove it while the `io.flutter.**` keep rules stay, and do not add the
Play Core dependency to satisfy R8 — it is not needed at runtime. If deferred
components are ever adopted, add the real dependency and drop the rule.
Verified: release AAB builds and is signed by the configured key (the Gradle
guard still refuses to build an unsigned or debug-signed release); a
Firebase-enabled release APK cold-starts on an API 36 emulator through the FCM
permission prompt to the login screen with no fatal or Play Core errors.

## Budget Optimization is not scored against invented weights

Insights -> Recommendations rendered a "Budget Optimization" card for any user
with income and one expense this month. `CohortService.getCohortBudgetOptimization`
compared month-to-date `TransactionProvider.spendingByCategory` against
`IncomeService.getDefaultBudgetWeights(tier)` — hard-coded tier fractions, not
the user's saved plan. Those weights are keyed `housing` and `savings`, which no
recordable expense category produces (the app records `rent` / `mortgage`), so
both always read $0. Reproduced on 3aa52b7 with income $5,000, rent $1,500 and
food $300: score **50%**, "You have room to increase housing spending by
$1750", and rent ignored entirely.

The card, its state and its computation were removed from `insights_screen.dart`
for the initial release. `getCohortBudgetOptimization` is left in
`cohort_service.dart` with no production caller. **Rebuild the card from the
persisted `daily_plan` allocation, never from tier weights**, and do not bring
back a placeholder, fixed or tier-derived score.

Regression: `mobile_app/test/screens/insights_no_budget_optimization_test.dart`
(income + a real rent expense, every network call failing; fails if the card,
its score, or its category advice renders).

## Swept and found clean (do not re-derive)

Recorded so a later audit does not spend the effort again. Each was checked to
the point of proof, not skimmed.

**Divisions that look unguarded but cannot produce NaN/Infinity.** Dart's
`clamp()` on NaN returns a *bound* (so a bad ratio silently becomes the worst
legal value rather than NaN), `toStringAsFixed` renders the literal `"NaN"` /
`"Infinity"`, and `.round()` **throws** `Unsupported operation`. Of 34
unguarded divisions in live files: `social_comparison_service` is guarded at
its call site (`peerAverage <= 0` returns early); `cohort_service:587`'s map is
built by `currentAllocations.forEach` and the only caller guards
`categoryTotals.isNotEmpty`; `income_service:295` guards on the line above;
`onboarding_progress_indicator` takes `totalSteps: 7` at all six call sites.
The rest are dead: `smart_goal_engine` and `enhanced_budget_service` have no
importers, `dynamic_threshold_service` is imported only by the former, and
`predictive_budget_service`'s "Risk of exceeding monthly budget by
{Infinity}%" alert sits inside `generateBudgetIntelligence`, which has no
external callers.

**Transaction input validation.** `TxnIn.amount` is
`condecimal(max_digits=12, decimal_places=2, gt=0)` *plus* a MIN/MAX sanitizer;
`category` is length-bounded; `tags` capped at 10; `confidence_score` is
`ge=0.0, le=1.0`; `spent_at` defaults to now, coerces naive timestamps to UTC
(explicitly to avoid a 500 on an aware/naive comparison), and rejects dates
more than a day ahead or past retention.

**Other list parsers.** Only `TransactionService` needed per-row isolation.
Goals hard-cast but `goals.created_at` / `.title` are `nullable=False`, so the
payload cannot occur; habits share the nullable gap but `Habit.fromJson` is
defensive throughout. The other 109 hard casts in `lib/models` are not worth
churning.

**Transaction rebalance contract.** `TxnOut` does not declare `rebalanced`, but
`FinancialResponseHelper.transaction_created` deliberately copies `rebalanced`
/ `rebalance_covered` / `rebalance_fully_covered` onto the top-level payload
because the Flutter model reads them there. The rebalance banner and the
redistribution-history refresh both work. Do not "fix" this by adding the
fields to `TxnOut`.

## Concurrency tests: configure shared mocks before the threads start

`unittest.mock.patch.object` swaps an attribute on a shared object and
restores it on exit; it is not thread-safe. Twenty workers each patching
`mock_redis_client.get` overlapped, so a worker read another worker's value:
Backend CI run 42068342358 failed `test_concurrent_progressive_penalties`
with "Inconsistent penalties for count 14: {1.5, 2.5}" — a race in the test,
not in `AdvancedRateLimiter` (under forced thread switching, 1,180 of 6,000
reads got another worker's count). Rule: give a shared mock ONE stable
behaviour before submitting work (here `get.side_effect` keyed by each
client's real penalty key), and assert the documented values, not only
their consistency. Never change thresholds, skip or retry a concurrency test
to make it pass.

The same applies to time. JWT `exp` is a whole second (`_create_token`
stores `int(expire.timestamp())`), so a token asked for N seconds lives
between N-1 and N seconds. A "1-second" token created at .998 of a second
is already expired when first checked: `test_token_expiration_handling`
failed that way in Backend CI run 42597950901, and failed 5/5 when forced to
that moment. Rule: give a short-lived token at least 2 seconds more than the
test needs, and wait for its own `exp` claim, never a fixed sleep.

## ChatGPT app (MCP service) — branch feat/chatgpt-plugin

A read/write ChatGPT app (free v1) is being built as a **separate service in
this repo** (`app/mcp/`, `python -m app.mcp`). Design:
`docs/adr/ADR-chatgpt-mcp-app.md`; v1 plan of record:
`docs/chatgpt-app/product-v1-master-plan.md`. Audits: `docs/chatgpt-app/`.
Rules:

- **No tool takes a user id.** Identity comes from the verified access token
  only; `tests_mcp/test_tool_contract.py` enforces it on every input schema.
  Every tool also rejects undeclared arguments (`additionalProperties: false`,
  `server.forbid_unknown_arguments`): a smuggled `user_id`/`email` is an error.
- **Read tools are read-only by construction.** They run inside
  `SET TRANSACTION READ ONLY`; never call `ensure_month_plan*` from a read
  tool (it writes). An unmaterialized month is `plan_status: "not_generated"`.
- **Write tools** (`McpRuntime.execute_write`) get a session from
  `tool_write_session`: the body commits its own unit of work, the scope rolls
  back anything uncommitted (`update_transaction` mutates `spent_at` after its
  commit — that must never be flushed). Reuse the domain writers; a batch uses
  `expense_tracker.add_transactions_to_ledger` (no commit) + one commit.
- **Annotations are facts.** `test_tool_contract.EXPECTED` lists every tool's
  read/destructive/idempotent semantics; overwrite, delete or a send that
  cannot be taken back ⇒ destructive (`submit_feedback` since 2026-10-27:
  OpenAI counts "sending messages … you can't undo"). Justification text per
  tool: `docs/chatgpt-app/review/annotation-justifications.md` — keep it in
  step with `EXPECTED`.
  Create tools take an `idempotency_key` (scoped by user, operation and the
  hashed `openai/session`), which is what makes `idempotentHint` true.
- **The profile tool returns OpenAI's standard profile, nothing else.**
  `get_profile` carries `_meta["openai/profile"]: true`, so its result must
  match OpenAI's profile schema (`id`, optional `name`/`email`/`nickname`,
  `additionalProperties: false`; "an invalid response can prevent account
  connection"). `ProfileOut` publishes exactly that schema and leaves an
  unset name out (never null); currency and timezone live in
  `get_setup_status` and every money result. Never add a field to
  `ProfileOut`; `test_tool_contract.py` validates real responses against
  OpenAI's schema.
- **One account system, one policy.** The ChatGPT sign-up page and mobile
  `/register` share `app/core/email_policy.py`, `app/core/password_policy.py`,
  `app/core/financial_constants.py` and `app/services/user_registration.py`
  (all dependency-free: the MCP image has no fastapi/firebase/bleach/sentry).
  Change a rule there, never by copying it. ChatGPT-created accounts get
  `country = "ZZ"` (not stated) and the API defaults (USD/UTC/0); what the user
  actually stated is tracked in `mcp_user_profiles.*_confirmed_at`.
- **Analytics is allow-listed, consented and out of band** (`app/mcp/analytics.py`):
  no amounts, merchants, titles, free text or raw ids; keys only for users who
  ticked the consent box; written after the call, never able to fail it.
  `EventRecord.row()` is exactly what may be stored; `user_id` never is.
  **The box starts unticked** (owner decision 2026-10-25): ticking is the
  consent; on sign-in an unticked box keeps the account's earlier choice and
  never deletes anything (`login._record_usage_choice`); only
  `set_usage_analytics(false)` withdraws, and it deletes the linked events.
- **Idempotency** (`app/mcp/idempotency.py`): the key record is inserted BEFORE
  the rows, in the same transaction, so a racing twin blocks on its primary key
  and replays (`tests_mcp/test_idempotency_concurrency.py` forces the race).
  Never deduplicate by content — two real €3.50 coffees are two expenses.
- **Expenses are addressed by opaque refs** (`tx_…`, AES-SIV of the id with the
  user id as associated data, `app/mcp/crypto.py`): another user's ref does
  not decrypt, so it is "not found", never their expense. List cursors and
  budget drafts are HMAC-bound to the user (and the cursor to its query).
- **MCP writes reuse the API's update/delete** (`app/api/transactions/services.py`)
  and pass `{id, timezone}` from `UserContext`, not the ORM user (those helpers
  call `ZoneInfo(user.timezone)` after their commit). Push alerts (budget,
  velocity, large transaction) need Firebase and are NOT sent for expenses
  recorded in ChatGPT; the plan itself is updated identically.
- **Recurring and goal writes** reuse `scheduled_expense_service.create_scheduled_expense`
  and the API's goal construction (`Goal.update_progress`,
  `goal_budget_sync.sync_goal_to_daily_plan`). A due date is computed only from
  what the user said (day of month / weekday / first date) — with none of them
  the tool refuses so ChatGPT asks. Goals have no Premium gate in ChatGPT (v1 is
  free); the plan reservation runs in a SAVEPOINT and never fails the goal
  (F-1: a second dated goal cannot reserve; the result says so).
- **Offer only what a tool can do.** A goal cannot be changed after creation
  (no contribution, target date, added money or deletion from ChatGPT); only a
  target date at creation makes MITA set money aside. `GOAL_LIMITS` states this
  in both goal descriptions and in the no-date result — real ChatGPT offered
  "€400 a month toward your Emergency Fund" before it did. Adding such a
  capability means a real tool plus tests, never softer wording.
- **Reviewed budget == saved budget.** `preview_monthly_budget` is read-only:
  it computes a draft (`app/mcp/queries/budget_draft.py`) from stated facts
  only — income, savings target, saved obligations — through
  `monthly_plan_service.allocations_from_profile` (the engine onboarding uses)
  and `month_calendar`, and returns a signed token holding the month and the
  draft's digest (never the numbers). `save_monthly_budget` rebuilds the draft
  under the ledger lock and saves it only if the digest is unchanged, via
  `replace_month_plan` (goal reservations kept, transaction-generated rows
  re-derived). History only adds warnings (since 2.11 a habit in the user's
  history, their stated purchases and official figures also set MITA's own
  lines — "Economic personalization" below; read inside the same
  transaction, so the digest still covers them). Drafts live `DRAFT_TTL` (2 hours):
  a freshness bound only — integrity is the digest re-check under the lock,
  refused changed inputs and refused ended months. Before a first budget the
  setup step is `ask_about_obligations` (no regular payments saved); a preview
  without obligations carries a "default draft" warning. Never mandatory. After a save the visible
  `planned_amount` can differ from the preview by MITA's in-month
  redistribution; the BASE plan (adjustment backed out) is the reviewed one.
  Saved obligations are laid out in full on their due dates
  (`ObligationOut.due_dates`; `month_calendar(…, bills)`), never spread. What
  differs from the saved month is said line by line (`changes`,
  `schedule_changes` — "A preview explains only what the plans show" below).
- **The user's own budget lines** (F-11, owner decision 2026-10-28,
  `docs/chatgpt-app/user-budget-lines.md`). "Fuel €200", "Cigarettes €200":
  a free-form line `"my:<label>"` stored as a normal plan line and as the
  category of the expenses recorded against it (`budget_line` on the
  transaction tools). ChatGPT maps words to lines and says which MITA engine
  lines a user line `replaces`; MITA never interprets words — never add a
  category for a user's phrase. `mcp_budget_lines` (0040) keeps only
  `replaces`. The engine keeps user lines exact and scales only its own;
  bills + savings + user lines over the income is `PlanDoesNotFit`, never a
  shrink. The rebalancer never takes from a user line nor covers one from other
  lines. A user line is never a bill (not a recordable category). Tests:
  `tests_mcp/test_user_budget_lines.py`, `app/tests/test_user_budget_lines.py`.
- **Set-aside money is never spendable** (owner decision, 2026-10-23).
  `SET_ASIDE_CATEGORIES` (`app/core/category_priority.py`: the savings line,
  emergency savings, `goal_savings`, investment contributions) is narrower
  than SACRED, whose rent and utilities do get paid. `compute_forecast`
  returns `savings_set_aside` = Σ per set-aside line max(0, planned −
  deposited) and `safe_daily_limit = (remaining_budget − savings_set_aside)
  / days_remaining` (Decimal, half-up); `get_budget_status.today` leaves
  those lines out. Status / projection still compare with the whole plan and
  their linear pace counts rent paid on the 1st as daily spending: known,
  deferred, not to be "fixed" for savings alone (it would read "danger" all
  month for savers). The mobile `/api/scheduled-expenses` impact still
  counts savings (debt). Exact figures: `tests_mcp/test_spendable_forecast.py`.
- **Bills come first** (owner decision, 2026-10-25). `compute_forecast(...,
  commitments=commitment_expectations(base, saved_due))` returns
  `commitments_reserved` and `safe_daily_limit = (remaining − savings_set_aside
  − commitments_reserved) / days_remaining`. A bill (`is_bill_line`: SACRED,
  not set aside AND recordable — rent, mortgage, utilities — or a recordable
  saved payment's category due this month) needs its **base**
  plan (`monthly_plan_service.base_totals_by_category` / `month_base_plan`:
  rebalancing backed out — a rebalancing credit is never a second bill) or the
  saved payments due when more (`app/services/monthly_obligations.py`, the one
  "due this month" rule, also the reviewed budget's); the reserve is that minus
  what the expenses LINKED to the saved payment paid (capped per due date),
  never below 0 — since 2026-11-03 never what is recorded in its category
  (see "Behavioral budget" below); a rent / mortgage / utilities line with no
  saved payment behind it keeps the category rule. Recordable = an expense can be stored under that category
  (`VALID_TRANSACTION_CATEGORIES`): the engine's default "insurance medical"
  allowance (every budget has one; `preview_monthly_budget` lists it as
  flexible spending) can never be recorded against, so holding it would count
  a paid bill twice — it is everyday money (refined 2026-10-26,
  `docs/chatgpt-app/r3-bills-reserve.md`). Needs are computed per STORED
  category and only then keyed by display line, so a saved `public_transport`
  pass never takes the "transport public" allowance with it. MCP
  (`queries/plan.month_commitments`, the calendar) and the mobile `GET
  /api/budget/forecast` (user's local day since F-9) pass the same
  commitments; `live_status.daily_budget` leaves set-aside lines out.
  `queries/plan.bill_line_keys` is the one display-line rule: the calendar's
  "Bills & commitments" group and `get_budget_status.today.everyday_*` (today
  without bills). The same bills (`expense_tracker.month_bill_lines`)
  are never rebalancing donors, and a payment linked to one is matched to
  its dated rows (its own due date first) and moves only that line's money
  (`bill_timing.retime_bill_lines`, owner decision 2026-11-02,
  `docs/chatgpt-app/bill-due-dates.md`): a bill paid early, late or in parts
  is not overspending; only spending beyond the line's whole month is. The calendar's
  `left_to_spend` excludes the reserve. Negative averages are allowed (bills
  due beyond what the plan leaves). Exact figures:
  `tests_mcp/test_bills_reserve.py` (the scenario matrix),
  `tests_mcp/test_money_consistency.py`, `test_calendar.py`,
  `app/tests/test_budget_forecast_local_day.py`.
- **Behavioral budget** (owner brief 2026-11-03, MCP 2.7.0, migrations 0041
  and 0042; rules: `docs/chatgpt-app/behavioral-budget.md`). Rules:
  - **Only a linked expense pays an obligation.** `obligation_payments`
    (expense → saved payment + due date, one due date per expense, in parts
    allowed) is the only thing that settles a saved payment; a purchase in
    the same category is ordinary spending (a car part is not the car loan).
    A linked expense pays its due date up to that date's amount; more is
    spending beyond the bill, never another due date's payment. Existing
    expenses are never linked by MITA. ChatGPT links with `obligation_ref`
    on `add_transaction(s)` / `update_transaction` (`""` unlinks); an
    unlinked expense in the category of an unpaid saved payment gets a note
    so ChatGPT asks.
  - **An obligation has its own plan line** `bill:<digest>`
    (`obligation_lines.bill_key`: a one-way SHA-256 of its id — the id never
    leaves MITA; refs are `ob_…`, AES-SIV bound to the user). One keying rule
    for the ledger and every MCP read: `obligation_lines.plan_line_of`.
    Labels come from `queries/obligations.obligation_names` (never the key).
  - **Line kinds** are stamped on every row of a month laid out since 2.7.0
    (`plan_json["_mita_line_kind_v1"]`: obligation / planned / flexible /
    set_aside; `spending_schedule.line_kinds_of`). Planned and flexible lines
    self-settle in `rebuild_month_plan` (their own money follows their
    spending; only spending beyond the line's month is redistributed). A
    month without kinds is legacy: untouched until the user saves it again.
  - **Never invent purchase dates.** A line without a stated pattern is
    flexible (even over every day, shown as an average); planned lines split
    exactly over real dates (`spending_schedule.purchase_dates`, integer
    cents, no four-week months). Patterns are stated, never inferred
    (`spending_patterns.source = user_confirmed` only). A frequency without a
    day ("about once a week") gets dates MITA PROPOSES, always labelled
    (`proposed`, `purchase_dates_stated: false`).
  - **The per-day figure is the month's, drawn as a layer — never a date's
    amount, never advice.** Flexible lines carry the forecast engine's pace
    (`pace_per_day` vs `planned_per_day`, the even pace, `pace_status`,
    `days_until_exhausted`) and the revised `left_per_day`;
    `summary.flexible_per_day` is never more than the safe average a day
    (`safe_daily_limit`, floored at 0). Never a second calculation of pace.
    Since 2.11.0 the calendar draws it on today and every date ahead as the
    "≈" average left per day, beside and never inside the date's amount (see
    "The average left per day is a layer, never an event" below).
  - **Freed money is shown** (`preview_monthly_budget.freed_money`, F-12):
    a `not_applicable` line's money vs the same engine run keeping it;
    explicit redistribution only through `budget_lines`.
  - **Preferences never change a saved plan by themselves**:
    `save_spending_patterns` persists; `preview_monthly_budget
    (spending_patterns=…)` shows a change unsaved; `save_monthly_budget`
    saves the plan, its kinds and the preview's patterns together (digest
    covers kinds and patterns). The rollover of a month with kinds re-lays
    it from the stored patterns and the obligations due NOW.
  - **The mobile forecast and ChatGPT share** `obligation_lines.month_commitments`
    (`commitments_paid` in `compute_forecast`); the MCP role needs the 0041 /
    0042 grants in `scripts/mcp/mcp_service_role.sql`.
  - **Not ready without its tables and grants.** A table the service needs
    goes into `app/mcp/__main__.REQUIRED_TABLES` and the role's grants
    (`tests_mcp/test_readiness.py`): `/health` stays 503 until every one is
    visible to `mita_mcp`, so a deployment that outruns its migration never
    becomes healthy. `scripts/mcp/smoke_behavioral_270.py` drives the 2.7.0
    writes over HTTP; run it against a server connected as `mita_mcp`.
  - Exact figures: `tests_mcp/test_obligation_payments.py`,
    `tests_mcp/test_behavioral_budget.py`; F-8/R3 suites rewritten to identity.
- **2.8 personalized onboarding and regional context** (owner brief
  2026-11-04, MCP 2.8.0, migration 0043; rules and decisions:
  `docs/chatgpt-app/personalization-2.8.md`). Rules:
  - **Country only** — never a city, address or coordinates as a tool input
    (OpenAI plugin guidelines; `test_tool_contract` LOCATION_FIELD). ChatGPT's
    `_meta["openai/userLocation"]` is reduced to its country by the runtime
    (`app/mcp/location_hint.py`, bound per call) and only suggested
    (`get_setup_status.region.suggestion`); the user's answer is stored on
    `users.country` with `mcp_user_profiles.country_source`. Never store,
    log or emit the hint; a country changes no currency, expense or plan.
  - **Unknown is not zero, not none, not yes.** `mcp_setup_answers` holds
    only the user's own `none` / `described` / `skipped`; no row = never
    asked. The onboarding stage is derived on every call (`SetupState.stage`),
    never stored; a returning user (any saved plan) is `established` and is
    never asked again.
  - **Personalized only on the user's word**: after `everyday_spending =
    described`, MITA's lines without a stated pattern are `unknown`, left out
    through the engine's replaced buckets and listed in `not_included` with
    `would_suggest`; their money stays unallocated (still in the daily
    figure). Without that answer the engine call is exactly 2.7.0's. Each
    comparison (`freed_money`, `not_included_money`) is the draft against one
    engine run keeping one set of lines: conserved to the cent.
  - `line_status` (`user_confirmed` / `mita_suggested`) on every preview and
    setup line: a MITA suggestion is never the user's amount or choice.
  - Variable income is planned on the stated income; `variable_income`
    shows the stated minimum month by arithmetic only.
  - **Regional statistics are reference data, never a budget input**
    (since 2026-12-01 they set the default of MITA's own lines — "Economic
    personalization" below; never a user's line)
    (migration 0044, `app/regional/`, `get_regional_context`). Ingested by
    a batch job (`python -m app.regional.ingest`, staging-only: it refuses
    `ENVIRONMENT=production`) with its own role
    (`scripts/mcp/regional_ingest_role.sql`); the MCP role only SELECTs.
    No tool call reaches a provider; no user data leaves MITA for one.
    Every value carries `unit_kind`, unit, classification (COICOP 2018 for
    HICP ver.2, COICOP 1999 for PPP, HBS and the OECD), period and
    provenance; a missing cell is never a zero; stale is computed at read
    time. An amount (`currency_amount`, e.g. household electricity EUR per
    kWh) is asked for in one currency and any other is rejected, never
    converted. MITA has no shop prices: paid web search, the Oil Bulletin
    XLSX and Open Prices are owner decisions (`personalization-2.8.md` §13).
    Verify a dataset code or unit against the provider's live API
    before using it (`prc_hicp_manr` stopped at 2025; World Bank BG "LCU"
    is EUR since 2026).
  - **Beside the plan, never in it** (2.8 M4): preview lines carry
    `recorded_average` (the user's own history on the line) and
    `regional_comparison` (official national inflation for that spending),
    read after the draft so neither can enter its digest. No amount is
    derived from a statistic without an owner-approved method. (Superseded
    for MITA's own lines on 2026-12-01: the owner approved the method in
    "Economic personalization" below; these two fields stay context.)
  - Eurostat data only for EU/EFTA/candidate countries (its licence).
- **2.9 regional recommendations** (owner brief 2026-11-09, MCP 2.9.0, no
  migration; rules: `docs/chatgpt-app/regional-recommendations.md`; what
  geography did before: `regional-capability-audit.md`). Rules:
  - **Evidence order, first wins, never applied**: obligation → the user's
    amount → their history → a pattern they stated → a verified local price
    (none exists) → official statistics → MITA's rules. (Since 2026-12-01
    APPLIED to MITA's own lines, with a stated pattern before history —
    "Economic personalization" below; the user's own amounts never change.) Each preview line
    has a `recommendation` and the preview a `recommendations` summary; both
    are read after the draft, so neither enters the digest. Adopting one goes
    through `budget_lines`, a new preview and the user's yes.
  - **A reference is an amount by a stated method, never an index alone**
    (`app/regional/reference.py`, pure): Eurostat `hbs_exp_t111` per adult
    equivalent × `hbs_str_t211` share × `prc_hicp_aind` factor ÷ 12 (fuel ÷
    the share of households buying it, `hbs_exp_t123b`). A household is a
    range on the survey's modified OECD scale, never ×n. Never multiply a
    budget by a PPP index and call it a local cost.
  - **Refuse, never fill in**: wrong or unstated currency, no licensed
    survey (the US, GB…), a survey older than 8 years, a missing share, low
    reliability, a price factor outside 0.5–2.0 → `insufficient_data` with a
    reason. Only the user's currency when it is the country's currency now;
    nothing is ever converted. Confidence is always `low`.
  - Lines with no defensible national figure (dining out, public transport,
    recreation, medical) get a `regional_reason`, never a number. Reference
    inputs are never listed as statistics (`catalog.SHOWN_INDICATORS`).
  - `INCOME_BANDS_NOTE`: shown when MITA has no class for the household
    (since 2026-12-01 the ChatGPT app classifies by the country's official
    income distribution — "Economic personalization" below; the app's
    onboarding still uses the old bands).
  - **Local prices** (`app/prices/`, `docs/chatgpt-app/local-prices.md`):
    the architecture and controls exist, and no provider is approved. Every
    lookup is `no_verified_price` until the owner approves the provider,
    API access, monthly cap, per-user quota and privacy rules
    (`MITA_PRICE_SEARCH_*`; partial = none). No MCP tool imports
    `app.prices`, and `app.prices` imports no ledger or database code
    (tested). A city comes only from ChatGPT's approximate hint, for one
    call, never stored and never taken as the residence.
  - Staging runs 2.9.0 since 2026-11-09 18:13 UTC (`789bfb6`, deployment
    `20c1191f`, 7,047 observations; `staging.md` → "MCP 2.9.0 — deployed"),
    by the owner-authorised temporary key `mita-staging-290` (revoked). A
    temporary key needs the owner's explicit authorisation for each release:
    the operator tool refuses one without it.
- **A budget is not a schedule** (owner brief 2026-11-11, MCP 2.10.0,
  component v4, no migration; rules, root cause and limits:
  `docs/chatgpt-app/flexible-envelopes-calendar.md`). 2.9.0 drew a flexible
  budget's stored daily share on dates: with a category filter, 3.33 on
  every date of a 100.00 monthly limit (10.67 for 320.00), and the sum of all
  shares on every date ahead of the exported image. Rules:
  - **A date holds four different things, never merged**: recorded spending
    (its date), a saved bill (its due date), a planned purchase (a date from
    a pattern the user stated) — bills and planned purchases are what is
    SCHEDULED (`planned_scheduled`, `DayLine.scheduled`) — and nothing of a
    flexible budget. A flexible budget is a monthly limit on no date: its
    figures are the line's (`planned`, `spent`, `remaining`, `left_per_day`).
  - **The stored rows are bookkeeping.** The engine still keeps a monthly
    limit evenly over the month (`lay_out_line`) and moves it to the dates it
    is spent on; `planned`, `planned_everyday`, `planned_flexible` and
    `planned_after_today` still equal those rows (so `get_budget_status` and
    the mobile day budget agree) and are described as bookkeeping. Never
    present one of them as planned, due or allowed on a date, and never
    change the storage to "fix" the display.
  - **The component is never handed a share.** `_meta["mita/calendar"]` is
    `version: 2`: `day_lines = [line, scheduled, spent]`, a flexible line
    listed only where something was spent from it. A component and a payload
    of different versions refuse each other
    (`serializers.WIDGET_PAYLOAD_VERSION`, `PAYLOAD_VERSION` in the HTML):
    bump both, and the URI, together.
  - **One rule for "All categories" and every filter** (`cellModel`): spent
    so far, scheduled ahead; the filters' dates add up to the unfiltered
    calendar (tested, and drawn). A date with nothing scheduled is empty —
    never a guide, a share or a placeholder.
  - **A date's state**: `planned` ahead only with a scheduled everyday
    purchase; a begun date with nothing scheduled is `unplanned` / `quiet`,
    never `within`. `over` still pools the date's rows (limit recorded in
    the doc): do not print a pooled over amount beside flexible budgets.
  - A line is `planned` only from a pattern the user stated; 45.00 of coffee
    is 30 × 1.50 on dates only after "every day" — otherwise a monthly limit.
  - Rendered checks: `tests_mcp/test_calendar_rendering.py` (the real
    component fed by the real tools, in process). Since 2.11.0 it runs in
    the required MCP CI job (`requirements-mcp-render.txt`: playwright
    1.50.0 — 1.49.1 pins `greenlet==3.1.1` against the lock's 3.5.3 — Chromium
    and WebKit, axe-core 4.10.2, `MITA_RENDERING_REQUIRED=1` so a missing
    dependency fails instead of skipping). The MCP job runs on `ubuntu-24.04`:
    Playwright 1.50 refuses Ubuntu 26.04, which `ubuntu-latest` became in
    November 2026. A new check of what a cell shows
    goes there, not only into the data tests: 2.7.0's tests asserted the
    share as data and were right.
- **Saved payments are never paid by a scheduler** (2.11.0 release, Gate 1;
  PR #288 review P1/P2, G0-01; migration 0045;
  `docs/chatgpt-app/scheduled-obligations-safety.md`). Rules:
  - **Only `origin = 'app'` rows are ever processed or pushed** by
    `cron_task_scheduled_expenses` (both phases). `app` is written by exactly
    one place, the app's `POST /api/scheduled-expenses` (explicit), and kept
    by the processor's next row. ChatGPT writes `chatgpt`. The database,
    model and service default is `unknown` (never processed), so a writer
    that does not say is safe. Never default a writer to `app` and never
    backfill `app`: 0045 marks only rows that ChatGPT's own idempotency
    records name (same user) as `chatgpt`, and everything else `unknown`
    (tested).
  - **An `app` row the user pays through links is theirs.** Once any
    expense is linked to any of its due dates, deleted or not, partial or
    not, the processor never records it, marks it processed, rolls it
    forward or reminds of it. Every surface shows its due dates paid or
    unpaid from the links, so a deleted or partial payment stays held and an
    early one is never recorded again. Each row is re-read under the user's
    ledger lock, so two runs never record it twice. (Independent review of
    the first Gate 1 commit, findings 3–6 and 8: marking such a row
    processed lost deleted and partial payments and recorded payments
    linked ahead a second time.)
  - **The requested monthly day is kept** (`day_of_month`) apart from the
    clamped `scheduled_date`, threaded through every caller of
    `monthly_obligations.due_dates_in_month` (calendar, draft, recurring,
    payment links, commitments, rollover). NULL = the date's own day; never
    guess one.
    - ChatGPT stores the stated day even when a first date is also given.
      A reused idempotency key asking for another day is refused: the digest
      includes the day when it differs from the next date's.
    - An `app` row's next row keeps its own date's day, which is the date
      the user picked in the app: 31 Jan → 28 Feb → 31 Mar.
  - **An `app` row is one occurrence**: it never counts before its own date,
    so the row the processor schedules next can never put a recorded bill
    back into the month it was recorded in. `chatgpt` and `unknown` rows keep
    2.5.0's rule.
  - **The mobile forecast cannot link, so only a link pays a saved bill, on
    every line** (`obligation_lines.paid_without_linking`, mobile route
    only).
    - Spending recorded on a bill's line beyond its links uses only the
      line's own money that is not a bill due this month (`need − due`). It
      is never held twice and never releases a bill.
    - Never credit recorded spending to a bill, by category or otherwise.
      Every version that did released unpaid bills: fuel a car loan,
      electricity an internet bill, last month's late rent this month's (two
      independent reviews; `app/tests/test_paid_without_linking.py`,
      `test_budget_forecast_local_day.py`).
    - A saved bill paid in the app without a link stays held until the user
      links it in ChatGPT: **owner decision 2026-11-21, option 1** for the
      first ChatGPT-only release. Never infer a payment from category, amount
      or date; never enable the legacy processor in production for it; an app
      "Mark as Paid" comes after the launch. The remedy — `update_transaction`
      with `obligation_ref` on the expense the app recorded — is verified by
      `scripts/mcp/smoke_app_link_2110.py` (219/219 locally against the real
      mobile routes, 218/218 on staging; `--app-in-process` runs the mobile
      routes' own functions where no mobile API is deployed).
  - **Never classify `origin` by hand.** No blind `UPDATE scheduled_expenses
    SET origin = …`: before 0045 run the read-only
    `scripts/mcp/scheduled_expenses_0045_dry_run.sql` (`-v per_row=0` on
    production: totals only), after it `scheduled_expenses_0045_post_check.sql`
    (equal digests). A row left `unknown` behaves exactly like `chatgpt`.
  - Regressions: `tests_mcp/test_scheduled_obligations_safety.py` (the real
    processor on the reference profile),
    `app/tests/test_budget_forecast_local_day.py`.
  - **A payment starts on its first due date** (owner decisions of
    2026-11-29 on MB-1, ME-2, ME-3; `docs/chatgpt-app/month-end-2.11.0.md`).
    `monthly_obligations.due_dates_in_month` never returns a date before a
    payment's first date (`scheduled_date`), whoever saved it: a bill first
    due in December asks nothing of November and is never overdue there
    (before: ChatGPT and unknown rows counted "in the month before" — held,
    but not on the calendar). Option A (drawing such dates as overdue) was
    rejected. Every surface reads this one rule — preview, forecast (ChatGPT
    and mobile), rollover, calendar, `get_recurring_expenses`, linking — so
    they agree. A test that needs a bill in its month saves it before its
    day (e.g. `m.at(<earlier day>)` with that clock's token), never by moving
    the rule. Saved plans are never rewritten: a bill line laid out for a
    date the bill no longer has holds nothing (the cancelled-bill rule)
    until the month is saved again. The preview names saved payments first
    due after the month (`payments_starting_after`) and does not warn "none
    saved" for them; `add_recurring_expense` says when a bill saved after its
    day starts. **Linking:** an expense dated before a payment's first date
    is linked by itself only within that date's month (a weekly payment: the
    week before it — `paying_first_early`); earlier, `Allocator.due_date`
    refuses and ChatGPT asks (it may have paid an earlier payment MITA never
    held — the independent review's blocker); an explicit first date is a
    genuine early payment.
  - **Test-account credentials never leave a 0600 file.** Never print a
    password in a report, a commit, a log or the chat (2026-11-29: a report
    did, and both accounts had to be retired through an authorised database
    step). Generate inside the script and append to
    `~/.mita-staging-acceptance` (the owner's) or a 0600 scratch file (the
    operator's); name only the file. Find an account in the database by the
    md5 of its address computed locally, never by the address in a command.
  - **No average a day without a day ahead (ME-2).** With no day left after
    today (a month's last day, an ended month) the shared forecast's
    `safe_daily_limit` and the calendar's `average_per_day` are None — never
    0.00 — and `left_to_spend` (remaining − savings − bills held) is what is
    left, today on the last day; the calendar shows "€… left today" and
    "not applicable — no day after today"; its ≈ for today is capped by what
    is left today, not by 0.
  - **The next due date is derived (ME-3).** `get_recurring_expenses.due_date`
    = `monthly_obligations.next_due_on_or_after` (the next real date from the
    rule and the requested day); the stored first date is never rewritten.
  - **A frozen "today" covers every route the test calls.** Three of those
    route tests froze 20 November for the forecast only; the app's create
    route checks "today or in the future" with the real clock, so their
    payment for 25 November was refused once that date passed (Backend CI,
    2026-11-29). `_at_nov_20` now freezes both. A dated test never relies on
    the real date being earlier than its dates. The same for the legacy
    processor: `run_scheduled_expenses_batch(today=…)` picks rows by the
    injected day but dates what it records with `datetime.now` — the MCP
    tests' `run_scheduler` freezes that clock to the day at 06:00 UTC (two
    tests failed in MCP CI on 1 December 2026, their "30 November" expenses
    dated 1 December).
- **The average left per day is a layer, never an event — and never a
  recommendation** (owner briefs 2026-11-13 and 2026-11-16, after the owner's
  acceptance of 2.10.0 failed: right figures, an almost empty calendar, and
  a €1.50 coffee drawn as "2"; MCP 2.11.0, component v5, no migration;
  `docs/chatgpt-app/calendar-guidance-layer.md`). Rules:
  - **Two layers on a date, never merged.** Activity is the date's amount
    (`data-amount`, the image's amount): recorded spending, planned
    purchases, bills — the 2.10.0 rules above. The second layer is the
    average left per day, on today and every date ahead, in a "≈" pill of
    its own (`data-guide`), in words in the date's label and its own detail
    box: never in an amount, `planned_scheduled`, `scheduled_after_today`,
    `day_lines`, a total or a balance.
  - **Say what it is: an average.** The average itself weighs no day by
    anything (since 2026-12-01 the per-category, per-date SUGGESTIONS follow
    the user's stated days or own history — "Economic personalization"
    below; the average stays an average); stated pay days are read by no
    calculation. So every daily figure (`left_per_day`,
    `flexible_per_day`, `planned_per_day` — "the even pace", `per_day`) is
    worded as an average, never "guidance", "guide" or "recommended" (the
    rendered test and the source rule check it). A personalized daily method
    is a new financial method: owner decision first (doc §8).
  - **One figure per view, MITA's.** All categories: `summary.flexible_per_day`
    (never `average_per_day`: planned purchases are on their dates already
    and would be counted twice). A flexible line's filter: its
    `left_per_day`. A planned or bill line's filter: none.
    `summary.flexible_per_day_capped` says that the budgets hold more of their
    own than can be spent on them.
  - **It is what is left, divided once and rounded once** (2.14.0):
    `flexible_left ÷ days_left`. Never the sum of the budgets' own averages,
    never held against an average with another divisor: that made it 24.94 with
    196.50 left for eight days, and 9.99 from three budgets of 10.00 for three.
  - **Two divisors, two names.** `safe_daily_limit` and `average_per_day` divide
    by the days AFTER today (the forecast engine, app-wide),
    `average_from_today` by the days left with today (`days_left`). Both are
    right and answer different questions; both are null on the last day, and
    `average_from_today` also when the month is short (never "-3.75 a day":
    `get_spending_now` says why there is none). Never
    put one name on both. Unifying them is a product decision.
  - **The user can turn it on** (switch "Daily average", `role="switch"`,
    kept in widget state); off is exactly the 2.10.0 drawing. **Default OFF
    since component v7** (owner brief 2026-12-09: an average is an optional
    reference, never the default view of a date, never a recommendation).
    Component v10 has the switch in the open calendar only.
  - **Every cent.** A phone drops ".00" and sets cents smaller; `fitText`
    shrinks twice, then only an amount of 100 or more may lose its cents
    (said under the grid). Never round an amount under 100. The ≈ pill may
    be whole units on a phone (it is "about"); exact everywhere else.
  - **The ≈ pill is never cut either** (G2-D1, owner decision 2026-11-29:
    on staging a 320 px phone cut "≈120"; measured, 4 digits were cut on
    every phone up to 430 px and in a 560–900 px fullscreen, so "≈1419" could
    read "≈141"). `fitText` → `fitGuides`: a grid whose pills still do not
    fit after "tight" puts each figure under its "≈" in the same pill
    (`gstack`), and if that is still too wide shrinks the grid's pills as one
    (`--guide-size`, never under 8 px). No figure, rounding or wording
    changes. Tested: `test_a_large_average_left_per_day_is_never_cut_off`
    (3 digits on the 12th, 4 on the 28th; 320/360/390/430/560/900 px,
    Chromium and WebKit, light and dark, axe, the image). Limit: 5 digits
    hold from 320 px, 6+ digits (≥ 100,000 a day) can still be cut on a
    phone at the 8 px floor.
  - **Tests and suspended machines.** MCP test tokens live 900 s
    (`MCP_ACCESS_TOKEN_TTL_SECONDS`): a laptop that sleeps mid-test turns the
    next call into a correct 401 (2026-11-16: 15 "failures" in a 9-hour run,
    each matching a ≥ 900 s sleep in `pmset -g log`). Run long suites under
    `caffeinate -dimsu`.
- **Economic personalization** (owner brief 2026-12-01, 2.11.0, migration
  0046; rules, evidence, persona figures and limits:
  `docs/chatgpt-app/economic-personalization.md`). Rules:
  - **A class is a national income fifth from official data, never numbers
    in another currency.** `app/regional/income_position.py` (pure): EU-SILC
    `ilc_di01` top cut-offs (QU1–QU4) in the user's currency, the income per
    adult equivalent (modified OECD scale; `children_under_14` stated, else
    the others counted as 14+ and *provisional*) taken back to the survey's
    income year with HICP CP00. Bottom fifth = low … top = high. No evidence
    (no country, statistics off, a currency that is not the country's, a
    country outside Eurostat's licence) = *not classified*, said so. MITA's
    US thresholds give only a *provisional* label (a confirmed US country,
    statistics on, USD); no class changes an amount (`engine_tier` is always
    None): the lines take the default table — the code's, or for a region
    with its own profile file (the US states) that file's lower-middle table
    (US-CA groceries on $1,000: 84.00 against 78.00). *Provisional* also when the distribution measures incomes two or
    more years old (`incomes_older`, with `distribution_growth` against
    `price_growth`: Bulgaria's cut-offs +14.8 % in a year against 2.6 %
    prices — prices alone leave a class one fifth too high) or the price
    index is stale (`prices_old`: `prc_hicp_aind` ends with 2025; its
    successor `prc_hicp_ainr` is not ingested). The stated income is taken
    as the whole household's — the preview and the skill ask whether anyone
    else earns.
  - **A class changes only evidence-backed amounts.** Official figures by
    income fifth (`reference.class_references`: hbs_exp_t111 × the fifth's
    hbs_exp_t133 ratio × its hbs_str_t223 share × HICP ÷ 12 × adult
    equivalents, whole units) set groceries (CP01), clothing (CP03) and
    dining out (CP111); without a figure for the fifth, the country's
    all-household 2.9 figure (and always for fuel). Every other MITA line
    keeps the GENERIC share, the same for every class: the per-tier table
    (`get_budget_weights`) was never derived from data — never bring it back
    for a classified household. `get_budget_weights` reads per-class shares
    only from a region's own profile file. The texts say which lines official
    figures set (`position_words`, `NATIONAL_FIGURES_NOTE`) — never "MITA's
    own shares, not regional statistics" when statistics set a line (the
    independent review's blocker, 2026-12-02). An average over every
    household (dining out, clothing) says it includes households that spent
    nothing on it. Budget-survey waves that are an older wave relabelled
    (Cyprus, France, Malta "2020" = 2015) are aged by
    `catalog.HBS_WAVE_COLLECTED` — in both reference paths and in
    `get_regional_context`'s stale flag (`catalog.collected_start`).
  - **MITA's own lines take the strongest evidence, the user's never
    change** (`queries/personalization`): stated purchases × usual amount
    (rank 1) → the user's history on the line, a habit: at least two
    purchase days in EVERY fully recorded month read, at least two months
    (`spending_rhythm.is_habit`; a month counts only when recorded from its
    first day, `first_full_month`; one entry a month is as likely a partial
    record) (rank 2) → official figures (rank 3) → generic share. Too little
    money left: the weakest gives way first (`budget_logic._scale_by_rank`),
    never up, to the cent (largest remainder). The user's lines (F-11),
    bills, savings, `not_applicable` and a personalized plan's unknown lines
    are decided before evidence and never touched by it; evidence sets a
    MITA line up or down from its generic share, so what stays unallocated
    changes with it (the engine never fills it). A line cut to nothing is
    listed (`unfunded_lines`), never dropped silently (coffee and flights
    were, until 2.13.2 below); `not_included` lists
    a left-out line even when it would get 0.00. The engine is pure: the draft
    reads the evidence and passes it as the engine's `evidence=` keyword
    (never inside `answers`, which the app's routes take from a client),
    validated (finite, > 0, ranks 1–3); without it
    `generate_budget_from_answers` behaves as before (the app's onboarding
    passes none). History counts only the user's currency and never a saved
    bill's category; the fuel figure (households that buy fuel) applies only
    to a fuel line the user confirmed. `/health` requires 0046's column. Evidence is read again by the save
    under the ledger lock, so the digest re-check holds. Evidence is read for
    every MITA line the user's own lines do not replace — not_applicable and
    unconfirmed lines included — so `freed_money` and
    `not_included.would_suggest` show what MITA would really give them; the
    draft run removes those lines before the fit (its amounts and digest do
    not change). `recorded_average` reads the same expenses as a history
    amount (`LineHistory.categories`: the user's currency, no payment linked
    to a saved bill); the overall history average counts every expense in
    the user's currency. A sentence about where lines come from never calls
    a line set by history or stated purchases a generic share
    (`tools/personalization.OTHER_LINES`), and whenever a statistic set a
    line the preview states the household's scale and asks about children
    under 14, class or not (third review, 2026-12-02).
  - **A day comes only from the user's words or their own records.**
    `spending_rhythm` (pure): cadence = a planned line's dates (stated, or
    proposed from a stated frequency) → history (a habit in the fully
    recorded months among the three before the planned month — the
    preview's own `history_before` window, the same
    `complete_months_before`, so `recorded_average` and the amount agree;
    occasions = purchase days ÷ months, shared between weekdays by the
    user's own counts) → none (money held, a question). Rhythm
    (routine / occasional / reserve) only words and questions; a reserve is
    never dated without evidence; an income class or a statistic never sets
    a day. Never revive `calendar_engine` clusters or
    `dynamic_threshold_service` weekday tables.
  - **Suggestions are read-side and exact.** `get_calendar_month.suggestions`
    from the same approved lines: remaining ÷ occasions ahead to the cent,
    never a zero-cent suggestion; per line suggested + held + withheld =
    remaining; across lines suggested AND held money never more than the
    forecast's `left_to_spend`. Never stored, never an expense, a
    confirmed purchase or a date's amount; re-derived on every read.
  - **The calendar draws them as marks and lists, never as amounts**
    (component v6, month payload version 3, after the model's independent
    reviews — the brief's order). The payload carries exactly
    `get_calendar_month.suggestions` (tested equal). A date with suggestions
    gets a dot (`data-suggested`, `.sdot`; the inline grid `.msugg`) and the
    words "MITA suggests …" in its label; its detail starts with "Suggested
    for this date" line by line (label, every cent, why: the user's named
    days, MITA's proposed dates, or their own records); a date without one
    says so; the budgets with no date are folded ("No date yet") with the
    question that would date them. Under a category filter only that
    budget's. Never in `data-amount`, a cell's amount, a total or the
    exported image (tested in Chromium and WebKit, 320–1280 px, light and
    dark, axe).
  - **Component v7** (final release sprint, owner brief 2026-12-09;
    `ui://mita/financial-calendar-v7.html`, same payload version 3): the
    money available (`summary.left_to_spend`) first, then "Today" (today's
    suggestions, the next ones, the budgets with no date yet), the bills
    coming up, the calendar; the "≈" average off by default everywhere
    (cells, summary, detail, filter banner, categories, image); every date of
    the inline card can be picked (its day at once, "Open this day" brings
    the full detail into view on a phone); the day's detail lists what is
    left in each budget; the method is folded under "How is this worked
    out?". The component formats MITA's figures; beyond sums and signs of
    MITA's own cents (a held total, bills due on a date) it computes none.
  - **One figure per purchase.** A planned line's suggestions follow its
    STORED plan on the dates ahead (`LineInput.purchase_amounts`): the line
    settles itself (R2 — an overspend on one purchase comes out of the
    next). An even split beside the stored amount showed two figures for one
    purchase (30.00 in the cell, 43.34 suggested) — the rendered test caught
    it. **Never above what the purchase was planned at, less what was paid of
    it** (`purchase_asks`, 2.14.0): what the dates that passed did not use is
    the line's money on no date (`held_not_used`, `held_reason: not_used`) and
    gives way first when the month has less. Until 2.13.2 it was spread over
    the dates ahead: a coffee of 1.50 was suggested at 2.14.
  - Suggestions use the line as the calendar shows it, never a second
    calculation (tested); since F-2 was fixed a fuel expense recorded as
    `gas` counts on the Fuel line, so €70 on a €200 weekly line re-paces the
    Saturdays ahead to 30.00 / 50.00 / 50.00.
  - **Never a budget divided by days as advice** (owner brief 2026-12-09):
    a line with no stated days and no habit in the user's records has no
    date — its money is held and ChatGPT asks `cadence.question` (the save
    lists such lines; at most four questions, one message). The calendar
    text and `get_calendar_month`'s description say what to spend on a date
    comes only from the suggestions; `tests_mcp/test_spending_opportunities.py`
    fails if 200 ÷ 31 = 6.45 and the like come back.
  - Data: three Eurostat datasets join `regional_observations` (no schema
    change; `quintile_of` reads the fifth from the series key; PPS only as a
    ratio). Recorded real responses in `tests_mcp/fixtures/regional`.
    Staging needs 0046 and an ingestion run (owner-authorised database step).
  - Tests: `tests_mcp/test_economic_personalization.py`.
- **2.12 release (owner briefs 2026-12-18, 2026-12-19 and the finish brief
  of 2026-12-20, MCP 2.12.0,
  migration 0047, component v8; branch `feat/chatgpt-release-2.12`; evidence:
  `docs/chatgpt-app/release-2.12/`).** US launch, en-US only (owner override
  2026-12-19: no Russian localization; Russian only in owner reports). Rules:
  - **A saved payment of unknown provenance is asked about, never assumed**
    (the disputed "Rent 700"). `review_recurring_expense` (read-only) shows
    exactly what an action will change and seals it in a review token
    (`rv1_`, AES-SIV bound to the user and the row's version);
    `apply_recurring_expense_review` applies it under the ledger lock, once
    per idempotency key, only if the row is still at that version. Actions:
    confirm, correct (wrong from the start), change_from / stop_from (from a
    date, `scheduled_expenses.ends_on`, a successor is `chatgpt`), not_mine,
    undo. Nothing is deleted (not_mine cancels the row so undo restores it),
    a denial is never a payment, a change that would orphan a linked expense
    is refused, and a payment reviewed away keeps the money the saved plan
    holds for it until the user saves a corrected plan
    (`obligation_lines.commitments_for(reviewed_away=…)`). Reviews are kept
    in `mcp_obligation_reviews`. Setup reports unconfirmed legacy payments as
    `conflicts` and the next step is `review_obligations` before any budget.
    Tests: `tests_mcp/test_obligation_review.py`.
  - **One setup answer** (`tools/setup.setup_state_out`): plan
    none / past_only / current, profile, readiness, answered and unknown
    topics, conflicts, the next action, at most three questions and a
    stop_reason. Only THIS month's plan makes a user established; a
    preliminary plan with required topics unknown is `refine_plan`.
    **Each required topic is judged on its own** (owner brief 2026-12-19,
    §4; `queries/setup.SetupState`): regular payments with a payment saved
    are `partially_known` until the user says that is all
    (`regular_payments = described`; an old `none` included); `skipped`
    stays an answer. `needs_answers` = ANY required topic unknown or partly
    known — the old rule needed both unknown, so one saved bill completed
    the setup. A partly known topic is asked as a follow-up ("Besides the
    regular payments already saved…"), never the first question again; a
    conflict (an unconfirmed saved payment) is asked before it. Matrix:
    `tests_mcp/test_setup_state_matrix.py`.
  - **The calendar is MITA's component, and showing it saves nothing**
    (server instructions): a request to see the calendar is never a yes to
    a draft; after the user's yes, `save_monthly_budget` once, then
    `show_financial_calendar` once; a failed render is shown again or read
    with `get_calendar_month`, never saved again. Never a ChatGPT-drawn
    table or image instead.
  - **en-US** (owner override 2026-12-19): the skill's examples, the
    greeting and the component's dates are American English and US
    formats; no Russian in product text (Russian is for owner reports).
    USD in every example a person or a reviewer sees: the sign-in page
    (`$36.80`, rent `$1,400`, dates "Oct 27", `lang="en-US"`), the review
    cases in `plugin.template.json` (Kroger, `$4,200`, rent `$1,400` — no
    longer the October acceptance script's €700), model-facing examples in
    schemas and tool texts, the English golden prompts; the package declares
    `publication.countries: ["US"]`. Russian/Bulgarian golden prompts and
    non-US code paths stay as they are (preserved, not expanded).
  - **Earlier component addresses keep working** (OpenAI app-review: keep
    each published UI resource URI working while a host still holds the old
    tool definition; cached contents up to an hour): `LEGACY_CALENDAR_URIS`
    (`…-v7.html`, `…-v5.html`, both served on staging before) serve the
    CURRENT component; no tool points at them. A new URI per component
    version stays the rule; add the previous one to the aliases. Staging's
    logs show why: on 2026-12-18, 2.11.0 answered five reads of the v5
    address from a ChatGPT client with "Unknown resource" (JSON-RPC −32602,
    HTTP 400).
  - **A calendar opened for a date** (`focus_date`) shows that day at once in
    the inline card, as a tap would (v8, same URI).
  - **Periods, not a budget divided by days** (§7,
    `app/services/core/engine/spending_windows.py`, pure, integer cents,
    deterministic). A flexible line with no stated days may be split into
    periods MITA PROPOSES (labelled `mita_proposal`, status `proposed`) or
    the user's own (`user_changed`); `set_spending_windows` records accept /
    change / limit_only / reject / reset in `mcp_window_decisions` (keyed by
    the plan revision: a changed plan makes an own split stale and MITA
    proposes again). Reads never write; a rejected line is never proposed
    again that month. Spending in a period comes out of it first, beyond it
    from money held and then the open periods. `get_spending_now` is the one
    answer to "how much can I spend today?": today's periods and suggested
    purchases with their "until" dates, what is held from ended periods (a
    question, never assumed on hand), the safe average apart and named; MITA
    never sees a bank balance. Never 31 × 6.45.
    **A plan begun mid-month** (owner brief 2026-12-19, §3): MITA's
    proposals start on the day the month's plan was FIRST saved in ChatGPT
    (`_mita_plan_saved_on_v1`, stamped by `replace_month_plan(saved_on=…)`
    with the MCP's clock and kept by later saves; `MonthPlan.saved_on`):
    weekly from that day (Dec 18 → 18–24, 25–31; fewer than four days left
    join the week before), never a period that ended before the plan
    existed, so no money is locked in one. Spending recorded earlier counts
    (`spent_before_start`), out of the open periods. MITA does not assume
    the earlier part of the month was unspent either: while a line is still
    MITA's proposal with nothing recorded before the start,
    `earlier_spending_question` (calendar windows, `get_spending_now`) asks
    once and the answer is recorded as expenses. A month the rollover or the
    app laid out has no stamp: periods from the 1st, ended ones held — until
    the month's LAST period, which has it as part of what is left (`carried`,
    `from_ended_periods`; asked about once): no later one is left to keep it
    for, and a budget must not have two amounts for the same days (2.14.0).
    Users paid twice a month (stated paydays) get one period per paycheck for
    spending a few times a month (`until_next_payday`), each lasting until
    the next payday — for outings only (`OCCASIONAL`), and never a period of
    fewer than `MIN_PERIOD_DAYS` = 4 days: paid on the 15th and the last day,
    December's 31st alone had a third of the money. A period whose end is the
    month's is no advice and is not called one ("Left in your budgets").
    Reconciled after each change across preview, saved
    plan, status, forecast, summary, calendar and spending-now
    (`test_every_surface_agrees_after_each_change`).
  - **Calendar v8** (`ui://mita/financial-calendar-v8.html`, payload version
    3 unchanged — `windows` is additive): periods in "Today", a bar on each
    period's first date (`.pstart` / `.mper` — never the bill reminder band
    `win`), the date's periods in its detail and a "Periods" list under the
    calendar; never a date's amount, a total or in the exported image.
  - **A US household is placed only by its state and its gross annual
    household income as stated** (`app/regional/us_reference.py`, Census ACS
    2025 1-year B19080 / B19013 and BEA SARPP, pinned content SHA-256,
    51 areas; built by `scripts/mcp/build_us_reference.py`; the owner's
    appendix is QA only: `tests_mcp/fixtures/us/`). Fifth = 1 + the number
    of upper limits the income exceeds (ACS limits are inclusive). Never the
    monthly net income × 12, never per person, never a tax factor, never
    MITA's old US thresholds. A range across a limit, an income within the
    90 % margin of a limit, or an income two or more years after the survey
    is provisional. `us_state` and the gross income live in
    `mcp_user_profiles` (0047) and are forgotten when the country changes,
    when the user would rather not say where they live, or each alone on
    request (2.13.1 below).
    The state position itself sets no amount.
  - **US estimates for MITA's own lines** (owner briefs 2026-12-19 §2 and
    2026-12-20 §4; `app/regional/us_spending.py`, dataset
    `us_spending_2025.json` 2025.2 pinned by SHA-256, built by
    `scripts/mcp/build_us_spending.py` from FRED's pages of BLS CE 2025 and
    BLS's 2025 Table 1101 workbook — every FRED value equals the owner's
    appendix, tested; rules and figures in
    `docs/chatgpt-app/release-2.12/us-economics.md`). The same evidence slot
    as Europe (`line_evidence`, rank 3), never a second engine: the CE annual
    mean of the household's **BLS CE income group** × sqrt(household size ÷
    the group's persons per consumer unit) × the state's BEA RPP for that
    spending (goods / other services) ÷ 100, applied once — the income is
    never deflated too — ÷ 12, whole dollars. The group is BLS's own:
    LOWER limits $32,623 / $60,056 / $99,007 / $160,635 (USDL-26-1619,
    inclusive: group = 1 + the limits at or below the stated GROSS income),
    chosen apart from the state fifth (ACS); never Census's national fifths
    (the stand-in until 2026-12-20 put $63,000 in group 2, BLS's 3) and never
    the net income × 12. A range across two groups uses every consumer unit.
    Lines with a verified estimate: groceries (FOODHOME), dining out
    (FOODAWAY, by group only), clothing (APPAREL) and fuel (GASFUEL,
    "Gasoline and other fuels", from the workbook — never the retired GASOIL
    — ONLY on a fuel line the user confirmed, `CONFIRMED_ONLY`; it averages
    in households that bought none: ask what they spend). Every figure is
    labelled an estimate. No state → none (`no_us_state`); a dataset that is
    missing or not the reviewed one → none, logged (`us_data_unavailable`).
    **Freshness** (`price_status`, judged as of the plan's month — a January
    plan previewed in December is January's): 2026 current; 2027
    PROVISIONAL 2025-dollar estimates (`provisional_survey_year_dollars`, the
    "Provisional: in 2025 dollars…" assumption); from 2028 refused
    (`prices_not_carried_forward`) until the dataset is rebuilt from a newer
    survey. Never carried forward by an invented index. The budget stays on
    the monthly NET income: the weakest evidence gives way first; the
    user's own amounts never change. US references carry their own inputs
    (`UsReferenceInputsOut`) so EU payloads are unchanged. Tests:
    `tests_mcp/test_us_spending.py`, `tests_mcp/test_us_spending_amounts.py`.
  - **Averages only on request** (finish brief §1). `get_calendar_month`
    returns no average unless `include_averages` (summary
    `average_per_day` / `flexible_per_day*`, a line's `left_per_day*`,
    `left_per_week`, `pace_per_day`, `planned_per_day` are null and
    `averages` is "omitted"); `preview_monthly_budget(include_averages)`
    controls `per_day`, `get_spending_now(include_average)` its `average`.
    The component's payload keeps them for its off-by-default "Daily
    average" switch. The model answer for a period is "MITA suggests $50 for
    fuel through Dec 7. Your monthly fuel limit is $200." — never an amount
    for today alone, never added to the limit. Words for "today" come from
    one place (`app/mcp/today_words.py`): the show text,
    `get_calendar_month.today_summary` and `get_spending_now.say`.
  - **A preliminary plan needs the user's choice** (§2). While regular
    payments or everyday spending are unknown, the preview says
    `personalization.save_needs_choice` with `open_topics`, and
    `save_monthly_budget` refuses (`preliminary_not_chosen`) unless the user
    chose to keep a first draft (`preliminary_confirmed`). Unknown is never
    "none"; a skipped topic is an answer. One rule for setup, preview, save
    and reconnect.
  - **A number a month said mid-month is asked once** (§3,
    `spending_rhythm.HELD_BEFORE_START`). In a plan first saved after the
    1st, a planned line's purchase dates before the start with nothing
    recorded on the line before it hold their money (`held_reason`
    "before_plan_start") — never moved onto the dates ahead by MITA; the
    preview warns before the save and the calendar / `get_spending_now` ask
    once ("Four times in all of December, or four more?"). Recording the
    earlier purchases, or saving the days still ahead as the user's
    (frequency `dates`), answers it. The preview warns only on a month's
    FIRST preview (`not draft.existing_plan`); a re-saved month is asked
    about after the save. The component says it too: a Today note per line
    (`[data-before-start]`, the chat's facts word for word, then "If they
    were made, record them; if not, tell MITA which days are still ahead.")
    and its own fold in a date's detail ("Held for dates before your plan
    began"), never under "No date yet" (`heldLines` leaves it out;
    rendered `test_a_plan_begun_mid_month_says_what_the_chat_asks`, failed
    on the component before). US end-to-end cases (times a month 2 / 4 / 6,
    named Saturdays, nothing said, a limit only, 40 / 65 / 45 / 50 with
    42 → 158 → 155 → 200, 199.99, paydays, bills and savings first):
    `tests_mcp/test_us_spending_cases.py`.
  - **"No date yet" folds only money shown nowhere else** (§1): a budget in
    periods, kept as a limit only, without periods, or laid out by a legacy
    month is never also folded there (`placedElsewhere`). The two v7
    rendered tests that expected every held line in the fold (€765.00 /
    7 budgets) now assert that money in the periods, once.
  - Release deliverables (owner brief 2026-12-20, §6): release notes in
    `plugin.template.json` + `docs/chatgpt-app/review/release-notes.md` (no
    "average left per day" for flexible spending; the preliminary choice;
    the mid-month question; US "estimates"), `review/demo-script.md` (2.12,
    California, $), `review/review-account.md` (the synthetic review
    account), `release-2.12/privacy-disclosure.md` (state and gross income:
    optional, never inferred, forgotten when the country changes; each alone
    on the user's request: the income since 2026-12-21, P-1, the state since
    2.13.1, P-1b). What is left for the owner: `release-2.13.1/owner-steps.md`.
  - `/health` names the build (commit, schema revision, component URI and
    SHA-256, payload version, tools count and SHA-256, instructions SHA-256:
    `app/mcp/build_info.py`). Without a saved plan, budget figures are null
    (never 0.00 or a false deficit); spent stays a fact. The digest a CLIENT
    recomputes from `tools/list` equals `tools_sha256`
    (`tests_mcp/test_build_info.py`), so a deployment is checked, never
    trusted by its label: `scripts/mcp/build_fingerprint.py --base-url …
    --expect-commit …` compares `/health` with this checkout without signing
    in; `scripts/mcp/smoke_release_212.py` (two fictional US accounts, real
    OAuth sign-ups, the four new tools, periods, reviews, isolation,
    reconnect) recomputes it from what is served. **The smoke is valid on any
    run date** (finish brief §6): every date-dependent figure (bill days on
    or after today, the rent today on the 1st or next month, US figures
    current / provisional / refused, the earlier-part question, the daily
    shares that must never appear) comes from `expectations(today)`; its own
    scenario runs in process at fixed clocks (the 1st, mid-month, after the
    28th, month ends, January 1, February, 2028) in
    `tests_mcp/test_smoke_release_212_dates.py`. A smoke stays
    under the per-user limit of 60 tool calls a minute by pacing itself
    (`PacedSession`), never by raising the limit; sign-ups are 5 an hour per
    IP — plan the runs on staging. `planned_per_day` (a flexible line's
    month ÷ its days, "the even pace" `pace_status` compares with) is null
    unless the user asks for averages; the "no 200 ÷ 31" checks cover
    periods, today's answer and the rendered calendar.
  - The routing rule is pinned in both places ChatGPT reads it (server
    instructions and the setup skill): showing the calendar saves nothing,
    one yes = one `save_monthly_budget`, then `show_financial_calendar` once,
    a failed render is shown or read again — never saved again
    (`test_tool_contract.py::test_showing_the_calendar_is_never_a_yes_and_a_save_shows_it_once`).
    The component is rendered in USD for a California household
    (`test_calendar_rendering.py::test_a_us_household_sees_dollars_and_us_dates`:
    "$" everywhere, no "€", the exported image in dollars); the other
    rendered fixtures stay EUR (non-US functionality kept). Renders:
    `docs/chatgpt-app/review/calendar-v8/`.
  - The stale-cache render (today's data in the v7 template a ChatGPT cache
    may hold, read from `38a3e6f` by git) is REQUIRED where rendering is:
    MCP CI fetches that commit into its shallow clone (`main-ci.yml`); a
    checkout without it fails the test under `MITA_RENDERING_REQUIRED=1`
    and only skips without it.
  - **U-1 resolved** (finish brief 2026-12-20, §4): the bounded freshness
    policy above replaces the refusal from 1 January 2027. Never extend it
    past 2027 without a newer survey in the dataset.
  - **Real-connection tests close the production engine.** A test that
    opens `app.mcp.db`'s production sessions ends with
    `async_session.close_database()` and `AsyncSessionLocal = None`: a pooled
    connection left behind belongs to that test's event loop, and the next
    such test in the process failed on it
    (`test_production_read_only_session_is_read_only` →
    `test_analytics_background`, found 2026-12-20 when a split run put them
    in that order).
  - **Staging database access** goes through a temporary SSH key on the
    owner's Railway account; on 2026-12-19 the permission system refused to
    register one on a brief that authorised the migration but not the key in
    so many words. Ask the owner to authorise the key itself, explicitly;
    never look for another way in (no TCP proxy, no database credentials in
    the MCP service). The owner's brief of 2026-12-22 (§6) authorised the
    key `mita-staging-212` in so many words, for that one check and
    deployment: registered at 07:06 UTC, removed at 07:13, the list empty
    again. The second brief of that day allowed one more, `mita-staging-2131`:
    registered at 11:08 UTC, removed at 11:20, the list empty again. On
    2026-12-23 the owner allowed one for the release candidate,
    `mita-staging-21a5a7eb`: registered at 07:58 UTC, removed at 08:14, the
    list empty again. The next
    operation needs its own permission. `railway ssh keys remove` takes an id
    or a fingerprint, not a name: remove by the fingerprint of your own key.
    An open tunnel outlives its key: stop it too, and check. Records:
    `docs/chatgpt-app/release-2.12/`, `staging.md` → "MCP 2.13.0", "MCP 2.13.1",
    "The release candidate `21a5a7eb`".
    On 2026-12-20 the Railway MCP connector rejected its credentials at
    session start while the CLI was signed in. A read-only identity check
    worked with the CLI by the staging IDs alone (`railway deployment list
    -p … -e … -s … --json`, from a directory linked to nothing, printing
    only the id, status, time and commit). The database was neither read nor
    written (owner items O-1 … O-8 in `owner-steps.md` §4). No existing
    private job or runner can do database work: the project has the MCP
    service, which never holds database credentials, and Postgres. Staging
    logs read the same way (`railway logs -p … -e … -s … --since … --json`:
    the service's JSON fields arrive as top-level keys). Keep only counts and
    times, and delete the copies.
  - **A push of documents only gets no CI** (`main-ci.yml` `paths-ignore`:
    `**.md`, `docs/**`, `.gitignore`), and the MCP image copies only `app/`
    and the lock. The release candidate is therefore the last commit CI ran
    on (the release, on staging since 2026-12-23 08:03 UTC: `21a5a7eb`, run
    51243957727; 2.13.1 of the day before: `3ba8ffe3`, run 51031502212; 2.13:
    `374da23a`, run 50989038770;
    2.12: `e17c252d`, run 50869215166;
    before the review `70f4085b`, run 50599335249), and later docs-only
    commits ship
    the same build. Prove that with `build_fingerprint.py` (equal component,
    tools and instructions SHA-256); never invent a code change to trigger
    CI.
  - **The scan of the container's log for the amount 42.17 leaves clock times
    out.** A service that started at 20:01:42.178 failed the end-to-end step
    (run 51145823912, every test green, nothing leaked). A red check is read
    in the log before it is run again.
  - Tool descriptions carry placeholders, never example amounts (the brief's
    own profile — €700 rent — was in them).
  - **The independent review of `70f4085b`** (2026-12-21,
    `docs/chatgpt-app/release-2.12/review-2026-12-21.md`; each issue was
    reproduced by real calls and pinned by a test that failed before:
    `tests_mcp/test_review_212_findings.py`,
    `app/tests/test_savings_never_lowered.py`). Rules:
    - **A savings goal is never lowered to fit, app-wide.**
      `generate_budget_from_answers` runs `check_fits` with or without the
      user's own lines; bills + savings + lines over the income is
      `PlanDoesNotFit` with its parts (5,200 / 5,000 / 500 → 300.00 over;
      it returned savings 200). `_profile_allocations` raises too (it zeroed
      a goal at or above the income), `ensure_month_plan` answers
      `not_generated` and says why, `POST /budget/monthly` answers 400
      `PLAN_DOES_NOT_FIT` before its generic fallback (which invents 10 %
      savings: never let an engine refusal reach it), onboarding refuses at
      the budget step (`BUDGET_GENERATION_FAILED`). The MCP preview refuses
      (`PLAN_DOES_NOT_FIT`); it used to set aside less with a warning.
    - **A cap never raises a purchase date.** `spending_rhythm.cap()`
      re-splits a capped line's dated money in proportion to what each date
      held (the stored plan's weights): $10 / $50 / $50 under a $90 cap is
      8.18 / 40.91 / 40.91, never 30 / 30 / 30.
    - **The user's answer for a line's periods wins over a habit and over the
      reserve default** (`LineInput.user_decided`, `calendar._windows` reads
      the decision first). An answer MITA would not apply — a line with days
      the user named, a legacy month's line — is refused with what to do,
      never stored and ignored.
    - **Every two weeks counts from the next date the user gave**
      (`purchase_dates`: never a date before the anchor; Python's `%` of a
      negative number matched them). A planned line with no date in the
      month is laid out flexible (money conserved), held
      (`no_occasion_left`, `get_spending_now` reason
      `no_purchase_date_left`), warned in the preview and asked about; never
      dated by a habit or periods.
    - **A number of purchases no month can hold is a question**
      (`spending_schedule.count_conflict`: more than 4 × the weekdays named,
      or 28 with none): `save_spending_patterns` and the preview refuse it
      with the question (`count_question`), a pattern saved earlier
      included. `purchase_dates` itself still fits what the month has —
      such a pattern can no longer reach it through a save.
    - **An acceptance is of exact periods.** Accept stores the periods'
      dates and amounts; `line_windows` calls a line accepted only while
      MITA proposes exactly those; otherwise `proposed` + `stale_decision`
      and the question says it changed (new paydays do not change the plan
      revision the decisions are keyed by). No record = never accepted.
    - **P-1:** `update_financial_profile(forget_household_gross_annual_income
      =true)`, only on the user's request, removes the gross income (min,
      max, year) and nothing else; with a new value in the same call it is
      refused.
    - Kept and tested: the 50 % donor ceiling, last-day uncovered
      overspending (`test_overspending_on_the_last_day_stays_uncovered`),
      `spent_before_start`.
- **2.13 (owner brief 2026-12-22, MCP 2.13.0, no migration;
  `docs/chatgpt-app/release-2.13/`).** Release candidate `374da23a` (CI run
  50989038770 green; on staging since 2026-12-22 07:07 UTC, deployment
  `531b7c3b`). Each defect was reproduced by real calls on fictional accounts
  at a fixed 22 December 2026 and pinned by a test that failed before. Rules:
  - **A preview explains only what the plans show.** `changes` stays the
    money list; `schedule_changes` lists every line whose schedule differs
    from the saved plan, also when no amount does: its kind (a limit ↔
    purchases on dates), how often, its dates, or a bill whose own due dates
    moved (`bill_dates`). Compared line by line on the saved rows
    (`budget_draft._schedule_changes`), so flexible → every day is seen
    though each date holds the same money. Each `summary` names its line and
    says "stays $X"; it gives no cause. Never explain a difference by a bill
    unless that bill's dates differ: until 2.13 any equal-money preview with
    another layout said saved bills had been spread over other dates, with no
    bill in the plan. A plan with no line kinds (before 2.7) says that
    (`LEGACY_LAYOUT_NOTE`). Tests: `tests_mcp/test_preview_schedule_changes.py`.
  - **A schedule begins when it is said.** A line first given purchase dates
    in a month that already has a plan is stamped with that day
    (`_mita_schedule_since_v1` in `daily_plan.plan_json`); its dates before
    it are proposals or plans, never purchases: the preview asks before the
    save, the calendar and `get_spending_now` hold their money
    (`before_plan_start`, `began_on`) as for a plan begun mid-month. A
    recorded expense on the line before that day is the answer: nothing asked.
  - **One purchase, one line** (`spending_patterns.line_patterns`, the one
    rule of the preview, the calendar, setup and the rollover). The user's
    own line speaks for the MITA lines it replaces (`LineMap.replaces`):
    those are listed nowhere; what the user said about one is kept for the
    own line until they say something about it; `save_spending_patterns` by
    MITA's name is stored on the own line. The later choice wins, by when it
    was last said (`confirmed_at` is renewed when the same is said again): a
    limit, own periods or accepted periods chosen after a schedule that was
    never applied keep it out (one note; refusing periods is no such
    choice). Two different schedules behind one line, one number of purchases
    behind two own lines, or an older account's statement hidden behind an
    own line: one question, no dates until answered. "Once a week, on
    Saturday or Sunday" (`weekly` with several days) is ONE purchase a week,
    proposed on the last of the days and asked about; a purchase on each day
    is `weekdays`. Tests: `tests_mcp/test_line_patterns.py`.
  - **A new month shows what it continues** (`carried_over`): the user's own
    lines from the latest month with the same amounts, never scaled (since
    2.13.2 a line that counts its purchases costs what the new month's do, and
    says what it was), in one
    list with one question about the unclear ones only — an amount from a
    plan first saved after the month's first week (whole month, week, rest
    of the month or one-time?), a day of the month used for the first time.
    A line the plan before that one already had is the user's monthly limit.
    `only_this_month: true` (the user's word only, never the name) keeps a
    line and its days in that month's plan (`_mita_only_this_month_v1`, no
    row in `spending_patterns`): the next preview and the app's rollover
    leave it out. Tests: `tests_mcp/test_month_carry_over.py`.
  - **Calendar v9** (`ui://mita/financial-calendar-v9.html`, payload version 3
    unchanged; v8, v7 and v5 are served with the current component). The
    inline card, in this order: the month and the way back to today, one
    figure (`summary.left_to_spend`), one strip (Spent / Held for bills /
    Savings), a shortage and urgent bills when there are any, the whole
    month's grid, its legend (only marks that are visible), then EITHER two
    suggestions with "View all N suggestions" OR the picked date. A deadline
    shared by all is said once; different deadlines are separate groups and
    never added up. No daily share on any date.
    - Layout from the owner's concept; colours and logo from the Figma brand
      file only. Host colours for grounds and text, brand on accents: yellow
      for today, teal for money recorded or paid, indigo for periods and
      suggestions. No logo in the card (OpenAI's UI guidelines), only in the
      exported image, from the master paths (`pages._MARK_PATHS`,
      `_WORDMARK_PATH`; tested), as are the plugin icons.
    - **Nothing is cut.** A name wraps, a sum moves under a name with no room,
      a cell's amounts shrink as one (floor 8 px): `fitText`. On v8 a long
      name made a 320 px page 452 px wide. The layout follows what is
      MEASURED, never a font's usual width: the host draws the component with
      its own system font, and Linux's is a fifth wider than Apple's (CI run
      50962160767 failed on it, no run on a Mac did).
      `test_a_wider_host_font_cuts_nothing` asks for Verdana by name.
      A number, a mark or an icon lies wholly inside its date's square
      (`CUT_MARKS`, in every rendered `fits`): marks with no room beside the
      number go under it. The checks of text could not see it: the open
      calendar cut a suggestion's diamond beside a period's mark at 390–430
      px, found on a picture.
    - **A month loaded again reads its expenses again** (`setPayload` drops
      `state.tx`). Before, in v8 too, an expense recorded in the chat was in the
      amounts and missing from the list behind them
      (`test_two_calendars_in_one_chat_do_not_mix`).
    - **A refusal shows MITA's sentence or the component's**, never a
      validator's text or an address (`errorText`).
    - **Open calendar: each purchase once.** "Recorded spending" has one row
      per budget; the merchants behind it are named only when the expenses
      add up to MITA's figures to the cent (`expensesOf`), else the category
      rows stand alone and the expenses are a folded list. A bill's payment is
      under Bills only. The stored savings share of a date is not shown. Long
      reference lists are folded and stay as the user left them (`fold`).
    - Tests: `tests_mcp/test_calendar_v9_rendering.py`; in
      `test_calendar_rendering.py` a folded list is opened (`unfolded`) before
      it is read.
  - The release smoke (`scripts/mcp/smoke_release_212.py`, 2.12 and 2.13)
    also checks a schedule change named without blaming a bill, the lines a
    new month continues and the refusal 5,200 / 5,000 / 500 → 300.00 over.
    The calendar harness (`calendar_widget_review.py --axe`) reads averages
    with `include_averages`; run it before every release, not only the tests:
    it had not run since 2.11 and still expected them by default.
- **2.13.1 (the owner's second brief of 2026-12-22, no migration;
  `docs/chatgpt-app/release-2.13.1/`).** Release candidate `3ba8ffe3` (CI run
  51031502212 green; on staging from 2026-12-22 11:10 UTC, deployment
  `2daaf446`). Then `21a5a7eb`, the same version with the new libraries, the
  privacy fixes and the category correction (CI run 51243957727 green; on
  staging from 2026-12-23 08:03 UTC until 2.13.2 replaced it, deployment
  `82558f64`; it is the way back, the schema is the same). Rules:
  - **The US state can be forgotten alone (P-1b).**
    `update_financial_profile(forget_us_state=true)`, only when the user asks
    for it; `false` or nothing changes nothing; with a state in the same call
    it is refused; a second time the answer is `unchanged`. It clears
    `mcp_user_profiles.us_state` AND `users.region` when that names a US state
    (`us_reference.names_state`). Every other row stays
    (`tests_mcp/test_forget_us_state.py` compares all of them). The gross
    income stays stored and is used for nothing without a state; MITA says so.
  - **Only the user brings a forgotten fact back.** Never ChatGPT's
    approximate location, never the country confirmed again. "I'd rather not
    say where I live" and another country drop the state and the gross income;
    confirming the US again drops what 2.13.0 and earlier left behind.
  - **One way to delete an account** (`app/services/account_deletion.py`):
    the app's `DELETE /api/auth/delete-account`, the script for requests by
    mail (`scripts/mcp/delete_account.py`, run in the API's container; it asks
    for the address, never takes it as an argument) and the tests all use it.
    The tables are read from the database, never listed by hand, so a new
    table with a `user_id` is covered, and tested, by itself. All or nothing,
    under the user's ledger lock; the caller commits. Until 2.13.0 the app's
    request was refused (422) and one recorded expense made it fail (500).
    Kept on purpose: `mcp_oauth_clients` (other people's connections may use
    the same one) and usage events never linked to anybody.
  - **A field missing in ChatGPT is first its old copy of the tools.** It
    reads the list again only after a Refresh: chatgpt.com/plugins → MITA →
    Refresh (OpenAI's help, 2026-12-23; older notes say Settings → Apps).
    Compare the server's `tools/list` with the repository
    (`scripts/mcp/build_fingerprint.py`) before changing any code: on
    2026-12-22 `only_this_month` was missing in ChatGPT and the server had
    offered it all along.
  - **A fresh account holds nothing nobody said**
    (`tests_mcp/test_fresh_account.py`: the real sign-up page, OAuth, the
    setup from the start). The rent of €700 is closed: never investigate old
    accounts for it.
  - **A long `add_transactions` is slow, not wrong**
    (`docs/chatgpt-app/release-2.13.1/performance.md`): the month is worked
    out again after each expense, and `rebalance_after_overspend` writes it
    after each covered overspend (23 expenses: 321 rounds, 27,068 row
    updates), some 2,400 trips to the database: on staging 6.5 to 14.5 s with
    the same code, depending on the machine a deployment gets (a trip takes
    0.7 to 2.9 ms there): never compare times across deployments. All or
    nothing, no duplicates on a retry, checked with a slow and a killed server.
    The time limits are per statement (10 s for writes, the wait for the ledger
    lock included), so a second write meanwhile is told to try again.
    Proposals A, B (both touch the mobile app's ledger) and C (the driver's
    statement memory, half the trips of every call) wait for the owner. Never
    slip one into another change.
- **2.13.2: nothing the user described leaves the budget without a word (the
  owner's brief of 2026-12-23, no migration;
  `docs/chatgpt-app/release-2.13.2/`).** What is meant to be released: commit
  `8e9b00cf`, draft PR #294, CI run 51457214624 green. **On staging since
  2026-12-24 06:36 UTC** (deployment `9b7ef541`, no migration, every check from
  outside passed, the 23 existing accounts the same row by row:
  `docs/chatgpt-app/staging.md`). The owner refreshed the tools in ChatGPT and
  looked at the calendar there on 2026-12-24 and 25: **not accepted**, the
  remarks are 2.14.0. The release decisions of the same day: only MITA in ChatGPT
  launches, the mobile app is paused and its server stays off, its `/ready`
  check is postponed; people can use MITA from 13, or the higher minimum age of
  their country, under 18 with a parent's or guardian's permission
  (`docs/release/age-13-plus.md`); the ChatGPT service gets a production of its
  own ("Releasing to production" below). **The page for a new account links
  neither the terms nor the privacy policy**; two documents claimed it did until
  then. The change is on `feat/sign-up-terms`, with the owner's preliminary yes;
  it goes into the release only after the lawyer's. Never write that a page shows
  something without looking at the page. Rules:
  - **Evidence reaches every MITA line** (`budget_logic`, `ENGINE_BUCKETS`).
    Until 2.13.1 only a line that already had a share took it, so an amount
    for coffee or flights (`LINES_WITHOUT_SHARE`) was lost on every schedule
    and at every income, and was missing from `unfunded_lines` too: a $5
    coffee on every working day, $115.00 in December 2026. The app's
    onboarding passes no evidence and answers exactly as before.
  - **A described line is budgeted, or named as left without money, or asked
    about.** One rule, `queries/described.py`: `no_amount` (coffee or flights
    without a price), `own_line_without_amount`, `no_purchase_this_month`. It
    shows in the preview (`described_not_budgeted` and `warnings`), in the
    notes of the save and of `get_setup_status`, and at once in those of
    `save_spending_patterns`. MITA invents no price; for a line of the user's
    own it works out purchases times price and ASKS, never adds it. None of
    it is stored or part of a draft's digest. A new line, schedule or kind of
    pattern has to pass
    `test_every_line_on_every_schedule_is_budgeted_or_asked_about`.
  - **Never asked about:** a line that does not apply; a line the user took
    out (`remove_lines`, which now also answers the question about a line
    that never had an amount; `mcp_budget_lines.updated_at` says when a line
    was set or taken out) until they describe it again; one of MITA's lines
    that has the name of a line of their own in the budget ("Coffee" is one
    coffee); what is a saved payment, and then MITA says which one it took
    (`say_payments`, in `assumptions` and the notes of
    `save_spending_patterns`). A payment is that only by its very name, or by
    the category of the two a person has one of (`ONE_PAYMENT`: rent and
    mortgage), and only when the month's budget holds it or names it as first
    due later. Never by category alone: "Subscriptions, $30" beside a saved
    Netflix is asked about, and the question says what to do if they are one.
  - **Coffee and Flights are recorded with `budget_line`**: no category
    stands for them (`budget_lines.recorded_under`, only where that month's
    budget has the line). A café purchase recorded as dining out gets a note;
    MITA never moves it.
  - **Spending the budget has no line for is `unplanned`, never `legacy`.**
    What tells them apart is the reviewed plan (`plan.budgeted_lines`, one
    rule for the status, the forecast and the calendar), never the money on
    the line's rows, which MITA moved there to cover the spending. It has no
    source, no percentage, nothing scheduled, no suggestion and no period, and
    is in `categories_at_risk` only while part of it is not covered. "Laid
    out before MITA asked how you spend" is said only of a month really saved
    before 2.7.0, and only of its own lines.
  - **No saved month changes by itself.** A budget that lost its coffee stays
    as it was saved until the user previews that month and saves it again;
    MITA says so (`plans_to_review`, `get_setup_status`).
  - **Every answer about a month agrees to the cent**, in total and line by
    line, after every step of three made-up people who do things in a mixed
    order (`tests_mcp/test_random_month.py`). `look()` reads neither the
    history, the summary, the breakdown nor the list. A new tool that names a
    month's money joins `Life.agree`; a new way to write one joins
    `Life.step`. Then look for three seeds that hold every kind of event. The
    test's clock moves with each step: MITA tells a line that was taken out
    from one described again by which came later.
  - **An amount is the user's limit, or what their purchases cost.** Every plan
    row of such a line says which (`plan_json["_mita_amount_v1"]`:
    `monthly_limit`, `purchases` with the amount MITA counted, `not_said`), so
    the answer belongs to that plan and goes on with the line. For a line of the
    user's own only `amount_is` in `budget_lines` says it (`own_amounts.settle`).
    When the amount is exactly what the month's purchases cost and another month
    would cost something else, nobody can tell: it stays, and MITA asks once.
    Never decide it from the figures, and never let a repeated amount count as a
    new word. A price and days need no amount: `amount_is: purchases` alone. A
    new schedule has to pass `test_every_schedule_in_every_month_of_a_leap_year`.
  - **A budget the income does not cover** follows the rule under "Monthly plan
    rollover". In ChatGPT: `income_shortfall` stands in the budget, the
    calendar, the forecast, the summary, what can be spent now, the setup answer
    and the answer to a changed income, payment or goal, and `SHORTFALL_FIRST`
    is in the description of each such read tool. The next step is
    `review_budget`. The preview counts what goals reserve in the month
    (`goal_reservations`): the same income pays for both.
  - **One budget's `remaining` is its own amount less what was spent on it.** It
    is not the amount to give the user: that is `available` (2.14.0, below).
    2.13.2 said beside the budgets that nobody may add them up; since 2.14.0
    they add up.
  - **One spending is budgeted once** (`queries/same_spending.py`). A line of the
    user's own with exactly the name or the code of one of MITA's IS that line
    ("Fuel"); MITA says so. Everything else is asked, never joined: a word that
    covers several lines ("Food", "Transport", "Gas"), two lines of their own for
    one of MITA's, a saved payment of the same kind. A line with the name of a
    payment due that month, or "Savings" beside a savings target, is refused with
    what to do. MITA leaves out its own unconfirmed suggestion when a payment due
    has that very name, and says it. It applies to previews and saves: a saved
    double stays until the user saves the month again, and is asked about. A name
    in another language is ChatGPT's to place (`replaces`). Being MITA's line, it
    is spread like MITA's too: "Groceries" and "Coffee" get a period a week.
- **2.14.0: how much, for what, and why, on the first screen (the calendar reviews
  of 2026-12-25, no migration; `docs/chatgpt-app/release-2.14/`).** Draft PR #294.
  Deploy only the SHA that passes CI to the dedicated staging service.
  Refresh the connection in ChatGPT and start a new conversation after deployment.
  - **A budget has one amount, on every surface: `available`**
    (`engine/available_money.py`, `ForecastResult`/`MonthPlan` → status,
    calendar, periods, suggestions, `get_spending_now`, the image). `limit −
    spent + adjustment = available`, to the cent, and the budgets' amounts add
    up to `left_to_spend`. When the month has less than the budgets hold, each
    gives way in proportion to what it has left (`share_out`, the rule of 2.12).
    Who gives way first is a product decision.
  - **The reason is said once, and it is the true one.** `MonthMoney.causes`:
    a budget that went over, spending in no budget, a payment or savings above
    their plan, money moved to another line, an income that covers less. The
    causes add up to what is missing. Never name bills or savings for somebody
    who has none, never repeat the reason under each budget.
  - **What the plan put on a date stays there** when the purchase is paid on
    another one: `planned_scheduled` of a past date, `paid` / `paid_on` of a
    purchase, `paid_here` on the date of the payment, `moved_by_payments` for the
    difference to the rows. `bill_timing.settle` still moves the rows: that is
    bookkeeping, and nothing shown as "planned" may read them.
    `still_to_come` is what a date ahead still asks for.
  - **MITA says when an expense counts on a budget of another name** (a museum
    evening recorded as entertainment, on "Art fair"): in the preview before the
    save, with the expense (`counts_on`), in the calendar (`also_counts`), and
    never for a name that says it itself (Fuel and gas). The rule itself is as
    it was (`expense_lines`, rule 3). Taking apart "stands for MITA's line" and
    "takes these expenses" is planned separately before launch.
  - **The real balance and income as it arrives are not modelled.** MITA says
    "your budget, not your bank balance" and what of the stated income is in no
    budget (`income_not_in_plan`, `income_say`). Never add that to what is left,
    never spread it. Review the design before implementing it.
  - **The forecast's pace has the bills in it** (`compute_forecast`: everything
    spent over the days elapsed), so once the rent is paid it says `danger` with
    money enough. The two services share the same forecast.
    Review any formula change separately. `plan.EverydayPace` and the
    forecast's `notes` say what the alarm is made of and how long the money
    lasts. Never put `status` or `projected_*` into the calendar.
  - **What MITA puts first** (`queries/outlook.py`, `highlights`): today, a
    planned purchase that passed with nothing recorded, a budget that runs out
    early, a period, the next purchase, then plain rests. "MITA suggests" stands
    only over advice, never over plain rests. A pace counts the plan's own days
    and needs three of them (`plan.MIN_PACE_DAYS`; before that `pace_status` and
    `days_until_exhausted` are null and only what is over its limit is at risk);
    a budget that runs out also needs two days with purchases
    (`MIN_PURCHASE_DAYS`). One question
    at most (`_worth_asking`); how a budget is spent is asked only when it holds a
    good part of what is left, and not in a month's last two days.
  - **Calendar v10** (`ui://mita/financial-calendar-v10.html`, payload version 3
    with more fields; v9, v8, v7 and v5 are served with it). The order: what is
    left and until when, the budgets that matter now, what is coming, the dates,
    the day, the budgets and the plan. A card under 560 px shows two weeks until
    "Whole month"; the open calendar has one column, two from 900 px, three from
    1,180. A budget's sum is behind a tap on it. A date shows an amount only for
    money spent or a purchase the user dated; an empty date is a number; "0"
    stands only on a past date with a planned purchase and nothing recorded,
    never before the plan began. A small date has three marks at most
    (`MARKS_FIRST`: a new period and a paid bill give way first), and its label
    and its day say all of it. A row says a thing once: after the mark "Paid"
    comes "on Dec 1", and what a section's title says ("Planned") is not said
    again under each amount (`ECHOES`). Two buttons at the bottom of the card, never
    more (OpenAI's guidelines, read 2026-12-25). The component holds no amount,
    currency sign or budget's name of its own, not in a comment either
    (`test_calendar.py` reads its source), and the saved picture keeps every
    date's cents.
  - **An answer of an earlier version in the new component** shows what it has:
    a missing field is left out, never guessed
    (`tests_mcp/fixtures/calendar/christmas-2.13.2.json`).
  - Tests: `test_available_money`, `test_calendar_outlook`,
    `test_planned_and_paid_dates`, `test_what_an_expense_counts_on`,
    `test_a_purchase_on_one_day`, `test_month_situations`,
    `test_calendar_v10_rendering`; the made-up months are in
    `tests_mcp/calendar_scenes.py`. `test_wrong_on_2_13_2` asks what 2.13.2 can
    answer too, so there it fails on a wrong figure and never on a missing
    field: keep it that way. `look()` compares the amounts, the reasons,
    the dates and the advice after every step of `test_random_month`: a new
    figure in the calendar joins `advice_and_dates`.
- **Releasing to production.** Two different things since 2026-12-24:
  - **The launch of MITA in ChatGPT is a Railway project of its own**, with its
    own empty database at 0047, new secrets and `mcp.mitafinance.com`: the plan is
    `docs/release/production-own-project.md`, the cost
    `docs/release/hosting-cost.md`. **A plan: nothing is created, and each step
    needs the owner's yes on the day.** One fixed commit, as on staging, and no
    merge into `main`. Its commands were run on a Mac against an empty database;
    change one, then run it from the text again. A tag for the release never
    begins with `v`: that starts an old workflow which builds the app's server.
  - **It stays on Railway's Hobby plan** (the owner, 2026-12-24; Pro is not allowed
    for now). Logs stay 7 days, a database ends at 5 GB, and there are no backups
    to switch on. On Pro logs would stay 30 days: plan and policy change together
    (`docs/release/data-retention.md`).
  - **So MITA copies the database itself, once a day** (added 2026-12-24;
    `docs/release/backups.md`, code in `scripts/backup/` and `deploy/backup/`).
    Written, tested on a Mac and on GitHub; at Railway nothing of it exists, and
    each step waits for the owner's yes. Rules:
    - **A copy counts only when it was fetched back, decrypted, restored and
      compared with the database, all in the same run.** Then it gets its mark,
      `<name>.ok`. The way back takes marked copies only.
    - **Counting, copying and comparing use one moment of the database**, one
      exported snapshot held until the end. So people may write meanwhile, and
      "identical" is exact. Whatever is read of the live database for the comparison
      is read through that same connection.
    - **Nothing is sorted on the live database** (`compare_databases.unequal`, not
      `compare`): a sort of a large table needs room on its disk.
    - **Its log and its monitor get our own sentences and numbers.** Another
      program's error can quote an address or a person's row: only the phrases in
      `copies.KNOWN` are repeated. Every program is started with `LC_ALL=C`: on a
      Russian Mac `pg_restore` answers in Russian, and without any language
      PostgreSQL does not even start on a Mac.
    - **29 days** stands in `KEEP_DAYS` and in the bucket's own rule, 30 in the
      privacy policy. They change together. Old copies are deleted on bad days
      too: a promise to delete does not wait for a repair.
    - **The private key is the owner's alone.** Never ask for it, never read its
      file, never run `age-keygen` for the owner in a session: its output would
      stand in the conversation. The daily test uses a key that lives as long as
      the run, so only the owner's drill proves that the owner's key works. The mark
      names the ends of the public keys, and the owner gets one mail when they change.
    - **What a drill restores is everybody's data on the owner's Mac** (added
      2026-12-25). It stands in a `copies.room()` and nowhere else, and a room is
      cleared after Ctrl-C and a closed window too: a signal ends Python without its
      `finally`, so a `TemporaryDirectory` would stay, and the server in it would run
      on. Its tests stop the drill at chosen and at twelve other moments
      (`test_a_drill_that_is_interrupted`). In these tests `time.sleep` is switched
      off: wait with `InTerminal.wait`, or a moment is over before it began.
    - **Never kill a PostgreSQL that is just starting** (`copies.undisturbed()`). It
      keeps its shared memory, a Mac has 32 places (`ipcs -m`), and when they are
      used up `initdb` says "No space left on device" with half of the disk free, and
      the owner's own PostgreSQL would not start again. After tests that stop servers
      count the places; remove (`ipcrm -m`) only what you made and nobody uses.
    - **A second place outside Railway is a proposal** (Cloudflare R2). Connect
      nothing before the lawyer's answer and the owner's yes.
    - The job has a set of packages, an image and tests of its own. Tests:
      `pytest -c tests_backup/pytest.ini tests_backup`, with
      `requirements-backup-dev.txt` installed, the programs of a PostgreSQL first in
      `PATH`, and `MITA_PYTHON` naming a Python that can run the migrations. They
      start servers of their own and never touch the one on port 5432. Only GitHub
      runs them on PostgreSQL 18, builds the image and opens a copy with the real
      `age` (`backup-job.yml`).
    - The older scripts named in `docs/release/recovery.md` make no such copy.
      Never use them.
  - **Railway asks a live service for `/health` every 30 seconds** (seen on staging
    since 2026-12-21) and restarts it when it fails. The ChatGPT service answers
    503 without its database, starts without one and recovers by itself.
  - **A request by mail is answered after a code came back from the registered
    address** (`docs/release/support-mail.md`): a sender's address can be forged.
- **The app's production, when the app comes back** (added 2026-12-22; the
  checklist with its STOP conditions: `docs/release/production-runbook.md`; every
  way back: `docs/release/recovery.md`). Rules:
  - **Two steps.** First the recovery build (branch
    `claude/recovery-schema-0047`: `main`'s code, the release's migrations and
    its pinned packages), which migrates 0036 → 0047; then the release, which
    changes no schema. A database at 0047 runs only these two: the build of
    before cannot start on it.
  - **The way back after the migration is step 1's deployment.** No database
    step, no row lost. Never `alembic downgrade` (it deletes what people did
    since), never a restore over the live database.
  - **A backup counts only after it was restored and compared**
    (`scripts/release/compare_databases.py --hold`, row by row, while people
    go on writing). The same tool says what a restore would destroy and writes
    the statements that bring back only the damaged rows.
  - **`scripts/release/preflight.sql` says GO or STOP** minutes before the
    migration. It reads only.
  - **Damaged data: pause writing first** (`ALTER DATABASE … SET
    default_transaction_read_only = on`). Reading goes on, an expense is
    refused and never half written. The statements the tool writes begin with
    `BEGIN READ WRITE`, so they run while everybody else is still paused.
  - **The rehearsal** (`scripts/release/rehearse_production.py`: the three
    real builds started by `start.sh`, the ChatGPT service as its own role,
    fictional people) runs in CI on PostgreSQL 17, production's version, when
    `alembic/`, `requirements.txt`, `start.sh` or `scripts/release/` change
    (`production-rehearsal.yml`). It must be green on the commit that is
    released. When the recovery branch moves, change `RECOVERY` there. A change
    that touches none of these starts no run: play the same script on a
    PostgreSQL 17 of your own and say so. On a Mac with Apple's processor,
    `main`'s requirements bring no `greenlet`, and every sign-up answers 500:
    install the version the release pins.
  - **A command in the checklist or in `recovery.md` was run as it stands**,
    against a local database with fictional people. The rehearsal calls the
    scripts itself and cannot see a wrong folder in the text: on 2026-12-23
    step 9 named a script the recovery checkout does not have. Change a
    command, then run it from the text.
  - **Staging proves the ChatGPT service and nothing else.** It has no app
    server: `requirements.txt`, `start.sh` and the API's routes are proven by
    CI and the rehearsal. Say which of the two a claim rests on.
  - **An account that shows the defect is made before the deployment**, on
    the old build, and read again after it. That proves the correction and
    that nothing else moved; a new account proves neither.
  - **Railway can move a service by itself** (a deployment with the reason
    "migrate", 2026-12-22 21:42 UTC). The commit stays the same and every call
    became 5 to 30 times slower until the next deployment. Look at the list of
    deployments and at `duration_ms` before blaming the code.
  - **`answer_request.py` belongs beside the database** (the API's
    container): 463 statements for one copy, almost six minutes through a
    tunnel from a Mac.
- **The release folder is `docs/release/`** (index: its `README.md`). One
  questionnaire for the owner, one checklist, one page per topic; older lists
  point there. A question to the owner goes into the questionnaire, not into a
  new list. Rules for the texts people will read:
  - The policy, the terms and the support page are drafts on the branch
    `website-launch-pages`, generated from `content/` and `facts.json`. A fact
    nobody has confirmed stays `null`, and `build.py --release` refuses. The
    age is one number there (13 since 2026-12-24).
  - **The website goes to Cloudflare Pages** (the owner, 2026-12-23: DNS in
    Cloudflare, mail at IONOS, no separate repository; nothing published). The
    pages fit it. Never connect this repository to Pages while pages are drafts:
    by default every commit of every branch gets a public address.
  - **A policy promises only what happens.** `docs/release/data-retention.md`
    says for each kind of data what deletes it today; most periods have no job
    yet. New personal data, in a table, a file or a log line, gets a row there.
  - **The API's audit log has no table.** `_ensure_audit_table` sends several
    commands in one statement, asyncpg refuses them, and every entry goes to
    `logs/audit/*.jsonl` on the server's disk (checked on 2026-12-23 with a
    local build). Do not repair it alone: a table would keep mail and IP
    addresses until a job deletes them.
- **Launch privacy fixes (owner's third brief of 2026-12-22; branch
  `feat/launch-privacy-fixes`, on top of the package upgrades, no migration).**
  Found while the privacy policy was written against the code. Rules:
  - **An invitation link never says whose it is.** `GET
    /api/waitlist/status/{ref_code}` is public and the code is in the link
    people pass around; it answered with the sender's e-mail address. The
    waitlist's log lines name the entry, never the address. Nothing is ever
    added there that identifies the person (the waitlist is given up since)
    (`app/tests/test_waitlist_privacy.py`).
  - **No link with a token to a place MITA does not run.** Reset links named
    `app.mita.finance`; nobody has registered `mita.finance`, so whoever does
    would have received each token with the address it opens. One function
    builds the link (`email_service.password_reset_link`) from `WEB_APP_URL`;
    empty, the default, means no page can open one, and the mail is refused
    (the route still gives its usual answer). Set it only together with a page
    that works. The mail templates still name `mita.finance` in plain links:
    owner item (`app/tests/test_password_reset_link.py`).
  - **What the policy promises and only support can do** is
    `scripts/mcp/answer_request.py` (`copy`, `password`, `waitlist`), beside
    `delete_account.py`, until the app is released. The copy
    (`app/services/account_export.py`) reads the tables from the database as
    the deletion does, so a new table is in it by itself, and leaves out every
    column that is a secret or its digest. The address is typed, never an
    argument and never printed (`app/tests/test_support_requests.py`).
- **One display name per category** (`app/mcp/categories.py`): every result
  carries `category_label`; budget status and the forecast put an expense
  category on its paired plan bucket's line ("Fuel" = `transport gas` +
  `gas`) when that bucket is in the month's plan. Pairs must be declared in
  `app/config/category_aliases.py` (tested) — never invent one. New plan
  buckets or expense categories need a label (tested).
- **An expense counts on the line it belongs to (F-2 fixed 2026-12-09,
  release blocker; `app/services/expense_lines.py`).** ONE rule for the
  shared ledger (`rebuild_month_plan`, so the app's rows and forecast too)
  and every MCP read (`ledger.spend_by_day_and_category` via
  `plan.MonthPlan.lines`, history, suggestions): a linked bill payment
  first (`obligation_lines.plan_line_of`); then the user's own / a saved
  payment's line it was recorded on; its own category when that is a line of
  the month; its paired MITA line (`PAIRED_PLAN_LINE`, the table
  `categories.PRIMARY_PLAN_BUCKET` is) — the user's OWN line replacing it when
  exactly one does (`mcp_budget_lines.replaces`), else the MITA line when the
  month has it; else its own category. Categories that could be several
  lines (transportation, food, shopping…) are never guessed. Nothing stored
  is rewritten by a read; `category_codes` still names the expense category
  (`SpendByLine.sources`). No category stands for MITA's Coffee and Flights:
  an expense reaches them by `budget_line` (2.13.2 above). The save writes `mcp_budget_lines` BEFORE
  `replace_month_plan`. A legacy month keeps its per-date rule (owner
  decision 2026-11-03). Tests: `tests_mcp/test_category_accounting.py`,
  `app/tests/test_expense_lines_ledger.py`.
  - **A question by category counts the user's own line too** (found
    2026-12-23 by playing OpenAI's review case 4; also wrong in `3ba8ffe3`,
    which staging ran until that day; seen there on a made-up account before
    the deployment, gone after it). An expense recorded on an own line is stored as
    `my:<label>`, so `get_spending_history` and `list_transactions` asked for
    "groceries" answered from MITA's category alone: 4.00 instead of 70.00,
    and "down" in the month a person gets a line of their own.
    `queries/budget_lines.asked_category` is the one rule: the category, its
    MITA line, and an own line that takes the place of exactly that. An own
    line that covers more ("Food": groceries and dining out) is named in a
    note and never split. Where nothing is asked for, both are one row under
    the user's name (`shown_on_own_line`). Reads only: no ledger, plan or
    schema change.
- **Only this account, worded so.** A name in `list_transactions(merchant=…)`
  matches only this user's own expenses; the description, a result note and
  the server instructions say MITA cannot see another account.
- **No app-level "read-only".** The v2 app writes: `serverInfo.description`
  equals the listing description, and `test_acceptance_fixes.py` forbids
  "read-only" on the listing, server text, scopes, consent page and skill.
  Tool-level read-only statements stay on read tools. ChatGPT's developer-mode
  app object has its own Description field — the runbook must give v2 text.
- **A DCR client keeps its registered scopes** (SDK `validate_scope`): adding
  a scope breaks existing connections with `invalid_scope` until they
  re-register (backend-findings F-7).
- **History is aggregated in SQL by LOCAL month** (`app/mcp/queries/history.py`,
  `date_trunc('month', timezone(user_tz, spent_at))`), never returned as raw
  rows. A month before the first recorded expense is `before_tracking` (no
  data — not zero); a complete month with nothing recorded is `recorded` with
  0; the current month is `in_progress` and never enters an average. Trends
  and the late-month share need `MIN_MONTHS_FOR_TREND` (3) complete months,
  else `insufficient_data`. Six months is an analysis window, not retention.
- **Plugin package** (`plugin/mita`): `onboardingSkill: "./skills/setup/SKILL.md"`;
  `build_plugin.py` packages `skills/` and validates SKILL.md front matter
  (name = directory, description), the onboarding path and the starter prompts
  (<= 3, <= 128 chars, unique, no @mention), plus the current submission
  rules (`docs/chatgpt-app/openai-compliance-2026-10-27.md`): category list,
  brand contrast, one-line fields, release notes and demo URL, no reviewer
  credentials, screenshot format, and `mcp.json` declaring
  `extensions["com.openai"].auth`: `"type": "oauth"`, `"client": {"mode":
  "dcr"}` and the three addresses `authorizationUrl`, `tokenUrl` and
  `registrationUrl` (`/authorize`, `/token`, `/register` of the server's own
  host). Without the addresses OpenAI refuses the ZIP
  (`mcp_auth_incomplete`), although the server publishes them; the package
  lacked them until 2.13.1. The portable schema does not model the
  extension, so the validator strips it before the schema check. The
  listing never mentions pricing, trials or Premium, and never promises
  records "in the MITA app" while the app is not in the stores (tested).
  Release notes are a summary (at most 250 words, tested) and stand word for
  word in `docs/chatgpt-app/review/release-notes.md`.
  `tests_mcp/golden_prompts.json` (en/ru/bg,
  reviewer-authored, never from real users) must cover every published tool;
  its `description_mentions` pin trigger phrases in tool descriptions.
  Conversation rules: `docs/chatgpt-app/dialogue-contract.md`.
- **Feedback and usage statistics** (migration 0039): `submit_feedback` stores
  the user's own words in `product_feedback` (user id, cascades) and emits only
  type/area/rating. `analytics_identities` maps user id -> HMAC key and
  cascades to `analytics.events`, so account deletion and
  `set_usage_analytics(false)` delete every linked event (the opt-out call
  itself is recorded unlinked via `override_consent`). Production writes
  events through ONE background task (`DatabaseSink`); tests on the shared
  connection use `background=False`. Metabase/report read `analytics.*` only
  with `mita_analytics_reader` (`scripts/mcp/analytics_reader_role.sql`).
  Segment thresholds are rows in `analytics.segment_thresholds`.
- **Capacity** (`docs/chatgpt-app/capacity-plan.md`): measured with
  `scripts/mcp/benchmark_capacity.py` on a LOCAL `*capacity*` database
  (600k transactions, 1.47M plan rows, 500k events): every tool query p95
  ≤ 20 ms, 1–6 statements, index scans only — no index added (no 0040). Re-run
  it after any query-layer change; never against staging/production. Re-run
  2026-11-04 for 2.7.0: a calendar path reading the month's rows five times
  measured p95 53.4 ms — fixed by one read (`queries/plan.month_plan`):
  calendar p95 14.4 ms, status 11.1, forecast 10.0, spending profile 6.1.
  2026-12-02 (economic personalization): the calendar reads the user's
  history for its suggestions (12 statements, +5–7 ms p50; p95 23–28 ms on
  the laptop, above 20 ms like `financial_climate`), the preview its evidence
  (8 statements, p95 17–20 ms); no index added — a covering index on
  `transactions` is the owner's option if the calendar must stay under 20 ms.
  `scripts/mcp/e2e_v2.py` is the public acceptance conversation (sign-up →
  budget → writes → new connection → history → goal → feedback → negatives →
  analytics audit → cleanup); it refuses production hosts.
- **A new read tool goes into `scripts/mcp/e2e_http.py`'s `TOOLS`.** The
  container end-to-end step of MCP CI (the last one) fails unless every
  published read tool is called with a read-only grant; the suite alone does
  not catch it (MCP CI on `dbdc118` went red there).
- **Deleting a test account is `delete_account` (2.13.1 above) or
  `e2e_v2.cleanup`, never `DELETE FROM users`.** The ledger does not go with
  the user. Production's `transactions.user_id` key has no cascade (0036's
  note), so the statement fails there; a database built by the migrations
  alone has no such key, and the expenses stay behind. `daily_plan`,
  `scheduled_expenses`, `goals` and the MCP/OAuth tables do cascade.
- **The MCP database role is least-privilege** (`scripts/mcp/mcp_service_role.sql`,
  owner-run after the migrations): exactly the tables and `users` columns the
  domain writers touch, no DDL. A new write path needs its grant there — an
  ORM insert with `RETURNING` needs `SELECT` as well as `INSERT`. Verify by
  running `e2e_v2.py` against a local server connected as `mita_mcp`: the
  redistribution audit is non-blocking, so a missing grant there surfaces
  only as a logged warning, never as a failed call. Locally:
  - apply `mcp_service_role.sql` to the scratch database (`psql -v
    mcp_password=…`; the role is cluster-wide, so an existing one keeps its
    password) and connect as `mita_mcp`;
  - scan the server log for warnings.

  2.12's smoke passed this way on 2026-12-20 (181/181). A local
  `DATABASE_URL` needs `?sslmode=disable`: the async engine asks for SSL, a
  local PostgreSQL without it answers "rejected SSL upgrade", and `/health`
  stays "unavailable" with only `readiness_failed` in the log.
- **Naive datetimes mean UTC only in a UTC process.** asyncpg encodes a naive
  value bound to a timestamptz parameter with `astimezone()`, i.e. in the
  process's local zone. The image sets `TZ=UTC`, `python -m app.mcp` pins it
  (`pin_process_timezone`), and `tests_mcp/conftest.py` does too — a laptop
  in Sofia otherwise shifts every date window by 3 hours (found by running
  `scripts/mcp/e2e_http.py` against a local server). Keep all three.
- **Spend is the ledger.** Every MCP spend figure is `transactions` with
  `deleted_at IS NULL`, keyed by `local_day_of(spent_at, user.timezone)`;
  allocations are `daily_plan.planned_amount`. Do not read
  `daily_plan.spent_amount` (a cache that can lag).
- **Only TRUSTED sources** from `docs/chatgpt-app/data-trust-audit.md`. No AI
  endpoint, recommendation engine or cohort data is reachable from MCP.
- `mita.finance` is **not registered**; the MCP host is `MCP_PUBLIC_URL`.
- **Two credential checks, one lockout counter.** The mobile login
  (`app/api/auth/login.py`, intentionally untouched by the MCP work) and the
  ChatGPT consent page (`app/services/credential_verification.py`) apply the
  same rule (5 failures → 30 min) to the same `users` columns. Change both together.
- **OAuth tables (migration 0037)** `mcp_oauth_clients`,
  `mcp_oauth_authorization_codes`, `mcp_oauth_refresh_tokens`: additive,
  codes/refresh tokens stored as SHA-256 digests, rows cascade with the user.
  Applied by mita-production's `start.sh`; the MCP service never migrates.
- **Money leaves MCP as strings** (`"1234.50"`, `Decimal` quantized half-up);
  every payload names its currency; mixed recorded currencies are disclosed in
  `notes`, never converted. Goals without a target date get `on_track: null`
  (the forecast engine says `False`, which is a verdict nothing supports).
- **MCP logging takes over the tree.** `app.core.logging_config` (imported by
  the domain layer) gives `app` its own handlers with `propagate=False`;
  `app.mcp.observability.configure_logging` undoes that, emits one JSON line
  per record to stdout, keeps `app.*` at WARNING (domain code logs amounts at
  INFO, e.g. `compute_forecast`) and withholds message text from non-MCP
  loggers. Never log tokens, amounts, merchants, e-mails or tool arguments.
  `__main__.import_build_service` takes over BEFORE importing the service:
  the import computes the sign-in example through the forecast engine, whose
  INFO line otherwise went out in plain text with (fictional) amounts
  (`tests_mcp/test_startup_logging.py`).
- **Lint like CI before pushing:** `black --check`, `isort --check` AND `ruff
  check` (MCP CI on `app/mcp tests_mcp scripts/mcp`, Backend CI on the whole
  repo), and `bandit -r app/ -ll`, which reads `app/tests` too: no SQL built
  from strings there either (use SQLAlchemy's reflected tables). isort
  rejects a parenthesised import that black accepts.
- **MCP tests live in `tests_mcp/`** (own env: `pip install -r requirements-mcp-dev.txt`,
  then `python scripts/dev/project_tests_only.py`;
  run `PYTHONPATH=. pytest -c tests_mcp/pytest.ini tests_mcp`). Real PostgreSQL,
  one rolled-back transaction per test, tools driven through the SDK client
  over ASGI. Assert exact figures, not status codes. The session manager runs
  once per service and inside the test task — use the `mcp` harness.
- **`scheduled_expenses.recurrence` is `once | weekly | monthly | null`.**
  `"once"` is one-time; only weekly/monthly are recurring.
- **Deploy/package.** MCP image `deploy/mcp/Dockerfile`, Railway config
  `deploy/mcp/railway.json` (set as the `mita-mcp` service's config file).
  Plugin ZIP: `scripts/mcp/build_plugin.py --check` (CI) / `--release`
  (refuses placeholders, example hosts and `mita.finance`). The seeder
  `scripts/mcp/seed_review_account.py` fills a demo of the app's API, goes
  through `_target_guard` and never writes to production; it is not OpenAI's
  review account (next rule). CI job `mcp-ci` runs all of it.
- **What OpenAI's reviewers see is played by a test**
  (`tests_mcp/test_review_account.py`). It reads the account from
  `docs/chatgpt-app/review/review-account.md`, enters it through the tools,
  plays the five positive cases of the package and compares every figure on the
  pages, the months that follow and the words the calendar shows. A prompt or a
  figure changes in one place and the test names the others: the package's
  template, `positive-test-cases.md`, `demo-script.md`. The account is entered
  by hand in ChatGPT, on production, and has to be kept current: its page says
  what to do on the 1st of a month. The guide to the submission:
  `docs/release/openai-submission.md`.
- **`requirements-mcp.lock` is the image's whole closure**, installed with
  `pip install --no-deps`, and CI's `pip-audit` of it gates every later MCP
  step (security gate, suite, image, container e2e). A new advisory turns
  CI red without a code change. Fix by raising the one pin when PyPI shows
  the fixed version has the same requirements (note it in the header, as
  for `opentelemetry-api` 1.45.1 on 2026-10-23 and `dnspython` 2.9.0 on
  2026-10-27), else regenerate with
  `scripts/mcp/lock_deps.sh`; then redeploy staging so it runs the fix.
- **Owner-gated items** live in `docs/chatgpt-app/OWNER_ACTIONS.md`; the
  current OpenAI requirement matrix (official sources, re-read 2026-10-27) in
  `docs/chatgpt-app/openai-compliance-2026-10-27.md` — re-check OpenAI's
  pages rather than trusting older notes; readiness
  table in `docs/chatgpt-app/review/submission-checklist.md`; pre-existing API
  defects found along the way in `docs/chatgpt-app/backend-findings.md`
  (second goal → 500, plan vs transaction category names).
- **ChatGPT grants are bound to the password.** Codes, refresh tokens and
  access tokens carry `tv` (token_version) and `cfp` (HMAC of
  `users.password_hash`, keyed ONLY by `MCP_GRANT_FINGERPRINT_SECRET` — never
  the CSRF secret); any password change, by any path, ends the
  connection on the next call/refresh. `/reset-password` bumps token_version
  only best-effort, which is why `cfp` exists. There is no user-facing
  "sign out of all devices" endpoint in MITA.
- **Redirect URIs match exactly** (`app/mcp/auth/redirects.py`); DCR accepts
  only code/refresh grants, `response_types=["code"]`, no jwks, <= 4 KiB
  metadata; /register, /token, /authorize, /revoke are rate limited per IP.
  Adversarial regressions: `tests_mcp/test_oauth_adversarial.py`.
- **"Per IP" means Railway's `X-Real-IP`, never `X-Forwarded-For`**
  (`ratelimit.client_address`, every per-IP limit incl. sign-in/sign-up).
  Railway's edge writes `X-Real-IP` over anything the client sent and sends
  `X-Forwarded-For` as "<client>, <edge address>" with a rotating edge
  address: counting by its last hop meant a 40-request /authorize burst on
  staging never got a 429 (2026-10-28, V7 in `oauth-security-audit.md`).
  No header = the TCP peer,
  so uvicorn runs with `proxy_headers=False` (`__main__.ForwardedProto`
  keeps the https scheme); a repeated or malformed header shares one bucket;
  the service refuses to start with a TCP proxy. Never put
  `forwarded_allow_ips="*"` back.
- **OAuth audit:** `docs/chatgpt-app/oauth-security-audit.md` (threat → evidence
  table). Pre-deploy HTTP e2e: `scripts/mcp/e2e_http.py` (also run against the
  built image in `mcp-ci`, across a container restart, with a log scan). The
  image installs `requirements-mcp.lock` (full lock; regenerate with
  `scripts/mcp/lock_deps.sh`).
- **AS metadata is MITA's own route** (server.py): it advertises
  `token_endpoint_auth_methods_supported` incl. `none` (ChatGPT registers as a
  public PKCE client) and pins `issuer` to the exact configured origin (no
  trailing slash — issuer comparison is exact). Staging: separate Railway
  project `mita-mcp-staging` (docs/chatgpt-app/staging.md), pinned commits,
  one replica.
- **Staging** runs in its own Railway project `mita-mcp-staging` (private
  Postgres, fresh secrets, one replica, source pinned to a commit). Verified
  over public HTTPS with `scripts/mcp/e2e_http.py` and
  `scripts/mcp/staging_failure_modes.py`; results in
  `docs/chatgpt-app/staging-acceptance.md`. Real-ChatGPT acceptance is owner-run.
  Since 2026-11-04 07:27 UTC it runs `2ab2e0f` (deployment `390805cb`, MCP
  2.7.0, alembic 0042, `staging.md` → "MCP 2.7.0"; the earlier fictional
  review accounts were deleted the same day); since 2026-11-04 23:19 UTC
  `601a3d7` (deployment `618cd6d9`, MCP 2.8.0, alembic 0044, OECD excluded,
  `mita_regional_ingest` NOLOGIN, `staging.md` → "MCP 2.8.0 — deployed"); since 2026-11-09 18:13 UTC `789bfb6` (deployment `20c1191f`, MCP 2.9.0, no migration, 7,047 observations, `staging.md` → "MCP 2.9.0 — deployed"); since 2026-11-12 18:28 UTC `8970756` (deployment `b1b09ac9`, MCP 2.10.0, no migration, deployed by the re-pin alone — no database access, so its 5 fictional check accounts await clean-up; `staging.md` → "MCP 2.10.0 — deployed"); since 2026-11-16 17:22 UTC `65adcd9` (deployment `da577082`, MCP 2.11.0, component v5, no migration, re-pin alone); since 2026-11-24 17:57 UTC `edb306f` (deployment `4e22b865`, MCP 2.11.0 with Gate 1, alembic 0045 by the owner-authorised key `mita-staging-2110`, revoked: dry run 28 `chatgpt` / 2 `unknown`, no `UPDATE`; every check green but the "≈" pill clipped at 320 px; all fictional accounts deleted; `staging.md` → "MCP 2.11.0 Gate 2"); since 2026-11-29 17:58 UTC `7893eca` (deployment `7007919d`, the G2-D1 fix, re-pin only by the owner's authorisation of staging deployment and read-only verification: G2-D1 check 274/274, harness 77/77, `smoke_envelopes_2100` 50/50, logs clean; fictional check accounts left, two kept for the owner's acceptance of 1 December; `staging.md` → "MCP 2.11.0 G2-D1 re-pin"); since 2026-11-30 18:46 UTC `ae95f9c` (deployment `f579a497`, MB-1 / ME-2 / ME-3, re-pin only, by the owner's staging-only authorisation: the month-end case on the last day 167/167, `e2e_v2` 79/79, the fail-closed checks 25/25 from a scratch copy that signs its user up through the page, the 1 December change and the acceptance rehearsal; the two accounts whose passwords appeared in a report retired through the temporary key `mita-staging-2110b` — database used for that only, backup restore-tested, every other account's rows identical by digest, key revoked; `staging.md` → "MCP 2.11.0 MB-1 / ME-2 / ME-3 re-pin"); since 2026-12-10 16:21 UTC `38a3e6f` (deployment `f3af946d`, the final sprint: F-2 fixed, calendar v7; alembic 0046 by the temporary key `mita-staging-2110c`, revoked; backup restore-tested; Eurostat `ilc_di01` / `hbs_str_t223` / `hbs_exp_t133` ingested; `e2e_v2` 86/86, the owner's script rehearsed 54/54, failure modes 25/25, logs clean, owner's account identical; `staging.md` → "MCP 2.11.0 final sprint"); since 2026-12-21 19:33 UTC `e17c252d` (deployment `d1d279fe`, MCP 2.12.0, alembic 0047, calendar v8; who applied 0047, how, and whether a backup was made is recorded nowhere: never apply it again); since 2026-12-22 07:07 UTC `374da23a` (deployment `531b7c3b`, MCP 2.13.0, calendar v9, the re-pin alone, no migration: an account made on 2.12.0 reads the same in every field 63/63, `smoke_release_212` 193/193, calendar harness with axe 90/90, `e2e_v2` 86/86, refusals 25/25, logs clean, every account's rows identical by digest, test accounts deleted; `staging.md` → "MCP 2.13.0"); since 2026-12-22 11:10 UTC `3ba8ffe3` (deployment `2daaf446`, MCP 2.13.1, the re-pin alone, no migration: two accounts made on 2.13.0 read the same, then had only the state forgotten 98/98, `smoke_release_212` 215/215, calendar harness with axe 90/90, `e2e_v2` 86/86, refusals 25/25, logs clean, the other 23 accounts' rows identical by digest, test accounts deleted; `staging.md` → "MCP 2.13.1"); since 2026-12-23 08:03 UTC `21a5a7eb` (deployment `82558f64`, the release candidate, also 2.13.1, the re-pin alone, no migration: an account made on `3ba8ffe3` reads the same 72/72, the category correction 82/82 on an account that had shown the defect, `smoke_release_212` 215/215, calendar harness with axe 90/90, `e2e_v2` 86/86, refusals 25/25, a copy, a new password and a deletion by the scripts for requests by mail, a new account on the deleted one's address 57/57, logs clean, the 23 existing accounts' rows identical by digest, test accounts deleted; `staging.md` → "The release candidate `21a5a7eb`"). An SSH tunnel through the MCP container dies when that container is replaced (a deploy, a restart): go through the Postgres container, or reopen it after each; every staging secret and both database
  passwords were rotated on 2026-10-23 after Railway's 2026-10-21 security
  incident (`staging.md` → "Credential rotation"). It is connected as
  `mita_mcp`, so a missing grant shows up there before production; staging
  acceptance closed 2026-10-19 (`docs/chatgpt-app/HANDOFF.md`);
  `scripts/mcp/e2e_v2.py` results are in `staging-acceptance-v2.md`, whose §6
  is the owner's real-ChatGPT script. **Never a TCP proxy to reach the
  database** (owner brief 2026-11-04: PostgreSQL is never exposed publicly to
  work around tooling; the proxies of October were the old practice).
  Migrations and checks reach staging from the operator machine over
  Railway's private SSH path (`ssh.railway.com`: `railway ssh`, `ssh -L`
  into the project's private network), which needs an SSH key on the
  owner's Railway account — registering one is the owner's decision (on
  2026-11-04 the owner authorised a temporary key, revoked after use). A
  Railway volume backup needs a Pro workspace: back up with `pg_dump -Fc`
  onto the Postgres volume over SSH and restore-test it. If no
  secure path exists, stop and report; never deploy code whose migrations
  or grants are missing. Prove the owner's account untouched with
  `scripts/mcp/staging_account_fingerprint.py` (counts and digests only)
  before and after each step.
- **Secret values never pass through a chat, a tool argument or a log.**
  Generate into a 0600 file (`generate_keys.py --out`), set with
  `railway variable set NAME --stdin --skip-deploys`, and inspect only through
  `railway run` scripts that print names, booleans or counts; delete the
  files afterwards. A Railway template database's `postgres` password changes
  only through Railway's **Regenerate** (owner, dashboard) — never
  `ALTER USER` or a hand-edited variable; custom roles (`mita_mcp`) change by
  `ALTER ROLE` with a locally computed SCRAM verifier plus the matching
  `DATABASE_URL`, in one sequence.
- **Tool metadata states limits as facts, never steers the model elsewhere.**
  OpenAI forbids metadata that influences how the model treats other
  plugins/services, so every description carries `READ_ONLY_DISCLAIMER`
  ("MITA cannot initiate, execute or facilitate payments or money transfers")
  and nothing tells ChatGPT what to do outside MITA. Real ChatGPT still offered
  to "prepare" a transfer through the user's bank after refusing — that is
  ChatGPT's own help, not a MITA capability; never answer it with a transfer tool.
- **Budgeting arithmetic, never licensed advice or automated money actions.**
  OpenAI's Usage Policies (update dated 2026-10-21, effective 2026-11-20,
  owner-verified on the official page 2026-10-28) forbid tools that give
  tailored advice requiring a professional licence without a licensed
  professional, and automating high-stakes actions in financial activities,
  credit or insurance without human review. MITA passes because it does
  neither (`docs/chatgpt-app/openai-compliance-2026-10-27.md` → A5): figures
  are arithmetic from the user's own records, writes are the user's requests
  (destructive ones approved), rent/loans/insurance are only budget lines.
  Adding investment, credit, insurance, tax or legal guidance, or any
  automated action on money, needs a new usage-policy check first.
- **`get_financial_summary.top_categories` is the top three only.** The rest
  of `spent_total` is named only by `get_spending_breakdown`. `other` is a real
  MITA category (`app/config/category_config.py`), so ChatGPT relabelling an
  unlisted category as "Other expenses" conflates it with real data; the
  description and the `CategorySpendOut.category` schema text say so. Do not
  "fix" this by adding a synthetic `other` bucket to the payload.
- **Production rollout facts (read-only checks, last on 2026-11-17).** Plan:
  `docs/release/production-runbook.md` ("The app's production" above).
  - `mita-production` has **no Railway healthcheck**, so a new deployment goes
    Active when its container starts and the old one stops. A failed boot
    migration therefore leaves nothing serving. Enable `/health` (200 even
    when degraded) before the 0037 merge (O-11a).
  - Production DB is Railway **Postgres 17 `mita-production-db`** (private
    host), not Supabase. Its public TCP proxy is gone since November (O-4b).
  - Once production is at 0047, today's build cannot boot on it (`Can't locate
    revision identified by '0047'`). The way back is the recovery build, never
    a downgrade.
  - `scripts/mcp/check_leaked_secrets.py` compares live variables with all 43
    committed secret fingerprints and prints names only. It is owner-run,
    because reading production variables is owner-only. Ten of the 43 were
    found on 2026-12-22 by reading every version of every file: an earlier
    "0 matches" proves nothing. It also says `LOOK` for `JWT_PREVIOUS_SECRET`
    and `UNSEEN` for a variable named by `--expect` that was not in the input
    (Railway leaves sealed ones out). What to replace, in which order:
    `docs/release/credential-rotation-checklist.md`.
  - **The API signs and checks user tokens with `SECRET_KEY`**
    (`auth_jwt_service`), not with `JWT_SECRET`, and accepts anything signed
    with `JWT_PREVIOUS_SECRET`: never put an old exposed value there.
  - **This repository is public.** No document names where an exposed value
    stood or what it opened: a number and a fingerprint, the rest is in the
    owner's own inventory.
- **The financial calendar is an MCP App** (2026-10-24, MCP 2.2.0, 24 tools;
  `docs/chatgpt-app/financial-calendar.md`). `get_calendar_month` (data, no
  template) and `show_financial_calendar` (the ONLY tool with
  `_meta.ui.resourceUri` → `ui://mita/financial-calendar-v10.html` since
    2.14.0; v9 from 2.13.0, v8 from 2.12.0, v7 from the final release sprint of 2026-12-09,
    v6 from the 2.11 economic personalization, v5 from 2.11.0, v4 from
    2.10.0, v3 from 2.7.0); the
  render tool recomputes from the account and never takes figures as
  arguments. Rules:
  - **One query, both tools, the sign-in example**: `queries/calendar.py`
    (`build_calendar` is pure). Its figures equal `get_budget_status` and
    `get_budget_forecast` for the same month (tested) — never a second
    calculation. Lines are grouped once — set aside / commitments (the
    forecast's bills: `is_bill_line` + recordable saved payments' categories
    by `counts_in_month`, the budget draft's rule) / everyday — and the groups
    add up to the plan.
  - **A date's verdict is everyday-only**: over/within compares everyday
    spending with that date's everyday plan; a date without one gets no
    verdict; future dates show the plan, never a forecast. Bills are dated
    markers, never added to a total.
  - **The model gets a short view, the component the month**:
    `ToolOutput(text, component_meta)` in `runtime.py`; `_meta["mita/calendar"]`
    is delivered to the component only.
  - **The component loads nothing and writes nothing**: empty CSP allowlist,
    no remote URL, no fetch/XHR, no `innerHTML`, only `get_calendar_month`
    and `list_transactions` through `tools/call` (tested on the source).
    System fonts and host colours (OpenAI UI guidelines); MITA colour only on
    accents; the exported image uses the master logomark (tested).
  - Bump the URI's `-vN` for a breaking component change. `ui.domain` comes
    from `MCP_WIDGET_DOMAIN` (an origin; production refuses to start without
    it since 2026-10-27; set it on staging for the real-ChatGPT run).
  - **Bills on their due dates** (owner decision 2026-11-02, MCP 2.5.0,
    `docs/chatgpt-app/bill-due-dates.md`): R4 adopted, plus a bill line's own
    money following its payment and bill lines never donors. Each bill has a
    `state` (paid / overdue / due_today / upcoming / later): since 2.7.0
    `paid` comes ONLY from expenses the user linked to that due date
    (`obligation_payments`, the `bill_payments` proposal of 2.5.0, adopted by
    the owner's brief of 2026-11-03) — never from category spending.
    `REMINDER_DAYS` = 5 is a
    reminder in the calendar only — never an allocation, never a push, e-mail
    or scheduled job. Plans saved before 2.5.0 keep their layout until the
    user saves the month again (no silent rewrite).
  - Known model gaps the calendar shows and does not hide: in LEGACY months
    (no line kinds) everyday overspending still drains later dates per date;
    months laid out since 2.7.0 settle planned and flexible lines within the
    line first (R2, owner brief 2026-11-03). F-2 is fixed (2026-12-09). Do
    not change the rebalancing of legacy months without a new owner decision.
    Behaviour is pinned with hand-checkable figures in
    `tests_mcp/test_money_consistency.py` (the review month, the bill cases)
    and `tests_mcp/test_bill_due_dates.py` (the owner's November); a model
    change must update those figures deliberately, and every scenario there
    also checks status / forecast / calendar / stored rows / the mobile API's
    figures against each other.
  - **Money is never cut off on a narrow phone, and keeps its cents**
    (2.11.0; whole euros in a phone's grid drew a €1.50 coffee as "2"):
    `fitText` shrinks what does not fit, only then drops the cents of an
    amount of 100 or more (said under the grid), stacks tiles and buttons;
    the harness and the rendered test check 320, 360 and 390 px.
  - **The 2.6.0 redesign** (owner, 2026-11-03): no "PLAN" label in date
    cells (one caption says plan vs spent), larger cells and amounts,
    category families as monochrome OUTLINED icons (OpenAI UI guidelines:
    system fonts, system colours for text and icons, brand colour only on
    accents, badges and the primary button; no logo in the UI) — a user line
    takes the icon of the MITA line it `replaces`, as saved
    (`CalendarLineOut.replaces`). The component holds no account data of its
    own (`test_the_component_holds_no_account_data_of_its_own`); every figure
    comes from the tool result for the signed-in user.
  - Regressions: `tests_mcp/test_calendar.py`; the local MCP Apps host
    `scripts/mcp/calendar_widget_review.py` (sign-up, tools, sandboxed iframe,
    axe, PNG) → `docs/chatgpt-app/review/calendar-v1/`.
- **The sign-in page is presentation over a fixed flow** (branch
  `feat/chatgpt-auth-ui`, 2026-10). `app/mcp/auth/pages.py` renders
  `/oauth/login` and its error pages; `login.py` owns the flow and must not
  change for looks. Rules:
  - **No JavaScript, nothing third-party** — the audit's XSS control. CSP
    stays `default-src 'none'` with no `script-src`; `font-src 'self'` and
    `img-src 'self'` serve the three brand fonts in
    `app/mcp/auth/static/fonts/` (OFL subsets built by
    `scripts/mcp/build_auth_fonts.py`) and the hero photograph in
    `static/images/` (WebP), by exact name from `/oauth/assets/` with a
    content version. All depth and motion is CSS; under
    `prefers-reduced-motion` every animation is off, and nothing but the
    decorative flying expense starts invisible (tested). A show/hide-password
    toggle would need script: deliberately absent.
  - **Brand values come from Figma**, not the website section above:
    `docs/brand/AUTH-UI-DESIGN.md`. The logo is the Figma master vector.
  - **Copy states facts only** (`data-inventory.md`). Example prompts must map
    to published tools and demo figures are labelled fictional;
    `test_auth_ui.py` forbids "bank-grade", "encrypted", "free", "read-only"
    and the like. Keep the tested security sentences: the forgery warning,
    "cannot move money, make payments or connect to your bank" and the one
    generic "Sign-in failed" for every cause.
  - **The primary button is the first submit button**, so Enter signs in;
    Cancel keeps `formnovalidate`. Errors mark their field (`aria-invalid`,
    `aria-describedby="form-error"`); a sign-in failure marks both fields
    identically whatever the cause.
  - **Success is an immediate 302 to ChatGPT.** No "connected" interstitial:
    it would put the code in an HTML body and claim a connection before
    ChatGPT's token exchange. What to ask next is shown before submitting.
  - **A refused `/authorize` in a browser is a page**
    (`app/mcp/auth/browser_errors.py`, `Accept: text/html` only): same status,
    `Retry-After` and redirects; JSON for everything else; never echoes the
    request. A database or network failure on the sign-in page is a 503 page
    with no code issued, logging the exception class only.
  - **The final connect page** (v5.2, owner-approved 2026-10-26; audience
    research and decisions in `docs/brand/AUTH-UI-AUDIENCE-AUDIT.md`). The
    person already chose to connect, so the page is short: the hero (headline
    "Know what you can safely spend each day." — "each day", never "today";
    one line of value; the question "How much can I safely spend per day?"
    and MITA's answer for the fictional month; Connect), four things to ask —
    each a different ability, never the hero's question again — then the
    sign-in card, "You stay in control" (four facts, the full wording in a
    closed `<details>`), the month (an AI-generated photograph — Figma AI,
    "Illustration" in its alt text, never a customer — and the calendar), the
    rest of what you can ask, one closing line. Full-colour master logo. Cards
    only for product UI (the answer, the form, the calendar). **The example is
    computed, never typed**: `app/mcp/auth/demo.py` runs fictional inputs
    through `month_calendar`, `build_calendar` and the forecast engine (R3:
    €59.60 a day, the €30.00 internet bill held), and keeps its expenses inside
    each date's plan in same-name categories so MITA's rebalancing would not
    change it (tested). No forecast status. Every sentence a person is told to
    type maps to a published tool and appears once (tested). Consent shows all
    five scope titles with the details in a native `<details>`. Claim table:
    `docs/brand/AUTH-UI-DESIGN.md`.
  - Regressions: `tests_mcp/test_auth_ui.py` (in the CI security gate).
    Screenshots: `scripts/mcp/auth_ui_preview.py --shots` (the real
    `pages.login_page` with the service's headers; no OAuth server or
    database; `--axe` runs axe-core) → `docs/chatgpt-app/review/auth-ui-v5.2/`;
    the real flow: `scripts/mcp/auth_ui_screenshots.py` (needs HTTPS: the CSRF
    cookie is `__Host-`/`Secure` — a self-signed localhost certificate, never
    a relaxed cookie); owner check on staging:
    `docs/chatgpt-app/calendar-owner-test.md`.
