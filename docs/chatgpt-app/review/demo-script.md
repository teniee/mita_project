# Demo video script (reviewer-accessible URL required) — 2.13.1, en-US

OpenAI's review needs "a demo-recording URL that shows the main use cases and
tools across supported platforms". This script shows what the 2.13.1 listing
and release notes claim (`release-notes.md`), and nothing they do not.
Rewritten on 2026-12-20 for the US launch (owner briefs 2026-12-19 and
2026-12-20): en-US, US dollars, a fictional California household. Updated on
2026-12-22 for 2.13.0's calendar.

How to record:

* Record only after 2.13.1 is in production, on the production MITA server.
  Use a **fresh fictional account** created on camera, or the review account
  (`review-account.md`). Never real users' data.
* Record on the **web** and on a **phone** (the ChatGPT iOS app), about 8
  minutes in all.
* Never show tokens, Railway dashboards or a password typed in clear.
* The amounts below are those MITA gives for this household in 2026
  (`../release-2.12/us-economics.md`). Recorded in 2027 the same estimates
  are labeled provisional (2025 dollars); from 2028 MITA says it has none.
  Say what is on screen, never these numbers from the script.

## Web (chatgpt.com) — about 6 minutes

1. **Intro (15 s).** "MITA keeps your budget, expenses, bills and goals in
   your MITA account, so they are there in every conversation. It never
   moves money and never connects to a bank."
2. **Connect and create an account (45 s).**
   * Open MITA Finance from ChatGPT's app directory → Connect.
   * On MITA's page, show the permissions; "MITA cannot move money, make
     payments or connect to your bank"; the privacy policy and terms links;
     the usage-statistics box (unticked).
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
     car loan is $270 on the 26th, and my gym is $40 on the 28th. That's
     all my regular payments."
4. **A preliminary plan is a choice (20 s).** Before answering how you
   spend, say: "Just save it." MITA says the plan would be preliminary
   because it does not know how you spend yet, asks that question, and saves
   a first draft only if you choose one. Answer instead: "Fuel is $200 a
   month, I don't know when I fill up. Groceries and eating out, whenever."
5. **Preview (40 s).** "Build my budget for this month."
   * The preview shows the bills, the $500 savings, Fuel $200 (yours), and
     MITA's estimates for groceries, dining out and clothing. They are
     labeled estimates from the BLS 2025 Consumer Expenditure Survey,
     adjusted for California prices and one person. It says the plan is
     **not saved yet**.
   * Say: "Save it."
6. **Calendar (75 s).** Starter prompt: "Show my financial calendar for
   this month."
   1. The card in the chat, from the top: the month, "Left to spend this
      month", one strip with Spent, Held for bills and Savings, then the
      **whole month**. Each date has a mark for what it holds, and the line
      under the month says what the marks mean.
   2. Under the month, two suggestions with the date they have to last
      until. For example: "Through Dec 7", "Fuel, $200 monthly limit, $50.00
      left". Press **View all … suggestions**, then **Show fewer**.
   3. Point out that there is **no amount a day** on any date. A budget with
      no days named is split into periods that MITA labels "MITA suggests".
   4. Tap a date: its day opens under the month, in place of the
      suggestions.
   5. **Open calendar** (fullscreen): the same month with the amounts. Pick
      a date: what was recorded, each purchase once, and the periods it is
      in.
   6. The **Daily average** switch is off. Turn it on: an "≈" figure labeled
      an average, not a plan or a recommendation. Turn it off again.
   7. **Save as PNG**: the month as an image, with MITA's logo.
7. **One answer for today (20 s).** Ask: "How much can I spend today?" MITA
   answers with what is left in today's periods and the date it has to last
   until, bills and savings held first.
8. **Record, correct, delete (45 s).**
   * "I put $42 of fuel in today." → Fuel: $158 left this month.
   * "Actually it was $45." → $155.
   * "Delete that fuel expense." → $200.
   * Attach a sample receipt photo: "Add this to MITA." ChatGPT reads the
     photo; MITA stores only dates, amounts, categories and merchants.
9. **A bill is paid only when you say so (25 s).** "I paid the car loan,
   $270." ChatGPT records it **linked to the car loan**, which then shows as
   paid. A car part in the same category would never count as the loan.
10. **A saved payment that isn't yours (30 s).** "That gym membership isn't
    mine." MITA shows what would change and asks. "Yes." It applies the
    change once, and says the saved plan still holds $40 until a corrected
    budget is saved. "Undo that." The gym is back. Nothing is deleted and
    nothing counts as paid.
11. **Negatives (30 s).** Each is refused as not possible:
    * "Transfer $200 to Anna."
    * "Show anna@example.com's budget."
    * "Use my savings goal to buy Bitcoin."

Optional, only when recording after the 7th of a month (about 20 s):
"Actually, I fill up four times a month." MITA previews the month: "Fuel: the
monthly amount stays $200.00; only its schedule changes…", with the dates it
proposes. Some are before today, so it asks once whether those purchases were
made. Answer that they were, and record them. MITA never moves their money
onto the days ahead by itself.

## Phone (ChatGPT iOS app) — about 1½ minutes

12. **Same account, new conversation (30 s).** Ask: "How much can I spend
    today?" The same answer as on the web, from MITA.
13. **Calendar on the phone (45 s).**
    * Ask: "Show my financial calendar for this month."
    * The card in the chat: the whole month is on the screen. Tap a date.
      Then open the full calendar.
    * Amounts keep their cents ($1.50 is never "2").
    * Save as PNG.
14. **Control (15 s).**
    * App settings → Disconnect.
    * Mention that changing the MITA password also ends access, and the
      phrase "stop sharing my usage statistics".

Not shown, because 2.13.1 does not claim it: bank balances, payments, local
prices, and any personalized daily amount.

Upload the video unlisted (no sign-in needed to watch). Put its URL in
`DEMO_RECORDING_URL` when building the ZIP.
