# MITA Support — page draft for `https://{DOMAIN}/support`

Publishable once `{SUPPORT_EMAIL}` works (Step 2), the response time is
filled in, and a password-reset e-mail has been seen to arrive from
production: `mita-production` sets `SMTP_HOST/PORT/USERNAME/FROM` but not
`SMTP_PASSWORD`, which `app/core/config.py` reads (default empty) **[CONFIRM]**.
Every statement is backed by the code cited in the HTML comments; remove the
comments when publishing.

---

## MITA Support

**Contact:** {SUPPORT_EMAIL} — we reply within {RESPONSE_TIME} **[CONFIRM]**.
YAKOVLEV LTD (company no. 207808591), {POSTAL_ADDRESS}.

### Signing in

* Forgot your password? Tap **Forgot Password?** on the MITA sign-in screen.
  <!-- mobile_app: /forgot-password route, l10n "Forgot Password?"; API POST /forgot-password, /reset-password -->
  Changing your password signs you out of ChatGPT too.
* After 5 wrong passwords, sign-in pauses for 30 minutes. This applies to the
  app and to the ChatGPT connection page alike.
  <!-- app/services/credential_verification.py, app/api/auth/login.py: 5 failures → 30 min -->

### Deleting your account

<!-- Publish this text while the MITA app is not in the stores. After the app
     is released, put this sentence first: "In the MITA app: **Settings →
     Delete Account**." -->
Write to {SUPPORT_EMAIL} from the address you registered with and ask us to
delete your account. We delete it within {DELETION_TIME} **[CONFIRM]** and
write back when it is done.

This erases your profile, expenses, budgets, regular payments, savings goals,
feedback, the usage statistics linked to you and the connection to ChatGPT. It
cannot be undone.

Disconnecting MITA in ChatGPT does not delete your account. It only stops
ChatGPT from reading it.
<!-- app/services/account_deletion.py; app/tests/test_account_deletion.py; tests_mcp/test_account_deletion.py -->

### MITA in ChatGPT

**What it does.** ChatGPT works with your own MITA account: it can record and
correct expenses (also from a receipt photo you attach — ChatGPT reads it,
MITA never receives the image), save your income, currency, household size
and savings target, preview a monthly budget and save it after you review it,
add recurring expenses and savings goals, show your budget status, forecast
and spending history, and send feedback to the MITA team. Everything stays in
your MITA account for future conversations and the app.
<!-- app/mcp/tools: 30 tools; writes need the finance:write / feedback:write / profile:write scopes -->

**What it cannot do.** MITA cannot initiate, execute or facilitate payments,
money transfers or trades. MITA is not connected to your bank and does not
hold money. <!-- no bank/payment integration in app/ -->

**Connecting.** In ChatGPT, add **MITA Finance**, then sign in on the MITA page
— or choose **Create an account** — and approve. Accounts created with **Sign
in with Google** have no MITA password and cannot connect yet.
<!-- consent page: sign-in or sign-up; OWNER_ACTIONS O-16 -->

**Usage statistics.** Optional: which MITA features you use, never your
conversations or amounts. Say "stop sharing my usage statistics" in ChatGPT
to turn it off and delete what was linked to you.

**Disconnecting.** In ChatGPT: **Settings → Plugins** → **MITA
Finance** → Disconnect. Changing your MITA password also ends ChatGPT's
access immediately. <!-- credential_fingerprint + token_version checked on every call/refresh -->

**If something looks wrong.** Ask ChatGPT to list the expenses behind a figure;
you can correct or delete any expense there. MITA says so when it has no data
instead of estimating.

### Privacy and terms

[Privacy Policy](https://{DOMAIN}/privacy) · [Terms of Service](https://{DOMAIN}/terms)
· Data requests (access, correction, deletion, export): {PRIVACY_EMAIL}.

---

## For whoever answers a deletion request (not for publication)

ChatGPT can disconnect MITA but cannot delete a MITA account, and the app,
which can, is not released. Until it is:

1. **Is it the owner?** A sender's address can be forged, so the person confirms
   from the registered address with a code: `../../release/support-mail.md` (the
   owner asked for a safe check on 2026-12-24). Never confirm to a stranger that
   an account exists.
2. Where `DATABASE_URL` is the database of the account: from a checkout through a
   tunnel, because the ChatGPT service's image has no scripts.
3. `python scripts/mcp/delete_account.py` asks for the address and shows how
   many rows would go, by table. It deletes nothing.
4. `python scripts/mcp/delete_account.py --delete` asks for the address twice
   and deletes the account and everything about the person, at once or not at
   all.
5. Write back that it is done.

The script never prints an address and does not take one as an argument, so
none stays in the shell's history. ChatGPT loses access at once.
