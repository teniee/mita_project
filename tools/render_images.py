#!/usr/bin/env python3
"""Draw public/assets/img/social.png and apple-touch-icon.png from the master
logo. Needs Playwright with Chromium; run it only when the brand changes.

    python3 tools/render_images.py
"""

from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "public" / "assets" / "img"
FONTS = (ROOT / "public" / "assets" / "fonts").as_uri()
MARK = (IMAGES / "mita-mark.svg").read_text(encoding="utf-8")
LOGO = (ROOT / "src" / "partials" / "logo.html").read_text(encoding="utf-8")

SOCIAL = f"""<!doctype html><meta charset="utf-8"><style>
@font-face{{font-family:Manrope;src:url({FONTS}/manrope.woff2);font-weight:400 800}}
*{{margin:0;box-sizing:border-box}}
body{{width:1200px;height:630px;background:#FFF9F0;color:#193C57;font-family:Manrope;
display:flex;align-items:center;gap:72px;padding:0 88px;overflow:hidden}}
.t{{flex:1}} .t svg{{height:76px;width:auto;display:block;margin-bottom:52px}}
h1{{font-size:82px;line-height:1.06;letter-spacing:-.045em;font-weight:800}}
p{{font-size:32px;line-height:1.4;margin-top:28px;font-weight:500;color:#4C6679}}
.m svg{{width:300px;height:auto;display:block}}
</style><body><div class="t">{LOGO}<h1>Control your money. Daily.</h1>
<p>Your monthly budget, planned day by day.</p></div><div class="m">{MARK}</div>"""

ICON = f"""<!doctype html><meta charset="utf-8"><style>*{{margin:0}}
body{{width:180px;height:180px;background:#FFF9F0;display:grid;place-items:center}}
svg{{width:112px;height:auto;display:block}}</style><body>{MARK}"""


def main() -> None:
    with sync_playwright() as play:
        browser = play.chromium.launch()
        for name, html, width, height in (
            ("social.png", SOCIAL, 1200, 630),
            ("apple-touch-icon.png", ICON, 180, 180),
        ):
            page = browser.new_page(viewport={"width": width, "height": height})
            source = ROOT / "tools" / f".{name}.html"  # fonts load from file://
            source.write_text(html, encoding="utf-8")
            try:
                page.goto(source.as_uri())
                page.evaluate("document.fonts.ready")
                page.screenshot(path=str(IMAGES / name))
            finally:
                source.unlink()
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
