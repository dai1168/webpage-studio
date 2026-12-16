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
import json
import os
import plistlib
import shutil
import struct
import subprocess
import sys
import tempfile

APP = os.path.dirname(os.path.abspath(__file__))
NAME = "WebpageStudio"
MAC_APP_NAME = "Webpage Studio.app"
LINUX_DESKTOP_NAME = "webpage-studio.desktop"


def default_dest():
    if os.name == "nt":
        # Prefer a roomy non-system drive: the app ships its own Python runtime
        # and should not fight for space on C:.
        for drive in ("D:", "E:", "F:"):
            if os.path.isdir(drive + os.sep):
                return os.path.join(drive + os.sep, "WorkBuddy", NAME)
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, NAME)
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~"), "Library", "Application Support", NAME)
    return os.path.join(os.path.expanduser("~"), ".local", "share", "webpage-studio")


def default_workspace(dest):
    """Reuse the workspace already recorded next to the app, then WEBPAGE_STUDIO_HOME,
    then a legacy ~/WebpageStudio folder with projects, else stay next to the app."""
    saved = os.path.join(dest, ".workspace")
    value = ""
    try:
        if os.path.isfile(saved):
            with open(saved, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            value = lines[0].strip() if lines else ""
    except OSError:
        value = ""
    if value:
        return os.path.abspath(os.path.expanduser(value))
    env = os.environ.get("WEBPAGE_STUDIO_HOME")
    if env:
        return os.path.abspath(os.path.expanduser(env))
    legacy = os.path.join(os.path.expanduser("~"), "WebpageStudio")
    try:
        if os.path.isdir(legacy) and os.listdir(legacy):
            return legacy
    except OSError:
        pass
    return os.path.join(dest, "workspace")


def shortcut_script(target, args, workdir, icon):
    ps = r"""
$ErrorActionPreference = 'Stop'
$shell = New-Object -ComObject WScript.Shell
$dirs = @(
  [Environment]::GetFolderPath('Desktop'),
  [Environment]::GetFolderPath('Programs')
)
foreach ($dir in $dirs) {
  if ([string]::IsNullOrEmpty($dir)) { continue }
  $lnk = Join-Path $dir 'Webpage Studio.lnk'
  $s = $shell.CreateShortcut($lnk)
  $s.TargetPath = '%(target)s'
  $s.Arguments = '%(args)s'
  $s.WorkingDirectory = '%(workdir)s'
  $s.IconLocation = '%(icon)s'
  $s.Description = 'Webpage Studio'
  $s.Save()
  Write-Output $lnk
}
"""
    def q(value):
        return str(value).replace("'", "''")
    return ps % {"target": q(target), "args": q(args), "workdir": q(workdir), "icon": q(icon)}


def app_version(dest):
    for rel in (("engine", "VERSION"), ("VERSION",)):
        try:
            with open(os.path.join(dest, *rel), encoding="utf-8") as fh:
                value = fh.read().strip()
            if value:
                return value
        except OSError:
            continue
    return "0.0.0"


def icon_pngs(dest):
    """PNG frames embedded in engine/assets/app.ico, keyed by pixel width."""
    path = os.path.join(dest, "engine", "assets", "app.ico")
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return {}
    if len(data) < 6 or data[:4] != b"\x00\x00\x01\x00":
        return {}
    count = struct.unpack("<H", data[4:6])[0]
    out = {}
    for i in range(count):
        off = 6 + i * 16
        if off + 16 > len(data):
            break
        w, _h, _cc, _res, _planes, _bpp, size, img_off = struct.unpack("<BBBBHHII", data[off:off + 16])
        blob = data[img_off:img_off + size]
        if blob[:8] == b"\x89PNG\r\n\x1a\n":
            out[w or 256] = blob
    return out


def icon_png(dest, size=256):
    frames = icon_pngs(dest)
    if not frames:
        return None
    return frames.get(size) or frames[max(frames)]


def icon_icns(dest):
    """Build an .icns container from the ICO's PNG frames (stdlib only)."""
    frames = icon_pngs(dest)
    body = b""
    for size, kind in ((16, b"icp4"), (32, b"icp5"), (64, b"icp6"), (128, b"ic07"), (256, b"ic08")):
        blob = frames.get(size)
        if blob:
            body += kind + struct.pack(">I", len(blob) + 8) + blob
    if not body:
        return None
    return b"icns" + struct.pack(">I", len(body) + 8) + body


def macos_app_path(dest, apps_dir=None):
    root = apps_dir or os.path.join(os.path.expanduser("~"), "Applications")
    return os.path.join(root, MAC_APP_NAME)


def macos_launcher_script(dest, python=None):
    def q(value):
        return "'" + str(value).replace("'", "'\\''") + "'"
    return (
        "#!/bin/sh\n"
        "# Webpage Studio launcher (generated by install.py)\n"
        "HUB=" + q(os.path.join(dest, "hub.py")) + "\n"
        "PY=" + q(python or sys.executable) + "\n"
        'if [ ! -x "$PY" ]; then PY="$(command -v python3 || command -v python)"; fi\n'
        'exec "$PY" "$HUB" --open "$@"\n'
    )


def write_macos_app(dest, python=None, apps_dir=None, version=None):
    """Create ~/Applications/Webpage Studio.app: a thin bundle that runs hub.py.

    The bundle only holds Info.plist, an .icns icon and a shell launcher, so
    in-app updates can replace files inside `dest` without touching (and
    invalidating) the signed app bundle.
    """
    app = macos_app_path(dest, apps_dir)
    contents = os.path.join(app, "Contents")
    macos_dir = os.path.join(contents, "MacOS")
    res_dir = os.path.join(contents, "Resources")
    os.makedirs(macos_dir, exist_ok=True)
    os.makedirs(res_dir, exist_ok=True)
    exe = os.path.join(macos_dir, "WebpageStudio")
    with open(exe, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(macos_launcher_script(dest, python))
    os.chmod(exe, 0o755)
    ver = version or app_version(dest)
    info = {
        "CFBundleName": "Webpage Studio",
        "CFBundleDisplayName": "Webpage Studio",
        "CFBundleIdentifier": "com.dai1168.webpage-studio",
        "CFBundleExecutable": "WebpageStudio",
        "CFBundleIconFile": "AppIcon",
        "CFBundlePackageType": "APPL",
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleShortVersionString": ver,
        "CFBundleVersion": ver,
        "LSMinimumSystemVersion": "11.0",
        "NSHighResolutionCapable": True,
    }
    with open(os.path.join(contents, "Info.plist"), "wb") as fh:
        plistlib.dump(info, fh)
    with open(os.path.join(contents, "PkgInfo"), "w", encoding="ascii", newline="") as fh:
        fh.write("APPL????")
    icns = icon_icns(dest)
    if icns:
        with open(os.path.join(res_dir, "AppIcon.icns"), "wb") as fh:
            fh.write(icns)
    return app


def linux_desktop_path(apps_dir=None):
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(apps_dir or os.path.join(base, "applications"), LINUX_DESKTOP_NAME)


def linux_icon_path(icon_dir=None):
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    root = icon_dir or os.path.join(base, "icons", "hicolor", "256x256", "apps")
    return os.path.join(root, "webpage-studio.png")


def write_linux_desktop(dest, python=None, apps_dir=None, icon_dir=None):
    """Write the freedesktop application entry and its icon."""
    desktop = linux_desktop_path(apps_dir)
    os.makedirs(os.path.dirname(desktop), exist_ok=True)
    start = os.path.join(dest, "start.sh")
    icon = linux_icon_path(icon_dir)
    blob = icon_png(dest, 256)
    if blob:
        os.makedirs(os.path.dirname(icon), exist_ok=True)
        with open(icon, "wb") as fh:
            fh.write(blob)
        icon_value = icon
    else:
        icon_value = os.path.join(dest, "engine", "assets", "app.ico")
    content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Version=1.0\n"
        "Name=Webpage Studio\n"
        "Comment=Local visual website builder with AI/MCP support\n"
        'Exec="%s"\n'
        "Icon=%s\n"
        "Terminal=false\n"
        "Categories=Development;WebDevelopment;\n"
        "StartupNotify=true\n"
    ) % (start, icon_value)
    with open(desktop, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)
    try:
        os.chmod(desktop, 0o755)
    except OSError:
        pass
    return desktop


def launch_app(dest, python=None):
    """Start the installed app in the background (used by installer scripts)."""
    if os.name == "nt":
        native = os.path.join(dest, "WebpageStudio.exe")
        if os.path.isfile(native):
            subprocess.Popen([native], cwd=dest, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=0x00000008 | 0x00000200, close_fds=True)
            return True
    if sys.platform == "darwin":
        app = macos_app_path(dest)
        if os.path.isdir(app):
            subprocess.Popen(["open", app], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    start = os.path.join(dest, "start.sh")
    if os.path.isfile(start):
        subprocess.Popen([start], cwd=dest, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True, close_fds=True)
        return True
    return False


def create_shortcuts(dest, python, workspace):
    """Desktop / app-menu entries pointing at the installed app."""
    if os.name != "nt":
        try:
            if sys.platform == "darwin":
                return [write_macos_app(dest, python)]
            return [write_linux_desktop(dest, python)]
        except Exception as exc:
            print("shortcuts: none created (%s)" % exc)
            return []
    native = os.path.join(dest, "WebpageStudio.exe")
    if os.path.isfile(native):
        # Standalone window (WebView2) with its own icon and taskbar entry.
        exe = native
        args = ""
    else:
        # pythonw keeps the console hidden; fall back to python.exe when absent.
        exe = os.path.join(os.path.dirname(python), "pythonw.exe")
        if not os.path.isfile(exe):
            exe = python
        # The hub reads its workspace from <dest>/.workspace on every launch,
        # so shortcuts do not embed the path.
        args = '"%s" --open' % os.path.join(dest, "hub.py")
    icon = os.path.join(dest, "engine", "assets", "app.ico")
    if not os.path.isfile(icon):
        icon = exe
    script = shortcut_script(exe, args, dest, icon)
    try:
        res = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                              "-Command", script], capture_output=True, text=True)
    except Exception as exc:
        print("shortcuts: could not run PowerShell (%s)" % exc)
        return []
    made = [ln.strip() for ln in (res.stdout or "").splitlines() if ln.strip().lower().endswith(".lnk")]
    if not made:
        detail = (res.stderr or "").strip().splitlines()
        print("shortcuts: none created%s" % (": " + detail[-1] if detail else ""))
    return made


