# Economic personalization — audit and the restored model (2.11.0)

> **Update 2026-12-25 (2.14.0, `release-2.14/` §7).** The amounts MITA suggests
> in a preview, their sources and the income position are unchanged. What
> changed is what happens to a dated purchase afterwards (§5.4, "One figure per
> purchase"): it is never suggested above what it was planned at. §10 and §11
> describe components v6 and v7; the calendar of today is `financial-calendar.md`.

Owner brief "Restore the real economic personalization system" (2026-12-01),
branch `feat/chatgpt-auth-ui`, PR #288. No new release version: this is part
of 2.11.0. Sections 1–4 are the audit written **before any code**; sections
5 onwards describe what was built, as built.

## 0. Bottom line of the audit

* MITA has had **three different, unsourced income-tier tables** and never an
  evidence-based one: the backend's US-dollar thresholds (2025-09), the
  Bulgarian PRD's euro thresholds (2026-04, owner design for the Google
  Sheets product) and the Sheets MVP's own thresholds (2026-04). None was
  derived from an income distribution.
* In the active ChatGPT flow the income tier **is** used — it weights MITA's
  own suggested lines (`generate_budget_from_answers` → `get_budget_weights`)
  — but for every country except the US it is computed from US-dollar stub
  numbers that ignore the currency: Bulgaria gets the DEFAULT profile, MIDDLE
  is unreachable, ¥300,000 is "high". `get_behavioral_pattern` is **not**
  used by the ChatGPT flow (only by the legacy `dynamic_threshold_service`).
* Household size, regional statistics and spending history never change an
  amount; the 2.9 references and the history sit beside preview lines.
* Purchase cadence exists only where the user states it (2.7.0 planned
  purchases). The legacy day-distribution engines (`calendar_engine` clusters,
  `dynamic_threshold_service` weekday tables, the website demo's
  day-of-week lists) used **invented** weekday weights and are not reachable
  from ChatGPT; they must not be revived.
* Official data that can carry an evidence-based model **exists and was
  verified live on 2026-12-01**: EU-SILC income-quintile cut-offs per country
  (`ilc_di01`, survey 2025) and the household budget survey's spending
  structure by income quintile (`hbs_str_t223`, `hbs_exp_t133`, wave 2020).
  In Bulgaria food is 32.5 % of spending in the bottom income fifth and
  20.2 % in the top one; restaurants 1.2 % and 6.2 %.
* No official source gives purchase **frequency** by category or by income,
  and none gives **city** figures. Cadence must come from the user's words or
  their own history; otherwise MITA holds the money as a reserve and asks.

## 1. What was examined

Code at `987e404` (= origin): `app/services/core/income_classification_service.py`
(created `7d3af83`, 2025-09-05, unchanged since but for formatting),
`app/config/country_profiles/*.yaml` and `country_profiles_loader.py`,
`app/services/core/engine/budget_logic.py` (`e1c0f38` tier coffee prices,
`92ac95e` Decimal, `45ed231` user lines), `monthly_plan_service.allocations_from_profile`,
`app/mcp/queries/budget_draft.py`, `app/mcp/tools/budget.py` (2.9 evidence
order), `app/regional/*` (2.8/2.9), `spending_schedule.py` (2.7.0),
`calendar_engine.py`, `app/services/core/behavior/behavioral_budget_allocator.py`
and `dynamic_threshold_service.py` (`a6f7a1b`, `6f3646f`, 2026-03),
`app/mcp/queries/calendar.py`, `expense_tracker.rebuild_month_plan` (R2).
Owner designs: `mita-sheet/prd/PRD_BG.md` (`ab606c1`, `f376475`, `3b9fde9`,
`05a35e4`, 2026-04-15/16), `mita-sheet/Code.gs` (`f9256f8`), the website
phone demo (`6130295`, `0381457`, 2026-03-16). Documents:
`regional-capability-audit.md`, `personalization-2.8.md`,
`regional-recommendations.md`, `calendar-guidance-layer.md`.

## 2. Intended, implemented, active, missing

