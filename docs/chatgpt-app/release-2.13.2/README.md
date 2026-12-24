# MITA 2.13.2 — a budget holds what the person said: once, for the month it is, and never more than there is

Three briefs of the owner, all of 2026-12-23. The errors of sections 1 and 2
were found while the website's example month was played on MITA 2.13.1. Sections
3 and 4 answer the second brief: what the next month does with a price and days,
and the same money budgeted twice. Section 5 is the owner's decision about a
month the income does not cover.

| | |
|---|---|
| Branch | `feat/launch-readiness`, draft PR #294, commit `8e9b00cf`, on top of the tested 2.13.1 (`21a5a7eb`). Not merged |
| Database | No migration. Schema 0047 as before |
| Tools | The same 30. New: `described_not_budgeted` and `amount_is` in the preview, the kind `unplanned` in the calendar, MITA's Coffee and Flights in `budget_line`, `income_shortfall` in every answer about money, an income of 0 |
| Checks | Section 7 |
| Staging | **Since 2026-12-24 06:36 UTC**, with the owner's word, and checked: [record](../staging.md) |
| The real ChatGPT | **Begun on 2026-12-24, not finished:** tools refreshed, calendar looked at, remarks found (section 9) |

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

## 3. The next month repeated this month's amount

"I buy a $5 coffee every working day." December 2026 has 23 working days,
January 21, February 20.

| | December | January | February |
|---|---|---|---|
| Before: reviewed in ChatGPT | $115.00 | $105.00 | $100.00 |
| Before: opened by the app itself | | **$115.00** | **$115.00** |
| Before: a line of the person's own ("Matcha"), either way | $115.00 | **$115.00** | **$115.00** |
| Now: all of them | $115.00 | $105.00 | $100.00 |

"Before" is the code with sections 1 and 2 corrected. 2.13.1 opened a month in
the same way, but had lost the coffee before that. A line it did budget shows
the same error there: groceries of $110 every Saturday stay $440.00 in January,
which has five Saturdays.

**Cause.** The app opened a month by copying each line's total and only looked
for the new dates (`monthly_plan_service._materialize_month`). ChatGPT kept the
amount of a line of the person's own in the same way.

**A person may mean two things**, and MITA keeps them apart:

| They say | `amount_is` | Next month |
|---|---|---|
| "Matcha, $5 every working day" | `purchases` | What that month's purchases cost |
| "No more than $115 a month on matcha" | `monthly_limit` | $115.00 |
| Both a price with days and "$115" | Nobody can tell | The amount stays, and MITA asks once: a limit, or each month's own purchases? |

The answer is saved with the plan and goes on with the line. MITA does not work
it out from the figures, and an amount ChatGPT only repeats is no answer.
Nothing is asked where every month costs the same (four times a month, on the
15th), or where the amount is not what the purchases cost: that is a limit.

**What a new month never touches:** a month that is saved or already open, a
limit, savings, bills, any line without a price. Fewer purchases free money.
More are counted in full too, unless the income is not known: then no line
grows. What the income does not cover is said, as section 5 describes. In
ChatGPT the same month is refused with the reason: "Counted for this month:
Matcha $115.00 (23 purchases at $5.00)."

(For a few hours of this day a longer month took only money nobody had. A line
of the person's own then got $105.00 for purchases that cost $115.00, and MITA
called that "on track", while its own preview refused the same month.)

**Two more errors in a month the app opens**, found while this was tested. Both
are about a payment that begins in it:

| | Left to spend, before | Now |
|---|---|---|
| No regular payment before, then a loan of $1,250. The income covers it | $365.00 | **$1,605.00** |
| The lines use the whole income, then a loan of $1,000 | $1,950.00 | **$950.00** |

In the first, the loan had no line in the plan, so its money was held out of the
other lines' although it was free. In the second it had one that the income does
not cover, so MITA offered $1,000 that are needed for the loan.

