# Is the service ready? A proposal for the health checks

**Postponed by the owner on 2026-12-24.** It is about the server of the mobile
app, which is paused. The ChatGPT service already answers 503 while its database
is away. This page waits for the day the app's server is switched on again.

The proposal is of 2026-12-23. **Nothing of it is built.** No setting in Railway
was changed.

**Seen on staging on 2026-12-24: Railway keeps asking.** Since the deployment of
2026-12-21 it asks the live version for its health every 30 seconds. The
deployment before that was not asked, and nobody switched it on. So "leave
Liveness Checks off" below may no longer be a choice: look at Settings →
Feature-flags. What it means for the ChatGPT service, tried on a Mac: with its
database away it answers 503, so Railway restarts it, up to five times by its
setting. It starts without a database, waits, and answers 200 when the database
is back. Not tried: what Railway does after the fifth time. Its documentation
says that the copy is marked "Unresponsive" and the owner is told.

## What happens today

Measured on a Mac with the code of this branch: both services running, and the
database behind them switched off.

| The database | App server, `/health` | ChatGPT service, `/health` | Signing in to the app |
|---|---|---|---|
| Works | 200 | 200 | Works |
| Refuses connections | **200**; the text says `"database":"disconnected"` | 503 | 500 |
| Takes the connection and never answers | **200** after 5 seconds; the text says `"timeout"` | 503 after **60 seconds** | Not tried |
| Works again | 200, no restart needed | 200, no restart needed | Works |

Railway looks at the number and not at the text. What that means:

* **A new version without a database does not go live anyway.** `start.sh` runs
  the migrations first and stops when they fail (measured: exit code 1 after
  4 seconds). Not covered: the server reads the database through another driver
  than the migrations. If only that one fails, the new version goes live and
  answers every request for data with an error.
* **An outage later is noticed by nobody.** Everything that needs data answers
  500, and `/health` answers 200.

## Why `/health` should not simply answer 503

Railway can keep checking a service that is live and restart it when the check
fails. Its [documentation](https://docs.railway.com/deployments/healthchecks)
describes this as always on; its
[changelog of 2026-12-10](https://railway.com/changelog/2026-12-11-railway-websites)
calls it early access that is switched on per service ("Liveness Checks").

With it, a strict `/health` would make a short outage worse. The server is not
broken: it goes on by itself when the database is back. Restarted without a
database, it stops after 4 seconds, again and again, until Railway's limit is
reached (10 tries by default). Then the app stays down although the database
works.

The scripts of the release, CI and the checklists also read `/health` and expect
200 with the details.

## The proposal: one address for each question

| Address | The question | Who asks | The answer |
|---|---|---|---|
| `/health` | What state is it in? | People, scripts, the checklists | As today: always 200, with the details |
| `/ready`, new | Can this copy serve people now? | A monitor outside Railway that writes to the owner | 200; 503 while the database does not answer or lacks a migration this version needs |
| `/ready/start`, new | Has this copy been ready once? | **Railway** | 503 until it was; from then on 200 as long as the process answers |

So a version that cannot read its data never replaces one that can, an outage
reaches the owner, and no outage of the database restarts a working server.

Details that matter:

* The whole check takes 3 seconds at most. A database that hangs is a "no".
* It uses the connections that people's requests use. When those are used up,
  the answer is "no" too, and that is right.
* Its answer is kept for 5 seconds, so nobody can load the database through this
  address.
* It says one word, `database` or `schema`: no error text, no address.
* A database with a newer schema than the code is fine. During a release the old
  copy keeps serving people while the new one migrates.
* Redis, Firebase, Sentry and OpenAI are not part of it. MITA works without them,
  and another company's outage must not block a release.
* With several worker processes each one finds out by itself when it starts.

**Size.** Two short routes in each service, their tests (database away, hanging,
back; schema older and newer; several workers), and the lists of addresses that
are neither logged nor limited. No migration, nothing in the mobile app.

**The ChatGPT service** gets the same two addresses, and its check the same limit
of 3 seconds. Its `/health` is strict already, which is right while a version is
deployed and wrong afterwards if Railway keeps checking.

## In Railway, when it is built

1. `mita-production` → Settings → Deploy → Healthcheck path: `/ready/start`
   instead of `/health`. The timeout stays 300 seconds.
2. The ChatGPT service: the same path, 60 seconds.
3. "Liveness Checks" stay off at first. With this path they can be tried later:
   they would restart only a server that no longer answers at all.
4. A monitor asks `/ready` of both services every minute and sends a mail.

## Until then

* Step 4 of the [checklist](production-runbook.md) stays as it is: `/health`,
  300 seconds. It is not unsafe, because `start.sh` stops a version without a
  database.
* **Leave "Liveness Checks" off** on both services.
* **An outage can be noticed today, without any code.** For the app server: a
  monitor that looks for the words `"database":"connected"` in the text of
  `/health`. For the ChatGPT service: one that looks at the number.

## What the owner decides

1. Build it, yes or no. It is not needed for a safe release. The monitor is
   needed as soon as real people use the app.
2. Which monitor, and where it writes to.

**Not tried:** Railway's "Liveness Checks" themselves, and how long Railway
waits between two restarts.