| Capability | 1. Originally intended (owner designs) | 2. Previously implemented (git) | 3. Active in ChatGPT today | 4. Missing | 5. Smallest coherent implementation |
|---|---|---|---|---|---|
| Income classes | 5 classes from **net** monthly income; Bulgaria in euro: < 650 / 650–1,099 / 1,100–1,799 / 1,800–2,999 / ≥ 3,000 (PRD §3.2, "≈ % of workers", no statistical source) | `IncomeTier` + `classify_income`: annual income vs fixed numbers per profile — US 36,000/57,600/86,400/144,000 USD; DEFAULT has none, so a stub (2,000/5,000/10,000) mixes with code defaults; Sheets MVP: 1,500/3,000/5,000 | US: US profile. Every other country: DEFAULT stub, currency ignored; BG €1,000 = DE €1,000 = "lower_middle"; MIDDLE unreachable | currency, country, household and purchasing power; a source | The user's **national income quintile** from EU-SILC (`ilc_di01`), on equivalised income (modified OECD scale), in the user's currency, prices adjusted to the survey's income year; provisional/unclassified when evidence is missing — never US-dollar numbers on another currency |
| Class-specific allocations | % of discretionary money per class (PRD §3.4: groceries 38 % LOW → 15 % HIGH; dining 8 % → 18 %) | `get_budget_weights` per tier (code table and YAML profiles: food 15 % LOW → 8 % HIGH of income); used by `generate_budget_from_answers` | Applied, but with the wrong tier outside the US; the weights have no source | evidence; absolute vs proportional amounts | For lines with a defensible official figure, an **amount by income quintile** from the household budget survey (groceries, clothing, dining out; fuel stays national); every other line keeps MITA's **generic** shares — the same for every class, because no evidence supports a class-specific amount for it (the per-tier table was never derived from data) |
| Regional economics | Sofia vs regions coefficient planned for "v2" (PRD §2.6); rent and utilities typed by the user | US-CA/FL/NY/TX profiles (`cost_of_living_adjustment`, used only for coffee prices) | 2.9 national references **beside** preview lines, never applied | applying them; class-specific figures | The quintile references above become the **default amount** of MITA's unconfirmed lines (the user's own amounts and history come first) |
| City | — | none | none (OpenAI: no raw location fields; no city source) | — | Not collected: no official source measures these spending categories by city; national figures labelled national (§4) |
| Household | groceries × members × 0.85 etc. (PRD §4.6, "v1.1", invented factors) | `household_size` stored (0043) | read by no calculation (2.9: a reference range only) | composition (children), use in amounts | Modified OECD scale with a stated number of children under 14 (`children_under_14`, migration 0046): classification and reference amounts |
| History | — | `recorded_average` (2.8 M4) | beside preview lines only | use | The user's own monthly average on a line (at least two purchase days in each of at least two fully recorded months) is the default amount before statistics |
| Purchase cadence | fixed / spread (weekdays + Saturday for groceries) / clustered (≈ 40 % of days, weekends × 2.5) (PRD §6) | `calendar_engine` (seeded-random weekend clusters); `dynamic_threshold_service` weekday tables ("entertainment" 0.1 Mon … 1.0 Sun), tier tweaks; website demo `dows` | 2.7.0: stated patterns → planned purchases on real dates; legacy layouts untouched; flexible lines on no date | cadence from history; recalculation after spending; reserves for irregular spending | A pure, deterministic scheduler: stated pattern → user's history (at least two purchase days in each of at least two fully recorded months) → none (reserve + a question). No statistical or income-class cadence: no source exists (§3) |
| Spending opportunities | the calendar's per-day plan | stored per-date bookkeeping rows | the "≈ average left per day" layer (2.11.0, an arithmetic average) | per-category, per-date suggestions; caps; recalculation | Read-side suggestions from the approved monthly lines, never stored: remaining ÷ remaining occasions, capped by what is safe to spend, re-derived on every read |
| One engine | — | — | preview and calendar read the same plan rows | the scheduler in both | The preview shows each line's cadence; the calendar's data carries the scheduler's suggestions for the same plan |

## 3. Evidence (verified against Eurostat's live API, 2026-12-01)

| Dataset | What | Coverage | Years | Used for |
|---|---|---|---|---|
| `ilc_di01` (EU-SILC) | top cut-off of each income quintile (`statinfo=TC`, `quant_inc=QU1..QU4`) of equivalised net disposable income, units EUR / national currency / PPS | EU27, EFTA, candidates | survey 2025 (income year 2024), updated 2026-10-23 | classification |
| `prc_hicp_aind` CP00 | HICP all items, annual average | same | to 2025 | the user's income in the survey's income-year money |
| `hbs_str_t223` (HBS) | spending structure by income quintile, per mille, COICOP | 28 countries for CP01/CP03; 25 for CP111 (not PT, RO); no CZ, IT, SE, CH, IS | wave 2020 | category references by class |
| `hbs_exp_t133` (HBS) | mean consumption expenditure per adult equivalent by income quintile (PPS) | as above | 2020 | the quintile's level relative to all households (a ratio — never converted) |
| `hbs_exp_t111`, `prc_hicp_aind` (detail) | already ingested (2.9) | | | the euro level; price updating |

Bulgaria (EU-SILC 2025, euro, a month per adult equivalent): quintile
cut-offs **431.08 / 625.92 / 858.83 / 1,242.83**. Germany: 1,565.75 /
2,124.92 / 2,723.00 / 3,627.08 — the same €1,500 is the top fifth in Bulgaria
and the bottom fifth in Germany.

Bulgaria, household budget survey 2020 carried to 2025 prices (a month per
adult equivalent): groceries **122.79** (bottom fifth) → 144.41 → 164.09 →
168.24 → **181.97** (top fifth); clothing 3.53 → 25.24; restaurants and
cafés 4.85 → 59.75. As a share of income the groceries line falls from about
30 % to under 8 % while its amount rises — the owner's point, measured. For
comparison the PRD's Kaufland/Lidl basket (April 2026) was 105 / 132 / 162 /
195 / 235.

What the data does **not** support, so MITA does not do it:

* **City.** No official source measures these categories by city; Eurostat
  is national. The PRD's Sofia/Varna rents are not statistics. A user may
  still state their own local costs (their own amounts, bills).
* **Frequency.** No source gives purchases per month by category, weekday
  or income. The PRD's 40 % of days and ×2.5 weekends, `calendar_engine`'s
  seeded weekends and `dynamic_threshold_service`'s weekday tables were
  invented and stay retired.
* **Fuel, public transport, entertainment by class.** No quintile breakdown
  of fuel or public transport exists for Bulgaria; "recreational and
  cultural services" includes games of chance. Fuel keeps the national 2.9
  reference (car-owning households); the others keep MITA's own shares.
* **Medical.** Depends on age and health more than income (2.9 reason kept).

Limits that remain, stated wherever the figures appear:

* **Two surveys, two definitions.** MITA places the household by EU-SILC
  (20 % of *persons*, equivalised disposable income) and reads the household
  budget survey's fifths (20 % of *households*, income including non-monetary
  components such as imputed rent — the 2020 transmission's HH099). Eurostat's
  HBS 2015 quality report warns HBS income is not as accurate as EU-SILC's and
  its distribution is narrower (for Bulgaria it reports S80/S20 4.0 for HBS
  against 7.1 for EU-SILC — as read by the independent review, not re-checked
  here). The mapping is approximate.