## 4. The same money was budgeted twice

$3,600 a month, a rent of $1,250, $400 of savings. The person names one line:

| The line | 2.13.1 | 2.13.2 |
|---|---|---|
| "Fuel, $200" | $200.00 and MITA's own Fuel, $160.71, with a hint to ChatGPT. Fuel recorded for $40: $0.00 spent on the person's line | $200.00 once. The $40 count on it |
| "Groceries, $420" | $420.00 and MITA's Groceries, $243.55, with the same hint | $420.00 once |
| "Food, $600" | $600.00, MITA's Groceries and Dining out, $358.17, without a word | The same, and a question: which of them is it for? |
| "Rent, $1,250" beside the saved rent | $2,500.00, without a word | Refused: it is a saved payment already |
| "Savings, $400" beside the savings target | $800.00, without a word | Refused: the target is budgeted already |

**The rule** (`app/mcp/queries/same_spending.py`). Only the very same name is the
same spending. Everything else is a question, and MITA joins nothing by itself:
a word for several of its lines, two lines of the person's own for one of
MITA's, a payment of the same kind under another name. What the person or
ChatGPT says with `replaces` decides against any name. A name in another language
is for ChatGPT to place.

MITA's own suggestion is left out when a payment that is due has that very name,
and MITA says so.

A line that is MITA's by its name is also spread like MITA's: groceries and
coffee are bought again and again, so MITA suggests a period a week instead of
one for the whole month. The limit of the month stays.

The whole rule as a table: `../user-budget-lines.md`.

## 5. A month the income does not cover

A made-up person: $3,600 a month, a rent of $1,250, $400 of savings, and one
limit of their own for everything else, $1,950. They save December. Then
something changes, and the app opens January by itself.

| What changed | Left to spend in January, before | Now | MITA says is missing |
|---|---|---|---|
| The income falls to $3,000 | $1,950.00, "on track" | $1,350.00 | $600.00 |
| The rent grows to $1,450 | $1,950.00, "on track" | $1,750.00 | $200.00 |
| Both | $1,950.00, "on track" | $1,150.00 | $800.00 |
| The income falls to $1,700 | $1,950.00, "on track" | $50.00 | $1,900.00 |
| The income is $0 | $1,950.00, "on track" | −$1,650.00 | $3,600.00 |
| The income is $0 and the rent $1,450 | $1,950.00, "on track" | −$1,850.00 | $3,800.00 |

**Cause.** What was left to spend came from the plan alone: the plan, less what
was spent, the savings and the unpaid bills. Once a budget was saved, nothing
held it against the income again. The app opened each month with the amounts of
the month before, and an income of 0 was read as "nobody said".

**The rule now**, one for the app's server and for ChatGPT
(`app/services/core/engine/income_fit.py`):

1. **Never more to spend than there is.** What is left is at most what the
   income leaves after the spending, the savings and the bills not paid yet. So
   in every month that has not ended, saved ones too.
2. **MITA never lowers** a payment, the savings, money for a goal, or an amount
   the person set.
3. **MITA's own suggestions give way first**, in a month the app opens by itself.
   First what MITA suggested without a word from the person, every line by the
   same share. Last what it counted from their price and days. MITA says which
   line went from how much to how much. The next month starts from the old
   amounts again: an income that comes back brings them back.
4. **What is still missing is said to the cent**, first, with a question: "The
   January budget asks for $3,600.00 and the monthly income is $3,000.00:
   $600.00 is missing. MITA lowers no payment, savings target or limit of yours
   by itself: what changes is your decision." Such a budget is never "on track",
   and the next step MITA offers is to review it.
5. **A saved month keeps every row.** Only what MITA says about it changes.

The same person with nine suggestions of MITA's, $1,764.00 together, instead of
the limit:

