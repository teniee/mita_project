# What only the owner can do (2026-12-22)

This is the one current list. Older lists (`../release-2.13/owner-steps.md`,
`../release-2.12/owner-steps.md`, `../OWNER_ACTIONS.md`) stay for their
details and click-paths.

## 1. Check MITA in the real ChatGPT (about 12 minutes)

**First, refresh.** ChatGPT → Settings → Apps → MITA → **Refresh**, then open
a **new chat**. ChatGPT keeps a copy of MITA's tools and does not notice a new
version by itself. That is why `only_this_month` was missing on 2026-12-22:
the server offered it, the copy was older. If there is no Refresh button,
remove the connector and add it again.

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

Then steps 1–5 of the 2.13 list on an iPhone, once more in dark mode. If the
app does not offer the connector, write **BLOCKED**, not passed: a check on a
computer does not replace it.

If something is wrong: the step, what you saw, the time and a screenshot. Do
not repeat a "save" in other words.

## 2. Before the submission

OpenAI asks for each of these, or production needs it. None can be done from
the code.

| # | What | Details |
|---|---|---|
| 1 | **A website that opens over HTTPS**, with separate pages for the privacy policy, the terms and support. On 2026-10-27 the certificate of `mitafinance.com` did not work and every address showed the landing page. Not looked at since | `../OWNER_ACTIONS.md` steps 2–4 |
| 2 | **Mail addresses that receive mail**, for support and privacy. Until the app is in the stores, writing to support is the only way for a person to have an account deleted, and OpenAI wants deletion requests respected | `../legal/support-page.md` |
| 3 | **The privacy policy.** Confirm the marked facts and publish. It must name how long data is kept: backups, server logs, feedback and usage statistics have no period in the code | `../legal/policy-redline.md`, `../release-2.12/privacy-disclosure.md` |
| 4 | **The age rule.** OpenAI: plugins must suit users aged 13–17. MITA's terms say 18+. Choose | `../legal/policy-redline.md` §D |
| 5 | **Passwords and keys that were once in the public repository.** Find which still work, replace them | `../OWNER_ACTIONS.md` step 1 |
| 6 | **Known weaknesses in the app server's libraries** (not in the ChatGPT service, which has none): update them before the merge, or accept the risk in writing | `../production-readiness.md`, step 7 of the plan |
| 7 | **OpenAI's organisation check**, and a project whose data is kept globally. A project with EU data residency cannot submit | platform.openai.com → Settings → Organization |

## 3. The shortest safe way to the submission

1. §1 above. If all is well:
2. Items 1–7 of §2, in any order. Items 1–4 can start today.
3. A backup of the production database, restored once as a test.
   `../production-readiness.md`, steps 4–6.
4. Merge #289 into #288's branch, then #288 into `main`. That is one
   deployment of production and one migration. Rehearsed on a local copy
   with fictional data (`evidence.md` §7).
5. The ChatGPT service on production, on its final address. OpenAI does not
   let the address change after publication.
6. The review account and the demo video, both on production.
   `../review/review-account.md`, `../review/demo-script.md`.
7. Build the package (`build_plugin.py --release`), upload it, prove the
   domain, submit.

Steps 3–5 are done together with Claude, each after your explicit yes.

## 4. A decision that can wait

A long list of expenses in one message is slow: 23 of them take 6 to 15 seconds
on staging, depending on the machine Railway gives the service. The answer is
right and nothing is recorded twice. It can come down to about one second, in
two steps; the second one changes how the app shows the history of moved money,
so it is your decision: `performance.md`, "Proposal". Not needed for the
release.