* **Incomes two years old.** The latest distribution measures incomes of 2024;
  prices are adjusted only to 2025. In Bulgaria the cut-offs rose 14.8 %
  (median) between the incomes of 2023 and 2024 against 2.6 % prices;
  Croatia 22.8 % against 4.0 %, Portugal 14.2 % against 2.7 %, Germany 4.2 %
  against 2.5 % (the recorded responses). A position is therefore *provisional* whenever its
  incomes are two or more years old, with both figures shown.
* **The 2020 survey year** had pandemic restrictions (restaurants, transport
  services, recreation), and carrying it to today's prices assumes 2020
  quantities.
* **Older waves relabelled.** Cyprus', France's and Malta's "2020" figures are
  their 2015 data converted to 2020 prices (Eurostat metadata annex
  hbs_esms_an_9; identical cells in both years): MITA ages them as 2015, so
  its eight-year rule refuses them.
* Catering services (CP111) by fifth in the 2020 wave: 26 countries — 22 EU
  members (not Czechia, Italy, Portugal, Romania or Sweden; Cyprus', France's
  and Malta's are the relabelled 2015 data MITA refuses) and Montenegro,
  Norway, Serbia, Türkiye (live API, 2026-12-02). Elsewhere dining out keeps
  the generic share.
* **Fuel by fifth** exists only inside CP072 (operation of a vehicle: fuel,
  maintenance, parking; Bulgaria 7 / 22 / 42 / 59 / 77 ‰ by fifth, fuel 40 of
  its 52 ‰ nationally). MITA does not split it by the national fuel share —
  an assumption — and keeps the national figure for households that buy fuel,
  applied only when the user said they do.
* **Degree of urbanisation** (`hbs_str_t226`: Bulgaria food 21.4 % in cities,
  27.4 % in towns, 31.2 % in rural areas) is the finest official geography;
  MITA does not ask where in the country a user lives, so it is unused (§9).

## 4. Decisions, including where the brief is challenged

* **Evidence over the earlier designs.** The PRD's euro thresholds measure
  workers' wages; the EU-SILC distribution covers everyone in the country
  (pensioners and children included), which is what "position relative to
  the country" means. With the same data the household budget survey gives
  the spending structure of exactly those quintiles. The PRD figures are kept
  as history, not used.
* **An income class changes amounts, not dates.** Nothing measures how often
  people of a class buy something, so class never invents a purchase day.
  The brief's own hierarchy allows this ("income-class-specific provisional
  defaults, only where evidence supports them").
* **No city is asked for or stored.** OpenAI's plugin guidelines forbid raw
  location fields, and no figure would use it (2.8 decision, re-confirmed).
* **The 2.9 "never applied" rule is lifted for MITA's own unconfirmed lines
  only** — by this brief. The user's own amounts, bills, savings, "does not
  apply" and the user's "that is everything" (2.8 personalized plans) are
  decided before any evidence and never touched by it. Evidence sets a MITA
  line up or down from its old generic share (groceries for a Bulgarian
  family of four on €1,800: 140.40 → 345.00), so what stays unallocated
  changes with it; the engine never scales a line up to fill the money left,
  and a statistic never replaces the user's own amount, stated purchases or
  repeated history.
* **The user's statement outranks their history** for a line's amount (a
  stated purchase pattern with its usual amount), matching the brief's
  hierarchy; 2.9 listed history first, which did not matter while nothing
  was applied.
* **A class changes only evidence-backed amounts.** MITA's per-tier share
  table ("high": entertainment 10 % of income) has no source. Lines without
  official figures therefore keep the generic shares (the same for every
  class), and only the survey-backed lines differ by class — the US included:
  MITA's US thresholds give a provisional class label, its shares are the
  generic ones. The generic shares are no better founded: for a Bulgarian
  single adult on €2,500 they give €262.50 of public transport and €150 of
  entertainment, against official averages for that fifth of €7.77 for ALL
  transport services and €59.05 for ALL recreation and culture (per adult
  equivalent, 2020 survey at 2025 prices). Capping them at those bounds, or
  leaving them unfunded and asking, is an owner decision (§9).
* **Dining out reverses a 2.9 decision, said so.** 2.9 refused a national
  dining-out reference because an average mixes people who never eat out
  with those who do. 2.11 uses the income fifth's average (CP111) as the
  DEFAULT of a line nobody has set, because the brief asks for
  class-differentiated defaults where evidence exists; the line's detail says
  the average includes households that spend nothing on it (70 % of Bulgarian
  households had any catering spending in 2020, 76 % any clothing —
  `hbs_exp_t123b`, read 2026-12-02) and to ask the user.
* **The stated income is the household's.** EU-SILC counts every member's
  income, benefits and extra monthly salaries (13th, 14th) over the year. For
  a household of more than one, the preview and the skill ask whether anyone
  else earns; without it the class reads too low.
* **No country evidence → no class.** Countries without EU-SILC data (and the
  user who turns regional statistics off — the US label included) are "not
  classified" and get MITA's generic shares — the set the old stub gave almost
  every income — never a class computed from US-dollar numbers. A US user
  with statistics on gets MITA's US class as a provisional label only (its
  thresholds were never verified against current Census data).
* **The mobile app is unchanged.** The engine stays one function; only the
  ChatGPT draft passes the new evidence. Wiring the app is a follow-up for
  the owner (the app is legacy, 2026-11-04 brief).
* **Calendar UI after the model.** The scheduler's data reached the
  calendar tools first; once the model passed three independent reviews,
  component v6 draws the suggestions (§10).

## 5. The model as built

