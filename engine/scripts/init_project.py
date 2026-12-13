#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Create a new webpage-studio project from a template.

Usage:
    python init_project.py <slug> [--dir DIR] [--template landing]
                           [--preset minimal] [--title "..."] [--force]
"""

import argparse
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from studio.render import render_to_file  # noqa: E402
from studio.schema import PRESETS, _clone, normalize_preset  # noqa: E402

TEMPLATES = ["blank", "landing", "portfolio", "product", "event", "form"]


def main():
    ap = argparse.ArgumentParser(description="Create a webpage-studio project")
    ap.add_argument("slug")
    ap.add_argument("--dir", default=os.getcwd())
    ap.add_argument("--template", default="landing", choices=TEMPLATES)
    ap.add_argument("--blank", action="store_true", help="start from an empty page")
    ap.add_argument("--preset", default=None, type=normalize_preset, choices=sorted(PRESETS.keys()))
    ap.add_argument("--title", default=None)
    ap.add_argument("--lang", default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-build", action="store_true")
    args = ap.parse_args()

    if args.blank:
        args.template = "blank"
    project = os.path.abspath(os.path.join(args.dir, args.slug))
    if os.path.exists(project) and not args.force:
        sys.exit("project already exists: %s (use --force to overwrite)" % project)

    src = os.path.join(SKILL, "assets", "templates", args.template, "site.json")
    if not os.path.isfile(src):
        sys.exit("template not found: %s" % src)
    with open(src, encoding="utf-8") as fh:
        site = json.load(fh)

    if args.preset:
        site["theme"] = _clone(PRESETS[args.preset]["theme"])
    if args.title:
        site.setdefault("meta", {})["title"] = args.title
        site.setdefault("nav", {})["brand"] = args.title
        site.setdefault("footer", {})["brand"] = args.title
    if args.lang:
        site.setdefault("meta", {})["lang"] = args.lang

    os.makedirs(project, exist_ok=True)
    os.makedirs(os.path.join(project, "assets", "images"), exist_ok=True)
    with open(os.path.join(project, "site.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(site, fh, ensure_ascii=False, indent=2)

    if not args.no_build:
        from studio.render import render_to_file as build
        build(project)

    print("project: %s" % project)
    pages = site.get("pages") or [{"sections": site.get("sections") or []}]
    total = sum(len([s for s in (pg.get("sections") or []) if not s.get("hidden")]) for pg in pages)
    print("template: %s  style: %s  pages: %d  sections: %d" % (
        args.template, site.get("theme", {}).get("style", "default"), len(pages), total))
    print("")
    print("next:")
    print("  python %s %s --open" % (os.path.join(HERE, "workbench.py"), project))


if __name__ == "__main__":
    main()
