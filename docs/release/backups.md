# The daily copy of the database

**Written, and tested on a Mac and on GitHub with made-up people. At Railway nothing
of it exists yet:** every step of "Switching it on" waits for the owner's yes.

MITA stays on Railway's Hobby plan (the owner, 2026-12-24), and Hobby makes no
daily backups. So MITA makes its own. A small program starts once a day, copies the
whole database, encrypts the copy, tries it out, and ends.

## In short

| | |
|---|---|
| When | Every day at 07:10 UTC: night in the US, and before the hours in which Railway may restart the database for an update |
| What | The whole database as it was at one moment. People go on using MITA meanwhile |
| Who can read a copy | Only who has the owner's private key. It is not at Railway, not on GitHub, and Claude never sees it |
| Where | A private bucket at Railway, in a project of its own |
| How long | 29 days, then the program deletes it, on bad days too. The bucket has the same rule of its own, for the days on which the program does not run. So the privacy policy stays true: gone after 30 days at most |
| When a copy counts | After it was fetched back, decrypted, restored into an empty PostgreSQL and compared with the database row by row |
| Who notices a bad day | A monitor outside Railway. It writes a mail when the program reports an error, **and when it hears nothing at all** |
| What can be lost | What was written since the last copy: up to 24 hours |
| Cost | About 2 to 6 cents a month at first, 64 cents after a year with 1,000 active people ([the calculation](hosting-cost.md)) |

## What the owner reads

A good day brings no mail. On a bad one the mail says what did not work, which copy
is the last good one, and until when it exists:

> Could not read the database: OperationalError, password authentication failed. The
> last good copy is 2027-03-01T07-10-00Z, 1 day old. It is deleted on 2027-03-30.

| The mail says | It means | What to do |
|---|---|---|
| "success signal did not arrive on time" | The program did not run, or could not tell anybody | Railway → `mita-backup` → Cron Runs. Start it by hand: `railway cron run --service mita-backup` |
| "Could not read the database" | The database is away, the password is another one, or all of its connections are taken ("too many clients") | Is MITA itself working? Then `DATABASE_URL` of `mita-backup` |
| "Could not make the copy … lock timeout" | Something held a table for over a minute, a migration for example | Run it again |
| "this image is older" | The database got a new main version of PostgreSQL | Build the image with that number: `POSTGRES` in `deploy/backup/Dockerfile` |
| "Could not store" or "fetch the copy back" | The bucket is away, its key was replaced, or Railway suspended it | The bucket, then the account's limits |
| "Could not compare … DIFFERENT" | The copy is not the database. It does not count | To Claude, the same day |
| "More than half of the accounts are missing in the database" | The copy is good, the **database** is not | "When it is needed", at once. The older copies are the way back, and each has its last day |
| "Since today the copies are made for other keys" | Somebody changed `BACKUP_PUBLIC_KEYS` | Was it you? Then step 7 today, with the new key. If not: put the old value back, and find out who has access to Railway |
| "Gave up after 45 minutes" | The program hung, and ended itself so that tomorrow's run can start | Its log at Railway |

A second bad day in a row is urgent: nobody may sign up to a MITA whose copies have
stopped working for a week.

## What it is made of

| Part | File |
|---|---|
| The daily run | `scripts/backup/run_backup.py`, `copies.py` |
| Look at the copies, try one, bring one back | `scripts/backup/restore_backup.py` |
| A database user who can read everything and change nothing | `scripts/backup/backup_role.sql` |
| Its image, with PostgreSQL 18, and Railway's settings | `deploy/backup/` |
| Its packages, apart from MITA's | `requirements-backup.lock` |
| 82 tests and the build of the image | `tests_backup/`, `.github/workflows/backup-job.yml` |

**Four older scripts make copies too and must not be used:**
`scripts/backup_database.py`, `scripts/production_backup.py`, `scripts/pg_backup.sh`
and `scripts/production_database_backup.py`. All of them put the database's password
on a command line. Three store the copy unencrypted; the fourth encrypts only when a
key is set, and whoever has that key can open the copies too. Nobody hears of a day
on which they did not run.

## Only the owner can open a copy. How is it tried out every day?

