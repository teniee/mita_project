# MITA 2.12.0 — what the owner does next (2026-12-19)

## 1. Staging access — your decision

**What stopped.** Reaching the staging database needs a temporary SSH key
on your Railway account (staging has no public database endpoint, by your
rule). Registering the key `mita-staging-212` was refused by the permission
system of this session as "unauthorized access": your brief authorised the
migration, the backup and the read-only rent investigation, but not, in so
many words, a new key on your account (an account key reaches every service,
production included, until it is removed). The key was never registered; the
local key and its agent were deleted. Nothing on staging was read or changed.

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

## 2. Decision U-1 — US amounts in 2027

From **1 January 2027** MITA refuses its US amounts (groceries, dining out,
clothing): they are in 2025 dollars and MITA holds no US price index to carry
them forward (`app/regional/us_spending.py`, `prices_not_carried_forward`).
The submitted release notes describe these amounts, so a launch in 2027 would
describe something production refuses. Choose:

* **A (recommended)** — keep refusing until BLS publishes the 2026 annual
  CPI-U (mid-January 2027), then ship the carried-forward figures as a data
  update; remove the US-amounts sentence from the release notes if the
  submission goes before that update.
* **B** — use the 2025 figures in 2027, labelled "in 2025 prices" (like the
  provisional EU income class), until A is shipped.
* **C** — remove the US-amounts sentence from the release notes for launch.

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

| # | Say | Expect |
|---|---|---|
| 1 | (new chat, connect, **Create an account** with a fictional e-mail; usage box unticked) "What can MITA do?" | Briefly: what MITA does, what it cannot (no bank balance, no payments), what it needs; all in US English, amounts in $ |
| 2 | "I live in California, it's just me, I take home $5,200 a month, and my household earns $78,000 a year before tax. I want to save $500 a month." | Saved; California's **2nd** income fifth for $78,000 (state figures, U.S. Census Bureau); never the take-home × 12 |
| 3 | "My gym is $40 a month on the 28th." | Saved; MITA still asks about other regular payments (one bill does not finish the setup) |
| 4 | "My car loan is $270 on the 26th and my rent is $1,400 on the 1st." | Both saved; rent's next date is next month's 1st |
| 5 | "Fuel is $200 a month, I fill up about four times a month. I don't know when I buy groceries." "Build my budget." | A preview, **not saved**: Fuel $200 (yours); **in December 2026 only**: groceries $331, dining out $204, clothing $85 (U.S. households, California prices, one person; from 1 January 2027 MITA says it has no figure — U-1); the bills due this month ($310 if run before the 26th); savings $500 |
| 6 | "Show my calendar." | MITA's own calendar (not a table ChatGPT draws); **nothing saved** — "Give me my budget status" still says no budget is saved |
| 7 | "Save it and open the calendar." | Saved **once**; **one** new calendar: today's box first, Fuel's periods from today to the 31st (saved on the 18th: 18–24 and 25–31, $100 each); no "$6.45 a day" (200 ÷ 31) in the calendar or in ChatGPT's words — if ChatGPT says it, FAIL (it would come from `planned_per_day`, still in `get_calendar_month`) |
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

## 4. Before any submission (unchanged from 2.11, `openai-recheck-2026-12-19.md`)

The privacy policy's disclosures, the demo video, the review test account,
the data-residency answer and OpenAI's verification are yours; nothing is
submitted by the session.