def embedded_python(dest):
    """Copy a bundled runtime next to the app and return its executable.

    The .exe installer ships python.exe in a temporary folder that disappears
    after setup finishes, so the runtime has to move into the install dir.
    """
    src = os.environ.get("WEBPAGE_STUDIO_PYTHON")
    target = os.path.join(dest, "python")
    target_exe = os.path.join(target, "python.exe")
    # Reinstall / self-upgrade over an existing install keeps its bundled
    # runtime; otherwise launchers, shortcuts and the MCP config would end up
    # pointing at whatever python happened to run install.py (possibly a
    # temporary one from an extracted package).
    if os.path.isfile(target_exe):
        return target_exe
    if not src:
        return None
    src = os.path.abspath(src)
    exe = os.path.join(src, "python.exe")
    if not os.path.isfile(exe):
        return None
    os.makedirs(target, exist_ok=True)
    for name in os.listdir(src):
        s = os.path.join(src, name)
        d = os.path.join(target, name)
        if os.path.isdir(s):
            shutil.copytree(s, d)
        else:
            shutil.copy2(s, d)
    return target_exe if os.path.isfile(target_exe) else exe


def write_launchers(dest, workspace, python=None):
    python = python or sys.executable
    hub = os.path.join(dest, "hub.py")
    # No --workspace here: hub.py reads <dest>/.workspace, so changing the
    # project folder in the app only needs that file updated.
    args = "--open"
    native = os.path.join(dest, "WebpageStudio.exe")
    if os.name == "nt":
        with open(os.path.join(dest, "Start Webpage Studio.cmd"), "w", encoding="utf-8") as fh:
            if os.path.isfile(native):
                fh.write('@echo off\r\ncd /d "%~dp0"\r\nstart "" "WebpageStudio.exe"\r\n')
            else:
                fh.write('@echo off\r\ncd /d "%%~dp0"\r\n"%s" "%s" %s\r\n' % (python, hub, args))
    else:
        path = os.path.join(dest, "start.sh")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write('#!/bin/sh\ncd "$(dirname "$0")"\nexec "%s" "%s" %s\n' % (python, hub, args))
        os.chmod(path, 0o755)


