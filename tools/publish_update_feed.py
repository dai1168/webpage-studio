#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate the static update feed published with GitHub Pages.

Outputs (relative to docs/):
    latest.json                                  version / notes / asset links + mirror + sha256
    updates/webpage-studio-desktop.zip           mirror of the Windows/universal desktop update package
    updates/webpage-studio-desktop-macos.zip     mirror of the macOS desktop package
    updates/webpage-studio-desktop-linux.zip     mirror of the Linux desktop package

The landing page uses latest.json to point its download buttons at the right
installer without calling the rate-limited GitHub API, and the desktop app /
update_check.py read it before falling back to the API. The in-app updater
downloads the desktop package for the current platform from the Pages mirror
first and from GitHub second.

Run by .github/workflows/release.yml (build job) right after the release is
published; can also be run locally:

    python tools/publish_update_feed.py v2.5.6 2.5.6
"""
import argparse
import hashlib
import json
import os
import shutil
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLUG = "dai1168/webpage-studio"
PAGES = "https://dai1168.github.io/webpage-studio/"
REPO_URL = "https://github.com/%s" % SLUG
MIRRORED = (
    "webpage-studio-desktop.zip",
    "webpage-studio-desktop-macos.zip",
    "webpage-studio-desktop-linux.zip",
)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(256 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def changelog_notes(version):
    """Release notes: the version's section from CHANGELOG.md."""
    path = os.path.join(ROOT, "CHANGELOG.md")
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return ""
    start = None
    for i, line in enumerate(lines):
        if line.strip() == "## %s" % version:
            start = i + 1
            break
    if start is None:
        return ""
    out = []
    for line in lines[start:]:
        if line.startswith("## "):
            break
        out.append(line)
    return "\n".join(out).strip()[:4000]


def main(argv=None):
    ap = argparse.ArgumentParser(description="write docs/latest.json and the desktop zip mirror")
    ap.add_argument("tag", help="release tag, e.g. v2.5.6")
    ap.add_argument("version", help="version without v, e.g. 2.5.6")
    ap.add_argument("--out", default=os.path.join(ROOT, "docs"), help="docs directory")
    ap.add_argument("--out-build", default=os.path.join(ROOT, "out"), help="build output directory")
    args = ap.parse_args(argv)

    tag = args.tag if args.tag.startswith("v") else "v" + args.tag
    version = args.version.lstrip("v")
    download_base = "%s/releases/download/%s/" % (REPO_URL, tag)

    mirror_dir = os.path.join(args.out, "updates")
    os.makedirs(mirror_dir, exist_ok=True)
    mirrors = {}
    for name in MIRRORED:
        src = os.path.join(args.out_build, name)
        if not os.path.isfile(src):
            continue
        dst = os.path.join(mirror_dir, name)
        shutil.copyfile(src, dst)
        mirrors[name] = {
            "mirror": PAGES + "updates/" + name,
            "sha256": sha256_file(src),
            "size": os.path.getsize(src),
        }

    assets = []
    exe_name = "WebpageStudio-Setup-%s.exe" % version
    # installer first: the landing page picks the first *.exe entry
    assets.append({"name": exe_name, "url": download_base + exe_name})
    for name in ("webpage-studio-desktop.zip", "webpage-studio-desktop-macos.zip",
                 "webpage-studio-desktop-linux.zip",
                 "webpage-studio-skill.zip", "webpage-studio-deepseek.zip"):
        src = os.path.join(args.out_build, name)
        entry = {"name": name, "url": download_base + name}
        if os.path.isfile(src):
            entry["size"] = os.path.getsize(src)
        entry.update(mirrors.get(name, {}))
        assets.append(entry)
    assets.append({"name": "SHA256SUMS.txt", "url": download_base + "SHA256SUMS.txt"})

    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    feed = {
        "schema": 1,
        "repo": SLUG,
        "tag": tag,
        "latest": version,
        "version": version,
        "published": now,
        "generated": now,
        "url": "%s/releases/tag/%s" % (REPO_URL, tag),
        "page": PAGES,
        "notes": changelog_notes(version),
        "assets": assets,
    }
    dest = os.path.join(args.out, "latest.json")
    tmp = dest + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(feed, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, dest)
    print("wrote %s (%d assets, mirrors: %s)" % (dest, len(assets), sorted(mirrors)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
