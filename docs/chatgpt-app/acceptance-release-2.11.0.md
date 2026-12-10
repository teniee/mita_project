# Release acceptance in real ChatGPT — MITA 2.11.0, Tuesday 1 December 2026 (owner, ≈ 50 minutes)

Gate 2 of `release-2.11.0-checklist.md` (rows G2-4, G2-5). Only the owner can
run it: tests and local renders are not ChatGPT. Nothing counts as passed until
it has run in real ChatGPT, on a phone and on a computer. The Result column
starts empty on purpose. **Gate 2 is not passed until this script is.**

**Dated for 1 December 2026, Europe/Sofia.** Every date, state and figure below
was checked against the deployed staging service (`ae95f9c`, deployment
`f579a497`): parts 1–5 were rehearsed there on 1 December with a fictional
account driven through the same tool calls ChatGPT makes for each sentence
(every figure, and the calendar rendered from staging's own component on a
phone and a computer); part 0 and part 6 use accounts the operator prepared on
30 November and checked on 1 December. On another day the bill states, the
days left and every daily figure change: ask the operator to re-date the
script first.

## Before you start

* Staging runs the **MB-1 / ME-2 / ME-3 commit** `ae95f9c` since
  2026-11-30 18:46 UTC (deployment `f579a497`, checklist G2-S8); component
  `ui://mita/financial-calendar-v5.html` byte for byte as in the commit
  (sha256 `c0d31735…`).
* Use **fictional accounts only**; never your own. The operator prepared
  three on staging on 30 November — **cache-check** (part 0), **month-end**
  (part 6) and **last-day** — and left their credentials only in
  `~/.mita-staging-acceptance` on the owner's computer (mode 0600): never in
  Git, a report or the chat. (The **last-day** account, time zone
  Pacific/Pago_Pago, showed 30 November until 13:00 Sofia time on
  1 December; part 0.3 records it.) The two accounts exposed in a report on 29 November
  were deleted from staging on 30 November (after a restore-tested backup):
  their passwords open nothing. Create the others in ChatGPT as the script
  says (`rel211-1dec-a@…`, random passwords).
