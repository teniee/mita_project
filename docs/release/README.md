# The release: where everything is

MITA 2.13.1. Product features are frozen. **Nothing here has touched
production, `main` or the public website, and nothing was submitted.**

## 2.13.2 is in this branch, not on staging: errors in the money, corrected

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

No database step. **Staging still runs 2.13.1 with all of them.**

It should be what is released, and what the owner checks in the real ChatGPT.
Until then the rest of this page describes `21a5a7eb`. The checks of this branch
are in the description of #294. What is missing, in this order: the owner's yes
to staging (no database step); a Refresh of the tools in ChatGPT; the owner's
check there.

**The rehearsal does not start by itself on this change.** Its workflow looks
only at migrations, packages and the release's own scripts, and 2.13.2 touches
none of them. The same script was run on this Mac instead, against PostgreSQL
17.12 of its own; the result is in #294.

## What was tested

The release is `21a5a7eb`. The commits between it and 2.13.2 change documents
only, and CI does not run on those.

| | Result |
|---|---|
| [CI](https://github.com/teniee/mita_project/actions/runs/51243957727) | Green. Backend 1,376 passed; MCP 254 and 1,346 passed with the drawn calendar, none skipped; the image driven in a container; Mobile 663 passed, 3 skipped |
| [The release rehearsed on PostgreSQL 17.12](https://github.com/teniee/mita_project/actions/runs/51243957841), production's version | 107 of 107 |
| The ChatGPT service of this commit with its restricted database role, on a Mac | The release scenario 215 of 215, the whole conversation 86 of 86, the calendar with the accessibility check 90 of 90 |
| Staging, over public HTTPS | **It runs this commit since 2026-12-23 08:03 UTC.** The release scenario 215 of 215, the whole conversation 86 of 86, the calendar 90 of 90, hostile requests 25 of 25; accounts made on the build before go on unchanged; category answers, onboarding, a new password, a data copy and account deletion checked; all 23 existing accounts the same, row by row ([record](../chatgpt-app/staging.md)). Staging has the ChatGPT service only: the app's own server with its new libraries is proven by CI and the rehearsal |
| The real ChatGPT | **Not yet.** Staging is ready for [the owner's check](../chatgpt-app/release-2.13.1/owner-steps.md) |

## Read in this order

| | Document | For |
|---|---|---|
| 1 | [owner-questionnaire.md](owner-questionnaire.md) | 18 questions, most of them answered with "ok". 2, 4, 17 and half of 16 are answered |
| 2 | [credential-rotation-checklist.md](credential-rotation-checklist.md) | Passwords and keys that were once public. Can and should be done today |
| 3 | [age-13-plus.md](age-13-plus.md), [data-retention.md](data-retention.md) | For the lawyer, together with the drafts of the policy and the terms |
| 4 | [../chatgpt-app/release-2.13.1/owner-steps.md](../chatgpt-app/release-2.13.1/owner-steps.md) §1 | The check in the real ChatGPT |
| 5 | [production-runbook.md](production-runbook.md) | 28 steps, each with what stops it |
| 6 | [recovery.md](recovery.md) | When something goes wrong. Begin at "Where am I?" |
| 7 | [openai-submission.md](openai-submission.md) | The last step |

## The pull requests

The first four rows build on one another and #294 contains the others, so of
these only #294 is merged. #293 is merged before it. #291 stands alone.

**Three older ones are open, are not drafts and go to `main`: #254, #287 and
#288.** One click on "Merge" would deploy production; #287 and #288 would also
change its database without the way back. Close all three, nothing is lost: #287
and #288 are inside #294, and #254 is the old redesign of the website, which
#291 replaces. The branches stay.

| PR | Branch | What |
|---|---|---|
| #288 → #289 | `feat/chatgpt-auth-ui`, `feat/chatgpt-release-2.12` | The ChatGPT app up to 2.13.1 |
| #290 | `feat/backend-dependency-security` | The app server's libraries: 146 known weaknesses before, 1 after |
| #292 | `feat/launch-privacy-fixes` | Three privacy defects, and requests about one's own data answered |
| **#294** | `feat/launch-readiness` | **The release**: the documents here, the scripts that prove them, the review material |
| **#293** | `claude/recovery-schema-0047` | **Goes first**: today's code on the new database, the way back |
| #291 | `website-launch-pages` | The website with privacy, terms and support. Its own base, never `main` |

## The scripts

| Script | What it does |
|---|---|
| `scripts/release/rehearse_production.py` | The whole release and every way back, with fictional people. Also in CI, on PostgreSQL 17 |
| `scripts/release/compare_databases.py` | Is the backup good? What would a restore destroy? Bring back only the damaged rows |
| `scripts/release/preflight.sql` | GO or STOP, minutes before the migration |
| `scripts/mcp/check_leaked_secrets.py` | Does a variable still hold a value that was public? Prints names only |
| `scripts/mcp/build_plugin.py --release` | The package for OpenAI. Refuses while something is missing |
| `scripts/mcp/build_fingerprint.py` | Does a server run exactly this commit? |
| `scripts/mcp/delete_account.py`, `answer_request.py` | A person asks by mail: delete the account, a copy, a new password, off the waitlist. Run them in the API's container: from a Mac through a tunnel one copy took almost six minutes |

## Found on the way and not changed

Each is either the owner's decision, or outside this release (no new features,
nothing in the Flutter folder).

| What | Matters | Then |
|---|---|---|
| The API still shows the policy and terms of December 2025 at `/privacy-policy` and `/terms-of-service`, with claims that are not true. The app opens them | When the new pages are public | They lead to the new pages: one small change |
| **"Forgot password" works for nobody**: the stored reset code never matches, no page can open the link, production has no mail service, and the sign-in page in ChatGPT does not offer it | Now, for people in ChatGPT | Support gives a new password (`answer_request.py password`). Repair it with the app |
| The API's security log cannot create its table and writes files instead | With the daily deletion job | [data-retention.md](data-retention.md) |
| Receipt photos stay after an account is deleted | Before the app launches | The same |
| The waitlist's confirmation mail tells everybody "you're near the front", has no way to unsubscribe and no postal address. It is never delivered today | Before production sends mail | New text |
| The iPhone app declares access to contacts, calendars, tracking and the local network, which it does not need | Before the app is submitted to Apple | Remove the texts |
| `mobile_app/scripts/requirements-prod.txt` asks for a package that does not exist | Nobody should install from it | Remove the line |
| The app server's `/health` answers "200" also while the database is away. A new deployment without a database never goes live, but an outage later goes unnoticed | Before the release, or soon after it | Proposal: [health-and-readiness.md](health-and-readiness.md). The owner decides |
| Two screens of the mobile app do a sum of their own: the main one shows the income less what was spent, the calendar its days' plan less what was spent. Savings and unpaid bills are in both, and neither says what a budget lacks. The server already answers both | Before the app launches | Read `left_to_spend` and `income_shortfall` from `/api/budget/forecast` |
| Two more screens of the app ask for fields the server never sends (read in the code, not tried): the daily list then shows "Limit: $1.00", the budget settings show 0 | With the same change | `/budget/daily` sends `budget`, not `limit`; `/budget/remaining` one amount for each category |
| The app's daily reminder "You have $X remaining" is started by nothing and would stop with an error. As written it also adds up the rent and the savings | Before anybody switches it on | It has to say `left_to_spend` |
| A list of 23 expenses in one message takes 6 to 15 seconds | Not for the release | Proposal in `../chatgpt-app/release-2.13.1/performance.md` |
