# MITA 2.14.0 — how much, for what, and why, on the first screen

The calendar changes in draft PR #294 address discrepancies found during
review of 2.13.2. All examples below use synthetic data.

| | |
|---|---|
| Branch | `feat/launch-readiness` in draft PR #294 |
| Database | No migration. Schema 0047 as before. No saved budget changes |
| Tools | The same 30, every input as before. The answers have more fields. The calendar has a new address, `ui://mita/financial-calendar-v10.html` |
| Checks | Section 10 |
| Staging | Deploy the exact commit after all GitHub checks pass |
| The real ChatGPT | Not tried with this version. After a deployment ChatGPT needs a Refresh |

The art fair example starts on December 22 with €2,900 in monthly income,
€480 allocated to savings, eight budgets totalling €411.90 and no regular
bills. By December 24, expenses total €215.40 and €196.50 remains.

## 1. The average was more than the month had

| | Left | Days, today included | 2.13.2 | 2.14.0 |
|---|---|---|---|---|
| December 24 | €196.50 | 8 | €24.94 | **€24.56** |
| December 25 | €165.20 | 7 | €24.03 | **€23.60** |
| Three budgets of €10.00, three days left | €30.00 | 3 | €9.99 | **€10.00** |

**Three causes** (`_flexible_guides` in `app/mcp/queries/calendar.py`):

1. It added up what each budget had left of its own, €199.50. The easel had
   cost €3.00 more than its budget, and those €3.00 were in no sum.
2. It was held against `safe_daily_limit`, the forecast's figure for the days
   *after* today: €28.07. That divides by one day less, so it is always higher
   and never held anything back.
3. Every budget's part was rounded before the parts were added.

**The rule now:** what is left to spend, divided once by the days left, rounded
once. What is left has the savings, the unpaid bills and every cent spent
beyond a budget out of it already, so nothing is taken off twice.

**Two averages, two names.** The forecast's figure is right and stays:

| | December 24 | December 25 | It answers |
|---|---|---|---|
| `safe_daily_limit`, `average_per_day` | €28.07 | €27.53 | What each day after today may cost if nothing more is spent today |
| `average_from_today`, new | €24.56 | €23.60 | What is left, spread over today and the days after it |

Both are empty on the month's last day. `average_from_today` is empty when the
month is short, too: nobody spends "-3.75 a day", and `get_spending_now` says that
there is no average and why. `days_left` (new) says how many days it divides by.
Both stay analytics: ChatGPT gets them only when the user asks, and no text calls
them advice.

**The forecast says danger once the rent is paid.** Its pace is everything spent
so far, bills included, over the days elapsed. A family with $1,345.25 left and
$39.97 a day of everyday spending reads `danger` and $7,783.51 by the end of the
month, because a rent of $1,900 paid on the 1st is counted again for every day
ahead. The formula is the app's too, so the figures are as they were and the
team will review them (section 11). New: `notes` name the bills that are in the pace, the
pace without them and how long the money lasts, and tell ChatGPT to say that
instead. The calendar never showed this status.

## 2. One budget had two amounts

The same answer said €18.70 and €18.42 for groceries.

| December 24 | Its own rest | Its part of what is left | Now |
|---|---|---|---|
| Art fair | €100.00 | €98.50 | €98.50 |
| Restaurants | €36.00 | €35.46 | €35.46 |
| Clothing | €25.00 | €24.62 | €24.62 |
| Groceries | €18.70 | €18.42 | €18.42 |
| Flowers | €10.10 | €9.95 | €9.95 |
| Coffee | €9.70 | €9.55 | €9.55 |
| Together | €199.50 | €196.50 | €196.50 |

**Cause.** The month has €3.00 less than the budgets hold, because the easel
cost that much more. The periods were worked out from the second column, the
list of budgets from the first.

**The reason given was false.** "Bills not paid yet and savings come first, so
€3.00 of these budgets' money is held for them": this person has no bill, and
nobody touched the savings.

**The rule now** (`app/services/core/engine/available_money.py`), the same in the
calendar, the budget, the periods, the suggestions, today's answer and the saved
picture:

* A budget has one amount, `available`. Its details add up to it: the limit,
  less what was spent, less what other spending used (`adjustment`).
* When the month has less than the budgets hold, each gives way in proportion to
  what it has left, to the cent. That rule is the one of 2.12, unchanged.
* The reason is said once for the month, with the budgets that caused it:
  "Easel went €3.00 over, so your other budgets have €3.00 less to spend."

| What took it | MITA says |
|---|---|
| Budgets that went over | "Games (€15.00) and Books (€12.00) went over, so …" |
| Spending in no budget | "Transport ($60.00) was in no budget, so …" |
| A payment that grew after the plan was saved | "Rent needs €50.00 more than planned, so …" |
| Savings above their plan | "€20.00 more went into savings than planned, so …" |
| An income that covers less | "Your income doesn't cover €200.00 of this plan, so …" |
| More than there is | "… so nothing is left to spend and the month is €20.00 short." |

`remaining` keeps its meaning in the answers, the budget's own rest. The new
fields say which amount to give the user.

## 3. Planned on one day, paid on another

Easel €87 was planned for December 23 and fuel €50 for the 24th. Both were paid
on the 25th, the easel for €90.

| | December 23 | December 24 | December 25 |
|---|---|---|---|
| Planned, 2.13.2 | €0.00 | €0.00 | €137.00 |
| Planned, 2.14.0 | **€87.00** | **€50.00** | **€0.00** |

**Cause.** The money of a payment moves to the date it is paid on
(`bill_timing`), so that a date's plan and its spending agree. The bookkeeping is
right and stays. The calendar read the plan of a date from the rows after that
move.

**Now** a date shows what the plan put there, whenever it was paid. Each purchase
says when and how much of it was paid (`paid_on`, `paid`), the date of the
payment says for which date it was planned (`paid_here`), and `moved_by_payments`
is the difference to the rows. For a date ahead, `still_to_come` is what is not
paid yet. A past date whose purchase was paid on another one has no
`everyday_left`: the money is where it was paid.

## 4. What an expense counts on

A €27 museum ticket recorded as entertainment reduced the "Art fair" budget.

**Cause.** One field, `replaces`, says two things: "MITA suggests no line of its
own for this" and "every expense of this kind counts here". For Fuel and gas both
are true. An Art fair budget that stands for MITA's Entertainment line gets a
museum, a cinema and a concert too, and nobody had said so.

**What 2.14.0 does.** The rule is as before: changing it moves money between
budgets, which needs a separate review. MITA no longer does it silently:

| When | What is said |
|---|---|
| The preview, before anything is saved | That expenses recorded as Entertainment will count on "Art fair", and that the budget can be kept apart |
| The answer to an expense | Which budget it came out of (`counts_on`, `counts_on_label`) when that is not the name it was recorded under |
| The calendar | "Expenses recorded as Entertainment count here." (`also_counts`) |

Fuel and gas need no such words, and get none. The tool's help now tells ChatGPT
to link a budget only to a line that means the same spending.

**Open:** a proposal to keep the two meanings apart, with a migration (section 11).

## 5. One purchase on one day

"I want to give a colleague money on December 28." What was there is enough
(`spending_patterns` with one date, and `only_this_month`), so nothing new was
built. MITA asks for the amount and saves nothing without it, the gift stands on
the 28th as planned and not as spent, is part of what is left, and does not come
back in January.

Corrected on the way: MITA's own sentence called such a gift "on day 28 of each
month". It says "on Dec 28" now.

## 6. Where the rest of the income is

€2,900 a month, and the plan has €411.90 for everyday spending and €480 of
savings. That was right and unexplained. A plan has what the user put in it, the
savings and the payments. MITA does not spread the rest.

Now it is said, with every cent: "This plan uses €891.90 of the €2,900.00 a month
you told MITA: €411.90 for everyday spending and €480.00 for savings. The other
€2,008.10 is in no budget: MITA never splits it by itself and can't see whether
it is still in your account. The plan began on Dec 22."

