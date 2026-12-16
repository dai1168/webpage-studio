#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the macOS and Linux desktop packages (stdlib only).

    python tools/build_platform.py              # both -> out/
    python tools/build_platform.py --target macos
    python tools/build_platform.py --target linux

Outputs:

    out/webpage-studio-desktop-macos.zip   macOS desktop package (+ installer .command)
    out/webpage-studio-desktop-linux.zip   Linux desktop package (+ install.sh)

Both packages share the desktop layout (hub.py, install.py, uninstall.py,
mcp_setup.py, mcp_server.py, engine/) and install into a per-user directory
with the system Python 3.8+; there is no bundled runtime or compiled native
window on these platforms. The in-app updater downloads the matching platform
asset by name and merges it over the install folder, so keep the layout in
sync with `tools/build.py`'s desktop package (minus the Windows binaries).
"""

import argparse
import os
import shutil
import stat
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DESKTOP = os.path.join(ROOT, "desktop")
ENGINE = os.path.join(ROOT, "engine")
PLUGIN = os.path.join(ROOT, "plugin")
OUT = os.path.join(ROOT, "out")
STAGE = os.path.join(ROOT, ".stage-platform")
PKG_NAME = "webpage-studio-desktop"

IGNORE = shutil.ignore_patterns(
    "__pycache__", "*.pyc", ".git", "dist", "out", ".stage",
    "*.zip", "*.tmp", ".DS_Store", "node_modules",
)

INSTALL_COMMAND = """#!/bin/sh
# Webpage Studio installer for macOS - double-click this file in Finder.
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "Webpage Studio needs Python 3.8+ (macOS: run 'xcode-select --install', or install from python.org)."
  echo "需要 Python 3.8 或更高版本。"
  echo; printf "Press Enter to close..."; read -r _
  exit 1
fi
"$PY" install.py --yes --force --launch "$@"
status=$?
if [ "$status" -ne 0 ]; then
  echo
  echo "安装未完成 / installation failed (exit $status)"
  printf "Press Enter to close..."; read -r _
  exit "$status"
fi
echo
echo "已安装：~/Applications/Webpage Studio.app"
printf "Press Enter to close..."; read -r _
exit 0
"""

INSTALL_SH = """#!/bin/sh
# Webpage Studio installer for Linux - run: ./install.sh
set -e
cd "$(dirname "$0")"
if command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "Webpage Studio needs Python 3.8+ (for example: sudo apt install python3)." >&2
  exit 1
fi
exec "$PY" install.py --yes --force --launch "$@"
"""

README_TXT = """Webpage Studio Desktop
======================

macOS
  1. 双击 "Install Webpage Studio.command"（首次若被系统拦截：右键 → 打开）。
  2. 安装到 ~/Library/Application Support/WebpageStudio，并在 ~/Applications 生成 Webpage Studio.app。
  3. 需要系统自带或已安装的 Python 3.8+；在应用菜单或启动台打开 Webpage Studio。

Linux
  1. 在终端运行 ./install.sh
  2. 安装到 ~/.local/share/webpage-studio，并写入应用菜单入口 webpage-studio.desktop。
  3. 需要 python3（3.8+）；有 Chrome/Chromium 时用独立应用窗口，否则用默认浏览器打开。

English
  macOS: double-click "Install Webpage Studio.command" (right-click -> Open if Gatekeeper blocks it).
  Linux: run ./install.sh in a terminal.
  Both need Python 3.8+. The app installs per-user, creates an app launcher, writes the MCP config
  and supports in-app updates from http://127.0.0.1:5273.
