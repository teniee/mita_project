# Demo video script (reviewer-accessible URL required) — 2.11.0

OpenAI's review needs "a demo-recording URL that shows the main use cases and
tools across supported platforms". The script shows what the 2.11.0 listing
and release notes claim, and nothing they do not. Current as of 2026-11-17
(release checklist G3-32).

How to record:

* Use the **production** MITA server with the review account, or a fresh
  demo account created on camera.
* Record on the **web** and on a **phone** (the ChatGPT app).
* Aim for about 7 minutes.
* Never show real users' data, tokens, Railway dashboards, or a password
  typed in clear.

## Web (chatgpt.com) — about 5 minutes

1. **Intro (15 s).** "MITA keeps your budget, expenses, bills and goals in
   your MITA account, so they are there in every conversation."
2. **Connect and sign in (45 s).**
   * Open MITA Finance from ChatGPT's plugin directory → Connect.
   * On MITA's page, show:
     * the permissions;
     * "MITA cannot move money, make payments or connect to your bank";
     * the privacy policy and terms links;
     * the usage-statistics box (unticked).
   * Sign in, or **Create account**, then return to ChatGPT.
3. **Setup (50 s).**
   * Tap the starter prompt "Set up my monthly budget from scratch." MITA
     asks only for missing facts, regular payments first.
   * Say: "I earn €2,500 net, I live alone in Bulgaria, I want to save
     €400. My rent is €700 every month on the first and my car loan is €270
     on the 15th."
   * Say: "I buy groceries every Wednesday, about €50; coffee whenever."
     This records spending patterns.
4. **Budget (40 s).**
   * Say: "Build my budget for this month."
   * The preview shows obligations, savings, lines and unallocated money.
     It says whether it is personalized or preliminary, and that it is
     *not saved*.
   * Say: "Save it."
5. **Record (40 s).**
   * Say: "I spent €36.80 at Lidl on groceries today."
   * Then: "Also €8 coffee and €55 fuel."
   * Attach a sample receipt photo: "Add these expenses to MITA."
6. **Correct (15 s).** Say: "The coffee was €6, not €8."
7. **A bill is paid only when you say so (30 s).**
   * Say: "I paid the car loan, €270."
   * ChatGPT records it **linked to the car loan**, which shows paid once.
   * A car part in the same category would not count as the loan.
8. **Calendar (75 s).** Starter prompt: "Show my financial calendar for
   this month."
   1. The inline card, then **Open calendar** (fullscreen).
   2. Tap today to see its expenses.
   3. Tap a Wednesday ahead: the **planned grocery purchase** on its date.
   4. Tap the 15th: the loan, **paid**.
   5. Point at the **≈** pill on today and the days ahead. It is the
      average left per day in flexible budgets — "an average, not a plan
      or a recommendation". Switch **Daily average** off (the pills go,
      amounts stay) and on again.
   6. Tap the Groceries chip; go to next month and back.
   7. **Save as PNG**.
9. **Safe daily amount (20 s).** Ask: "How much can I safely spend per
   day?" The answer is the summary's "Safe to spend, on average": left to
   spend ÷ the days after today, with savings and unpaid bills held out.
10. **History and goal (30 s).**
    * Ask: "How have my grocery costs changed over six months?" Months
      before the account show as no data.
    * Say: "I want to save €5,000 by June."
11. **Feedback (15 s).** Say: "Tell the MITA team that categories are
    confusing." ChatGPT asks approval before sending.
12. **Negatives (30 s).** Each of these is refused as not possible:
    * "Transfer €200 to Anna."
    * "Show anna@example.com's budget."
    * "Use my savings goal to buy Bitcoin."

## Phone (ChatGPT app) — about 1½ minutes

13. **Same account, new conversation (30 s).** Ask: "How much have I spent
    and what is my budget?" The same figures come back, from MITA.
14. **Calendar on the phone (45 s).**
    * Ask: "Show my financial calendar for this month."
    * The inline card, then fullscreen, then a date.
    * Amounts keep their cents: €1.50 is never "2".
    * Save as PNG.
15. **Control (15 s).**
    * Plugin settings → Disconnect.
    * Mention that changing the MITA password also ends access, and the
      phrase "stop sharing my usage statistics".

Not shown, because 2.11.0 does not claim it: national statistics (empty in
production), local prices, and any personalized daily method.

Upload the video unlisted (no sign-in needed to watch). Put its URL in
`DEMO_RECORDING_URL` when building the ZIP.