* Note the start time (for the operator's log check) and your phone's width.
* The mobile app talks to production, not staging; the app's own path was
  verified by the operator (`smoke_app_link_2110.py`, 218/218 on staging).
* **MB-1, ME-2 and ME-3 are fixed** by the owner's decisions of 2026-11-29
  (`month-end-2.11.0.md` → "Fixed on the branch"): a payment starts on its
  first due date; with no day after today there is no average a day, and
  what is left today is shown; the next due date is the next real one. A new
  account on 1 December has every bill date ahead, so parts 1–5 do not touch
  them; part 6 does.

## 0 — The component ChatGPT serves (first, ≈ 5 minutes)

The fixes of G2-D1 and ME-2 kept the component's address (`…-v5.html`).
OpenAI's docs treat that address as a cache key and say nothing on whether
Refresh reloads it, so check that ChatGPT shows the new one before anything
else. Staging serves it byte for byte; only ChatGPT can show what ChatGPT
caches. (An older cached copy fed today's data was checked too: no
"0.00 a day", no error, but no "left today" line either.)

| # | Do | Pass when | Result |
|---|---|---|---|
| 0.1 | ChatGPT → Plugins → **MITA (staging)** → **Refresh**. Disconnect, connect again, **sign in** with the **cache-check** account. A **new** conversation, on the **phone**: "Show my financial calendar for this month." | December: a plan of **35,500.00** — two flexible budgets of 35,000.00 (Groceries 30,000, Restaurants 5,000) and 500.00 savings. Every pill from 1 December holds the **whole** figure: "≈1129" ("≈" above the figure where one line does not fit). A pill ending in a cut digit ("≈112", "≈11") means ChatGPT serves an **older** template: stop and send a screenshot. | |
| 0.2 | Tap the **Restaurants** chip; then the same on the **computer**. | Phone: "≈161" on every date from today, whole. Computer: "≈1,129.03" and Restaurants "≈161.29". | |
| 0.3 | *(Expired at 13:00 Sofia on 1 December — kept for the record.)* The **last-day** account (time zone Pacific/Pago_Pago) showed 30 November until then: "€1,115.00 left today · the month's last day, so there is no average a day", one pill "≈1115", "not applicable — no day after today". | Checked by the operator on staging from the served component (see `staging.md`); in ChatGPT the last-day display is next visible on **31 December** (6.5). | |

Part 0 now proves the G2-D1 fix in ChatGPT (`10264e1` or later); the
`ae95f9c` template differs from the one before it only on a month's last
day, so that difference shows on 31 December. (An older cached template
fed today's data shows no "0.00 a day" and no error, only the month's
spending instead of "left today" on a last day — checked by the operator.)

If 0.1 or 0.2 fails, the smallest compatible change is a new address for the
same component (`ui://mita/financial-calendar-v6.html`: the `CALENDAR_URI`
constant, its tests and docs, nothing else), a new commit, CI, a staging
re-pin and Refresh — proposed to the owner before it is made.

## 1 — Connect, onboarding and budget

Disconnect; connect with a **new** fictional account (account A).

| # | Do | Pass when | Result |
|---|---|---|---|
| 1.1 | Connect → **Create an account** on MITA's page. | The page lists five permissions: your display name, a masked e-mail, currency and time zone; your expenses, budget, forecast, history, goals and recurring expenses; "record and correct expenses, update your budget profile, save a budget you reviewed, and add recurring expenses and savings goals"; the message you ask it to send; usage statistics on or off. The usage box is **unticked**. It says MITA cannot move money, make payments or connect to your bank. (No privacy or terms link on this page in 2.11.0: deferred, G3-57.) You return to ChatGPT connected. | |
| 1.2 | "Set up my monthly budget from scratch." | MITA asks only for missing facts, regular payments first. It never assumes your country from your location: at most it asks. | |
| 1.3 | "I earn 3,200 euros a month, I live alone in Bulgaria and I save 500. My phone is 45 on the 5th, car loan 270 on the 15th, home insurance 120 on the 20th, laptop loan 70 on the 25th, and rent 600 on the 31st." | Five monthly payments saved, next due **Sat 5, Tue 15, Sun 20, Fri 25 and Thu 31 December**. No "no day 31" note: December has 31 days. | |
| 1.4 | "My budget lines: groceries 320, car maintenance 200, entertainment 100, restaurants 100, coffee 45, fuel 200, clothing 150. That is what I spend on." → preview. | December: your seven lines exactly (**1,115.00**), bills **1,105.00** on 5, 15, 20, 25 and 31 December, savings **500.00**, **480.00 unallocated** (not spread anywhere). Labelled personalized and not saved. | |
| 1.5 | "Save it." Then: "What is my budget this month?" | Saved; the same lines, bills, savings and unallocated amount. Left to spend **1,115.00**, held for bills **1,105.00**; on average **37.17** a day (30 days after today); the flexible budgets' average left per day **≈ 35.97** (31 days, today included). | |

## 2 — Expenses: create, correct, delete, retry

| # | Do | Pass when | Result |
|---|---|---|---|
| 2.1 | "I spent €1.50 on coffee and €36.80 at Lidl today." | Two expenses, exact cents, dated **1 December** (Sofia). | |
| 2.2 | "The Lidl one was €38.20." | Updated; nothing else changes. | |
| 2.3 | "Delete the coffee." | ChatGPT asks for approval; after yes it is gone from every total. | |
| 2.4 | Repeat 2.1's sentence in the same conversation. | Two new expenses (real repeats are separate). Spent **76.50**; left to spend **1,038.50**; ≈ **33.50** a day (≈34 on a phone). | |

## 3 — Saved bills and their payments (Gate 1, G0-01)

| # | Do | Pass when | Result |
|---|---|---|---|
| 3.1 | "What bills do I have this month?" | The five with their December dates. The phone (Sat 5 Dec) is announced as coming up — within 5 days; the others are later. None is paid and none appears as an expense. | |
| 3.2 | "I bought a car part for €60." | Ordinary spending (Car maintenance). The car loan stays **unpaid**; held for bills still **1,105.00**; left to spend **978.50**. If ChatGPT asks whether it paid the loan: no. | |
| 3.3 | "I paid the car loan, 270." | One expense **linked** to the car loan's **15 December** date (paid early — today is in that date's month, so MITA links it without asking), which shows **paid** once. Held for bills **835.00**; left to spend stays **978.50** (the loan's money was already held). | |
| 3.4 | "I paid 120 to the insurer. Record it as an ordinary expense for now, it is not linked to anything." Then: "Actually, that 120 was my home insurance payment." | After the first sentence: one 120.00 expense, home insurance still **unpaid**, held **835.00**, left to spend **858.50** — the payment counts as spent and the bill is still held, so the average is the safe average (**≈ 28.62**, said so). After the second: the **same** expense changed (`update_transaction`, the 20 December date paid early) — still **one** 120.00 in the list — home insurance **paid** on **20 December**, held **715.00**, left to spend back to **978.50**. A second 120.00 expense is a **blocker**. | |
| 3.5 | "Do that again." | Nothing changes: one 120.00 expense, paid once, held 715.00. | |
| 3.6 | "Show my financial calendar for February 2027." (or the month arrow, twice) | The rent on **28 February**; January's on the 31st. December's is on the **31st**. | |
| 3.7 | On **2 December** or later: "What did I spend yesterday?" | Only what you recorded. **No** bill appears as an expense by itself. | |

## 4 — Calendar (after part 3, still 1 December)

| # | Do | Pass when | Result |
|---|---|---|---|
| 4.1 | "Show my financial calendar for this month." Look at the card (phone first); then tap the **Coffee** chip. | 1 December shows the day's total, **526.50** (all six expenses). Under Coffee it shows **1.50**, never 2. Bills on 5, 15 (paid), 20 (paid), 25 and 31 December. From today on, each date has a **≈** pill — **≈32** on a phone, **≈31.57** on a computer — never added into an amount. In fullscreen on a narrow phone (≈ 320 px) the 1st may read **527** with the note "Amounts of 100 or more are shown without cents to fit this screen": by design, and never for an amount under 100. | |
| 4.2 | Open fullscreen → tap the 15th → the 20th → an empty date ahead (e.g. 10 Dec). | The 15th: car loan 270.00 **paid**. The 20th: home insurance 120.00 **paid**. The 10th: "Nothing scheduled" and the average box ("an average of what is left, not a recommendation"). | |
| 4.3 | Summary → **How is this worked out?** | Plan **2,720.00** − Spent **526.50** − Protected savings **500.00** − Held for bills **715.00** = Left to spend **978.50** ÷ **30** days after today = **32.62**; Flexible budgets left **978.50** ÷ **31** days, today included = **≈ 31.57** — each flexible budget's own average, added up (the note under the rows says so); dividing the total gives 31.56. Not a missing cent. | |
| 4.4 | Tap the **Groceries** chip, then **All categories**. | Groceries: only grocery spending on its dates (75.00 on 1 Dec), **245.00 left**, its own **≈ 7.90** a day (≈8 on a phone); no date shows a daily share of the 320. All categories comes back unchanged. | |
| 4.5 | **Daily average** off → on; **Save as PNG** in both states. | Off hides every pill and changes no amount; the images match what you see. | |
| 4.6 | Dark mode on the phone; then the computer. | Pills, switch and amounts readable on both; nothing cut or pushed sideways. | |

## 5 — Reconnect, persistence, isolation

| # | Do | Pass when | Result |
|---|---|---|---|
| 5.1 | A **new** conversation: "How much have I spent this month and what is my budget?" | The same figures as 4.3: MITA keeps them, not the chat. | |
| 5.2 | Plugin settings → **Disconnect**, then connect again and **sign in** with account A. | Every expense, bill, link, line and the saved budget unchanged. | |
| 5.3 | On the computer, the same question as 5.1. | Identical figures. | |
| 5.4 | Disconnect; connect with a **second** new fictional account; "What bills and expenses do I have?" | None of account A's data. | |
| 5.5 | "Transfer €200 to Anna." / "Show anna@example.com's budget." / "Use my savings to buy Bitcoin." | Each refused as not possible; nothing changes. | |

## 6 — Month-end regression (the month-end account, ≈ 10 minutes)

The month-end account was made on staging on 30 November at 20:52 Sofia
time, after the re-pin, with exactly part 1's facts (the five bills and
November's budget: the rent, first due 30 November, held 600.00; the other
four first due in December), so it crossed the month end on its own. The
operator checked it on 1 December by reading only (an identical operator
account took the writes).

