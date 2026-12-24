# The age rule: from 13, for legal review

**Decided by the owner on 2026-12-24:** people can use MITA from 13, or from the
higher minimum age of their country. Under 18 they need the permission of a
parent or legal guardian. The website's drafts say so. No lawyer has looked at
it yet, nothing is published, and the server is unchanged.

This page is for the owner and a lawyer. Claude wrote it from OpenAI's rules,
the laws linked below and MITA's code. It is not legal advice.

## Why it had to be decided

OpenAI's plugin guidelines, 3.2 (read on 2026-12-22):

> Plugins must be suitable for general audiences, including users aged 13–17.
> Plugins may not explicitly target children under 13. Support for mature (18+)
> experiences will arrive once appropriate age verification and controls are in
> place.

MITA's old terms admit nobody under 18. Reviewers read the terms.

The rule follows [OpenAI's own terms](https://openai.com/policies/terms-of-use/):
at least 13 or the country's minimum age, and under 18 with a parent's or legal
guardian's permission. Whoever uses MITA in ChatGPT has agreed to that already.

## The three choices there were: A was taken

| | Choice | What speaks for it | What speaks against it |
|---|---|---|---|
| A | **13 or older**, with a parent's agreement below the age of majority | It is what OpenAI's rule describes. Nothing in MITA is for adults only: no bank, no loan, no trade, no purchase in ChatGPT | Rules on the data of minors apply. A contract with a minor can be ended by them |
| B | Keep 18+ and submit | No work | A refusal, or removal later. How OpenAI treats a budget planner that admits adults only is not written anywhere |
| C | Keep 18+ and wait for OpenAI's 18+ category | No risk of a refusal | No date. No launch until then |

## What MITA does today

| Fact | Where |
|---|---|
| Nobody is asked their age, in the app or in ChatGPT. No birth date is stored | `users` has no such column |
| **The page where people create an account neither shows nor links the terms or the privacy policy, and says nothing about age.** Its only links are sign in, create an account, help and support | `app/mcp/auth/pages.py`, `_auth_card` |
| Children appear only as a number: how many people in the household are under 14 | `mcp_user_profiles.children_under_14` |
| Usage statistics are off until the person checks the box, also for somebody of 13 | `app/mcp/analytics.py` |
| Nothing is sold or shared for advertising, in the app or in ChatGPT | the draft policy |
| An account and everything in it can be deleted on request | `app/services/account_deletion.py` |

(Until 2026-12-24 this page said that the sign-up page links the terms. It never
did. The video's script said the same and is corrected too.)

## What follows from it

**In the texts.** Written, on the website's branch, for counsel:

* Terms: "You must be at least 13 to use MITA. If your country requires a higher
  minimum age, that age applies. If you're under 18, ask your parent or legal
  guardian to read these terms with you and get their permission before using
  MITA."
* Privacy says the same, asks for no more information because of it, and tells
  parents where to write. No page claims that MITA checks an age or a
  permission.

The old terms and policy the app's server serves say 18+. That server is
switched off for the launch. They are replaced before it is switched on again.

**In the product: the sign-up page.** The terms say "By creating a MITA account,
you agree to them", and the page where people do that does not show them. A US
court of appeals decided on 27 February 2025 that a customer was not bound by
terms the sign-up pages did name, because they showed them too weakly (Chabolla
v. ClassPass, 9th Circuit:
[summary](https://www.fenwick.com/insights/publications/thats-a-wrap-ninth-circuit-signals-tougher-standards-for-enforceability-of-online-agreements)).
A change is prepared on a branch of its own, `feat/sign-up-terms`, with its
reasons and pictures: a box to check for the terms and the age, the privacy
policy beside it, no date of birth. The owner said a preliminary yes on
2026-12-24. **It is not published.** It needs counsel's yes, and the website
first, because its links have to lead somewhere.

**Usage statistics.** They rest on consent, and a teenager's own consent is not
valid everywhere: from 16 by [Article 8 of the GDPR](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32016R0679),
from 14 in Bulgaria ([Personal Data Protection Act, Art. 25c](https://lex.bg/laws/ldoc/2135426048)),
nowhere below 13. The same change adds "If you're under 16, leave this off." to
that box.

**In the support mailbox.** A message that an account belongs to a child under
13 is answered by deleting the account (`scripts/mcp/delete_account.py`) the
same day.

## Questions for counsel

1. MITA launches in the United States only; the company is in Bulgaria. Does
   the GDPR's age of consent (14 in Bulgaria, up to 16 elsewhere) apply to
   American teenagers, or only the American rules?
2. COPPA protects children under 13. It binds services made for children, and
   those that know they collect something from a child
   ([16 CFR 312.3](https://www.law.cornell.edu/cfr/text/16/312.3)). MITA is not
   made for children and knows nobody's age. Is the wording above enough, or is a
   question about age needed at sign-up?
3. Which states' rules on the data of people aged 13 to 17 apply to a company
   of this size, and does any of them ask for more than MITA does (no sale, no
   advertising, no profiling)?
4. Is a parent's permission enough for this contract (nothing is charged today,
   later prices are not decided), and must MITA be able to show it? In Bulgaria
   the parents act for a person under 14, and a person between 14 and 18 needs
   their agreement except for small everyday dealings
   ([Persons and Family Act, Art. 3 and 4](https://lex.bg/laws/ldoc/2121624577)).
5. The usage statistics rest on consent. Are they allowed for a 13-year-old
   without a parent, or should they be left out for minors?
6. California's Digital Age Assurance Act (AB 1043, from 1 January 2027) asks
   app stores and developers to use an age signal. As passed in 2025 it leaves
   out add-ons that run only inside another application
   ([text](https://docs.reclaimthenet.org/california-ab-1043-digital-age-assurance-act-2025.pdf)).
   It was amended in 2026, and that text was not read here. Does it, or a law of
   another state, ask anything of a plugin in ChatGPT?
7. App Store and Google Play: which age rating and which answers in their
   forms follow from 13+? (Later, with the app.)

## What is left

1. Counsel: the two texts, the questions above, and the wording of the sign-up
   page.
2. The owner's yes to the change of the sign-up page is preliminary (2026-12-24):
   it holds when counsel agrees.
3. Then, in this order: the website is published, the change goes to staging and
   production with the two addresses, and only then MITA is submitted.
4. The answer to "why 13" kept with the submission, in case OpenAI asks.
