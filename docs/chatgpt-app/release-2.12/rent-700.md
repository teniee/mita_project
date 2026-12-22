# The disputed rent of €700 — closed on 2026-12-22

## Status: RESOLVED. Not a release blocker

The amount was **EUR 700**. On 2026-12-22 the owner deleted the old account,
made a new one and went through the onboarding from the start: no unexpected
rent appeared. (Reported by the owner; the session did not see that account.)

**Where the old record came from: probably test data, not proven.** The
October acceptance script has exactly this recurring payment: "My rent is
€700 every month on the first." (`../staging-acceptance-v2.md` §6, step 2).
The staging database was never read to prove it. By the owner's decision
nobody will: the question is closed.

**What keeps an invented payment out:**

* `tests_mcp/test_fresh_account.py`: an account made on the real sign-up page
  goes through the onboarding from the start, and no income, bill, expense or
  budget line appears that the person did not state, in any table or on any
  surface;
* `test_write_tools_carry_no_example_amounts`: no text the model reads holds
  an example amount it could copy;
* a saved payment nobody confirmed is asked about before any budget
  (`tests_mcp/test_obligation_review.py`).

---

*Everything below is the record of 2026-12-19, kept as history.*

## Verdict then: UNKNOWN — the read-only run on staging was never made

The brief authorised a narrowly scoped, READ-ONLY look at the record in the
verified staging database. On 2026-12-19 the staging target was verified
from outside (project `mita-mcp-staging` `497476f2…`, its only environment
`staging` `0f67cf7a…`, services Postgres `0d97d1f6…` and `mita-mcp-staging`
`833466fc…`, no TCP proxy on either, no SSH key registered, live build
`38a3e6f` / deployment `f3af946d`). Reaching the database needs a temporary
SSH key on the owner's Railway account (staging has no public database
endpoint, by the owner's rule); **registering that key was refused by the
operator's permission system**. The key was never registered, the local key
and agent were deleted, and **nothing was read from or written to staging**.
MITA stores no conversation text, so no verdict is possible from the
repository alone.

## What is known without the database (verified in git and the records)

1. **Every staging build since 12 October 2026 showed ChatGPT a €700 rent as
   an example.** `add_recurring_expense`'s description read "Save a
   repeating obligation the user tells you about, e.g. 'My rent is €700 …'"
   from `eb34225d` (2026-10-12) until `849220f7` (2026-12-18); the onboarding
   skill listed "My rent is €700 every month on the first." from `3ea899b9`
   (2026-10-12) until `4edff83e` (2026-12-19). Both are in the build live on
   staging now (`38a3e6f`). A model can copy an example amount when a user
   names a payment without one. 2.12 removes every example amount from
   model-facing text (`test_write_tools_carry_no_example_amounts`; the skill
   says "My rent is [amount], due on the [day] of every month.").
2. **The owner's own October acceptance said exactly this.** The real-ChatGPT
   script (`staging-acceptance-v2.md` §6, run by the owner and reported
   2026-10-18) has step 2 "My rent is €700 every month on the first." on an
   account created for it ("a fresh test e-mail"), with €2,500 net, €400
   savings and a household of two — the profile of the brief's disputed
   history. §8 records it CHATGPT VERIFIED ("rent €700 monthly, next due
   1 Nov 2026"). If the owner's ChatGPT is still connected to that account,
   the row is that conversation's.
3. **On 2026-12-10 the account identified by the owner's stated facts held no
   700.** The final-sprint record (`staging.md`) found exactly one account
   with income 2,000 and live saved payments 30 / 70 / 270, all saved from
   ChatGPT. A Rent 700 is therefore in another account, or was saved after
   that date — the read-only run decides which.
4. **`scripts/mcp/e2e_v2.py` is the weakest lead**: it saves "Rent" 700.00,
   but only in an account it signs up itself (a random `example.test`
   address) and deletes at the end; it cannot write into an existing account
   without that account's password.

## The read-only run (never made; not needed any more)

`scripts/mcp/staging_rent_provenance.py` (one `READ ONLY` transaction,
`statement_timeout` 30 s, staging-guarded; prints labels, booleans, counts
and times — never an address, a token or a key):

1. `--find-owner-by-facts <0600 file>`: the one account with income 2,000 and
   live saved payments 30 / 70 / 270; its address only in the 0600 file.
2. `--owner-email-file <that file>`: every saved payment of 700.00 that reads
   like rent, per row — whose account (the owner's: yes / no), the kind of
   address (e2e / acceptance `chatgpt-v2-*` / seeded / another test /
   "not a test address"), origin (`chatgpt` / `unknown` / `app`), recurrence,
   first date and day, status, `ends_on`, created / updated / processed
   times, linked payments, and the idempotency records that name it (the
   operation and time only); per account: created and last sign-in times,
   the acceptance-v2 profile (income 2,500, savings 400, household 2) and
   markers (Lidl 30.00, fuel 55.00, a deleted coffee 8.00, the receipt of
   13 October), OAuth clients and connections by time, and whether tool calls
   carried a ChatGPT locale (a real ChatGPT conversation, not a script).

Decision rule: **proven** when the row's own `add_recurring_expense`
idempotency record sits in the same account at its creation time, from a
connection that real ChatGPT made (locale present) — then the question left
is what the user typed, which only their ChatGPT history shows; **likely**
when times and markers match without that record; otherwise **unknown**.
Nothing is changed whatever the result.

## What the owner can do without any database step (after 2.12 is live)

In ChatGPT: "That rent isn't mine." → `review_recurring_expense`
(`not_mine`) shows exactly what changes → the owner's yes →
`apply_recurring_expense_review`. Nothing is deleted (undo restores it), a
disputed payment is never counted as paid, and the money the saved plan
holds for it stays held until the owner saves a corrected plan. Verified on
fictional accounts: `tests_mcp/test_obligation_review.py` (not_mine,
stop_from, change_from, correct, undo, retries, stale reviews, linked
payments, two users) and `scripts/mcp/smoke_release_212.py` against a local
server (173/173). On staging: the smoke of 2.13.0, which contains the same
cases (`../release-2.13/evidence-matrix.md` §6).
