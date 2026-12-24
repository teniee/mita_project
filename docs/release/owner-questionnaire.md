# Questions for the owner

One list, everything the release still needs to know. **Answer by number, in
one message to Claude. "All ok" is a possible answer** wherever there is a
proposal. Not here: this repository is public. And never a password or a key,
in either place.

**Answered on 2026-12-23: 2, 4, 17 and the price in 10. On 2026-12-24: 1, 6, the
first half of 16, and the waitlist in 10: there is none any more.** Open: 3, 5,
7 to 9, the rest of 10, 11 to 15, 18, 19, and the check in the real ChatGPT.

What the website still needs is a shorter list of its own, 11 points:
`review/open-questions.md` on its branch. 3 and 7 to 9 here are among them.
**What is only about the app's own server waits, because the app is paused:** 11
to 14 and 18, if the answer to 19 is yes.

## Company, mail, website

| # | Question | Proposal |
|---|---|---|
| 1 | The postal address of YAKOVLEV LTD for the privacy policy, the terms and the footer | **Answered:** it is in the website's drafts, without a postal code. Registers and papers name two different ones: which is right? |
| 2 | Do `support@mitafinance.com` and `privacy@mitafinance.com` exist? Send one mail to each from outside and answer it. Which company provides the mailboxes (the policy names it)? | **Answered:** they are at IONOS, and `support@`, `privacy@` and `info@mitafinance.com` were checked by the owner |
| 3 | What do we promise people who write? | An answer within **3 business days**, an account deleted within **7 days**. Who forgot the password writes from the registered address and gets a new one |
| 4 | Where does today's website run, and who can upload there? Its source is not in the repository: the live page differs from the branch. Can that hosting do HTTPS for `mitafinance.com` and `www`? | **Answered:** the new site goes to Cloudflare Pages, the domain's DNS is in Cloudflare already, no separate repository. Done since: the pages fit it ([the checklist](production-runbook.md), step 25), and the policy names Cloudflare too, because it sees the visitors' IP addresses |
| 5 | `mita.finance` belongs to nobody, and old texts of the app still name it. Buy it, or remove it from the app? | Buy it, so that nobody else can receive mail meant for MITA |

## For the lawyer

| # | Question | Proposal |
|---|---|---|
| 6 | The minimum age | **Answered:** from 13, or the higher minimum age of a country; under 18 with a parent's or guardian's permission. The lawyer has not seen it: [the reasons and the questions](age-13-plus.md) |
| 7 | The law that applies, and the limit of our liability | Bulgarian law, and consumers keep the protection of their own. What the person paid in the 12 months before, or $100 if that is more |
| 8 | How long everything is kept | Service logs up to 7 days, backups up to 30, mails up to 12 months after the last one (a proposal until somebody deletes them): written in the website's drafts on 2026-12-24. The rest: the column "Proposed" in [data-retention.md](data-retention.md) |
| 9 | Information of people in the EU goes to servers in the US. Which agreements on data processing are signed: with Railway, IONOS (mail) and Cloudflare (website)? (Before the app launches also Google and OpenAI) | Sign them. The policy then names their standard contractual clauses |
| 10 | Can we keep these promises? 30 days' notice before an important change or the end of MITA. A copy of one's data within a month. No action against people who report a security problem in good faith. (**Answered:** what MITA will cost is not decided, so nothing promises that it is free. The waitlist is gone, and its promises with it) | Yes to all |

## Production (look them up, change nothing yet)

| # | Question | Proposal |
|---|---|---|
| 11 | Railway, project Mita Finance: which plan? Which backup schedule has the database? Does `mita-production` have a volume, and at which path? | Backups daily and weekly, not monthly |
| 12 | Which of these were replaced since 21 October 2026? Names only: `SECRET_KEY`, `JWT_SECRET`, the database's password, Redis, OpenAI, Firebase | Replace all of them **now**: [the checklist](credential-rotation-checklist.md), part A |
| 13 | The old Supabase project, the two old Upstash databases, Render and the old Railway project: is there anything in them that exists nowhere else? | Delete them, after a look inside |
| 14 | The release in two steps, a day apart? | Yes. Then every step but the first can be undone without losing a row: [why](production-runbook.md) |
| 15 | The address of the ChatGPT service | `mcp.mitafinance.com` |

## ChatGPT and OpenAI

| # | Question | Proposal |
|---|---|---|
| 16 | May Claude put the final build on staging (no database step), and will you then play [the check in the real ChatGPT](../chatgpt-app/release-2.13.1/owner-steps.md), on the web and on the iPhone? | **First half done:** 2.13.2 is on staging since 2026-12-24 06:36 UTC. **The check is yours**, after a Refresh |
| 17 | On platform.openai.com: is the organisation verified as YAKOVLEV LTD, and does its project keep data globally (not in the EU)? | **Answered:** verified, and the project is global. One look is left: is the verified name YAKOVLEV LTD? The listing, the policy and the terms must name the same publisher |

## New since the app is paused

| # | Question | Proposal |
|---|---|---|
| 19 | Does MITA in ChatGPT get a production of its own: a new Railway project with a new database and new secrets, built the way staging is? Today's checklist updates the app's old production first: two merges into `main`, eleven migrations on its data, and every key replaced that was once public | **Yes.** Staging has shown for weeks that the ChatGPT service needs nothing of the app's server. The old production is not touched and can stay switched off. The price: accounts of the old app are not in the new database, and the day the app comes back the two have to be joined. Claude writes the new checklist after your yes |

## Later, before the app itself launches

| # | Question | Proposal |
|---|---|---|
| 18 | Does the app use Sentry? Who runs its cache (Railway's Redis or Upstash)? Which service sends its mails? | – |

## Where each answer goes

1–3 and 6–10: the website's `facts.json` and the drafts of the pages (its
branch); `python3 build.py --release` refuses while one is missing. 1, 2, 4 and 6
are entered there. 4, 11–15, 19:
[the checklist for production](production-runbook.md). 16, 17:
[the submission](openai-submission.md).
