# Calendar component v9 — pictures (2026-12-22)

`ui://mita/financial-calendar-v9.html` (MITA 2.13.0, commit `374da23a`,
component SHA-256 `b314ad7a…7e2f`). **Not ChatGPT, and not an iPhone.** The
real component in a sandboxed iframe under the MCP Apps restrictive CSP, on a
Mac, in Chromium and WebKit, at the widths named. The figures come from MITA's
real tools on **fictional US accounts**. Half size, 256 colours.

## Before and after

The same account, the same day (December 22, 2026), the same tool result.
Eight budgets with suggestions, one deadline. The red line is 600 px from the
top.

| File | What it shows |
|---|---|
| `before-after-all-sizes.png` | All sixteen pairs: 320, 390, 430 and 1280 px, light and dark, Chromium and WebKit, with the height of each card. At 1280 px the card has the width of the chat's column |
| `before-after-390-light.png` | WebKit, 390 px. 2.12: the month starts under the long list and ends at 1,416 px. 2.13: it ends at 462 px |
| `before-after-320-dark.png` | WebKit, 320 px, dark. 1,757 px before, 461 px after |
| `before-after-1280-light.png` | Chromium, 1280 px. 1,156 px before, 471 px after |

## 2.13 in its other states

| File | What it shows |
|---|---|
| `staging-390.png` | The build on staging after the deployment of 2026-12-22: 390 px, light and dark, WebKit on a computer, MITA's own review page. Fictional account in euros. Its month is overspent: the account was made on the 22nd, so the rent and childcare recorded for earlier dates count as everyday spending, not as the saved bills |
| `picked-date-and-all-suggestions-390.png` | Left: a date was tapped, and its day takes the place of the suggestions. Right: "View all 8 suggestions", dark |
| `deadlines-no-plan-begun-dec-22-390.png` | Two suggestions of which one was kept by the user; a month without a saved plan; a plan begun on December 22 |
| `overdue-six-weeks-large-sums-320.png` | A shortage with overdue and coming bills; a month of six weeks; large sums, long names and a name in Russian, dark |
| `open-calendar-390.png` | The open calendar on a phone, light and dark: each purchase once |
| `open-calendar-1280-light.png` | The open calendar on a computer, December 9 picked |
| `saved-image.png` | "Save as PNG", with MITA's logo from the Figma brand file |

"Nothing is cut" is measured in every rendered test, not judged from these
pictures: `fits` in `tests_mcp/test_calendar_v9_rendering.py`.
