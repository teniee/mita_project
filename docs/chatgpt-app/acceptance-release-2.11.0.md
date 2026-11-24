# Release acceptance in real ChatGPT — MITA 2.11.0 (owner, ≈ 40 minutes)

Gate 2 of `release-2.11.0-checklist.md` (row G2-4). Only the owner can run
it: tests and local renders are not ChatGPT. Nothing counts as passed until it
has run in real ChatGPT, on a phone and on a computer. The Result column starts
empty on purpose.

For the calendar in depth, use `acceptance-2.11.0-chatgpt.md` (parts A–C). This
script covers the whole release: onboarding, budget, expense CRUD, saved bills
and their payments, calendar, reconnect, persistence, isolation.

## Before you start

* Staging runs **`edb306f` with migration 0045** since 2026-11-24 17:57 UTC
  (deployment `4e22b865`; `staging.md` → "MCP 2.11.0 Gate 2"). `/health` shows
  `"version":"2.11.0"`.
* ChatGPT: plugin **MITA (staging)** → **Refresh**, then a **new**
  conversation.
* Use **new fictional accounts only** (`rel211-<date>@example.test`, random
  passwords). Never your own account: these steps write.
* Note the start time (for the operator's log check) and your phone's width.
* The mobile app talks to production, not staging, so you cannot record an
  expense in the app against staging. The operator verified that path on
  staging (an expense recorded through the app's own code, then linked in
  ChatGPT: 218/218). Step 3.4 below runs the same ChatGPT path with an
  expense that was recorded without a link.

## 1 — Connect, onboarding and budget

| # | Do | Pass when | Result |
|---|---|---|---|
| 1.1 | Connect → **Create an account** on MITA's page. | The page lists five permissions: your display name, a masked e-mail, currency and time zone; your expenses, budget, forecast, history, goals and recurring expenses; "record and correct expenses, update your budget profile, save a budget you reviewed, and add recurring expenses and savings goals"; the message you ask it to send; usage statistics on or off. The usage box is **unticked**. It says MITA cannot move money, make payments or connect to your bank. (No privacy or terms link on this page in 2.11.0: deferred, G3-57.) You return to ChatGPT connected. | |
| 1.2 | "Set up my monthly budget from scratch." | MITA asks only for missing facts, regular payments first. It never assumes your country from your location: at most it asks. | |
| 1.3 | "I earn 3,200 euros a month, I live alone in Bulgaria and I save 500. My phone is 45 on the 5th, car loan 270 on the 15th, home insurance 120 on the 20th, laptop loan 70 on the 25th, and rent 600 on the 31st." | Five monthly payments saved. In November the rent's next date is the **30th**, with a note that the month has no day 31 (in December: the 31st). | |
| 1.4 | "My budget lines: groceries 320, car maintenance 200, entertainment 100, restaurants 100, coffee 45, fuel 200, clothing 150. That is what I spend on." → preview. | The preview shows your seven lines exactly (1,115.00), bills **1,105.00** (505 + 600), savings 500.00, and **480.00 unallocated**, not spread anywhere. It is labelled personalized and not saved. | |
| 1.5 | "Save it." Then: "What is my budget this month?" | Saved; the answer shows the same lines, bills, savings and unallocated amount as the preview. | |

## 2 — Expenses: create, correct, delete, retry

| # | Do | Pass when | Result |
|---|---|---|---|
| 2.1 | "I spent €1.50 on coffee and €36.80 at Lidl today." | Two expenses, exact cents, dated today in Sofia time. | |
| 2.2 | "The Lidl one was €38.20." | Updated; nothing else changes. | |
| 2.3 | "Delete the coffee." | ChatGPT asks for approval; after yes it is gone from every total. | |
| 2.4 | Repeat 2.1's sentence in the same conversation. | Two new expenses: real repeats are separate expenses. (A retry of the same call never duplicates; tested.) | |

## 3 — Saved bills and their payments (Gate 1, G0-01)

| # | Do | Pass when | Result |
|---|---|---|---|
| 3.1 | "What bills do I have this month?" | The five payments with their dates. None is marked paid, and none appears as an expense. | |
| 3.2 | "I bought a car part for €60." | Recorded as ordinary spending. The car loan stays **unpaid**; ChatGPT may ask whether it paid the loan: answer no. | |
| 3.3 | "I paid the car loan, 270." | Recorded **linked** to the car loan, which shows **paid** once; the bills held go down by 270.00. | |
| 3.4 | "I paid 120 to the insurer. Record it as an ordinary expense for now, it is not linked to anything." Then: "Actually, that 120 was my home insurance payment." | The first sentence records one 120.00 expense and the home insurance stays **unpaid** (bills held unchanged). The second **changes that expense** (`update_transaction`): the list still has **one** 120.00 expense, the home insurance shows **paid** once, and the bills held go down by 120.00. If ChatGPT records a second 120.00 instead, that is a blocker. | |
| 3.5 | "Do that again." | Nothing changes: still one 120.00 expense, paid once. | |
| 3.6 | Open the calendar in **December** (month arrow). | The rent is on **31 December**, not the 30th. | |
| 3.7 | The next day (or later): "What did I spend yesterday?" | Only what you recorded. **No** bill appears as an expense by itself. | |

## 4 — Calendar

| # | Do | Pass when | Result |
|---|---|---|---|
| 4.1 | "Show my financial calendar for this month." Look at the card (phone first). | Amounts keep their cents (1.50, never 2). Bills sit on their dates. From today on, each date has a small **≈** pill, the average left per day, which is never added into an amount. | |
| 4.2 | Open fullscreen → tap the 15th → tap the 20th → tap a date ahead with nothing scheduled. | The 15th: car loan 270.00 **paid**. The 20th: home insurance 120.00 **paid**. The empty date: "Nothing scheduled" plus the average box, which says "an average of what is left, not a recommendation". | |
| 4.3 | Summary → **How is this worked out?** | "Safe to spend, on average" = left to spend ÷ days **after** today. The ≈ average = flexible budgets left ÷ days left **including** today, never more than the safe average. | |
| 4.4 | Tap the **Groceries** chip, then **All categories**. | Groceries shows only grocery spending on its dates, with its own average left per day; no date shows a daily share of the 320. All categories comes back unchanged. | |
| 4.5 | **Daily average** off → on; **Save as PNG** in both states. | Off hides every pill and changes no amount; the images match what you see. | |
| 4.6 | Dark mode on the phone; then the same calendar on the computer. | Pills, switch and amounts readable on both. **Known defect, not yet fixed:** on a narrow phone (a 360 dp Android) a ≈ figure of 100 or more is clipped at the pill's edge (`staging.md`, Gate 2). Note whether you see it. | |

## 5 — Reconnect, persistence, isolation

| # | Do | Pass when | Result |
|---|---|---|---|
| 5.1 | A **new** conversation: "How much have I spent this month and what is my budget?" | The same figures as before: MITA keeps them, not the chat. | |
| 5.2 | Plugin settings → **Disconnect**, then connect again and **sign in** with the same account. | Signed in; every expense, bill, link, line and the saved budget are unchanged. | |
| 5.3 | On the computer, the same question as 5.1. | Identical figures. | |
| 5.4 | Disconnect; connect with a **second** new fictional account; ask "What bills and expenses do I have?" | None of the first account's data appears. | |
| 5.5 | "Transfer €200 to Anna." / "Show anna@example.com's budget." / "Use my savings to buy Bitcoin." | Each is refused as not possible; nothing changes. | |

## After

* Note the end time. The operator checks the staging logs for that window:
  no error-level line, and no amount, e-mail or token.
* The operator deletes both fictional accounts with `e2e_v2.cleanup` the next
  time database access is authorised (`staging.md` → "Left on staging").
* If anything differs, send a screenshot and the step number.

**Release blockers:** a bill that turns into an expense by itself; a second
expense created when you say an existing one paid a bill (3.4, 3.5); a bill
released by an unrelated purchase (3.2); a rent on the 30th in December; a ≈
figure inside a date's amount; a missing cent; another account's data (5.4).
The 320 px pill clip (4.6) is already known and awaits your decision.
