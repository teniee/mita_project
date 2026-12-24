# What only the owner can do (2026-12-24)

**Everything about the release is in [`../../release/`](../../release/README.md):**
the questionnaire, the checklist for production, the ways back, the exposed
credentials and the submission. This page keeps §1, the check in the real
ChatGPT. Older lists (`../release-2.13/owner-steps.md`,
`../release-2.12/owner-steps.md`, `../OWNER_ACTIONS.md`) stay for their details
and click-paths.

## 1. Check MITA in the real ChatGPT (about 15 minutes)

**Begun on 2026-12-24, not finished.** The owner refreshed the tools and looked at the
calendar in the real ChatGPT; there are remarks. The build is **not accepted** until
they are dealt with and the steps below are done.

**Staging is ready for it:** since 2026-12-24 06:36 UTC it runs MITA 2.13.2
(`8e9b00cf`), the build that is meant to be released.

**First, refresh** (done for 2.13.2; again after every new version). Open [chatgpt.com/plugins](https://chatgpt.com/plugins) →
MITA → **Refresh** (it used to be Settings → Apps → MITA), then a **new
chat**. ChatGPT keeps a copy of MITA's tools and does not notice a new version
by itself. That is why `only_this_month` was missing on 2026-12-22: the server
offered it, the copy was older. If there is no Refresh button, remove the
connector and add it again.

To see that it worked, open MITA's list of tools there: the lines of
`preview_monthly_budget` must have `amount_is`, which is new in 2.13.2, and
`update_financial_profile` must have `forget_us_state`.

Use a fictional account, on the web:

| # | Say or do | Expect |
|---|---|---|
| 1 | Steps 1–8 of `../release-2.13/owner-steps.md` §1 | as written there |
| 2 | "I live in California." → "Forget my state." | MITA says only the state was removed. Country, income and budget stay |
| 3 | "Forget my state." again | Nothing changed; MITA says there is nothing to forget |
| 4 | "Preview my budget, don't save it." | No amount "for California", and no guess where you live |
| 5 | "I need winter tires this month, $640, just this once. Preview it." → "Save it." → "Preview January, don't save it." | The tires are in December and not in January |
| 6 | With a Groceries budget of your own and a purchase on it: "How much have I spent on groceries this month?" | The sum the calendar shows for Groceries. Until 2026-12-23 staging could say less |

What 2.13.2 corrected, with **another** fictional account and a monthly income of
$3,600 (rent $1,250, savings $400):

| # | Say or do | Expect |
|---|---|---|
| 7 | Before the budget is made: "I buy a $5 coffee every working day." → "Build my budget." | Coffee is in the budget: $115.00 for December 2026 ($105.00 for January, $100.00 for February) |
| 8 | "I spend $200 a month on fuel." → "Preview it again." → "Save it." | Fuel stands there once, with $200 |
| 9 | "I paid $60 for a flat tire." | $60 less to spend. MITA says that no budget covers it, and never that the budget was made before it asked how you spend |
| 10 | "What will January look like?" | Coffee $105.00: January has 21 working days, not 23 |
| 11 | At the very end: "My income is $1,000 now." | MITA says to the cent what is missing and asks what you want to change. It never calls the budget fine, and changes no payment, saving or limit by itself |

Then steps 1–5 of the 2.13 list on an iPhone, once more in dark mode. If the
app does not offer the connector, write **BLOCKED**, not passed: a check on a
computer does not replace it.

If something is wrong: the step, what you saw, the time and a screenshot. Do
not repeat a "save" in other words.

## 2. Before the submission

| # | What | State on 2026-12-24 | Where |
|---|---|---|---|
| 1 | **A website that opens over HTTPS**, with separate pages for privacy, terms and support | Cloudflare Pages is decided and the pages fit it. They are drafts on your Mac: the lawyer's points are open, and nothing is published | [runbook](../../release/production-runbook.md), steps 25–27 |
| 2 | **Mail addresses that receive mail** | **Done**: `support@`, `privacy@` and `info@mitafinance.com` at IONOS, checked by the owner | [questionnaire](../../release/owner-questionnaire.md), 2 |
| 3 | **The privacy policy and the terms** | Complete drafts, for a lawyer. The lawyer's yes is still open | `review/` of the website's branch; [retention](../../release/data-retention.md) |
| 4 | **The age rule** | **Decided:** from 13, or the higher minimum age of a country; under 18 with a parent's or guardian's permission. The lawyer has not seen it | [the rule](../../release/age-13-plus.md) |
| 4a | **The terms and the policy on the page where people create an account** | **Missing.** A change is prepared on a branch of its own and not published. You said a preliminary yes on 2026-12-24. It needs the lawyer's and the finished website | [the rule](../../release/age-13-plus.md) |
| 5 | **Passwords and keys that were once public** | Inventory and order are ready, nothing replaced | [checklist](../../release/credential-rotation-checklist.md) |
| 6 | **Known weaknesses in the app server's libraries** | **Done**: 146 known weaknesses down to 1 without a fix, in a part MITA does not use (PR #290) | `../../security/dependency-audit-2026-12-22.md` |
| 7 | **OpenAI's organisation check**, and a project whose data is kept globally. A project with EU data residency cannot submit | The business verification is approved, and the project is global. **You are still checking the exact publisher name:** it has to be YAKOVLEV LTD, the one in the policy and the terms | platform.openai.com → Settings → Organization |

## 3. The shortest safe way to the submission

1. §1 above. Staging already runs the build that will be released.
2. The [questionnaire](../../release/owner-questionnaire.md). Most answers are
   "ok".
3. [The plan](../../release/production-own-project.md): a production of its own for
   the ChatGPT service (your decision of 2026-12-24). No merge into `main`, and the
   app's old production is not touched. It stays on Railway's Hobby plan (your
   decision of 2026-12-24), with [a daily copy of its own](../../release/backups.md).
4. [The submission](../../release/openai-submission.md).

Every step on production happens after your explicit yes.

## 4. A decision that can wait

A long list of expenses in one message is slow: 23 of them take 6 to 15 seconds
on staging, depending on the machine Railway gives the service. The answer is
right and nothing is recorded twice. It can come down to about one second, in
two steps; the second one changes how the app shows the history of moved money,
so it is your decision: `performance.md`, "Proposal". Not needed for the
release.
