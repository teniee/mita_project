# OpenAI's requirements, read again on 2026-12-22

Fetched from developers.openai.com (Markdown versions, HTTP 200). Compared
with the copies of 2026-12-19 (`../release-2.12/openai-recheck-2026-12-19.md`).
`openai.com/policies` still refuses automated reading: the usage policies
rest on the owner's reading of 2026-10-28.

**Changed since 2026-12-19:** one page of eleven, `plugins/reference.md`
(101,429 bytes, SHA-256 `5a46d49dd1bbf075…`): a tool's answer must carry
`content`. MITA's do: 62 calls on each of two protocol versions, every
answer had it.

**Unchanged:** plugin-guidelines, app-review, submission, submission-errors,
chatgpt-ui, auth, plugins, widget-origin-migration, security-privacy,
ui-guidelines.

**Read for the first time in this form:** build/mcp-server, build/extensions,
deploy/connect-chatgpt, deploy/troubleshooting, guides/optimize-metadata.
Nothing in them needs a change.

## What reading them against the package found

| Requirement | MITA before | Now |
|---|---|---|
| submission-errors, `mcp_auth_incomplete`: "If `type` is `"oauth"` … include `authorizationUrl` and `tokenUrl` even if your provider publishes them in discovery metadata"; "For `"dcr"`, add `registrationUrl`" | `mcp.json` said only `oauth` and `dcr`. By OpenAI's text the upload would have been refused | **Fixed**: the three addresses are in the package, and the package check refuses a package without them |
| security-privacy: "Respect deletion requests" | an account with one expense could not be deleted (`evidence.md` §3) | **Fixed** |
| plugin-guidelines: the policy must name "data retention timelines, and any controls offered to your users" | the state could not be removed alone; the policy names periods nothing carries out | The control is **fixed**. The periods are the **owner's** (`owner-steps.md` §2) |

Everything else has the status it had on 2026-12-19: met in the code, or the
owner's (`owner-steps.md` §2).
