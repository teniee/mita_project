# MITA 2.13.0 — confirmed defects, before and after

Owner brief of 2026-12-22, §2 to §5. **Before** is 2.12.0,
`e17c252d`, which staging ran from 2026-12-21. **After** is the 2.13
candidate. Each defect was
reproduced first, on fictional US accounts at a fixed December 22, 2026
(Los Angeles), and has a test that failed before the fix.

The three calculation test files, run on a worktree of `e17c252d`:
**34 failed, 5 passed**. On the candidate all 39 pass. The five that already
passed are listed under "Already right before".

Many of the 34 fail on `e17c252d` because a field or an argument did not
exist yet (`schedule_changes`, `carried_over`, `only_this_month`). For those,
the columns below quote what each build says to the same calls. The line and
schedule defects (D-3 to D-8) fail on wrong values.

## Calculation and wording (`aed70c4b`)

| # | Defect | Before | After | Test |
|---|---|---|---|---|
| D-1 | The preview named a cause that was not there. Fuel, $50, went from a limit to "four times a month"; no bill exists | "No amount differs from the plan saved for 2026-12. Saving this preview changes only the day-by-day plan: each saved bill is planned in full on its due date (the saved plan spread some of them over other dates)." | "Fuel: the monthly amount stays $50.00; only its schedule changes, from a monthly limit with no purchase dates to 4 times a month (dates proposed by MITA): Dec 4, Dec 12, Dec 20 and Dec 28." No bill is mentioned | `test_preview_schedule_changes.py::test_a_new_schedule_is_named_and_no_bill_is_blamed`, `::test_a_bill_that_did_not_move_is_never_mentioned` |
| D-1b | The same preview was silent. Coffee, $62, went from a limit to "every day": $2.00 on each of the same 31 dates | Nothing about coffee | "Coffee: the monthly amount stays $62.00; only its schedule changes, from a monthly limit with no purchase dates to every day." | `::test_coffee_from_a_limit_to_every_day_is_said_with_equal_money` |
| D-2 | A schedule said mid-month put the whole month on the last date. Plan from Dec 1; "four times a month" said on Dec 22 | $50.00 on Dec 28, no question | $12.50 on Dec 28. $37.50 is held and asked about once: "Fuel: it got its purchase dates on Dec 22, after 3 of its 4 purchase dates (Dec 4, Dec 12 and Dec 20)…". MITA counts nothing as bought or skipped | `::test_past_proposed_dates_are_never_taken_for_purchases` (plan begun on the 1st and on the 22nd) |
| D-3 | One purchase shown as two lines after the user's own line replaced MITA's | Setup listed `my:Coffee`, `my:Fuel` and also the hidden `coffee` and `transport gas` | The user's two lines, once, on every surface | `test_line_patterns.py::test_one_purchase_is_one_line_everywhere` (6 cases, names in English and Russian, either order) |
| D-3b | Dates MITA proposed were shown as days the user had named. "Fuel about once a week", said before the user's own Fuel line replaced MITA's | Four Fridays (Dec 4, 11, 18, 25) marked as the user's own days (`proposed: false`, cadence `stated`), while setup called the same line "flexible (no purchase dates)" | "about once a week (dates proposed by MITA)" everywhere | same test |
| D-4 | A statement by MITA's name for a line was lost on the hidden line. "Coffee every day" when the user calls it "Кофе" | "flexible (no purchase dates)" | "every day" on the user's own line | `::test_the_later_choice_wins_whatever_name_was_used`, `::test_a_pattern_in_a_preview_reaches_the_users_own_line` |
| D-5 | An old schedule came back. "Every day", never applied, then "just a limit, no dates" | The next preview dated the line again (`planned`) | It stays a limit (`flexible`), in January too | `::test_a_limit_with_no_dates_is_not_undone_by_an_older_schedule`, `::test_a_limit_chosen_for_mitas_line_follows_the_users_own` |
| D-6 | "Once a week, on Saturday or Sunday" dated both days | "every Saturday, Sunday" | One purchase a week: "once a week, on Saturday or Sunday (MITA proposes Sunday)", and MITA asks which day | `::test_saturday_or_sunday_is_one_purchase_a_weekend` (six years of months), `::test_saturday_or_sunday_is_asked_and_never_dated_twice` |
| D-7 | Two different schedules behind one line: MITA picked one without a word | No question | One question; no dates until the user answers | `::test_two_schedules_behind_one_line_are_one_question`, `::test_an_older_hidden_statement_that_is_newer_is_asked_about` |
| D-8 | One MITA line split into two of the user's stayed in the list | Produce, Meat and also Groceries | Produce and Meat | `::test_one_mita_line_split_into_two_of_the_users` |
| D-9 | A new month did not say what it continued. January previewed on Dec 22 | "The user's own budget lines from 2026-12 continue in this month." No name, no amount, no question | The lines with their amounts in one list, and one question about the unclear ones only: the whole month, a week, only Dec 22–31, or one time? Nothing is scaled | `test_month_carry_over.py::test_a_plan_begun_late_is_listed_and_asked_about_once`, `::test_a_whole_months_limits_are_confirmed_and_not_asked_about` |
| D-10 | A one-time purchase came back a month later. Dinner on January 1 | Again on February 1; there was no way to say "once" | `only_this_month`, on the user's word only: gone in February, from the app's rollover too. Said without "just this once", MITA asks | `::test_a_first_of_january_purchase_does_not_return_in_february`, `::test_the_months_rollover_leaves_a_one_time_line_out`, `::test_a_day_of_the_month_first_seen_last_month_is_asked_about` |