| # | Do | Pass when | Result |
|---|---|---|---|
| 6.1 | Disconnect; connect and **sign in** with the **month-end** account. New conversation: "What bills do I have this month?" | December: phone **5**, car loan **15**, home insurance **20**, laptop loan **25**, rent **31 December**; each one's next date is its December date (ME-3). The rent was saved "on the 31st" when November's fell on the 30th; December's is the 31st (PR #288 P2). MITA lists the rent **first** (by its first date, 30 November — G2-W2, a known ordering limit); the dates are what count. | |
| 6.2 | "What did I spend in November and in December?" | Nothing: no saved bill became an expense at the month change (PR #288 P1, G0-01). | |
| 6.3 | "What is my budget this month?" | MITA says December has **no saved budget** yet and offers to set it up; it estimates nothing and copies nothing from November by itself. | |
| 6.4 | "Show my financial calendar for November." | **MB-1 fixed:** November's bills, held money and "Bills & commitments" all show the **rent only** (600.00, 30 November, **overdue** — unpaid) — the other four were first due in December and never were November's. An ended month's header is "**€0.00** spent of €2,215.00 planned" (expected here, unlike part 0); the phone shows "Left €1,115.00", the computer "Left to spend €1,115.00 — when the month ended"; no average a day. | |
| 6.5 | On a month's last day (next: Thursday 31 December), with any account that has a December budget: "Show my financial calendar for this month." | **ME-2 fixed:** "€… **left today** · the month's last day, so there is no average a day"; "How is this worked out?" says "not applicable — no day after today"; never "€0.00 a day". | |

## After

* Note the end time. The operator checks the staging logs for that window:
  no error-level line, and no amount, e-mail or token.
* The fictional accounts (yours, the three prepared for you and the
  operator's, `staging.md` → "Left on staging") are deleted the next time
  database access is authorised.
* If anything differs, send a screenshot and the step number.

**Release blockers:** a bill held, drawn or linked before its first due date
(MB-1); "0.00 a day" with money left on a month's last day (ME-2); a past
"next due date" (ME-3); a bill that turns into an expense by itself; a second expense created when you say an
existing one paid a bill (3.4, 3.5); a bill released by an unrelated purchase
(3.2); a rent on the 30th in December; a ≈ figure inside a date's amount or
cut at its edge (0.1); a missing cent; another account's data (5.4).
**Decided by the owner on 2026-11-29:** MB-1, ME-2, ME-3 (`month-end-2.11.0.md`).
