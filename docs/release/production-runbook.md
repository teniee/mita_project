# Putting MITA into production: the checklist

**Nothing here has been done.** Production was last looked at on 2026-11-17
and never touched for this release. Every step marked **Owner** needs an
explicit yes on the day, also when Claude carries it out.

**STOP means:** change nothing more. What runs now goes on running. Write down
the time and what you saw, and open [recovery.md](recovery.md) at "Where am I?".

**"Healthy" means:** Railway shows the deployment as Active, and `/health` says
`"database": "connected"`. `"status": "degraded"` alone is no reason to stop: it
says so whenever Sentry or Firebase is not set up.

## What goes out, and in which order

| Step | What | Database | If it goes wrong |
|---|---|---|---|
| 1 | The **recovery build**: today's code with the release's migrations and its updated packages (PR #293) | 0036 → 0047 | Before the migration ends: nothing has changed. After it: the same code with the old packages |
| 2 | **The release** (PR #294; it contains #288, #289, #290 and #292) | none | Back to step 1's deployment, one click, no row lost |
| 3 | The **ChatGPT service**, a new service nobody uses yet | grants for its role | Take its domain away |
| 4 | **The website** (PR #291), on Cloudflare Pages | none | Point the domain back to the old hosting |
| 5 | **The submission** to OpenAI | none | – |

**Why two deployments instead of one.** The build that runs in production today
cannot start on the new schema ("Can't locate revision identified by '0047'").
Released in one go, a problem after the migration leaves no way back but a
restore, and everything people wrote since is lost. Released in two, the
migration happens under code that is known, and step 2 can be undone at any
time. All of it was rehearsed: [recovery.md](recovery.md), "What was rehearsed".

---

## A. Before the day (nothing changes for anybody)

- [ ] **1. One commit.** The release is the head of `feat/launch-readiness`.
      "Main CI/CD Pipeline" and "Production rehearsal (PostgreSQL 17)" are
      green on it. A push that changes only documents starts neither: then
      they are green on the last commit before it that changed anything else,
      and `git diff --stat <that commit> <head>` lists only `docs/` and `.md`.
      **Owner:** close #254, #287 and #288. They are open, are not drafts, and
      merging any of them would deploy production past this checklist.
      **STOP** if anything is red, or code was changed after the green run.
- [ ] **2. Staging runs it** and the owner has accepted it in the real ChatGPT
      (`../chatgpt-app/release-2.13.1/owner-steps.md` §1).
      `python scripts/mcp/build_fingerprint.py --base-url <staging>
      --expect-commit <sha>` says MATCH.
      **Not the final build yet:** 2.13.2 corrects errors in the money
      ([README.md](README.md)). It has to run on staging before the owner's
      check.
      (2026-12-23: staging runs `21a5a7eb` since 08:03 UTC, MATCH, and every
      check from outside passed: `../chatgpt-app/staging.md`. The owner's
      acceptance is what is missing.)
      **STOP** if a step of the acceptance failed or was BLOCKED.
- [ ] **3. Look at production again**, reading only, and compare:

      | Fact | Expected |
      |---|---|
      | Services | `mita-production` and `mita-production-db`, nothing else |
      | Active deployment | commit `3aa52b7` or `27ed25d` |
      | `/health` | `alembic_revision` `0036`, database `connected` |
      | Database | PostgreSQL 17, one volume |
      | Public database access (TCP proxy) | none, on either service |
      | Source | branch `main`, start command `bash start.sh` |
      | Variables, names only | `DATABASE_URL`, `SECRET_KEY`, `JWT_SECRET`, `OPENAI_API_KEY`, `REDIS_URL`; no `WEB_APP_URL` |

      **STOP** if any line differs. Find out why first.
- [ ] **4. Owner: switch the health check on.** `mita-production` → Settings →
      Deploy → Healthcheck path `/health`, timeout 300 seconds. Saving deploys
      the head of `main` (`27ed25d`, the same backend as today). Leave "Wait
      for CI" off until the release is out: it would put half an hour or more
      between the check of step 11 and the migration.
      From now on Railway keeps the old build serving until the new one
      answers. Without this, a failed migration takes the API down.
      Leave "Liveness Checks" (Settings → Feature-flags) off here and in step
      22: [health-and-readiness.md](health-and-readiness.md).
      **STOP** if that deployment is not healthy, or `/health` does not say
      `27ed25d` and `0036`.
- [ ] **5. Owner: every password and key of production is replaced**
      ([credential-rotation-checklist.md](credential-rotation-checklist.md)).
      It can be done on any day before the release, the sooner the better.
      **STOP** if `check_leaked_secrets.py` prints `MATCH`, `LOOK` or `UNSEEN`.

## B. On the day: a backup that is known to work

Choose a quiet hour. Allow two hours for B and C.

- [ ] **6. Tools and access.** On the operator's computer:

      * A temporary SSH key, allowed by the owner for this day, and a tunnel to
        `mita-production-db`. Never a public proxy. The address of the database
        through the tunnel, with its password, goes into the file
        `~/mita-live-url`, readable by you alone (`chmod 600`).
      * PostgreSQL **17**, tools and a server: `brew install postgresql@17`.
        The server gets port 5417, because another version may hold 5432.
      * The release's scripts, and beside them the recovery build. Once:

      ```bash
      cd ~/mita_project && git fetch && git switch feat/launch-readiness
      git worktree add --detach ~/mita-recovery origin/claude/recovery-schema-0047
      export PATH="/opt/homebrew/opt/postgresql@17/bin:$PATH"
      initdb -D ~/mita-pg17 -E UTF8
      pg_ctl -D ~/mita-pg17 -l ~/mita-pg17/server.log -o "-p 5417" -w start
      ```

      **In every window** used from here on, first:

      ```bash
      cd ~/mita_project; umask 077     # new files are readable by you alone
      export PATH="/opt/homebrew/opt/postgresql@17/bin:$PWD/.venv-mcp/bin:$PATH"
      export PGHOST=localhost PGPORT=5417 LIVE_URL="$(cat ~/mita-live-url)"
      pg_dump --version; python -c "import psycopg2, alembic"
      ```

      (`.venv-mcp` is that folder's own Python: `requirements-mcp.lock` and
      `alembic==1.14.0`.)
      **STOP** if `pg_dump` is older than 17, it refuses this server, or if the
      last line prints an error.
- [ ] **7. Dump.** Nobody is locked out. In one window:

      ```bash
      createdb mita_restored
      FIRST_URL="$LIVE_URL" SECOND_URL=postgresql:///mita_restored \
          python scripts/release/compare_databases.py --hold
      ```

      It prints a `pg_dump` command with `--snapshot=…` and waits. In a second
      one, with that snapshot:

      ```bash
      pg_dump -Fc --snapshot=<what it printed> "$LIVE_URL" > ~/mita-live.dump
      pg_restore --exit-on-error --no-owner --no-acl -d mita_restored ~/mita-live.dump
      shasum -a 256 ~/mita-live.dump
      ```

- [ ] **8. Compare.** Press Enter in the first window. It must end with
      `IDENTICAL`. Write down the counts and sums it prints and the SHA-256.
      **STOP** on `DIFFERENT` or an error. There is no backup yet.
- [ ] **9. Try the migration on the copy**, not on production:

      ```bash
      createdb -T mita_restored mita_try
      (cd ~/mita-recovery && DATABASE_URL="postgresql://localhost:5417/mita_try?sslmode=disable" \
          python -m alembic upgrade head)
      FIRST_URL=postgresql:///mita_restored SECOND_URL=postgresql:///mita_try \
          python scripts/release/compare_databases.py
      ```

      Expected: it ends with `DIFFERENT: 1 rows only in FIRST, 7 only in
      SECOND, 0 changed` (the version number and six thresholds of the usage
      statistics), and every line about columns, constraints, indexes and views
      begins with `0 only in FIRST`.
      **STOP** if it fails or says anything else. Production's schema differs
      from what was rehearsed, and nobody has been harmed by finding it out here.
- [ ] **10. Keep the dump** encrypted, in two places outside Railway, readable
      by the owner alone. It holds people's finances. So do `~/mita-live.dump`
      and the folder `~/mita-pg17`. All of them are deleted seven days after
      step 2.
      On a Pro plan also: `mita-production-db` → Backups → Create. Quick to
      restore, but it lives and dies with that volume.

## C. Step 1: the recovery build

- [ ] **11. Free and as expected:**
      `psql "$LIVE_URL" -f scripts/release/preflight.sql` says **GO**. The
      window of step 7 is closed.
      **STOP** on anything else.
- [ ] **12. Owner: a time limit for the migration.** Variable
      `MIGRATION_DATABASE_URL` on `mita-production` = the value of
      `DATABASE_URL` followed by `options=-c%20lock_timeout%3D5000` (after `?`,
      or after `&` if the address already has a `?`). A migration that has to
      wait then gives up after 5 seconds instead of holding everybody up.
- [ ] **13. Owner: merge PR #293** into `main`, "Create a merge commit".
      A deployment of that commit appears within a few minutes. If none does
      (`27ed25d` once got none): Deployments → Deploy latest commit.
- [ ] **14. Watch its log:** `Running upgrade 0036 -> 0037` … `0046 -> 0047`,
      then `/health` with the new commit and `0047`.

      | You see | It means | Do |
      |---|---|---|
      | `lock timeout` | Somebody was in the way. Database at 0036, old build serving | Step 11 again, then Redeploy. After the third time: **STOP** for the day |
      | any other error in the migration | Database at 0036, old build serving | **STOP** |
      | healthy, `0047` | The migration is done | `SELECT origin, count(*) FROM scheduled_expenses GROUP BY 1;` lists only `unknown`: no saved payment will be recorded by itself. Go on; anything else: **STOP** |
      | no answer from `/health` for two minutes | – | **STOP** |

- [ ] **15. Ten minutes of checks**, with an account made for it: sign up in
      the app, sign in, record an expense, open the calendar, the dashboard and
      the forecast; send the website's waitlist form once. No error in the log.
      **STOP** if one fails.
- [ ] **16. Leave it for a day.** Then look at the log once more.
      **STOP** on errors that were not there the day before.

## D. Step 2: the release

- [ ] **17. What is merged is what was tested.** The merge adds nothing but
      the note in `CLAUDE.md`:
      `git diff --stat <tested commit> $(git merge-tree --write-tree origin/main <tested commit>)`.
      **STOP** if it lists anything else.
- [ ] **18. Owner: merge PR #294** into `main` (change its base to `main`
      first), "Create a merge commit". One deployment. Its log has **no**
      `Running upgrade` line. `/health`: the new commit, still `0047`.
      Close #289, #290 and #292: they are in it.
      **STOP** if the log shows a migration, or it does not become healthy.
- [ ] **19. The checks of step 15 again**, and delete the account in the app
      (Settings → Delete Account). Ask for a password reset: the answer is
      friendly and no mail goes out.
      **STOP** if one fails: Deployments → step 1's deployment → ⋮ → Rollback.
      Railway keeps it for 72 hours on Hobby, 120 on Pro.
- [ ] **20. Owner: remove `MIGRATION_DATABASE_URL`.**

## E. Step 3: the ChatGPT service

- [ ] **21. Its database role:** `scripts/mcp/mcp_service_role.sql` of the
      released commit, in the database container, the password from a file only
      you can read, `log_statement = 'none'`.
      **STOP** if the role can create a table.
- [ ] **22. Owner: the service `mita-mcp`.** Its settings are entered by hand
      with the values of `deploy/mcp/railway.json` (Railway no longer wants
      settings in a file): builder Dockerfile, `deploy/mcp/Dockerfile`, health
      check `/health`, 60 seconds, one copy, region us-east4. The source is
      **pinned to the released commit** and never follows a branch. No TCP
      proxy: it refuses to start with one. Variables:
      `../chatgpt-app/OWNER_ACTIONS.md`, step 6.
- [ ] **23. Owner: its final address.** For example `mcp.mitafinance.com`:
      a CNAME to Railway, and `MCP_PUBLIC_URL` with exactly that address. The
      domain's DNS is in Cloudflare: this record gets **"DNS only"** (the grey
      cloud). Nothing was tested through Cloudflare's proxy: MITA's limits per
      address count the address Railway reports, and a bot check would stop
      ChatGPT's own requests.
      Choose one to keep. OpenAI lets it be changed later ("Stage an MCP
      update"), but then everybody has to connect again.
- [ ] **24. Check:**
      `build_fingerprint.py --base-url https://<address> --expect-commit <sha>`
      says MATCH; `POST /mcp` without a token answers 401; one account signs up
      in ChatGPT's developer mode, makes a budget, records an expense and is
      deleted with `scripts/mcp/delete_account.py`. In the log
      (`duration_ms`) the calendar takes well under a second; if every call is
      slow, deploy again: that helped on staging
      (`../chatgpt-app/release-2.13.1/performance.md`).
      **STOP** if one fails. Remove the domain; nobody else uses the service.

## F. Step 4: the website

The owner decided on 2026-12-23: Cloudflare Pages, with the domain's DNS in
Cloudflare. What is said here about Cloudflare was read in its documentation
that day and not tried.

- [ ] **25. It is complete, approved and fits Cloudflare Pages.** On
      `website-launch-pages`:

      * **Not done yet, a small change.** The pages were made
        for a server that reads `.htaccess`. Cloudflare Pages reads
        [`_redirects`](https://developers.cloudflare.com/pages/configuration/redirects/)
        and [`_headers`](https://developers.cloudflare.com/pages/configuration/headers/)
        from the same folder instead, and
        [serves](https://developers.cloudflare.com/pages/configuration/serving-pages/)
        `privacy/index.html` at `/privacy/`, with a slash, but `privacy.html`
        at `/privacy`. So the three pages become `privacy.html`, `terms.html`
        and `support.html`, the old addresses and the security headers move to
        those two files, and the browser checks run again. The policy also has
        to name Cloudflare and IONOS.
      * `python build.py --release` succeeds. It refuses while a fact, the
        lawyer's approval or the check of a mailbox is missing.
- [ ] **26. Owner: publish `public/`**, all of it and nothing else.

      * Cloudflare → Workers & Pages → Create application → Get started → Drag
        and drop your files. Look at it at its `pages.dev` address first. The
        waitlist form does not work there: the API accepts it only from
        `mitafinance.com`.
      * Write down the present records of `mitafinance.com` and `www`: they
        are the way back. Then add `mitafinance.com` to the project as its
        custom domain; Cloudflare enters the new record itself. `www` leads
        there with [a Bulk Redirect](https://developers.cloudflare.com/pages/how-to/www-redirect/).
        **Leave the records for mail (MX, TXT) alone.**
      * **Do not connect the GitHub repository while pages are drafts.** By
        default Cloudflare then publishes every commit of every branch at an
        address anybody can open
        ([previews](https://developers.cloudflare.com/pages/configuration/preview-deployments/)),
        the drafts of the policy and the terms among them. If you connect it
        later: production branch `website`, never `main`, and Settings → Build
        → Branch control → Preview branch: None. That is a new project; one
        made by hand cannot be connected.
- [ ] **27. Check:** `https://mitafinance.com`, `/privacy`, `/terms`,
      `/support`, `/privacy-policy`, `/terms-of-service` open over **HTTPS**
      without a warning, each with its own page; `http://` and `www` lead
      there; the waitlist form works (the API accepts it only from
      `https://`); a mail to `support@` and one to `privacy@mitafinance.com`
      still arrive and can be answered.
      **STOP** if one fails: OpenAI's reviewers open every one of them.

## G. Step 5: the submission

- [ ] **28.** [openai-submission.md](openai-submission.md), from the top.

## H. Afterwards

- [ ] Temporary SSH key removed, tunnel closed, the list of keys looked at,
      `~/mita-live-url` deleted.
- [ ] The accounts made for the checks deleted.
- [ ] "Wait for CI" switched on: from now on a red commit is not deployed.
- [ ] The log looked at every day for a week.
- [ ] After seven days: the dump and its copies deleted, and the restored
      databases: `pg_ctl -D ~/mita-pg17 stop`, then delete `~/mita-pg17`,
      `~/mita-live.dump` and `~/mita-recovery` (`git worktree remove`).
