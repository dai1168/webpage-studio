#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static checks for a webpage-studio project.

Exit code 0 = no FAIL (warnings allowed), 1 = FAIL.

Usage:
    python check.py <project-dir>
"""

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from studio.render import render_page, _rgb  # noqa: E402
from studio.schema import COMPONENTS  # noqa: E402


def _lum(hex_color):
    r, g, b = _rgb(hex_color)
    def ch(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def check_site(site, project_dir=None):
    issues = []

    def add(level, msg):
        issues.append({"level": level, "message": msg})

    from studio.render import normalize, load_elements, render_page, _rgb

    site = normalize(site)
    meta = site.get("meta") or {}
    pages = site.get("pages") or []
    theme = site.get("theme") or {}
    palette = theme.get("palette") or {}
    custom_types = set()
    if project_dir:
        for el in load_elements(project_dir):
            if el.get("type"):
                custom_types.add(el["type"])

    if not str(meta.get("title") or "").strip():
        add("FAIL", "meta.title is empty")
    if not pages:
        add("FAIL", "no pages")
    if len(pages) > 1:
        files = [p.get("file") for p in pages]
        if len(set(files)) != len(files):
            add("FAIL", "duplicate page files: %s" % ", ".join(files))

    all_ids = []
    for page in pages:
        if not page.get("sections"):
            add("WARN", "page %s has no sections" % page.get("id"))
        for sec in page.get("sections") or []:
            all_ids.append(str(sec.get("id")))
            if not sec.get("type"):
                add("FAIL", "section without type on page %s" % page.get("id"))
            elif sec["type"] not in COMPONENTS and sec["type"] not in custom_types:
                add("FAIL", "unknown section type %r (id=%s)" % (sec["type"], sec.get("id")))
            if sec.get("type") == "hero" and not str((sec.get("props") or {}).get("title") or "").strip():
                add("FAIL", "hero title is empty on page %s" % page.get("id"))
            p = sec.get("props") or {}
            if sec.get("type") in ("features", "pricing", "steps") and not p.get("items"):
                add("WARN", "%s section %s has no items" % (sec.get("type"), sec.get("id")))

    dup = sorted({i for i in all_ids if all_ids.count(i) > 1})
    if dup:
        add("FAIL", "duplicate section ids: %s" % ", ".join(dup))

    for key in ("bg", "surface", "ink", "muted", "primary", "accent", "border"):
        val = str(palette.get(key) or "")
        if not re.match(r"^#[0-9a-fA-F]{6}$|^#[0-9a-fA-F]{3}$", val):
            add("FAIL", "theme colour %s is not a hex value: %r" % (key, val))

    try:
        bg, ink, muted = palette.get("bg"), palette.get("ink"), palette.get("muted")
        if bg and ink:
            c = contrast(bg, ink)
            if c < 4.5:
                add("WARN", "body text contrast is %.2f:1 (want >= 4.5)" % c)
        if bg and muted:
            c = contrast(bg, muted)
            if c < 3.0:
                add("WARN", "muted text contrast is %.2f:1 (want >= 3.0)" % c)
    except Exception:
        pass

    files = {p.get("file") for p in pages}
    for page in pages:
        html = render_page(site, page["id"])
        page_ids = set(re.findall(r'\sid="([^"]+)"', html))
        for href in re.findall(r'href="([^"]+)"', html):
            if href.startswith("#") and len(href) > 1 and href[1:] not in page_ids:
                add("WARN", "anchor not found on %s: %s" % (page["file"], href))
            elif href.endswith(".html") and href not in files and "/" not in href:
                add("WARN", "page link not found on %s: %s" % (page["file"], href))
        for src in re.findall(r'src="([^"]+)"', html):
            if src.startswith(("http://", "https://", "data:", "//")):
                continue
            if project_dir:
                path = os.path.join(project_dir, src.split("?")[0].lstrip("/"))
                if not os.path.isfile(path):
                    add("WARN", "image missing on disk: %s" % src)

    for page in pages:
        for sec in page.get("sections") or []:
            p = sec.get("props") or {}
            if sec.get("type") == "hero" and len(str(p.get("title") or "")) > 90:
                add("WARN", "hero title is too long; consider a shorter headline")
            if sec.get("type") == "contact":
                email = str(p.get("email") or "")
                if email and not re.match(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", email, re.I):
                    add("WARN", "contact email looks invalid: %s" % email)

    return issues


def main():
    project = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    path = os.path.join(project, "site.json")
    if not os.path.isfile(path):
        sys.exit("site.json not found in %s" % project)
    with open(path, encoding="utf-8") as fh:
        site = json.load(fh)

    issues = check_site(site, project)
    fails = [i for i in issues if i["level"] == "FAIL"]
    warns = [i for i in issues if i["level"] == "WARN"]

    for i in issues:
        print("%-4s %s" % (i["level"], i["message"]))
    if not issues:
        print("PASS  no issues")
    print("\n%d fail, %d warn" % (len(fails), len(warns)))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