The figure is `income_not_in_plan`. It is never added to what is left to spend.
The main figure is followed by "your budget, not your bank balance".

## 7. Days, habits and periods

What MITA already did right, and what was wrong:

| Example | 2.13.2 | 2.14.0 |
|---|---|---|
| Coffee every working day | Each month's own working days: 23 in December, 21 in January, 20 in February | The same. A skipped coffee no longer makes the next ones dearer: planned at €1.50, it was suggested at €2.14 after a few days without one |
| Fuel every Saturday, $50 | The month's own Saturdays | The same. A dearer one still comes out of the next: $70 on the first leaves 30, 50 and 50 |
| $300 for groceries, no days | A limit, and a period a week as MITA's suggestion | The same. The month's last period has all that is left (below) |
| $200 for the car | No dates. Cut in two at a payday all the same | One amount for the month |
| A $60 repair nobody planned | Every budget gave its part, and the reason named bills and savings | The reason names the repair. The day says what was left before it and what is left now |

**Six budgets with the same period, December 22 to 31.** That was no advice: a
plan of ten days has no second week, so each "period" was the rest of the month
under another name. It is not called a period now, and "MITA suggests" stands
only over something MITA suggests: a day, a period, a budget that runs out, a
purchase that was planned and not recorded. Over plain rests the heading is "Left
in your budgets".

**Corrected:**

* **Paid on the 15th and the last day**, the commonest pay in the US: December
  was cut into the 1st to 14th, the 15th to 30th and the 31st alone, a third of
  the money for one day. A payday that leaves fewer than four days on either side
  begins no period now.
* **The pace** counts the plan's own days. €31.30 of €50 for groceries in three
  of ten days was "on pace, lasts 14 more days"; it is on pace to run out by
  December 26. MITA says so only from three days and two purchase days on. The
  answers ChatGPT reads follow: in a plan's first two days they give no pace
  (`pace_status`, `days_until_exhausted`), and `categories_at_risk` has only what
  is over its limit. One €35.00 purchase on the first day is no trend.
* **The month's last period.** What earlier periods left was held beside it, so
  one budget had €86.30 "through Dec 31" and €220.50 left. No later period is
  left to keep it for, so it is part of the last one, and MITA asks once whether
  any of it went on something not recorded.
* **A purchase is never suggested above what it was planned at.** What earlier
  dates did not use is the budget's money for any day (`held_not_used`), and it
  gives way first when the month has less.

**Questions.** One at most, and only when the answer changes something: whether
purchases dated before the plan began were made, whether a planned one that
passed was made, or how a budget with a good part of what is left is spent. The
last one is not asked about a small budget, nor in the month's last two days.

**Nothing is invented.** Without a day the user named, or enough records of their
own, no purchase has a date. The regional and economic figures for the US and
Europe are as they were; they change what MITA suggests in a preview, never a
date.

## 8. The calendar

The order: what is left, what MITA suggests, what is coming, the dates, the day,
the budgets and the plan. The source has the whole contract in its first comment
(`app/mcp/ui/financial_calendar.html`).

| | 2.13.2 | 2.14.0 |
|---|---|---|
| The first screen on a phone | The month's grid, mostly empty; the advice below it | What is left and until when, three budgets with one amount each, what is coming, two weeks of dates |
| Dates with nothing on them | A box each | A number |
| A date with much on it | Four marks under it, cut on a 320 px screen | Three at most; the date's own words say all of it |
| The sum behind an amount | A dialog, or a note under every budget | A tap on the budget opens its sum |
| Why there is less | The same sentence under every budget | Once |
| A paid bill | "Paid $1,900.00 recorded by you as this payment, paid Dec 1" | "Paid on Dec 1" |
| Periods | A list with their share, their rest and their state | "$150.00 through Dec 14, then $150.00 from Dec 15" |
| A day with nothing planned | "$0.00", "nothing was scheduled for this date", "No expenses recorded", "No suggestion for this date" | Said once, with what it means: "€196.50 is in budgets with no dates, for any day" |
| The open calendar on a computer | One column under another | Three columns from 1,180 px, two from 900 |
| The month's last day | | "December ends today", and January is one tap away |
| A month with no budget yet | "$0.00 recorded this month" | The bills it waits for: "$2,105.00 in bills due in January" |
| The saved picture | A date from 1,000 up lost its cents: 1,967 for 1,967.40 | Every date to the cent |
| The income in no budget | Not there | "Not in this plan", with the sentence of section 6 |