```
stated income, currency, household (size, children under 14), country
        │
        ▼
income position ── EU-SILC ilc_di01 + HICP CP00 ──▶ national income fifth (tier)
        │                                           or MITA's US label (provisional; generic shares)
        │                                           or not classified
        ▼
reviewed budget (preview_monthly_budget, one engine: generate_budget_from_answers)
   user's lines (F-11), bills, savings, "does not apply", "that is everything": untouched
   each remaining MITA line, first wins:
     1 purchases the user described × usual amount   (planned_pattern, rank 1)
     2 the user's own history, ≥ 2 purchase days in each of ≥ 2 fully
       recorded months                                (history, rank 2)
     3 official figures: their income fifth, else the country's households
                                                     (regional_statistics, rank 3)
     4 MITA's generic share (the same for every class) (mita_default)
   too little money left → the weakest gives way first (4, then 3, 2, 1)
        │  user approves → save_monthly_budget (digest = what was previewed)
        ▼
spending rhythm (spending_rhythm, pure) on the SAME approved lines
   cadence, first wins: stated days / stated frequency (proposed dates)
                        → the user's own habit (≥ 2 purchase days in each
                          of ≥ 2 fully recorded months)
                        → none: held, with a question
   suggestions from today = remaining ÷ occasions ahead (to the cent),
   capped by what is safe to spend (bills and savings first)
        ▼
get_calendar_month.suggestions (data) → component v6: a mark on a date, a list in its detail
```

### 5.1 Income position (`app/regional/income_position.py`, pure)

* **Basis.** EU-SILC `ilc_di01`, `statinfo=TC`, `QU1..QU4` — the top
  cut-off of the first four fifths of the national distribution of
  equivalised net disposable income, a year, in euro and in the national
  currency. The latest survey year with all four (2025, incomes of 2024).
* **The household.** Monthly net income ÷ adult equivalents on the modified
  OECD scale (1 first adult, 0.5 each other person aged 14+, 0.3 each child
  under 14). `children_under_14` is stated (migration 0046); unknown with a
  household of more than one → the others counted as aged 14+ (the larger
  scale, never a higher class than the real one) and *provisional*;
  household size unknown → one adult, *provisional*.
* **Prices.** The income is taken back to the survey's income year with the
  national HICP all items (annual averages, latest complete year ÷ income
  year: BG 142.50 ÷ 137.63 = 1.035385).
* **The fifth.** Against the cut-offs ÷ 12; a value equal to a cut-off is in
  that fifth. The rule is deterministic to the cent (€446.33 in Bulgaria is
  the bottom fifth, €446.34 the second — tested), which is not precision:
  with incomes two years old, a household near a cut-off can belong one
  fifth lower (*provisional*, `incomes_older`).
* **Not classified** — no income, no confirmed country, statistics off, no
  currency, a country outside Eurostat's licence (US, JP…), a currency that
  is not the country's (BGN in Bulgaria in 2026, EUR in Romania), no
  distribution, low reliability. The engine then uses the generic shares and
  the preview says MITA has no class.
* **MITA's US profile.** For a region with its own thresholds in the user's
  confirmed currency (US, US-CA/FL/NY/TX with USD) and statistics on: its
  class as a *provisional* label; the lines use the generic shares.
* *Provisional* also when the distribution measures incomes two or more years
  old (``incomes_older``, with ``distribution_growth`` and ``price_growth``),
  when the latest price index is stale (``prices_old``) or when the
  distribution is more than three years old.

### 5.2 Official figures by income fifth (`app/regional/reference.py`)

`class_references`: for the household's fifth *q* in the survey year *Y*:

    every household's spending per adult equivalent (hbs_exp_t111, EUR or NAC)
  × fifth q's spending ÷ every household's, same table (hbs_exp_t133, PPS ratio)
  × fifth q's share of the category (hbs_str_t223, per mille)
  × prices: HICP of the category, latest year ÷ Y (prc_hicp_aind)
  ÷ 12 × the household's adult equivalents → whole units

The PPS figures are only a ratio inside one table — never money, never
converted. Categories: food (CP01 → groceries), clothing (CP03), catering
(CP111 → dining out). Same refusals as 2.9 (survey older than 8 years,
missing share, low reliability, price factor outside 0.5–2.0) plus
`quintile_missing`. Without a figure for the fifth, the country's
all-household figure (2.9) applies; fuel always uses it (households that buy
fuel; no breakdown by fifth exists). Bulgaria, a month per adult equivalent:
groceries 122.79 / 144.41 / 164.09 / 168.24 / 181.97, clothing 3.53 →
25.24, catering 4.85 → 59.75.

### 5.3 The reviewed budget (`queries/personalization.py`, `budget_draft`)

* Evidence is read inside the preview's transaction and again inside the
  save's (under the ledger lock): the same rows give the same amounts, so
  the digest re-check holds; new statistics or a new complete month between
  preview and save refuse the save as changed inputs (re-preview).
* `generate_budget_from_answers` gains an `evidence=` keyword (`income_tier`,
  `line_amounts`, `line_ranks`); without it it behaves exactly as before (the
  app's onboarding passes none and is unchanged). The ChatGPT draft always
  passes `income_tier = None` (the generic shares): a class reaches amounts
  only through `line_amounts`.
* `get_budget_weights` reads a profile's per-class shares only from the
  region's own file: DEFAULT.yaml's lone "middle" class (hobbies 8.8 % of
  income) was unreachable before and is never used now.
* The preview adds `income_position`, and on every line `amount_basis`
  (basis, requested, `scaled_to_fit`, months, detail, the statistic used) and
  `cadence` (rhythm, source, occasions a month, weekdays, the question). The
  2.9 `recommendation` now names the applied basis.

### 5.4 Spending rhythm and suggestions (`app/services/core/engine/spending_rhythm.py`)

* **Rhythm** of MITA's lines (the brief §5): routine (groceries, coffee,
  public transport, fuel), occasional (eating out, entertainment, hobbies,
  clothing), reserve (out-of-pocket medical, medical insurance, flights). A
  user's line takes the rhythm of the one MITA line it replaces, else
  `unknown`. A rhythm never sets a date: it decides the wording and the
  question.