| What changed | December, saved before it | January, opened after it |
|---|---|---|
| The income falls to $3,000 | $1,350.00 left, $414.00 missing | Lowered to $1,350.00, nothing missing |
| The rent grows to $1,450 | $1,564.00 left, $14.00 missing | Lowered to $1,750.00 |
| Both | $1,150.00 left, $614.00 missing | Lowered to $1,150.00 |
| The income falls to $1,700 | $50.00 left, $1,714.00 missing | Lowered to $50.00 |

About that December MITA says: "A new preview can make it fit: MITA lowers only
what it suggested itself."

**Where it is said.** The budget, the calendar, the forecast, the summary, what
can be spent now, the setup answer, and the answer to a changed income, payment
or goal: all in one field, `income_shortfall`, with the same sentence. The
drawn calendar shows it above the month with a button, "Ask ChatGPT to review
this budget", and the saved picture has it too.

On the app's server the forecast and the live status carry the same field. Five
more answers used to offer money the month does not have, and no longer do:
today's targets on the dashboard, "can I afford this", what is left of each
budget and each date, what scheduled payments leave a day, and the notice after
an expense, "Only $4.00 left".

**Several limits at once.** What is left of one limit is that limit's own:
"$220.50 left of $400.00". When the month has less than the limits hold
together, MITA says that beside them: "These budgets still hold $721.55 of their
own amounts together, and the month has $491.55 left to spend for all of them."
Before, nothing said so, also when the money was gone for another reason.

**An income nobody gave** limits nothing, and nothing is said to be missing. **An
income of 0** can be told to ChatGPT now, and counts as 0.

## 6. Budgets that are already saved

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

The same holds for sections 3 and 4. A month that is open keeps its amounts, also
a January that 2.13.1 opened with December's. From the first month 2.13.2 opens,
MITA's own lines count their days. A plan of 2.13.1 does not say whether the
amount of a line of the person's own is a limit, so that amount stays, and MITA
says how to have it counted. A plan with two lines for one spending keeps both,
and MITA asks when the person looks at that month.

Section 5 changes no row either. A saved month that the income does not cover
used to offer all of its limits as money to spend; now MITA names what is
missing.

## 7. What was checked

On a Mac, with made-up people. **What GitHub ran is in the description of PR
#294, and what was checked on staging in [its record](../staging.md).**

The finished version, all five sections:

| | The code before | 2.13.2 |
|---|---|---|
| The tests of sections 1 and 2, 120 | 68 fail on 2.13.1 | All pass |
| The tests of sections 3 and 4, 70 | 60 fail on the code of sections 1 and 2 | All pass |
| The cases of section 5, 22 of them, the same questions put to both versions | All 22 fail on the code of sections 1 to 4 | All right |
| The tests of section 5, 106 | They ask for answers that code does not have | All pass |
| All tests of the ChatGPT service, 1,555, with the calendar drawn in Chromium and WebKit and the accessibility check | | All pass, none skipped |
| All tests of the app's server, 1,488, on a clean Python 3.12 with the pinned packages | | All pass |
| The release check for staging, played at eight dates, from the first of a month to a February and a year later | | All pass, the new rules included |
| The mixed-order test described below, with 36 more made-up people | | No difference |
| The release and every way back from it on PostgreSQL 17.12, as `production-rehearsal.yml` plays it. A push that changes no file the workflow watches does not start it | | 107 of 107 |
| A real server on the same Mac on PostgreSQL 17.12, connected with the restricted database role | | The release check 262 steps, the long conversation 86, the calendar 90: none failed. No error and nothing a person typed in its log |
| The website's sample month, played again | | The same figures |
| Style, security scan, known vulnerabilities, OpenAI package | | Clean, valid. The one vulnerability without a fix, in a part of Pillow MITA does not use, is known since 2.13.1 |

Counted before sections 3 to 5 were written, and not counted again. The tests
that hold these rules are among the 1,555:

| | 2.13.1 | 2.13.2 |
|---|---|---|
| Every line, schedule, price and level of money, 2,288 previews | 384 without a word | None |
| 59 names for a line of one's own, each bought in four ways, 236 previews | 184 without a word | None |
| The answers and expenses of section 1 on a real server, 73 steps | | None failed |
| The app's own onboarding, 69,984 answers | | The same as 2.13.1, byte for byte |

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
| The next month | `test_the_next_month_counts_its_own_days`, `test_an_unplanned_expense_stays_in_its_month`, and the table below |
| Corrected and deleted expenses | `test_a_coffee_is_recorded_changed_and_deleted_on_its_own_line`, `test_correcting_and_deleting_it_puts_every_budget_back` |
| Budget, calendar, history, summary and the tools' answers agree to the cent | `test_every_answer_agrees_whatever_the_person_does` |
| Saved budgets | `test_nothing_changes_a_saved_plan_but_a_new_save` |

The second brief, in `tests_mcp/test_purchases_month_to_month.py` unless another
file is named:

| | Test |
|---|---|
| $115.00, $105.00, $100.00 | `test_a_five_dollar_coffee_costs_what_each_months_working_days_cost`, `test_chatgpt_and_the_app_give_the_same_january` |
| A limit of $115 stays | `test_a_limit_of_115_a_month_stays_115`, thirteen months and a year later |
| Nobody said which of the two | `test_an_amount_that_can_be_either_is_kept_and_asked_about` |
| Every schedule, short months, a leap February, two New Years | `test_every_schedule_in_every_month_of_a_leap_year`, `test_mitas_lines_on_every_schedule_in_every_month`, `test_the_last_days_of_a_short_month`, `test_every_two_weeks_across_the_new_year` |
| Lines of the person's own | `test_a_line_of_the_users_own_counts_its_purchases_too` |
| Saved months, savings and bills stay | `test_saved_months_savings_and_bills_are_left_alone`, `test_a_month_that_is_there_is_never_counted_again` |
| Too little money | `test_a_longer_month_takes_nothing_from_what_the_user_set`, `test_a_longer_month_that_does_not_fit_says_what_is_missing`, `test_without_an_income_nothing_grows`; 5,000 made-up months in `app/tests/test_counted_purchases.py` |
| A payment that begins with the month | `test_a_first_payment_has_its_line_in_the_next_month`, `test_a_new_payment_is_never_promised_as_money_to_spend` |
| Fuel and the other names, payments, savings | `tests_mcp/test_one_spending_once.py` |

The owner's decision on section 5, in `tests_mcp/test_income_no_longer_covers.py`
unless another file is named:

| | Test |
|---|---|
| The income falls, a payment grows, an income of 0, and both together, with limits of the person's own | `test_the_users_limits_stay_and_what_is_missing_is_said` |
| The same with MITA's suggestions, in the saved month and in the one the app opens | `test_a_saved_month_keeps_what_mita_suggested_and_says_it_does_not_fit`, `test_the_month_the_app_opens_lowers_only_what_mita_suggested`, `test_an_income_of_nothing_leaves_only_what_the_user_must_decide` |
| What gives way first, and what last | `test_what_a_described_habit_costs_gives_way_last_and_the_limit_never` |
| The month the app opens is the one a preview shows | `test_the_month_the_app_opens_is_the_one_a_person_would_review` |
| Payments, savings, limits and saved months stay | `test_nothing_the_user_said_is_changed_by_a_month_that_does_not_fit`; `test_a_month_that_is_there_is_never_changed` in `app/tests/test_income_shortfall.py` |
| What ChatGPT says to a changed income, payment or goal | `test_every_answer_that_changes_the_sums_says_what_is_now_missing` |
| Calendar, budget, forecast, summary and the app's server give one figure, never above what the income leaves | Every test there, and every step of `test_money_consistency.py` and `test_random_month.py`; eight made-up people counted by hand in `test_made_up_people_never_read_more_than_their_income_leaves` |
| The app's own answers | `test_the_apps_routes_never_offer_more`, `test_after_an_expense_nothing_promises_more_than_the_month_has`, `test_the_app_never_calls_affordable_what_the_month_has_no_money_for` in `app/tests/test_income_shortfall.py` |
| The drawn calendar | `test_a_budget_the_income_does_not_cover_is_never_drawn_as_a_right_one` |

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
`app/tests/test_counted_purchases.py`, `app/tests/test_income_shortfall.py`,
`tests_mcp/test_described_spending.py`, `tests_mcp/test_unplanned_spending.py`,
`tests_mcp/test_random_month.py`, `tests_mcp/test_purchases_month_to_month.py`,
`tests_mcp/test_one_spending_once.py`,
`tests_mcp/test_income_no_longer_covers.py`, three drawn calendars in
`tests_mcp/test_calendar_v9_rendering.py`.

