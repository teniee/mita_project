# How long MITA keeps what: proposals, and what does not delete itself yet

For the owner and counsel. Checked against the code on 2026-12-23, the owner's
decisions of 2026-12-24 entered. A policy may only promise what really
happens, so the last column matters: **"by hand" means nothing deletes it
today.**

"The draft says" quotes `/privacy` of the website branch. A period in *italics*
is a proposal, open in its `facts.json`. The periods for logs, backups and
mails are the owner's of 2026-12-24 and hold for MITA in ChatGPT, not for
Cloudflare, OpenAI or the app's own server.

## MITA in ChatGPT and the website

| What | Where | The draft says | Proposed | Deleted by itself today? |
|---|---|---|---|---|
| Account: address, password hash, name, income, currency, time zone, country, savings target | `users` | Until you change or delete it | the same | With the account |
| Household, US state, yearly household income, pay days, answers | `mcp_user_profiles`, `mcp_setup_answers` | The same. State and yearly income also when you ask, or say you'd rather not share where you live | the same | Yes, at once |
| Budgets, payments, goals, habits of spending, reviews | `daily_plan`, `scheduled_expenses`, `goals`, `spending_patterns`, `mcp_budget_lines`, `obligation_payments`, `mcp_window_decisions`, `mcp_obligation_reviews` | Until you change or delete them | the same | With the account |
| Expenses | `transactions` | Until you delete them | the same | With the account |
| An expense you deleted | `transactions`, marked as deleted, counted nowhere | "Its record is erased with your account" | Erase 30 days after it was deleted | **No.** The draft is true as it stands |
| Feedback | `product_feedback` | Until you ask, or delete your account | 24 months | **By hand** |
| Usage statistics linked to a person | `analytics.events` | Until you turn them off, or delete your account | 14 months | Yes when turned off; otherwise **no** |
| Counts linked to nobody | `analytics.events` | They stay | No limit: they are about nobody | – |
| Records that stop a repeated request | `mcp_idempotency_keys` | 30 days, then until the next time you save something | 30 days | Partly: only when that person saves again |
| Sign-in codes and tokens of ChatGPT, as one-way digests | `mcp_oauth_*` | Access ends after 30 days without use | Erase a week after they expire | **No.** The function exists (`purge_expired`) and nothing calls it |
| Records of the ChatGPT service: time, tool, result, scrambled account code | Railway's log | Up to 7 days | the same on Hobby. **On Pro it is 30 days, and the policy has to say so:** question 20 of the [questionnaire](owner-questionnaire.md) | Yes, by Railway: 7 days on Hobby, 30 on Pro |
| IP addresses and browsers | Railway's own request log | Up to 7 days | the same | Yes, by Railway |
| Waitlist of the earlier website | `waitlist`, in the app's production | The new website has none. Whether anybody ever joined is *open* | **Not touched for now** (the owner, 2026-12-24); deleting it is agreed separately. Then the policy needs no word about it | On request (`answer_request.py waitlist`); otherwise **by hand** |
| Mails to support and privacy | The mailbox at IONOS | Up to 12 months after the last message (the owner, 2026-12-24) | the same | **By hand**, on the 15th of every month, for the first time on November 15, 2027: [how](support-mail.md). IONOS's [filter rules](https://www.ionos.co.uk/help/index.php?id=19651) act when a mail arrives, not on its age |
| Backups | Railway | Up to 30 days from creation | **Pro:** daily and weekly on, **monthly off**; a copy made by hand deleted within 30 days. **Hobby:** Railway offers no schedule, so the copy job of [the plan](production-own-project.md), each copy deleted after 29 days | Pro: yes, by Railway: daily ones after 6 days, weekly after 27, monthly after 89. Hobby: only the copy Railway makes itself before a security update, after 30 days |
| The backup of the release day | Two encrypted copies outside Railway | – | 7 days. Only with the app's production: the new one starts empty | **By hand**, in the [older checklist](production-runbook.md) |

## The app's own server, the API

It serves the mobile app, which is paused, and stays switched off for the launch
of MITA in ChatGPT. The new website does not call it. The periods in this table
are proposals for the day it comes back.

| What | Where | The draft says | Proposed | Deleted by itself today? |
|---|---|---|---|---|
| **Security log:** account, IP address, app version, address requested with the search words, result; for sign-up and sign-in also the mail address. From the website only requests that fail or take over a second | Files on the server's disk, see below | *At most 90 days* | the same | With every new deployment; otherwise **no** |
| **Console:** account and amount of a purchase that went over its budget; the mail address on first setup and Google sign-in | Railway's log | The same | the same | Yes, by Railway |
| Photos of receipts | Files on the server's disk | *For up to 90 days* | 90 days, and with the account | **No, neither.** `cleanup_old_images(90)` exists and nothing calls it, and deleting an account leaves the files |
| Notes, habits, moods, AI texts, notifications, purchases | 16 further tables | In general: with your account | Notifications 90 days, the rest with the account | With the account; notifications **not** before |
| Crash reports | Google Firebase | – | Google's own period; write it down when the app launches | By Google |

**The security log is not where the code wants it.** It is meant for a table,
`audit_logs`. The API creates that table with several commands in one
statement, and its database driver refuses them ("cannot insert multiple
commands into a prepared statement"; tried on 2026-12-23 with a local build).
So the entries go to files in `logs/`. Railway replaces those with every
deployment, unless a volume is mounted there. Whether production has the table
from earlier times is unknown. This statement, read only, tells:

```sql
SELECT to_regclass('public.audit_logs');
```

Empty means no. Not repaired now, on purpose: a repaired table would keep mail
and IP addresses for ever until something deletes them. Repair it together with
the job below.

## What has to be built, once the periods are chosen

**One small job, run once a day**, in the API's service: it deletes what is
older than its period and logs only counts. It covers the security log,
feedback, usage statistics, the waitlist, expired codes and tokens, old
repeated-request records and expenses deleted long ago.

Until it runs, a published number has to be kept by hand:

1. **Security log, 90 days:** a deployment of the API at least every 90 days.
2. **Waitlist, 24 months:** true by itself until 24 months after the first
   person joined.

**Before the app launches:** receipt photos deleted after 90 days and with the
account; amounts and mail addresses out of the API's console.

Nothing of this was built now: the periods are the owner's decision, and the
job would delete real records. It is one small change with its tests, without a
migration, and it can go out before the website does.

## What deleting an account does

Everything about the person in the database goes, at once or not at all, in
every table that names them (`app/services/account_deletion.py`; tested). What
stays: copies in backups until they expire; log lines at Railway until they
expire; the API's log files until its next deployment; counts linked to nobody;
the mails themselves; receipt photos (see above); a place on the waitlist,
which is removed on request with `scripts/mcp/answer_request.py waitlist`; and
what ChatGPT showed, which the person deletes in ChatGPT.