* **Cadence**, first wins: the purchase dates of a planned line (`stated`,
  or `proposed` for a frequency without a day); the user's history — at least
  two purchase days on the line in EVERY complete month read, at least two
  months, among the three before the planned month, counting only months
  recorded from their first day (a month begun part-way reads low; one entry
  a month is as likely a partial record as a habit). The preview's own window, so a line
  never shows two different averages; a plan for next month made in December
  reads October and November: occasions a
  month = purchase days ÷ months (half up), shared between weekdays in
  proportion to the user's purchase days on each (largest remainder), each
  weekday's spread over its dates; else `none`.
* **Suggestions**: what is left of the line (planned − spent, never below 0)
  split exactly over the occasions still ahead (today's only when nothing was
  spent on the line today); for the purchases of a planned line, never more
  than each was planned at, less what was paid of it — the rest is held
  (`not_used`, since 2.14.0). No occasion ahead → held (`no_occasion_left`); no
  cadence → held (`no_cadence`, with a question; `reserve` for reserves).
  Across lines never more than `left_to_spend` (the forecast's: remaining −
  savings − bills held): each line keeps its share of it to the cent,
  `withheld` says what was left out (money on no date gives way before a
  purchase does). Per line, to the cent: suggested + held + withheld =
  remaining, and suggested + held = the budget's `available`.
* Never stored, never an expense, a confirmed purchase or a date's amount;
  re-derived on every read, so a recorded expense re-paces the rest at once.
* **Choices the scheduler makes, stated:** occasions a month = purchase days ÷
  months, half up, at least 1; a weekday's share by largest remainder (ties:
  the busier weekday, then Monday first); dates centred within a weekday's
  dates of the month; only weekdays, never days of the month or paydays;
  equal amounts per occasion (to the cent); "proposed" dates are MITA's even
  spacing of a frequency the user stated.
* **No double counting, one figure per purchase.** For a planned line the
  suggestions fall on its confirmed purchase dates and follow the plan as it
  is stored now — the line settles itself (R2: an overspend on one purchase
  comes out of the next): 70 on the first of four Saturdays of 50 leaves
  30, 50 and 50. What a past date did not use stays the budget's, on no date
  (`held_not_used`). Until 2.13.2 it was spread over the dates ahead, and a
  coffee planned at 1.50 was suggested at 2.14 after a few days without one.
  The rendered calendar caught the first version: 30.00 in a date's cell
  beside an even 43.34 suggestion for the same purchase. `purchases` keeps
  the reviewed amount (50.00), which the date's detail names ("€50.00
  planned, re-paced to what is left"); `suggestions.total` is never added to
  what is scheduled.

### 5.5 Persona results (real statistics, fictional people, 1 December 2026)

| Persona | Class | Groceries | Dining out | Clothing | Fuel | MITA's generic lines | Unallocated |
|---|---|---|---|---|---|---|---|
| Bulgaria €400, single | low (bottom fifth) | 123.00 (30.75 %) | 5.00 | 4.00 | 18.00 | 10.5 % / 6 % / … of income | 143.20 |
| Bulgaria €800, single | middle | 164.00 (20.50 %) | 20.00 | 11.00 | 36.00 | same shares | 355.40 |
| Bulgaria €2,500, single | high (top fifth) | 182.00 (7.28 %) | 60.00 | 25.00 | 112.50 | same shares | 1,453.00 |
| Bulgaria €2,000, 2 adults + 2 children | upper_middle (2.1 adult eq.) | 353.00 | 64.00 | 36.00 | 90.00 | same shares | 923.00 |
| the same, children not stated | middle, provisional (2.5) | 410.00 | 51.00 | 29.00 | 90.00 | same shares | 886.00 |
| Bulgaria €1,500 / Germany €1,500 | high / low | 182.00 / 228.00 | 60.00 / 53.00 | 25.00 / 48.00 | 67.50 each; with a car 42.00 / 117.00 | | 765.00 / 703.00 |

Fuel is MITA's generic share (0.15 × 0.3 of the income) until the user says
they buy fuel: the official figure is for households that buy it.
| Japan ¥300,000 | not classified (was "high") | 23,400 (7.8 %) | generic | | | | |
| US $1,000 | low, provisional label (MITA's US profile) | 78.00 (generic; 2.9: 90.00) | | | | | |

Every Bulgarian position above is *provisional*: the distribution measures
incomes of 2024 (its cut-offs rose 14.8 % in their latest year against 2.6 %
prices).

Cadence (same €800 in Bulgaria): a user whose records begin on 1 September
and who ate out every Friday for three months gets four suggestions of 16.25
on December's Fridays (their 65.00 a month; with records beginning on the
first Friday, 4 September, September is not a complete record and October
and November are read); a user who says "every Tuesday" gets 4.00 on each of December's five
Tuesdays (the middle fifth's 20.00). €200 of fuel with nothing said or
recorded is never 31 × €6.45: it is held, and MITA asks how often. Groceries
"every Saturday, about €50" are 4 × 50.00; after €70 on the 5th, the 130.00
left is 30.00 + 50.00 + 50.00 on the Saturdays ahead — the plan's own
settlement (the 20.00 over comes out of the next Saturday), which the
suggestions follow; after €40 instead, the 160.00 left is 53.34 + 53.33 +
53.33.

## 6. Independent review (2026-12-02) and what it changed

A read-only review of the financial invariants (scripts on the recorded data:
48,594 random engine runs, 40,000 random scheduler months, 269,892
classification calls) found no way for evidence to change a user's own
line, a bill, savings or a "does not apply" line, nor for a suggestion to
fall outside its month, before today or above what is safe to spend. It
found these, all fixed with tests (`test_economic_personalization.py` §6,
`test_readiness.py`):

| # | Finding | Fix |
|---|---|---|
| 1 | `/health` did not require 0046's column: code deployed before 0046 would report ready while every tool failed (the profile row is loaded on every call) | `REQUIRED_COLUMNS` has `mcp_user_profiles.children_under_14`; tested |
| 2 | MITA's lines could exceed the money left by 0.01–0.02 (lines rounded after the fit test; pre-existing on the app's path too) | lines rounded first; every scale-down shares cents exactly (largest remainder), with or without evidence — 3,000 seeded months tested |
| 3 | The cap counted suggestions but not held money | the cap shares what is safe to spend between suggested and held money |
| 4 | A MITA line cut to nothing vanished; `scaled_to_fit` was never true for generic lines; a car-owners' fuel figure outranked other lines for someone who may have no car | `unfunded_lines` + a warning; `amount_basis.requested` for every MITA line; the fuel figure only for a confirmed fuel line |
| 5 | In a tight month `not_included` and `freed_money` dropped lines the kept run could not fund | listed whenever MITA asked money for them (freeing 0.00) |
| 6 | History mixed currencies | only expenses in the user's currency count |
| 7 | This document said evidence leaves unallocated money untouched | corrected (§4) |
| 8 | The app's routes pass a client's payload as `answers`, where the engine read the new keys | evidence is a keyword of its own, validated (finite, > 0, ranks 1–3) |
| notes | zero-cent suggestions; a saved bill's category history budgeted twice; row order; history read for an ended month; two concurrent profile updates combining into a CHECK error | no zero shares; no history amount for a saved bill's category; ordered reads; skipped; the profile row is locked |

