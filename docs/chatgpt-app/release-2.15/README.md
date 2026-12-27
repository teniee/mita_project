# MITA 2.15.1 for ChatGPT

## 2.15.1 launch settings

Set `MITA_EVIDENCE_FIRST=1` on the MCP service before deploying the approved commit. No schema change from 2.15.0 (0050). For new budgets MITA uses stated amounts, purchases, recorded spending and applicable official statistics. Unsupported costs need a user answer. Unassigned income stays outside the calendar and the monthly spending average. Existing months with unsupported saved categories retain the legacy calculation on re-preview.

Use `tests_mcp/test_evidence_first_budget.py` for the six synthetic households in five situations each and the boundary cases. Run `tests_mcp/test_review_account.py` with the switch enabled for the listing checks. Check the version and tool fingerprint after deployment. A staging service lists 35 tools. Public deployments list the 30 tools used by the submission package and omit the five cash pilot calls.

The pilot controls below apply separately. No public release of balance or income tracking is included.

## MITA 2.15.0 financial model pilot

## Scope and controls

This build is for the isolated MCP staging project. Use fictional financial inputs only. Existing ChatGPT accounts keep the previous behavior by default. Production cannot opt in. No bank connection, transfers, card details, new data providers or mobile client changes are involved.

With `ENVIRONMENT=staging`, synthetic identities of the form `pilot215-<random>@example.test` are eligible for all three features. Each feature setting defaults to `pilot` there. Set one to `off` to suspend that part of the pilot. Tests use an explicit value of `1` in the test environment.

To try the cash tools in an existing ChatGPT connection, the operator can set `MITA_STAGING_MONEY_PROFILE` on the staging MCP service to the single opaque ID returned by that connection's `get_profile`. Keep the value out of source control and logs. The service matches the authenticated profile exactly. Blank values, email addresses, lists and wildcards grant nothing. This exception covers only `MONEY_ON_HAND` and respects its off switch. It leaves forecast and assignment rules unchanged.

After deployment, call `get_money_history` on the same connection to check access without writing a record. Any entries submitted through the cash tools persist on that profile and affect its calculations. Run automated write tests on disposable accounts. To end the exception, remove the variable and redeploy. Verify that access is denied again. Existing records are retained.

| Setting | What changes |
| --- | --- |
| MITA_FORECAST_V2 | The month starts observing routine spending on the local plan start date. Exclude bill payments, scheduled purchases and stated one-offs from the daily pace. Reserve known outstanding orders. With unknown recurrence show a conditional scenario. Hold a verdict for the first three observed days unless there is a known deficit. |
| MITA_MONTH_RULES | Separate duplicate plan suppression (`replaces`) from automatic assignment (`counts`). An empty list requires explicit assignment. Preserve legacy mappings. Display affected totals before a confirmed change with `apply_existing`. |
| MITA_MONEY_ON_HAND | Record voluntary checks and received income separately from planning. Expected pay dates never credit cash. A complete recent balance, an upcoming date and plan coverage are needed for a limit. |

### How to check

1. Run the tests in `tests_mcp/test_forward_spend.py`, `test_financial_pilot.py` and `test_idempotency_concurrency.py`. Check the full MCP and API suites on PostgreSQL. Verify the SHA and all CI checks on the draft PR before deployment.
2. Confirm staging has the previous service, schema 0047 and no unrelated pending changes. Use only its private PostgreSQL connection. Take and restore-test a restricted database backup on the staging volume. Compare counts and digests of the pre-existing financial rows before and after each step without exposing their contents.
3. Apply Alembic 0048, 0049 and 0050 and the financial records grants from `scripts/mcp/mcp_service_role.sql` as one guarded transition. These add nullable columns and empty tables. Only the first opted-in budget save snapshots existing mappings for its own account. Verify a 2.14 read against the expanded schema. Deploy only the tested SHA.
4. Match the deployed fingerprint to this checkout with `scripts/mcp/build_fingerprint.py`. Verify ordinary accounts with `smoke_release_212.py` and a fresh synthetic identity with `smoke_financial_pilot.py --base-url <staging> --expect-commit <full-sha> --suffix <24-random-hex-digits>`. Track only the newly registered test identities for targeted cleanup. Remove them, compare the pre-existing data again, close SSH and revoke any temporary key.
5. For manual acceptance use a fresh synthetic account after Refresh on ChatGPT Web and iPhone. Check that the calendar and a new conversation agree. Report $125 including $35 of savings, a $50 unpaid bill through payday and $180 of remaining budget. Expect $40 available. Paying $20 reduces the bill and cash by $20 each. Try a second balance check with an unexplained difference. The expense list should stay the same. Reconnect and verify history. An ordinary account must decline pilot writes.

### Interpretation

The monthly plan remains visible separately. The cash calculation starts at the last full check, includes later receipts and subtracts later expenses. A same-day entry needs a time or a direct answer about inclusion. Reserve the savings held in that total, remaining bills including those due on payday and stated purchases. Cap spending by the current plan after protecting its orders. A missing month, partial check, unclear currency or unknown event order requires clarification. Request a refresh at seven days. Stop quoting a limit at fourteen. No balance is inferred from planned income. An unexplained difference never creates an expense.

For a paid housing bill and $900 left after reserves, $32 per day for 18 more days leaves $324. A $40 one-off in four days of history should not become an extra $60 across six future days. With $150 left and $20 of recurring spend per day, that distinction changes a projected $30 deficit to $30 left.

### Recovery

The CI recovery candidate is the pinned 0047 recovery checkout with the three new migration files copied into a disposable directory. This exercises the older API with the expanded schema. The original 0047 build cannot start on 0050. No recovery branch is published by this rehearsal. Before a production rollout, package and pin a reviewed recovery build and repeat the exercise on that exact commit.

Stop the affected writes with the corresponding setting first. Keep schema 0050 and the stored events. The 2.15 reader keeps historic monthly rules even with new edits suspended. Never run a legacy writer on accounts with separate rules. If a rollback to 2.14 is necessary, first isolate affected accounts and confirm that no active budget depends on those rules. Do not drop populated tables or restore a backup over newer data to roll back a service. Check readiness, fingerprints and the synthetic scenarios again before reopening.

## Draft data disclosure for review before any real-user rollout

You may tell MITA about your available money, whether the total covers all your spendable accounts, how much savings it includes, payments you received and when you expect your next income. MITA uses those details to calculate what remains until your next payday, show changes since your last check and explain differences. MITA relies on what you report. It does not connect to your bank, verify your balance or move money.

You can also tell MITA which expenses are one-time, which purchases a monthly budget covers and whether a purchase or receipt was already included in a balance check. MITA uses this information to forecast spending and avoid counting an amount twice. You can review your entries, correct or cancel a receipt, replace or cancel a balance check and clear the next income date.

### Submission inventory and review gates

- User-linked financial information includes amounts, dates, optional receipt times, pay/refund/other classification, currency, time zone, savings inclusion, coverage, balance boundaries, recurrence, monthly assignment rules and expected income date with its confirmation source and time.
- The active database keeps current records and cancellations until account deletion. Correcting a receipt updates the row and its version. Cancellation excludes it from calculations. Request fingerprints prevent duplicate credits. The existing account export and deletion paths discover the new user-owned tables. Analytics must contain no financial values, free text, record references or request keys.
- Use only synthetic data while reviewing the privacy notice and directory form. Verify retention and expiry for backups, logs and exports with the operator before making public promises. Check exported fields and account deletion on disposable data. Confirm the final notice, legal review and real-user rollout separately. This draft is not published.
