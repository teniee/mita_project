# MITA 2.12.0 — privacy disclosure changes (owner brief 2026-12-20, §6)

The privacy policy at the listing's `PRIVACY_URL` is the owner's page. Nothing
here is published by the session. This document lists what 2.12.0 collects
that earlier versions did not, as the code does it, and proposes wording. The
owner adapts the wording and publishes it before any submission
(`openai-recheck-2026-12-19.md`, "Data minimization": "disclose both in the
privacy policy").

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
* **No tool removes only the gross income** (or only the state) while the
  country stays the United States. Sending nothing keeps the stored value.
  The user's options today are to state another value, change the country,
  or delete the account. Whether to add "forget my income" before submission
  is an owner decision (item P-1 below).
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
> change your country (which removes both) or delete your account. The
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
| P-1 | Decide whether ChatGPT should be able to forget the gross income (and the state) without changing the country, before submission | Data minimization (OpenAI guidelines 4.2, 6.4) and the user's control over optional data. Today: overwrite, change country, or delete the account. |
| P-2 | Publish the wording above (adapted) on the privacy page, then re-check the policy's other sections against 2.12.0 | The listing links it (`privacyPolicyURL`) |
| P-3 | Working contact addresses on an owned domain | `legal-audit.md`: `privacy@` / `dpo@mita.finance` cannot receive mail (blocker since October) |
| P-4 | The data-residency answer in OpenAI's form | Unchanged from 2.11 (`openai-recheck-2026-12-19.md`) |
