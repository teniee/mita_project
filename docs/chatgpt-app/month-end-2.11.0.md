# Month-end findings — MITA 2.11.0 (2026-11-29)

Found while dating the owner's acceptance script (`acceptance-release-2.11.0.md`)
and reproduced through MITA's own tools: locally as of 12:00 Sofia on
30 November and 1 December (in process, `tests_mcp` harness, real tools and
database), and on **staging** on 29 November (`7893eca`, deployment
`7007919d`, the fictional "month-end" account, which the owner's part 6 uses).
Nothing here was changed: the release scope is frozen and these need owner
decisions.

The scenario is the acceptance's own: income 3,200, savings 500; phone 45 on
the 5th, car loan 270 on the 15th, home insurance 120 on the 20th, laptop loan
70 on the 25th, rent 600 on the 31st; a budget of seven lines, 1,115.00; all
saved on 29 (staging) or 30 (local) November.

## MB-1 — RELEASE BLOCKER: a bill saved after its day is held this month but missing from the calendar

| What the user sees | Phone, car loan, home insurance, laptop loan (their November day has passed) | Rent |
|---|---|---|
| `add_recurring_expense` (ChatGPT's answer when saving) | next due **5, 15, 20, 25 December**; no word about November | 30 November, "November has no day 31" |
| `preview_monthly_budget` → the budget the user saves | fixed obligations due **5, 15, 20, 25 November** | 30 November |
| `get_recurring_expenses` → `due_this_month` | 5, 15, 20, 25 November, **outstanding** | 30 November, outstanding |
| `get_budget_forecast` | `commitments_reserved` **1,105.00** — all five held | |
| Calendar, "How is this worked out?" | "− Held for bills €1,105.00" | |
| Calendar, "Categories → Bills & commitments" | all five, nothing paid ("€270.00 left" …) | €600.00 left |
| Calendar dates, "Bills this month", bill reminders | **absent** | Mon 30 November |

On staging (29 November): left to spend 1,115.00, "bills due after today"
600.00. **€505 of the €1,105 held belongs to four bills the November calendar
does not show**, and the user was told their next date is in December.
30 November (local) is identical. On 1 December the same account's November
(now past) still holds all five and draws only the rent (overdue); December
draws all five on 5, 15, 20, 25 and 31 December.

**Not month-end only.** It happens to every monthly bill saved after its day
of the current month — anyone who starts mid-month — and to a weekly bill's
earlier weekdays of the month.

**Intentional?** Each half, yes, and pinned:

* money — `monthly_obligations.due_dates_in_month` for ChatGPT and unknown rows
  ("a bill saved after this month's date has passed is still this month's":
  `scheduled-obligations-safety.md`; 2.5.0 F-8, kept by Gate 1),
  `test_a_row_made_in_the_app_never_counts_before_its_own_date`;
* calendar — `queries/calendar.py` draws a bill only on or after the date it
  was scheduled for (`day >= payment.anchor`, since `dbdc118`, 2026-10-24),
  pinned by `test_a_payment_saved_after_its_due_day_counts_from_now_on`
  ("October shows no childcare bill, yet the line counts as a commitment in
  October") and five other tests.

**Correct and understandable?** The hold follows the money rule (only a link
pays a saved bill, G0-01). But the forecast and the calendar disagree about
which bills are active this month, the user cannot see — or link from the
calendar — the four occurrences that hold €505, and ChatGPT's own answer named
December. By the owner's rule of 2026-11-29 this is a **release blocker**.

**Options (owner decision; neither is implemented):**

* **A — smallest, money unchanged (recommended).** The calendar draws a
  ChatGPT or unknown bill's occurrences of the month before its saved date
  too: one line in `queries/calendar.py` (`if day >= payment.anchor` goes;
  an app row's earlier dates are already dropped by its origin). Tried
  locally on 30 November: the four bills appear on 5, 15, 20 and 25 November
  as **overdue**, the rent due today, in "Bills this month" and the
  reminders; held 1,105.00 and left to spend 1,115.00 unchanged; 1 December
  unchanged. Six tests pin today's drawing and would change deliberately
  (`test_calendar.py` ×4, `test_bill_due_dates.py` ×1,
  `test_money_consistency.py` ×1). A user who paid those bills before using
  MITA clears them by telling ChatGPT which expense paid each (G0-01 option
  1). Optional, one sentence in `add_recurring_expense`'s answer when this
  month's date has passed ("this month's is also held until you link its
  payment"). Component unchanged.
* **B — money changes.** A ChatGPT bill counts only from its saved date, like
  an app row: releases €505 on 29–30 November and matches ChatGPT's answer,
  but reverses a pinned rule for the forecast, the budget preview and the
  mobile app (app-wide) — a Gate 1-style review.

## ME-2 — the last day of a month: "0.00 a day" with money left (owner decision)

On 30 November (local, the same account): left to spend **1,115.00**,
`average_per_day` and the forecast's `safe_daily_limit` **0.00** (no day after
today), and the average left per day (1,115.00 ÷ 1 day, today included) is
capped to that 0.00 (`flexible_per_day_capped` true). The calendar draws those
figures: "on average a day" 0.00 and "≈0" on today. Pre-existing (the safe
average divides by the days after today; the cap at the safe average dates
from 2.7.0) and part of the open "two divisors" decision
(`calendar-guidance-layer.md` §4). Every month's last day. Smallest options:
on the last day divide by today (1 day), or do not cap when no day is left.

## ME-3 — `get_recurring_expenses` keeps a past "next date" (owner decision)

On 1 December the month-end account's rent has `due_date` **2026-11-30**,
described to the model as "Next date the user scheduled this expense for",
while its `due_this_month` is 31 December and the calendar draws the 31st. A
ChatGPT bill's stored date is its first date and is never advanced (it is
never processed — PR #288 P1), so every bill's "next date" goes stale once
its first date passes; a model answering "when is my rent due?" from that
field would be wrong. Pre-existing. Smallest option: serialize the next
occurrence on or after today from the bill's own rule (presentation only),
or describe the field as the first date.
