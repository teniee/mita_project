# OpenAI requirements — recheck for MITA 2.12.0 (2026-12-19)

Method: the Markdown twins of OpenAI's current plugin pages were fetched on
2026-12-19 (HTTP 200, generic User-Agent) and read for what 2.12 changes:
four new tools, component v8, US launch in en-US, the review package.
`openai.com/policies` still answers 403 to automation: the Usage Policies
are not re-read here (owner-verified 2026-10-28; effective 2026-11-20).
Earlier matrix: `../openai-compliance-2026-10-27.md` (re-checked 2026-11-17)
and Gate 3 of `../release-2.11.0-checklist.md`.

| Page (developers.openai.com/plugins/…) | Bytes | SHA-256 (first 16) |
|---|---|---|
| plugin-guidelines.md | 19,274 | 4dda02480edbbd3e |
| deploy/app-review.md | 20,875 | 7f91f810009d6ae3 |
| deploy/submission.md | 55,871 | 8c7a6cfec7125c7d |
| deploy/submission-errors.md | 74,664 | 0925faa30e61dabd |
| build/chatgpt-ui.md | 69,588 | 4c3b3dcd067bce8b |
| build/auth.md | 68,085 | a74d5b4fc808dbf7 |
| build/plugins.md | 41,548 | c4c07152550e26f4 |
| guides/widget-origin-migration.md | 15,332 | 80a49880d3063dc8 |
| guides/security-privacy.md | 6,400 | 2d2841d00de974b9 |
| concepts/ui-guidelines.md | 12,894 | c720bf3c80262901 |
| reference.md | 101,453 | f22976fa8d4d9ff4 |

## What changed since 2026-11-17, and what MITA did

| Item | Current text (source) | MITA 2.12 | Status |
|---|---|---|---|
| Annotation justifications | "Annotation justifications are no longer required" (guidelines 6.3) | `review/annotation-justifications.md` kept as a record; not needed for submission | PASS |
| `destructiveHint` and undo | "Being able to undo an action does not, by itself, justify setting `destructiveHint` to `false`" (6.3) | `apply_recurring_expense_review` (not_mine / stop / correct) and `set_spending_windows` (change / reset) are `destructiveHint: true`; `review_recurring_expense` (a preview) and `get_spending_now` are read-only (`test_tool_contract.py`) | PASS |
| Generated widget origins (before **December 15**) | the widget subdomain is derived from the MCP server URL; keep `_meta.ui.domain`; check CORS, `frame-ancestors`, storage, origin checks (widget-origin-migration) | the component fetches nothing (CSP `connectDomains` / `resourceDomains` empty), embeds no page, keeps no browser storage and compares no origin (`test_calendar.py::test_the_component_source_has_no_remote_code_or_html_injection`, `SHARED_STATE` in `test_calendar_rendering.py`); `ui.domain` kept when configured | PASS — no change needed |
| Published UI resource URIs | "Keep existing input schemas and each published UI resource URI working during that gap" (app-review, Other changes); cached contents up to one hour | v8 ships under a new URI; the URIs a host may still hold (`…-v7.html`, `…-v5.html`) now serve the current component (`LEGACY_CALENDAR_URIS`, `test_earlier_component_addresses_serve_the_current_component`); 2.11.0's cached v7 template draws today's payload (`test_two_calendars_a_date_asked_about_and_an_earlier_template`) | FIXED in 2.12 |
| Review cases in the package | exactly 5 positive + 3 negative for the first MCP review; `review.test_cases`, `demo_recording_url`, `publication.release_notes` imported from the ZIP; no credentials in the package (submission) | 5 + 3 in `plugin.template.json`, now in USD for the US launch (rent $1,400 — no longer the €700 of the October acceptance script); validated by `build_plugin.py --check` | PASS (video = owner) |
| Country availability | `publication.countries`: an allowlist of uppercase country codes; omitted keeps the existing targeting (submission) | `["US"]` (owner override 2026-12-19: US launch) | DONE — owner confirms at submission |
| Listing translations | optional; keep English in the base fields; en-US translation not required (submission) | none (en-US only) | PASS |
| Starter prompts | `defaultPrompt` up to 3, ≤ 128 characters each (submission) | 3: "Build my monthly budget." / "What can I spend this weekend?" / "Show my financial calendar for this month." | PASS |
| Profile tool | `_meta["openai/profile"]: true` and the profile schema as `outputSchema` (auth) | `get_profile` | PASS |
| RFC 9207 `iss`, CIMD | optional ("to let ChatGPT … use a stable redirect URI"; CIMD preferred when supported, DCR still supported) (auth) | DCR; not advertised | PASS (optional) |
| Render tool only binds the UI | "Only the render tool should include `_meta.ui.resourceUri`" (chatgpt-ui) | only `show_financial_calendar` (`test_calendar.py`) | PASS |
| Data minimization | collection minimization; no "just in case" fields; coarse location only (guidelines 4.2, 6.4) | the US state and the household's gross income are optional, asked only to compare with the state's households and to size three lines, never needed for a budget; no precise location | PASS — disclose both in the privacy policy (owner) |
| Test credentials | a fully featured demo account with sample data, no MFA, no sign-up (guidelines 1.4; app-review FAQ) | `review/review-account.md`, now a US account in USD | OWNER ACTION |
| EU data residency | projects with EU data residency cannot submit MCP plugins (app-review) | unchanged | OWNER ACTION |
| Verification, URLs, privacy policy, support, terms | required for MCP review (submission, guidelines 2, 4.1) | unchanged since Gate 3 | OWNER ACTION |

Not re-checked here (no 2.12 change touches them): commerce (none),
advertising (none), prohibited goods (none), checkout (none).
