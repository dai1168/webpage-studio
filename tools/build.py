#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Assemble the three distributables from this repository (stdlib only).

    python tools/build.py            # -> out/*.zip
    python tools/build.py --clean    # also remove staging directories

Layout this script assumes:

    engine/    the skill engine (SKILL.md, scripts/, assets/, references/)
    desktop/   hub.py + install.py
    plugin/    mcp_server.py + install.py + manifest.json
    tools/     this file

Every package embeds a full copy of engine/, so each one stays a single
self-contained zip with no runtime dependency on the others.
"""

import argparse
import os
import shutil
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(ROOT, "engine")
OUT = os.path.join(ROOT, "out")
STAGE = os.path.join(ROOT, ".stage")
ASSETS = os.path.join(ROOT, "assets")  # optional extra assets for releases

IGNORE = shutil.ignore_patterns(
    "__pycache__", "*.pyc", ".git", "dist", "out", ".stage",
    "*.zip", "*.tmp", ".DS_Store", "node_modules",
)

VERSION = open(os.path.join(ENGINE, "VERSION"), encoding="utf-8").read().strip() \
    if os.path.isfile(os.path.join(ENGINE, "VERSION")) else "0.0.0"


def fresh(path):
    if os.path.exists(path):
        shutil.rmtree(path)
    os.makedirs(path)


def copy_engine(target, drop_install=True):
    dest = os.path.join(target, "engine")
    shutil.copytree(ENGINE, dest, ignore=IGNORE)
    if drop_install:
        installer = os.path.join(dest, "install.py")
        if os.path.isfile(installer):
            os.remove(installer)
    return dest


def zip_dir(folder, name):
    target = os.path.join(OUT, name)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        base = os.path.dirname(folder)
        for root, _dirs, files in os.walk(folder):
            for f in files:
                full = os.path.join(root, f)
                zf.write(full, os.path.relpath(full, base))
    size = os.path.getsize(target) // 1024
    print("  %-32s %5d KB" % (name, size))
    return target


def build_skill():
    pkg = os.path.join(STAGE, "webpage-studio")
    shutil.copytree(ENGINE, pkg, ignore=IGNORE)
    return zip_dir(pkg, "webpage-studio-skill.zip")


def build_desktop():
    pkg = os.path.join(STAGE, "webpage-studio-desktop")
    os.makedirs(pkg)
    for name in ("hub.py", "install.py", "uninstall.py", "mcp_setup.py"):
        src = os.path.join(ROOT, "desktop", name)
        if os.path.isfile(src):
            shutil.copy(src, pkg)
    # native window host + WebView2 loader (compiled by tools/build_native.py)
    native_bin = os.path.join(ROOT, "desktop", "native", "bin")
    for name in ("WebpageStudio.exe", "WebView2Loader.dll"):
        src = os.path.join(native_bin, name)
        if os.path.isfile(src):
            shutil.copy2(src, pkg)
    shutil.copy(os.path.join(ROOT, "plugin", "mcp_server.py"), pkg)
    shutil.copy(os.path.join(ENGINE, "LICENSE"), pkg)
    copy_engine(pkg)
    return zip_dir(pkg, "webpage-studio-desktop.zip")


def build_plugin():
    pkg = os.path.join(STAGE, "webpage-studio-deepseek")
    os.makedirs(pkg)
    for name in ("mcp_server.py", "install.py"):
        shutil.copy(os.path.join(ROOT, "plugin", name), pkg)
    for name in ("manifest.json", "README.md"):
        src = os.path.join(ROOT, "plugin", name)
        if os.path.isfile(src):
            shutil.copy(src, pkg)
    shutil.copy(os.path.join(ENGINE, "LICENSE"), pkg)
    copy_engine(pkg)
    return zip_dir(pkg, "webpage-studio-deepseek.zip")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--clean", action="store_true", help="remove the staging directory afterwards")
    args = ap.parse_args(argv)

    print("Webpage Studio %s" % VERSION)
    os.makedirs(OUT, exist_ok=True)
    fresh(STAGE)

    build_skill()
    build_desktop()
    build_plugin()

    if args.clean:
        shutil.rmtree(STAGE, ignore_errors=True)
    print("done -> %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
