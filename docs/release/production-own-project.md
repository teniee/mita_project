# MITA in ChatGPT gets a production of its own: the plan

**A plan. Nothing on this page has been created, bought or switched on.** The
owner asked for it on 2026-12-24: a Railway project of its own, with its own
database, new secrets, backups and the address `mcp.mitafinance.com`, on the
**Hobby** plan. **From step 5 on nothing happens without the owner's yes on that
day.** The steps marked **Owner** also need their own hands: their account at
Railway, Cloudflare or OpenAI.

It replaces steps 3 to 24 of the [older checklist](production-runbook.md) for
this launch. That one updates the app's production first, and the app is paused.

**STOP means:** change nothing more, write down the time and what you saw, and go
to "Ways back" below.

## In short

| | |
|---|---|
| What is new | One Railway project with three parts: the service `mita-mcp`, its PostgreSQL, and `mita-backup`, a small program that runs once a day. A second project holds nothing but the bucket with the copies |
| What is not touched | The app's old production, its database, `main`, staging |
| Merges into `main` | **None.** The service runs one fixed commit. #294 stays a draft, and #293 is not needed |
| Migrations on real data | **None.** The database starts empty, at schema 0047 |
| Old secrets that were once public | None is used here. They still have to be replaced where they are: [checklist](credential-rotation-checklist.md) |
| Cost of the new project | About $3 a month with 100 active people, $5 to $6 with 1,000. 10,000 would cost $19 and don't fit on Hobby for long: [the calculation](hosting-cost.md) |
| The price of this way | Accounts of the old app are not in the new database. The day the app comes back, the two have to be joined |

## What is decided

**It stays on Railway's Hobby plan.** The owner, 2026-12-24; a change to Pro is not
allowed for now. What follows from it:

| | |
|---|---|
| Backups of the database | Railway has none that can be switched on. (Staging got one by itself before a security update of PostgreSQL. The documentation promises that on Pro only, so nothing here relies on it.) **So MITA makes its own, encrypted, once a day: [backups.md](backups.md).** Written and tested here, not yet at Railway. Nobody may sign up before it has worked once and the owner's key has opened a copy |
| Back to any minute | No. Up to 24 hours can be lost |
| Largest database | 5 GB. With 1,000 active people that takes more than two years, with 10,000 about two months |
| Service logs | 7 days. That is what the draft policy says, and it stays |
| Meant for | "personal projects". For a commercial application Railway recommends Pro. Its terms don't forbid Hobby |
| Help | The community |
| Costs at least, for all projects of the account together | $5 a month, $5 of usage included |

