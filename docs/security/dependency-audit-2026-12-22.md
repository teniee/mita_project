# Backend dependency audit, 2026-12-22

Audited: the release candidate `3ba8ffe3` (MITA 2.13.1). Changed: this branch,
`feat/backend-dependency-security`. Nothing here is deployed yet.

## How it was counted

* `requirements.txt` of the candidate was resolved again for Linux and Python
  3.12. The result equals what CI installed for that commit (run 51031502212;
  one package differs, psutil 6.1.1 against 6.0.0).
* Every package was checked against both public databases, OSV and PyPI
  (`pip-audit` 2.10.1). One problem listed under several numbers is counted
  once.
* The counts of October and November are not reused.

## Before and after

| Set | Packages | Before | After |
|---|---|---|---|
| **API** (`requirements.txt`, what production installs) | 111 → 105 | **146**: 6 critical, 64 high, 54 moderate, 22 low | **1** moderate |
| **MCP service** (`requirements-mcp.lock`) | 44 | 0 | 0, not touched |
| Test and developer tools with the API set (`requirements-dev.txt`) | 248 → 247 | 213: 8 critical, 80 high, 77 moderate, 48 low | 5: 1 critical, 2 high, 2 moderate (the API's one included) |

By package, for the API:

| Package | Before | Advisories (critical / high / moderate / low) | After | Left |
|---|---|---|---|---|
| Pillow | 11.0.0 | 57 (5 / 35 / 17 / 0) | 13.0.0 | 1 moderate |
| aiohttp | 3.12.14 | 49 (0 / 13 / 21 / 15) | removed | 0 |
| PyJWT | 2.10.1 | 17 (1 / 6 / 9 / 1) | 2.15.1 | 0 |
| python-multipart | 0.0.18 | 7 (0 / 3 / 1 / 3) | 0.0.32 | 0 |
| cryptography | 44.0.1 | 6 (0 / 4 / 1 / 1) | 50.0.2 | 0 |
| Starlette | 0.47.2 | 6 (0 / 3 / 2 / 1) | 1.7.0 | 0 |
| bleach | 6.2.0 | 2 (0 / 0 / 1 / 1) | 6.4.0 | 0 |
| python-dotenv | 1.0.1 | 1 (0 / 0 / 1 / 0) | 1.2.4 | 0 |
| requests | 2.32.4 | 1 (0 / 0 / 1 / 0) | 2.34.2 | 0 |

FastAPI went from 0.116.1 to 0.136.3, because the fixed Starlette needs it.

### What anybody could reach before

* **Without an account.** `/privacy-policy` and `/terms-of-service` are served
  as files. A `Range` header with thousands of parts made the old Starlette
  work for it (CVE-2025-62727): 4,000 parts took 878 ms on a laptop, now 1 ms.
  A form with 60,000 fields was read whole although the limit is 1,000
  (CVE-2026-54283); now it is refused.
* **With an account.** Receipt photos go to Pillow, which chooses the decoder
  from the content of the file. That is where the critical ones were.
* **Not reachable.** Nothing in the API imports aiohttp: it is gone. PyJWT's
  critical one concerns services that accept public-key and shared-secret
  tokens together; MITA's own tokens name one algorithm.

## What is left, and why

| Advisory | Where | Does it affect MITA? |
|---|---|---|
| CVE-2026-137940, moderate, published 2026-12-22 | Pillow 13.0.0, `ImageMath` integer division; **no fixed version exists** | No. Nothing in the code uses `ImageMath`. Raise Pillow when a fix appears |
| CVE-2026-31900 (critical), CVE-2026-114134 (high) | black 24.10.0, a code formatter used in CI | No. Both are about black's GitHub Action, which MITA does not use |
| CVE-2026-32274, high | black 24.10.0 | No. Needs an option for notebooks with a name chosen by an attacker; CI runs `black --check .` |
| CVE-2025-71176, moderate | pytest 8.3.3, a test tool | No. Needs another person with an account on the same machine |

black and pytest are never installed in production. The fixed black writes 43
files differently, migrations and a script in the Flutter folder among them, so
it does not belong in a release that is frozen. It is a small job for the day
after the launch.

## What was done so that nothing breaks

* **Every package is pinned**, the 57 brought in by others included. Before,
  each build took whatever was newest that day. `greenlet` is now named:
  SQLAlchemy asks for it only below Python 3.13, and without it there is no
  connection to the database.
* **The Python version is named** (`runtime.txt`: 3.12, as in CI and in the
  Dockerfile). Railpack, which `docs/owner-dependencies-checklist.md` names as
  production's builder, takes 3.13 when it finds none, and psycopg2-binary
  2.9.9 has no ready-made package for 3.13.
* **The API's contract is the same.** Old and new versions side by side: 295
  routes with the same paths, methods, names, status codes and dependencies,
  257 documented paths. The 12 differences are in the generated documentation
  only (how an upload field is described, two more fields of a validation
  error).
* **One default was switched back.** Since 0.132 FastAPI refuses a JSON body
  sent without a `Content-Type`. MITA always read it and still does
  (`strict_content_type=False`,
  `app/tests/test_json_body_without_content_type.py`).
* **Sessions survive.** Access and refresh tokens issued by the old set are
  accepted by the new one and the other way round, so nobody is signed out by
  the deployment or by a way back. A changed signature is refused in both.
* **Migrations** 0001 → 0047 run on an empty database with the new set.

**CI, the whole pipeline, green** on `02eca78a`
([run 51156653753](https://github.com/teniee/mita_project/actions/runs/51156653753)):
Backend 1,368 passed and no known vulnerability but the one named above; MCP
254 and 1,327 passed, the drawn calendar included; Mobile 663 passed, 3
skipped. The run before it was red in its last step by a false alarm: the
search for the amount 42.17 in the log had found the time 20:01:42.178.

## How it stays this way

* `app/tests/test_requirements_pinned.py`: every package a build installs is
  named with one version, the tests run on exactly those, and all builds use
  one Python version.
* **Backend CI, "Dependency audit"**: a known vulnerability in the API set
  fails the build. The one ignored number stands there with its reason.
* `security.yml` runs every Monday and fails on a finding. Until now its audits
  ended with `|| true` and could not fail.
* When the audit turns red: raise the version, run the tests, or add the number
  with a written reason. Never remove the step.

**For the owner:** Dependabot alerts, secret scanning and push protection are
all switched off for this public repository (Settings, the security section).
They are free for public repositories.

## Not covered here

* The operating-system packages of an image (`security.yml` scans them with
  Trivy) and the Flutter packages (no Flutter changes in this release).
* `infrastructure/lambda/secret-rotation/requirements.txt`: deployed nowhere.
  It asked for `asyncio-compat`, a package that does not exist on PyPI, so
  anybody could have published one under that name. The line is gone and the
  three vulnerable versions are raised.
* `mobile_app/scripts/requirements-prod.txt` has the same problem
  (`decimal-money` does not exist on PyPI) and an old aiohttp. It belongs to a
  script in the Flutter folder, which this release does not change: **do not
  install from that file** until the line is removed.
