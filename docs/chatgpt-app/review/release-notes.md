# Release notes — MITA Finance plugin

## Submitted text (`plugin.template.json` → `publication.release_notes`)

Plugin package **2.15.1** is the first public submission: no earlier version
was ever submitted to OpenAI. OpenAI asks for notes that "summarize the package
version being submitted". Shortened on 2026-12-22 from 692 words to a summary:
every claim below was already in the longer text and is something the 2.15.1
build serves (`docs/chatgpt-app/release-2.13/evidence-matrix.md`,
`docs/chatgpt-app/release-2.12/evidence-matrix.md`). Publication country: the
United States only (`publication.countries`). The text below is the package's,
word for word (tested).

> 2.15.1 | First public release of MITA Finance in ChatGPT, for the United States, in English.
>
> Features
> • Sign in to your MITA account, or create one, on MITA's own page.
> • Record expenses in plain language, one or several at once, or from a receipt photo that ChatGPT reads (MITA never receives the image). Correct or delete them.
> • Build a monthly budget from your own income, bills, savings target and spending habits. The amounts you set stay exact, and a budget is saved only after you review it.
> • Ask "How much can I spend today?" Money for savings and for bills not paid yet is held out of the answer.
> • Open your month as an interactive calendar in the chat and save it as an image.
> • Keep recurring expenses and savings goals, compare months and see up to twelve months of history.
>
> How estimates work
> • If you name your state, MITA's own suggestions for everyday spending such as groceries are estimates from public U.S. statistics for 2025. Your own amounts always come first. MITA forgets your state or your household income whenever you ask.
> • Usage statistics stay off unless you turn them on.
> • MITA makes no payments, transfers or trades and is not connected to a bank.

## History (internal)

**2.15.1**

New budgets on deployments with `MITA_EVIDENCE_FIRST=1` use stated amounts, recorded spending and applicable public statistics. Unassigned income stays outside the spending average.


**2.14.0 — one amount per budget, and a calendar that starts with it** (draft PR #294,
no migration,
`docs/chatgpt-app/release-2.14/`)

* Every budget has one amount, what can still be spent on it, and the budgets
  add up to what is left in the month, to the cent. Why they have less than
  their own amounts is said once, in one sentence.
* The calendar's average a day is what is left ÷ the days left, today included.
  Three budgets of $10.00 over three days are $10.00 a day, not $9.99. The
  forecast's figure for the days after today keeps its own name and meaning.
* The calendar (component v10) opens with what is left, what MITA suggests and
  what is coming; the dates follow. The amounts are explained when tapped.
* A purchase keeps the date it was planned for, whenever it was paid.
* A planned purchase is never suggested above what it was planned at.
* An expense that counts on a budget of another name says so, and how to take
  the two apart. A purchase on one day ahead is asked for its price and is
  never called monthly.
* No saved budget changes, and no money moves: these are the same plans, read
  and shown better.

**2.13.2 — nothing the user described leaves the budget without a word**
(local branch `fix/stated-spending-never-lost`; no migration;
`docs/chatgpt-app/release-2.13.2/`)

* Coffee and flights are budgeted like every other line. "A $5 coffee every
  working day" was accepted and then missing from the budget: $115.00 in
  December 2026.
* What still needs an answer is asked: a line MITA has no figure of its own for
  and no price, an own line without a monthly amount, a line the saved plan
  does not hold (`described_not_budgeted` and the notes of the save, of
  `save_spending_patterns` and of `get_setup_status`).
* A coffee or a flight can be recorded on MITA's Coffee or Flights line
  (`budget_line`); no category stands for these two.
* An expense with no budget line is said to be that. It was called a month
  "laid out before MITA asked how you spend", in the chat and in the calendar.
  Months that really are old keep that sentence, for their own lines.
* No saved budget changes until the user saves it again.

**2.13.1 — the US state can be forgotten alone** (branch
`feat/chatgpt-release-2.12`, PR #289; no migration;
`docs/chatgpt-app/release-2.13.1/`)

