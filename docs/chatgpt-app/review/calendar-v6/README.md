# Calendar component v6 — local render checks (2026-12-07)

`ui://mita/financial-calendar-v6.html` (2.11 economic personalization,
`../../economic-personalization.md` §10). **Not ChatGPT.** The real component
in an iframe sandboxed with `allow-scripts` only under the MCP Apps
restrictive CSP (the host page of `scripts/mcp/calendar_widget_review.py`),
fed by the real tools in process on a local PostgreSQL transaction
(`tests_mcp/test_calendar_rendering.py::test_the_calendar_draws_mitas_suggestions_as_marks_and_lists`).
v5's renders are in `../calendar-v5/`.

## The month (fictional)

December 2026 in Bulgaria, Europe/Sofia, EUR, seen on **1 December**: income
800, one person, the recorded Eurostat responses of the test fixtures. The
user's records begin on 1 September; they bought groceries every Wednesday
and Saturday (€25.00) and ate out every Friday (€15.00) in September to
November. MITA's plan for December: groceries 216.67 from their own history
(26 purchase days ÷ 3 months → about 9 occasions), dining out 65.00 from
their Fridays; the other lines from official figures or MITA's generic
shares, with no date (nothing said, nothing recorded).

## The renders

| File | What it shows |
|---|---|
| `phone-390-inline.png` | The inline card: a teal dot beside every suggested date (Wednesdays, Fridays, Saturdays from today), the "≈17" average pill on every date as approved in 2.11, and one line under the grid: "Next suggested: Wed 2 Dec · Groceries €24.08; Fri 4 Dec · Dining out €16.25" |
| `desktop-suggested-date.png` | Fullscreen, Wednesday 2 December selected: "Suggested for this date — Groceries €24.08, from your own records (about 9 times a month)", "Suggestions, not purchases or limits: they change when you record spending.", the folded "No date yet: 7 budgets, €260.60", then the 2.11 detail unchanged |
| `phone-390-suggested-date.png` | The same date on a 390 px phone (WebKit): the suggestions first, then "Planned for this date — Nothing scheduled" and the average |
| `phone-320-suggested-date-dark.png` | 320 px, dark: nothing cut, the disclosure arrow on "No date yet" |

## What the test checks in every render

A mark exactly on the dates MITA sends a suggestion for (and only that
budget's under a category filter), every suggestion in the date's label with
every cent, the detail line by line equal to MITA's figures, a date without
one saying so, the folded list opening to each budget's held amount and its
question, no suggestion in a date's amount or in the exported image, no
overflow at 320 px, no console error, axe-core 4.10.2 WCAG 2.2 AA — Chromium
(1280 px, light and dark) and WebKit (390 px light, 320 px dark).

`test_a_re_paced_purchase_says_so_and_is_never_added`: "every Saturday,
about €50", €70 spent on the 5th — the 12th holds 30.00 in its cell and in
its suggestion ("on the days you named — €50.00 planned, re-paced to what is
left"), one figure per purchase.

## Open for the owner

The "≈" average stays on every date (approved in 2.11), so a suggested date
shows "≈17.49" in its cell and "Groceries €24.08" in its detail; and the
2.11 explanatory texts stay in full under the suggestions. Both are owner
decisions (`../../economic-personalization.md` §9).
