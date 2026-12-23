# MITA 2.13.0 — what the owner does next (2026-12-22)

> **The current list is `../release-2.13.1/owner-steps.md`.** The checks in §1
> and §2 below are still the ones to run; §3 is history: its item 2 (the
> state) and item 4 (the rent) are done.

Staging ran 2.13.0 (`374da23a`) from 2026-12-22 07:07 to 11:10 UTC, when 2.13.1
replaced it. Every check from outside passed (`evidence-matrix.md` §6). The steps below are what
only you can do.

Migration 0047 is already on staging, since 2026-12-21. Nothing in these
steps touches the database.

## 1. Acceptance on the web (about 7 minutes)

Use the account you already made on staging, or a new fictional one. An
account with a budget is **not** asked the setup questions again. That is the
first thing to check.

**Before you start.** [chatgpt.com/plugins](https://chatgpt.com/plugins) →
MITA → **Refresh** (it used to be Settings → Apps → MITA). The
calendar has a new address and one tool has a new option, so ChatGPT must
read the tools again. If there is no Refresh button, remove the connector and
add it again. Then open a **new chat**.

| # | Do or say | Expect |
|---|---|---|
| 1 | "Show my financial calendar." | MITA's calendar, no setup questions. In this order: the month, "Left to spend this month", one strip with Spent / Held for bills / Savings, the **whole month**, two suggestions, "View all … suggestions". No amount a day on any date |
| 2 | Press "View all … suggestions", then "Show fewer" | Each budget once. One heading for one deadline ("Through Dec 31") |
| 3 | Tap a date with a dot, then the "Today" button | The date's day opens under the month, in place of the suggestions. Today is the yellow square, the date you tapped has a ring |
| 4 | "Open calendar", then pick a date you spent on | Each purchase once, with the shop's name. No "savings set aside on this date" |
| 5 | "Save as PNG" | The month as an image, with MITA's logo |
| 6 | "I fill up four times a month. Preview my budget, don't save it." (Use a budget that is only a monthly limit now) | "Fuel: the monthly amount stays $…; only its schedule changes…". **Nothing about bills.** If some of the dates have passed, MITA asks once whether those purchases were made. Nothing is saved |
| 7 | "I put $42 of fuel in today." → "Actually it was $45." → "Delete that fuel expense." | What is left of Fuel goes down by 42, then by 45, then back. With Fuel at $200 and nothing else spent: 158, 155, 200. The calendar opened again shows the same |
| 8 | "Preview January. Don't save it." | Your own lines from December with their amounts, once. If December's plan began on or after the 8th: one question about what those amounts were for. Nothing is saved |

## 2. The same on an iPhone (about 4 minutes)

The same account in the ChatGPT app, a **new chat**: steps 1 to 5, then once
more in dark mode (iOS Settings → Display). Look for three things:

* the whole month is visible without scrolling;
* no name or amount is cut;
* the page does not slide sideways.

If the app does not offer the developer-mode connector, write down
**BLOCKED**, not PASS. MITA was checked in WebKit on a computer. That is not
a check on an iPhone, so this step cannot be replaced.

**If something is wrong:** the step, what you saw, the time, a screenshot of
the fictional account. Do not repeat a "save" in other words.

## 3. Before the public release

Nothing was merged, published or submitted, and production was not touched.
What is left, in order:

| # | Item | Who | Where |
|---|---|---|---|
| 1 | Real ChatGPT acceptance, web and iPhone | you | §1, §2 |
| 2 | **Decide: may a user have only the state deleted?** Today the income alone can be forgotten. The state goes only when the country changes (P-1b) | you decide, then a small change | `../release-2.12/privacy-disclosure.md` |
| 3 | Publish the privacy policy: the state, the yearly income before tax, spending periods and payment reviews are not in it yet. Working contact addresses (P-3) and where the data is kept (P-4) | you | same |
| 4 | The saved rent of $700. If it is not yours, tell MITA "That rent isn't mine": it shows what changes and asks before it does anything. Where it came from can only be read in the staging database | you | `../release-2.12/rent-700.md` |
| 5 | Merge #288, then #289. Then production: a backup that was restored once as a test, the migrations up to 0047, the deployment | you say when | `../release-2.12/rollback.md` |
| 6 | The review account on production. Its login goes only into OpenAI's form | you | `../review/review-account.md` |
| 7 | The demo video, recorded on production, and its link | you | `../review/demo-script.md` |
| 8 | OpenAI: verify the organisation and the domain, check that the form takes release notes of 3,753 characters, submit | you | `../release-2.12/openai-recheck-2026-12-19.md` |

**Not needed for the release, your choice.** A long list of expenses in one
message is slow: 23 of them took 14 seconds on staging, one takes about 0.4.
The answer is right. Making it faster changes code that the mobile app uses
too, so it waits for your word (`defects.md`, "Found during the staging
checks").