def _updater():
    """Import the engine's update checker without requiring it for normal installs."""
    here = os.path.dirname(os.path.abspath(__file__))
    # installed layout: <dest>/engine/scripts ; source checkout: <repo>/engine/scripts
    for scripts in (os.path.join(here, "engine", "scripts"),
                    os.path.join(os.path.dirname(here), "engine", "scripts")):
        if os.path.isfile(os.path.join(scripts, "update_check.py")):
            if scripts not in sys.path:
                sys.path.insert(0, scripts)
            break
    import update_check  # noqa: E402
    return update_check


def check_for_update(repo=None):
    try:
        updater = _updater()
        result = updater.check(repo=repo, force=True)
    except Exception as exc:
        print("update check failed: %s" % exc)
        return {"ok": False, "error": str(exc), "hasUpdate": False}
    print(updater.summary(result))
    if result.get("ok") and result.get("hasUpdate"):
        print("  release: %s" % result.get("url"))
    return result


def installed_version(dest):
    """Version already present in the target directory (None if not installed)."""
    for rel in (("engine", "VERSION"), ("VERSION",)):
        path = os.path.join(dest, *rel)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                return fh.read().strip()
    return None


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
    # Compare against what is installed in the target dir, not against the
    # version of the script that happens to be running (they differ when
    # --dest points at another install).
    latest = result.get("latest")
    present = installed_version(dest) if dest else result.get("current")
    if present and latest and present == latest:
        print("already up to date (%s)" % present)
        return 0
    if present:
        print("upgrading %s -> %s" % (present, latest))
    else:
        print("installing %s into %s" % (latest, dest or "the default location"))
    asset = updater.pick_asset(result, kind)
    if not asset:
        print("release v%s has no %s asset; open %s" % (result.get("latest"), kind, result.get("url")))
        return 1
    tmpdir = tempfile.mkdtemp(prefix="ws-upgrade-")
    zip_path = os.path.join(tmpdir, asset["name"])
    print("downloading v%s ..." % result.get("latest"))
    try:
        updater.download_asset(asset, zip_path, timeout=90)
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


