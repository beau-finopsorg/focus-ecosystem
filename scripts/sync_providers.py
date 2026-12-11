#!/usr/bin/env python3
"""Sync the providers list in registry/focus-ecosystem.yaml with the FOCUS provider directory.

The directory is the table on the focus.finops.org Get Started page. Providers are
matched by name, ignoring case and punctuation. New providers are added, changed
"View docs" links are updated, and providers no longer listed are removed. The rest
of the registry is left byte for byte, so its comments survive.

Usage:
  python3 scripts/sync_providers.py   # rewrite the providers block, print a summary of changes
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen

import yaml

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "registry" / "focus-ecosystem.yaml"
DIRECTORY = "https://focus.finops.org/docs/implementation/get-started/get-started-with-focus-datasets/"
UA = "Mozilla/5.0 (compatible; focus-ecosystem-sync/1.0; +https://github.com/beau-finopsorg/focus-ecosystem)"
# Refuse to sync if the directory suddenly lists far fewer providers, which means the page layout changed.
MIN_KEPT = 0.8


def key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def fetch_directory() -> dict[str, tuple[str, str]]:
    req = Request(DIRECTORY, headers={"User-Agent": UA})
    page = urlopen(req, timeout=30).read().decode("utf-8", "replace")
    found = {}
    for row in re.findall(r"<tr\b.*?</tr>", page, re.S):
        name = re.search(r'<span class="font-medium[^"]*">\s*([^<]+?)\s*</span>', row)
        link = re.search(r'<a href="(https?://[^"]+)"', row)
        if name and link:
            title = html.unescape(name.group(1))
            found[key(title)] = (title, html.unescape(link.group(1)))
    return found


def yaml_line(name: str, url: str) -> str:
    plain = re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .()&-]*", name)
    return f"  - {{ name: {name if plain else json.dumps(name)}, url: {json.dumps(url)} }}"


def main() -> int:
    text = REGISTRY.read_text()
    head, sep, block = text.partition("\nproviders:\n")
    if not sep or re.search(r"^\S", block, re.M):
        print("providers must be the last top-level key in the registry", file=sys.stderr)
        return 2
    current = {key(p["name"]): (p["name"], p["url"]) for p in yaml.safe_load(text)["providers"]}
    directory = fetch_directory()
    kept = [k for k in current if k in directory]
    if len(kept) < MIN_KEPT * len(current):
        print(f"Directory lists {len(directory)} providers and matches only {len(kept)} of "
              f"{len(current)} in the registry. The page layout probably changed. Nothing written.",
              file=sys.stderr)
        return 1

    changes, merged = [], {}
    for k, (title, url) in directory.items():
        if k not in current:
            merged[k] = (title, url)
            changes.append(f"- Added {title}: {url}")
        else:
            name, old_url = current[k]
            merged[k] = (name, url)
            if url != old_url:
                changes.append(f"- Updated {name}: {old_url} → {url}")
    changes += [f"- Removed {current[k][0]}: no longer in the directory" for k in current if k not in directory]

    lines = [yaml_line(*merged[k]) for k in sorted(merged, key=lambda k: merged[k][0].lower())]
    new_text = head + sep + "\n".join(lines) + "\n"
    if new_text != text:
        REGISTRY.write_text(new_text)
    print("\n".join(changes) if changes else "No provider changes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
