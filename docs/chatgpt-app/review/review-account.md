# OpenAI review account

OpenAI requires "a login and password for a fully featured demo account that
includes sample data", usable "without MFA approval, email or SMS codes, magic
links, or private-network access". Credentials go into the dashboard's
**Review details** form — **never into git, the plugin ZIP or this file.**

## Why the owner creates it by hand

Scripts that create data are blocked from production by
`scripts/_target_guard.py` with no override (production previously filled with
synthetic accounts). The review account is one deliberate production account
whose data is entered through MITA's own product — ChatGPT (v2 tools) or the
app — so every figure is produced by MITA's code.
`scripts/mcp/seed_review_account.py` (REST) and `scripts/mcp/e2e_v2.py` (the
ChatGPT tools) create equivalent data on local or staging for rehearsal.

## Account

* E-mail: a dedicated mailbox the owner controls on an owned domain, e.g.
  `chatgpt-review@<owned domain>` (not `mita.finance`).
* Password: ≥16 random characters; no MFA (MITA has none).
* Create it on MITA's sign-in page in ChatGPT (**Create an account**) or in
  the app with e-mail and password — never "Sign in with Google": the
  ChatGPT page accepts MITA e-mail/password only.
* Currency **USD** and a **US state** (owner override 2026-12-19: US launch,
  en-US only): the five review prompts use $, and MITA records amounts in the
  account currency without converting.
* No Premium needed: goals are free in ChatGPT. (The app's own goal screen
  still requires Premium — create the goal in ChatGPT.)

## Data to enter (ChatGPT, custom connection to the production MCP, current month)

Enter it in one conversation, confirming each write when ChatGPT asks:

1. "My net income is $4,200 a month, my currency is US dollars, I live in
   Illinois and my time zone is America/Chicago, there are two of us and I
   want to save $300 a month."
2. "My rent is $1,100 to Maple Apartments every month on the 1st.
   StreamFlix is $15.99 every month on the <day>. Car insurance from
   SafeCar Insurance is $240 once, on <date about 20 days ahead>."
3. "I buy groceries every Wednesday, about $50; everything else whenever."
   (A stated pattern, so case 3 shows planned purchases on their dates. It
   also answers the everyday-spending question: with regular payments
   answered in step 2, the preview is personalized and `save_needs_choice`
   is false. If MITA says the plan would be preliminary, answer the
   question it asks — never choose a first draft for the review account.)
   Then "Build my budget for this month." → review → "Save it."
4. "Record these expenses" with the dates (all within the current month):

| Category | Amount | Merchant |
|---|---|---|
| groceries | 18.40 | Fresh Market |
| dining | 6.20 | Corner Cafe |
| groceries | 54.90 | Fresh Market |
| subscriptions | 15.99 | StreamFlix |
| transportation | 38.00 | City Transit |
| dining | 72.35 | Bistro 21 |
| groceries | 41.10 | Green Grocer |
| shopping | 120.00 | Outdoor Store |
| dining | 9.50 | Corner Cafe |
| groceries | 63.25 | Fresh Market |
| utilities | 45.00 | City Power |
| entertainment | 25.00 | Cinema Plaza |

5. "I want to save $3,000 for an Emergency fund by <date about 8 months
   ahead>; I already have $900." (One dated goal only — backend-findings F-1.)

Expected: `get_financial_summary` → spent 509.69 USD, 12 transactions, stated
income 4200.00, plan saved; `list_transactions` total 509.69;
`get_recurring_expenses` → rent and StreamFlix monthly, insurance one-time;
`get_goals` → Emergency fund 900/3000.

With this data the review's calendar case (positive case 3) shows a filled
month:
* rent and StreamFlix on their dates;
* the grocery purchases on Wednesdays;
* the expenses on their days;
* the savings set aside;
* a mark on each date for what it holds, and under the month two of MITA's
  suggestions with the date each has to last until, with "View all" for the
  rest (component v9);
* the ≈ average left per day only if the reviewer switches it on, in the
  open calendar.

The saved rent and StreamFlix are reminders. MITA never records them as
spent by itself (`../scheduled-obligations-safety.md`). To show one as paid,
record it with "I paid the rent, $1,100": ChatGPT links it. StreamFlix's
15.99 above is an ordinary expense unless it is linked.

Optional, to show the US comparison (2.12.0): in step 1 add "our household
earns $72,000 a year before tax". MITA then places it among Illinois's
households (Census ACS) and takes its estimates from BLS's income group 3
(lower limits $32,623 / $60,056 / $99,007 / $160,635). Leave it out and the
estimates use every U.S. consumer unit, with dining out left to MITA's own
share. Either way the amounts the user set come first.

What the reviewer should never see with this data (since 2.12.0, owner brief
2026-12-20): an amount a day by default (the calendar's average switch is
off and the chat gives an average only when asked); a budget listed both in
periods and under "No date yet"; a plan saved as preliminary without the
user choosing it.

## Keep it current

The review may happen weeks after submission. In the week before submitting,
add a few expenses dated in the current month so "this month" is populated,
and confirm the five positive cases still produce sensible answers. If a new
month has started, save that month's budget in ChatGPT ("Build my budget for
this month" → "Save it") or open the app once — MITA's read tools never
create a month's plan by themselves.

Save a new month's budget on its **1st** if you can. Saved later, the
Wednesdays already past are purchase dates before the plan began: MITA holds
their money and asks once whether those purchases were made (owner brief
2026-12-20, §3). Answer it then — record the purchases that were made, or
agree the Wednesdays still ahead — so the reviewer does not meet the question.