OpenAI's rules for a card in the chat, read again on 2026-12-25, are kept: at
most two buttons at the bottom, no scrolling inside, no tabs, the size follows
the content, and what needs room opens the full calendar. No logo in the card,
only in the picture a user saves. Brand colour on accents only.

[Reproduce the calendar views](../review/calendar-v10/README.md) with synthetic data.

## 9. Budgets that are saved already

Nothing in the database changes, and no saved budget changes by itself.

| | |
|---|---|
| A budget saved with 2.13.2 | Read with the new amounts, row by row the same |
| Periods the user accepted that were cut at a payday | MITA's proposal is another one now, so it asks again |
| A calendar still open in a chat | The addresses of v5, v7, v8 and v9 are served with the new calendar |
| An older answer drawn by the new calendar | Works. What the answer does not have is not shown |
| ChatGPT's own copy of the tools | Inputs are the same. Two lists of answer codes are longer (`held_reason`, `limiting_factor`), so a Refresh belongs to the deployment |

The new answer fields by tool: `../tool-catalog.md`.

## 10. What was checked

The following results describe the original local build with synthetic accounts,
PostgreSQL 17.12 and Redis. Consult the CI run for the current PR head.
The public test suite also covers seven receipts on one day after two date
corrections and a category change. It checks all 31 dates, each category,
the protected savings, and the total before and after the corrections.

| | Result |
|---|---|
| ChatGPT service tests in the original local run | 1,661 of 1,661, and the drawn ones in the next row |
| The calendar, drawn: 45 scenarios in Chromium and WebKit, light and dark, 320 to 1,440 px, card and open calendar, axe, keyboard, saved picture | 45 of 45 |
| 235 months of 22 random made-up people, drawn at 320, 390, 820 and 1,180 px: every amount against the month's data, 1,062 budgets and 1,837 dates opened | Nothing wrong left. The first of these runs found the four marks under one date (section 8) |
| The app server's tests, which share the engine | 1,486 of 1,488. The other two compare the packages installed on this Mac with the pinned ones, as before this work. Three lines of the shared engine changed after that run: the 116 tests that use it passed again |
| Made-up people with 36 mixed steps each: expenses, corrections, deletions, bills, incomes, periods, a new month | 296 people, about 10,650 steps, after every step each answer against the test's own book: no difference of a cent |
| A real server over HTTP, connected with the restricted database role | Release check 295, every tool 86, calendar with axe 86. 536 log lines without an error, an amount or a name |
| A database written by 2.13.2, read by 2.14.0 and by 2.13.2 again | No budget, expense, bill or period changed by a row. 2.13.2 answers as before, so the way back needs no database step |
| The list of tools, 2.13.2 against 2.14.0 | 30 and 30. No input changed, no answer field gone |
| The local preview page | 99 checks in each of the two browsers |

**Do the new tests catch the old errors?** `test_wrong_on_2_13_2` asks what both
versions can answer. On `8e9b00cf`, the build of staging, all 14 of its tests
fail, each on a wrong answer; here all 14 pass:

