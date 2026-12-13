#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Install Webpage Studio Desktop for the current user (no admin needed).

    python install.py --yes                 # install to the default location
    python install.py --dest DIR --yes
    python install.py --yes --workspace DIR

Creates a launcher next to the app and prints how to start it. The hub itself
uses only the Python standard library.
"""

import argparse
import os
import shutil
import sys
import tempfile

APP = os.path.dirname(os.path.abspath(__file__))
NAME = "WebpageStudio"


def default_dest():
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, NAME)
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~"), "Library", "Application Support", NAME)
    return os.path.join(os.path.expanduser("~"), ".local", "share", "webpage-studio")


def write_launchers(dest, workspace):
    python = sys.executable
    hub = os.path.join(dest, "hub.py")
    args = '--open --workspace "%s"' % workspace
    if os.name == "nt":
        with open(os.path.join(dest, "Start Webpage Studio.cmd"), "w", encoding="utf-8") as fh:
            fh.write('@echo off\r\ncd /d "%%~dp0"\r\n"%s" "%s" %s\r\n' % (python, hub, args))
    else:
        path = os.path.join(dest, "start.sh")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write('#!/bin/sh\ncd "$(dirname "$0")"\nexec "%s" "%s" %s\n' % (python, hub, args))
        os.chmod(path, 0o755)


def _updater():
    """Import the engine's update checker without requiring it for normal installs."""
    scripts = os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine", "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import update_check  # noqa: E402
    return update_check


def check_for_update(repo=None):
    try:
        updater = _updater()
        result = updater.check(repo=repo, force=True)
    except Exception as exc:
        return {"ok": False, "error": str(exc), "hasUpdate": False}
    print(updater.summary(result))
    if result.get("ok") and result.get("hasUpdate"):
        print("  release: %s" % result.get("url"))
    return result


def upgrade(kind, repo=None, dest=None):
    """Download the latest release asset for this package and reinstall it."""
    try:
        updater = _updater()
        result = updater.check(repo=repo, force=True)
    except Exception as exc:
        print("update check failed: %s" % exc)
        return 1
    if not result.get("ok"):
        print("update check failed: %s" % result.get("error"))
        return 1
    if not result.get("hasUpdate"):
        print("already up to date (%s)" % result.get("current"))
        return 0
    asset = updater.pick_asset(result, kind)
    if not asset:
        print("release v%s has no %s asset; open %s" % (result.get("latest"), kind, result.get("url")))
        return 1
    tmpdir = tempfile.mkdtemp(prefix="ws-upgrade-")
    zip_path = os.path.join(tmpdir, asset["name"])
    print("downloading v%s ..." % result.get("latest"))
    try:
        updater.download(asset["url"], zip_path)
    except Exception as exc:
        print("download failed: %s" % exc)
        return 1
    import zipfile
    out = os.path.join(tmpdir, "pkg")
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(out)
    roots = [os.path.join(out, d) for d in os.listdir(out) if os.path.isdir(os.path.join(out, d))]
    root = roots[0] if roots else out
    installer = os.path.join(root, "install.py")
    if not os.path.isfile(installer):
        print("downloaded package has no install.py")
        return 1
    cmd = [sys.executable, installer, "--yes", "--force"]
    if dest:
        cmd += ["--dest", dest]
    print("reinstalling into %s" % (dest or "the default location"))
    import subprocess
    return subprocess.call(cmd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default=default_dest())
    ap.add_argument("--workspace", default=os.path.join(os.path.expanduser("~"), "WebpageStudio"))
    ap.add_argument("--yes", action="store_true", help="non-interactive")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--check-update", action="store_true", help="only check GitHub for a newer release")
    ap.add_argument("--upgrade", action="store_true", help="download the latest release and reinstall")
    ap.add_argument("--repo", default=None, help="owner/name, defaults to WEBPAGE_STUDIO_REPO")
    args = ap.parse_args()

    if args.check_update:
        return check_for_update(args.repo)
    if args.upgrade:
        return upgrade('desktop', args.repo, os.path.abspath(os.path.expanduser(args.dest)))
    dest = os.path.abspath(os.path.expanduser(args.dest))
    workspace = os.path.abspath(os.path.expanduser(args.workspace))
    if os.path.exists(dest) and not args.force:
        print("already installed at %s (use --force to reinstall)" % dest)
    else:
        if os.path.exists(dest):
            stash = dest + ".old-%d" % int(__import__("time").time())
            shutil.move(dest, stash)
            print("moved previous install to %s" % stash)
        tmp = tempfile.mkdtemp()
        target = os.path.join(tmp, NAME)
        shutil.copytree(APP, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        try:
            shutil.move(target, dest)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        print("installed: %s" % dest)

    os.makedirs(workspace, exist_ok=True)
    write_launchers(dest, workspace)
    print("workspace: %s" % workspace)
    print("start:     %s" % ("Start Webpage Studio.cmd" if os.name == "nt" else "start.sh"))
    print("manual:    %s %s --open" % (sys.executable, os.path.join(dest, "hub.py")))
    print("agent:     %s %s" % (sys.executable, os.path.join(dest, "mcp_server.py")))


if __name__ == "__main__":
    main()
