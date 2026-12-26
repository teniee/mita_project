# The release: where everything is

**MITA 2.14.0** is the calendar candidate in draft PR #294.
[Release details](../chatgpt-app/release-2.14/README.md) cover the changes from
2.13.2. Only the exact commit that passes CI may go to the dedicated staging
project. Production, `main`, the public website and submission remain out of scope.

## What launches: MITA in ChatGPT, and only that

The owner's decisions of 2026-12-24:

* The mobile app is paused, and its server stays switched off. What this folder
  says about them waits: the documents stay for that day.
* The website is only about MITA in ChatGPT and collects no mail addresses. The
  newest version is on the owner's Mac and is not published.
* **The waitlist is given up for good:** no form, no invitations, no places in a
  queue, and no work on it any more. The addresses of the earlier website were deleted
  from the app's old database on 2026-12-25, with approval, in one checked
  transaction. A copy that Railway made of that database before an update goes away by
  itself on 2027-01-11, and an older, paused project has not been looked at. The
  website's policy says nothing about them, so it is published after that, or earlier
  if counsel says yes. The code for the waitlist goes when the app's server is worked
  on again. Until then that server stays off: its waitlist route is open to everybody.
* People can use MITA from 13, or from the higher minimum age of their country;
  under 18 with a parent's or guardian's permission
  ([the rule](age-13-plus.md)).
* The check of the app server's readiness is postponed
  ([the proposal](health-and-readiness.md)).
* **The ChatGPT service gets a production of its own:** a new Railway project with
  its own database, new secrets, backups and `mcp.mitafinance.com`. The plan is
  written, nothing is created: [the plan](production-own-project.md),
  [what it costs](hosting-cost.md). So nothing is merged into `main` for this
  launch, and the older checklist waits for the app.
* **It stays on Railway's Hobby plan.** Hobby has no backups that can be switched
  on, so MITA makes its own encrypted copy every day: [written and
  tested](backups.md), not switched on. Railway keeps logs for 7 days, as the
  privacy policy says.
* The website's promises: an answer within 3 business days, an account deleted
  within 7 days after the person has proved that it is theirs, help with a lost
  password by mail, mails kept up to 12 months
  ([how it is done](support-mail.md)).
* The page for a new account, with the box for the terms, the link to the privacy
  policy and the age rule: a **preliminary** yes. The lawyer's yes is still
  needed, and until then it stays on its own branch.

**Calendar acceptance.** After a successful deployment, refresh the connection
and check 2.14.0 in a new ChatGPT conversation. Before public launch, review
the plan for forecasting, expense mapping, and actual balances and income.
These three changes are outside the calendar update.


## What 2.14.0 corrects

## What 2.14.0 corrects

Synthetic examples of issues observed in 2.13.2
([causes, results, limits](../chatgpt-app/release-2.14/README.md)):

* the average a day was above what the month had: €24.94 with €196.50 left for eight
  days;
* one budget had two amounts in the same answer, €18.70 and €18.42, and the reason
  named bills nobody had;
* a purchase planned for one day and paid on another was shown as planned for the
  day it was paid;
* an expense could come out of a budget of another name without a word;
* the calendar began with an empty grid and kept what matters below it. It begins
  with what is left, for what, and what is coming.

No database step, no saved budget changes, and every tool takes what it took before.

## What 2.13.2 corrects

Found on 2026-12-23 in 2.13.1
([causes, results, limits](../chatgpt-app/release-2.13.2/README.md)):

* a coffee described for every working day never reached the budget;
* an expense the budget has no line for was called an old budget;
* the month the app opens by itself repeated last month's amount: $5 every
  working day stayed $115.00 in January, which has 21 of them, not 23;
* a line of the person's own named "Fuel" was budgeted beside MITA's Fuel;
* a budget the income no longer covers was shown as if all of its money were
  there: "$1,950 left, on track" with $1,350 (the owner's decision of
  2026-12-23: never more than there is, only MITA's own suggestions give way,
  and what is missing is said to the cent).

No database step. **On staging since 2026-12-24 06:36 UTC**
([record](../chatgpt-app/staging.md)); looked at again at 22:10 UTC: the same
build. The one made-up account left from the checks is deleted. The owner refreshed
the tools in ChatGPT the same day and looked at the calendar there. The remarks went
into 2.14.0.