| The question | 2.13.2 | 2.14.0 |
|---|---|---|
| €196.50 left, 8 days: how much a day? | 24.94 | 24.56 |
| €165.20 left, 7 days (the linked budget scenario) | 24.03 | 23.60 |
| Three budgets of €10.00, 3 days | 9.99 | 10.00 |
| Groceries: €18.42 can be spent, how much a day? | 2.34, made of 18.70 | 2.30 |
| Why do the budgets have less, with no bill in the month? | "bills and savings first" | the easel |
| What was planned for the 23rd, 24th and 25th? | 0.00, 0.00, 137.00 | 87.00, 50.00, 0.00 |
| A museum evening lowers Art fair | not a word | said before the save and with the expense |
| A gift on one day, no price yet | asks for its "monthly amount" | asks how much it is |
| A $60 tire: do the parts add up to what is left? | $43.61 too much | to the cent |
| Paid on the 15th and the 31st, $240.00 for restaurants | $80.00 for December 31 alone | two halves of $120.00 |
| A coffee planned at 1.50, none for nine days | 2.14 and 2.15 suggested | 1.50 |
| $200.00 for fuel, the month's last period | $50.00 through Dec 31, $200.00 left | $200.00 |
| €31.30 for groceries in the plan's first three days | enough for 14 days | gone in 2 |
| €24.00 for restaurants in the same days | enough for 36 days | gone in 4 |

The other new tests fail there as well, most of them because 2.13.2 has no such
field: 16 of 17 in `test_available_money`, 4 of 4 in
`test_planned_and_paid_dates`, 12 of 15 in `test_month_situations`, 5 of 6 in
`test_a_purchase_on_one_day`, 58 of 58 in `test_calendar_outlook`;
`test_what_an_expense_counts_on` cannot even be loaded there.

**The brief's list, and where it is tested:**

| | |
|---|---|
| The December example, first and last day, a plan begun mid-month | `test_available_money` |
| One and several budgets over, nothing left and less than nothing, bills the month cannot pay, an income that falls and rises, February in both kinds of year, the next month, a budget changed after it was saved, currencies and time zones | `test_month_situations` |
| Expenses corrected and deleted | `test_planned_and_paid_dates`, `test_spending_windows_tools`, `test_random_month` |
| Working days and weekends of each month | `test_purchases_month_to_month` |
| Nobody's history, unplanned purchases, own budgets | `test_calendar_outlook`, `test_available_money` |
| Savings are never lowered | `test_review_212_findings`, `test_month_situations` |
| Budgets saved with an earlier version | `test_calendar_v9_rendering`, the recorded answer in `tests_mcp/fixtures/calendar/`, the check above |
| One purchase on one date | `test_a_purchase_on_one_day` |
| What an expense counts on | `test_what_an_expense_counts_on` |

**Older tests that changed, each on purpose:** 40 in 14 files, and the twelve
drawn scenarios of 2.10 to 2.12 (`test_calendar_rendering`), which read the new
screen. Two were replaced by tests of the same question. Most read a word or a
place of the earlier component. Those with another figure follow a rule of this
version: the average (section 1), a pace over the plan's own days, a purchase
never above its planned amount and the month's last period (section 7).

**Release checks.** GitHub runs the suite in Python 3.12. After a successful
staging deployment, refresh the ChatGPT connection and try the calendar in a
new conversation on the web and on an iPhone.

## 11. Remaining decisions

Forecasting, independent category mapping and cash reconciliation need a
separate design review before implementation and public launch.

| | |
|---|---|
| **The real balance, and income as it arrives** | Not built. MITA compares a plan with what is recorded and has no idea what is in the account. The proposed design needs review |
| **What an expense counts on** | Section 4. The proposal keeps "stands for MITA's line" and "takes these expenses" apart; one migration |
| **Every budget gives way in proportion** | After the $60 repair a $5.00 coffee reads $4.74, and a planned €50.00 gift can show less than €50.00 available. The other way would be to take it from budgets without dates first. That changes which money pays for what, so it is a decision |
| **The forecast's status** | Bills already paid are in its pace, and a plan begun mid-month is counted from the 1st, as in the app. The notes say so. The proposal: bills and dated purchases once, budgets without dates at their own pace over the plan's days |
| **The example on the sign-in page** | "$49.67 a day · 6 days left" counts the days after today, the calendar counts today too. Both are right with their own days. The page is approved as it is; to be aligned when it is next changed |
| **A calendar beside the chat** | ChatGPT can offer an app's own entry point for its side panel. MITA does not use it yet |
| **The mobile app** | No code of it changed. The shared sums it reads are the same to the cent |