With a second key that lives for one run. The encryption is
[age](https://age-encryption.org): a public key closes, only its private half
opens, and one copy can be closed for several keys. Each copy is closed for two:

1. **The owner's public key.** It is all that Railway has, and it opens nothing.
2. **A pair that the program makes for this run,** in its own memory. It is written
   on no disk, in no log and in no variable, and is gone when the program ends.

With the second one the program opens the copy that it has just fetched back,
restores it into an empty PostgreSQL of its own, and compares. When it ends, one key
in the world opens that copy: the owner's. The program itself can't do it on the
next day, and neither can Railway or Claude.

**So the test is automatic, the rescue is not.** In an emergency the owner brings
the copy back by hand, with the own key ("When it is needed").

**And the test says nothing about the owner's key.** Were the copies made for a key
that nobody has, every day would look good, and after 29 days no copy would be left
that anybody can open. Two things guard against it: the drill, on the first day and
then every three months, and a mail on the first day on which the copies are made
for other keys than before.

## What if somebody writes while the copy is made?

Then it is in tomorrow's copy. The program asks PostgreSQL for one moment of the
database, holds on to it until the end, and uses the same one three times: to count,
to copy, and to compare. What people write later is on neither side. So "identical"
means every row and every cent, not "nearly".

* **Nothing is in a copy by half.** What a person does in MITA is one transaction:
  all of it is in the copy, or nothing.
* **Nobody has to wait,** except a migration, and it lets others wait too. So never
  start one while the program runs: from 07:10 UTC, a few minutes.
* **One thing belongs to no moment:** PostgreSQL's counters for new row numbers run
  on by themselves. In the copy they may be ahead. Behind is an error, because then
  a number would be given twice.
* **The live database only reads.** It adds up digests of its rows and sorts
  nothing. A sort needs room on its disk, 186 MB for the largest table of a database
  of 644 MB, and a full disk would stop MITA itself.

## Switching it on

Part of [the plan for the new project](production-own-project.md), after its steps
9 and 14. Nothing here is done without the owner's yes on that day.

- [ ] **1. Owner, alone: the pair of keys.** In the Terminal of the own Mac, **not in
      the chat with Claude** and not with `!` in front, because then the private key
      would be written into the conversation:

      ```bash
      brew install age
      age-keygen -o ~/mita-backup-key.txt
      ```

      It prints the public key, `age1…`. That one is for Claude and for Railway. The
      file goes into the password manager **and** to a second place (printed, or on a
      USB stick in a drawer), and is then deleted from the Mac.
      **Without this file every copy is worthless, and nobody can make it again.**
- [ ] **2. Owner: the monitor.** [healthchecks.io](https://healthchecks.io), free for
      20 programs, mail included. New check "MITA backup": period **1 day**, grace
      **2 hours**. Its address (`https://hc-ping.com/…`) is a secret: who has it could
      report a good day. Switch on the weekly report too, so that silence of the
      monitor itself is noticed.
- [ ] **3. The bucket,** in a new, empty Railway project `mita-backups`: whoever
      deletes the project of MITA by mistake does not delete the copies with it.
      Region US West: another place than the database, and still "in the United
      States" as the policy says. Settings → "Delete old files": all files,
      **29 days**. Credentials → "Add read-only credentials" for the owner's Mac.
- [ ] **4. The user,** through the tunnel of the plan's step 7:

      ```bash
      umask 077; openssl rand -hex 24 > ~/mita-backup-password
      PGOPTIONS="-c log_statement=none" psql "$(cat ~/mita-new-url)" \
          -v backup_password="$(cat ~/mita-backup-password)" -f scripts/backup/backup_role.sql
      ```

- [ ] **5. The program:** a second service `mita-backup` in the project of MITA, from
      the same commit. The values of `deploy/backup/railway.json`:

      | Setting | Value |
      |---|---|
      | Builder, file | Dockerfile, `deploy/backup/Dockerfile` |
      | Start command | `python scripts/backup/run_backup.py` |
      | Cron schedule | `10 7 * * *` |
      | Restart | Never |
      | Region | US East (Virginia), like the database |
      | Public address, health check | None |

      | Variable | Value |
      |---|---|
      | `DATABASE_URL` | `postgresql://mita_backup:<password>@postgres.railway.internal:5432/railway`. It refuses a public address |
      | `BACKUP_PUBLIC_KEYS` | `age1…`. Several, separated by commas, are possible |
      | `BACKUP_MONITOR_URL` | the address of step 2 |
      | `AWS_S3_BUCKET_NAME`, `AWS_ENDPOINT_URL`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | what the bucket shows under Credentials, read and write |
      | `AWS_DEFAULT_REGION` | `auto` |

      The first, the third and the bucket's key are sealed.
- [ ] **6. The first copy.** `railway cron run --service mita-backup`; it can take a
      few minutes to appear under Cron Runs. The last line of its log begins with
      `OK`. **STOP** if it says `FAILED`.
- [ ] **7. Owner: does your key open it?** On the Mac, with the bucket's read-only key
      and the programs of PostgreSQL 18 (`brew install postgresql@18`):

      ```bash
      python scripts/backup/restore_backup.py list
      python scripts/backup/restore_backup.py drill --key ~/mita-backup-key.txt
      ```

      Expected: one copy, `tested`; "The store itself deletes: after 29 days"; "The
      same numbers as on the day it was made and tested"; "The drill worked".
      **STOP** without it: there is no backup yet, and nobody may sign up.
- [ ] **8. Does a bad day bring a mail?** Change one letter in `BACKUP_PUBLIC_KEYS`,
      start it by hand, wait for the mail, change it back, start it again. A second
      mail says that all is well again.

**Every three months: step 7 again.** The daily test uses a key of its own, so only
this proves that the owner's key still opens the copies. Claude can remind, but not
do it.

**For a minute the drill has everybody's data on the Mac,** in a folder only the owner
can open. It deletes it at the end, and also after Ctrl-C or a closed window: give it a
second. Only if the Mac itself goes off in that minute, something stays: delete the
folders whose name begins with `mita-` in `$TMPDIR`.

## When it is needed

Before anything else: **pause writing** ([recovery.md](recovery.md), section 6), and
write down the time.

1. **Which copy?** `restore_backup.py list`. The newest tested one is taken unless
   `--copy` names another. If data was damaged slowly, an older one may be the right
   one.
2. **Into a new database, never over the old one.** Railway → the project of MITA →
   new PostgreSQL, same region. Its address through the tunnel goes into a file only
   you can read:

   ```bash
   TARGET_URL="$(cat ~/mita-restored-url)" \
       python scripts/backup/restore_backup.py restore --key ~/mita-backup-key.txt
   ```

   It refuses a database that is not empty, and counts what arrived.
3. **Only some rows are damaged, and the rest is fine?** Then the old database stays.
   `scripts/release/compare_databases.py` shows what differs and brings back only the
   rows a person has chosen.
4. **The old database is gone or worthless?** The new one takes its place: the two
   users again (users are not in a copy) with `scripts/mcp/mcp_service_role.sql` and
   `scripts/backup/backup_role.sql`, then the new `DATABASE_URL` in both services.
5. **People who deleted their account since that copy are in it again.** Delete them
   again before MITA is opened: the mails to support say who they are. The same goes
   for data deleted by request.
6. Tell people what is missing: everything they entered after the moment in the name
   of the copy.

<a id="by-hand"></a>
**If nothing of this repository is left,** two programs that anybody can install are
enough:

```bash
age -d -i mita-backup-key.txt 2027-03-01T07-10-00Z.dump.age > copy.dump
pg_restore --exit-on-error --no-owner --no-acl -d "$AN_EMPTY_DATABASE" copy.dump
```

`copy.dump` is the readable database. Delete it afterwards.

## What it does not protect against

| | |
|---|---|
| The last hours | One copy a day. Every six hours would be another line in the settings and four times the cents |
| The Railway account itself | The copies are in the same account. If it is lost, taken over or suspended (a hard limit for the bill suspends buckets too), so are they. Railway's buckets know no lock against deletion. [A second place](#second-place) would close this |
| The private key is lost | Nothing helps then. That is why it lies in two places |
| A database over 5 GB | Hobby ends there anyway. A run would take about a quarter of an hour at 4 GB |

A deleted bucket can be brought back for 52 hours, says Railway.

<a id="second-place"></a>
## A second place, outside Railway: a proposal

**Nothing of it is connected.** Proposed: **Cloudflare R2**, every day, with the same
encrypted file, 29 days like the first.

| | Cloudflare R2 | Backblaze B2 | The owner's own Mac |
|---|---|---|---|
| A month with 100 people, after a year (0.8 GB) | $0.04 | $0.04 | Nothing |
| With 1,000 people, after a year (7.5 GB) | $0.39 | $0.39 | Nothing |
| Close to Hobby's end (16 GB) | $0.94 | $0.87 | Nothing |
| Nobody can delete or overwrite a copy too early | A lock on the bucket, for 28 days | A lock too | No |
| Where | "United States" or "European Union" can be fixed, once, when the bucket is made | US or EU, once, with the account | At the owner's |
| A new company in the privacy policy | No. Cloudflare is in it for the website, and needs one more sentence | Yes | No |
| Work | None, once it runs | None, once it runs | Once a week by hand, and deleting after 29 days by hand too |

Almost all of it is what Railway charges for the way out, $0.05 a GB. Both stores
take nothing for the first 10 GB; after that R2 costs $0.0185 a GB and month from
January 1, 2027 ([prices](https://developers.cloudflare.com/r2/pricing/)), B2 $6.95 a
TB ([prices](https://www.backblaze.com/cloud-storage/pricing)). Read on 2026-12-24.

**Why R2:** the owner has the account already, the policy names the company already,
and with the [lock](https://developers.cloudflare.com/r2/buckets/bucket-locks/) even
somebody who has taken over Railway can only add copies there, not delete one.

What it needs, in this order: the lawyer's answer and the sentence in the policy; the
owner's yes; a subscription to R2, which asks for a means of payment even while it
costs nothing; a bucket in the United States with a lock of 28 days and a deletion
after 29; a key that opens this one bucket only; and a few lines in the program, so
that it writes the tested file to a second place and says so when that fails.

**It does not help when the private key is lost:** both places hold the same
encrypted file.

<a id="open"></a>
## Open

| Who | What |
|---|---|
| Owner | The yes to steps 1 to 8, on the day of the new project |
| Owner, lawyer | Is [the second place](#second-place) for the encrypted copies wanted (Cloudflare R2, in the US or the EU)? The policy names Cloudflare for the website only |
| Lawyer | The monitor gets one sentence a day, Railway's IP address and no personal data. Is that right to leave out of the policy? |

## What was tested

On 2026-12-24 and 25, on a Mac and [on GitHub](https://github.com/teniee/mita_project/actions/runs/51662480057),
with 120 made-up people in MITA's real tables, and a bucket and a monitor that live
only for the test. **No real data, no connection to Railway.**

| | Result |
|---|---|
| All tests | 82 of 82 with PostgreSQL 15.18 and 17.12 on the Mac. With 18 on GitHub, again after every change of the program: [the runs](https://github.com/teniee/mita_project/actions/workflows/backup-job.yml) |
| The image | Built on GitHub. Started the way Railway starts it, it made a good copy of a PostgreSQL 18 |
| The program `age` itself | Opened a copy on GitHub, and `pg_restore` of PostgreSQL 18 brought it back: [the two commands](#by-hand) that need nothing of ours |
| Errors planted on purpose in the program, one at a time | 51 of 51 are noticed by the tests |
| Good days | In 60 days in a row there are never more than 29 copies |
| People write during the copy | Six at the same time, over and over: expenses, corrections, deletions, new and deleted accounts, over 500 changes in one run. The copy is identical to its moment, the database is another one by then, and nothing is in the copy by half. A copy of a moment 0.3 seconds later is refused, and so is one wrong cent |
| Bad days | The database away or full, a wrong password, a missing right, another database, a table held by a migration, a full disk, the bucket away or gone, a dump that stops half-way, a program that hangs, a monitor that is away. Each time an error, the right sentence, and the older copies untouched |
| A copy that is not the database | One cent, one letter, one missing row, one missing index: refused |
| A damaged copy | Cut or changed by one bit at seven places: refused each time |
| Nothing private outside | After every test the log and the words to the monitor were searched for addresses, names, amounts, keys and passwords: none |
| The way back | With the owner's key into an empty database: identical, row by row. With another key, over a full database or with older programs: refused |
| A drill that is interrupted | At 40 moments, and by several signals one after the other: nothing that it restored stays on the disk, and none of its programs runs on. Before 2026-12-25 both stayed when the window was closed |
| The mails | With the program healthchecks.io itself runs (version 5.1, its source is open) on this Mac: a mail for a failed day, one when all was well again, one when a day stayed silent |
| Our copies and the format | The JavaScript version by the author of age opens them. Another key does not |
| A larger database | 825 MB, 1,000 people with half a year: 75 seconds, a copy of 129 MB ([the cost](hosting-cost.md)). Then the comparison was made lighter: 644 MB with 2.5 million rows took 70 seconds before and 53 after, and the live database wrote 220 MB of temporary files before and none after |

**Not tested yet:**

* A real bucket at Railway, its schedule, and the real healthchecks.io.
