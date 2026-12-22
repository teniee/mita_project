# Calendar component v8 — local render checks (2026-12-19)

`ui://mita/financial-calendar-v8.html` (MITA 2.12.0). **Not ChatGPT.** The
real component in an iframe sandboxed with `allow-scripts` only under the MCP
Apps restrictive CSP (the host page of `scripts/mcp/calendar_widget_review.py`
— its yellow banner says so), fed by MITA's real tools in process on a local
PostgreSQL transaction; fictional accounts only. axe-core 4.10.2 (WCAG 2.2 AA)
passed on every render. Images reduced to 256 colours for the repository.
v6's renders are in `../calendar-v6/`.

## A household in California (USD) — `test_a_us_household_sees_dollars_and_us_dates`

December 2026, seen on **Tuesday, December 1** (02:00 in Los Angeles): take-home
$5,200, one person, savings $500, California, $78,000 a year before tax; their
own lines Fuel $200 and Groceries $400; nothing said about when they buy.

| File | What it shows |
|---|---|
| `us-periods-inline-phone-390-light.png` | "$2,277.40 left to spend this month after bills and savings"; today's box: each period open today with what is left and "MITA suggests · … for the period · until Mon, Dec 7"; Dining out $204.00 and Clothing $85.00 (U.S. households, California prices, one person); Fuel $50.00 of four weekly periods |
| `us-periods-inline-phone-320-dark.png` | The same at 320 px, dark: nothing cut |
| `us-periods-desktop-1280-light.png` | Fullscreen, Thursday Dec 10 picked: "Periods this date is in", each with what is left |
| `us-periods-phone-320-dark.png` | The picked date on a 320 px phone, dark |

The test also checks: no "€" on any screen; the exported PNG draws "$" and
never a period; a period is never a date's amount.

## Other states (fictional EU fixtures kept from 2.11, same component)

| File | What it shows | Test |
|---|---|---|
| `focus-date-phone-390-dark.png` | "Show my calendar for the 12th": opens on that day (Saturday, December 12: Fuel €30.00 "on the days you named — €50.00 planned, re-paced to what is left", and the periods that date is in) | `test_two_calendars_a_date_asked_about_and_an_earlier_template` |
| `focus-date-desktop-1280-light.png` | The same, desktop; a second calendar in the same chat keeps its own state | same |
| `earlier-v7-template-320.png` | A v7 template ChatGPT may still hold in its cache, fed today's data: the right figures, no error — in v7's own date style ("Today 7 Dec") and without periods | same |
| `desktop-empty-dates.png` | A month with nothing recorded and nothing scheduled | `test_the_rendered_calendar_keeps_activity_and_guidance_apart` |
| `desktop-filter-restaurants.png` | One category filtered | same |
| `exported-month.png` | "Save as PNG": the month as an image | same |

## Resolved on 2026-12-20 (finish brief, §1 and §3)

The 2026-12-19 renders showed the fold under today's box reading "No date
yet: 9 budgets, $2,277.40" while every one of those budgets had periods —
the same money twice. Since 2026-12-20 "No date yet" folds only money shown
nowhere else (`placedElsewhere` in the component; the chat's
`today_summary` follows the same rule), and a plan begun mid-month says the
money held for dates before it began as the chat does. Renders of that
state, from the rendered tests on the candidate's tree (fictional accounts):

| File | What it shows | Test |
|---|---|---|
| `agree-dec1-inline-1280-light.png` | Dec 1, California, Fuel $200 with no days named: today's box "Fuel · Dec 1 – Dec 7 · $50.00 left · MITA suggests … · monthly limit $200.00", why nothing is dated, the next periods; only the reserves under "No date yet"; no amount a day | `test_the_calendar_says_what_the_chat_says` |
| `agree-fuel-inline-320-dark.png` | The same filtered to Fuel and opened on Dec 10, 320 px, dark | same |
| `before-start-inline-1280-light.png` | Dec 18, Fuel "four times a month" saved that day: the Today note "Fuel: this month's plan began on Dec 18, after 2 of its 4 purchase dates (Dec 4 and Dec 12) … $100.00 is held for them …" | `test_a_plan_begun_mid_month_says_what_the_chat_asks` |
| `before-start-inline-320-dark.png` | The same at 320 px, dark | same |
| `recorded-inline-1280-light.png` | After the two earlier purchases are recorded: the note is gone | same |