A second, read-only review of the economic assumptions (Eurostat metadata
and the live API) confirmed the EU-SILC definitions, the N−1 income year,
the PPS ratio, every Bulgarian figure above and the audit's history claims,
and found these, fixed:

| # | Finding | Fix |
|---|---|---|
| 1 | Without a class, lines set by national figures were described as "MITA's own shares, not regional statistics" | the texts say which lines official figures set (`NATIONAL_FIGURES_NOTE`, `position_words`); tested |
| 2 | Prices alone leave a large upward bias (Bulgaria's cut-offs +14.8 % a year against +2.6 % prices), yet the class read "classified" | *provisional* with `incomes_older`, `distribution_growth`, `price_growth` |
| 3 | EU-SILC and HBS fifths were called comparable | the differences are stated (§3, `CLASS_LIMITATION`) |
| 4 | Cyprus', France's and Malta's "2020" wave is 2015 data | aged as 2015 (`catalog.HBS_WAVE_COLLECTED`): refused |
| 5 | The generic shares exceed official upper bounds many times; the §4 example blamed the wrong table | §4 corrected; an owner decision (§9) |
| 6 | The US kept per-class shares with no evidence | generic shares; the US class is a provisional label |
| 7 | The classified income is the budget's, not necessarily the household's | said in the preview, the skill and the limitation |
| 8 | Texts still said statistics are never a budget input | reworded where a statistic sets a default |
| 9 | Dining out reversed 2.9 silently; participation unstated | justified (§4); the detail says the average includes non-buyers |
| 10 | A month begun part-way counted as complete; too little to go on (two €5 grocery entries in two months set a €5.00 line above the €164 statistic; €3.33 over three) | only months recorded from their first day; a habit needs at least two purchase days in every month read (`MIN_DAYS_A_MONTH`) |
| notes | price index discontinued (prc_hicp_aind ends with 2025) with no staleness check; Ireland wording; Pew citation; CP111 count; urbanisation data; stale rules in other documents; "mostly" weekday wording; the US label ignoring the switch | `prices_old`; corrected; removed; 26; §3, §9; updated; "spread over the week" when no two weekdays hold most purchases; respects the switch |

Changes for people MITA does not classify (no country, statistics off, a
non-Eurostat country, a currency that is not the country's): every income
now gets the generic shares; before, the US-dollar stub put incomes under
166.67 a month in "low" and over 4,800 in "upper middle"/"high". Between
those incomes the shares did not change, but MITA's lines are now shared to
the cent when they do not fit, so in a tight month a preview issued before
this change can be refused as changed (the user previews again; a
verification run found it in 1,763 of 3,151 random tight months). GB keeps
its own lower-middle shares at every income. The US: the default shares
instead of the US profile's per-class ones (a US "low" income's groceries
90.00 → 78.00); a US state with its own profile file keeps that file's
lower-middle table (US-CA: 84.00). Everyone: a habit (at least two purchase
days in each of at least two fully recorded months), or stated purchases
with their usual amount, now set MITA's line amounts.

A third, read-only review verified the fixes above on `4452e26` (verdict:
pass with notes; an engine fuzz of 28,587 runs and a scheduler fuzz of
40,000 months found no money invariant broken) and found, fixed since:

| # | Finding | Fix |
|---|---|---|
| F1 | Lines set by the user's history or stated purchases were called "generic shares"; without a class the household's scale (national figures × 2.5 for four people) was used but never said or asked about | `OTHER_LINES` in every such sentence; the household sentence and the children question whenever a statistic set a line |
| F2 | `recorded_average` counted other currencies and linked bill payments, the history amount did not ("recorded 316.67 vs 216.67 planned") | both read the same expenses: the user's currency, no linked payment (`LineHistory.categories`; the overall average keeps every expense in the user's currency) |
| F3 | `freed_money`, `not_included.would_suggest` and `not_included_money` came from runs without evidence (clothing "freed" 38.40, MITA would give 11.00) | evidence for every MITA line the user's own lines do not replace; the draft run removes the others before the fit, so its amounts and digest are unchanged |
| F4 | The US label without a confirmed country (the app's registration stores "US") | the region must belong to the country the user confirmed |
| F5 | Texts made untrue: "History only adds warnings" (CLAUDE.md), "the monthly total stays" (skill), "They never change the user's budget" (`get_regional_context`), "generic shares like everyone's" for US states | corrected |
| notes | `get_regional_context` showed Cyprus', France's and Malta's "2020" shares as current; `HISTORY_MONTHS` defined twice | their stale flag counts the collected year (`catalog.collected_start`); one constant |

## 7. Tests

`tests_mcp/test_economic_personalization.py` (57 tests, 65 cases): the classification
and the references by hand on the recorded real responses; the scheduler
(the same envelope with two habits, fuel never daily, reserves never dated,
history only when it repeats, the cap to the cent, every cent in 28-, 29-,
30- and 31-day months, a month ahead, an ended month); the personas through
the tools (preview, save, calendar) including the user's amount winning, a
stated purchase setting the line, history setting it, the weakest evidence
giving way first with bills and savings intact, suggestions re-paced after a
real expense with the expense unchanged, nothing stored or recorded by
reading, suggestions matching the approved budget, the component payload
unchanged, and the month boundary; and each review finding: the engine
ignoring client keys, exact cents over 3,000 seeded months, the cap with held
money, the wording without a class, incomes two years old, a stale price
index, relabelled survey waves, the US label, fully recorded months and
habits, the non-buyers caveat, the weekday wording; and the third review's:
lines set by history never called generic shares, the household scale said
and asked without a class, `recorded_average` equal to the history amount,
comparisons with the evidence the line would get, no US label without a
confirmed country, relabelled waves stale. The tests that fail on the equal-division
implementation: every class assertion (the old engine gave €400 and €2,500
the same 7.8 % groceries share), the household amounts (household size was
read by nothing), and every suggestion (there were none).

Changed deliberately (the 2.9 rule "never applied" is lifted by the brief):
`test_regional_recommendations.py` A, D, E, the stated-pattern and
household-of-four tests; `test_budget_plan.py::test_recorded_history_sets_mitas_line_and_warns`.

## 8. Limits, stated wherever the figures appear

* **Income growth since the survey's income year** is not counted (prices
  are): a household can read one fifth higher than a current distribution
  would place it.
