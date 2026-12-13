#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build index.html from site.json, and optionally export a portable copy.

Usage:
    python build.py <project-dir>
    python build.py <project-dir> --export            # dist/ with assets
    python build.py <project-dir> --standalone out.html  # single-file HTML
"""

import argparse
import base64
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from studio.render import load_elements, load_site, normalize, render_page, render_to_file  # noqa: E402
from studio.schema import public_schema  # noqa: E402


def _slug(text, fallback="site"):
    s = re.sub(r"[^\w\-]+", "-", str(text or ""), flags=re.UNICODE).strip("-").lower()
    return s or fallback


def inline_images(html, project_dir):
    """Turn local image references into data URIs so one file is portable."""
    def repl(m):
        quote, src = m.group(1), m.group(2)
        if src.startswith(("http://", "https://", "data:", "//")):
            return m.group(0)
        path = os.path.join(project_dir, src.split("?")[0].lstrip("/"))
        if not os.path.isfile(path):
            return m.group(0)
        ext = os.path.splitext(path)[1].lower().lstrip(".") or "png"
        mime = {"jpg": "jpeg", "svg": "svg+xml"}.get(ext, ext)
        with open(path, "rb") as fh:
            data = base64.b64encode(fh.read()).decode("ascii")
        return "src=%sdata:image/%s;base64,%s%s" % (quote, mime, data, quote)

    return re.sub(r'src=(["\'])([^"\']+)\1', repl, html)


def export_folder(project_dir, site, elements=None):
    dist = os.path.join(project_dir, "dist")
    if os.path.isdir(dist):
        shutil.rmtree(dist)
    os.makedirs(dist)
    for page in site["pages"]:
        html = render_page(site, page["id"], elements)
        with open(os.path.join(dist, page["file"]), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(html)
    assets = os.path.join(project_dir, "assets")
    if os.path.isdir(assets):
        shutil.copytree(assets, os.path.join(dist, "assets"))
    return dist


def export_zip(project_dir, site, elements, target=None):
    """Multi-page portable bundle: every page with images inlined."""
    import tempfile
    import zipfile
    dist = export_folder(project_dir, site, elements)
    target = target or os.path.join(project_dir, "dist.zip")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for page in site["pages"]:
            path = os.path.join(dist, page["file"])
            html = inline_images(open(path, encoding="utf-8").read(), project_dir)
            zf.writestr(page["file"], html)
        assets = os.path.join(dist, "assets")
        if os.path.isdir(assets):
            for root, _dirs, files in os.walk(assets):
                for name in files:
                    full = os.path.join(root, name)
                    zf.write(full, os.path.relpath(full, dist))
    return target


def main():
    ap = argparse.ArgumentParser(description="Build a webpage-studio project")
    ap.add_argument("project")
    ap.add_argument("--export", action="store_true", help="write dist/ with index.html and assets")
    ap.add_argument("--standalone", metavar="PATH", help="write a single self-contained HTML file")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    project = os.path.abspath(args.project)
    site_path = os.path.join(project, "site.json")
    if not os.path.isfile(site_path):
        sys.exit("site.json not found in %s" % project)

    out, site = render_to_file(project)
    elements = load_elements(project)
    size = os.path.getsize(out)
    total = sum(len([s for s in pge.get("sections", []) if not s.get("hidden")]) for pge in site["pages"])

    if args.export:
        dist = export_folder(project, site, elements)
        if not args.quiet:
            print("export: %s" % dist)

    if args.standalone:
        target = os.path.abspath(args.standalone)
        parent = os.path.dirname(target)
        if parent and not os.path.isdir(parent):
            os.makedirs(parent)
        if len(site["pages"]) > 1:
            export_zip(project, site, elements, target)
            if not args.quiet:
                print("standalone bundle: %s" % target)
        else:
            html = inline_images(render_page(site, elements=elements), project)
            with open(target, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(html)
            if not args.quiet:
                print("standalone: %s (%d KB)" % (target, len(html.encode("utf-8")) // 1024))

    if not args.quiet:
        print("built: %s (%d KB, %d pages, %d sections)" % (out, size // 1024, len(site["pages"]), total))


if __name__ == "__main__":
    main()
