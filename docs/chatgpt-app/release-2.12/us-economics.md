# MITA 2.12.0: US income position and US estimates

Owner briefs:
- 2026-12-18 (§5).
- 2026-12-19 (§2, US launch, en-US only).
- 2026-12-20 (§4: BLS's own income groups, fuel, and freshness).

Code:
- `app/regional/us_reference.py` holds the state position.
- `app/regional/us_spending.py` holds the estimates.

Data:
- `app/regional/data/us_reference_2025.json`.
- `us_spending_2025.json` (version 2025.2, retrieved 2026-12-20).

Each data file is pinned by a content SHA-256. A file that changes is refused, and so is one that goes missing. When that happens MITA keeps its own shares, logs the error and gives the reason `us_data_unavailable` (`test_a_dataset_that_is_not_the_reviewed_one_is_refused`, `test_a_missing_dataset_is_refused_the_same_way`).

The builders are `scripts/mcp/build_us_reference.py` and `scripts/mcp/build_us_spending.py`. They send a generic User-Agent and no personal data.

Every US figure is an **estimate** from national survey data. It is never what this household or people in its state spend. The user's own amounts never change.

## What the user states, and what it is used for

| Fact | Stored | Used for | Never used for |
|---|---|---|---|
| US state (`US-XX`, DC included, no territory) | `mcp_user_profiles.us_state` (0047) | The state's price level (BEA RPP) and its income distribution | Locating the user beyond the state |
| Household gross annual income, an amount or a range (optional) | `household_gross_income_min/_max/_year` (0047) | The state income fifth (position) and BLS's CE income group (estimates) | The budget, which stays on the stated NET income |
| Household size | `mcp_user_profiles.household_size` | The square-root scale | — |

Two things never happen:
- The monthly net income × 12 never places a household (`test_the_net_income_never_places_a_household`).
- Changing country forgets the state and the gross income (`test_another_country_forgets_the_state_and_the_gross_income`).

## Two different groupings, never mixed

| | State position | CE income group |
|---|---|---|
| Says | Where the household stands among its STATE's households | Which BLS survey group the estimates are taken from |
| Source | Census ACS 2025 1-year, B19080 / B19013 | BLS CE 2025, quintiles of income before taxes |
| Limits | The state's upper limits (inclusive) | BLS's lower limits **$32,623 / $60,056 / $99,007 / $160,635**: a limit is the lowest income of its group, so group = 1 + the number of limits at or below the income (USDL-26-1619, Technical Note "Income Quintiles"; the workbook's "Lower limit" row) |
| Sets an amount | No | Yes, for the lines below |

| Gross income | California state fifth | Mississippi state fifth | CE group (both) |
|---|---|---|---|
| $63,000 | — | — | **3** (the Census national stand-in used until 2026-12-20 put it in 2) |
| $78,000 | **2** (limits 40,559 / 80,662 / 128,661 / 208,169) | **4** (23,478 / 45,717 / 74,900 / 120,796) | **3** |

Tests:
- `test_us_spending.py::test_the_ce_group_of_a_gross_income` (every limit and either side of it).
- `test_63000_was_misplaced_by_the_census_stand_in`.
- `test_78000_in_california_and_mississippi`.
- `test_every_group_mean_income_lies_in_its_group`.
- `test_us_income_position.py::test_the_same_gross_income_in_california_and_mississippi`.

When the position is provisional:
- The income is near a state limit (inside its 90 % margin).
- A range spans fifths.
- The income was stated two or more years after the ACS year (`income_year_differs`).

A gross-income range across two CE groups has no group. The all-consumer-unit figures then apply.

## Which lines have a verified estimate

| MITA line | BLS CE item | Source of the 2025 means | Applies |
|---|---|---|---|
| Groceries | FOODHOME, "Food at home" | FRED (`CXUFOODHOMELB0101M`–`0106M`), each page's SHA-256 recorded | Every household with a state |
| Dining out | FOODAWAY, "Food away from home" | FRED, the same | By CE group only (no all-unit figure, as in Europe) |
| Clothing | APPAREL, "Apparel and services" | FRED, the same | Every household with a state |
| Fuel | GASFUEL, "Gasoline and other fuels" | BLS's 2025 workbook, Table 1101 (`cu-income-quintiles-before-taxes-2025.xlsx`, SHA-256 `0840fc77…1796`; its item, units and quintile columns checked) | **Only a fuel line the user confirmed** (they drive); never a car cost for anyone else |
| Every other MITA line | none | none | MITA's generic share, said to be MITA's |

Fuel never uses the retired GASOIL item, and it is never fabricated. GASFUEL is an average over every consumer unit of the group, including those that bought no fuel. It is therefore below what a household that drives spends, and ChatGPT asks what the user really spends.

The 2025 means, in dollars a year per consumer unit:

| Group | Income mean | Persons | Groceries | Dining out | Clothing | Fuel |
|---|---|---|---|---|---|---|
| All units | 110,847 | 2.4 | 6,491 | 4,142 (not used: dining out only by group) | 2,010 | 2,503 |
| 1 | 18,125 | 1.5 | 3,600 | 1,556 | 825 | 1,246 |
| 2 | 46,080 | 2.1 | 5,079 | 2,389 | 1,153 | 1,924 |
| 3 | 78,584 | 2.5 | 6,002 | 3,699 | 1,541 | 2,503 |
| 4 | 126,349 | 2.9 | 7,504 | 4,999 | 2,289 | 3,208 |
| 5 | 286,188 | 3.2 | 10,308 | 8,108 | 4,262 | 3,652 |

The all-unit fuel mean and the group-3 fuel mean are both 2,503 in the official workbook (rows 415–416, checked again on 2026-12-20).

## The estimate

```
monthly = annual mean of the CE group
          × √(household size ÷ the group's persons per consumer unit)
          × the state's RPP for that kind of spending ÷ 100
          ÷ 12, whole dollars
```

The state's RPP is goods for groceries, clothing and fuel, and other services for dining out. It is applied once, and the income is never deflated as well.

| One person, $78,000 gross (group 3) | California (goods 104.619, other 104.445) | Mississippi (goods 95.954, other 98.891) |
|---|---|---|
| Groceries | 6,002 × 0.632456 × 1.04619 ÷ 12 = 330.94 → **331** | 303.53 → **304** |
| Dining out | 3,699 × 0.632456 × 1.04445 ÷ 12 = 203.62 → **204** | 192.79 → **193** |
| Clothing | 1,541 × 0.632456 × 1.04619 ÷ 12 = 84.97 → **85** | 77.93 → **78** |
| Fuel, a confirmed line | 2,503 × 0.632456 × 1.04619 ÷ 12 = 138.01 → **138** | 126.58 → **127** |

Tests in `test_us_spending_amounts.py`:
- California at $45,000 vs $150,000 (groups 2 / 4).
- One person and a family of four.
- A car owner (fuel 138) and someone without a car (no fuel line, no estimate).
- A Fuel line the user set at $200 stays $200.
- With statistics turned off, nothing is set.
- The figures always fit the net income, and the weakest evidence gives way first.

The estimates take the same evidence slot as Europe's household-budget figures (rank 3 in `line_evidence`). The user's stated purchases and own history come first, and MITA's generic share comes last.

## 2025 dollars: a bounded freshness policy

This policy resolves owner item U-1 of 2026-12-19. It is implemented in `us_spending.price_status` and judged as of the plan's month.

| Plan month | Status | What MITA says |
|---|---|---|
| 2026 | current | "BLS 2025 survey" |
| 2027 (BLS publishes the 2026 survey in late 2027; the dataset is then rebuilt) | **provisional** | The same 2025-dollar estimates, flagged `provisional_survey_year_dollars`, with "Provisional: in 2025 dollars, not carried forward to 2027 prices" in the preview |
| 2028 and later, with no newer dataset | refused (`prices_not_carried_forward`) | MITA's own shares, saying why |

MITA holds no US price index, so it never inflates a figure. Nothing switches off at midnight: a January plan previewed in December is already judged as January's. Saved plans never change.

Tests:
- `test_us_spending.py::test_the_freshness_policy`.
- `test_new_year_keeps_the_figures_and_says_they_are_provisional`.
- `test_a_january_plan_previewed_in_december_is_judged_as_january`.
- `test_refused_after_the_provisional_year`.
- `test_a_refreshed_dataset_is_current_for_its_next_year`.
- `test_us_spending_amounts.py::test_the_year_change_keeps_the_estimates_and_says_they_are_provisional` (Dec 31 → Jan 1, the saved December plan unchanged).
- `test_after_the_provisional_year_mita_keeps_its_own_shares`.

## Opt-out and missing data

Each case below gives MITA's own shares, with the reason said:
- Statistics turned off (`regional_comparisons: false`).
- No state (`no_us_state`).
- No gross income: every-consumer-unit figures, and dining out none.
- The dataset is missing or altered (`us_data_unavailable`).

Never a figure from another country, another year's prices or a guess.