* "Forget which state I live in" removes the state and nothing else
  (`update_financial_profile(forget_us_state)`). MITA's suggestions then use
  no state's prices and no income position, as for a household that never
  named one. Asking twice changes nothing; a new state and its deletion in one
  call are refused.
* "I'd rather not say where I live" now also forgets the state and the
  household's yearly income. Until 2.13.0 it kept both and they came back
  when the country was confirmed again.

**2.13.0 — the calendar's new layout; a preview that explains only what
changed** (branch `feat/chatgpt-release-2.12`, PR #289; no migration;
`docs/chatgpt-app/release-2.13/`)

* Calendar component v9: the month, one figure, one strip, the whole month's
  grid with a mark for what each date holds, then two suggestions with "View
  all" or the day of the date that was picked. The month ends 462 px down the
  card on a 390 px phone (2.12: 1,416 px). Nothing is cut from 320 to
  1280 px. In the open calendar each purchase is listed once. MITA's logo is
  in the saved image and the plugin icons, not in the card.
* The preview names a change of schedule line by line (`schedule_changes`)
  and mentions a bill only when that bill's dates moved. Before, any preview
  with equal money and another layout blamed the bills.
* A schedule begun mid-month asks about its earlier dates once.
* The user's own line speaks for the MITA lines it replaces on every surface;
  the later choice wins (`spending_patterns.line_patterns`).
* A new month's preview lists the user's own lines it continues
  (`carried_over`), with one question about the unclear ones;
  `only_this_month` keeps a one-time cost in its month.