**The rehearsal does not start by itself on a change like this.** Its workflow looks
only at migrations, packages and the release's own scripts, and 2.13.2 touches none
of them, so the same script was run on a Mac. The daily copy did touch one of the
scripts, and with it GitHub rehearsed 2.13.2 as well, on 2026-12-24: 107 of 107.

## What was tested

This table records the previous staging build, 2.13.2 (`8e9b00cf`).
[Section 10](../chatgpt-app/release-2.14/README.md) describes the local
testing of the 2.14.0 candidate. Use GitHub Actions for the current checks.


| | Result |
|---|---|
| CI on [this commit](https://github.com/teniee/mita_project/actions/runs/51457214624) and on [`8aadbef3`, with the daily copy](https://github.com/teniee/mita_project/actions/runs/51662479849) | Green, with the same figures. Backend 1,488 passed; MCP 254 and 1,555 passed with the drawn calendar, none skipped; the image driven in a container; Mobile 663 passed, 3 skipped |
| The release rehearsed on PostgreSQL 17.12, production's version | [107 of 107 on GitHub](https://github.com/teniee/mita_project/actions/runs/51662479922) on 2026-12-24, and on a Mac the day before |
| The ChatGPT service of this commit with its restricted database role, on a Mac | The release scenario 262 of 262, the whole conversation 86 of 86, the calendar with the accessibility check 90 of 90 |
| Staging, over public HTTPS | **Verified on 2026-12-24 at 06:36 UTC.** The same three: 262, 86 and 90; hostile requests 25 of 25; the corrected sums on accounts made before the update; a new password, a data copy and account deletion; all 23 existing accounts the same, row by row ([record](../chatgpt-app/staging.md)). Staging has the ChatGPT service only: the app's own server is proven by CI and the rehearsal |
| The real ChatGPT | Looked at on 2026-12-24 and 25, **not accepted**: the remarks are answered by 2.14.0, which is not in ChatGPT yet. The steps: [acceptance steps](../chatgpt-app/release-2.13.1/owner-steps.md) |
| The daily copy of the database | 82 tests on PostgreSQL 18 [on GitHub](https://github.com/teniee/mita_project/actions/workflows/backup-job.yml), where its image is built and started too, and a copy is opened with the program `age`. The same tests on 15 and 17 on a Mac. All with made-up people ([what was tested](backups.md)) |

## Read in this order

| | Document | For |
|---|---|---|
| 1 | [owner-questionnaire.md](owner-questionnaire.md) | 20 questions, most of them answered by now. It says which are open |
| 2 | [credential-rotation-checklist.md](credential-rotation-checklist.md) | Passwords and keys that were once public. Can and should be done today |
| 3 | [age-13-plus.md](age-13-plus.md), [data-retention.md](data-retention.md) | For the lawyer, together with the drafts of the policy and the terms and `review/` of the website's branch |
| 4 | [../chatgpt-app/release-2.13.1/owner-steps.md](../chatgpt-app/release-2.13.1/owner-steps.md) §1 | The check in the real ChatGPT |
| 5 | [production-own-project.md](production-own-project.md), [backups.md](backups.md), [hosting-cost.md](hosting-cost.md) | **The launch:** the new project in 20 steps, each with what stops it; the daily copy of its database; what it costs |
| 6 | [support-mail.md](support-mail.md) | Requests by mail: who proves what, the answers, and the monthly clean-up |
| 7 | [production-runbook.md](production-runbook.md) | Its steps 25 to 27, the website. The rest is for the day the app comes back |
| 8 | [openai-submission.md](openai-submission.md) | The last step |
| 9 | [recovery.md](recovery.md) | When something goes wrong. For the new project first "Ways back" in the plan |

## The pull requests

The first four rows build on one another, and #294 contains the others. **None of
them has to be merged for the launch:** the new project runs one fixed commit of
#294, the way staging does. #293 and the merge of #294 into `main` belong to the
app's production, on the day it comes back. #291 stands alone. Draft PR #294 includes the 2.14.0 calendar.

**Three older ones were closed on 2026-12-23, not merged: #254, #287 and #288.**
Leave them closed. They go to `main`, so a merge would deploy production, and #287
and #288 would also change its database without the way back. Nothing is lost: #287
and #288 are inside #294, and #254 is the old redesign of the website, which #291
replaces. Their branches stay, #289 is built on one of them.

| PR | Branch | What |
|---|---|---|
| #289, with the closed #288 in it | `feat/chatgpt-auth-ui`, `feat/chatgpt-release-2.12` | The ChatGPT app up to 2.13.1 |
| #290 | `feat/backend-dependency-security` | The app server's libraries: 146 known weaknesses before, 1 after |
| #292 | `feat/launch-privacy-fixes` | Three privacy defects, and requests about one's own data answered |
| **#294** | `feat/launch-readiness` | **The release**: the documents here, the scripts that prove them, the review material |
| #293 | `claude/recovery-schema-0047` | Only with the app's production, and then before #294: today's code on the new database, the way back |
| #291 | `website-launch-pages` | The website with privacy, terms and support. Its own base, never `main`. What GitHub shows is older than the version the owner is looking at |

## The scripts

| Script | What it does |
|---|---|
| `scripts/release/rehearse_production.py` | The whole release and every way back, with fictional people. Also in CI, on PostgreSQL 17 |
| `scripts/release/compare_databases.py` | Is the backup good? What would a restore destroy? Bring back only the damaged rows |
| `scripts/backup/run_backup.py`, `restore_backup.py` | The daily encrypted copy, and the way back: list, try, restore ([backups.md](backups.md)) |
| `scripts/release/preflight.sql` | GO or STOP, minutes before the migration |
| `scripts/mcp/check_leaked_secrets.py` | Does a variable still hold a value that was public? Prints names only |
| `scripts/mcp/build_plugin.py --release` | The package for OpenAI. Refuses while something is missing |
| `scripts/mcp/build_fingerprint.py` | Does a server run exactly this commit? |
| `scripts/mcp/delete_account.py`, `answer_request.py` | A person asks by mail: delete the account, a copy, a new password. How a person proves who they are: [support-mail.md](support-mail.md). The new project has no container with these scripts, so they run from a Mac through a tunnel: a deletion took 77 seconds, a copy almost six minutes |

## Found on the way and not changed

Each is either the owner's decision, or outside this release (no new features,
nothing in the Flutter folder).

| What | Matters | Then |
|---|---|---|
| The API still shows the policy and terms of December 2025 at `/privacy-policy` and `/terms-of-service`, with claims that are not true. The app opens them | When the new pages are public | They lead to the new pages: one small change |
| **"Forgot password" works for nobody**: the stored reset code never matches, no page can open the link, production has no mail service, and the sign-in page in ChatGPT does not offer it | Now, for people in ChatGPT | Support gives a new password ([how](support-mail.md)), and nobody can change it themselves afterwards. A page for it needs a mail service. Repair it with the app, or earlier |
| The API's security log cannot create its table and writes files instead | With the daily deletion job | [data-retention.md](data-retention.md) |
| Receipt photos stay after an account is deleted | Before the app launches | The same |
| The iPhone app declares access to contacts, calendars, tracking and the local network, which it does not need | Before the app is submitted to Apple | Remove the texts |
| `mobile_app/scripts/requirements-prod.txt` asks for a package that does not exist | Nobody should install from it | Remove the line |
| **The page where people create an account in ChatGPT neither shows nor links the terms and the privacy policy** | Before the submission | A change is prepared on a branch of its own, not published. The owner said a preliminary yes on 2026-12-24; it waits for the lawyer and the website ([the rule](age-13-plus.md)) |
| The app server's `/health` answers "200" also while the database is away. A new deployment without a database never goes live, but an outage later goes unnoticed | When the app's server is switched on again | Postponed by the owner on 2026-12-24. Proposal: [health-and-readiness.md](health-and-readiness.md) |
| Two screens of the mobile app do a sum of their own: the main one shows the income less what was spent, the calendar its days' plan less what was spent. Savings and unpaid bills are in both, and neither says what a budget lacks. The server already answers both | Before the app launches | Read `left_to_spend` and `income_shortfall` from `/api/budget/forecast` |
| Two more screens of the app ask for fields the server never sends (read in the code, not tried): the daily list then shows "Limit: $1.00", the budget settings show 0 | With the same change | `/budget/daily` sends `budget`, not `limit`; `/budget/remaining` one amount for each category |
| The app's daily reminder "You have $X remaining" is started by nothing and would stop with an error. As written it also adds up the rent and the savings | Before anybody switches it on | It has to say `left_to_spend` |
| A list of 23 expenses in one message takes 6 to 15 seconds | Not for the release | Proposal in `../chatgpt-app/release-2.13.1/performance.md` |
