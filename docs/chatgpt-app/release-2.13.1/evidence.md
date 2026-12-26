# MITA 2.13.1 — what was wrong, what was done, how it was checked

Owner brief of 2026-12-22. All accounts and amounts are fictional.
"Before" is `374da23a` (2.13.0) unless it says otherwise.

## 1. The US state can be forgotten alone (P-1b)

`update_financial_profile` takes `forget_us_state: true`, only when the user
asks.

| Requirement | Before | Now | Test (`tests_mcp/test_forget_us_state.py`) |
|---|---|---|---|
| Remove only the state | not possible: the state went only with a change of country or the whole account | the state is gone; every other row MITA holds about the user is identical | `test_only_the_state_is_forgotten` compares all of them |
| Only on an explicit request | — | `false` or nothing changes nothing | `test_false_is_not_a_request` |
| Never brought back silently | "I'd rather not say where I live" left the state stored, and confirming the US again used it | ChatGPT's location, the country confirmed again and a value left by an older version do not bring it back. Only the user naming a state does | `test_nothing_brings_the_state_back_but_the_user`, `test_a_state_left_by_an_earlier_version_never_comes_back`, `test_a_user_who_will_not_say_where_they_live_leaves_no_state` |
| A state and its deletion in one call | — | refused, nothing saved | `test_a_state_and_its_deletion_are_refused_together` |
| Asked twice | — | the second time nothing changes, and MITA says so | `test_forgetting_twice_changes_nothing_the_second_time` and two more for accounts with no state |
| Estimates afterwards | — | the same answer as for a household that never named a state: no state's prices, no income class, no guess | `test_the_next_preview_is_that_of_a_household_with_no_state` |
| Stored, and seen by later previews | — | read back from the database; a preview made with the state can no longer be saved, a new one is asked for | `test_a_preview_made_with_the_state_cannot_be_saved_after_it` |

The state had a second place: the app's `users.region`, when it names a US
state. It is cleared too. A region that is not a state stays.

Before the change all 17 tests written first failed; now 22 pass. Five
deliberate breaks of the new code were each caught.

The privacy texts say the same: `../release-2.12/privacy-disclosure.md`,
`../data-inventory.md`.

## 2. The tools ChatGPT showed

**ChatGPT's copy was old. The server was right.**

* Staging's own list of tools, read at 07:58 UTC over four protocol versions,
  equals the repository's `374da23a`: 30 tools, field by field, digest
  `c6dafe20…`. `only_this_month` is offered in
  `preview_monthly_budget.budget_lines`.
* The ChatGPT connection had not asked for the list again after the
  deployment. This is read from the times of the requests in the log, so it
  is a conclusion, not something ChatGPT says.
* No code was changed for it. The way out is **Refresh** and a new chat
  (`owner-steps.md` §1).

**A one-time cost in December stays out of January**, on staging with a
fictional account: winter tires, $640.00, `only_this_month`. In December's
saved plan and calendar; not in January's preview, nor in January's saved
plan. 24 checks.

## 3. Deleting an account did not work

Found while checking the brief's "OAuth and account deletion".

| | Before | Now |
|---|---|---|
| The app's Settings → Delete Account | refused (422): the app sends the confirmation in the body, the server read only the address line | deleted |
| Any account with one recorded expense | error 500, nothing deleted | every row about the person is gone, in every table that can hold one |
| Something fails halfway | — | nothing is deleted |
| Another person's data | — | untouched |
| An account made in ChatGPT | the same error | gone with the connection; its tokens stop working |
| A request by mail | no way to do it | `scripts/mcp/delete_account.py`: shows what would go, deletes after the address is typed twice |

Tests: `app/tests/test_account_deletion.py` (11),
`tests_mcp/test_account_deletion.py`. Two deliberate breaks were each caught
by four tests.

This was a release blocker nobody had listed: OpenAI asks that deletion
requests are respected, and the privacy policy promises it.

## 4. The package, and a fresh account

**The package would have been refused.** OpenAI wants the three sign-in
addresses in it. They were missing (`openai-recheck-2026-12-22.md`). Seven
tests failed before, all 47 of `tests_mcp/test_plugin_package.py` pass now.

**A fresh account has nothing nobody said** (`tests_mcp/test_fresh_account.py`,
4 tests): a person signs up on the real page, connects and goes through the
setup from the start. No saved payment, no expense, no income appears that
the person did not state. Three inventions put in on purpose were each caught:
a rent in the budget, a rent saved with the new account, an expense recorded
when the budget is saved. The rent of €700 is closed
(`../release-2.12/rent-700.md`).

## 5. Staging

Two builds of 2.13.1 have run there. Both went out after CI was green on the
exact commit, without a migration, and were checked over public HTTPS with
fictional accounts, which are deleted.

| Check | `3ba8ffe3`, 2026-12-22 11:10 UTC (`2daaf446`) | **`21a5a7eb`, 2026-12-23 08:03 UTC (`82558f64`), what will be released** |
|---|---|---|
| The build is the reviewed one: nine fields, 30 tools | all the same | all the same |
| Accounts made on the build before, read by the new one | 98 of 98, "forget my state" included | 72 of 72 |
| The correction about categories, on an account that had shown the defect | – | 82 of 82: 70.00 everywhere, where two answers had said 4.00 |
| A connection made before the update | 24 of 24 | 24 of 24 |
| The release smoke: setup, budget, one-time cost, state, refusals | 215 of 215 | 215 of 215 |
| The calendar in Chromium and WebKit, 320 to 1280 px, with the accessibility check | 90 of 90 | 90 of 90 |
| Every tool, two people, a new connection | 86 of 86 | 86 of 86 |
| Wrong and hostile requests, the limits per address | 25 of 25 | 25 of 25 |
| Requests by mail: a copy of one's data, a new password, the deletion | the deletion only | all three |
| A new account on a deleted one's address: nothing of the old one, nothing invented | – | 57 of 57 |
| The log of the new build | 733 records, no error, nothing personal | 939 records, no error, nothing personal |
| The other 23 accounts | every row the same as before | every row the same as before |

The whole record: `../staging.md`, "The release candidate `21a5a7eb`" and
"MCP 2.13.1". Staging has the ChatGPT service only. The app's own server, with
the updated libraries, was proven by CI and by the rehearsal
(`../../release/README.md`).

## 6. Tests and CI

| | |
|---|---|
| ChatGPT service, everything but the drawn calendar, on a Mac | 1,301 passed, none failed or skipped |
| The calendar drawn in Chromium and WebKit, with the accessibility check | 26 passed |
| The app's server | 1,361 passed |
| CI on the deployed commit `3ba8ffe3`, [run 51031502212](https://github.com/teniee/mita_project/actions/runs/51031502212) | **green**: the app's server 1,361 passed; the ChatGPT service 1,327 passed with the drawn calendar, none skipped; the image built and driven end to end in a container; Mobile 663 passed, 3 skipped |

## 7. Production's upgrade, rehearsed

On a local copy of production's schema with fictional data: blocked by an
open transaction it gives up and leaves everything as it was; free, it takes
1.6 s and changes no existing row. The table is in
`../production-readiness.md`. Production itself was not touched or looked at.
