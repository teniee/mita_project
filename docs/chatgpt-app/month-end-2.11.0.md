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

## Fixed on the branch — owner decisions of 2026-11-29

Option A was rejected (it would show past payments as overdue without
evidence the user owes them). The owner's rule, implemented:

* **MB-1 — an obligation starts with its first due date.** One change in the
  shared rule (`monthly_obligations.due_dates_in_month`): no date before a
  payment's first date (`scheduled_date`) is ever due, whoever saved it — the
  app's rows already worked so. A bill first due in December asks nothing of
  November and is never overdue there.
* **ME-2 — no average a day without a day ahead.** The shared forecast's
  `safe_daily_limit` is `None` (not applicable), never 0.00, when no day is
  left after today (a month's last day, a month that has ended); the new
  `left_to_spend` (remaining − savings − bills held, the same numerator) is
  what is left — today, on the last day. The calendar's ≈ for today is then
  limited by what is left today, not by 0.
* **ME-3 — the next due date is derived.** `get_recurring_expenses.due_date`
  is the payment's next real date on or after today, from its own rule and
  requested day (`monthly_obligations.next_due_on_or_after`); the stored row
  keeps its first date and its day.

No writer accepts a past first date (ChatGPT refuses `first_date` before
today, the app `scheduled_date` before today), so an outstanding past
obligation exists only when the user scheduled it before its date passed:
it keeps that date and is shown unpaid on it. A newly saved payment starts
at its next date. Recording a debt for a date already past would be a new
feature (not in scope).

### Before and after (MITA's tools in process, `tests_mcp/test_first_occurrence.py`)

| Case | Before | After |
|---|---|---|
| The five bills saved 29 Nov — November budget preview | bills 1,105.00 on 5/15/20/25/30 Nov; plan 2,720.00; unallocated 480.00 | bills **600.00** (rent, 30 Nov); plan **2,215.00**; unallocated **985.00** |
| — forecast `commitments_reserved` / left to spend | 1,105.00 / 1,115.00 | **600.00** / 1,115.00 |
| — `get_recurring_expenses.due_this_month` (four bills) | 5/15/20/25 Nov, outstanding | **none** |
| — calendar bills / "Bills & commitments" lines | rent / five lines | rent / **rent** |
| — December | five bills, 1,105.00, 5/15/20/25/31 Dec | unchanged |
| "I paid the car loan, 270" on 29 Nov, or "…on the 15th" (dated 15 Nov), no due date | paid 15 **Nov** | **refused, ChatGPT asks**: "Car loan is first due on 2026-12-15 in MITA, after this expense … if this expense paid the 2026-12-15 payment early, send obligation_due_date 2026-12-15; if it paid an earlier one, record it without obligation_ref" — never linked by itself from before the first date's month (it may have paid a November loan MITA never held); within 1–14 December it is plainly the 15 December payment made early and links by itself |
| The same with `obligation_due_date` 2026-11-15 | accepted | refused: "2026-11-15 is before the first due date of Car loan (2026-12-15)" |
| Early payment, explicit: 100 on 29 Nov with `obligation_due_date` 2026-12-15, then 170 on 2 Dec (no date needed in the first date's month) | — | one date, 15 Dec: paid 270.00, outstanding 0.00 |
| Weekly bill first due Wed 18 Nov, payment dated Wed 11 Nov (a week or more before) | paid 11 Nov | refused, asked (not the 18th's); within the week before the 18th it links by itself |
| Weekly "every Wednesday", saved Thu 12 Nov | 4, 11, 18, 25 Nov | **18, 25** Nov |
| Saved on or before its day (10 Nov for the 12th; 15 Nov for the 15th) | that date this month | unchanged |
| Legacy (category) plan, car loan first due 15 Dec | November held 270.00 of transport | **0.00** — everyday money (a rent, mortgage or utilities PLAN line in a legacy month is still held by its category — R3's rule for those lines, unchanged: that is the plan line the user stated, not the saved payment) |
| A plan laid out under the old rule (bill lines on 5/15/20/25 Nov) | held 1,105.00 | held **600.00**; stored plan unchanged (2,720.00); the four lines hold nothing (the rule for a bill no longer due), so 1,620.00 is left; saving the month again lays it out: 2,215.00 |
| 28/29/30/31-day months ("the 31st" first due 30 Nov; "the 29th" first due 28 Feb 2027) | — | 30 Nov, 31 Dec, 28 Feb 2027, 30 Apr, 29 Feb 2028; Jan 2027 none, 28 Feb, 29 Mar |
| ME-3: rent ("the 31st", first 30 Nov) read 1 Dec / 1 Feb; phone (first 5 Dec) read 6 Dec | 30 Nov / 30 Nov; 5 Dec | **31 Dec / 28 Feb 2027; 5 Jan 2027**; stored first date 30 Nov, day 31, unchanged |
| ME-2: 30 Nov — forecast `safe_daily_limit` / calendar `average_per_day` | 0.00 / 0.00 | **null / null**; `left_to_spend` 1,115.00 |
| — the ≈ for today | 0.00 (capped at 0) | **1,115.00** (what the flexible budgets hold, never more than what is left today) |
| — the calendar card | "€0.00 a day on average · 0 days after today" | "**€1,115.00 left today** · the month's last day, so there is no average a day"; "How is this worked out?" shows "not applicable — no day after today"; the image "n/a — last day" |
| — a month that has ended (shared engine) | `safe_daily_limit` 0.00 | null |

### Impact audit (every reader and writer of the rule)

| Surface | Reads | Effect |
|---|---|---|
| ChatGPT budget preview / save (`budget_draft`) | `due_dates_in_month` | a bill counts from its first date; a month saved later holds only its own bills |
| Shared forecast reserve (`obligation_lines.month_commitments`, ChatGPT and `GET /api/budget/forecast`) | `dated_obligations` | the same dates; nothing held before a first date |
| Month rollover (`monthly_plan_service`, the app's months) | `dated_obligations` | a new month lays out a bill from its first date |
| Calendar (`queries/calendar.py`) | `counts_in_month`, `occurrences_in_month` | unchanged drawing; commitments now match it |
| `get_recurring_expenses` | `due_dates_in_month`, `next_due_on_or_after` | `due_this_month` from the first date; `due_date` derived (ME-3) |
| Payment linking (`writes/obligation_payments`) | `due_dates_in_month` | a date before the first date is refused; an expense dated before the first date links by itself only within that date's month (weekly: the week before), otherwise ChatGPT asks; the rest of the default is unchanged |
| Writers (`add_recurring_expense`, `POST /api/scheduled-expenses`, the legacy processor) | — | unchanged: none accepts a past first date |

* **Shared money engine:** the dates only; no formula, allocation method or
  stored row changes. ME-2 changes `safe_daily_limit` only where no day is
  left (None instead of 0.00) and adds `left_to_spend`.
* **Existing mobile users** (production runs `main`; none of this is
  deployed): at the merge their scheduled expenses become `unknown` (0045);
  with this fix such a row is held from its own date, as the app's rows
  are — before it, the PR held a monthly row in the month before its date.
  `GET /api/budget/forecast` returns `safe_daily_limit: null` (was 0.0) on a
  month's last day and for past months, and a new `left_to_spend`; the
  Flutter app does not call it (no reference in `mobile_app/lib`). The
  scheduled-expense impact (`POST /api/scheduled-expenses`) divides by at
  least one day and is unchanged.
* **Saved plans:** never rewritten. A plan laid out under the old rule keeps
  its lines; a bill line for a date the bill no longer has holds nothing and
  its money is free (the existing rule for a cancelled bill) until the user
  saves the month again. Such plans exist only on staging (no production
  MCP).
* **ChatGPT:** what the user is told when saving ("next due 5 December") is
  now what every figure uses.
* **Existing links on staging:** an expense linked before the fix to a date
  before its bill's first date pays no active date; relinking it
  (`update_transaction`) moves it to the first date. Production has no
  links (the table is new in this PR).

### Independent review (2026-11-29) and what changed after it

A separate reviewer checked the change read-only (every reader and writer,
13,736 brute-force cases of `next_due_on_or_after` against
`due_dates_in_month`: no mismatch; no other path counts before a first date).
It found one **blocker**, fixed: linking by default sent an expense dated
before a payment's first date to that first date (e.g. a November car-loan
payment recorded on 29 November marked 15 December paid, releasing an unpaid
December bill). Now an expense from before the first date's month (a weekly
payment: a week or more before it) is refused with a question; one within
that month is plainly the first date paid early and links as before (the
existing early-payment tests are unchanged).
Also acted on: the staging scripts (`e2e_v2.py` saves its rent on today's
day; `smoke_envelopes_2100.py` derives the loans of the month from their
first dates and the last-day cap from `left_to_spend`;
`calendar_widget_review.py` links a payment only from its bill's first date;
`smoke_behavioral_270.py` documents its 1st–9th window); the preview names
only regular payments starting later (as `get_setup_status` counts them),
at most ten; last-day wording in the tool text, the component's note and
three schema descriptions; `add_recurring_expense` says when a bill saved
after its day starts. Left as documented limits: a legacy month's rent /
mortgage / utilities plan line (R3, above); a plan saved before the fix
keeps its stale bill lines in "Bills & commitments" (staging only); an
expense linked before the fix to a date before its bill's first date pays
no active date until relinked (staging only); `get_recurring_expenses`
gives the next date even when it is already paid early (`due_this_month`
says paid); a negative `left_to_spend` shows as "−€… left today".

## On staging — 30 November and 1 December 2026 (`ae95f9c`, deployment `f579a497`)

Owner authorisation of 2026-11-30 (staging only). Full record:
`staging.md` → "MCP 2.11.0 MB-1 / ME-2 / ME-3 re-pin".

**A plan saved under the old rule, before and after the deploy** — the
29 November month-end account (five bills saved after four of their days,
November's budget saved), read through MITA's tools on 30 November on
`7893eca` and again on `ae95f9c`; nothing written in between:

| On 30 November (the last day) | Before (`7893eca`) | After (`ae95f9c`) |
|---|---|---|
| Plan (status, forecast, calendar) | 2,720.00 | **2,720.00** — the saved plan is not rewritten |
| Held for bills (forecast and calendar) | 1,105.00 | **600.00** — the rent only |
| Left to spend | 1,115.00 (calendar; the forecast had no such field before `ae95f9c`) | **1,620.00** in both |
| Average a day | 0.00 | **none** (no day after today) |
| ≈ for today | 0.00 (capped) | **1,115.00** (the flexible budgets, not capped) |
| Bills drawn in November | the rent | the rent |
| `get_recurring_expenses` due in November | all five | **the rent only**; the others' next dates in December |
| Bills & commitments lines | 5 (1,105.00) | 5 (1,105.00) — **the documented limit**: the four stale lines (505.00) stay listed, held by nothing, until the month is saved again |

**A plan saved under the new rule** (the operator's month-end account, the
same facts saved on 30 November): held 600.00, plan 2,215.00, unallocated
985.00, left today 1,115.00, no average, ≈ 1,115.00; each bill saved after its
day answered "Its day this month has passed: MITA counts it from its first
due date, 2026-12-…, and holds nothing of it this month." Rendered from
staging's component on both engines at 320–900 px: "€1,115.00 left today ·
the month's last day, so there is no average a day".

**The month change, 1 December** (both month-end accounts; the owner's read
only, the operator's identical account written):

| On 1 December | Result |
|---|---|
| November (ended) | the rent only: 600.00, 30 November, **overdue** (unpaid); left when the month ended 1,115.00; no average a day; nothing of the other four |
| December | the five bills on 5 (upcoming), 15, 20, 25 and 31 (later); **no saved budget** in status, forecast or calendar — nothing estimated or copied from November |
| `get_recurring_expenses` | next dates 5, 15, 20, 25 Dec and the rent **31 Dec** (stored first date still 30 Nov: ME-3); each due once in December, unpaid. Listed by stored first date, so the rent comes first (G2-W2) |
| Expenses | none in November or December: no saved bill became an expense |
| "I paid the car loan, 270" (1 Dec) | linked by itself to **15 December** (paid early in its first month): outstanding 0.00; the same call retried wrote nothing |
| A phone payment dated 30 November | **refused**: "Phone is first due on 2026-12-05 in MITA, after this expense (2026-11-30)… Ask the user…" — never silently paying 5 December |
| An explicit due date of 5 November | refused: before the first due date |

