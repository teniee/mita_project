# Replacing passwords and keys: the checklist

For the owner. **Nothing here has been done.** No old value was tried anywhere
to see whether it still works, and none is written down here.

**Why all of them.** This repository is public, so everything that was ever
committed to it counts as known to everybody. On top of that, Railway announced
on 2026-10-21 that variables of its customers may have been read, and advised
replacing them. Staging was done on 2026-10-23 (looked at again on 2026-12-23
with the command of part E: 54 variables, no match), production not yet. So every
secret of production is replaced, whatever the script below says. The script
then proves that no old value is left.

**It does not have to wait for the release.** Part A can be done today. It is
step 5 of [the release checklist](production-runbook.md), and the release stops
there while it is open.

**Rules**

* Make new values on your own computer: `openssl rand -hex 32`. Each one is
  used once.
* Keep them in a password manager. Never in a chat, a mail, an issue, a
  screenshot or a file in this repository.
* Railway collects changes ("Details" in the banner) and applies them together
  when you press **Deploy**. Each Deploy restarts the service.
* Do not seal a variable before part E. Railway leaves sealed ones out of the
  list, and the script would not see them.

---

## A. Production, in this order

**First** switch the health check on (release checklist, step 4). A typing
mistake then leaves the old build serving instead of taking the API down.

All in Railway → project **Mita Finance** → environment **production**.

| # | What | What you do | What people notice | Check |
|---|---|---|---|---|
| 1 | `SECRET_KEY` of `mita-production`. **The most important one: it signs every sign-in of the app** | New value | Everybody signs in again, once | An app that was signed in asks for the password |
| 2 | `JWT_SECRET` | Another new value. Same Deploy as 1 | Nothing | `/health`: `"jwt_secret_configured": true` |
| 3 | `JWT_PREVIOUS_SECRET` | **It must not exist.** Delete it if it does. Same Deploy | Nothing | The script prints no `LOOK` |
| 4 | The database's password | `mita-production-db` → Database → **Config** → Connection → **Regenerate**. Never edit the variable by hand: that changes only one side | Up to a few minutes of errors. Choose a quiet hour | `/health`: `"database": "connected"` |
| 5 | `DATABASE_URL` of `mita-production` | If it refers to the database (`${{…}}`), Railway changes it and restarts the API by itself. If it holds a copy, paste the new address at once, with the private host `mita-production-db.railway.internal` | – | as 4 |
| 6 | Redis: `REDIS_URL`, `UPSTASH_REDIS_URL`, `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN` | Upstash → the database named in `REDIS_URL` → Reset password. That also ends the old REST tokens. Copy all four again | Limits and sign-outs start counting anew | `/health`: `redis` connected |
| 7 | `OPENAI_API_KEY` | platform.openai.com → API keys → a new key → Railway → then delete every old key. Look at Usage for calls nobody made | Nothing | An AI answer in the app; no old key in the list |
| 8 | `FIREBASE_JSON` (it holds a private key) | Google Cloud → IAM & Admin → Service accounts → the Firebase account → Keys → Add key → JSON → Railway → then delete the old key | Nothing | `/health`: `"firebase": "initialized"` |
| 9 | Whatever else is set: `SMTP_PASSWORD` or another mail key, `METRICS_TOKEN`, `APPSTORE_SHARED_SECRET`, `APNS_KEY`, AWS keys | A new one from its provider, then Railway, then delete the old one | Nothing | The provider's list shows only the new one |

**STOP** if a Deploy does not become Active, or `/health` does not say
`"database": "connected"` afterwards (`"status": "degraded"` alone is no reason:
it says so whenever Sentry or Firebase is not set up). Open the last deployment
that worked → ⋮ → Rollback. It brings its variables back too, so start again
from that row. After row 4 a rollback brings back an address with the old
password: correct `DATABASE_URL` instead.

**Why row 3.** The API signs with `SECRET_KEY` and also accepts anything signed
with `JWT_PREVIOUS_SECRET`. Older notes said to put the old value there for a
while. With a value that was public, that keeps the door open. Losing the
sign-ins once is the price.

