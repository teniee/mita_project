# MITA Finance website: guide

The public website of MITA: the landing page with the waitlist, and the
Privacy Policy, Terms of Service and Support pages. This branch holds only the
website; the product is on the repository's other branches.

- Site: https://mitafinance.com (`/`, `/privacy`, `/terms`, `/support`)
- Language: American English only. Dollars and US dates.
- Nothing here publishes anything. **Never push or merge to `main`: that
  deploys the production API.**

## Where things are

| Path | What it is |
|---|---|
| `public/` | The finished site. The only folder to upload |
| `src/index.html`, `src/partials/` | The landing page, header, footer, logo, icons |
| `content/*.md` | The texts of Privacy, Terms and Support. Edit here, never in `public/` |
| `content/age/18`, `content/age/13` | The age wording. `minimum_age` in `facts.json` chooses; 13 only after counsel agrees |
| `facts.json` | What only the owner or counsel can decide. `null` = open; `_proposed` holds our proposals |
| `build.py` | Makes the pages in `public/`. Standard library only |
| `public/assets/` | Styles, scripts, fonts, images: edited by hand |
| `tests/check_site.py` | Checks everything in Chromium and WebKit without the network |
| `tools/render_images.py` | Draws the social image and the touch icon from the logo |

```bash
python3 build.py             # draft: open items are marked, search engines kept out
python3 build.py --check     # is public/ what the sources make?
python3 build.py --release   # refuses while anything in facts.json is open
python3 tests/check_site.py --axe axe.min.js --shots shots/
python3 -m http.server 8765 --directory public   # look at it
```

The check needs Playwright 1.50 with Chromium and WebKit, and axe-core 4.10.
It answers every request itself. The real site and the real waitlist are never
touched.

## Publishing (the owner's step)

1. Counsel has approved the texts, both mailboxes receive mail, and every item
   in `facts.json` has a value.
2. `python3 build.py --release`, then the check.
3. Save a copy of what is on the host now.
4. Upload the contents of `public/`, `.htaccess` included, to an empty test
   folder first if the host has one.
5. Open the four pages, `/privacy-policy`, `/terms-of-service` and an address
   that does not exist. If the server answers 500, remove `.htaccess`: the
   pages work without it; only the headers and the 404 page are lost.
6. After https://mitafinance.com opens without a warning, turn on the redirect
   to HTTPS in `.htaccess`.

The addresses `/privacy-policy` and `/terms-of-service` must keep working: the
old footer and older texts use them.

## Rules

- **Say only what is true.** No numbers of users, savings, ratings, names of
  people or "limited spots" that nobody counted. The first version had
  "2,100+ people on the waitlist", "$380 average monthly savings", a
  leaderboard of invented people, "works offline", "encrypted at rest" and
  "export everything at any time". None was backed by the product.
- **A legal text describes the product as it is.** Before changing one, check
  the code. A period that nothing carries out is not written down.
- **No third party on the page.** No analytics, no fonts or scripts from other
  servers, no cookies. The Figma capture script is gone; never bring it into
  a published page. The one address the page may call is the waitlist API.
- **No inline script or style.** The security policy in `.htaccess` forbids
  both.
- The form sends only from `mitafinance.com` and `www.mitafinance.com`.
  Anywhere else it says that this is a preview.

## Waitlist API

`https://mita-production-production.up.railway.app`, `POST /api/waitlist/join`
with `{ email, ref_code? }` returns `{ effective_position, total_signups,
referral_link, ref_code }`. 409 = already on the list. `?ref=CODE` in the
address is an invitation; each friend who joins moves the inviter up 10
places. The number of people appears only when the API has just said it.

Kept for the API and the phone: the ids `heroFormWrap`, `heroForm`, `heroBtn`,
`heroSuccess`, `ctaFormWrap`, `ctaForm`, `ctaBtn`, `ctaSuccess`, `hPos`,
`hTotal`, `hLink`, `cPos`, `cTotal`, `cLink`, `totalCount`, `phOnboard`,
`phBc`, `phCal`, `phPanel`, `nav`, `confetti`, `curRing`, `heroSocial`, and
`window.mitaDay(d)` and `window.mitaBack()`. (`cur`, the dot that replaced the
visitor's own cursor, is gone; the ring stays, for a mouse only.)

## The phone on the landing page

An example that works out the current month from three numbers, in the
visitor's browser. Whole cents: bills, savings and everyday money always add
up to the income (tested). Its shares and dates are an example and say so.

## Brand

The Figma brand guidelines are authoritative. Use the master vectors
(`src/partials/logo.html`, `public/assets/img/mita-mark.svg`), never a redraw.

| Color | Hex | Use |
|---|---|---|
| Navy | `#193C57` | text, buttons |
| Yellow | `#FFD25F` | text on navy, highlights |
| Teal | `#14B8A6` | savings, positive marks. Text: `#0F766E` |
| Purple | `#6B73FF` | second accent. Text: `#4A53CC` |
| Red | `#F44336` | logo, gradient |
| Light teal | `#CCFBF1` | quiet backgrounds |
| Cream | `#FFF9F0` | page background |

Teal and purple in their brand shade are too light for small text on cream
(2.4 and 3.6 to 1), hence the darker text shades (5.2 and 5.9).

Approved gradients: navy to yellow, red to teal, purple to yellow.
Manrope for headings and text, Sora for lead paragraphs only, Space Mono for
numbers. The site is light. Calm, structured, confident; no jargon, no fear.
