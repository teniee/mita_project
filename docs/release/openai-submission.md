# Submitting MITA to OpenAI

The last step of [the plan](production-own-project.md). **Nothing has been
uploaded or submitted.** Written after OpenAI's pages about plugins as they stood on
2026-12-22; the twelve that matter were the same, word for word, on 2026-12-23.
They change often: on the day, read
[Upload and submit your plugin](https://developers.openai.com/plugins/deploy/submission)
once more.

Everything on this page is ready except what is marked **Owner**.

## 1. What must be true before you start

- [ ] The ChatGPT service is live in its own project and checked (parts A to E of
      [the plan](production-own-project.md)).
- [ ] `https://mitafinance.com`, `/privacy`, `/terms` and `/support` open over
      HTTPS and are final ([steps 25–27](production-runbook.md)). Reviewers read them, and they must
      name the same publisher as the submission.
- [ ] MITA's page for a new account shows the terms and links the privacy
      policy. **It does neither today.** The change is prepared, not published:
      [the age rule](age-13-plus.md).
- [ ] The organisation's business verification is approved (the owner,
      2026-12-24). **The exact name of the publisher is still being checked.** It
      becomes the developer's name in the listing, so it has to be YAKOVLEV LTD,
      as in the policy and the terms:
      [Settings → Organization](https://platform.openai.com/settings/organization/general).
- [x] The project you submit from, "mita finance", keeps its data globally (the
      owner, 2026-12-23). One with EU data residency could not submit a plugin
      with a server.
- [ ] **Owner:** you are the organisation's owner, or have the role "Apps
      Management Write".
- [ ] **Owner:** the review account exists on production and reads what
      [its page](../chatgpt-app/review/review-account.md) says.
- [ ] **Owner:** all eight cases were played on a second account, on the web
      and on a phone. The figures to expect:
      [positive cases](../chatgpt-app/review/positive-test-cases.md),
      [negative cases](../chatgpt-app/review/negative-test-cases.md).
- [ ] **Owner:** the video is recorded with
      [its script](../chatgpt-app/review/demo-script.md) and opens without
      signing in.

## 2. Build the package

On the released commit:

```bash
MCP_PUBLIC_URL=https://mcp.mitafinance.com WEBSITE_URL=https://mitafinance.com \
SUPPORT_URL=https://mitafinance.com/support PRIVACY_URL=https://mitafinance.com/privacy \
TERMS_URL=https://mitafinance.com/terms SUPPORT_EMAIL=support@mitafinance.com \
DEVELOPER_NAME="<the verified name>" CATEGORY=Finance \
DEMO_RECORDING_URL=<the video> python scripts/mcp/build_plugin.py --release
```

It writes `dist/plugin/mita-finance-2.14.0.zip`: 7 files, about 18 KB. It
refuses to build when a value is missing, a placeholder or a test address is
left, a text is too long, or a tool, a case or an icon does not fit OpenAI's
rules. On 2026-12-23 a trial package with the addresses above was built and
looked through, then deleted: no placeholder, no password, valid.

What is inside, and where to change it. Nothing here can be edited in the
dashboard; a change means a new package.

| Part | Text | Limit |
|---|---|---|
| Name | MITA Finance | 30 characters |
| Line under the name | Budget, expenses and goals | 30 |
| Description, abilities, keywords | `plugin/mita/plugin.template.json` | 4,000; 20; 25 |
| First questions | "Build my monthly budget." · "What can I spend this weekend?" · "Show my financial calendar for this month." | 3, 128 characters each |
| Category, country | Finance; the United States only | – |
| Release notes | [the text](../chatgpt-app/review/release-notes.md) | – |
| Five positive and three negative cases | the pages linked above, word for word | exactly 5 and 3 |
| Setup skill | `plugin/mita/skills/setup/SKILL.md` | – |
| Server and sign-in addresses | `plugin/mita/mcp.template.json` | HTTPS |
| Icons, colors | `plugin/mita/assets/` | square, 5 MB |

## 3. Upload it

1. [Plugins](https://platform.openai.com/plugins) → **Upload new or existing
   plugin**.
2. **Developer identity:** the verified company.
3. **Upload plugin** → the ZIP. A refusal names its reason
   ([list](https://developers.openai.com/plugins/deploy/submission-errors)).
4. **Metadata & Skills:** wait for the checks. The scan of the setup skill can
   take two hours. **Copy issues** and send them to Claude if there are any.

## 4. Connect the server and prove the domain

1. **MCPs** → `mita-finance` → **Connect**. The address and the sign-in are
   already filled in from the package.
2. OpenAI shows a **token**. It wants to read exactly that text at
   `https://mcp.mitafinance.com/.well-known/openai-apps-challenge`.
   * Railway → `mita-mcp` → Variables → `OPENAI_APPS_CHALLENGE_TOKEN` = the
     token, without quotes or spaces → Deploy.
   * Check that it prints the token and nothing else:
     `curl -s https://mcp.mitafinance.com/.well-known/openai-apps-challenge`.
     Without the variable the page answers 404.
   * Back in the dashboard: verify. Leave the variable in place afterwards.
3. When it asks you to sign in, use the **review account**. OpenAI reads the
   list of tools through this connection, so the account has to stay. Nothing
   in it is changed.
4. **The scan of the tools** must find 30. Open **Issues**.
   * It may ask to justify each of the three annotations of each tool. OpenAI's
     rules say this is no longer needed, its list of errors says it is. The
     answers are ready:
     [annotation-justifications.md](../chatgpt-app/review/annotation-justifications.md).
   * Never change an annotation to please the scan. They describe what the
     tool does, and tests hold them.

**STOP** if it finds another number of tools: it is looking at another build.
Compare with `scripts/mcp/build_fingerprint.py`.

## 5. Review information

**Metadata & Skills → Review information → Review details.** The cases, the
video and the release notes come from the package. Enter by hand, only here:

| Field | Value |
|---|---|
| Account | the review account's address and password. No code, no second factor |
| Login URL | `https://mcp.mitafinance.com/authorize`. It opens by itself when the plugin is connected and cannot be opened alone |
| Instructions | "Connect MITA Finance. On MITA's page choose Sign in and use this account. It holds sample data only: a household in Illinois with a saved budget, bills, six months of groceries and one goal. Five wrong passwords lock it for 30 minutes." |

Leave the account and its data in place after the review: OpenAI uses it again
for later versions. While it waits, keep it current
([how](../chatgpt-app/review/review-account.md#keep-it-current)).

## 6. Data and privacy: what is claimed, and what proves it

Read this before you confirm OpenAI's declarations. Rules:
[plugin guidelines](https://developers.openai.com/plugins/plugin-guidelines),
sections 3, 4 and 6.

| OpenAI asks | MITA | Open |
|---|---|---|
| A published policy with the categories of data, purposes, recipients, periods and controls (4.1) | All five are in the draft of `/privacy` | **Owner:** periods, recipients, the lawyer's yes |
| Only what the task needs (4.2a, 6.4) | Each tool takes only its own fields; anything undeclared is refused. State and yearly household income are optional, asked with that word, and each can be forgotten alone | – |
| No card data, health data, ID numbers, passwords or codes (4.2b) | No field for any of them. The password is typed on MITA's own page, never in the chat | A person can type anything into a description: the policy and the terms ask them not to |
| Nothing sensitive in the legal sense (4.2c) | None is asked for. "Pharmacy" can be an expense like any other | Counsel: is that enough? |
| No tracking that is not disclosed and controllable (4.3) | Usage statistics are off until the person checks the box, hold no amounts or words, and are deleted when turned off. Without consent a call is counted for nobody | – |
| Permissions shown, and only the needed ones (4.4) | MITA's page lists them before the person agrees | – |
| Location only roughly, from the system (6.4) | ChatGPT's hint is reduced to a country, offered as a question and never stored | – |
| No payments, transfers or trades (5.2) | No tool does any of them; a negative case shows it | – |
| Nothing digital sold, no plans or upgrades shown (5.1) | MITA in ChatGPT sells nothing and names no price or plan. What MITA will cost is not decided (the owner, 2026-12-23), so neither the listing nor the website promises that it is free | Keep it so |
| Suitable for ages 13–17 (3.2) | From 13, or the country's higher minimum age; under 18 with a parent's or guardian's permission (the owner, 2026-12-24). The website's drafts say so | The lawyer's yes, and the page for a new account: [the age rule](age-13-plus.md) |
| A way to reach a person (2.2) | `/support` and its mailbox | The mailboxes work (the owner, 2026-12-23); the page itself is a draft |

What MITA receives from ChatGPT, what it stores, and for how long:
[data-retention.md](data-retention.md).

## 7. Send it

**Submit for review**, read each declaration, confirm those that are true.
One review can run at a time. The answer comes **by e-mail** to the
organisation. A refusal names the reason; answering that mail is the appeal.

## 8. After the yes

* Nothing is public until you press **Publish plugin**.
* OpenAI then looks at the server every day. A changed tool goes live by
  itself when it passes; a changed text, icon or skill needs a new package.
* **The address of the server can be changed later** (new since 2026-12-22):
  new package → **Stage Update** → connect → **Publish**. Everybody then has to
  connect again.
* Installs, active people and tool errors: the plugin's **Analytics** tab.
* Before a press release or any public announcement of the launch: write to
  press@openai.com. OpenAI asks for that.

## What changed at OpenAI since the last check (2026-12-19 → 22)

| Change | For MITA |
|---|---|
| The server's address and sign-in of a published plugin can be changed | The first address no longer has to be the last one |
| Every package must carry the server's address and its three sign-in addresses | It does since 2.13.1 |
| `version` and release notes are required | They are there |
| Buttons renamed: "Upload new version", "Rescan", "Request manual review" | This page uses the new names |
