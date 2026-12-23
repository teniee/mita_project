# MITA 2.13.1 — a state that can be forgotten, an account that can be deleted

Owner brief of 2026-12-22 (the second of that day). Branch
`feat/chatgpt-release-2.12`, draft PR
[#289](https://github.com/teniee/mita_project/pull/289), stacked on #288. No
migration, no change to the calendar or the budget engine.

## Status

| | |
|---|---|
| Candidate of this brief | `3ba8ffe3f19c77c49cb1c719fbb89b76e6be2400`, on staging from 2026-12-22 11:10 to 2026-12-23 08:03 UTC |
| What will be released | `21a5a7ebd983dc322da27ad152beeab686179464`, PR #294: the same version with the packages of #290, the privacy fixes of #292 and one correction of what MITA answers about a category (`../../release/README.md`) |
| Tests, CI | **Green** on both exact commits: [run 51031502212](https://github.com/teniee/mita_project/actions/runs/51031502212) (the numbers are in `evidence.md` §6) and [run 51243957727](https://github.com/teniee/mita_project/actions/runs/51243957727) |
| Staging | **What will be released, since 2026-12-23 08:03 UTC**; every check from outside passed, the test accounts and the temporary key are gone (`evidence.md` §5) |
| Real ChatGPT, web and iPhone | **not checked**: `owner-steps.md` §1 |
| Public release | **not ready**: `owner-steps.md` §2; everything about it: `../../release/README.md` |

To go back: re-pin the staging service to
`3ba8ffe3f19c77c49cb1c719fbb89b76e6be2400`. The database is not touched.

## What changed

* **The US state can be forgotten alone**, on request (P-1b).
* **An account can be deleted.** Neither the app's button nor any other way
  worked once an expense was recorded.
* **The package names MITA's sign-in addresses.** OpenAI refuses it without.
* **A test keeps fresh accounts empty** of anything nobody said.

`only_this_month` was missing in ChatGPT because ChatGPT held an old copy of
the tools. The server was right and was not changed.

Why a long list of expenses is slow was measured, not changed.

## The release audit, area by area

| Area | On 2026-12-22 | Where |
|---|---|---|
| Privacy policy, deleting data | The code is ready: the state alone, the yearly income alone, the statistics, the whole account. **The policy itself is the owner's**: it has to be published, and it names periods for keeping data that nothing in the code carries out | `evidence.md` §1, §3; `owner-steps.md` §2, items 1–4 |
| US amounts by state and income | Ready. Estimates, and only for a state the person names. From 1 January 2027 they are marked "Provisional: in 2025 dollars"; from 2028 there are none until the data is rebuilt | `../release-2.12/us-economics.md` |
| Invented income and expenses | None found. A test keeps a fresh account empty | `evidence.md` §4 |
| The calendar and its buttons | Ready on a computer, in Chromium and WebKit. **Not checked in ChatGPT or on an iPhone** | `evidence.md` §5, §6 |
| One-time costs, month to month | Ready. December's winter tires stayed out of January on staging | `evidence.md` §2 |
| Sign-in, deleting an account | Ready. Deletion did not work and is fixed | `evidence.md` §3, §5 |
| Tool descriptions and annotations | Ready. 30 tools; every annotation is tested and has its written reason | `../review/annotation-justifications.md` |
| OpenAI's requirements | One blocker found and fixed: the package had no sign-in addresses. The rest is the owner's | `openai-recheck-2026-12-22.md` |
| Production and the way back | The plan is ready and rehearsed on a local copy. **Production itself has not been looked at since 2026-11-17** | `../../release/production-runbook.md`, `../../release/recovery.md` |

## Documents

| File | What is in it |
|---|---|
| `owner-steps.md` | **The one current list** of what only the owner can do, and the shortest way to the submission |
| `evidence.md` | Each fix before and after, with its tests; staging; CI |
| `performance.md` | Why 23 expenses took 14.3 s, whether it is safe, a proposal |
| `openai-recheck-2026-12-22.md` | OpenAI's requirements, read again |