"""

FILES = ("hub.py", "install.py", "uninstall.py", "mcp_setup.py")


def version():
    with open(os.path.join(ENGINE, "VERSION"), encoding="utf-8") as fh:
        return fh.read().strip()


def copy_engine(target):
    dest = os.path.join(target, "engine")
    shutil.copytree(ENGINE, dest, ignore=IGNORE)
    installer = os.path.join(dest, "install.py")
    if os.path.isfile(installer):
        os.remove(installer)
    return dest


def stage(target):
    pkg = os.path.join(STAGE, PKG_NAME)
    if os.path.isdir(STAGE):
        shutil.rmtree(STAGE)
    os.makedirs(pkg)
    for name in FILES:
        src = os.path.join(DESKTOP, name)
        if not os.path.isfile(src):
            raise SystemExit("missing desktop file: %s" % name)
        shutil.copy2(src, os.path.join(pkg, name))
    shutil.copy2(os.path.join(PLUGIN, "mcp_server.py"), os.path.join(pkg, "mcp_server.py"))
    shutil.copy2(os.path.join(ENGINE, "LICENSE"), os.path.join(pkg, "LICENSE"))
    copy_engine(pkg)
    if target == "macos":
        with open(os.path.join(pkg, "Install Webpage Studio.command"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(INSTALL_COMMAND)
        os.chmod(os.path.join(pkg, "Install Webpage Studio.command"), 0o755)
    else:
        with open(os.path.join(pkg, "install.sh"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(INSTALL_SH)
        os.chmod(os.path.join(pkg, "install.sh"), 0o755)
    with open(os.path.join(pkg, "README.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(README_TXT)
    return pkg


def zip_package(pkg, name):
    """Zip a folder and preserve POSIX permission bits (unzip restores +x)."""
    target = os.path.join(OUT, name)
    os.makedirs(OUT, exist_ok=True)
    base = os.path.dirname(pkg)
    count = 0
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(pkg):
            dirs.sort()
            for fname in sorted(files):
                full = os.path.join(root, fname)
                rel = os.path.relpath(full, base).replace(os.sep, "/")
                stamp = time.localtime(os.path.getmtime(full))[:6]
                if stamp[0] < 1980:
                    stamp = (1980, 1, 1, 0, 0, 0)
                info = zipfile.ZipInfo(rel, date_time=stamp)
                info.compress_type = zipfile.ZIP_DEFLATED
                mode = stat.S_IMODE(os.stat(full).st_mode) or 0o644
                if fname.endswith((".sh", ".command")):
                    mode |= 0o755
                # exec bit is what unzip/Archive Utility care about on macOS/Linux
                info.external_attr = ((stat.S_IFREG | mode) & 0xFFFF) << 16
                info.create_system = 3  # Unix, so external_attr is honoured
                with open(full, "rb") as fh:
                    zf.writestr(info, fh.read())
                count += 1
    print("  %-42s %5d KB (%d files)" % (name, os.path.getsize(target) // 1024, count))
    return target


def verify(path, target):
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        want = [
            PKG_NAME + "/hub.py",
            PKG_NAME + "/install.py",
            PKG_NAME + "/uninstall.py",
            PKG_NAME + "/mcp_server.py",
            PKG_NAME + "/engine/VERSION",
        ]
        for item in want:
            if item not in names:
                raise SystemExit("%s: missing %s" % (os.path.basename(path), item))
        if any(n.lower().endswith((".exe", ".dll")) for n in names):
            raise SystemExit("%s: unexpected Windows binaries" % os.path.basename(path))
        launcher = PKG_NAME + ("/Install Webpage Studio.command" if target == "macos" else "/install.sh")
        info = zf.getinfo(launcher)
        mode = (info.external_attr >> 16) & 0o777
        if not (mode & 0o111):
            raise SystemExit("%s: installer script is not executable in the zip (mode %o)" % (os.path.basename(path), mode))
        ver = zf.read(PKG_NAME + "/engine/VERSION").decode("utf-8").strip()
        if ver != version():
            raise SystemExit("%s: engine/VERSION mismatch" % os.path.basename(path))


def main(argv=None):
    ap = argparse.ArgumentParser(description="build the macOS / Linux desktop packages")
    ap.add_argument("--target", choices=("macos", "linux", "all"), default="all")
    args = ap.parse_args(argv)
    targets = ["macos", "linux"] if args.target == "all" else [args.target]
    print("Webpage Studio %s — platform desktop packages" % version())
    built = []
    for target in targets:
        pkg = stage(target)
        name = "webpage-studio-desktop-%s.zip" % target
        path = zip_package(pkg, name)
        verify(path, target)
        built.append(path)
    shutil.rmtree(STAGE, ignore_errors=True)
    print("done -> %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