**2.12.0 — US launch, en-US; spending periods; saved-payment review**
(branch `feat/chatgpt-release-2.12`, PR #289; staging since 2026-12-21)

* "How much can I spend today?" has one answer (`get_spending_now`): what is
  left in today's periods and the date it has to last until, bills and
  savings held first; without a saved plan only what was spent, never a
  false deficit.
* MITA proposes periods for a budget with no named days (a week each for
  groceries or fuel, one per paycheck when paid twice a month), starting the
  day a mid-month plan was first saved; the user keeps, changes, rejects or
  resets them, or keeps only a monthly limit (`set_spending_windows`,
  migration 0047). Never a budget divided by the days of the month.
* A saved payment is asked about before any budget; "not mine", "stopped
  from", "changed from" and corrections are previewed, applied once, undone,
  and never counted as paid; the saved plan's reserve stays until a corrected
  plan is saved (`review_recurring_expense`, `apply_recurring_expense_review`).
* United States: state income fifth from Census ACS 2025 by stated gross
  household income; estimates for groceries, clothing and — by BLS's own
  income group, from its lower limits $32,623 / $60,056 / $99,007 /
  $160,635 — dining out, from BLS CE 2025 × the state's BEA price level ×
  household size; fuel (GASFUEL, BLS's 2025 workbook, Table 1101) only on a
  fuel line the user confirmed. 2025 dollars: current in 2026, provisional
  in 2027 (said in the preview), refused from 2028
  (`docs/chatgpt-app/release-2.12/us-economics.md`).
* Setup: each topic is judged on its own (one saved bill no longer finishes
  the setup); setup, preview, save and reconnect follow one rule — while a
  required topic is unknown the plan is preliminary and is saved only if the
  user chooses it (`preliminary_confirmed`); a savings target at or above the
  income is explained and asked about, never set to zero.
* No average a day by default: `get_calendar_month`, the preview and
  `get_spending_now` give averages only on request (`include_averages`);
  the calendar's switch is off by default. The chat, the calendar and
  "How much can I spend today?" say the same sentences about today
  ("MITA suggests $50.00 for Fuel through Dec 7. Your monthly Fuel limit
  is $200.00."), and a budget in periods is never also "no date yet".
* A plan begun mid-month asks once about purchase dates that already passed
  (held, never moved onto the dates ahead); recording them, or saving the
  days still ahead, answers it.
* Calendar component v8 draws periods apart from amounts; earlier component
  addresses (v7, v5) serve the current component; `/health` names the
  build.
* Independent review of `70f4085b` (2026-12-21,
  `docs/chatgpt-app/release-2.12/review-2026-12-21.md`): a savings target is
  never lowered to fit (`PlanDoesNotFit`, app-wide engine); a cap on today's
  suggestions keeps each purchase's weight (never raises a date); the user's
  periods and "limit only" win over a habit in their records; every two
  weeks counts from the next date the user gave; a number of purchases no
  month can hold is asked about, never fitted; accepted periods that MITA
  proposes differently now (new paydays) are asked about again; the gross
  household income can be forgotten alone (P-1).

**2.11.0 — the daily average as its own layer; saved bills stay reminders**
(staging since 2026-11-16; Gate 1 fixes 2026-11-17)

* The calendar draws, apart from each date's amount, the average left per
  day in flexible budgets: an arithmetic average, never a recommendation,
  with a "Daily average" switch. Every cent is shown on phones.
* A bill saved in ChatGPT is never recorded as spent by MITA's scheduled
  processor. A monthly bill keeps the day asked for ("the 31st" is 30
  November and 31 December). Migration 0045,
  `docs/chatgpt-app/scheduled-obligations-safety.md`.

**2.4.0–2.10.0 (staging only):** the user's own budget lines (2.4.0); bills on
their due dates (2.5.0); the calendar redesign (2.6.0); the behavioral budget:
linked payments, planned purchases on real dates, flexible envelopes (2.7.0);
personalized onboarding and regional reference data (2.8.0, 2.9.0); a budget
is not a schedule (2.10.0).

**2.3.0 — bills come first, the final connect page** (not yet deployed)

* The safe amount a day holds back the month's bills not yet recorded as paid
  (saved regular payments that fall in the month, stated rent, mortgage and
  utilities), as it already held back money set aside (R3,
  `docs/chatgpt-app/r3-bills-reserve.md`). The same rule applies in the MITA
  app's forecast.
* MITA's final connect page in ChatGPT (v5.2).
* `get_profile` returns OpenAI's standard profile (id, name, masked e-mail);
  sending feedback asks for the user's approval first.

**2.1.0 — your month on a calendar, in the chat**

* "Show my financial calendar for November": an interactive calendar of the
  user's own month opens in the conversation — each date's plan and recorded
  spending, days over the everyday plan, saved bills on their dates, money set
  aside for savings, and a summary with the safe amount a day.
* Pick a date to see its expenses and categories, filter by category, move
  between months, open it fullscreen, and save the month as an image.
* Read-only: the calendar changes nothing; every figure comes from MITA's
  records and calculations.
* MITA's sign-in page shows how the calendar works with a fictional example.
* The calendar is one of the three starter prompts ("Show my financial calendar
  for this month.").
* Usage statistics are off until you tick the box on the sign-in page.

**2.0.0 — free v1: MITA keeps your records across conversations**

* New users can create a MITA account on MITA's sign-in page while
  connecting; existing users sign in as before.
* Record expenses one at a time or several at once (also from a receipt
  photo that ChatGPT reads — MITA never receives the image), and correct or
  delete them.
* Save income, currency, timezone, household size and savings target; MITA
  asks only for what it does not know.
* Preview a monthly budget built by MITA's deterministic rules and save
  exactly the reviewed plan.
* Save recurring obligations and savings goals.
* Six months of spending history, trends and a factual overview.
* Send feedback to the MITA team; optional, consented usage statistics that
  the user can switch off (which deletes them).
* Still no payment, transfer, trading or bank capability; no commerce.

**1.0.0** — eight read-only tools over the connected MITA account.

Known limitations: accounts created with Google sign-in cannot connect yet
(no MITA password); push alerts are not sent for expenses recorded in
ChatGPT; a second dated savings goal cannot reserve daily amounts in the plan
(the goal is saved and the result says so); plan and expense categories use
different names (both shown as stored); amounts recorded in another currency
are summed at face value and flagged, never converted.