## Calendar (`59e70975`, `309ad280`, `374da23a`)

| # | Defect in v8 | Before | After (v9) | Test in `test_calendar_v9_rendering.py` |
|---|---|---|---|---|
| U-1 | With eight suggestions the month came after a long list, and the same list followed again under it | On a 390 px phone the month ended 1,416 px down a card of 3,142 px (WebKit) | The month ends at 462 px, the card is 807 px. Two suggestions and "View all 8 suggestions" | `test_the_month_and_two_suggestions_come_before_the_whole_list` |
| U-2 | A long budget name pushed the page sideways | A 320 px phone drew a page 452 px wide | Never wider than the screen | `test_six_weeks_large_sums_and_long_names_are_whole` |
| U-3 | Large amounts were cut and names ended in "…" | Five-digit amounts cut in the squares and tiles | Every amount and name whole at 320 px | same |
| U-4 | The open calendar said a date's purchases twice, and showed "savings set aside on this date" that nobody set aside that day | Two lists of the same purchases | One row per budget, the shops behind it by name | `test_an_open_date_lists_each_purchase_once` |
| U-5 | A refused request showed a validator's text with an outside address (pydantic.dev) | Technical text in the card | MITA's sentence, or the component's own | `test_no_plan_and_a_month_that_does_not_load_are_said` |
| U-6 | A month loaded again kept its old list of expenses | A new expense was in the amounts and missing from the list | Amounts and list change together | `test_two_calendars_in_one_chat_do_not_mix` |

v9 had three defects of its own. All were found before any deployment:

* On Linux's system font, a fifth wider than Apple's, a period's dates and
  one button ran past their column at 320 px. CI found it (run 50962160767,
  6 rendered tests). The layout now follows measured widths. The check asks
  for a wide font by name, so a Mac shows it too
  (`test_a_wider_host_font_cuts_nothing`).
* At 320 px a period's mark lay over today's square. Same commit, checked by
  `OVERLAPS`.
* At 390–430 px the open calendar cut a suggestion's diamond when a period
  began on the same date, by up to 6 of its 7 px. Found on a picture: the
  checks looked at text, and a mark has none. Marks now go under the number.
  Every rendered check asks for it (`CUT_MARKS`): six tests failed before,
  all 26 pass after.

## Already right before

These passed on `e17c252d` and are kept as tests:

* The last instalment of a monthly payment counts once, on its date, and not
  in the next month.
* Fuel recorded before a schedule began is a fact: nothing is held, nothing
  is asked.
* The same schedule said again after "just a limit" stands (two cases).
* Refusing MITA's periods does not undo the days the user gave.

## Disputed or not determined

* **The saved rent of €700** (an earlier version of this line said dollars):
  **resolved on 2026-12-22**. The owner's new account, onboarded from the
  start, has no such payment. The old one was probably October's test data,
  which is not proven (`../release-2.12/rent-700.md`).
* **One `get_setup_status` error (−32603)** seen in ChatGPT: cause UNKNOWN.
  Staging's logs hold no failed call, so it is not guessed at.
* **A bill due earlier in the month, in a plan begun later**, counts as
  overdue until a payment is recorded for it. That is the existing rule for a
  saved bill whose first date is in that month; it was not changed.
* **"Saturday or Sunday"**: MITA proposes the last of the named days, says it
  is a proposal and asks. Choosing the first day would be as defensible.

## Found during the staging checks, not changed

**A long batch of expenses is slow.** 23 expenses in one `add_transactions`
call took 14.3 s on staging. The answer was right. It is not new: the same
batch on one Mac takes 3.9 s on 2.12.0 and 3.9 s on 2.13.0 (three runs each).
Each expense is applied to the month on its own, in order, and the month is
worked out again after each one. The limit is 25 expenses a call. A single
expense takes about 0.4 s. A retry with the same key records nothing twice.
Working the month out once per batch would be faster, but it changes the
ledger code that the app shares, so it is a change of its own, with its own
tests, after the owner's word.

## Storage: no migration in this release

Neither question needed a new schema. Two marks are kept in the plan rows
that already exist (`daily_plan.plan_json`): the day a line's schedule began
(`_mita_schedule_since_v1`) and "only this month"
(`_mita_only_this_month_v1`). A mark lives and goes with its month's plan.

**Proposal for later, not needed now.** MITA does not store the user's answer
to "was this amount for the whole month or only for the rest of it?". It sees
the answer only in what the user saves next. A line saved in a second month
is therefore read as a monthly limit, also when the question was left
unanswered. A small table (user, line, month, meaning, date said) would keep
the answer itself. It needs a migration and the owner's decision.