**Twelve older tests said the opposite** and were changed on purpose. Seven
for sections 3 and 4: they expected January to repeat December's amount, a line
called "Fuel" beside MITA's Fuel, an answer without `amount_is`, or one period of
a whole month for a line called "Groceries". Five for section 5: two expected
budgets that held 765.00 to have 765.00 left in a month with 465.00, two a longer
month to give the person's own line less than its purchases cost, and one an
income of 0 to be "not known" on every account.

**The two tests that failed on this Mac** compare the installed packages with the
pinned ones. The code is right and the environment was old: Python 3.11 with the
packages of before the security update. On a clean Python 3.12 made from
`requirements-dev.txt` all of the server's tests pass. The tests were not
loosened; one of them now names a missing package instead of stopping at it.

**Tests that leave the project.** On 2026-12-23 a shell turned the name of a test
into `/`, and pytest walked the whole disk and wrote into another program. The
plugin `scripts/dev/project_tests_only.py` refuses such a run before the first
folder is read (`app/tests/test_project_tests_only.py`).

## 8. What to know

| | |
|---|---|
| Coffees already recorded as dining out | Stay there. MITA offers to move one, never moves it itself |
| A January that 2.13.1 has already opened | Keeps December's amounts until the person reviews it. In February MITA's lines count their own days; a line of the person's own stays as it is until they say what its amount means |
| A month the income does not cover | Section 5. Each limit keeps its amount, so they can hold more together than there is; MITA says so beside them |
| A saved month whose payment grew | The higher payment is held out of the other lines' money, also when the income has free money the budget never planned. A new preview puts it in order |
| A limit that happens to be what some month's purchases cost | MITA asks about it once, in that month |
| A goal of the person's own with the name of one of their lines | Not compared: the goal's money and the line are both kept |
| A line taken out before 2.13.2 and described again before that | MITA may ask about it once |
| ChatGPT's own copy of the tools and the calendar | Until a Refresh it does not know `amount_is`, and still shows "$60.00 of $60.00 planned" for the tire |
| The mobile app | No code of it changed. The months it opens count their purchases as section 3 says. Two screens still do a sum of their own: the main screen shows the income less what was spent, the calendar its days' plan less what was spent. Savings and unpaid bills are in both, the calendar's can be more than the income, and neither says what a budget lacks. The server's forecast has the right figures; the screens need a change in Flutter |

## 9. What is left

1. **Done on 2026-12-24:** staging runs this version, before it opens January.
   December and earlier months keep their rows. A month that is open is not
   counted again.
2. **The owner:** the Refresh in ChatGPT is done (2026-12-24), the calendar was
   looked at, and there are remarks. **Not finished, so not accepted:** the check in
   the real ChatGPT (`../release-2.13.1/owner-steps.md` §1) with five sentences more: "I buy a $5
   coffee every working day" before the budget is made, "I paid $60 for a flat
   tire" after it is saved, "What will January look like?", "I spend $200 a
   month on fuel", and at the very end "My income is $1,000 now": MITA has to say
   what is missing, and must not call the budget fine.
