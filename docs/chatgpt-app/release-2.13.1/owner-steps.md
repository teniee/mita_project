# What only the owner can do (2026-12-23)

**Everything about the release is in [`../../release/`](../../release/README.md):**
the questionnaire, the checklist for production, the ways back, the exposed
credentials and the submission. This page keeps §1, the check in the real
ChatGPT. Older lists (`../release-2.13/owner-steps.md`,
`../release-2.12/owner-steps.md`, `../OWNER_ACTIONS.md`) stay for their details
and click-paths.

## 1. Check MITA in the real ChatGPT (about 12 minutes)

**Staging is ready for it:** since 2026-12-23 08:03 UTC it runs `21a5a7eb`,
the build that will be released.

**First, refresh.** Open [chatgpt.com/plugins](https://chatgpt.com/plugins) →
MITA → **Refresh** (it used to be Settings → Apps → MITA), then a **new
chat**. ChatGPT keeps a copy of MITA's tools and does not notice a new version
by itself. That is why `only_this_month` was missing on 2026-12-22: the server
offered it, the copy was older. If there is no Refresh button, remove the
connector and add it again.

To see that it worked, open MITA's list of tools there:
`update_financial_profile` must have `forget_us_state`, and the lines of
`preview_monthly_budget` must have `only_this_month`.

Use a fictional account, on the web:

| # | Say or do | Expect |
|---|---|---|
| 1 | Steps 1–8 of `../release-2.13/owner-steps.md` §1 | as written there |
| 2 | "I live in California." → "Forget my state." | MITA says only the state was removed. Country, income and budget stay |
| 3 | "Forget my state." again | Nothing changed; MITA says there is nothing to forget |
| 4 | "Preview my budget, don't save it." | No amount "for California", and no guess where you live |
| 5 | "I need winter tires this month, $640, just this once. Preview it." → "Save it." → "Preview January, don't save it." | The tires are in December and not in January |
| 6 | With a Groceries budget of your own and a purchase on it: "How much have I spent on groceries this month?" | The sum the calendar shows for Groceries. Until 2026-12-23 staging could say less |

Then steps 1–5 of the 2.13 list on an iPhone, once more in dark mode. If the
app does not offer the connector, write **BLOCKED**, not passed: a check on a
computer does not replace it.

If something is wrong: the step, what you saw, the time and a screenshot. Do
not repeat a "save" in other words.

## 2. Before the submission

| # | What | State on 2026-12-23 | Where |
|---|---|---|---|
| 1 | **A website that opens over HTTPS**, with separate pages for privacy, terms and support | Decided: Cloudflare Pages. The pages are drafts (PR #291) and were made for another kind of server: they need a small change first | [runbook](../../release/production-runbook.md), steps 25–27 |
| 2 | **Mail addresses that receive mail** | **Done**: `support@`, `privacy@` and `info@mitafinance.com` at IONOS, checked by the owner | [questionnaire](../../release/owner-questionnaire.md), 2 |
| 3 | **The privacy policy and the terms** | Complete drafts, for a lawyer. Of 18 open facts two are answered (the mail) and not entered yet | questionnaire; [retention](../../release/data-retention.md) |
| 4 | **The age rule** | Both versions are written | [13+ option](../../release/age-13-plus.md) |
| 5 | **Passwords and keys that were once public** | Inventory and order are ready, nothing replaced | [checklist](../../release/credential-rotation-checklist.md) |
| 6 | **Known weaknesses in the app server's libraries** | **Done**: 146 known weaknesses down to 1 without a fix, in a part MITA does not use (PR #290) | `../../security/dependency-audit-2026-12-22.md` |
| 7 | **OpenAI's organisation check**, and a project whose data is kept globally. A project with EU data residency cannot submit | **Done**, says the owner: verified, and the project is global. Look once more whether the verified name is YAKOVLEV LTD, the one in the policy and the terms | platform.openai.com → Settings → Organization |

## 3. The shortest safe way to the submission

1. §1 above. Staging already runs the build that will be released.
2. The [questionnaire](../../release/owner-questionnaire.md). Most answers are
   "ok".
3. The [checklist for production](../../release/production-runbook.md), from the
   top. **The order has changed:** first PR #293 (today's code with the new
   database), a day later PR #294 (the release). No longer #289 into #288.
4. [The submission](../../release/openai-submission.md).

Every step on production happens after your explicit yes.

## 4. A decision that can wait

A long list of expenses in one message is slow: 23 of them take 6 to 15 seconds
on staging, depending on the machine Railway gives the service. The answer is
right and nothing is recorded twice. It can come down to about one second, in
two steps; the second one changes how the app shows the history of moved money,
so it is your decision: `performance.md`, "Proposal". Not needed for the
release.
