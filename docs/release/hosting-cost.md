# What MITA in ChatGPT costs at Railway

**A calculation of 2026-12-24, no measurement:** nobody uses MITA yet. It is for
[the production of its own](production-own-project.md): the service, its database
and a daily copy of it. US dollars a month, without tax. "Active" is somebody who
used MITA in that month.

| Active people | First month | After a year | Little use to a lot of use | Mostly |
|---|---|---|---|---|
| 100 | **$3** | $3 | $2 to $5 | Memory: $3.00 |
| 1,000 | **$5** | $6 | $3 to $11 | Memory: $4.50 |
| 10,000 | **$19** | $24 | $10 to $50 | Memory $15.00, traffic $2.25, processor $1.00; disk and copies $0.70 at first, $6.20 after a year |

This is the usage of the one project. Railway bills **the whole account
together**: at least $5 on Hobby with $5 of usage included, at least $20 on Pro
with $20 included. A unit costs the same on both. So with 100 people and no other
project the bill is $5, not $3; with other projects their usage comes on top.

## What Hobby can't do

| | |
|---|---|
| **10,000 people** | A database on Hobby ends at 5 GB. It is full after a little over two months (80 % after less than two). With 1,000 people that takes more than two years |
| **Backups** | None that can be switched on, and no way back to a certain minute. Hobby needs a copy job of our own, and that is not written. The table above includes its cost: 5 cents a month with 1,000 people, 33 after a year |
| **An application that earns money** | Railway sells Hobby for "personal projects" and recommends Pro for commercial applications. Its terms don't forbid it |
| **Help** | The community, no support by Railway |
| **Logs** | 7 days. On Pro 30, and then the privacy policy has to say 30 |
| **A hard limit for the bill** | When it is reached, Railway switches everything off. Use the alert by mail instead |

**So:** 100 or 1,000 people fit on Hobby by their size, not by their safety. Pro is
the proposal from the first real person on. It costs $15 a month more at most, and
nothing more once the account uses over $20.

## What was assumed

| | Little | Usual | A lot | Where it comes from |
|---|---|---|---|---|
| Requests to MITA per person and month | 30 | 90 | 300 | **A guess.** 90 is three a day, the figure of the [capacity plan](../chatgpt-app/capacity-plan.md) |
| Processor time per request, service and database | 0.08 s | 0.14 s | 0.21 s | Measured on staging, 17 to 24 December, 1,970 requests |
| Sent per request | 40 kB | 50 kB | 60 kB | The same |
| Memory, 100 people | 0.22 GB | 0.30 GB | 0.50 GB | Staging with almost nobody: 0.16 to 0.30 GB |
| Memory, 1,000 people | 0.30 GB | 0.45 GB | 0.90 GB | **An estimate** |
| Memory, 10,000 people | 0.80 GB | 1.50 GB | 3.00 GB | **An estimate** |
| Database | 0.3 GB when empty, then 1.9 MB per person and year; 1 GB more for its log at 10,000 | | | Measured, capacity plan |
| Copies | One a day, compressed, 30 kept | | | 0.16 MB per person and year each |

Prices: memory $10 a GB, processor $20 a core, disk $0.15 a GB, each for a month;
traffic $0.05 a GB; copies in Railway's bucket $0.015 a GB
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

The website (Cloudflare's free plan), the domain, the mailboxes at IONOS, staging,
the app's old production, tax. **OpenAI charges MITA nothing for this:** the
service calls no OpenAI interface, people use their own ChatGPT.