* **Different surveys**: EU-SILC 2025 classifies, the household budget
  survey 2020 gives spending; both rank households by income per adult
  equivalent within the country, not by the same cut-offs.
* **Participation**: a fifth's average includes households that spend
  nothing on the category (eating out especially).
* **F-2 (fixed 2026-12-09)**: fuel recorded as `gas` now counts on the Fuel
  line — MITA's `transport gas` or the user's own line replacing it — in the
  ledger and every read (`app/services/expense_lines.py`; backend-findings
  F-2). €70 of fuel on a €200 line leaves 130.00, re-paced 30.00 / 50.00 /
  50.00 on the Saturdays ahead. A legacy month keeps its per-date rule.
* **MITA's generic shares** on lines without evidence are still MITA's own
  numbers (public transport 10.5 % of income at every income) and exceed the
  official averages for whole categories many times over (§4).
* **The price index ends with 2025** (`prc_hicp_aind`, replaced by
  `prc_hicp_ainr`): from mid-2027 every statistic-based amount is refused as
  stale and the income position is provisional (`prices_old`) until the new
  series is ingested (§9).
* The averages of 2.11 (`left_per_day`, `flexible_per_day`) are unchanged
  and still include reserve lines; since component v7 (owner brief
  2026-12-09) the "≈" layer is off unless the user turns it on (§11).
* A history cadence can ask for more occasions than a month has of that
  weekday (five Mondays a month in the records, four in December): the
  money is split over the dates the month has.
* A saved bill's category gives no history amount (its payments may be in
  it), so the line keeps its statistic or generic share.
* History needs at least two purchase days in each of at least two months
  recorded from their first day: a user who records one large shop a month,
  or who began recording mid-month, waits a month longer before history sets
  an amount (the statistic or generic share applies meanwhile, said so).
  MITA cannot tell a partial record from a real habit; the minimum is a
  stated choice, not evidence.

## 9. Open for the owner

