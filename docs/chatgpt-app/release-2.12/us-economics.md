# MITA 2.12.0 — US income position and US amounts

Owner briefs 2026-12-18 (§5) and 2026-12-19 (§2, US launch, en-US only).
Code: `app/regional/us_reference.py` (position), `app/regional/us_spending.py`
(amounts); data `app/regional/data/us_reference_2025.json` and
`us_spending_2025.json`, each pinned by a content SHA-256 and refused when it
changes (`test_a_changed_dataset_is_refused`,
`test_the_dataset_is_the_reviewed_one`). Builders:
`scripts/mcp/build_us_reference.py`, `scripts/mcp/build_us_spending.py`
(generic User-Agent, no personal data sent).

## What the user states, and what it is used for

| Fact | Stored | Used for | Never used for |
|---|---|---|---|
| US state (`US-XX`, DC included, no territory) | `mcp_user_profiles.us_state` (0047) | the state's price level (BEA RPP) and its income distribution | locating the user beyond the state |
| Household gross annual income, an amount or a range (optional) | `household_gross_income_min/_max/_year` (0047) | the income fifth (position) and the national CE group (amounts) | the budget, which stays on the stated NET income |
| Household size | `mcp_user_profiles.household_size` | the square-root scale | — |

Never: the monthly net income × 12 places a household
(`test_the_net_income_never_places_a_household`); another country forgets the
state and the gross income (`test_another_country_forgets_the_state_and_the_gross_income`).

## Income position (Census ACS 2025 1-year, B19080 / B19013)

The household's fifth among its STATE's households, from the stated gross
income. Near a cut-off (inside its 90 % margin of error) it is provisional;
a range gives a range of fifths.

| Gross income | California limits | Position | Mississippi limits | Position |
|---|---|---|---|---|
| $78,000 | 40,559 / **80,662** / 128,661 / 208,169 | 2nd fifth | 23,478 / 45,717 / **74,900** / 120,796 | 4th fifth |

`test_us_income_position.py::test_the_same_gross_income_in_california_and_mississippi`,
`test_us_reference.py::test_the_255_classification_vectors`, `test_612_boundary_checks`.

## Amounts for groceries, dining out and clothing (BLS CE 2025 via FRED)

monthly = annual mean of the household's NATIONAL CE income group
× √(household size ÷ the group's persons per consumer unit)
× the state's RPP for that kind of spending ÷ 100 (goods for groceries and
clothing, other services for dining out; applied once) ÷ 12, whole dollars.

The national group comes from the same stated gross income against the ACS
2025 NATIONAL fifths (35,046 / 66,788 / 105,373 / 169,893): $78,000 → group 3
(FOODHOME 6,002, FOODAWAY 3,699, APPAREL 1,541; 2.5 persons). Without a gross
income: all consumer units (FOODHOME 6,491, 2.4 persons; dining out only by
group, as in Europe). Without a state: no US amount (`no_us_state`).

| One person, $78,000 gross | California (goods 104.619, other 104.445) | Mississippi (goods 95.954, other 98.891) |
|---|---|---|
| Groceries | 6,002 × 0.632456 × 1.04619 ÷ 12 = 330.94 → **331** | 6,002 × 0.632456 × 0.95954 ÷ 12 = 303.53 → **304** |
| Dining out | 3,699 × 0.632456 × 1.04445 ÷ 12 = 203.62 → **204** | 3,699 × 0.632456 × 0.98891 ÷ 12 = 192.79 → **193** |
| Clothing | 1,541 × 0.632456 × 1.04619 ÷ 12 = 84.97 → **85** | 1,541 × 0.632456 × 0.95954 ÷ 12 = 77.93 → **78** |

More, each a test in `test_us_spending_amounts.py`: California at $45,000 vs
$150,000 (groups 2 / 4) groceries 306 / 384; a family of four in California
662; a car owner and someone without a car; a Fuel line the user set at $200
stays $200; statistics turned off set nothing; the figures always fit the net
income (the weakest evidence gives way first). Mississippi without a gross
income: 6,491 × √(1 ÷ 2.4) × 0.95954 ÷ 12 = 335.03 → 335
(`test_us_spending.py::test_without_a_gross_income_every_consumer_unit`).

These amounts take the same evidence slot as Europe's household-budget
figures (rank 3 in `line_evidence`): the user's stated purchases and own
history come first, MITA's generic share last; the user's own amounts are
never changed. Every figure is labelled a model estimate with its series ids.

## Fuel — BLOCKED (no verified figure)

BLS CE 2025 gasoline by income fifth is not on FRED (no `CXUGASFUEL` series;
`CXUGASOIL` is a retired item) and bls.gov refuses automated requests
(HTTP 403). MITA never fabricates it and never uses the retired item: a fuel
line keeps MITA's generic share or the user's amount, and its
`amount_basis.reference` says `no_verified_figure`
(`test_us_spending.py::test_fuel_is_not_in_the_dataset`). To close it: the
owner downloads the CE 2025 quintile table (Table 1101) by hand, and the
builder is extended to read it with its SHA-256.

## Dollars of 2025

Until 2026 ends, the latest full year of prices is the survey's own; from
2027 the figures would need carrying forward with US prices, which MITA does
not hold yet: they are then refused (`prices_not_carried_forward`), never
silently stale.
