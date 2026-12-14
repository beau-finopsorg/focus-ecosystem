#!/usr/bin/env python3
"""Generate README.md and the site's resource index from registry/focus-ecosystem.yaml.

Writes README.md, docs/focus-index.md (the page's Markdown twin), and the block
between the index markers in docs/focus-index.html. The rest of that page
(head, nav, footer) belongs to sync_chrome.py and is left alone.

Usage:
  python3 scripts/build_readme.py           # rewrite all three
  python3 scripts/build_readme.py --check   # exit 1 if any is out of date
"""
from __future__ import annotations

import html
import json
import re
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "registry" / "focus-ecosystem.yaml"
README = ROOT / "README.md"
TEMPLATE = ROOT / "scripts" / "README.template.md"
FRESHNESS = ROOT / "registry" / "freshness.json"
PAGE = ROOT / "docs" / "focus-index.html"
TWIN = ROOT / "docs" / "focus-index.md"
PAGE_URL = "https://beau-finopsorg.github.io/focus-ecosystem/focus-index.html"
MARK_START, MARK_END = "<!-- index:start -->", "<!-- index:end -->"
PROVIDER_DIR = "https://focus.finops.org/docs/implementation/get-started/get-started-with-focus-datasets/"


def esc(text: str) -> str:
    return str(text).replace("|", "\\|").replace("#", "\\#")


def age_band(record: dict | None, checked: str) -> str | None:
    """Age is measured from the last freshness run, not today, so --check stays deterministic."""
    if not record or not record.get("updated"):
        return None
    age = (date.fromisoformat(checked) - date.fromisoformat(record["updated"])).days
    return "recent" if age <= 90 else "year" if age <= 365 else "old"


def freshness_cell(record: dict | None, checked: str) -> str:
    band = age_band(record, checked)
    if band is None:
        return "⚪ Not dated"
    dot = {"recent": "🟢", "year": "🟡", "old": "🔴"}[band]
    mark = "\\*" if record.get("source") == "content-change" else ""
    return f"{dot} {record['updated']}{mark}"


def render(data: dict, fresh: dict) -> str:
    entries = data["entries"]
    links, checked = fresh.get("links", {}), fresh.get("checked", "")
    out = []
    for cat in data["categories"]:
        rows = [e for e in entries if e["category"] == cat["id"]]
        if not rows:
            continue
        out.append(f"### {cat['title']}\n")
        out.append(f"{cat['blurb']}\n")
        out.append("| Name | Type | Description | Updated |")
        out.append("|---|---|---|---|")
        for e in rows:
            flag = " (unverified)" if e.get("status") == "unverified" else ""
            out.append(
                f"| [{esc(e['name'])}]({e['url']}){flag} | {e['kind']} | {esc(e['description'])} "
                f"| {freshness_cell(links.get(e['url']), checked)} |"
            )
        out.append("")
    out.append("### Data generators publishing FOCUS\n")
    out.append("Providers listed in the [FOCUS provider directory](https://focus.finops.org/docs/implementation/get-started/get-started-with-focus-datasets/), synced weekly.\n")
    out.append("| Provider | Getting started | Updated |")
    out.append("|---|---|---|")
    for p in data["providers"]:
        out.append(f"| {esc(p['name'])} | [Link]({p['url']}) | {freshness_cell(links.get(p['url']), checked)} |")
    out.append("")
    return "\n".join(out)

# ---------- Site page (docs/focus-index.html) and its Markdown twin ----------

def template_section(template: str, heading: str) -> str:
    """Body of a '## heading' section of the README template, so the page and README share one source."""
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", template, re.S | re.M)
    return m.group(1).strip() if m else ""


def md_inline(text: str) -> str:
    """The Markdown the template uses inline: links, bold, code. Everything else is escaped."""
    out, pos = [], 0
    for m in re.finditer(r"\[([^\]]+)\]\(([^)]+)\)|\*\*([^*]+)\*\*|`([^`]+)`", text):
        out.append(html.escape(text[pos:m.start()]))
        if m.group(1):
            out.append(f'<a href="{html.escape(m.group(2))}">{html.escape(m.group(1))}</a>')
        elif m.group(3):
            out.append(f"<b>{html.escape(m.group(3))}</b>")
        else:
            out.append(f"<code>{html.escape(m.group(4))}</code>")
        pos = m.end()
    out.append(html.escape(text[pos:]))
    return "".join(out)