Decided by the owner's final release sprint brief (2026-12-09), done in
component v7 (§11): the "≈" average is OFF by default (an optional reference,
never a date's default view), and the method texts are folded behind "How is
this worked out?".

New from the 2026-12-02 reviews:

* **Uprating the income cut-offs** by their own recent growth (a forecast) to
  remove the two-year lag, instead of only labelling the position
  provisional.
* **Generic lines**: cap at the official category averages (all transport
  services, all recreation — participation-diluted), leave them unfunded and
  ask, or keep the generic shares.
* **"City, town or rural"**: one coarse question (not a location field) would
  let MITA use the survey's spending by degree of urbanisation.
* **`prc_hicp_ainr`** ingestion (the successor price index) before mid-2027.
* **"ChatGPT mirrors the app"** (2026-10-25) against ChatGPT-only amounts:
  this change follows the 2026-11-04 brief (the app is legacy); the owner to
  confirm, or to ask for the app's onboarding to pass the same evidence.

From the first version of this document:

1. **Staging**: migration 0046 and an ingestion run of `ilc_di01`,
   `hbs_str_t223`, `hbs_exp_t133` and the two new HICP codes need the usual
   authorised database step; until then Bulgaria on staging is not
   classified (the 2.9 national figures still apply to groceries, clothing
   and fuel).
2. **Calendar UI** (the brief's §10): drawing the suggestions with
   progressive disclosure, a date's category-by-category detail, and keeping
   reserves out of the "≈" average — after the review of this model.
3. **MITA's generic shares** for lines without evidence: keep them, or leave
   such lines out of a preliminary plan and ask (as a personalized plan does).
4. **A "reserve" pattern** the user can state ("keep car maintenance aside"):
   needs a new spending-pattern kind (a migration).
5. **The app's onboarding** still classifies with the old thresholds (it
   passes no evidence); wiring it is app-wide.
6. **US income distribution** (Census CPS ASEC, public domain) to replace
   MITA's unverified US thresholds.

## 10. The calendar: component v6

Owner brief §10 ("after the model passes independent review and
deterministic tests, connect it to the calendar with progressive
disclosure, readable day details and proper mobile interactions"),
`ui://mita/financial-calendar-v6.html`, month payload version 3:

* **The same figures as the model.** The payload carries exactly
  `get_calendar_month.suggestions` (tested equal); the component formats
  them and computes none.
* **A mark, never an amount.** A date with a suggestion gets a dot beside
  its number (inline and fullscreen) and "MITA suggests Groceries €24.08
  (suggestions, not purchases or limits)" in its label for screen readers.
  The date's amount stays activity only — recorded and scheduled — and the
  exported image is unchanged. Under a category filter only that budget's
  dates are marked.
* **Day details, line by line.** Picking today or a date ahead opens
  "Suggested for this date": each budget with its amount to the cent and
  why (the days the user named, MITA's proposed dates for a stated
  frequency, or their own records — "about 9 times a month"). On a planned
  purchase's date whose amount moved, the row names the reviewed amount
  ("€50.00 planned, re-paced to what is left"). A date without one says so.
* **Progressive disclosure.** The budgets MITA gives no date are folded —
  "No date yet: 7 budgets, €260.60" — and open to each budget's held amount
  and the question that would date it ("How often do you usually spend on
  fuel (every Saturday, twice a week…), and on which days?"). The inline
  card adds one line: the next two suggestions.
* **Mobile.** Tapping a date scrolls its detail into view with the
  suggestions first; the dot keeps its place at 320 px; no nested scrolling
  (OpenAI's inline-card rules).
* **The model sees the selection.** The widget's context for ChatGPT names
  the selected date's suggestions.
* Tests: `tests_mcp/test_calendar_rendering.py` —
  `test_the_calendar_draws_mitas_suggestions_as_marks_and_lists` (Chromium
  and WebKit, 1280 / 390 / 320 px, light and dark, axe-core WCAG 2.2 AA;
  every suggestion drawn with every cent on its date and nowhere else, the
  filter, the folded list with its questions, nothing in the image) and
  `test_a_re_paced_purchase_says_so_and_is_never_added` (one figure per
  purchase after an overspend). Screenshots:
  `docs/chatgpt-app/review/calendar-v6/`.

### 10.1 How the owner can check it in ChatGPT (after an authorised deploy)

A stated pattern gives suggestions at once — no history needed (a fictional
account, Europe/Sofia, EUR):

1. "I earn €1,500 a month and want to save €200." then "I buy groceries
   every Saturday, about €50, and eat out on Fridays, about €20." Save the
   budget MITA previews.
2. "Show me when I could buy groceries this month." — the calendar opens
   with a dot on every Saturday and Friday from today; nothing else marked.
3. Pick a Saturday: "Suggested for this date — Groceries €50.00, on the
   days you named". Pick a Monday: "No suggestion for this date". Open "No
   date yet": each other budget with the question MITA would ask.
4. "I spent €70 on groceries today" (on a Saturday), then open the next
   Saturday: €30.00 in its cell and in its suggestion, "€50.00 planned,
   re-paced to what is left" — one figure, never two added together.
5. "When could I buy groceries this week, and how much?" — ChatGPT answers
   from the same suggestions, without inventing other days.

## 11. The final release sprint: component v7 (owner brief 2026-12-09)

`ui://mita/financial-calendar-v7.html`, the same month payload (version 3):

* **First screen, in the owner's order**: the money available this month
  (`summary.left_to_spend`: after savings and bills not paid yet), then
  "Today" — today's suggestions by category with why, else "Nothing
  suggested for today", the next suggested days, and the budgets with no
  date yet ("tell MITA how often you spend on them") — then the bills coming
  up, then the calendar.
* **The daily average is off by default** (cells, summary, detail, filter
  banner, categories, image): an optional reference behind the "Daily
  average" switch, kept as the user's choice. With it on, everything of
  2.11 is as before (tested).
* **Every date can be picked.** In the inline card a tap shows the day at
  once under the grid (its suggestions, spending, planned purchases and
  bills — one figure per purchase) with "Open this day"; fullscreen opens on
  it and, on a phone, scrolls its detail into view; on a wide screen the
  detail is beside the grid. The day's detail adds "Left in your budgets this
  month" (every everyday budget's remaining, MITA's figures).
* **The method is folded**: the calculation and the method text are under
  "How is this worked out?"; the long notes under the grid appear only with
  the daily average on.
* **ChatGPT reads the same**: the calendar's text leads with the money
  available, today's suggestions, the next ones and the budgets with no
  date, and says never to divide a budget by days; the save names the lines
  with no purchase days and tells ChatGPT to ask (at most four, one message);
  the skill gives the first-contact examples and the questions.
* Tests: `tests_mcp/test_spending_opportunities.py` (the owner's examples:
  fuel weekly 4 × 50.00, twice a month 2 × 100.00 proposed, unknown → held
  with a question; entertainment twice a month on Saturdays 2 × 60.00;
  clothes once 100.00; groceries four times 4 × 80.00; each fails if 200 ÷ 31
  = 6.45 and the like come back), `tests_mcp/test_calendar_rendering.py::
  test_every_date_can_be_picked_and_shows_its_day_at_once` (Chromium and
  WebKit at 320 / 390 / 430 / 1280 px, axe) and the 2.11 rendered tests with
  the average explicitly off by default, then on.
