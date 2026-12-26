# Why 23 expenses took 14.3 seconds (2026-12-22)

A report and a proposal. **No code was changed**: the slow part is shared with
the mobile app, so it waits for the owner's word.

## The cause

MITA works out the whole month's plan again after every single expense of the
list. Inside each of those it also writes the plan to the database after every
overspent day. For 23 expenses that made 321 rounds of writing and 27,068
rewritten plan rows, for a month that has 327.

All that is **about 2,400 trips to the database for one list**. On a Mac a trip
costs almost nothing, because the database is on the same computer. On staging
it crosses a network, so the time depends on the machine Railway gives the
service: **14.5 s on this morning's machine, 6.5 s on the present one, with the
same code**.

It is not new: 2.12.0 and 2.13.0 take the same time for the same list
(3.9 s on one Mac). One or two expenses, the usual message, are quick:
0.1 to 0.5 s on staging.

## Measured on one Mac

The review harness's fictional family, over HTTP, every statement counted.

| | |
|---|---|
| The whole call | 3.88 s |
| In the database | 2.66 s, of which 2.33 s is rewriting `daily_plan` |
| In Python | 1.2 s |
| Statements | 868 |
| Trips to the database | 2,407 |
| First expense of the list / the last one | about 60 ms / about 280 ms |

Each expense costs more than the one before, because every overspent day so
far is worked out again. A full list (25) into a month that already holds 25
to 100 expenses takes 6.2 to 7.3 s and does not grow further.

## Measured on staging

The same calls by a new fictional family each time, inside the service, on
2026-12-22:

| UTC | Build | 23 expenses | 2 expenses | Save a budget | The calendar | List of expenses |
|---|---|---|---|---|---|---|
| 07:08, three other check scripts running | 2.13.0 | 14.3 s | | | | |
| 10:15, **nothing else running** | 2.13.0 | **14.5 s** | 0.51 s | 0.90 s | 0.26 s | 0.11 s |
| 11:10, **nothing else running** | 2.13.1 | **6.5 s** | 0.15 s | 0.37 s | 0.09 s | 0.03 s |
| 11:13, nothing else running | 2.13.1 | 6.3 s | 0.17 s | | | |

* **2.13.1 is not the reason it got faster**: the code of these calls is the
  same in both builds. Every call, short or long, became 2.2 to 3.4 times
  faster at once. So the reason is the machine: Railway chooses one anew for
  every deployment. This is a conclusion, Railway does not name the machine.
  The next deployment can be slow again.
* **The other scripts were not the reason it was slow**: alone it took the same.

Worked out from the times of five calls and their number of trips, not measured
directly:

| 23 expenses | 10:15 | 11:10 |
|---|---|---|
| One trip to the database and back | 2.7 to 2.9 ms | 0.7 to 0.8 ms |
| Waiting for 2,400 trips | 6.5 to 7 s | 1.6 to 2 s |
| Work of the two processors | 7.5 to 8 s | 4.5 to 5 s |

The Mac with a delay added to every trip shows the same dependence:

| Delay, there and back | 23 expenses | 2 expenses | List of expenses |
|---|---|---|---|
| none | 4.0 s | 0.05 s | 0.03 s |
| 2 ms | 12.7 s | 0.48 s | 0.11 s |
| 3 ms | 15.2 s | 0.60 s | 0.14 s |

### 2026-12-23: slow without a new build

From the service's own log. The 23 expenses are one call, the rest are medians:
of 2 to 7 calls on the first deployment, of 13 to 41 on the second. Other
checks were running in both.

| Deployment | 23 expenses | Save a budget | The calendar | List of expenses |
|---|---|---|---|---|
| `d2cd4ff4`: the 2.13.1 of 11:10 above, moved by Railway itself at 21:42 | not measured | 5.4 s | 1.7 s | 0.56 s |
| `82558f64`: the release candidate `21a5a7eb`, just deployed | 7.1 s | 0.34 s | 0.09 s | 0.03 s |

