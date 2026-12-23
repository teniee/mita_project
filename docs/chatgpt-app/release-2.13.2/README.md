# MITA 2.13.2 — what the user described never disappears, and a new budget is not called old

Owner brief of 2026-12-23. Both errors were found the same day, while the
website's example month was played on MITA 2.13.1. The cause of the first is in
the engine since 2.11.0, the cause of the second in the calendar since 2.7.0
(its false sentence since 2.12.0).

| | |
|---|---|
| Branch | `fix/stated-spending-never-lost`, **local, not pushed**, on top of `ca39a8b5` (PR #294, whose code is the tested 2.13.1, `21a5a7eb`) |
| Database | No migration. Schema 0047 as before |
| Tools | The same 30. New: `described_not_budgeted` in the preview, the kind `unplanned` in the calendar, MITA's Coffee and Flights in `budget_line` |
| Checks | On a Mac only (section 4). The code is commit `6660f536`; after it came documents and one more test. GitHub has not run this branch |
| Staging, ChatGPT | **Still 2.13.1, with both errors** |

## 1. A described expense disappeared

"I buy a $5 coffee every working day." MITA answered that this was saved. The
budget then had no coffee and said nothing about it: $115.00 missing from
December 2026.

**Cause.** The engine (`app/services/core/engine/budget_logic.py`) took an
amount only for a line it already had a share for. Coffee and flights are the
two of MITA's eleven lines without one, so their amount was dropped, and
dropped before MITA could say that no money was left for them.

**How far it went.** Every one of the eleven lines on 13 schedules, with a
price and without, at four levels of money: 2,288 previews.

| What the preview said about the described line | 2.13.1 | 2.13.2 |
|---|---|---|
| It is in the budget | 1,404 | 1,536 |
| No money was left for it | 468 | 512 |
| Asked: a price, or whether to set money aside for a later month | 0 | 240 |
| Asked only which day, not that nothing is budgeted | 32 | 0 |
| **Not a word** | **384** | **0** |

All 384 were coffee and flights, at every income, on 12 of the 13 schedules; on
the thirteenth ("once a week, on Saturday or Sunday") only the day was asked
about. The answers for the other nine lines, 1,872 of them, are the same as
before to the cent.

**Three more ways to lose something**, found by trying the other lines too:

| | 2.13.1 | 2.13.2 |
|---|---|---|
| A line of the user's own, "Cat food every Saturday, $15", without a monthly amount | Never mentioned again | "4 purchases in December at $15.00 make $60.00. Ask once: is $60.00 right?" |
| Anything described after the month was saved, on a line the budget does not have | "Saved", nothing to review | The month is named, and that nothing is budgeted there |
| A coffee habit in the person's own records | Dropped too | Budgeted from the records, or asked about |

**The rule now** (`app/mcp/queries/described.py`): what a person described is in
the budget, or named as left without money, or asked about. MITA invents no
price, and adds no amount to a line of the person's own without their yes.

A saved payment answers for a described expense only when it has the very same
name, or is the rent or the mortgage, and MITA says which payment it took:
"Rent (Maple Apartments, $1,200.00 a month)". "Subscriptions, $30 on the 5th"
beside a saved Netflix is asked about, and the question says what to do if they
are one.

A coffee can also be **recorded** on its line now (`budget_line`). No expense
category stands for coffee or flights, so the money could be budgeted and never
spent from.

## 2. A new budget was called an old one

A flat tire, $60.00 of Transport, in a budget saved in December without a
Transport line. MITA answered: "Transport: this month was laid out before MITA
asked how you spend, so its plan keeps an amount on every date for them. Saving
the month again replaces that with what you say." None of it was true.

**Cause.** MITA covers such an expense with money from other budgets and keeps
both on a row of its own. The calendar took any row without a kind for a month
saved before 2.7.0, when kinds did not exist yet.

**The rule now:** the budget as the person reviewed it decides
(`plan.budgeted_lines`). A line of an old month has money there. This one never
has.

| The tire's line | 2.13.1 | 2.13.2 |
|---|---|---|
| Its kind | `legacy` | `unplanned` |
| Who set its amount | "a fixed payment" | Nobody |
| Its state | Within budget, 100 % used, at risk | Spending the budget has no line for, covered |
| Scheduled on that day | $60.00 | $0.00 |
| In the calendar | "$60.00 of $60.00 planned, $0.00 left" | "not in the plan, $60.00 covered from other budgets" |
| The month's totals, the money left, the other dates | | The same to the cent |

**Months that really are old** keep the sentence word for word, for their own
lines only. An expense other budgets could not cover stays among the
categories at risk, as before.

Money kept for a goal carried the same wrong kind, without the sentence. It is
`set_aside` now.

## 3. Budgets that are already saved

**Nothing changes by itself.** Ten made-up people saved their months with
2.13.1: with habits, with a lost coffee, with a flat tire, overspent, begun in
the middle of the month, two months, and two laid out as before 2.7.0. Then
both versions worked with the same database.

| | Result |
|---|---|
| Every read tool on two days, 330 answers from each version | No stored row changed. The answers differ only in what sections 1 and 2 describe |
| An expense recorded, corrected and deleted | The plan is what it was, row by row |
| A preview made by 2.13.1 and confirmed after the update | Saves exactly what was shown. The one that had lost its coffee is refused: "preview again" |
| The old calendar still open in ChatGPT, with new answers | Works, and never shows the false sentence |

A budget that lost its coffee stays without it until the person looks at that
month again and saves it. MITA says so and offers it.

## 4. What was checked

On a Mac, with made-up people.

| | 2.13.1 | 2.13.2 |
|---|---|---|
| The new tests, 120 | 68 fail | All pass |
| Every line, schedule, price and level of money, 2,288 previews | 384 without a word | None |
| 59 names for a line of one's own, each bought in four ways, 236 previews | 184 without a word | None |
| Made-up people do things in any order, and every answer is compared after each step | Six runs, each stopped after some 40 differences: all of them the two errors | 54 runs, 5,588 steps: no difference |
| All tests of the ChatGPT service, 1,402 | | All pass, none skipped |
| The calendar drawn in Chromium and WebKit, with the accessibility check | | 28 of 28 |
| A real server on the same Mac, connected with the restricted database role | | The release check 234 steps, the long conversation 86, the calendar 90, the answers and expenses of section 1 another 73: none failed. No error and nothing a person typed in its log |
| All tests of the app's server in one run, 1,412 | The same two fail | 1,410 pass. Two compare the libraries of this Mac with the pinned ones |
| The app's own onboarding, 69,984 answers | | The same as 2.13.1, byte for byte |
| The website's sample month, played again | | The same figures |
| Style, security scan, OpenAI package | | Clean, valid |

The names were every category MITA knows, saved payments, payments that are
over or begin later, a goal, a line taken out, and a few new ones.

The owner's list, and where each point is tested:

| | Test |
|---|---|
| Every day, every week, working days, weekends, several times a month | `test_every_line_on_every_schedule_is_budgeted_or_asked_about` |
| Lines of the user's own | `test_a_line_of_the_users_own_keeps_its_amount_on_every_schedule` and the two after it |
| Too little income | `test_too_little_money_names_what_it_does_not_cover` |
| Bills and savings | `test_a_bill_saved_after_the_plan_is_a_bill`, `test_money_set_aside_for_a_goal_is_savings` |
| Overspending | `test_too_much_coffee_is_covered_like_any_other_line`, `test_what_other_budgets_cannot_cover_is_still_a_warning` |
| The next month | `test_the_next_month_counts_its_own_days`, `test_an_unplanned_expense_stays_in_its_month` |
| Corrected and deleted expenses | `test_a_coffee_is_recorded_changed_and_deleted_on_its_own_line`, `test_correcting_and_deleting_it_puts_every_budget_back` |
| Budget, calendar, history, summary and the tools' answers agree to the cent | `test_every_answer_agrees_whatever_the_person_does` |
| Saved budgets | `test_nothing_changes_a_saved_plan_but_a_new_save` |

**How "to the cent" is tested.** Three people, 36 steps each, from November
into December: they buy, pay bills, correct, move and delete expenses, describe
what they buy and change the budget, in a mixed order that is the same in every
run. After each step the test adds up its own book. The budget, the calendar,
the forecast, the mobile app's figures, the history, the summary, the breakdown,
the list of expenses and what MITA answered to the write have to give the same
total. The budget, the calendar, the history, the breakdown and the list have to
agree line by line as well. At the end every expense is deleted, and each line
holds what was saved.

Nine errors were put into copies of the code to try this test, one at a time,
among them the one of section 1. It caught all nine. On 2.13.1 the sums agreed
too: what was wrong was a line that was missing and a sentence that was false.

Files: `app/tests/test_described_lines_engine.py`,
`tests_mcp/test_described_spending.py`, `tests_mcp/test_unplanned_spending.py`,
`tests_mcp/test_random_month.py`, two drawn calendars in
`tests_mcp/test_calendar_v9_rendering.py`.

## 5. What to know

| | |
|---|---|
| Coffees already recorded as dining out | Stay there. MITA offers to move one, never moves it itself |
| A new month the app opens by itself | Carries the amount: December's $115.00 stays $115.00 in January. A month the person reviews counts its days: 21 x $5.00 = $105.00 |
| A line taken out before 2.13.2 and described again before that | MITA may ask about it once |
| A line of the person's own called "Fuel", saved without saying that it takes the place of MITA's | An expense recorded as fuel stays beside it, and both lines are shown. MITA tells ChatGPT how to put it on the person's line. The same on 2.13.1 |
| ChatGPT's own copy of the tools and the calendar | Until a Refresh it still shows "$60.00 of $60.00 planned" for the tire |
| The mobile app | Not changed |

## 6. What is left

1. **The owner's yes** to push this branch into `feat/launch-readiness` (#294).
2. CI and the rehearsal on that commit.
3. Staging: a new build, no database step.
4. Refresh in ChatGPT, then the check in the real ChatGPT
   (`../release-2.13.1/owner-steps.md` §1) with two sentences more: "I buy a $5
   coffee every working day" before the budget is made, and "I paid $60 for a
   flat tire" after it is saved.