def merge_copy(src, dest):
    """Copy src over dest without deleting anything.

    Reinstall and self-upgrade must never remove a directory: on Windows a
    running hub keeps the folder busy, and destructive removals may be blocked
    by endpoint security. Overwriting file by file is enough because the
    packages only ever add or replace files with the same names.
    """
    os.makedirs(dest, exist_ok=True)
    skip = ("__pycache__", ".git")
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in skip]
        rel = os.path.relpath(root, src)
        target_dir = dest if rel == "." else os.path.join(dest, rel)
        os.makedirs(target_dir, exist_ok=True)
        for name in files:
            if name.endswith(".pyc"):
                continue
            shutil.copy2(os.path.join(root, name), os.path.join(target_dir, name))
    return dest

def write_mcp_files(dest, python, workspace, configure_clients=True):
    """Write <dest>/mcp-config.json and merge the entry into detected clients.

    Desktop installs configure MCP automatically so an agent can drive the
    same workspace without the user copying JSON by hand. Files that are not
    valid JSON, or belong to apps that are not installed, are left alone.
    """
    mcp_path = os.path.join(dest, "mcp_server.py")
    # Embedded Python (python312._pth) starts in isolated mode and does not
    # add the script directory to sys.path, so `import mcp_setup` failed
    # silently inside the .exe installer and MCP configs were never written.
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import mcp_setup
    except Exception as exc:  # pragma: no cover - mcp_setup ships with desktop
        print("mcp:       helper missing (%s)" % exc)
        return []
    try:
        with open(os.path.join(dest, "mcp-config.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"mcpServers": {"webpage-studio": mcp_setup.entry(python, mcp_path, workspace)}},
                      fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    except OSError as exc:
        print("mcp:       could not write mcp-config.json (%s)" % exc)
    if not configure_clients:
        print("mcp:       skipped client configs (--no-mcp)")
        return []
    results = mcp_setup.configure(python, mcp_path, workspace)
    for item in results:
        if item["ok"]:
            print("mcp:       %s <- %s%s" % (item["label"], item["path"],
                                             " (new file)" if item["created"] else ""))
        else:
            print("mcp:       %s skipped: %s" % (item["label"], item["error"]))
    if any(item["ok"] for item in results):
        try:
            with open(os.path.join(dest, ".mcp-configured"), "w", encoding="utf-8") as fh:
                fh.write("%d" % sum(1 for item in results if item["ok"]))
        except OSError:
            pass
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default=default_dest())
    ap.add_argument("--workspace", default=None, help="project folder (defaults next to the app)")
    ap.add_argument("--yes", action="store_true", help="non-interactive")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--check-update", action="store_true", help="only check GitHub for a newer release")
    ap.add_argument("--upgrade", action="store_true", help="download the latest release and reinstall")
    ap.add_argument("--repo", default=None, help="owner/name, defaults to WEBPAGE_STUDIO_REPO")
    ap.add_argument("--no-shortcuts", action="store_true", help="skip desktop / start menu shortcuts")
    ap.add_argument("--no-mcp", action="store_true", help="do not write MCP config for local clients")
    ap.add_argument("--launch", action="store_true", help="open the app once installation finishes")
    args = ap.parse_args()

    if args.check_update:
        return 0 if check_for_update(args.repo).get('ok') else 1
    if args.upgrade:
        return upgrade('desktop', args.repo, os.path.abspath(os.path.expanduser(args.dest)))
    dest = os.path.abspath(os.path.expanduser(args.dest))
    workspace = os.path.abspath(os.path.expanduser(
        args.workspace or default_workspace(dest)))

    if not args.yes and sys.stdin is not None and sys.stdin.isatty():
        print("")
        print("  Webpage Studio 安装")
        print("  -------------------")
        print("")
        try:
            answer = input("  安装位置 [%s]: " % dest).strip().strip('"')
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer:
            dest = os.path.abspath(os.path.expanduser(answer))
        print("")
    if os.path.exists(dest) and not args.force:
        print("already installed at %s (use --force to reinstall)" % dest)
    else:
        merge_copy(APP, dest)
        print("installed: %s" % dest)

    os.makedirs(workspace, exist_ok=True)
    python = embedded_python(dest) or sys.executable
    try:
        with open(os.path.join(dest, ".workspace"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(workspace + "\n")
    except OSError:
        pass
    write_launchers(dest, workspace, python)
    no_shortcuts = args.no_shortcuts or bool(os.environ.get("WEBPAGE_STUDIO_NO_SHORTCUTS"))
    made = [] if no_shortcuts else create_shortcuts(dest, python, workspace)
    mcp_results = write_mcp_files(dest, python, workspace, configure_clients=not args.no_mcp)
    print("workspace: %s" % workspace)
    print("start:     %s" % ("Start Webpage Studio.cmd" if os.name == "nt" else "start.sh"))
    for lnk in made:
        print("shortcut:  %s" % lnk)
    print("manual:    %s %s --open" % (python, os.path.join(dest, "hub.py")))
    print("agent:     %s %s --workspace %s" % (python, os.path.join(dest, "mcp_server.py"), workspace))
    print("mcp:       %s" % ("wrote %d client config(s)" % sum(1 for r in mcp_results if r["ok"])
                             if mcp_results else "see mcp-config.json next to the app"))
    if args.launch:
        print("launch:    %s" % ("opened" if launch_app(dest, python) else "could not open automatically"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
