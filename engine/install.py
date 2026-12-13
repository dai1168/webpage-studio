#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Install this skill into an agent's skills directory.

    python install.py --yes
    python install.py --target "C:/Users/me/.workbuddy/skills" --yes
    python install.py --target ./.workbuddy/skills --yes --force
"""

import argparse
import os
import shutil
import tempfile

SRC = os.path.dirname(os.path.abspath(__file__))
NAME = "webpage-studio"


def default_target():
    return os.path.join(os.path.expanduser("~"), ".workbuddy", "skills")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default=default_target())
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    target = os.path.abspath(os.path.expanduser(args.target))
    dest = os.path.join(target, NAME)
    if os.path.exists(dest) and not args.force:
        print("already installed: %s (use --force to overwrite)" % dest)
        print("skill file: %s" % os.path.join(dest, "SKILL.md"))
        return
    os.makedirs(target, exist_ok=True)
    tmp = tempfile.mkdtemp()
    payload = os.path.join(tmp, NAME)
    shutil.copytree(SRC, payload, ignore=shutil.ignore_patterns(
        "__pycache__", "*.pyc", "dist", ".git", "*.zip"))
    if os.path.exists(dest):
        shutil.rmtree(dest)
    shutil.move(payload, dest)
    shutil.rmtree(tmp, ignore_errors=True)
    print("installed: %s" % dest)
    print("restart the agent session, then ask: 帮我做一个落地页")


if __name__ == "__main__":
    main()
