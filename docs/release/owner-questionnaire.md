# Questions for the owner

One list, everything the release still needs to know. **Answer by number, in
one message to Claude. "All ok" is a possible answer** wherever there is a
proposal. Not here: this repository is public. And never a password or a key,
in either place.

**Answered on 2026-12-23: 2, 4, 17 and the price in 10. On 2026-12-24: 1, 3, 6, the
mails in 8, 15, 19, the first half of 16, most of 9, and the waitlist in 10.**
**Open for the owner: 20 (first), 5, the check in the real ChatGPT, and the exact
name of the publisher at OpenAI.** Open for the lawyer: 7, the rest of 8, 9 and 10,
and the page for a new account.

What the website still needs is a shorter list of its own:
`review/open-questions.md` on its branch.
**What is only about the app's own server waits, because the app is paused:** 11
to 14 and 18. One part of 12 does not wait: values that were once public stay
dangerous where they are still in use.

## Company, mail, website

| # | Question | Proposal |
|---|---|---|
| 1 | The postal address of YAKOVLEV LTD for the privacy policy, the terms and the footer | **Answered:** it is in the website's drafts, without a postal code. Registers and papers name two different ones: which is right? |
| 2 | Do `support@mitafinance.com` and `privacy@mitafinance.com` exist? Send one mail to each from outside and answer it. Which company provides the mailboxes (the policy names it)? | **Answered:** they are at IONOS, and `support@`, `privacy@` and `info@mitafinance.com` were checked by the owner |
| 3 | What do we promise people who write? | **Answered (2026-12-24):** an answer within 3 business days; an account deleted within 7 days after the person has proved that it is theirs; help with a lost password by mail, after a safe check of the owner. How: [support-mail.md](support-mail.md) |
| 4 | Where does today's website run, and who can upload there? Its source is not in the repository: the live page differs from the branch. Can that hosting do HTTPS for `mitafinance.com` and `www`? | **Answered:** the new site goes to Cloudflare Pages, the domain's DNS is in Cloudflare already, no separate repository. Done since: the pages fit it ([the checklist](production-runbook.md), step 25), and the policy names Cloudflare too, because it sees the visitors' IP addresses |
| 5 | `mita.finance` belongs to nobody, and old texts of the app still name it. Buy it, or remove it from the app? | Buy it, so that nobody else can receive mail meant for MITA |

## For the lawyer

| # | Question | Proposal |
|---|---|---|
| 6 | The minimum age | **Answered:** from 13, or the higher minimum age of a country; under 18 with a parent's or guardian's permission. The lawyer has not seen it: [the reasons and the questions](age-13-plus.md) |
| 7 | The law that applies, and the limit of our liability | Bulgarian law, and consumers keep the protection of their own. What the person paid in the 12 months before, or $100 if that is more |
| 8 | How long everything is kept | **Partly answered (2026-12-24):** mails up to 12 months after the last one, deleted by hand once a month ([how](support-mail.md)); service logs up to 7 days and backups up to 30, as long as the plan is Hobby (20). The addresses of the old waitlist: not touched for now, their deletion is agreed separately. The rest: the column "Proposed" in [data-retention.md](data-retention.md) |
| 9 | Information of people in the EU goes to servers in the US. Which agreements on data processing are signed: with Railway, IONOS (mail) and Cloudflare (website)? (Before the app launches also Google and OpenAI) | **Partly answered (2026-12-24):** the agreement with Railway is signed on behalf of YAKOVLEV LTD; the mail contract is with IONOS Cloud Ltd., confirmed by a document. For the lawyer: do the agreements with Cloudflare and IONOS hold as they are, and which sentence stands in the policy? |
| 10 | Can we keep these promises? 30 days' notice before an important change or the end of MITA. A copy of one's data within a month. No action against people who report a security problem in good faith. (**Answered:** what MITA will cost is not decided, so nothing promises that it is free. The waitlist is gone, and its promises with it) | Yes to all |

## Production (look them up, change nothing yet)

| # | Question | Proposal |
|---|---|---|
| 11 | Railway, project Mita Finance: which plan? Which backup schedule has the database? Does `mita-production` have a volume, and at which path? | Backups daily and weekly, not monthly |
| 12 | Which of these were replaced since 21 October 2026? Names only: `SECRET_KEY`, `JWT_SECRET`, the database's password, Redis, OpenAI, Firebase | Replace all of them **now**: [the checklist](credential-rotation-checklist.md), part A |
| 13 | The old Supabase project, the two old Upstash databases, Render and the old Railway project: is there anything in them that exists nowhere else? | Delete them, after a look inside |
| 14 | The release in two steps, a day apart? | Yes. Then every step but the first can be undone without losing a row: [why](production-runbook.md) |
| 15 | The address of the ChatGPT service | **Answered (2026-12-24):** `mcp.mitafinance.com`. No DNS record exists yet |

## ChatGPT and OpenAI

| # | Question | Proposal |
|---|---|---|
| 16 | May Claude put the final build on staging (no database step), and will you then play [the check in the real ChatGPT](../chatgpt-app/release-2.13.1/owner-steps.md), on the web and on the iPhone? | **First half done:** 2.13.2 is on staging since 2026-12-24 06:36 UTC. **The check is yours**, after a Refresh |
| 17 | On platform.openai.com: is the organisation verified as YAKOVLEV LTD, and does its project keep data globally (not in the EU)? | **Answered:** the business is verified, and the project is global. **The exact name of the publisher is still being checked (2026-12-24).** It has to be YAKOVLEV LTD: the listing, the policy and the terms must name the same publisher |

## New since the app is paused

| # | Question | Proposal |
|---|---|---|
| 19 | Does MITA in ChatGPT get a production of its own: a new Railway project with a new database and new secrets, built the way staging is? | **Answered (2026-12-24): yes, as a plan.** Nothing is created yet: [the plan](production-own-project.md). The old production is not touched, and nothing is merged into `main`. The price: accounts of the old app are not in the new database, and the day the app comes back the two have to be joined |
| 20 | **Railway's Hobby or Pro for it?** Hobby has no backups that can be switched on, ends at 5 GB and keeps logs for 7 days. Pro has daily and weekly backups and a way back to any minute, and keeps logs for 30 days. $15 a month more at most, nothing more once the account uses over $20 | **Pro**, from the day before the first real person signs up. Then the policy says 30 days for the logs. If Hobby: a copy job of our own is written first. [The comparison](production-own-project.md), [the cost](hosting-cost.md) |

## Later, before the app itself launches

| # | Question | Proposal |
|---|---|---|
| 18 | Does the app use Sentry? Who runs its cache (Railway's Redis or Upstash)? Which service sends its mails? | – |

## Where each answer goes

1–3 and 6–10: the website's `facts.json` and the drafts of the pages (its
branch); `python3 build.py --release` refuses while one is missing. 1, 2, 4 and 6
are entered there. 15, 19, 20: [the plan](production-own-project.md). 4, 11–14:
[the older checklist](production-runbook.md). 16, 17:
[the submission](openai-submission.md).
