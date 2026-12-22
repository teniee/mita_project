# MITA 2.13.1 — a state that can be forgotten, an account that can be deleted

Owner brief of 2026-12-22 (the second of that day). Branch
`feat/chatgpt-release-2.12`, draft PR
[#289](https://github.com/teniee/mita_project/pull/289), stacked on #288. No
migration, no change to the calendar or the budget engine.

## Status

| | |
|---|---|
| Tests, CI | not finished yet |
| Staging | not deployed yet: it runs 2.13.0 (`374da23a`) |
| Real ChatGPT, web and iPhone | **not checked**: `owner-steps.md` §1 |
| Public release | **not ready**: `owner-steps.md` §2 |

To go back: re-pin the staging service to
`374da23aa745df435c4a4422a5abb23f926fbc6b` (2.13.0). The database is not
touched.

## What changed

* **The US state can be forgotten alone**, on request (P-1b).
* **An account can be deleted.** Neither the app's button nor any other way
  worked once an expense was recorded.
* **The package names MITA's sign-in addresses.** OpenAI refuses it without.
* **A test keeps fresh accounts empty** of anything nobody said.

`only_this_month` was missing in ChatGPT because ChatGPT held an old copy of
the tools. The server was right and was not changed.

Why a long list of expenses is slow was measured, not changed.

## Documents

| File | What is in it |
|---|---|
| `owner-steps.md` | **The one current list** of what only the owner can do, and the shortest way to the submission |
| `evidence.md` | Each fix before and after, with its tests; staging; CI |
| `performance.md` | Why 23 expenses took 14.3 s, whether it is safe, a proposal |
| `openai-recheck-2026-12-22.md` | OpenAI's requirements, read again |