* **A service can become slow without anybody changing it.** The first line is
  the same image that needed 0.37 s, 0.09 s and 0.03 s before Railway moved it.
  Every call was 5 to 30 times slower, the shortest ones too, so it is the
  machine or its way to the database. Railway does not say which.
* A new deployment ended it. For production: look at the times in the log after
  the deployment and in the days after, and deploy again if they are slow.

## Is it safe while it is slow?

Checked on a local server slowed down to 26 s for the list:

| Case | Result |
|---|---|
| The same request again after 2 s | It waits 10 s, then answers "temporarily unavailable. No data was changed; try again shortly". The first one finishes: 23 recorded. Sent once more: `already_recorded`, still 23 |
| Another expense by the same person meanwhile | The same answer after 10 s; nothing recorded; it can be sent again |
| Reading the budget meanwhile | 0.2 s |
| ChatGPT gives up after 3 s | The server finishes: 23 recorded. The same request again: `already_recorded`, still 23 |
| The server is killed in the middle | Nothing recorded. The same request after the restart records 23, once |

* **All or nothing:** the whole list is one database transaction.
* **No duplicates:** the request's key is stored in that same transaction. Two
  real purchases that look alike are still two: MITA never removes duplicates
  by content.
* **Time limits:** MITA's 10 s limit is for one statement, not for the call,
  so it does not cut a long list. OpenAI's documentation names no limit for a
  tool call. How long ChatGPT really waits is not known.

Not covered by the key: if ChatGPT made up a *new* key for the same list, MITA
would record it twice. The tool's description tells it to keep the key when it
repeats a request.

## Proposal

Tried on copies of the code outside the repository.

| 23 expenses | Today | A | B | C | B and C |
|---|---|---|---|---|---|
| Trips to the database | 2,407 | 2,271 | 436 | 1,203 | 187 |
| On the Mac | 4.0 s | 2.3 s | 0.2 s | 3.8 s | 0.2 s |
| **With a slow network, 3 ms a trip** | **15.2 s** | 11.7 s | 1.8 s | 10.3 s | **0.9 s** |
| Plan rows rewritten | 27,068 | 11,106 | 283 | 27,068 | 283 |
| The month's plan and the expenses | — | identical | identical | not touched | identical |
| The history of moved money (`redistribution_events`) | — | identical | **a decision is needed** | not touched | as B |

For A and B every resulting row was compared with today's code over 16 random
lists (2 to 25 expenses, two months, much overspending).

**A. Write the month once per expense, not after every overspent day.** One
line in `app/services/core/engine/realtime_rebalancer.py`
(`rebalance_after_overspend`): when the caller holds the month's rows, it also
writes them.

```diff
             if commit:
                 db.commit()
-            else:
+            elif month_rows is None:
                 db.flush()
```

The mobile app uses the same line. It would see the same amounts and the same
history. Over a network it helps little, because most trips stay.

**B. Work out the month once for the whole list.** `add_transactions_to_ledger`
in `expense_tracker.py` records all expenses first and then rebuilds each
month once (A's line included). Only ChatGPT sends lists; the app records one
expense at a time and would not change. The open question is the history the
app shows: today it gets one entry per expense that moved money. With B it
would get one set for the whole list.

**C. Let the database driver remember its statements.** `app/core/async_session.py`
switches that memory off for a connection pooler (PgBouncer) that does not
stand between MITA and its database on staging. Without the memory there are
twice as many trips. No amount and no rule is involved, and every call gains:
the calendar 77 trips → 44, saving a budget 210 → 96. It would need a switch
for the ChatGPT service only (the app's server stays as it is) and a test of a
migration that runs meanwhile: a remembered statement can then fail once.

**Recommendation:** none is needed for the release. After it: C, then B once
the history question is answered. They cut the trips, so a slow machine would
matter much less. A alone is not worth a change to the app's code.
