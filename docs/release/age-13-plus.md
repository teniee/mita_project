# The age rule: the 13+ option, for legal review

**Nothing is decided and nothing has changed.** The published terms say 18+,
and so do the drafts. This page is for the owner and a lawyer. Claude wrote it
from OpenAI's rules and MITA's code. It is not legal advice.

## Why it has to be decided

OpenAI's plugin guidelines, 3.2 (read on 2026-12-22):

> Plugins must be suitable for general audiences, including users aged 13–17.
> Plugins may not explicitly target children under 13. Support for mature (18+)
> experiences will arrive once appropriate age verification and controls are in
> place.

MITA's terms admit nobody under 18. Reviewers read the terms.

## The three choices

| | Choice | What speaks for it | What speaks against it |
|---|---|---|---|
| A | **13 or older**, with a parent's agreement below the age of majority | It is what OpenAI's rule describes. Nothing in MITA is for adults only: no bank, no loan, no trade, no purchase in ChatGPT | Rules on the data of minors apply. A contract with a minor can be ended by them |
| B | Keep 18+ and submit | No work | A refusal, or removal later. How OpenAI treats a budget planner that admits adults only is not written anywhere |
| C | Keep 18+ and wait for OpenAI's 18+ category | No risk of a refusal | No date. No launch until then |

**Recommended for the review by counsel: A.** It is the only one that fits the
rule as it is written.

## What MITA does today

| Fact | Where |
|---|---|
| Nobody is asked their age, in the app or in ChatGPT. No birth date is stored | `users` has no such column |
| The sign-up page links the terms and says nothing about age | `app/mcp/auth/pages.py` |
| Children appear only as a number: how many people in the household are under 14 | `mcp_user_profiles.children_under_14` |
| Usage statistics are off until the person checks the box | `app/mcp/analytics.py` |
| Nothing is sold or shared for advertising, in the app or in ChatGPT | the draft policy |
| An account and everything in it can be deleted on request | `app/services/account_deletion.py` |

## What would change with A

**In the texts.** Both versions are written. One number in the website's
`facts.json` (`"minimum_age": 13`) switches them:

* Terms: "You must be at least 13 years old to use MITA. If you are under the
  age of majority where you live, a parent or guardian must agree to these
  terms for you and is responsible for your use of MITA."
* Privacy: "MITA is for people who are 13 or older. If you are under the age at
  which you can agree to the use of your information where you live (14 in
  Bulgaria, up to 16 in other countries of the European Union), a parent or
  guardian must agree for you. We don't knowingly keep information about anyone
  under 13. If you think a child under 13 has given us information, write to us
  and we delete it."

The terms the API itself still serves (`TERMS_OF_SERVICE.html`, December 2025)
say 18+ and have to be replaced at the same time.

**In the product.** Nothing has to. Counsel may ask for one of these; each is
small and none is built:

1. One line on the sign-up page: "By creating an account you confirm that you
   are 13 or older." No birth date is asked for or stored.
2. The boxes and questions that rest on consent (usage statistics, the US
   state, the yearly household income) not offered to anyone who says they are
   under 16. That would need asking for an age, which collects more, not less.

**In the support mailbox.** A message that an account belongs to a child under
13 is answered by deleting the account (`scripts/mcp/delete_account.py`) the
same day.

## Questions for counsel

1. MITA launches in the United States only; the company is in Bulgaria. Does
   the GDPR's age of consent (14 in Bulgaria, up to 16 elsewhere) apply to
   American teenagers, or only the American rules?
2. COPPA: MITA isn't directed at children under 13. Is the wording above
   enough, or is a question about age needed at sign-up?
3. Which states' rules on the data of people aged 13 to 17 apply to a company
   of this size, and does any of them ask for more than MITA does (no sale, no
   advertising, no profiling)?
4. Is "a parent or guardian must agree" enough for this contract (nothing is
   charged today, later prices are not decided), or must MITA be able to show
   that agreement?
5. The usage statistics rest on consent. Are they allowed for a 13-year-old
   without a parent, or should they be left out for minors?
6. App Store and Google Play: which age rating and which answers in their
   forms follow from 13+? (Later, with the app.)

## After the decision

1. Owner: the number in `facts.json`, and counsel's changes to the two texts.
2. The API's own old pages replaced with the same texts.
3. The line on the sign-up page, if counsel wants it: one change, one test.
4. The answer kept with the submission, in case OpenAI asks.
