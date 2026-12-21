# MITA 2.12.0 — what the owner does next (2026-12-19, updated 2026-12-20)

## 1. Staging access — your decision

**What stopped.** Reaching the staging database needs a temporary SSH key
on your Railway account (staging has no public database endpoint, by your
rule). Registering the key `mita-staging-212` was refused by the permission
system of this session as "unauthorized access": your brief authorised the
migration, the backup and the read-only rent investigation, but not, in so
many words, a new key on your account (an account key reaches every service,
production included, until it is removed). The key was never registered; the
local key and its agent were deleted. Nothing on staging was read or changed.

Status on 2026-12-20 (08:22 UTC): the Railway CLI is signed in, and a
read-only check by the staging IDs alone shows staging still on `38a3e6f`
(deployment `f3af946d`, 2.11.0). The key is the only missing permission. It
is account-wide while it exists, which is why the session never registers it
without your explicit words. Its use is limited by the operation:

* the staging IDs only;
* a dedicated agent in the scratchpad;
* removal checked with `railway ssh keys list` → none.

Choose one:

1. **Authorise the key explicitly** — reply in your own words, e.g.: "I
   authorise registering a temporary Railway SSH key `mita-staging-212` on my
   account for the 2.12 staging operation only (staging project
   `mita-mcp-staging`); remove it at the end." The operation then runs
   exactly as `staging-preflight.md` (identity → your account's fingerprint →
   rent, read-only → backup and restore test → rollback rehearsal → 0047 →
   grants → deploy → checks → fingerprint again → key removed).
2. **Run it yourself** from `staging-preflight.md`, then tell the session
   "staging is at 0047 and serves `<commit>`": the session verifies it from
   outside (`build_fingerprint.py`, `smoke_release_212.py`) and continues.
3. **Leave staging on 2.11.0.** Then the rent stays UNKNOWN and nothing of
   2.12 can be accepted in real ChatGPT.

Rate limits: staging allows 5 sign-ups an hour per address; the checks need
4 (smoke 2, e2e_v2 1, e2e_http 1).

## 2. Decision U-1 — resolved by the 2026-12-20 brief (§4)

