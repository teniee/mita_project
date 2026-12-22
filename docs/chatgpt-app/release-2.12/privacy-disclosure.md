# MITA 2.12.0 — privacy disclosure changes (owner brief 2026-12-20, §6; updated for 2.13.1)

The privacy policy at the listing's `PRIVACY_URL` is the owner's page. Nothing
here is published by the session. This document lists what 2.12.0 collects
that earlier versions did not, as the code does it, and proposes wording. The
owner adapts the wording and publishes it before any submission
(`openai-recheck-2026-12-19.md`, "Data minimization": "disclose both in the
privacy policy").

> **2.13.0 (2026-12-22) adds no new kind of data.** Two marks are kept inside
> the saved monthly plan: the day a budget's schedule began, and "for this
> month only" when the user says so. They are part of the budget the policy
> already covers. The table below is still complete.

> **2.13.1 (2026-12-22) collects nothing new and lets go of more.** The US
> state can be forgotten alone on the user's request (P-1b, approved by the
> owner on 2026-12-22), and a user who would rather not say where they live
> keeps no state or yearly income behind.

## What is new in 2.12.0 (migration 0047)

| Data | Stored in | Asked when | Used for | Never used for |
|---|---|---|---|---|
| US state (`US-XX`, DC included; no territory) | `mcp_user_profiles.us_state` | Optional. Only for a user who confirmed the United States, and only if the user says it. Never guessed from a timezone, currency or ChatGPT's approximate location. | The state's price level (BEA Regional Price Parities) for MITA's estimates; the state's household income distribution (Census ACS) | Locating the user beyond the state; anything outside the user's own budget |
| Household gross annual income before tax (an amount or a range) and the year it was stated | `mcp_user_profiles.household_gross_income_min`, `_max`, `_year` | Optional, "only if they want to compare, never needed for a budget" (tool description). Never derived from the net monthly income. | Where the household stands among its state's households (Census ACS fifths); which BLS income group MITA's estimates come from | The budget itself, which stays on the stated net income; credit, advertising, profiling for anyone else |
| The user's answers about spending periods (keep, change, reject, monthly limit only) | `mcp_window_decisions` | When the user answers MITA's period suggestion | Showing that budget's periods as the user decided | — |
| The user's review of a saved payment ("not mine", "stopped from", "changed from", corrections) and the end date it sets | `mcp_obligation_reviews`; `scheduled_expenses.ends_on` | When the user reviews a saved payment | Leaving that payment out from the date the user gave; undoing the review | Marking anything as paid; deleting the payment |

Facts that bound the wording (all in code, `us-economics.md`):

* The statistics are public aggregate tables bundled with MITA, each pinned by
  a SHA-256 (`app/regional/data/us_reference_2025.json`,
  `us_spending_2025.json`). MITA sends **no user data** to the Census Bureau,
  BLS or BEA; nothing is looked up over the network when a budget is built.
* The figures MITA derives (the state position, the estimates and their
  sources) go back to ChatGPT in the tool's result, like every other MITA
  answer, and are processed by OpenAI under OpenAI's terms.
* Changing the country away from the United States forgets the state and the
  gross income at once (`test_another_country_forgets_the_state_and_the_gross_income`).
  Stating new values overwrites the old ones.
* **Preferring not to say where one lives forgets both too** (since 2.13.1).
  Until 2.13.0 the answer said "No country is kept for the user" while the
  state and the gross income stayed stored, and confirming the United States
  again brought both back. Now both go with the country, together with the
  account's region setting. Values an earlier version left behind are never
  restored: confirming the country again drops them
  (`test_a_user_who_will_not_say_where_they_live_leaves_no_state`,
  `test_a_state_left_by_an_earlier_version_never_comes_back`).
* **The gross income can be forgotten alone** (P-1, independent review of
  2026-12-21). `update_financial_profile` takes
  `forget_household_gross_annual_income: true`, only when the user asks. It
  removes the amount or range and the year it was stated. The account, the
  country, the state, the monthly net income and every budget stay. The
  household is then placed in no state income fifth, and the US estimates
  use no income group (`no_gross_income`). The test is
  `tests_mcp/test_review_212_findings.py::test_the_gross_income_alone_can_be_forgotten`.
  It also checks the database row and that the figure appears in no later
  preview. No other copy exists: idempotency records keep digests only, and
  logs and usage events never carry tool arguments or amounts.
* **The state can be forgotten alone** (P-1b, since 2.13.1).
  `update_financial_profile` takes `forget_us_state: true`, only when the user
  asks. It removes the state wherever MITA keeps one: the profile, and the
  account's region setting when that names a state. Everything else stays: the
  country, both incomes, the savings target, expenses, spending patterns and
  saved budgets (every row MITA holds about the user is compared before and
  after in `tests_mcp/test_forget_us_state.py`). MITA then answers exactly as
  for a household that never named a state: no state's prices, no income
  position. Asking twice changes nothing. A new state and its deletion in one
  call are refused. Neither ChatGPT's approximate location nor the country
  confirmed again brings the state back; only the user naming one does. The
  gross income stays stored but is used for nothing without a state, and MITA
  says so.
* With statistics turned off (`regional_comparisons: false`) neither value
  sets any amount; they stay stored until changed or forgotten as above.

## Proposed policy wording (en-US)

> **State and household income (United States, optional).** If you choose to
> tell MITA in ChatGPT which U.S. state you live in, MITA uses it to adjust its
> suggested amounts to your state's price level. If you also choose to tell
> MITA your household's yearly income before tax (an amount or a range), MITA
> uses it to show where that income stands among your state's households and
> to base its estimates on households with a similar income. MITA never needs
> either to build your budget, never guesses them from your location, time
> zone or other data, and never uses your income for credit decisions or
> advertising. Both are stored with your MITA profile until you change them,
> ask MITA to forget them, change your country or tell MITA that you would
> rather not say where you live (either removes both), or delete your account.
> In ChatGPT you can ask MITA to forget your state, your household income or
> both at any time; your budget, your other information and your account
> stay. The
> statistics MITA compares them with are public tables from the U.S. Census
> Bureau, the Bureau of Labor Statistics and the Bureau of Economic Analysis
> that are stored with MITA; MITA does not send your information to those
> agencies. MITA's answers, including these comparisons, are shown to you in
> ChatGPT and are processed by OpenAI under OpenAI's terms and privacy policy.
>
> **Spending periods and reviews of saved payments.** When you keep, change or
> reject the spending periods MITA suggests, or tell MITA that a saved payment
> is not yours, has stopped or has changed, MITA stores your answer so that
> your budget follows it. These answers are part of your budget data and are
> deleted with your account.

## Owner items

| # | Item | Why |
|---|---|---|
| P-1 | **Done for the income (2026-12-21):** `forget_household_gross_annual_income` removes only the gross income. Publish the sentence above with the policy | Data minimization (OpenAI guidelines 4.2, 6.4) and the user's control over optional data |
| P-1b | **Done (2.13.1, 2026-12-22, owner's approval):** `forget_us_state` removes only the state. Publish the wording above with the policy | The user's control over each optional fact |
| P-2 | Publish the wording above (adapted) on the privacy page, then re-check the policy's other sections against 2.12.0 | The listing links it (`privacyPolicyURL`) |
| P-3 | Working contact addresses on an owned domain | `legal-audit.md`: `privacy@` / `dpo@mita.finance` cannot receive mail (blocker since October) |
| P-4 | The data-residency answer in OpenAI's form | Unchanged from 2.11 (`openai-recheck-2026-12-19.md`) |
