#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Uninstall Webpage Studio Desktop.

    python uninstall.py                       # confirm interactively
    python uninstall.py --yes                 # remove app + shortcuts, keep projects
    python uninstall.py --yes --remove-projects
    python uninstall.py --dest DIR --workspace DIR

Project files are kept by default. The install folder cannot delete itself
while the hub is still running, so the actual removal is handed to a tiny
batch script that waits a moment and then runs after this process exits.
"""

import argparse
import os
import subprocess
import sys
import tempfile

APP = os.path.dirname(os.path.abspath(__file__))


def shortcut_paths():
    if os.name != "nt":
        return []
    desktop = os.path.join(os.environ.get("USERPROFILE") or os.path.expanduser("~"), "Desktop")
    programs = os.path.join(os.environ.get("APPDATA") or "", "Microsoft", "Windows",
                            "Start Menu", "Programs")
    return [os.path.join(root, "Webpage Studio.lnk")
            for root in (desktop, programs) if root]


def points_at(path, dest):
    """Only delete shortcuts that actually refer to this install."""
    try:
        data = open(path, "rb").read()
    except OSError:
        return False
    variants = (dest.encode("utf-8"), dest.encode("utf-16-le", "ignore"))
    return any(v and v in data for v in variants)


def remove_shortcuts(dest, quiet=False):
    removed = []
    for path in shortcut_paths():
        if not os.path.isfile(path):
            continue
        if not points_at(path, dest):
            continue
        try:
            os.remove(path)
            removed.append(path)
        except OSError as exc:
            if not quiet:
                print("could not remove %s: %s" % (path, exc))
    return removed


def schedule_removal(paths):
    """Write a delayed batch that deletes what is still in use right now."""
    lines = ["@echo off", 'ping -n 3 127.0.0.1 >nul']
    for path in paths:
        if path:
            lines.append('if exist "%s" rmdir /s /q "%s"' % (path, path))
    # delete this script last, after it has finished reading itself
    script = os.path.join(tempfile.gettempdir(), "webpage-studio-uninstall.cmd")
    with open(script, "w", encoding="ascii", newline="") as fh:
        fh.write("\r\n".join(lines) + "\r\n")
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0  # detached, new group
    subprocess.Popen(["cmd", "/c", script], stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=flags)
    return script


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default=APP)
    ap.add_argument("--workspace", default=None)
    ap.add_argument("--remove-projects", action="store_true")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--from-hub", action="store_true")
    args = ap.parse_args()

    dest = os.path.abspath(os.path.expanduser(args.dest))
    workspace = os.path.abspath(os.path.expanduser(
        args.workspace or os.path.join(os.path.expanduser("~"), "WebpageStudio")))

    print("Webpage Studio 卸载")
    print("  程序目录: %s" % dest)
    print("  项目目录: %s%s" % (workspace, "（将一并删除）" if args.remove_projects else "（保留）"))
    if not args.yes and sys.stdin is not None and sys.stdin.isatty():
        answer = input("  确认卸载？输入 yes 继续: ").strip().lower()
        if answer != "yes":
            print("  已取消")
            return 0

    removed = remove_shortcuts(dest)
    for path in removed:
        print("  已移除快捷方式: %s" % path)

    try:
        import mcp_setup
        for item in mcp_setup.remove(os.path.join(dest, "mcp_server.py")):
            if item.get("removed"):
                print("  已清理 MCP 配置: %s" % item["path"])
    except Exception as exc:  # never block uninstall on config cleanup
        print("  MCP 配置未清理: %s" % exc)

    targets = [dest]
    if args.remove_projects:
        targets.append(workspace)
    schedule_removal(targets)
    print("  程序文件将在窗口关闭后删除。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