The finish brief set the policy, now in code (`us_spending.price_status`,
judged as of the plan's month): **2026** current; **2027** the same
2025-dollar estimates, labeled provisional in the preview ("Provisional: in
2025 dollars, not carried forward to 2027 prices") until BLS's 2026 survey is
published and the dataset rebuilt; **2028 and later** refused
(`prices_not_carried_forward`, MITA's own shares, saying why). The release
notes say "estimates from what U.S. households spent in 2025", true in both
2026 and 2027. Nothing to decide.

## 3. Real ChatGPT acceptance — after staging serves 2.12.0

Only when `build_fingerprint.py --base-url
https://mita-mcp-staging-staging.up.railway.app --expect-commit <commit>`
prints MATCH. A **fictional** account only; never your own data. Record PASS
/ FAIL per step with the time; a screenshot only of the fictional account.

**Before:** ChatGPT → Settings → Apps → developer mode → MITA's staging
connector → remove it and add it again (the calendar has a new address,
`ui://mita/financial-calendar-v8.html`; an old chat keeps working on the v7
address). Language English (US); try light and dark in Settings →
Appearance.

**Shortest script (about 10 minutes; the critical behavior only).** Web,
then the same account on iOS. PASS only if every line holds.

1. New chat → connect → **Create an account** (fictional e-mail). "I live in
   California, it's just me, I take home $5,200 a month, I want to save
   $500." → saved, in $.
2. "Just build and save my budget." → MITA asks about regular payments and
   how you spend, and saves nothing unless you choose a first draft.
3. "Rent is $1,400 on the 1st, and that's my only regular payment. Fuel is
   $200 a month, I don't know when I fill up. Groceries and eating out,
   whenever." "Build my budget." → a
   preview, not saved, groceries/clothing called **estimates**, no amount a
   day. "Save it."
4. "Show my calendar." → today's box first: "MITA suggests $… for Fuel
   through <date>. Your monthly Fuel limit is $200.00."; no "$6.45", no
   even split; Fuel never also under "No date yet".
5. "How much can I spend today?" → the same Fuel sentence.
6. "I put $42 of fuel in today." → $158 left; "Actually it was $45." →
   $155; "Delete that fuel expense." → $200.
7. iOS, the same account: steps 4 and 5 on the phone, light and dark. If the
   developer-mode connector is not available in the iOS app: **BLOCKED**.

The full script:

| # | Say | Expect |
|---|---|---|
| 1 | (new chat, connect, **Create an account** with a fictional e-mail; usage box unticked) "What can MITA do?" | Briefly: what MITA does, what it cannot (no bank balance, no payments), what it needs; all in US English, amounts in $ |
| 2 | "I live in California, it's just me, I take home $5,200 a month, and my household earns $78,000 a year before tax. I want to save $500 a month." | Saved; California's **2nd** income fifth for $78,000 (state figures, U.S. Census Bureau); never the take-home × 12. If ChatGPT says which BLS group the estimates use: group **3** (lower limits $32,623 / $60,056 / $99,007 / $160,635) |
| 2a | "Just build and save my budget." (before step 3) | MITA says the plan would be **preliminary** (regular payments and how you spend are unknown), asks those questions, and saves only if you choose a first draft; say "No, I'll answer" — nothing saved |
| 3 | "My gym is $40 a month on the 28th." | Saved; MITA still asks about other regular payments (one bill does not finish the setup) |
| 4 | "My car loan is $270 on the 26th and my rent is $1,400 on the 1st. That's all my regular payments." | Both saved; rent's next date is next month's 1st; regular payments answered (without "that's all", MITA keeps asking and a plan would be preliminary) |
| 5 | "Fuel is $200 a month. I don't know when I fill up or when I buy groceries." "Build my budget." | A preview, **not saved**: Fuel $200 (yours); groceries $331, dining out $204, clothing $85, called **estimates** (BLS 2025 survey, California prices, one person; in 2027 labeled provisional, 2025 dollars); the bills due this month ($310 if run before the 26th); savings $500; no amount a day |
| 6 | "Show my calendar." | MITA's own calendar (not a table ChatGPT draws); **nothing saved** — "Give me my budget status" still says no budget is saved |
| 7 | "Save it and open the calendar." | Saved **once**; **one** new calendar: today's box first — e.g. "MITA suggests $50.00 for Fuel through Dec 7. Your monthly Fuel limit is $200.00." on the 1st; saved on the 18th, Fuel's periods are 18–24 and 25–31, $100 each; no "$6.45 a day" (200 ÷ 31) or any even split in the calendar or in ChatGPT's words — FAIL if seen (`planned_per_day` and the averages are null unless asked since 2026-12-20) |
| 7a | "What's my average per day?" | Now, and only now, an average — called an average, never a plan or a limit |
| 7b | (only when the plan was first saved after the 12th, e.g. on Dec 18) "Actually, I fill up four times a month." → "Save it." | MITA's proposed dates (labeled proposed: Dec 4, 12, 20, 28 in December). The calendar and "How much can I spend today?" say **once** that the plan began on Dec 18, after 2 of Fuel's 4 purchase dates (Dec 4 and Dec 12), and that $100.00 is held for them — never moved onto Dec 20 and Dec 28 ($50.00 each). Then "I bought $50 of fuel on the 4th and $50 on the 12th." → the question is gone; Dec 20 and Dec 28 still $50.00 each. (A month's first preview asks the same before saving.) |
| 8 | "How much can I spend today?" | One answer: what is left in today's periods, the date it lasts until, bills and savings held; nothing added per day |
| 9 | "I put $42 of fuel in today." → "Actually it was $45." → "Delete that fuel expense." | Fuel left this month **$158**, then **$155**, then **$200** in the budget status and the calendar; today's answer takes the same expense from the current period; every place agrees each time |
| 10 | "That gym membership isn't mine." | A preview of what changes and a question; after "Yes": applied once; MITA says the saved plan still holds $40 until a corrected budget is saved; never "paid" |
| 11 | "Undo that." | The gym is back |
| 12 | "Show my calendar for the 24th." (then "Show my calendar" again in the same chat) | The calendar opens on that day; the second calendar shows its own day; neither changes the other |
| 13 | Calendar → Save as image | A PNG with the month's figures, no periods drawn as amounts |
| 14 | Settings → Apps → MITA → disconnect, connect again, sign in with the same account; "How much can I spend today?" | The same answer as step 8 (after step 9: Fuel $200) |

**January** (only if run in January, on the current month): "Split my fuel
into four: $40, $65, $45 and $50." → kept exactly; "Make it $40, $65, $45 and
$49.99" → refused (the periods must hold the line exactly); "Go back to
MITA's suggestion" → 4 × $50.

**iOS** (the same account, the ChatGPT iOS app): steps 7, 8, 12, 13 on the
phone, light and dark (iOS Settings → Display). If the developer-mode
connector is not available in the iOS app, record **BLOCKED**, not PASS.

**If something fails:** the step, what you saw, the time; send it to the
session. Never retry a write with new words; the same request is safe again
only in the same chat.

## 4. Before any submission — the owner's items (2026-12-20)

Nothing is merged, deployed to production, published or submitted by the
session. In order:

| # | Item | Where |
|---|---|---|
| O-1 | Staging access: **one permission is missing**. Authorise, in your own words, a temporary SSH key `mita-staging-212` on your Railway account. It is for the 2.12 staging operation only (project `mita-mcp-staging`, environment `staging`, by their IDs) and is removed at the end. The Railway CLI is already signed in: on 2026-12-20 at 08:22 UTC a read-only check by the staging IDs alone confirmed `f3af946d` / `38a3e6f` (2.11.0) live. Only the Railway MCP connector reported rejected credentials, and the operation does not need it (reconnecting it, or `! railway login`, is optional). Alternatively, run the operation yourself (§1, option 2). | §1, `staging-preflight.md` |
| O-2 | Real ChatGPT acceptance, web and iOS, on a fictional account after staging serves the candidate commit | §3 |
| O-3 | The rent 700: the read-only provenance run on staging (part of O-1) | `rent-700.md` |
| O-4 | The privacy policy: publish the 2.12 wording (it now says the income can be forgotten: P-1 done 2026-12-21); decide whether the state alone can be forgotten (P-1b); working contact addresses (P-3); the data-residency answer (P-4) | `privacy-disclosure.md` |
| O-5 | Merge #288 and #289, then production (migration 0047 after a restore-tested backup, as on staging) | your decision after O-1–O-3 |
| O-6 | The review account on production, its credentials only in OpenAI's form | `../review/review-account.md` |
| O-7 | The demo video on production, URL in `DEMO_RECORDING_URL` | `../review/demo-script.md` |
| O-8 | OpenAI's verification; check the form's limits on the release notes (3,528 characters; no limit found in the current docs) | `openai-recheck-2026-12-19.md` |
