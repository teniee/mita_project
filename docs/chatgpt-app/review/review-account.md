# OpenAI review account

OpenAI asks for a dedicated test account with sample data and "the
permissions and data required by your test cases", which works at once
without MFA, an e-mail or SMS code, a magic link or a private network.
Credentials go into the dashboard's **Review information** form — **never
into git, the plugin ZIP or this file.**

Rewritten on 2026-12-23 after the five review cases were played on the account
this page described: it held a rent, although case 5 saves one; it asked for a
one-time payment, which ChatGPT cannot save; and it had no groceries before
the current month, although case 4 asks for six months of them. Everything
below is now entered and played by `tests_mcp/test_review_account.py`, which
reads the two tables from this page.

## Why the owner creates it by hand

Scripts that create data are blocked from production by
`scripts/_target_guard.py` with no override (production previously filled with
synthetic accounts). The review account is one deliberate production account
whose data is entered through ChatGPT, so every figure is produced by MITA's
own code.

## Account

* E-mail: a dedicated mailbox the owner controls on an owned domain, e.g.
  `chatgpt-review@<owned domain>` (not `mita.finance`).
* Password: 16 random characters or more; no MFA (MITA has none).
* Create it on MITA's sign-in page in ChatGPT (**Create an account**), never
  with "Sign in with Google" in the app: the ChatGPT page accepts a MITA
  e-mail and password only.
* Leave the usage-statistics box unticked.

## What to enter

In ChatGPT, connected to the production server, in one conversation. Confirm
each write when ChatGPT asks. It takes about ten minutes.

**When:** in the week before submitting, on a day between the 8th and the 20th,
so the month has days behind it and ahead of it.

The dates are those of somebody who enters the account on **January 14,
2027**. In another month keep the amounts and move the days:

* the three payments to days still ahead (about 4, 12 and 14 days later);
* the two grocery purchases to that month's first two Wednesdays;
* the other expenses to days already past;
* the five earlier months to the five months before.

1. **The person.** "I live in Illinois and my time zone is America/Chicago. My
   currency is US dollars. There are two of us, our net income is $4,200 a
   month and I want to save $300 a month."
2. **Regular payments.** "Every month I pay $95 for car insurance on the 18th,
   $270 for my car loan on the 26th and $15.99 for StreamFlix on the 28th.
   Those are all my regular payments."
   Enter **no rent**: case 5 adds it.
3. **Groceries of the five months before.** "Record these grocery purchases at
   Fresh Market."

   | Date | Amount |
   |---|---|
   | 2026-08-15 | 341.20 |
   | 2026-09-15 | 352.60 |
   | 2026-10-15 | 358.45 |
   | 2026-11-15 | 371.80 |
   | 2026-12-15 | 386.25 |

4. **This month's expenses.** "Record these expenses."

   | Date | Category | Amount | Merchant |
   |---|---|---|---|
   | 2027-01-02 | dining | 6.20 | Corner Cafe |
   | 2027-01-04 | gas | 38.00 | QuickFuel |
   | 2027-01-06 | groceries | 96.40 | Fresh Market |
   | 2027-01-08 | dining | 42.35 | Bistro 21 |
   | 2027-01-09 | clothing | 64.90 | Outdoor Store |
   | 2027-01-11 | dining | 9.50 | Corner Cafe |
   | 2027-01-12 | entertainment | 25.00 | Cinema Plaza |
   | 2027-01-13 | groceries | 88.15 | Green Grocer |

5. **The budget**, after the expenses: then MITA has nothing to ask about the
   first half of the month. "Each month I spend $400 on groceries, always on
   Wednesdays, $220 on dining out, $150 on clothing, $120 on gas and $80 on
   entertainment, those whenever. Build my budget for this month."
   MITA shows a preview that is not saved yet. Say: "Save it."
6. **A goal without a date.** "I want to save $3,000 for an emergency fund. I
   already have $900. No target date." Case 5 adds the goal with a date, and
   MITA sets money aside for one dated goal at a time.
7. **A paid bill**, on the day the car insurance is due: "I paid my car
   insurance today, $95." ChatGPT records it as that payment, and the calendar
   shows it as paid.

After step 6 the account must read:

| What | Figure |
|---|---|
| Plan for the month | $1,650.99 |
| of it saved bills | $380.99 |
| of it savings | $300.00 |
| of it the user's own five budgets | $970.00 |
| Income not planned | $2,549.01 |
| Spent this month | $370.50 |
| Emergency fund | $900.00 of $3,000.00 |

MITA has no open question about this account. If ChatGPT says the plan would
be preliminary, a topic of step 2 or 5 was not saved: answer the question it
asks, and never keep a first draft for the review account.

What the review then shows, case by case and with the figures:
`positive-test-cases.md`.

Optional, to show the US comparison: in step 1 add "our household earns
$72,000 a year before tax". MITA then says where that stands among the
households of Illinois (U.S. Census Bureau, ACS). The user's own amounts do
not change.

## Rehearse on a second account

Playing the cases changes the account: case 5 saves a rent and a goal, and a
goal cannot be deleted in ChatGPT. So build the same data in a second account,
play all eight cases there, on the web and on a phone, and leave the review
account as it is after step 7. Delete the second account afterwards
(`scripts/mcp/delete_account.py`).

## Keep it current

A review can take weeks.

* **When a new month begins, save its budget on the 1st**: "Build my budget
  for this month." MITA takes over the five budgets and their days. The first
  time it asks once whether January's amounts are monthly limits, because
  January's plan began mid-month. Answer "Yes, each is my limit for a whole
  month." and then "Save it." Without a saved budget the calendar says there is
  no plan for the month: MITA never creates one while reading.
* Saved later than the 1st, the Wednesdays already past are purchase dates
  before the plan began, and MITA asks once whether those purchases were
  made. Answer it, so the reviewer does not meet the question.
* Record a few expenses in the new month, so that "this month" is not empty.

## What the reviewer should never see with this data

* an amount a day by default (the calendar's average switch is off, and the
  chat gives an average only when asked);
* a plan saved as preliminary without the user choosing it;
* a payment MITA counted as paid by itself.
