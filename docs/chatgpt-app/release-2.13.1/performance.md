# Why 23 expenses took 14.3 seconds (2026-12-22)

A report and a proposal. **No code was changed**: the slow part is shared with
the mobile app, so it waits for the owner's word.

## The cause

MITA works out the whole month's plan again after every single expense of the
list. Inside each of those it also writes the plan to the database after every
overspent day. For 23 expenses that made 321 rounds of writing and 27,068
rewritten plan rows, for a month that has 327.

It is not new: 2.12.0 and 2.13.0 take the same time for the same list
(3.9 s on one Mac). One or two expenses, the usual message, are quick:
0.2 to 0.6 s on staging.

## Measured on one Mac

The review harness's fictional family, over HTTP, every statement counted.

| | |
|---|---|
| The whole call | 3.88 s |
| In the database | 2.66 s, of which 2.33 s is rewriting `daily_plan` |
| In Python | 1.2 s |
| Statements | 868 |
| First expense of the list / the last one | about 60 ms / about 280 ms |

Each expense costs more than the one before, because every overspent day so
far is worked out again. A full list (25) into a month that already holds 25
to 100 expenses takes 6.2 to 7.3 s and does not grow further.

## Measured on staging

| | |
|---|---|
| 23 expenses, 2.13.0, 2026-12-22 07:08:39–07:08:53 UTC, three other check scripts running at the same time | 14.3 s |
| Processor time in that minute (07:08–07:09) | the service 11.9 s, the database 6.1 s, for everything that ran |
| Where they run | one Railway region (`asia-southeast1`), so distance is not the cause |
| The same list with nothing else running | see `evidence.md` §5 |

So the time is processor work, on a slower processor than the Mac's.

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

Tried on copies of the code outside the repository. For 16 random lists (2 to
25 expenses, two months, much overspending) every resulting row was compared
with today's code.

| | Today | A | B |
|---|---|---|---|
| 23 expenses | 3.8 s | 2.0 s | 0.16 s |
| 25 more in a month that already has 25–100 | 6.2–7.3 s | 2.7–3.9 s | 0.2–0.3 s |
| One expense in such a month | 0.23 s | 0.23 s | 0.18 s |
| Plan rows rewritten for the 23 | 27,068 | 11,106 | 283 |
| The month's plan and the expenses | — | identical | identical |
| The history of moved money (`redistribution_events`) | — | identical | **a decision is needed** |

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
history, with about 60 % fewer writes.

**B. Work out the month once for the whole list.** `add_transactions_to_ledger`
in `expense_tracker.py` records all expenses first and then rebuilds each
month once. Only ChatGPT sends lists; the app records one expense at a time
and would not change. The open question is the history the app shows: today it
gets one entry per expense that moved money. With B it would get one set for
the whole list.

**Recommendation:** not needed for the release. After it, A on its own
(small, no visible change), then B once the history question is answered.
