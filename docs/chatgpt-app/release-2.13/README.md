# MITA 2.13.0 — the calendar's new layout, and a preview that explains only what changed

> Followed by 2.13.1 on the same day, on staging since 11:10 UTC:
> `../release-2.13.1/README.md`.

Owner brief of 2026-12-22. Branch `feat/chatgpt-release-2.12`, draft PR
[#289](https://github.com/teniee/mita_project/pull/289), stacked on #288. No
migration. The product text is US English and the amounts are in dollars.

## Status by layer (2026-12-22)

| Layer | Status |
|---|---|
| Candidate | **`374da23aa745df435c4a4422a5abb23f926fbc6b`**, the last commit with code. Later commits change documents only and ship the same build (`paths-ignore`; the image copies only `app/` and the lock) |
| Local | **PASS**: 1,294 tests, 26 of them drawn in Chromium and WebKit with axe; every tool over HTTP; the update from 2.12.0 and the way back |
| CI on that exact commit | **GREEN**: [run 50989038770](https://github.com/teniee/mita_project/actions/runs/50989038770), finished 2026-12-22 07:05 UTC: Backend 1,350 passed; MCP security gate 254; full MCP suite with the rendered calendar 1,294 passed, none skipped; the image built and driven end to end in a container; Mobile 663 passed, 3 skipped |
| Staging | **PASS**: 2.13.0 since 2026-12-22 07:07 UTC, deployment `531b7c3b-ff70-4acc-a1ae-7f0cbea2b111`. Every check from outside passed. The test accounts and the temporary key are gone (`evidence-matrix.md` §6) |
| Real ChatGPT, web and iPhone | **NOT RUN**: `owner-steps.md` §1 and §2 |
| Public release | **NOT READY**: the open items are in `owner-steps.md` §3 |

To go back: re-pin the staging service to
`e17c252d949e91d646e8c62d935b3c81a550b32e` (2.12.0). The schema is the same,
0047, so the database is not touched.

## What changed

**The calendar (component v9, `ui://mita/financial-calendar-v9.html`).** The
owner's concept, with the logo and colours from the Figma brand file. In the
chat, from top to bottom:

* the month and the way back to today;
* one figure, "Left to spend this month";
* one strip: Spent, Held for bills, Savings;
* a shortage or an urgent bill, when there is one;
* the whole month, with a mark for what each date holds;
* two suggestions and "View all N suggestions", or the day of the date that
  was picked.

At 390 px the month now ends 462 px down the card. In 2.12 it ended at
1,416 px. In the open calendar each purchase is listed once. Nothing is cut at
any width from 320 to 1280 px.

**The preview explains only what the plans show.** A change of schedule is
named line by line (`schedule_changes`). Bills are mentioned only when a
bill's own dates moved.

**One purchase, one line.** The user's own line speaks for the MITA lines it
replaces, on every surface, and the later choice wins.

**A new month shows what it continues.** The user's lines are listed with
their amounts, never scaled, with one question about the unclear ones.
"Just this once" keeps a cost in its month.

**Also:** a savings goal that does not fit is refused with the amount that is
missing, as in 2.12, and the release smoke now checks the owner's own example
(5,200 / 5,000 / 500: 300.00 over, the goal unchanged).

## Documents

| File | What is in it |
|---|---|
| `defects.md` | Each confirmed defect, before and after, with its test; what was already right; what is disputed; storage |
| `evidence-matrix.md` | Every check of the brief: local, CI, staging |
| `owner-steps.md` | The acceptance script for the web and iPhone, and what is left before the public release |
| `../review/calendar-v9/` | Pictures before and after (fictional data, not ChatGPT) |
| `../release-2.12/` | 2.12's record: periods, US figures, privacy, the review of 2.12 |
