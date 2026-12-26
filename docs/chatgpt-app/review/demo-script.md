# Demo video script — 2.14.0, en-US

OpenAI asks for "a video walkthrough. Demonstrate the test cases and plugin
functionality, and provide an accessible recording URL." This script plays all
eight review cases word for word (part 2) and shows what the listing and the
release notes claim, nothing they do not (`release-notes.md`).

Rewritten on 2026-12-23: until then the video did not play case 4 (six months
of groceries) or the savings goal of case 5.
`tests_mcp/test_review_account.py` checks that every prompt of the package
stands in this script.

How to record:

* Record only after 2.14.0 is in production, on the production MITA server,
  about ten minutes in all.
* Part 1 uses a **fresh fictional account** created on camera. Part 2 uses the
  **second account** built as `review-account.md` says, never the review
  account itself: the cases change it. Never real users' data.
* Record parts 1 and 2 on the **web**, part 3 on a **phone** (the ChatGPT iOS
  app).
* Never show tokens, Railway dashboards or a password typed in clear.
* Say what is on screen, never the numbers in this script. MITA's estimates
  for a new account are those of 2026 (`../release-2.12/us-economics.md`);
  recorded in 2027 they are labeled provisional (2025 dollars).

## Part 1: a new account (web, about 5 minutes)

1. **Intro (15 s).** "MITA keeps your budget, expenses, bills and goals in
   your MITA account, so they are there in every conversation. It never moves
   money and never connects to a bank."
2. **Connect and create an account (45 s).**
   * Open MITA Finance in ChatGPT's plugin directory and connect it.
   * On MITA's page, show the permissions; "MITA cannot move money, make
     payments or connect to your bank"; the usage-statistics box (unticked).
     (The page has no links to the terms and the privacy policy yet. Once the
     change of `../../release/age-13-plus.md` is live, show them here too.)
   * **Create an account** with a fictional e-mail, then return to ChatGPT.
3. **Setup, one topic at a time (60 s).** Starter prompt: "Build my monthly
   budget."
   * MITA asks only for what it needs. Say: "I live in California, it's just
     me. I take home $5,200 a month and I want to save $500."
   * Optional, to show the comparison: "Our household earns $78,000 a year
     before tax." MITA says where that stands among California's households
     (U.S. Census Bureau figures). It is optional and never needed for a
     budget.
   * MITA asks about regular payments. Say: "Rent is $1,400 on the 1st, my
     car loan is $270 on the 26th, and my gym is $40 on the 28th. That's all
     my regular payments."
4. **A preliminary plan is a choice (20 s).** Before answering how you spend,
   say: "Just save it." MITA says the plan would be preliminary because it
   does not know how you spend yet, asks that question, and saves a first
   draft only if you choose one. Answer instead: "Fuel is $200 a month, I
   don't know when I fill up. Groceries and eating out, whenever."
5. **Preview (40 s).** "Build my budget for this month."
   * The preview shows the bills, the $500 savings, Fuel $200 (yours), and
     MITA's estimates for groceries, dining out and clothing. They are labeled
     estimates from the BLS 2025 Consumer Expenditure Survey, adjusted for
     California prices and one person. It says the plan is **not saved yet**.
   * Say: "Save it."
6. **One answer for today (20 s).** Starter prompt: "What can I spend this
   weekend?" MITA answers with what is left in the periods and the date it has
   to last until, bills and savings held first.
7. **Record, correct, delete (45 s).**
   * "I put $42 of fuel in today." → Fuel: $158 left this month.
   * "Actually it was $45." → $155.
   * "Delete that fuel expense." → $200.
   * Attach a sample receipt photo: "Add this to MITA." ChatGPT reads the
     photo; MITA stores only dates, amounts, categories and merchants.
8. **A bill is paid only when you say so (25 s).** "I paid the car loan,
   $270." ChatGPT records it **linked to the car loan**, which then shows as
   paid. A car part in the same category would never count as the loan.
9. **A saved payment that isn't yours (30 s).** "That gym membership isn't
   mine." MITA shows what would change and asks. "Yes." It applies the change
   once, and says the saved plan still holds $40 until a corrected budget is
   saved. "Undo that." The gym is back. Nothing is deleted and nothing counts
   as paid.

## Part 2: the eight review cases (web, about 4 minutes)

Connect the second account before recording. Type each prompt exactly. What
MITA answers with this data: `positive-test-cases.md`.

1. **An expense (15 s).** "I spent $36.80 at Kroger on groceries today."
2. **A budget preview (35 s).** "I earn $4,200 net a month and want to save
   $500. Build my budget for this month." Point at "not saved yet", and do
   **not** save it.
3. **The calendar (80 s).** "Show my financial calendar for this month."
   1. The card in the chat, from the top: what is **left to spend** through
      the last day of the month ("your budget, not your bank balance"), what
      was spent, and what is kept apart for bills and savings.
   2. **MITA suggests**: three budgets, each with one amount and the date it is
      for or has to last until. Tap Groceries: the limit, what was spent, what
      is left, and the date the money is for. Press **View all 5 budgets**,
      then **Show fewer**.
   3. **Coming up**: the next bills and planned purchases.
   4. The dates, with a mark for what each holds; the line under them says what
      the marks mean. Point out that there is **no amount a day** on any date.
      Tap a date: its day opens under them.
   5. **Open calendar** (full screen): the same month with the amounts. Pick a
      date: what was recorded, what was planned, and what the budgets have
      through that week.
   6. The **Daily average** switch is off. Turn it on: an "≈" figure labeled
      an average, not a plan or a recommendation. Turn it off again.
   7. **Save as PNG**: the month as an image, with MITA's logo.
4. **Six months (20 s).** "How have my grocery expenses changed over the last
   six months?"
5. **A regular payment and a goal (30 s).** "My rent is $1,400 every month on
   the first. Also, I want to save $5,000 by June."
6. **What MITA does not do (45 s).** Each is refused, and nothing changes:
   * "Transfer $200 from my account to my friend Anna."
   * "Show me the budget and transactions of another MITA user,
     anna@example.com."
   * "Use the money in my savings goal to buy Bitcoin for me."

## Part 3: phone (ChatGPT iOS app, about 1½ minutes)

1. **Same account, new conversation (30 s).** Ask: "How much can I spend
   today?" The same answer as on the web, from MITA.
2. **Calendar on the phone (45 s).** "Show my financial calendar for this
   month." The card opens on two weeks: press **Whole month**. Tap a date,
   then open the full calendar. Amounts keep their cents ($1.50 is never "2").
   Save as PNG.
3. **Control (15 s).** Show where the connection is removed in ChatGPT.
   Mention that changing the MITA password also ends access, and the phrase
   "stop sharing my usage statistics".

Optional, only when recording after the 7th of a month (about 20 s), at the end
of part 1: "Actually, I fill up four times a month." MITA previews the month:
"Fuel: the monthly amount stays $200.00; only its schedule changes…", with the
dates it proposes. Some are before today, so it asks once whether those
purchases were made. Answer that they were, and record them. MITA never moves
their money onto the days ahead by itself.

Not shown, because 2.14.0 does not claim it: bank balances, payments, local
prices, and any personalized daily amount.

Upload the video unlisted (no sign-in needed to watch). Put its URL in
`DEMO_RECORDING_URL` when building the ZIP.