def md_block(md: str) -> str:
    """Paragraphs, bullet lists, and pipe tables: the shapes used in the template sections."""
    out, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip("|").split("|")])
                i += 1
            head, body = rows[0], [r for r in rows[1:] if not set("".join(r)) <= set("-: ")]
            out.append('<div class="bf-table-wrap"><table class="bf-table"><thead><tr>'
                       + "".join(f'<th scope="col">{md_inline(c)}</th>' for c in head) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{md_inline(c)}</td>" for c in r) + "</tr>" for r in body)
                       + "</tbody></table></div>")
        elif line.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(f"<li>{md_inline(lines[i][2:])}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
        elif line.strip():
            out.append(f"<p>{md_inline(line)}</p>")
            i += 1
        else:
            i += 1
    return "\n".join(out)


BAND_HTML = {
    "recent": ("bf-badge--ok", "changed within 90 days"),
    "year": ("bf-badge--warn", "changed within a year"),
    "old": ("bf-badge--bad", "changed over a year ago"),
}


def freshness_html(record: dict | None, checked: str) -> str:
    band = age_band(record, checked)
    if band is None:
        return '<span class="bf-badge bf-badge--neutral">Not dated</span>'
    cls, words = BAND_HTML[band]
    mark = '<abbr title="first seen changing in the weekly check">*</abbr>' if record.get("source") == "content-change" else ""
    return f'<span class="bf-badge {cls}">{record["updated"]}</span>{mark}<span class="bf-sr"> ({words})</span>'


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def render_page(data: dict, fresh: dict, template: str, verified: str) -> str:
    e = html.escape
    links, checked = fresh.get("links", {}), fresh.get("checked", "never")
    cats = [c for c in data["categories"] if any(x["category"] == c["id"] for x in data["entries"])]
    spec = re.search(r"Latest spec release: \*\*([^*]+)\*\*", template)
    out = [
        f'<p class="idx-meta">Latest spec release: <b>{e(spec.group(1) if spec else "unknown")}</b>. '
        f"Registry last verified: <b>{e(verified)}</b>. Links last checked: <b>{e(checked)}</b>.</p>",
        '<h2 class="bf-h3" id="start-here">Start here</h2>',
        md_block(template_section(template, "Start here")),
        '<h2 class="bf-h3" id="index">Index</h2>',
        '<nav class="idx-jump" aria-label="Index categories"><ul>'
        + "".join(f'<li><a href="#{slug(c["title"])}">{e(c["title"])}</a></li>' for c in cats)
        + '<li><a href="#data-generators">Data generators</a></li></ul></nav>',
        '<p class="idx-legend"><b>Updated</b> is when the linked resource itself last changed, checked weekly. '
        '<span class="bf-badge bf-badge--ok">Within 90 days</span> <span class="bf-badge bf-badge--warn">Within a year</span> '
        '<span class="bf-badge bf-badge--bad">Over a year</span> <span class="bf-badge bf-badge--neutral">Not dated</span> '
        "means the source publishes no date and has not changed since tracking began. "
        "A date marked * is when the weekly check first saw the page text change, so it is accurate to within a week.</p>",
    ]
    for c in cats:
        rows = [x for x in data["entries"] if x["category"] == c["id"]]
        out.append(f'<h3 id="{slug(c["title"])}">{e(c["title"])}</h3>')
        out.append(f"<p>{e(c['blurb'])}</p>")
        body = "".join(
            f'<tr><td><a href="{e(x["url"])}">{e(x["name"])}</a>'
            + (' <span class="bf-badge bf-badge--neutral">Unverified</span>' if x.get("status") == "unverified" else "")
            + f'</td><td>{e(x["kind"])}</td><td>{e(x["description"])}</td>'
            f'<td class="idx-date">{freshness_html(links.get(x["url"]), checked)}</td></tr>'
            for x in rows
        )
        out.append('<div class="bf-table-wrap"><table class="bf-table bf-table--compact"><thead><tr>'
                   '<th scope="col">Name</th><th scope="col">Type</th><th scope="col">Description</th>'
                   f'<th scope="col">Updated</th></tr></thead><tbody>{body}</tbody></table></div>')
    out.append('<h3 id="data-generators">Data generators publishing FOCUS</h3>')
    out.append(f'<p>Providers listed in the <a href="{PROVIDER_DIR}">FOCUS provider directory</a>, synced weekly.</p>')
    body = "".join(
        f'<tr><td>{e(p["name"])}</td><td><a href="{e(p["url"])}">Getting started<span class="bf-sr"> with {e(p["name"])}</span></a></td>'
        f'<td class="idx-date">{freshness_html(links.get(p["url"]), checked)}</td></tr>'
        for p in data["providers"]
    )
    out.append('<div class="bf-table-wrap"><table class="bf-table bf-table--compact"><thead><tr>'
               '<th scope="col">Provider</th><th scope="col">Documentation</th><th scope="col">Updated</th>'
               f"</tr></thead><tbody>{body}</tbody></table></div>")
    out.append('<h2 class="bf-h3" id="github-organizations">GitHub organizations</h2>')
    out.append(md_block(template_section(template, "GitHub organizations")))
    return "\n".join(out)


def render_twin(data: dict, fresh: dict, template: str, verified: str) -> str:
    spec = re.search(r"Latest spec release: \*\*([^*]+)\*\*", template)
    checked = fresh.get("checked", "never")
    return "\n".join([
        "---",
        'title: "Resource index | Ecosystem | FOCUS community (unofficial)"',
        f'url: "{PAGE_URL}"',
        'description: "Every specification resource, tool, program, and data generator around FOCUS, with when each last changed."',
        "---",
        "",
        "# FOCUS resource index",
        "",
        "_Generated from registry/focus-ecosystem.yaml. Unofficial community index._",
        "",
        f"Latest spec release: **{spec.group(1) if spec else 'unknown'}**. Registry last verified: **{verified}**. Links last checked: **{checked}**.",
        "",
        "## Start here",
        "",
        template_section(template, "Start here"),
        "",
        "## Index",
        "",
        "**Updated** shows when the linked resource itself last changed, checked weekly.",
        "",
        "🟢 within 90 days · 🟡 within a year · 🔴 over a year · ⚪ the source publishes no date and has not changed since tracking began",
        "",
        render(data, fresh),
        "## GitHub organizations",
        "",
        template_section(template, "GitHub organizations"),
        "",
    ])


def splice(page: str, block: str) -> str:
    start, end = page.index(MARK_START) + len(MARK_START), page.index(MARK_END)
    return page[:start] + "\n" + block + "\n" + page[end:]


def main() -> int:
    data = yaml.safe_load(REGISTRY.read_text())
    ids = [e["id"] for e in data["entries"]]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        print(f"Duplicate ids: {sorted(dupes)}", file=sys.stderr)
        return 2
    cats = {c["id"] for c in data["categories"]}
    bad = [e["id"] for e in data["entries"] if e["category"] not in cats]
    if bad:
        print(f"Unknown category on: {bad}", file=sys.stderr)
        return 2

    newest = max(str(e["verified"]) for e in data["entries"])
    fresh = json.loads(FRESHNESS.read_text()) if FRESHNESS.exists() else {}
    template = TEMPLATE.read_text()
    text = (
        template.replace("{{INDEX}}", render(data, fresh))
        .replace("{{VERIFIED}}", newest)
        .replace("{{CHECKED}}", fresh.get("checked", "never"))
    )
    twin = render_twin(data, fresh, template, newest)
    page = splice(PAGE.read_text(), render_page(data, fresh, template, newest))
    outputs = [(README, text), (TWIN, twin), (PAGE, page)]
    if "--check" in sys.argv:
        stale = [p.relative_to(ROOT) for p, t in outputs if not p.exists() or p.read_text() != t]
        if stale:
            names = ", ".join(str(p) for p in stale)
            print(f"Out of date: {names}. Run: python3 scripts/build_readme.py", file=sys.stderr)
            return 1
        print("README.md and the resource index page are up to date.")
        return 0
    for p, t in outputs:
        p.write_text(t)
    print(f"Wrote README.md, {TWIN.relative_to(ROOT)}, and {PAGE.relative_to(ROOT)} "
          f"({len(data['entries'])} entries, {len(data['providers'])} providers).")
    return 0

if __name__ == "__main__":
    sys.exit(main())
