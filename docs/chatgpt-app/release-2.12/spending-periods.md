# MITA 2.12.0 — spending periods and today's answer

> **Update 2026-12-25 (2.14.0, `../release-2.14/` §7).** Three rules changed,
> marked in the text below: a payday that would leave fewer than four days on
> either side starts no period, and paydays divide only money for outings; the
> month's last period holds everything that is left of its budget; the reason a
> period has less names what took the money. Saved decisions stay in the
> database. A split at a payday that MITA would not propose any more is shown as
> its proposal again.

Owner briefs 2026-12-18 (§7, §8) and 2026-12-19 (§3). Engine:
`app/services/core/engine/spending_windows.py` (pure, integer cents,
deterministic). Tools: `get_spending_now` (read), `set_spending_windows`
(write), the `windows` block of `get_calendar_month`, component v8.

## Rules

* **A budget is not divided by days.** A flexible line with no days the user
  named may be split into periods: MITA's proposal (`mita_proposal`, status
  `proposed`) or the user's own (`user_changed`). A period is a share of one
  budget in time, never a daily amount and never a date's amount. No daily
  average is ever added to a period amount.
* **Which periods MITA proposes** depends on the kind of spending, never on a
  universal split:

  | Kind (`rationale_code`) | Lines | Proposal |
  |---|---|---|
  | `weekly_staple` | groceries, fuel, public transport and other staples bought again and again | a period a week from the plan's start; fewer than 4 days left join the week before |
  | `until_next_payday` | spending a few times a month, for a user paid **twice a month** (stated paydays) with a payday still ahead | one period per paycheck, each lasting until the next payday. Since 2.14.0 no period is shorter than 4 days (`MIN_PERIOD_DAYS`): paid on the 15th and the last day, the last day alone was a period with a third of the money. A budget MITA cannot place (car maintenance, home) is not divided by paydays: it is one amount for the month |
  | `flexible_until_month_end` | spending a few times a month otherwise | one period to the month's end |
  | `occasional_one_period` | occasional purchases (clothing, hobbies) | one longer period |
  | `user_windows` | the user's own | kept exactly, to the cent (they must add up to the line) |

  A line with stated days (planned purchases) or a reserve gets no periods.
* **The user decides**: accept, change (their own periods), reject (never
  proposed again that month), keep only a monthly limit, or reset
  (`set_spending_windows`, stored in `mcp_window_decisions`, keyed by the
  plan revision — a changed plan makes an own split stale and MITA proposes
  again). Reads never write.
* **A plan begun mid-month.** Periods start on the day the month's plan was
  FIRST saved in ChatGPT (`_mita_plan_saved_on_v1` on the plan rows, stamped
  by `replace_month_plan(saved_on=…)` with the user's local day and kept by
  later saves). A plan saved on December 18 has periods 18–24 and 25–31 —
  never a period that ended before the plan existed, so no money is locked
  in one. Spending recorded earlier in the month still counts
  (`spent_before_start`) and comes out of the open periods. MITA does not
  assume the earlier part of the month was unspent either: while a line is
  still MITA's proposal with nothing recorded before the start,
  `earlier_spending_question` asks once ("This month's plan began on Dec 18.
  If you already spent on … tell me roughly how much and I'll record it");
  the answer is recorded as expenses. A month the rollover or the app laid
  out has no stamp: its periods run from the 1st and the money of ended
  periods is **held** and asked about, never assumed still on hand. Since
  2.14.0 the month's **last** period has it as part of what is left
  (`from_ended_periods`), because no later one is left to keep it for: one
  budget had said "86.30 through Dec 31" and 220.50 left. MITA still asks once
  whether any of it went on something not recorded.
* **Spending** in a period comes out of it first; beyond it, from money held
  from ended periods, then proportionally from the open periods.
* **When the month has less than the budgets hold** (since 2.14.0), the open
  periods give way in proportion, and `limiting_factor` names the cause:
  `spending_elsewhere` (a budget went over, or spending was in none),
  `income_does_not_cover`, or `bills_and_savings_first`, which until 2.13.2 was
  said whatever the cause was.
* **Today's answer** (`get_spending_now`): today's periods with what is left
  and the date each has to last until, suggested purchases for today, what
  is held from ended periods (a question, never assumed on hand), what is
  protected (bills not paid yet, savings), and the safe average apart and
  named. MITA never sees a bank balance and never invents one.
* **No plan**: actual spending only, every budget remainder `null` — never a
  false deficit.

## Verified (tests, real PostgreSQL)

| Check required by the brief | Test |
|---|---|
| 200 over four requested refuelling opportunities = 4 × 50.00 | `test_spending_windows_tools.py::test_fuel_four_times_a_month_is_four_weekly_periods`, `test_spending_windows.py::test_four_weekly_windows_of_fifty` |
| Custom 40 / 65 / 45 / 50 kept exactly | `test_spending_windows_tools.py::test_the_users_own_periods_are_kept_exactly`, `test_spending_windows.py::test_stated_amounts_are_kept_exactly` |
| 42 → 158 left; edited to 45 → 155; deleted → 200 | `test_spending_windows_tools.py::test_an_expense_and_its_change_and_its_deletion` |
| …reconciled after every change across preview, saved plan, status, forecast, summary, calendar and spending-now | `test_spending_windows_tools.py::test_every_surface_agrees_after_each_change` |
| 199.99 to the cent | `test_spending_windows.py::test_199_99_over_three_windows_adds_up_to_the_cent`, `test_windows_conserve_the_line_to_the_cent` |
| A plan created on December 18 | `test_spending_windows_tools.py::test_a_plan_created_on_december_18`, `test_spending_windows.py::test_a_plan_saved_on_the_18th_starts_its_periods_on_the_18th` |
| No money locked in expired proposed periods; the full income not assumed available | same, and `test_a_plan_from_the_1st_read_on_the_18th_holds_ended_periods`, `test_money_left_in_an_ended_period_is_asked_about` |
| Earlier actual transactions kept and counted | `test_spending_windows.py::test_spending_before_the_plan_began_still_counts` |
| Minimum missing cash-flow information asked | `earlier_spending_question` in `test_a_plan_created_on_december_18` |
| Accept / change / reject / limit only / reset | `test_limit_only_and_reject_are_respected`, `test_own_periods_that_no_longer_fit_the_plan_are_proposed_again`, `test_an_accepted_proposal_says_so` |
| Paydays (twice a month) | `test_spending_windows.py::test_paid_twice_a_month_a_period_per_paycheck` |
| Never 31 × 6.45 | `test_never_thirty_one_rows_of_six_forty_five` |
| No plan + 360 spent → 360 and null remainders | `test_spending_windows_tools.py::test_no_plan_and_360_spent`, `test_release_212_defects.py::test_no_plan_and_spending_is_no_false_minus` |
| Calendar v8 draws periods apart from amounts, never in the image | `test_calendar_rendering.py::test_the_calendar_draws_periods_apart_from_amounts` |

## Limits (stated, not hidden)

* Paydays split a line only for users paid twice a month; a monthly payday
  does not change the proposal (the kind of spending decides). Weekly pay has
  no stated days, so it divides nothing.
* Category-specific proposals use the kind of spending, the stated pattern,
  the user's own records and the paydays; MITA does not see a bank balance,
  so "money available now" is MITA's plan minus what is recorded, held and
  protected — the earlier-spending question closes the gap for a plan begun
  mid-month.