## B. Services of earlier years

Each may still exist and may still hold people's data. None is used by
production. **Look first, then delete the whole thing**; a new password for
something nobody uses only makes work.

| # | What | What you do | Check |
|---|---|---|---|
| 10 | Supabase, project `atdcxppfflmiwjwjuqyl` (an earlier production database) | Open it. Are there people's data in it that exist nowhere else? Export those. Then Settings → General → **Delete project**. It cannot be undone. To keep it: a new secret key and delete the old one (Settings → API Keys), deactivate the legacy keys, reset the database password | The project is gone; or its key list shows only new ones |
| 11 | Upstash, databases `integral-jaybird-23463` and `boss-koi-24462` | Delete both, unless `REDIS_URL` names one of them: then row 6 | Not in the list |
| 12 | Render, services and databases of 2025 | Delete | Not in the list |
| 13 | OpenAI, the key of 2025 | Row 7 removes it | – |
| 14 | Railway, projects other than **Mita Finance** and the staging one | Open each. Delete what is not used, with its variables | Only known projects in the list |
| 15 | Grafana, if one was ever started | Delete it, or a new password | – |

## C. The ChatGPT service

It gets values of its own, made for it alone:
`python scripts/mcp/generate_keys.py --out <a new file>`. Never one of
staging's or the API's. `MCP_ANALYTICS_SECRET` stays the same afterwards:
changing it splits the usage statistics.

## D. So that it does not happen again

| # | What | Where |
|---|---|---|
| 16 | Secret scanning and push protection. Free for a public repository, **off today** | GitHub → `mita_project` → Settings → Advanced Security → Secret Protection → Enable, then Push protection |
| 17 | Dependabot alerts, **off today** | The same page |
| 18 | Signing in with a second factor | GitHub, Railway, Cloudflare (whoever holds it holds the website and the mail), IONOS, OpenAI, Google, Upstash, Supabase |
| 19 | Keys and tokens for Railway | Account settings → Tokens and SSH keys: only what you know |
| 20 | The app's Google keys. They are public by design and only have to be restricted | Google Cloud → APIs & Services → Credentials → each key: only this app (package or bundle id) and only the APIs it uses |
| 21 | Accounts made for tests in production (addresses at `example.com`) | Delete them with `scripts/mcp/delete_account.py`. One old script gave its account a password that was in the public code |

## E. Proof

Signed in to Railway. It prints names, never a value. The second line matters
until the release is in `main`: older branches have an older script that knows
33 values instead of 43 and refuses `--expect`.

```bash
cd ~/mita_project
git fetch && git switch feat/launch-readiness
railway variable list --project d44d0580-3476-4e46-bc4c-b2d95dac64cd \
    --environment production --service mita-production --json \
  | python3 scripts/mcp/check_leaked_secrets.py --source mita-production \
      --expect SECRET_KEY JWT_SECRET DATABASE_URL REDIS_URL OPENAI_API_KEY
railway variable list --project d44d0580-3476-4e46-bc4c-b2d95dac64cd \
    --environment production --service mita-production-db --json \
  | python3 scripts/mcp/check_leaked_secrets.py --source mita-production-db \
      --expect DATABASE_URL
python3 scripts/mcp/check_leaked_secrets.py --source this-computer < ~/.claude.json
```

| It prints | It means |
|---|---|
| `MATCH` | This variable still holds a value that was public. Replace it |
| `LOOK` | `JWT_PREVIOUS_SECRET` is set. Row 3 |
| `UNSEEN` | This variable was not in the list, so it was **not** checked |
| `0 match(es) … 0 more to look at` | Done |

**STOP: no release while it prints `MATCH`, `LOOK` or `UNSEEN`.**

The script knows the values that were in the public history: 43 of them, found
by reading every version of every file. It cannot know what Railway's incident
exposed. That is why part A replaces everything, also what the script calls
clean.