Sources: [plans](https://docs.railway.com/pricing/plans),
[databases](https://railway.com/features/managed-databases),
[backups](https://docs.railway.com/volumes/backups),
[questions about prices](https://docs.railway.com/pricing/faqs). Read on
2026-12-24. When the question of Pro comes back: [the cost](hosting-cost.md).

**Also decided:** the address `mcp.mitafinance.com`, the United States only, people
from 13, no mobile app.

## The order

| | Step | Waits for |
|---|---|---|
| 1 | The owner's check of 2.13.2 on staging, in the real ChatGPT. **Begun, not finished:** the tools are refreshed, the calendar was looked at and there are remarks | The remarks, then what they need |
| 2 | The lawyer reads the policy, the terms, the support page and the page for a new account | Nothing. Ready now |
| 3 | The website goes live | 2, the open points of its list, the owner's yes |
| 4 | The page for a new account: the change goes into the release, CI, staging, the owner looks | 2 and 3: it links to the website |
| 5 | **The new project: parts A to E below** | 1 and 4, the owner's yes |
| 6 | The review account, the eight cases on a second account, the video | 5 |
| 7 | [The submission](openai-submission.md) | 6 |
| 8 | OpenAI's yes, then "Publish plugin" | 7, the owner's yes |

Parts A to C can be done earlier, while the lawyer reads: without an address
nobody can reach the service. It is then deployed a second time with the final
commit. Doing it after step 4 saves that.

## What is built

| Part | Value |
|---|---|
| Project | `mita-mcp-production`, in the account's one workspace, environment `production` |
| Region | US East (Virginia), `us-east4-eqdc4a`, **for both parts**: near the people, and the policy says "in the United States". Staging runs in Singapore. Chosen before the first row is written: moving a database later means downtime |
| Database | Railway's PostgreSQL template, version 18 like staging. Private network only, never "Public Access". 5 GB on Hobby |
| Service | `mita-mcp`, from this repository, **one fixed commit**. A new push changes nothing |
| Copies of the service | **One.** The limits per person and per address are counted in its memory |
| Address | `https://mcp.mitafinance.com`, nothing else |
| Database users | `mita_mcp`: reads and writes what the service needs, creates no table. `mita_backup`: reads everything, changes nothing |
| The daily copy | `mita-backup`, from the same commit, every day at 07:10 UTC. No public address |
| The bucket | In an empty project of its own, `mita-backups`, US West: another place than the database, and still in the United States. Private, deletes by itself after 29 days |
| Two monitors, outside Railway | One asks whether MITA answers, one waits for the daily copy. Both write to the owner |

Pull requests must not start copies of this project: Project settings →
Environments → PR environments stays off.

## A. Before the day

- [ ] **1. The commit.** CI is green on it, staging runs it
      (`build_fingerprint.py`: MATCH), and the owner has accepted it. It gets a
      tag, so that it never disappears from GitHub:
      `git tag mita-2.13.2 <commit> && git push origin mita-2.13.2`. **Never a name
      that begins with `v`:** that starts an old workflow which builds the app's
      server.
      **STOP** if the page for a new account is not the one the lawyer approved.
- [ ] **2. Owner: the account.** Railway → the plan is Hobby; two-step sign-in is on;
      the invoice names YAKOVLEV LTD, the company that signed the data agreement and
      stands in the policy. An alert by mail, **no hard limit:**
      `railway usage limit set --target workspace --soft 10`. A hard limit would
      switch everything off when it is reached, the copies in the bucket too.
- [ ] **3. On the operator's Mac**, to try the copies: `brew install postgresql@18
      age`. Older programs refuse a copy of the new server.
- [ ] **4. Owner: a place for the secrets,** the password manager. Then the pair of
      keys for the copies and the account of the monitor: [backups.md](backups.md),
      steps 1 and 2. The private key never passes through Claude.

## B. The project and its database

- [ ] **5. Owner's yes, then:** New project → empty → name
      `mita-mcp-production`. Add PostgreSQL. Settings → Region of the database: US
      East (Virginia).
      **STOP** if it shows Public Access or a TCP proxy. Remove it first.
- [ ] **6. Security updates of PostgreSQL** are installed by Railway itself, with a
      restart. The database's Settings → Source → Auto updates: a window of its
      own, 08:00 to 10:00 UTC, night in the whole of the US. Staging has Railway's
      default, all of Saturday and Sunday.
- [ ] **7. A way in for this day:** one temporary SSH key in the owner's Railway
      account and a tunnel through the database's container. Never a public proxy.
      **The key reaches every project of the account**, so it exists only while it
      is used. The owner's address of the database, through the tunnel, goes into
      a file only you can read, `~/mita-new-url`.
- [ ] **8. The schema, on the empty database.** From a checkout of the tag:

      ```bash
      DATABASE_URL="$(cat ~/mita-new-url)" python -m alembic upgrade head
      psql "$(cat ~/mita-new-url)" -Atc "SELECT version_num FROM alembic_version" \
          -c "SELECT count(*) FROM users"
      ```

      Expected: `0047` and `0`.
      **STOP** on anything else. Nobody is there yet: delete the database and
      start step 5 again.
- [ ] **9. The restricted user:**

      ```bash
      umask 077; openssl rand -hex 24 > ~/mita-mcp-password
      PGOPTIONS="-c log_statement=none" psql "$(cat ~/mita-new-url)" \
          -v mcp_password="$(cat ~/mita-mcp-password)" -f scripts/mcp/mcp_service_role.sql
      ```

      Then as `mita_mcp`: `CREATE TABLE x (i int)` answers "permission denied for
      schema public".
      **STOP** if it can create a table.

      The user of the daily copy the same way: [backups.md](backups.md), step 4.

## C. The service and its secrets

- [ ] **10. The service.** New → GitHub repository → this one, connected to the
      **commit of the tag**. Entered by hand, the values of
      `deploy/mcp/railway.json`:

      | Setting | Value |
      |---|---|
      | Builder, file | Dockerfile, `deploy/mcp/Dockerfile` |
      | Start command | `python -m app.mcp` |
      | Health check | `/health`, 60 seconds |
      | Restart | On failure, 5 times |
      | Overlap, draining | 30 seconds, 15 seconds |
      | Copies, region | 1, US East (Virginia) |
      | Public address | none yet, and never a TCP proxy: the service refuses to start with one |

- [ ] **11. New secrets, used nowhere else.** Eight, made on the operator's Mac.
      Nothing prints them:

      ```bash
      umask 077; python scripts/mcp/generate_keys.py --out ~/mita-production.env
      while IFS= read -r line; do
        name="${line%%=*}"; value="${line#*=}"; value="${value#\"}"; value="${value%\"}"
        printf '%s' "$value" | railway variable set "$name" --stdin --skip-deploys --json \
            --project <id> --environment production --service mita-mcp >/dev/null && echo "$name"
      done < ~/mita-production.env
      ```

      It prints eight names. `DATABASE_URL` is entered the same way:
      `postgresql://mita_mcp:<password>@postgres.railway.internal:5432/railway`.
      No value of staging, of the app's old production, or of this repository's
      history is used.
- [ ] **12. The settings that are not secret:**

      | Variable | Value |
      |---|---|
      | `ENVIRONMENT` | `production` |
      | `MCP_PUBLIC_URL`, `MCP_WIDGET_DOMAIN` | `https://mcp.mitafinance.com`, both |
      | `MCP_AUTH_MODE` | `builtin` |
      | `MCP_SUPPORT_URL` | `https://mitafinance.com/support` |
      | `MCP_TERMS_URL`, `MCP_PRIVACY_URL` | `https://mitafinance.com/terms`, `https://mitafinance.com/privacy`. With the new page for an account the service does not start without them |
      | `LOG_LEVEL`, `PORT` | `INFO`, `8080` |

      Not set: `OPENAI_API_KEY`, anything about mail or the app stores, and the
      limits per person and per address (their defaults are right). Later, during
      the submission: `OPENAI_APPS_CHALLENGE_TOKEN`.
- [ ] **13. Owner: keep the secrets, then close them.** The file goes into the
      password manager and is deleted from the Mac. In Railway each of the nine is
      **sealed** (⋮ → Seal): from then on nobody can read it there, the owner and
      Claude included. A sealed value can be replaced, not shown.
- [ ] **14. Deploy.** The log shows no error, `/health` is green.
      **STOP** if not. The service names the setting it misses in the last line of
      its log. Then the bucket and the daily copy: [backups.md](backups.md), steps 3
      and 5.

What replacing a secret does later: `MCP_OAUTH_PRIVATE_KEY` or
`MCP_GRANT_FINGERPRINT_SECRET` disconnects everybody, and they connect again.
`MCP_ANALYTICS_SECRET` must stay, or every person's usage statistics begin anew.
The others are noticed by nobody.

## D. The address

- [ ] **15. Owner: `mcp.mitafinance.com`.** The service → Settings → Networking →
      Custom domain, port 8080. Railway shows **two** records. Both go into
      Cloudflare → `mitafinance.com` → DNS:

      | Type | Name | Value | Proxy |
      |---|---|---|---|
      | CNAME | `mcp` | what Railway shows, ending in `.up.railway.app` | **DNS only**, the grey cloud |
      | TXT | what Railway shows | what Railway shows | – |

      Without the TXT record the address answers 404. Railway gets the
      certificate itself, within an hour as a rule. No other record is touched:
      the ones for the website and for mail (MX at IONOS) stay as they are. (Seen
      on 2026-12-24: there is no record for `mcp`, and no CAA record that would
      forbid the certificate.)
- [ ] **16. From outside:**

      ```bash
      H=https://mcp.mitafinance.com
      python scripts/mcp/build_fingerprint.py --base-url $H --expect-commit <commit>
      curl -s $H/.well-known/oauth-protected-resource/mcp
      curl -s -o /dev/null -w '%{http_code}\n' -X POST $H/mcp \
        -H 'content-type: application/json' -H 'accept: application/json, text/event-stream' \
        -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
      ```

      Expected: `fingerprint: MATCH` with `environment: production`; the resource
      is `https://mcp.mitafinance.com/mcp`; 401.
      **STOP** if one differs: remove the custom domain.

## E. Prove it before anybody comes

- [ ] **17. The release check and the whole conversation** against the new address,
      with accounts made up for it. For this hour only, the three limits staging
      has: `MCP_TOOL_CALLS_PER_MINUTE`, `MCP_LOGIN_ATTEMPTS_PER_MINUTE`,
      `MCP_OAUTH_REQUESTS_PER_MINUTE`.
      `smoke_release_212.py` and `e2e_v2.py`, both with `--database-url` through
      the tunnel, so that they delete their accounts. **Then the three variables
      are removed**, and the service is deployed once more.
      **STOP** if one check fails.
- [ ] **18. The first copy, and back again:** [backups.md](backups.md), steps 6 to 8.
      The program makes a copy and compares it with the database itself. Then the
      owner's own key has to open it, and a bad day has to bring a mail.
      **STOP** without "The drill worked": there is no backup yet, and nobody may
      sign up.
- [ ] **19. Somebody has to notice.** A monitor outside Railway asks
      `https://mcp.mitafinance.com/health` every five minutes and writes to the
      owner when the answer is not 200. One example that costs nothing and allows
      business use: [UptimeRobot](https://uptimerobot.com/pricing/). Try it once:
      a wrong path has to bring a mail.
- [ ] **20. Close up.** The key is removed from Railway and from the Mac, the tunnel
      is stopped, the list of keys is empty; `~/mita-new-url`,
      `~/mita-mcp-password`, `~/mita-backup-password`, `~/mita-backup-key.txt` and
      `~/mita-production.env` are deleted. No account is left but the ones that
      belong there.

Now the service is ready for [the review account](../chatgpt-app/review/review-account.md)
and [the submission](openai-submission.md).

## Afterwards

**Every day of the first week, then every week:** errors and refusals in the log
(429 means that a limit was reached), the time of a call, the size of the
database, the newest copy (`restore_backup.py list`). **Every three months** the
owner's key opens a copy: [backups.md](backups.md).

| What you see | What it means | What to do |
|---|---|---|
| Many 429 on `/token` or `/register` | Many people connect at once, or many share one address. Limits per address: 30 sign-in requests a minute, 5 new accounts an hour | Raise `MCP_OAUTH_REQUESTS_PER_MINUTE` or `MCP_REGISTRATIONS_PER_HOUR`: a setting, no new version |
| The database fills up | 80 % is the time to act: Hobby ends at 5 GB | Then the owner decides about Pro once more |
| A mail of one of the monitors | MITA does not answer, or a day has no good copy | "Ways back" below; [what the mail means](backups.md) |
| One processor core is busy all the time | About 10,000 people who use MITA a lot | A second copy needs shared limits first: work on the code |

**A new version:** CI, staging, the owner's check, a tag, then the service is
connected to the new commit, and `mita-backup` too. With a change of the database:
a copy first (`railway cron run --service mita-backup`), the migration through the
tunnel, then the service.

**Requests by mail:** delete my account, I forgot my password, a copy of my data.
ChatGPT has no button for any of them, so the promises of the policy are kept by
hand. How a person proves that the account is theirs, and what is answered:
[support-mail.md](support-mail.md). In this project each one needs a temporary
key and the tunnel of step 7, and the script runs from a checkout: the service's
own image does not contain it. On staging, deleting one account took 77 seconds
this way on 2026-12-24.

## Ways back

| When | Way back | What is lost |
|---|---|---|
| Before anybody has signed up | Remove the domain, or delete the project | Nothing |
| A new version misbehaves | Connect the service to the commit before it. Never `alembic downgrade` | Nothing |
| The service does not answer | Railway asks `/health` every 30 seconds and restarts it. If it is still marked "Unresponsive": Restart. With the database back it recovers by itself | Nothing |
| Data is damaged | First pause writing ([recovery.md](recovery.md), section 6, with this database). Then restore **into a new service** and bring back only the damaged rows | Nothing, if done in this order |
| The database is gone | The last copy into a new database, the two users again, the new `DATABASE_URL`: [backups.md](backups.md), "When it is needed" | What was written since that copy: up to 24 hours |
| A secret got out | Replace that one, see above | – |
| All of it has to stop | Remove the domain. ChatGPT says that MITA cannot be reached | Nothing |

## What was tried, and what was not

**Tried on 2026-12-24 on a Mac**, with the code of `8e9b00cf`, production settings
and a brand-new, empty database. The commands of steps 8, 9, 11, 16 and 18 and the
settings of step 12 were taken out of this page's text:

| | Result |
|---|---|
| Schema on the empty database | 0047, 51 tables, no account; about a second |
| The restricted user | Cannot create a table, cannot delete an account |
| Eight new secrets, entered with the loop of step 11 (a stand-in for Railway's command) | Arrive unchanged |
| The service with `ENVIRONMENT=production` and the address above | Healthy; `build_fingerprint.py`: MATCH; the sign-in addresses are right; 401 without a token |
| Without `MCP_WIDGET_DOMAIN`; with a TCP proxy | Refuses to start and says why, both times |
| The release check and the whole conversation on that database | 262 and 79 checks passed, no error and no refused right in the log |
| A copy by hand, encrypted, decrypted, restored, compared | IDENTICAL |
| The program that makes a copy every day | Good days, bad days and the way back, with made-up people: [what was tested](backups.md) |
| The database away and back | `/health` 503, then 200, without a restart. Started without a database, the service waits and recovers |

**Seen on staging:** Railway asks each live version for its health every 30
seconds since 2026-12-21, without anybody having switched that on.

**Not tried:** every click in Railway and Cloudflare on this page (they follow the
documentation of 2026-12-24); PostgreSQL 18 on the Mac (it was 15 and 17; staging has
run on 18 since the beginning); the image of the daily copy (this Mac has no
Docker, GitHub builds it after the next push); a real bucket at Railway; more than
a handful of people at the same time.
