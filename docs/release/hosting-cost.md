# What MITA in ChatGPT costs at Railway

**A calculation of 2026-12-24, no measurement:** nobody uses MITA yet. It is for
[the production of its own](production-own-project.md): the service, its database
and [the daily copy](backups.md) of it, on Railway's **Hobby** plan, where MITA
stays (the owner, 2026-12-24). US dollars a month, without tax. "Active" is
somebody who used MITA in that month.

| Active people | First month | After a year | Little use to a lot of use | Mostly |
|---|---|---|---|---|
| 100 | **$3** | $3 | $2 to $5 | Memory: $3.00 |
| 1,000 | **$5** | $6 | $3 to $11 | Memory: $4.50 |
| 10,000 | **$19** | Does not fit: Hobby's database is full after a little over two months | $10 to $45 | Memory $15.00, traffic $2.25, processor $1.00, the copies $0.50 |

This is the usage of the one project. Railway bills **the whole account
together**: $5 a month on Hobby, and that includes $5 of usage. What goes over it
is paid as used. Staging and the old database of the mobile app are in the same
account and come on top. **The server of the mobile app does not:** the owner
switched it off on 2026-12-23, and it is in no figure here.

## What Hobby can't do, and what we do about it

| | |
|---|---|
| **Backups** | None that can be switched on. MITA makes its own once a day: [written and tested](backups.md), not switched on yet. Without them nobody may sign up |
| **Back to a certain minute** | No. What was written since the last copy can be lost, up to 24 hours |
| **10,000 people** | A database on Hobby ends at 5 GB. With 1,000 people that takes more than two years, 80 % is the time to act |
| **An application that earns money** | Railway sells Hobby for "personal projects" and recommends Pro for commercial applications. Its terms don't forbid it |
| **Help** | The community, no support by Railway |
| **Logs** | 7 days, and that is what the privacy policy says |
| **A hard limit for the bill** | When it is reached, Railway switches everything off, the copies in the bucket too. Use the alert by mail instead |

**When the question of Pro comes back:** the database reaches 4 GB; the account
uses about $20 a month anyway (then Pro costs nothing more); or money is taken for
MITA. Pro costs at least $20 a month and includes $20 of usage. Nothing changes by
itself, only the owner can do it. Then the policy has to say 30 days for the logs.

## The daily copy

| | 100 people | 1,000 people | 4 GB of data, close to Hobby's end |
|---|---|---|---|
| One copy, first month, then after a year | 3 MB, 27 MB | 23 MB, 260 MB | 550 MB |
| One run | 15 seconds, 1 minute | 1 minute, 7 minutes | 15 minutes |
| A month | $0.02, $0.07 | $0.06, $0.64 | $1.34 |

It is in the first table already. Measured on a Mac with 825 MB of made-up data
(1,000 people, half a year): a copy of 129 MB in 75 seconds, with 80 seconds of
processor time, 472 MB of memory and 1.2 GB of disk while it runs. For Railway a
processor two and a half times slower was assumed. Most of it is the way from the
service to the bucket: Railway counts it as traffic.

## What was assumed

| | Little | Usual | A lot | Where it comes from |
|---|---|---|---|---|
| Requests to MITA per person and month | 30 | 90 | 300 | **A guess.** 90 is three a day, the figure of the [capacity plan](../chatgpt-app/capacity-plan.md) |
| Processor time per request, service and database | 0.08 s | 0.14 s | 0.21 s | Measured on staging, 17 to 24 December, 1,970 requests |
| Sent per request | 40 kB | 50 kB | 60 kB | The same |
| Memory, 100 people | 0.22 GB | 0.30 GB | 0.50 GB | Staging with almost nobody: 0.21 GB on average, 0.30 at most |
| Memory, 1,000 people | 0.30 GB | 0.45 GB | 0.90 GB | **An estimate** |
| Memory, 10,000 people | 0.80 GB | 1.50 GB | 3.00 GB | **An estimate** |
| Database | 0.3 GB when empty, then 1.9 MB per person and year; 1 GB more for its log at 10,000 | | | Measured, capacity plan |
| Copies | One a day, 29 kept, 0.26 MB per person and year each | | | Measured, see above |

Prices: memory $10 a GB, processor $20 a core, disk $0.15 a GB, each for a month;
traffic $0.05 a GB; the bucket $0.015 a GB, rounded up to a whole one
([plans](https://docs.railway.com/pricing/plans),
[buckets](https://docs.railway.com/storage-buckets/billing)). Read on 2026-12-24.

The same calculation for staging gives a little more than Railway really charged
for it in the last two periods.

## How sure is it

* **Memory is most of the bill and the least certain number.** One GB more is $10
  more. How much of the database Railway counts as memory shows only with real
  people.
* **Requests:** ten times as many at 1,000 people add about $3.
* **The busiest minute** at 10,000 people: 2 to 3 requests a second, a quarter of
  a processor core. If they use it a lot: 8 a second, and the one copy of the
  service is at its limit. Nobody has tried that.
* **After the first month** look at Railway → Usage → this project, and replace
  this page by what it says.

## Not in it

The website (Cloudflare's free plan), the domain, the mailboxes at IONOS, the
monitors (free), staging, the app's old production, tax. **OpenAI charges MITA
nothing for this:** the service calls no OpenAI interface, people use their own
ChatGPT.
