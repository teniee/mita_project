#!/usr/bin/env python3
"""Build public/ from src/, content/ and facts.json. Standard library only.

    python3 build.py             draft: every open item is marked on the page,
                                 each page says it is a draft and asks search
                                 engines to stay away
    python3 build.py --check     exit 1 if public/ is not what a build makes
    python3 build.py --release   refuse while anything in facts.json is open

The legal pages are written in content/*.md in a small part of Markdown
(headings, paragraphs, lists, tables, **bold**, links). Anything else is an
error, never a guess. Nothing here publishes anything: uploading public/ is a
separate, deliberate step (CLAUDE.md, "Publishing").
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"

# What a draft shows for an open fact that has no proposal in facts.json.
MISSING = {
    "postal_address": "postal address",
    "email_provider": "name of the email provider",
    "cache_provider": "name of the cache provider",
    "transfer_safeguard": "the safeguard in the contract with the hosting provider",
    "effective_date": "set on the day of publication",
}
PAGES = ("privacy", "terms", "support")


class SiteError(SystemExit):
    def __init__(self, message: str) -> None:
        super().__init__(f"build.py: {message}")


def load_facts() -> tuple[dict, dict]:
    facts = json.loads((ROOT / "facts.json").read_text(encoding="utf-8"))
    facts.pop("_help", None)
    proposed = facts.pop("_proposed")
    if facts["minimum_age"] not in (13, 18):
        raise SiteError("minimum_age must be 18 or 13")
    for key, value in facts.items():
        if value is None and (key in MISSING) == (key in proposed):
            raise SiteError(f"{key}: say what is missing, or propose a value")
    return facts, proposed


def open_items(facts: dict) -> list[str]:
    missing = [key for key, value in facts.items() if value is None]
    missing += [k for k in ("mailboxes_verified", "legal_approved") if not facts[k]]
    return missing


# --- facts on the page -------------------------------------------------------


def tokens(facts: dict, proposed: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, value in facts.items():
        if value is None and key in proposed:
            text = html.escape(proposed[key], quote=False)
            out[key] = f'<span class="todo">{text} <i>(proposed)</i></span>'
        elif value is None:
            out[key] = f'<span class="todo"><i>missing:</i> {MISSING[key]}</span>'
        elif isinstance(value, str):
            out[key] = html.escape(value, quote=False)
    out["minimum_age"] = str(facts["minimum_age"])
    for name in ("support_email", "privacy_email"):
        address = html.escape(facts[name])
        link = f'<a href="mailto:{address}">{address}</a>'
        if not facts["mailboxes_verified"]:
            link = f'<span class="todo">{address} <i>(not checked yet)</i></span>'
        out[f"{name}_link"] = link
    listed = facts["chatgpt_available"]
    out["chatgpt_status"] = "Available in ChatGPT" if listed else "Coming soon"
    out["connect_note"] = (
        "You need a ChatGPT account and a MITA account."
        if listed
        else "MITA isn’t in ChatGPT’s directory yet. Once it is, you need a "
        "ChatGPT account and a MITA account."
    )
    age = ROOT / "content" / "age" / str(facts["minimum_age"])
    for part in ("terms", "privacy"):
        out[f"age_{part}"] = (age / f"{part}.md").read_text(encoding="utf-8").strip()
    for path in sorted((ROOT / "src" / "partials").glob("*.html")):
        out.setdefault(path.stem, path.read_text(encoding="utf-8").rstrip("\n"))
    return out


TOKEN = re.compile(r"\{\{([a-z_0-9]+)\}\}")


def fill(text: str, values: dict[str, str]) -> str:
    for _ in range(4):  # partials hold facts, and one partial may hold another
        found = set(TOKEN.findall(text))
        if not found:
            return text
        unknown = found - values.keys()
        if unknown:
            raise SiteError(f"unknown {{{{…}}}}: {', '.join(sorted(unknown))}")
        text = TOKEN.sub(lambda m: values[m.group(1)], text)
    raise SiteError("a {{…}} refers to itself")


# --- the small Markdown ------------------------------------------------------


def inline(text: str) -> str:
    """Escapes everything except {{tokens}}, then **bold** and [links](…)."""
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(
        r"\[([^\]]+)\]\(((?:https://|/|#|mailto:)[^)\s]+)\)", r'<a href="\2">\1</a>', text
    )
    if "](" in text or "**" in text or "`" in text:
        raise SiteError(f"unsupported Markdown: {text[:80]!r}")
    return text


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def table(lines: list[str]) -> str:
    head = cells(lines[0])
    if not re.fullmatch(r"[|\s:-]+", lines[1]):
        raise SiteError(f"table without a header rule: {lines[0][:60]!r}")
    rows = []
    for line in lines[2:]:
        row = cells(line)
        if len(row) != len(head):
            raise SiteError(f"table row with {len(row)} cells: {line[:60]!r}")
        rows.append(
            "<tr>"
            + "".join(
                f'<td data-h="{html.escape(h)}">{inline(c)}</td>'
                for h, c in zip(head, row)
            )
            + "</tr>"
        )
    header = "".join(f'<th scope="col">{inline(h)}</th>' for h in head)
    return (
        f'<div class="tbl"><table><thead><tr>{header}</tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )


def markdown(text: str) -> tuple[str, list[tuple[str, str]]]:
    out: list[str] = []
    sections: list[tuple[str, str]] = []
    boxed = False
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.split("\n")
        first = lines[0]
        if first == ":::key":
            boxed = True
            out.append('<section class="key">')
            continue
        if first == ":::":
            if not boxed:
                raise SiteError("::: without :::key")
            boxed = False
            out.append("</section>")
            continue
        heading = re.fullmatch(r"(#{2,3}) (.+?)(?: \{#([a-z0-9-]+)\})?", first)
        if heading:
            if len(lines) > 1:
                raise SiteError(f"text right under a heading: {first!r}")
            level, title, anchor = heading.groups()
            anchor = anchor or slug(title)
            if level == "##" and not boxed:
                sections.append((anchor, title))
            tag = f"h{len(level)}"
            out.append(f'<{tag} id="{anchor}">{inline(title)}</{tag}>')
        elif first.startswith("|"):
            out.append(table(lines))
        elif re.match(r"(- |\d+\. )", first):
            tag = "ul" if first.startswith("- ") else "ol"
            items: list[str] = []
            for line in lines:
                item = re.match(r"(?:- |\d+\. )(.+)", line)
                if item:
                    items.append(item.group(1))
                elif line.startswith("  "):
                    items[-1] += " " + line.strip()
                else:
                    raise SiteError(f"broken list: {line[:60]!r}")
            body = "".join(f"<li>{inline(i)}</li>" for i in items)
            out.append(f"<{tag}>{body}</{tag}>")
        elif re.match(r"[#>|]|\* |---|<", first):
            raise SiteError(f"unsupported Markdown: {first[:60]!r}")
        else:
            out.append(f"<p>{inline(' '.join(line.strip() for line in lines))}</p>")
    if boxed:
        raise SiteError(":::key is never closed")
    anchors = re.findall(r' id="([^"]+)"', "".join(out))
    twice = {a for a in anchors if anchors.count(a) > 1}
    if twice:
        raise SiteError(f"the same anchor twice: {sorted(twice)}")
    return "\n".join(out), sections


# --- pages -------------------------------------------------------------------


def front_matter(text: str) -> tuple[dict[str, str], str]:
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not match:
        raise SiteError("a page in content/ needs its front matter")
    meta = dict(line.split(": ", 1) for line in match.group(1).split("\n"))
    return meta, text[match.end() :]


def head_values(title: str, description: str, path: str, draft: bool) -> dict:
    return {
        "page_title": html.escape(title),
        "page_description": html.escape(description),
        "page_path": path,
        "robots": '<meta name="robots" content="noindex">\n' if draft else "",
    }


DRAFT = (
    '<section class="draft" aria-label="Draft"><p>Draft for legal review. '
    "Not in force, not published.</p></section>\n"
)


def text_page(name: str, values: dict[str, str], draft: bool) -> str:
    source = (ROOT / "content" / f"{name}.md").read_text(encoding="utf-8")
    meta, body = front_matter(source)
    body = body.replace("{{age_terms}}", values["age_terms"])
    body = body.replace("{{age_privacy}}", values["age_privacy"])
    content, sections = markdown(body)
    toc = ""
    if meta.get("contents") == "yes":
        links = "".join(f'<li><a href="#{a}">{inline(t)}</a></li>' for a, t in sections)
        toc = (
            '<nav class="toc" aria-label="On this page"><p>On this page</p>'
            f"<ol>{links}</ol></nav>\n"
        )
    updated = (
        '<p class="updated">Effective date: {{effective_date}}</p>\n'
        if meta.get("dated") == "yes"
        else ""
    )
    page = (
        '<!doctype html>\n<html lang="en-US">\n<head>\n{{head}}\n</head>\n<body>\n'
        + (DRAFT if draft else "")
        + '{{header}}\n<main id="main" class="page">\n'
        + f"<h1>{inline(meta['title'])}</h1>\n{updated}"
        + content.replace("<!--contents-->", toc, 1)
        + "\n</main>\n{{footer}}\n"
        + '<script src="/assets/page.js" defer></script>\n</body>\n</html>\n'
    )
    if toc:
        # After the first boxed summary, or before the first section.
        marker = "</section>\n" if 'class="key"' in content else "<h2 "
        at = page.index(marker) + (len(marker) if marker.startswith("</") else 0)
        page = page[:at] + toc + page[at:]
    return fill(
        page,
        values
        | head_values(
            f"{meta['title']} | MITA Finance", meta["description"], f"/{name}", draft
        ),
    )


def moved_page(old: str, new: str, title: str) -> str:
    """An old address on a host that cannot redirect by itself."""
    return (
        '<!doctype html>\n<html lang="en-US">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{title} | MITA Finance</title>\n"
        '<meta name="robots" content="noindex">\n'
        f'<link rel="canonical" href="https://mitafinance.com{new}">\n'
        f'<meta http-equiv="refresh" content="0; url={new}">\n'
        '<link rel="stylesheet" href="/assets/site.css">\n</head>\n<body>\n'
        f'<main class="page"><h1>{title}</h1>\n'
        f'<p>This page has moved to <a href="{new}">mitafinance.com{new}</a>.</p>'
        "</main>\n</body>\n</html>\n"
    )


def build(release: bool) -> dict[str, str]:
    facts, proposed = load_facts()
    missing = open_items(facts)
    if release and missing:
        raise SiteError(
            "not ready for release. Still open in facts.json: " + ", ".join(missing)
        )
    draft = not release
    values = tokens(facts, proposed)
    files = {f"{name}/index.html": text_page(name, values, draft) for name in PAGES}
    home = (ROOT / "src" / "index.html").read_text(encoding="utf-8")
    files["index.html"] = fill(
        home,
        values
        | head_values(
            "MITA Finance: Control your money. Daily.",
            "MITA plans your monthly budget day by day and adjusts the days ahead "
            "when you spend more. No spreadsheets, no bank login.",
            "/",
            draft,
        ),
    )
    lost = (ROOT / "src" / "404.html").read_text(encoding="utf-8")
    files["404.html"] = fill(
        lost,
        values | head_values("Page not found | MITA Finance", "Page not found.", "/", True),
    )
    files["privacy-policy/index.html"] = moved_page(
        "/privacy-policy", "/privacy", "Privacy Policy"
    )
    files["terms-of-service/index.html"] = moved_page(
        "/terms-of-service", "/terms", "Terms of Service"
    )
    files["robots.txt"] = (
        "User-agent: *\nDisallow: /\n"
        if draft
        else "User-agent: *\nAllow: /\n\nSitemap: https://mitafinance.com/sitemap.xml\n"
    )
    urls = "".join(
        f"  <url><loc>https://mitafinance.com{path}</loc></url>\n"
        for path in ("/", "/privacy", "/terms", "/support")
    )
    files["sitemap.xml"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}</urlset>\n"
    )
    return files


def main() -> int:
    arguments = sys.argv[1:]
    if arguments not in ([], ["--check"], ["--release"]):
        raise SiteError("usage: build.py [--check | --release]")
    if arguments == ["--check"]:
        # The committed public/ is either a draft build or a release build.
        for release in (False, True):
            try:
                files = build(release)
            except SiteError:
                continue
            stale = [
                name
                for name, text in files.items()
                if not (PUBLIC / name).is_file()
                or (PUBLIC / name).read_text(encoding="utf-8") != text
            ]
            if not stale:
                print("public/ is current:", "release" if release else "draft")
                return 0
        print("public/ is not what build.py makes. Run: python3 build.py")
        return 1
    release = arguments == ["--release"]
    for name, text in build(release).items():
        path = PUBLIC / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    missing = open_items(load_facts()[0])
    print(f"public/ built as a {'release' if release else 'draft'}.")
    if missing:
        print("Still open in facts.json:", ", ".join(missing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
