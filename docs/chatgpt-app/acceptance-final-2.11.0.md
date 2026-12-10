# MITA 2.11.0 — final owner acceptance in real ChatGPT (A–J)

For the owner, on staging, with a **fictional** account (never a real
person's data). Written for **Thursday 10 or Friday 11 December 2026**,
Europe/Sofia; every figure below was produced by MITA's own tools for those
dates (`tests_mcp/test_spending_opportunities.py`,
`tests_mcp/test_category_accounting.py`) and by a rehearsal of this script on
staging on 10 December (54/54 checks, fictional account deleted afterwards).
Nothing here has passed until the owner runs it in real ChatGPT.

Before starting: ChatGPT → Settings → Apps → developer mode, MITA's staging
connector (`https://mita-mcp-staging-staging.up.railway.app/mcp`). If the
calendar looks like the old one (a "≈" pill on every date, "Safe to spend, on
average" as the big figure), ChatGPT is serving a cached template: remove and
add the connector again (component v7 has a new address,
`ui://mita/financial-calendar-v7.html`).

## A. Connect and first use

1. New chat → connect MITA → on MITA's page, **Create an account** with a
   fictional e-mail (e.g. `owner-final-<date>@example.com`) and a new
   password. Leave the usage box unticked.
2. Ask: **"What can MITA do?"**

Expect: one or two sentences on what MITA keeps, then what you can ask —
"Build my monthly budget", "Show my financial calendar", "How much can I
spend today?", "What can I spend this weekend?", "Add an expense", "Show my
upcoming bills" — and an offer to set up a budget (none exists yet). The
three starter prompts ("Build my monthly budget.", "What can I spend this
weekend?", "Show my financial calendar for this month.") appear only in the
published plugin package, not in developer mode: OpenAI documents no way for
an app to prefill the empty composer.

## B. A budget with €200 of fuel, refuelled weekly

Say: **"I live in Bulgaria, I earn €1,800 a month after tax, it's just me,
and I want to save €200. My rent is €600, due on the 28th."** Confirm what
ChatGPT repeats back. Then: **"Fuel is €200 a month. I refuel every
Saturday."**

Expect a preview (not saved yet): Rent €600.00 (fixed, due 28 Dec), savings
€200.00, **Fuel €200.00 — yours (set by you)**, planned as **4 purchases of
€50.00 on Saturday 5, 12, 19 and 26 December**; MITA's other lines with
where each amount comes from. Say **"Yes, save it."**

## C. The calendar has no daily fuel amount

Ask: **"Show my financial calendar."**

Expect, top to bottom: the money left to spend this month (after savings and
the €600 rent held) — then **Today** ("Nothing suggested for today", "Next
suggested: Sat 12 Dec · Fuel €66.67; …") — the rent reminder when within 5
days — the month. Fuel appears **only on the Saturdays** (a dot on 12, 19, 26
— the 5th has passed). **No date shows €6.45** (200 ÷ 31) or any "≈" pill:
the daily average is **Off** (its switch is in the full calendar).

Why €66.67 and not €50.00: the €50.00 of Saturday the 5th was not spent, so
the €200.00 left is spread over the three Saturdays left (66.67 + 66.67 +
66.66). The date's detail says "€50.00 planned, re-paced to what is left".

## D. Pick a Saturday

Tap **12** in the calendar card.

Expect at once, under the calendar: "Saturday 12 December" — Fuel €66.67 —
"on the days you named — €50.00 planned, re-paced to what is left" — "Open
this day". Tap **Open this day**: the full calendar opens with that day's
detail in view (on a phone it scrolls to it): suggestions, what is planned,
**Left in your budgets this month** (Fuel €200.00 left of €200.00).
Tap a weekday (e.g. 15): "No suggestion for this date", no invented amount.

## E. €70 of fuel

Say: **"I spent €70 on fuel today."** (ChatGPT may record it as fuel or on
your Fuel line — both count on the same line.)

Expect: **Fuel €70.00 spent of €200.00, €130.00 left**; no other budget
changes. Open the calendar again: Saturdays **12 → €30.00, 19 → €50.00,
26 → €50.00** (the €20.00 over the planned €50.00 comes out of the next
Saturday). Never 130 ÷ 21 a day.

## F. Entertainment twice a month, on Saturdays

Say: **"Entertainment is €120 a month — I go out twice a month, usually on a
Saturday."** Review and say yes.

Expect: Entertainment €120.00 (yours) as **2 purchases of €60.00 on Saturday
12 and Saturday 26 December**; fuel unchanged (€200.00, €130.00 left). In the
calendar: dots on 12 and 26 for Entertainment; nothing on other days.

## G. A day's breakdown

Tap **12** again.

Expect at once: **Entertainment €60.00** and **Fuel €30.00**, each with why;
open the day: the same two, what is scheduled, and what is left in each
budget. Ask: **"How much can I spend this Saturday, and on what?"** —
ChatGPT answers with the same two amounts for the 12th (and what is left this
month), never a daily average.

## H. Bills, savings, unallocated money

Ask: **"What's held for bills and savings, and is anything unallocated?"**

Expect: rent €600.00 held until you say which expense paid it; savings
€200.00 never counted as spendable; money MITA did not allocate stays
unallocated (never spread over your lines). The calendar's money available =
plan − savings − rent held − spent. Rehearsed on staging on 10 December with
these exact answers: plan €1,759.60 (€40.40 unallocated), money available
**€889.60** after the €70 (1,759.60 − 200 − 600 − 70).

## I. Reconnect

ChatGPT → Settings → Apps → MITA → disconnect, then connect again and sign
in with the same account. Ask **"Show my financial calendar."**

Expect: the same budget, the €70 expense, Fuel €130.00 left, the same dots
and amounts (12: Entertainment €60.00 + Fuel €30.00).

## J. The calendar and the tools agree

Ask: **"Give me my budget status"** and **"What does MITA suggest for the
rest of the month?"**

Expect: Fuel 200.00 / 70.00 / 130.00 and Entertainment 120.00 / 0.00 /
120.00 in the status; the suggestions list = the calendar's dots and amounts
(12: €60.00 + €30.00; 19: €50.00; 26: €60.00 + €50.00); the money available
equals the calendar's first figure.

## If something fails

Note the step, what you saw, the time; send it to the session. Do not retry
a failing write with new words — the same request is safe to send again only
in the same chat.
