#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Webpage Studio — desktop hub.

A local project manager: create projects from the signature templates, open
any project in the visual workbench, keep the MCP config in sync with local
agent clients, and update itself from GitHub releases. Standard library only.

Every prompt (update, uninstall, remove project, connect MCP) is drawn with the
in-page dialog component — the hub never calls alert()/confirm()/prompt().

Run:  python hub.py [--workspace DIR] [--port 5273] [--open]
"""

import argparse
import json
import mimetypes
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

# pythonw.exe (the desktop shortcut) has no console, so sys.stdout/sys.stderr
# are None. Any print() or flush() below would raise AttributeError and kill
# the process before the server starts, making a double-click appear to do
# nothing. Point them at a sink so the same code works with or without a
# console. Keep this near the top, before any code can print.
if sys.stdout is None:
    try:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    except Exception:
        pass
if sys.stderr is None:
    try:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    except Exception:
        pass

APP = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(APP, "engine")
SCRIPTS = os.path.join(ENGINE, "scripts")
for _p in (SCRIPTS, APP):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    import mcp_setup  # noqa: E402
except Exception:  # pragma: no cover - helper ships with desktop
    mcp_setup = None

WORKSPACE = os.path.join(os.path.expanduser("~"), "WebpageStudio")
WORKSPACE_FILE = os.path.join(APP, ".workspace")
TEMPLATES = [
    ("blank", "空白项目", "从零开始：只有导航、一段占位文字和页脚"),
    ("landing", "产品落地页", "深色科技，适合 SaaS / AI 产品首屏与价格页"),
    ("portfolio", "个人作品集", "纸感编辑风，衬线标题与图集"),
    ("product", "实体产品发布", "大图与规格表，适合硬件、消费品"),
    ("event", "活动 / 大会", "清爽绿调，议程、讲者与票务"),
    ("form", "报名 / 收集表", "表单为主的落地页，适合报名与线索收集"),
]
RUNNING = {}
UPDATE = {"result": None, "at": 0}
UPDATE_JOB = {"running": False, "phase": "idle", "percent": 0, "message": "",
              "error": "", "latest": "", "started": 0}
APP_PROFILE = None  # set from APP in main()
REPO_URL = "https://github.com/dai1168/webpage-studio"
SERVER = None
PORT = 5273


def saved_workspace():
    """Workspace recorded next to the app (written by install.py / the app itself)."""
    try:
        if os.path.isfile(WORKSPACE_FILE):
            with open(WORKSPACE_FILE, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            if lines and lines[0].strip():
                return os.path.abspath(os.path.expanduser(lines[0].strip()))
    except OSError:
        pass
    return None


def persist_workspace(path):
    """Remember the chosen project folder so next launch / MCP / launchers agree."""
    try:
        with open(WORKSPACE_FILE, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(os.path.abspath(path) + "\n")
    except OSError:
        pass


def default_workspace():
    env = os.environ.get("WEBPAGE_STUDIO_HOME")
    if env:
        return os.path.abspath(os.path.expanduser(env))
    return os.path.join(os.path.expanduser("~"), "WebpageStudio")

# Runs after the old hub has exited: merge the downloaded package over the
# install folder, then start hub.py again. Lives in a temp directory so the
# install folder can be overwritten freely while it runs.
APPLY_HELPER = r'''# -*- coding: utf-8 -*-
"""Finish an in-app update after the old hub has exited, then relaunch it."""
import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.request


def alive(port):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/ping" % port, timeout=0.6) as r:
            return r.status == 200
    except Exception:
        return False


def copy_with_retry(src, dst, tries=60, delay=0.5):
    """Windows may still hold WebpageStudio.exe / a file for a few seconds
    after the old window closes; wait for the lock to clear instead of
    aborting half-way through an update."""
    last = None
    for _ in range(tries):
        try:
            shutil.copy2(src, dst)
            return
        except (PermissionError, OSError) as exc:
            last = exc
            time.sleep(delay)
    raise OSError("cannot overwrite %s: %s" % (dst, last))


def merge(src, dest):
    skip = {"__pycache__", ".git"}
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in skip]
        rel = os.path.relpath(root, src)
        target_dir = dest if rel == "." else os.path.join(dest, rel)
        os.makedirs(target_dir, exist_ok=True)
        for name in files:
            if name.endswith(".pyc"):
                continue
            copy_with_retry(os.path.join(root, name), os.path.join(target_dir, name))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", required=True)
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--workspace", default="")
    ap.add_argument("--port", type=int, default=5273)
    args = ap.parse_args()
    for _ in range(160):
        if not alive(args.port):
            break
        time.sleep(0.2)
    time.sleep(0.2)
    try:
        merge(args.pkg, args.dest)
    except Exception as exc:  # keep the app usable: note the problem, still relaunch
        try:
            import tempfile
            with open(os.path.join(tempfile.gettempdir(), "webpage-studio-update-error.log"), "a", encoding="utf-8") as fh:
                fh.write("%s\n" % exc)
        except Exception:
            pass
    for _ in range(160):
        if not alive(args.port):
            break
        time.sleep(0.2)
    py = sys.executable
    if os.name == "nt":
        pw = os.path.join(os.path.dirname(py), "pythonw.exe")
        if os.path.isfile(pw):
            py = pw
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0
    native = os.path.join(args.dest, "WebpageStudio.exe")
    if os.name == "nt" and os.path.isfile(native):
        # The native launcher starts hub.py itself and opens the app window.
        # Give the old window a moment to finish closing so the launcher's
        # single-instance lock is free.
        time.sleep(0.6)
        subprocess.Popen([native], cwd=args.dest, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=flags, close_fds=True)
        return
    cmd = [py, os.path.join(args.dest, "hub.py"), "--port", str(args.port)]
    if args.workspace:
        cmd += ["--workspace", args.workspace]
    subprocess.Popen(cmd, cwd=args.dest, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=flags, close_fds=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # leave a note for the next launch
        try:
            import tempfile
            with open(os.path.join(tempfile.gettempdir(), "webpage-studio-update-error.log"), "a", encoding="utf-8") as fh:
                fh.write("%s\n" % exc)
        except Exception:
            pass
'''


def browser_exe():
    """Locate a Chromium browser for app-mode windows (Edge ships with Windows)."""
    if os.name == "nt":
        roots = [os.environ.get("PROGRAMFILES(X86)") or "", os.environ.get("PROGRAMFILES") or "",
                 os.environ.get("LOCALAPPDATA") or ""]
        rels = [("Microsoft", "Edge", "Application", "msedge.exe"),
                ("Google", "Chrome", "Application", "chrome.exe")]
        for root in roots:
            for rel in rels:
                path = os.path.join(root, *rel)
                if root and os.path.isfile(path):
                    return path
        return None
    if sys.platform == "darwin":
        roots = ["/Applications", os.path.join(os.path.expanduser("~"), "Applications")]
        bundles = [("Google Chrome.app", "Google Chrome"),
                   ("Chromium.app", "Chromium"),
                   ("Microsoft Edge.app", "Microsoft Edge"),
                   ("Brave Browser.app", "Brave Browser"),
                   ("Vivaldi.app", "Vivaldi")]
        for root in roots:
            for bundle, exe in bundles:
                path = os.path.join(root, bundle, "Contents", "MacOS", exe)
                if os.path.isfile(path):
                    return path
        return None
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                 "microsoft-edge", "microsoft-edge-stable", "brave-browser", "vivaldi"):
        found = shutil.which(name)
        if found:
            return found
    return None


def open_app_window(url, profile=None):
    """Open the app window: native WebView2 launcher when installed, else
    Chromium --app mode (no tabs, no address bar) as a fallback."""
    native = os.path.join(APP, "WebpageStudio.exe")
    if os.name == "nt" and os.path.isfile(native):
        try:
            subprocess.Popen([native], cwd=APP, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=0x00000008 | 0x00000200, close_fds=True)
            return True
        except Exception:
            pass
    exe = browser_exe()
    if not exe:
        webbrowser.open(url)
        return False
    profile = profile or APP_PROFILE or os.path.join(WORKSPACE, ".app-profile")
    try:
        os.makedirs(profile, exist_ok=True)
        subprocess.Popen(
            [exe, "--app=" + url, "--user-data-dir=" + profile,
             "--no-first-run", "--no-default-browser-check",
             "--disable-features=Translate,MediaRouter",
             "--window-size=1440,940"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=0x00000008 if os.name == "nt" else 0,
            start_new_session=(os.name != "nt"),
        )
        return True
    except Exception:
        webbrowser.open(url)
        return False


def check_update(force=False):
    """Run the GitHub release check once per process (blocking, safe offline)."""
    try:
        from update_check import check  # noqa: E402
    except Exception as exc:  # pragma: no cover - engine always ships it
        return {"ok": False, "error": "updater missing: %s" % exc, "hasUpdate": False}
    try:
        result = check(force=force)
    except Exception as exc:  # never let the hub crash on network issues
        result = {"ok": False, "error": str(exc), "hasUpdate": False}
    UPDATE["result"] = result
    UPDATE["at"] = time.time()
    return result


def version():
    try:
        from update_check import current_version  # noqa: E402
        return current_version()
    except Exception:
        return "0.0.0"


def free_port(start=5273):
    for port in range(start, start + 40):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            # On Windows SO_REUSEADDR happily binds a port that is already
            # listening, which made the hub hand out the port of another
            # instance. SO_EXCLUSIVEADDRUSE is the strict Windows equivalent.
            if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            else:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("no free port")


def hub_alive(port=None):
    """Is a hub already answering on this port?"""
    try:
        url = "http://127.0.0.1:%d/api/ping" % (port or PORT)
        with urllib.request.urlopen(url, timeout=0.8) as res:
            return res.status == 200
    except Exception:
        return False


def projects():
    if not os.path.isdir(WORKSPACE):
        os.makedirs(WORKSPACE, exist_ok=True)
    out = []
    for name in sorted(os.listdir(WORKSPACE)):
        path = os.path.join(WORKSPACE, name)
        site = os.path.join(path, "site.json")
        if not os.path.isfile(site):
            continue
        try:
            with open(site, encoding="utf-8") as fh:
                data = json.load(fh)
        except (ValueError, OSError):
            continue
        pages = data.get("pages") or []
        out.append({
            "name": name,
            "path": path,
            "title": (data.get("meta") or {}).get("title") or name,
            "pages": len(pages) or 1,
            "template": data.get("_template") or "",
            "mtime": int(os.path.getmtime(site)),
            "hasDist": os.path.isfile(os.path.join(path, "dist", "index.html")),
        })
    out.sort(key=lambda p: p["mtime"], reverse=True)
    return out


def create(name, template):
    name = re.sub(r"[^\w\-\u4e00-\u9fff]+", "-", name or "").strip("-") or "site"
    if os.path.exists(os.path.join(WORKSPACE, name)):
        raise ValueError("项目已存在：%s" % name)
    cmd = [sys.executable, os.path.join(SCRIPTS, "init_project.py"), name,
           "--dir", WORKSPACE, "--template", template]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise ValueError(res.stderr.strip() or "创建失败")
    site_path = os.path.join(WORKSPACE, name, "site.json")
    with open(site_path, encoding="utf-8") as fh:
        data = json.load(fh)
    data["_template"] = template
    with open(site_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    return os.path.join(WORKSPACE, name)


def open_project(name):
    path = os.path.join(WORKSPACE, name)
    if not os.path.isfile(os.path.join(path, "site.json")):
        raise ValueError("项目不存在")
    if name in RUNNING:
        proc, url = RUNNING[name]
        if proc.poll() is None:
            return url
    port = free_port(5300 + len(RUNNING))
    proc = subprocess.Popen(
        [sys.executable, os.path.join(SCRIPTS, "workbench.py"), path,
         "--no-open", "--port", str(port)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    url = "http://127.0.0.1:%d/" % port
    ready = False
    for _ in range(80):
        try:
            with urllib.request.urlopen(url + "api/schema", timeout=0.6) as res:
                if res.status == 200:
                    ready = True
                    break
        except Exception:
            time.sleep(0.1)
    if not ready:
        proc.terminate()
        raise ValueError("工作台没能启动（端口 %d 可能被占用）" % port)
    RUNNING[name] = (proc, url)
    return url


def move_to_trash(name):
    src = os.path.join(WORKSPACE, name)
    if not os.path.isdir(src):
        raise ValueError("项目不存在")
    trash = os.path.join(WORKSPACE, ".trash")
    os.makedirs(trash, exist_ok=True)
    dest = os.path.join(trash, "%s-%d" % (name, int(time.time())))
    os.replace(src, dest)
    return dest


# ---------------------------------------------------------------------------
# Workspace location, folder picker, import, preview sidebar
# ---------------------------------------------------------------------------

def _safe_name(text):
    name = re.sub(r"[^\w\-\u4e00-\u9fff]+", "-", str(text or "")).strip("-.")
    return name or "project"


def _sync_launchers():
    """Rewrite launcher/shortcut without an embedded workspace (installed copies only)."""
    if os.environ.get("WEBPAGE_STUDIO_NO_SHORTCUTS"):
        return
    if not os.path.isdir(os.path.join(APP, "engine", "scripts")):
        return  # running from a source checkout: never touch the user's shortcuts
    try:
        import install  # lives next to hub.py in an installed copy
        install.write_launchers(APP, WORKSPACE, sys.executable)
        # Shortcuts written by older versions embed --workspace; replace
        # them so the new saved location is what a double-click uses.
        # (macOS app bundle / Linux .desktop entry are rewritten here too.)
        install.create_shortcuts(APP, sys.executable, WORKSPACE)
    except Exception:
        pass


def set_workspace(path, move=False):
    """Point the app (and the MCP server) at another project folder."""
    global WORKSPACE
    raw = str(path or "").strip().strip('"').strip("'")
    if not raw:
        raise ValueError("请填写文件夹路径")
    new = os.path.abspath(os.path.expanduser(raw))
    if os.path.isfile(new):
        raise ValueError("这是一个文件，请选择文件夹")
    if new == WORKSPACE:
        return {"ok": True, "workspace": WORKSPACE, "moved": [], "skipped": [],
                "unchanged": True}
    old = WORKSPACE
    try:
        os.makedirs(new, exist_ok=True)
    except OSError as exc:
        raise ValueError("无法创建目录：%s" % exc)
    moved, skipped = [], []
    if move and os.path.isdir(old):
        for name in sorted(os.listdir(old)):
            if name.startswith("."):
                continue
            src = os.path.join(old, name)
            if not (os.path.isdir(src) and os.path.isfile(os.path.join(src, "site.json"))):
                continue
            dest = os.path.join(new, name)
            if os.path.exists(dest):
                skipped.append({"name": name, "reason": "新位置已有同名文件夹，保留原样"})
                continue
            try:
                shutil.copytree(src, dest, ignore=shutil.ignore_patterns(
                    "__pycache__", ".git", "dist"))
                shutil.rmtree(src, ignore_errors=True)
                moved.append(name)
            except Exception as exc:  # noqa: BLE001
                skipped.append({"name": name, "reason": "%s: %s" % (type(exc).__name__, exc)})
    WORKSPACE = new
    persist_workspace(new)
    _sync_launchers()
    write_local_mcp_config()
    mcp_ok = False
    if mcp_setup is not None:
        try:
            results = mcp_setup.configure(sys.executable, os.path.join(APP, "mcp_server.py"), new)
            mcp_ok = any(r.get("ok") for r in results)
        except Exception:
            mcp_ok = False
    return {"ok": True, "workspace": WORKSPACE, "previous": old, "moved": moved,
            "skipped": skipped, "mcpUpdated": mcp_ok}


def import_projects(path):
    """Copy one project folder (or every project inside a parent folder) into the workspace."""
    raw = str(path or "").strip().strip('"').strip("'")
    if not raw:
        raise ValueError("请选择要导入的项目文件夹")
    src = os.path.abspath(os.path.expanduser(raw))
    if not os.path.isdir(src):
        raise ValueError("找不到这个文件夹：%s" % src)
    candidates = []
    if os.path.isfile(os.path.join(src, "site.json")):
        candidates = [src]
    else:
        for name in sorted(os.listdir(src)):
            if name.startswith(".") or name in ("dist", "assets", "node_modules"):
                continue
            sub = os.path.join(src, name)
            if os.path.isdir(sub) and os.path.isfile(os.path.join(sub, "site.json")):
                candidates.append(sub)
    if not candidates:
        raise ValueError("这个文件夹里没有找到项目（项目目录里需要有 site.json）")
    os.makedirs(WORKSPACE, exist_ok=True)
    imported, skipped = [], []
    for cand in candidates:
        try:
            with open(os.path.join(cand, "site.json"), encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                raise ValueError("site.json 不是 JSON 对象")
        except Exception as exc:  # noqa: BLE001
            skipped.append({"from": cand, "reason": "site.json 无法解析：%s" % exc})
            continue
        base = _safe_name(os.path.basename(cand))
        if os.path.normcase(cand) == os.path.normcase(os.path.join(WORKSPACE, base)):
            imported.append({"name": base, "from": cand, "already": True,
                             "title": (data.get("meta") or {}).get("title") or base})
            continue
        name = base
        n = 1
        while os.path.exists(os.path.join(WORKSPACE, name)):
            n += 1
            name = "%s-%d" % (base, n)
        dest = os.path.join(WORKSPACE, name)
        try:
            shutil.copytree(cand, dest, ignore=shutil.ignore_patterns(
                "__pycache__", ".git", "dist"))
            imported.append({"name": name, "from": cand, "already": False,
                             "title": (data.get("meta") or {}).get("title") or name})
        except Exception as exc:  # noqa: BLE001
            skipped.append({"from": cand, "reason": "%s: %s" % (type(exc).__name__, exc)})
    if not imported and skipped:
        raise ValueError("导入失败：%s" % skipped[0]["reason"])
    return {"ok": True, "workspace": WORKSPACE, "imported": imported, "skipped": skipped}


def _pick_folder_unix(title):
    """macOS AppleScript / Linux zenity-or-kdialog folder picker."""
    if sys.platform == "darwin":
        script = 'POSIX path of (choose folder with prompt "%s")' % str(title).replace('"', '\\"')
        try:
            res = subprocess.run(["osascript", "-e", script],
                                 capture_output=True, text=True, timeout=600)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "无法打开文件夹选择框：%s" % exc}
        err = (res.stderr or "").strip()
        if res.returncode != 0:
            if "canceled" in err.lower() or "(-128)" in err or "-128" in err:
                return {"ok": True, "path": None}
            return {"ok": False, "error": "无法打开文件夹选择框：%s" % (err or res.returncode)}
        path = (res.stdout or "").strip()
        if path.endswith("/") and path != "/":
            path = path[:-1]
        return {"ok": True, "path": path or None}
    dialog = None
    if shutil.which("zenity"):
        dialog = ["zenity", "--file-selection", "--directory", "--title=" + str(title)]
    elif shutil.which("kdialog"):
        dialog = ["kdialog", "--getexistingdirectory", os.path.expanduser("~"), "--title", str(title)]
    if not dialog:
        return {"ok": False, "error": "当前系统没有可用的文件夹选择框（缺少 zenity/kdialog），请直接填写路径"}
    try:
        res = subprocess.run(dialog, capture_output=True, text=True, timeout=600)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "无法打开文件夹选择框：%s" % exc}
    if res.returncode == 0:
        path = (res.stdout or "").strip()
        return {"ok": True, "path": path or None}
    if res.returncode in (1, 252):  # cancelled
        return {"ok": True, "path": None}
    return {"ok": False, "error": "无法打开文件夹选择框：%s" % ((res.stderr or "").strip() or res.returncode)}


def pick_folder(title="选择文件夹"):
    """Native folder picker for the hub (called from a request thread)."""
    if os.name != "nt":
        return _pick_folder_unix(title)
    try:
        import ctypes
        from ctypes import wintypes

        class BROWSEINFOW(ctypes.Structure):
            _fields_ = [
                ("hwndOwner", wintypes.HWND),
                ("pidlRoot", ctypes.c_void_p),
                # inline wchar array (LPWSTR would raise TypeError on assignment)
                ("pszDisplayName", ctypes.c_wchar * 260),
                ("lpszTitle", wintypes.LPCWSTR),
                ("ulFlags", wintypes.UINT),
                ("lpfn", ctypes.c_void_p),
                ("lParam", wintypes.LPARAM),
                ("iImage", ctypes.c_int),
            ]

        ole32 = ctypes.windll.ole32
        shell32 = ctypes.windll.shell32
        shell32.SHBrowseForFolderW.restype = ctypes.c_void_p
        shell32.SHBrowseForFolderW.argtypes = [ctypes.POINTER(BROWSEINFOW)]
        shell32.SHGetPathFromIDListW.restype = wintypes.BOOL
        shell32.SHGetPathFromIDListW.argtypes = [ctypes.c_void_p, wintypes.LPWSTR]
        ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        ole32.CoTaskMemFree.restype = None
        # A worker thread must initialise COM for the shell dialog; keep the
        # apartment alive for the duration of the modal call.
        try:
            ole32.CoInitializeEx(None, 0x2)  # COINIT_APARTMENTTHREADED
        except Exception:
            ole32.CoInitialize(None)
        try:
            info = BROWSEINFOW()
            info.lpszTitle = title
            info.ulFlags = 0x40 | 0x1 | 0x10  # NEWDIALOGSTYLE | RETURNONLYFSDIRS | EDITBOX
            pidl = shell32.SHBrowseForFolderW(ctypes.byref(info))
            if not pidl:
                return {"ok": True, "path": None}
            buf = ctypes.create_unicode_buffer(1024)
            ok = shell32.SHGetPathFromIDListW(pidl, buf)
            ole32.CoTaskMemFree(pidl)
            return {"ok": True, "path": buf.value if ok and buf.value else None}
        finally:
            try:
                ole32.CoUninitialize()
            except Exception:
                pass
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}


def ensure_dist(name, force=False):
    """Build <project>/dist on demand and return it (used by the preview sidebar)."""
    path = os.path.join(WORKSPACE, name)
    site = os.path.join(path, "site.json")
    if name.startswith(".") or not os.path.isfile(site):
        raise ValueError("项目不存在")
    dist = os.path.join(path, "dist")
    index = os.path.join(dist, "index.html")
    stamp = os.path.getmtime(site)
    for extra in ("elements.json",):
        p = os.path.join(path, extra)
        if os.path.isfile(p):
            stamp = max(stamp, os.path.getmtime(p))
    if force or not os.path.isfile(index) or os.path.getmtime(index) < stamp:
        res = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, "build.py"), path, "--export", "--quiet"],
            capture_output=True, text=True, timeout=90,
        )
        if res.returncode != 0:
            raise ValueError("生成预览失败：%s" % ((res.stderr or res.stdout or "").strip()[:200]))
    return dist


# ---------------------------------------------------------------------------
# MCP wiring
# ---------------------------------------------------------------------------

def mcp_entry():
    python = sys.executable
    mcp_path = os.path.join(APP, "mcp_server.py")
    if mcp_setup is not None:
        try:
            return mcp_setup.entry(python, mcp_path, WORKSPACE)
        except Exception:
            pass
    return {"command": python, "args": [mcp_path]}


def mcp_config_text():
    payload = {"mcpServers": {"webpage-studio": mcp_entry()}}
    return json.dumps(payload, ensure_ascii=False, indent=2)


def write_local_mcp_config():
    try:
        with open(os.path.join(APP, "mcp-config.json"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(mcp_config_text() + "\n")
    except OSError:
        pass


def mcp_state():
    mcp_path = os.path.join(APP, "mcp_server.py")
    base = {"ok": mcp_setup is not None, "alive": False, "clients": [],
            "config": mcp_config_text(), "configPath": os.path.join(APP, "mcp-config.json"),
            "workspace": WORKSPACE, "version": version()}
    if mcp_setup is None:
        base["error"] = "mcp_setup helper missing"
        return base
    try:
        hb = mcp_setup.heartbeat_state()
        base["heartbeat"] = hb
        base["alive"] = bool(hb.get("alive"))
        base["clients"] = mcp_setup.status(mcp_path)
    except Exception as exc:
        base["error"] = str(exc)
    return base


def sync_mcp_workspace():
    """Keep agent MCP entries pointing at the same folder the desktop shows.

    A mismatch used to make projects created by the agent invisible in the
    desktop app (both sides silently used different default folders).
    """
    if mcp_setup is None:
        return
    mcp_path = os.path.join(APP, "mcp_server.py")
    norm = lambda p: os.path.normcase(os.path.abspath(p))
    for target in mcp_setup.targets():
        try:
            if not os.path.isfile(target["path"]):
                continue
            srv = mcp_setup._entry_server(mcp_setup._read_config(target["path"]))
            if not srv:
                continue
            args = srv.get("args") or []
            if not args or norm(str(args[0])) != norm(mcp_path):
                continue
            cur = None
            if "--workspace" in args:
                i = args.index("--workspace")
                cur = args[i + 1] if i + 1 < len(args) else None
            elif any(str(a).startswith("--workspace=") for a in args):
                cur = next(str(a).split("=", 1)[1] for a in args if str(a).startswith("--workspace="))
            if cur is None or norm(str(cur)) != norm(WORKSPACE):
                mcp_setup.configure(sys.executable, mcp_path, WORKSPACE, only=[target["id"]])
        except Exception:
            continue


def configure_mcp_clients():
    if mcp_setup is None:
        return {"ok": False, "error": "mcp_setup helper missing", "results": [], "status": mcp_state()}
    mcp_path = os.path.join(APP, "mcp_server.py")
    write_local_mcp_config()
    results = mcp_setup.configure(sys.executable, mcp_path, WORKSPACE)
    return {"ok": True, "results": results, "status": mcp_state()}


# ---------------------------------------------------------------------------
# In-app update (download -> verify -> helper merges after exit -> relaunch)
# ---------------------------------------------------------------------------

def _set_job(**kw):
    UPDATE_JOB.update(kw)


def start_update():
    """Kick off a background update. Returns the job snapshot or an error."""
    if UPDATE_JOB.get("running"):
        return {"ok": True, "job": dict(UPDATE_JOB)}
    # Never apply what the 6h cache remembers: always resolve the latest
    # release again so a just-published version is picked up (and an older
    # cached one can never overwrite a newer install).
    result = check_update(force=True)
    if not (isinstance(result, dict) and result.get("ok")):
        return {"ok": False, "error": "检查更新失败：%s" % ((result or {}).get("error") or "网络不可用")}
    if not result.get("hasUpdate"):
        return {"ok": False, "error": "已经是最新版本"}
    try:
        from update_check import pick_asset  # noqa: E402
    except Exception as exc:
        return {"ok": False, "error": "更新组件缺失：%s" % exc}
    asset = pick_asset(result, "desktop")
    if not asset:
        return {"ok": False, "error": "这个版本没有可用的桌面更新包，请到 Release 页面下载。",
                "url": result.get("url")}
    _set_job(running=True, phase="downloading", percent=0,
             message="正在下载 v%s…" % result.get("latest"), error="",
             latest=result.get("latest") or "", started=time.time())
    threading.Thread(target=_apply_update, args=(result, asset), daemon=True).start()
    return {"ok": True, "job": dict(UPDATE_JOB)}


def _apply_update(result, asset):
    tmpdir = tempfile.mkdtemp(prefix="ws-update-")
    try:
        from update_check import download_asset  # noqa: E402
        latest = result.get("latest") or ""
        zip_path = os.path.join(tmpdir, asset.get("name") or "update.zip")
        total_hint = int(asset.get("size") or 0)

        def on_progress(done, total):
            total = total or total_hint
            if total:
                pct = max(0, min(99, int(done * 100 / total)))
                _set_job(phase="downloading", percent=pct,
                         message="正在下载 v%s… %d%%" % (latest, pct))
            else:
                _set_job(phase="downloading", message="正在下载 v%s…" % latest)

        # Prefer the Pages mirror, fall back to GitHub; retry a few times so a
        # transient 502/timeout on either source does not fail the update.
        last_exc = None
        for attempt in range(1, 4):
            try:
                if attempt > 1:
                    _set_job(phase="downloading", percent=0,
                             message="下载中断，正在重试（第 %d 次）…" % attempt)
                download_asset(asset, zip_path, timeout=90, progress=on_progress)
                last_exc = None
                break
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt < 3:
                    time.sleep(1.5 * attempt)
        if last_exc is not None:
            raise last_exc

        _set_job(phase="extracting", percent=99, message="正在校验更新包…")
        pkg = os.path.join(tmpdir, "pkg")
        with zipfile.ZipFile(zip_path) as zf:
            for name in zf.namelist():
                clean = name.replace("\\", "/")
                if clean.startswith("/") or ".." in clean.split("/"):
                    raise ValueError("更新包路径异常")
            zf.extractall(pkg)
        roots = [os.path.join(pkg, d) for d in os.listdir(pkg) if os.path.isdir(os.path.join(pkg, d))]
        root = roots[0] if roots else pkg
        hub_file = os.path.join(root, "hub.py")
        ver_file = os.path.join(root, "engine", "VERSION")
        if not (os.path.isfile(hub_file) and os.path.isfile(ver_file)):
            raise ValueError("更新包内容不完整")
        with open(ver_file, encoding="utf-8") as fh:
            got = fh.read().strip()
        if latest and got != latest:
            raise ValueError("更新包版本不匹配（%s ≠ %s）" % (got, latest))

        helper = os.path.join(tmpdir, "ws-apply-update.py")
        with open(helper, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(APPLY_HELPER)

        _set_job(running=True, phase="restarting", percent=100,
                 message="更新已就绪，正在重启应用…")
        flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0
        subprocess.Popen(
            [sys.executable, helper, "--dest", APP, "--pkg", root,
             "--workspace", WORKSPACE, "--port", str(PORT)],
            cwd=tmpdir, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, creationflags=flags, close_fds=True,
        )
        # Give the page a moment to observe the "restarting" phase, then step
        # aside: the helper waits for this process to exit before merging.
        time.sleep(1.6)
        _set_job(running=False)
        if SERVER is not None:
            SERVER.shutdown()
        else:
            os._exit(0)
    except Exception as exc:
        _set_job(running=False, phase="error", error="%s: %s" % (type(exc).__name__, exc),
                 message="更新失败")


HUB_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Webpage Studio</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%20256%20256%22%20width%3D%22256%22%20height%3D%22256%22%20role%3D%22img%22%20aria-label%3D%22Webpage%20Studio%22%3E%20%20%20%3Cdefs%3E%20%20%20%20%20%3ClinearGradient%20id%3D%22ws%22%20x1%3D%220%22%20y1%3D%220%22%20x2%3D%221%22%20y2%3D%221%22%20gradientTransform%3D%22rotate%288%20.5%20.5%29%22%3E%20%20%20%20%20%20%20%3Cstop%20offset%3D%220%22%20stop-color%3D%22%235b6cff%22%2F%3E%20%20%20%20%20%20%20%3Cstop%20offset%3D%220.6%22%20stop-color%3D%22%238f5bff%22%2F%3E%20%20%20%20%20%20%20%3Cstop%20offset%3D%221%22%20stop-color%3D%22%23ff7ac2%22%2F%3E%20%20%20%20%20%3C%2FlinearGradient%3E%20%20%20%3C%2Fdefs%3E%20%20%20%3Crect%20x%3D%220%22%20y%3D%220%22%20width%3D%22256%22%20height%3D%22256%22%20rx%3D%2256%22%20fill%3D%22url%28%23ws%29%22%2F%3E%20%20%20%3Crect%20x%3D%2272%22%20y%3D%2272%22%20width%3D%22112%22%20height%3D%22112%22%20fill%3D%22none%22%20stroke%3D%22%23ffffff%22%20stroke-width%3D%2211%22%2F%3E%20%20%20%3Crect%20x%3D%2272%22%20y%3D%2272%22%20width%3D%2256%22%20height%3D%22112%22%20fill%3D%22%23ffffff%22%2F%3E%20%3C%2Fsvg%3E%20">
<style>
:root{--bg:#f3f3f6;--panel:#fff;--line:#e4e4ea;--ink:#17181f;--muted:#70727f;--accent:#5b6cff}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;font:14px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:var(--bg);color:var(--ink)}
header{display:flex;align-items:center;gap:10px;padding:14px 28px;background:var(--panel);border-bottom:1px solid var(--line);flex-wrap:wrap;position:sticky;top:0;z-index:40;transition:box-shadow .15s ease}
body.scrolled header{box-shadow:0 10px 26px -20px rgba(20,22,40,.5)}
.ver{font-size:10.5px;padding:2px 7px;border-radius:99px;background:#ececf3;color:var(--muted)}
.upd{padding:5px 11px;border:1px solid var(--line);background:#fff;border-radius:7px;font-size:11.5px;cursor:pointer}
.upd.on{border-color:var(--accent);color:var(--accent);background:#eef0ff}
.upd:disabled{opacity:.6;cursor:default}
.gh{font-size:11.5px;color:var(--muted);text-decoration:none;padding:5px 8px;border:1px solid var(--line);border-radius:7px;background:#fff}
.gh:hover{color:var(--accent);border-color:var(--accent)}
.uninst{padding:5px 11px;border:1px solid var(--line);background:#fff;border-radius:7px;font-size:11.5px;color:var(--muted);cursor:pointer}
.uninst:hover{border-color:#d06a6a;color:#b23c3c}
.logo{width:32px;height:32px;border-radius:9px;display:grid;place-items:center;color:#fff;background:linear-gradient(150deg,#5b6cff,#8f5bff 60%,#ff7ac2)}
h1{font-size:16px;margin:0;letter-spacing:-.01em}
header small{color:var(--muted);margin-left:auto;font-size:11px}
main{max-width:1120px;margin:0 auto;padding:28px}
h2{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin:26px 0 12px}
.templates{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.tpl{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:18px;cursor:pointer;transition:.15s}
.tpl:hover{border-color:var(--accent);transform:translateY(-2px);box-shadow:0 18px 34px -26px rgba(20,22,40,.5)}
.tpl b{font-size:14px}.tpl p{margin:6px 0 12px;color:var(--muted);font-size:12px;line-height:1.6}
.tpl button{width:100%;padding:7px;border:0;border-radius:8px;background:var(--accent);color:#fff;font-size:12px;cursor:pointer}
.new{padding:6px 13px;border:1px solid var(--accent);background:var(--accent);color:#fff;border-radius:8px;font-size:12px;cursor:pointer}
.new:hover{filter:brightness(1.06)}
.studio-wrap{position:fixed;inset:0;background:var(--bg);z-index:50}
.studio-wrap[hidden]{display:none}
.studio-wrap iframe{width:100%;height:100%;border:0;display:block;background:#fff}
body.in-studio{overflow:hidden}
.projects{display:grid;gap:8px}
.project{display:flex;align-items:center;gap:12px;background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.project b{font-size:13px}.project small{color:var(--muted);font-size:11px}
.project .grow{flex:1;min-width:0}
.project a,.project button{padding:5px 10px;border-radius:7px;font-size:11.5px;border:1px solid var(--line);background:#fff;color:var(--ink);text-decoration:none;cursor:pointer}
.project button.danger{color:#c33}
.empty{color:var(--muted);font-size:12px;padding:22px;text-align:center;border:1px dashed var(--line);border-radius:10px}
.agent{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px}
.agent p{color:var(--muted);font-size:12px;margin:0 0 8px}
.agent textarea{width:100%;height:150px;font:11px/1.6 Consolas,monospace;border:1px solid var(--line);border-radius:8px;padding:10px;resize:vertical}
.agent .row{display:flex;gap:8px;margin-top:8px;flex-wrap:wrap}
.agent button{padding:6px 12px;border:1px solid var(--line);background:#fff;border-radius:7px;font-size:11.5px;cursor:pointer}
.agent button:hover{border-color:var(--accent);color:var(--accent)}
.agent button.primary{border-color:var(--accent);background:var(--accent);color:#fff}
.agent button.primary:hover{filter:brightness(1.06);color:#fff}
.mcp-line{font-size:12px;color:var(--muted);margin:0 0 10px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.pill{padding:3px 10px;border-radius:99px;font-size:11px;border:1px solid var(--line);background:#fff;cursor:pointer;white-space:nowrap;display:inline-flex;align-items:center;gap:6px;color:var(--muted);font-family:inherit}
.pill::before{content:"";width:6px;height:6px;border-radius:50%;background:#b9bccb;flex:none}
.pill.ok{color:#1d7a4a;border-color:#bfe3cf;background:#f0faf4}
.pill.ok::before{background:#2fae6e}
.pill.warn{color:#9a5b12;border-color:#f0d9b5;background:#fff8ec}
.pill.warn::before{background:#f0a030}
.pill:hover{filter:brightness(.98)}
.toast{position:fixed;inset:auto;bottom:22px;left:50%;transform:translateX(-50%);margin:0;border:0;overflow:visible;background:#1b1d27;color:#fff;padding:8px 14px;border-radius:8px;font-size:12px;line-height:1.5;box-shadow:0 10px 30px -12px rgba(10,12,30,.55);opacity:0;transition:opacity .2s;pointer-events:none;z-index:120;max-width:80vw;width:fit-content}
.toast.on{opacity:1}
dialog{border:0;border-radius:16px;padding:0;box-shadow:0 40px 90px -30px rgba(10,12,30,.55),0 0 0 1px rgba(15,18,40,.06);width:min(460px,92vw);background:#fff;color:var(--ink);font:13px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}
dialog::backdrop{background:rgba(18,20,38,.42);backdrop-filter:blur(2px)}
dialog form{padding:20px 22px;display:grid;gap:10px}
dialog input:not([type=checkbox]),dialog select{padding:8px 10px;border:1px solid var(--line);border-radius:7px;font:inherit;background:#fff}
dialog .lab{display:grid;gap:6px;font-size:12px;color:var(--muted)}
dialog .hint{font-size:12px;color:var(--muted)}
dialog menu{display:flex;justify-content:flex-end;gap:8px;margin:6px 0 0;padding:0}
dialog menu button{padding:7px 14px;border-radius:7px;border:1px solid var(--line);background:#fff;cursor:pointer;font:inherit}
dialog menu button.primary{background:var(--accent);color:#fff;border-color:var(--accent)}
.modal{width:min(480px,92vw)}
.m-head{display:flex;gap:12px;align-items:flex-start;padding:20px 22px 0}
.m-ico{flex:none;width:34px;height:34px;border-radius:10px;display:grid;place-items:center;background:#eef0ff;color:var(--accent);font-weight:700;font-size:15px}
.m-ico.danger{background:#fdeeee;color:#c53b3b}
.m-ico.brand{background:linear-gradient(150deg,#5b6cff,#8f5bff 60%,#ff7ac2);color:#fff}
.m-ico.ok{background:#e9f8f0;color:#1d9a5b}
.m-ico.warn{background:#fff4e3;color:#b26a12}
.m-head b{display:block;font-size:15px;letter-spacing:-.01em;line-height:1.4}
.m-head small{display:block;color:var(--muted);font-size:12px;margin-top:2px}
.m-body{padding:12px 22px 0;font-size:13px;line-height:1.7;color:#3c3e4d}
.m-body p{margin:0 0 8px}
.m-body b{color:var(--ink)}
.m-body code{font:11px/1.5 Consolas,monospace;color:#5a5d70;word-break:break-all}
.m-body pre.notes{margin:8px 0 0;padding:10px 12px;background:#f6f6fa;border:1px solid var(--line);border-radius:8px;font:11.5px/1.6 Consolas,monospace;white-space:pre-wrap;max-height:150px;overflow:auto;color:#4a4c5c}
.m-clients{list-style:none;margin:10px 0 0;padding:0;display:grid;gap:6px}
.m-clients li{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap;font-size:12px;padding:7px 10px;border:1px solid var(--line);border-radius:8px;background:#fafafc}
.m-clients li b{font-weight:600}
.m-clients li .st{margin-left:auto;font-size:11px;white-space:nowrap}
.m-clients li .st.ok{color:#1d7a4a}
.m-clients li .st.warn{color:#9a5b12}
.m-clients li .st.bad{color:#b23c3c}
.mcp-notice{margin:0 0 10px;padding:8px 10px;border-radius:8px;font-size:12px;line-height:1.6;border:1px solid var(--line);background:#fafafc;color:#4a4c5c}
.mcp-notice:empty{display:none}
.mcp-notice.checking{background:#f4f5ff;border-color:#dfe2ff;color:#3f4bb8}
.mcp-notice.ok{background:#f0faf4;border-color:#bfe3cf;color:#1d7a4a}
.mcp-notice.warn{background:#fff8ec;border-color:#f0d9b5;color:#9a5b12}
.mcp-notice.bad{background:#fdeeee;border-color:#f3caca;color:#a53232}
.m-check{display:flex;gap:8px;align-items:flex-start;margin:12px 22px 0;font-size:12px;color:#3c3e4d;cursor:pointer}
.m-check input{margin-top:3px;flex:none}
.m-bar{margin:14px 22px 0;height:6px;border-radius:99px;background:#ececf3;overflow:hidden}
.m-bar i{display:block;height:100%;width:0;border-radius:99px;background:linear-gradient(90deg,#5b6cff,#8f5bff 60%,#ff7ac2);transition:width .25s ease}
.m-err{margin:12px 22px 0;padding:9px 11px;border-radius:8px;background:#fdeeee;color:#a53232;font-size:12px;line-height:1.6;word-break:break-all}
.m-actions{display:flex;justify-content:flex-end;gap:8px;padding:16px 22px 20px;flex-wrap:wrap}
.m-actions button{padding:8px 15px;border-radius:8px;border:1px solid var(--line);background:#fff;cursor:pointer;font-size:12.5px;color:var(--ink);font-family:inherit}
.m-actions button:hover{border-color:#c9cbd8}
.m-actions button.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.m-actions button.primary:hover{filter:brightness(1.06)}
.m-actions button.danger{background:#c94444;border-color:#c94444;color:#fff}
.m-actions button.danger:hover{filter:brightness(1.06)}
.m-actions button.ghost{background:transparent}
.m-actions button:disabled{opacity:.55;cursor:default}
.sec-head{display:flex;align-items:center;gap:8px;margin:26px 0 12px}
.sec-head h2{margin:0}
.sec-head .grow{flex:1}
.mini{padding:5px 11px;border:1px solid var(--line);background:#fff;border-radius:7px;font-size:11.5px;cursor:pointer;font-family:inherit;color:var(--ink)}
.mini:hover{border-color:var(--accent);color:var(--accent)}
.path-row{display:flex;gap:8px;margin-top:6px}
.path-row input{flex:1;min-width:0;padding:8px 10px;border:1px solid var(--line);border-radius:7px;font:12px/1.5 Consolas,monospace}
.path-row button{padding:7px 12px;border:1px solid var(--line);border-radius:7px;background:#fff;cursor:pointer;font:inherit;font-size:12px;white-space:nowrap}
.path-row button:hover{border-color:var(--accent);color:var(--accent)}
.preview{position:fixed;top:0;right:0;bottom:0;width:min(480px,44vw);background:#fff;border-left:1px solid var(--line);box-shadow:-30px 0 70px -50px rgba(15,20,45,.45);display:flex;flex-direction:column;z-index:45}
.preview-head{display:flex;align-items:center;gap:6px;padding:10px 12px;border-bottom:1px solid var(--line);font-size:12px;background:var(--panel)}
.preview-head b{font-size:13px;max-width:150px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.preview-head small{color:var(--muted);flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.preview-head button{padding:4px 9px;border:1px solid var(--line);background:#fff;border-radius:7px;font-size:11px;cursor:pointer;font-family:inherit;color:var(--ink)}
.preview-head button:hover{border-color:var(--accent);color:var(--accent)}
.preview iframe{flex:1;width:100%;border:0;background:#fff}
body.with-preview main{margin-left:24px;margin-right:calc(min(480px,44vw) + 20px);max-width:none}
@media (max-width:900px){.preview{width:min(380px,66vw)}body.with-preview main{margin-right:calc(min(380px,66vw) + 14px)}}
</style></head><body>
<header><div class="logo">◧</div><h1>Webpage Studio</h1>
  <span class="ver" id="ver"></span>
  <button class="pill" id="mcpPill" title="MCP 连接状态">MCP 检测中</button>
  <small id="ws"></small>
  <button class="new" id="new">＋ 新建项目</button>
  <button class="upd" id="upd">检查更新</button>
  <a class="gh" id="gh" href="https://github.com/dai1168/webpage-studio" target="_blank" rel="noopener" title="查看源码与发布页">GitHub ↗</a>
  <button class="uninst" id="uninst" title="卸载 Webpage Studio">卸载</button>
</header>
<main>
  <h2>从模板新建</h2>
  <div class="templates" id="tpl"></div>
  <div class="sec-head"><h2>我的项目</h2><span class="grow"></span>
    <button class="mini" id="importBtn" title="把已有的项目文件夹复制进来">导入项目</button>
    <button class="mini" id="wsBtn" title="更改项目保存的文件夹">项目位置</button>
  </div>
  <div class="projects" id="list"></div>
  <h2>连接已有智能体</h2>
  <div class="agent">
    <p>把 Webpage Studio 接入支持 MCP 的智能体（WorkBuddy / Claude / Cursor / DeepSeek 等），它就能直接创建、编辑和导出这里的项目。</p>
    <div class="mcp-line" id="mcpLine"></div>
    <textarea id="mcp" readonly></textarea>
    <div class="row">
      <button class="primary" id="mcpConnect">连接 MCP</button>
      <button id="copy">复制 MCP 配置</button>
      <button id="refresh">刷新项目</button>
    </div>
  </div>
</main>
<div class="studio-wrap" id="studioWrap" hidden><iframe id="studioFrame" title="工作台"></iframe></div>
<aside class="preview" id="preview" hidden>
  <div class="preview-head"><b id="pvTitle"></b><small id="pvSub"></small>
    <button id="pvRefresh" title="重新生成并刷新预览">刷新</button>
    <button id="pvOpen" title="在新窗口打开">新窗口</button>
    <button id="pvClose" title="关闭预览">✕</button>
  </div>
  <iframe id="pvFrame" title="页面预览"></iframe>
</aside>

<dialog id="dlg"><form method="dialog"><b>新建项目</b>
  <label class="lab">模板<select id="ptpl"></select></label>
  <input id="pname" placeholder="项目名称（目录名，留空用日期）">
  <small class="hint" id="dhint">空白项目从零开始，只有导航与页脚。</small>
  <menu><button value="cancel">取消</button><button type="button" class="primary" id="ok">创建</button></menu>
</form></dialog>

<dialog id="modal" class="modal">
  <div class="m-head"><span class="m-ico" id="mIco">i</span><div><b id="mTitle"></b><small id="mSub"></small></div></div>
  <div class="m-body" id="mBody"></div>
  <label class="m-check" id="mCheckRow" hidden><input type="checkbox" id="mCheck"><span id="mCheckLabel"></span></label>
  <div class="m-bar" id="mBarRow" hidden><i id="mBar"></i></div>
  <div class="m-err" id="mErr" hidden></div>
  <div class="m-actions" id="mActions"></div>
</dialog>

<div class="toast" id="toast" popover="manual"></div>
<script>
let tplKey = 'landing';
let lastUpdate = null;
let mcpInfo = null;
let modalResolve = null;
let modalLocked = false;
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let toastTimer = null;
let toastHideTimer = null;
// The toast lives in the browser's top layer (popover="manual"): a modal
// dialog's ::backdrop scrim + blur only covers normal-flow content, which
// used to hide and blur the toast while e.g. the update dialog was open.
function showToastLayer(el) {
  if (!el || !el.showPopover) return;
  try {
    if (el.matches(':popover-open')) el.hidePopover();
    el.showPopover();
  } catch (e) {}
}
function promoteToast() {
  const el = $('#toast');
  if (el && el.classList.contains('on')) showToastLayer(el);
}
const toast = (t) => {
  const el = $('#toast');
  el.textContent = t;
  el.classList.add('on');
  showToastLayer(el);
  clearTimeout(toastTimer);
  clearTimeout(toastHideTimer);
  toastTimer = setTimeout(() => {
    el.classList.remove('on');
    toastHideTimer = setTimeout(() => {
      if (el.classList.contains('on')) return;
      try { if (el.matches(':popover-open')) el.hidePopover(); } catch (e) {}
    }, 240);
  }, 2400);
};

/* ---------- built-in modal dialog (no alert/confirm/prompt anywhere) ---------- */
function setProgress(pct) {
  const row = $('#mBarRow');
  if (pct === null || pct === undefined) { row.hidden = true; return; }
  row.hidden = false;
  $('#mBar').style.width = Math.max(0, Math.min(100, pct)) + '%';
}
function mkBtn(label, cls, fn) {
  const b = document.createElement('button');
  b.type = 'button'; b.textContent = label;
  if (cls) b.className = cls;
  b.addEventListener('click', (ev) => fn(ev, b));
  return b;
}
function resolveModal(value) {
  const r = modalResolve; modalResolve = null;
  if (r) r(value === undefined ? true : value);
}
function closeModal(value) {
  const m = $('#modal');
  if (m.open) { if (m.close) m.close(); else m.removeAttribute('open'); }
  resolveModal(value);
}
function openModal(opts) {
  return new Promise((resolve) => {
    modalResolve = resolve;
    modalLocked = !!opts.locked;
    const m = $('#modal');
    $('#mIco').textContent = opts.icon || 'i';
    $('#mIco').className = 'm-ico' + (opts.tone ? ' ' + opts.tone : '');
    $('#mTitle').textContent = opts.title || '';
    $('#mSub').textContent = opts.sub || '';
    $('#mSub').hidden = !opts.sub;
    $('#mBody').innerHTML = opts.html || '';
    const chk = $('#mCheckRow');
    if (opts.check) {
      chk.hidden = false;
      $('#mCheck').checked = !!opts.check.checked;
      $('#mCheck').disabled = false;
      $('#mCheckLabel').textContent = opts.check.label;
    } else { chk.hidden = true; }
    setProgress(opts.progress === undefined ? null : opts.progress);
    const err = $('#mErr');
    err.hidden = !opts.error;
    err.textContent = opts.error || '';
    const actions = $('#mActions');
    actions.innerHTML = '';
    (opts.buttons || [{ label: '好的', primary: true, value: true }]).forEach((b) => {
      actions.appendChild(mkBtn(b.label, b.primary ? 'primary' : (b.danger ? 'danger' : (b.ghost ? 'ghost' : '')), (ev, el) => {
        if (b.onClick) { b.onClick(ev, el); return; }
        if (b.href) { window.open(b.href, '_blank'); return; }
        closeModal(b.value === undefined ? true : b.value);
      }));
    });
    if (!m.open) { if (m.showModal) m.showModal(); else m.setAttribute('open', ''); }
    promoteToast();
  });
}
$('#modal').addEventListener('cancel', (e) => { if (modalLocked) e.preventDefault(); });
$('#modal').addEventListener('close', () => { resolveModal(false); });

/* ---------- config / templates ---------- */
fetch('/api/config').then(r => r.json()).then((d) => {
  $('#ws').textContent = d.workspace;
  $('#ver').textContent = 'v' + (d.version || '0.0.0');
  lastUpdate = d.update || null;
  paintUpdate(d.update);
  $('#mcp').value = d.mcpConfig || '';
  $('#tpl').innerHTML = d.templates.map((t) =>
    '<div class="tpl" data-tpl="' + t[0] + '"><b>' + esc(t[1]) + '</b><p>' + esc(t[2]) + '</p>' +
    '<button data-new="' + t[0] + '">用这个模板新建</button></div>').join('');
  $('#ptpl').innerHTML = d.templates.map((t) =>
    '<option value="' + t[0] + '">' + esc(t[1]) + ' — ' + esc(t[2]) + '</option>').join('');
  document.querySelectorAll('[data-new]').forEach((b) => b.addEventListener('click', () => openDialog(b.dataset.new)));
  TEMPLATE_HINTS = {};
  d.templates.forEach((t) => { TEMPLATE_HINTS[t[0]] = t[2]; });
  refreshMcp();
});

/* ---------- update: built-in dialog, download, restart, self reload ---------- */
function paintUpdate(u) {
  const b = $('#upd');
  if (!u) { b.textContent = '检查更新'; b.classList.remove('on'); return; }
  if (!u.ok) { b.textContent = '检查更新'; b.classList.remove('on'); b.title = u.error || ''; return; }
  if (u.hasUpdate) { b.textContent = '有新版本 v' + u.latest; b.classList.add('on'); b.title = '点击立即更新'; }
  else { b.textContent = '已是最新'; b.classList.remove('on'); b.title = 'v' + u.current; }
}
function notesHtml(u) {
  const t = String(u.notes || '').trim();
  if (!t) return '';
  const cut = t.length > 800 ? t.slice(0, 800) + '\n…' : t;
  return '<pre class="notes">' + esc(cut) + '</pre>';
}
function openUpdateDialog(u) {
  const html = '<p>发现新版本 <b>v' + esc(u.latest) + '</b>，当前是 v' + esc(u.current) + '。点「立即更新」会自动下载并重启应用，不需要去 GitHub 手动下载。</p>' + notesHtml(u);
  openModal({
    title: '发现新版本 v' + u.latest, sub: '当前版本 v' + u.current,
    icon: '↑', tone: 'brand', html: html,
    buttons: [
      { label: '稍后', ghost: true, value: false },
      { label: '立即更新', primary: true, onClick: () => startUpdate(u) },
    ],
  });
}
async function checkUpdate(force) {
  const b = $('#upd');
  b.disabled = true;
  if (!(lastUpdate && lastUpdate.hasUpdate)) b.textContent = '检查中…';
  try {
    const d = await (await fetch('/api/update' + (force ? '?force=1' : ''))).json();
    lastUpdate = d.update || null;
    paintUpdate(lastUpdate);
    if (lastUpdate && lastUpdate.ok && lastUpdate.hasUpdate) {
      openUpdateDialog(lastUpdate);
    } else if (lastUpdate && lastUpdate.ok) {
      toast('已是最新版本');
    } else {
      toast('检查失败：' + ((lastUpdate && lastUpdate.error) || '网络不可用'));
    }
  } catch (e) { toast(e.message); }
  b.disabled = false;
  if (b.textContent === '检查中…') paintUpdate(lastUpdate);
}
async function startUpdate(u) {
  $('#mIco').textContent = '↑'; $('#mIco').className = 'm-ico brand';
  $('#mTitle').textContent = '正在更新到 v' + u.latest;
  $('#mSub').hidden = false; $('#mSub').textContent = '更新期间请不要关闭窗口';
  $('#mBody').innerHTML = '<p id="upText">正在准备更新…</p>';
  $('#mCheckRow').hidden = true;
  $('#mErr').hidden = true;
  $('#mActions').innerHTML = '';
  setProgress(0);
  modalLocked = true;
  try {
    const r = await fetch('/api/update/apply', { method: 'POST', headers: {'Content-Type':'application/json'}, body: '{}' });
    const d = await r.json();
    if (!d.ok) throw new Error(d.error || '更新失败');
    pollUpdateJob(u);
  } catch (e) { updateFailed(e.message, u.url); }
}
async function pollUpdateJob(u) {
  const t0 = Date.now();
  while (Date.now() - t0 < 180000) {
    let job = null;
    try {
      const r = await fetch('/api/update/job', { cache: 'no-store' });
      job = await r.json();
    } catch (e) {
      // server went down: the helper is merging files and restarting
      return waitForRestart(u);
    }
    const text = $('#upText');
    if (job.phase === 'downloading') {
      if (text) text.textContent = job.message || ('正在下载 v' + u.latest + '…');
      setProgress(job.percent || 0);
    } else if (job.phase === 'extracting') {
      if (text) text.textContent = '下载完成，正在校验更新包…';
      setProgress(99);
    } else if (job.phase === 'restarting') {
      setProgress(100);
      if (text) text.textContent = '更新完成，正在重启应用…';
      return waitForRestart(u);
    } else if (job.phase === 'error') {
      return updateFailed(job.error || '未知错误', u.url);
    }
    await new Promise((r) => setTimeout(r, 400));
  }
  updateFailed('等待更新超时，请重新打开应用后再试。', u.url);
}
function updateFailed(msg, url) {
  modalLocked = false;
  setProgress(null);
  $('#mIco').textContent = '!'; $('#mIco').className = 'm-ico danger';
  $('#mTitle').textContent = '更新未完成';
  $('#mSub').hidden = false; $('#mSub').textContent = '当前版本不受影响，可以稍后再试';
  $('#mBody').innerHTML = '<p>更新没有完成。可以稍后再试，或到发布页手动下载安装包。</p>';
  const err = $('#mErr'); err.hidden = false; err.textContent = '原因：' + msg;
  const actions = $('#mActions'); actions.innerHTML = '';
  if (url) actions.appendChild(mkBtn('打开发布页', 'ghost', () => window.open(url, '_blank')));
  actions.appendChild(mkBtn('关闭', 'primary', () => closeModal(false)));
  lastUpdate = null;
  paintUpdate(null);
}
async function waitForRestart(u) {
  setProgress(100);
  const t0 = Date.now();
  let sawDown = false;
  if ($('#upText')) $('#upText').textContent = '更新完成，正在重启应用…';
  while (Date.now() - t0 < 45000) {
    await new Promise((r) => setTimeout(r, 450));
    try {
      const r = await fetch('/api/ping?ts=' + Date.now(), { cache: 'no-store' });
      if (r.ok) {
        let info = {};
        try { info = await r.json(); } catch (e) {}
        if (sawDown || (info.version && info.version === u.latest)) { location.reload(); return; }
      } else { sawDown = true; }
    } catch (e) { sawDown = true; }
  }
  updateFailed('等待应用重启超时，请重新打开 Webpage Studio。', u.url);
}

/* ---------- MCP status + connect dialog ---------- */
let mcpChecking = false;
let mcpLastCheck = null;
function mcpCurrentClients(d) {
  return ((d && d.clients) || []).filter((c) => c.current && !c.error);
}
function clockText(ts) {
  const d = new Date(ts);
  const p = (n) => String(n).padStart(2, '0');
  return p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
}
function mcpSummary(d) {
  if (!d || !d.ok) return '无法读取 MCP 状态';
  if (d.alive) return '智能体已连接（v' + ((d.heartbeat && d.heartbeat.version) || d.version || '') + '）';
  const cur = mcpCurrentClients(d);
  const any = (d.clients || []).filter((c) => c.configured);
  if (cur.length) return 'MCP 配置已写好（' + cur.map((c) => c.label).join(' / ') + '），但智能体里的 MCP 服务进程当前没有运行；在智能体里发一句话或重连 MCP 后会自动连上。';
  if (any.length) return '检测到旧配置，点「连接 MCP」更新到当前安装。';
  return '还没有写入 MCP 配置，点「连接 MCP」一键写入。';
}
function mcpNoticeHtml() {
  const n = mcpLastCheck;
  if (!n) return '<div id="mcpDetectNotice" class="mcp-notice"></div>';
  const head = '检测' + (n.ok ? '完成' : '失败') + '（' + clockText(n.at) + '）';
  if (!n.ok) return '<div id="mcpDetectNotice" class="mcp-notice bad">' + esc(head) + '：' + esc(n.message || '无法读取 MCP 状态') + '</div>';
  if (n.alive) return '<div id="mcpDetectNotice" class="mcp-notice ok">' + esc(head) + '：MCP 已连接</div>';
  return '<div id="mcpDetectNotice" class="mcp-notice warn">' + esc(head) + '：未检测到运行中的 MCP 服务' + (n.hint ? '，' + esc(n.hint) : '') + '</div>';
}
function paintMcp() {
  const d = mcpInfo;
  const pill = $('#mcpPill');
  if (!d) { pill.textContent = 'MCP 检测中'; pill.className = 'pill'; }
  else if (d.alive) { pill.textContent = 'MCP 已连接'; pill.className = 'pill ok'; pill.title = '智能体已启动 MCP 服务'; }
  else if (mcpCurrentClients(d).length) {
    pill.textContent = 'MCP 已配置 · 待连接';
    pill.className = 'pill warn';
    pill.title = '配置已就绪；智能体里的 MCP 服务进程尚未运行，点此查看说明';
  }
  else { pill.textContent = 'MCP 未连接 · 点此连接'; pill.className = 'pill warn'; pill.title = '点击查看连接方法'; }
  if ($('#mcpLine')) $('#mcpLine').textContent = 'MCP 状态：' + mcpSummary(d);
  if (d && d.config && $('#mcp').value !== d.config) $('#mcp').value = d.config;
}
/* Fetch /api/mcp. `manual` marks a user-triggered check: the badge shows
   "检测中" while it runs, and the outcome is recorded so the dialog and a
   toast can report success or failure explicitly instead of staying silent. */
async function refreshMcp(manual) {
  const pill = $('#mcpPill');
  if (manual) {
    mcpChecking = true;
    if (pill) { pill.disabled = true; pill.textContent = 'MCP 检测中…'; pill.className = 'pill'; pill.title = '正在检测 MCP 连接'; }
  }
  try {
    const r = await fetch('/api/mcp', { cache: 'no-store' });
    const d = await r.json();
    if (!d || d.ok === false) throw new Error((d && d.error) || '无法读取 MCP 状态');
    mcpInfo = d;
    if (manual) {
      const cur = mcpCurrentClients(d).length > 0;
      mcpLastCheck = { at: Date.now(), ok: true, alive: !!d.alive,
        hint: d.alive ? '' : (cur ? '配置已就绪，等待智能体启动或重连 MCP' : 'MCP 配置还没有写入') };
    }
    paintMcp();
    return d;
  } catch (e) {
    const msg = (e && e.message) || '无法连接桌面服务';
    if (manual) mcpLastCheck = { at: Date.now(), ok: false, alive: false, message: msg };
    if (mcpInfo) paintMcp();
    if (manual && pill) { pill.textContent = 'MCP 检测失败 · 点此重试'; pill.className = 'pill warn'; pill.title = msg; }
    return null;
  } finally {
    mcpChecking = false;
    if (pill) pill.disabled = false;
  }
}
function renderMcpDialog(info) {
  info = info || {};
  const clients = info.clients || [];
  let html = mcpNoticeHtml();
  if (info.alive) {
    html += '<p><b>智能体已经连上 MCP 了。</b></p>';
    html += '<p>版本 v' + esc((info.heartbeat && info.heartbeat.version) || info.version || '') + '，最近一次心跳 ' + esc(String((info.heartbeat && info.heartbeat.age) || 0)) + ' 秒前，工作区 <code>' + esc(info.workspace || '') + '</code>。</p>';
    html += '<p>在智能体里直接说「用 webpage-studio 做一个……的落地页」就能用。</p>';
  } else if (mcpCurrentClients(info).length) {
    html += '<p><b>MCP 配置已经写好，但还没有检测到正在运行的 MCP 服务。</b></p>';
    html += '<p>桌面应用通过 MCP 服务进程的心跳判断是否连接。WorkBuddy 里显示的「已连接」是连接器配置的状态，如果智能体启动的 <code>mcp_server.py</code> 进程已退出、正在重启，或者还没有被调用，桌面端就会显示待连接。</p>';
    html += '<p>在智能体里发一句话（或让智能体重连 MCP），几秒内这里通常就会变成「MCP 已连接」。如果一直不变，点「检测 MCP 连接」；仍然不行就重启一次智能体。</p>';
    if (clients.length) {
      html += '<ul class="m-clients">' + clients.map((c) => {
        let st = '未配置', cls = 'warn';
        if (c.error) { st = '配置无法解析'; cls = 'bad'; }
        else if (c.current) { st = '已配置'; cls = 'ok'; }
        else if (c.configured) { st = '需要更新'; cls = 'warn'; }
        return '<li><b>' + esc(c.label) + '</b><code>' + esc(c.path) + '</code><span class="st ' + cls + '">' + st + '</span></li>';
      }).join('') + '</ul>';
    }
  } else {
    html += '<p>把下面这个 MCP 服务接进你的智能体，它就能直接创建、编辑和导出这里的项目。现在还没有检测到智能体连接：</p>';
    if (clients.length) {
      html += '<ul class="m-clients">' + clients.map((c) => {
        let st = '未配置', cls = 'warn';
        if (c.error) { st = '配置无法解析'; cls = 'bad'; }
        else if (c.current) { st = '已配置'; cls = 'ok'; }
        else if (c.configured) { st = '需要更新'; cls = 'warn'; }
        return '<li><b>' + esc(c.label) + '</b><code>' + esc(c.path) + '</code><span class="st ' + cls + '">' + st + '</span></li>';
      }).join('') + '</ul>';
    } else {
      html += '<p>没有检测到可自动写入的客户端，可以用「复制 MCP 配置」手动粘贴。</p>';
    }
    html += '<p style="margin-top:10px">点「一键写入配置」后，重启智能体（或新开一个对话）。如果智能体提示要信任这个 MCP 服务，点一下「信任 / 允许」即可。</p>';
  }
  const configuredOk = mcpCurrentClients(info).length > 0;
  const buttons = [{ label: '检测 MCP 连接', ghost: true, onClick: async (ev, btn) => { await detectMcp(btn); } }];
  if (!info.alive) buttons.push({ label: configuredOk ? '重写配置' : '一键写入配置', primary: !configuredOk, onClick: async () => { await configureMcp(); } });
  buttons.push({ label: '关闭', value: false });
  openModal({
    title: info.alive ? 'MCP 已连接' : (configuredOk ? 'MCP 已配置，等待连接' : '连接 MCP'),
    sub: 'MCP 让智能体直接建站', icon: '⇄',
    tone: info.alive ? 'ok' : 'warn',
    html: html, buttons: buttons,
  });
}
async function openMcpDialog() {
  const d = await refreshMcp(true);
  if (!d) toast('检测失败：' + ((mcpLastCheck && mcpLastCheck.message) || '无法读取 MCP 状态'));
  renderMcpDialog(d || mcpInfo || {});
}
/* Explicit "检测 MCP 连接" action: shows a checking state immediately, then
   always reports a result via both the dialog notice and a toast. */
async function detectMcp(btn) {
  if (mcpChecking) return;
  mcpChecking = true;
  if (btn) { btn.disabled = true; btn.textContent = '正在检测…'; }
  const notice = $('#mcpDetectNotice');
  if (notice) { notice.className = 'mcp-notice checking'; notice.textContent = '正在检测 MCP 连接…'; }
  const d = await refreshMcp(true);
  mcpChecking = false;
  if (d) {
    const ver = (d.heartbeat && d.heartbeat.version) || d.version || '';
    if (d.alive) toast('检测完成：MCP 已连接' + (ver ? '（v' + ver + '）' : ''));
    else if (mcpCurrentClients(d).length) toast('检测完成：尚未检测到 MCP 服务（配置已就绪，等待智能体连接）');
    else toast('检测完成：尚未检测到 MCP 服务（MCP 配置未写入）');
  } else {
    toast('检测失败：' + ((mcpLastCheck && mcpLastCheck.message) || '无法读取 MCP 状态'));
  }
  renderMcpDialog(d || mcpInfo || {});
}
async function configureMcp() {
  try {
    const r = await fetch('/api/mcp/configure', { method: 'POST', headers: {'Content-Type':'application/json'}, body: '{}' });
    const d = await r.json();
    if (!d.ok) throw new Error(d.error || '写入失败');
    mcpInfo = d.status;
    mcpLastCheck = null;
    paintMcp();
    const bad = (d.results || []).filter((x) => !x.ok);
    renderMcpDialog(d.status || mcpInfo || {});
    toast(bad.length ? ('部分客户端未能写入：' + bad.map((x) => x.label).join('、')) : '已写入 MCP 配置，重启智能体后生效');
  } catch (e) { toast('写入失败：' + e.message); }
}

/* ---------- projects ---------- */
let PROJECTS = [];
function load() {
  return fetch('/api/projects', { cache: 'no-store' }).then(r => r.json()).then((d) => {
    PROJECTS = d.projects || [];
    window.__projects = PROJECTS;
    if (d.workspace) { const w = $('#ws'); w.textContent = d.workspace; w.title = d.workspace; }
    $('#list').innerHTML = PROJECTS.length ? PROJECTS.map((p) =>
      '<div class="project"><div class="grow"><b>' + esc(p.title) + '</b><br><small>' + esc(p.name) + ' · ' + p.pages + ' 页 · ' + esc(p.template || 'project') + '</small></div>' +
      '<button data-prev="' + esc(p.name) + '">预览</button>' +
      '<button data-open="' + esc(p.name) + '">打开工作台</button><button data-dir="' + esc(p.name) + '">目录</button>' +
      '<button class="danger" data-del="' + esc(p.name) + '">移除</button></div>').join('')
      : '<div class="empty">还没有项目。从上面的模板新建一个，或点「导入项目」把已有项目放进来。</div>';
    bind();
    return PROJECTS;
  });
}
function bind() {
  document.querySelectorAll('[data-prev]').forEach((b) => b.addEventListener('click', () => {
    openPreview(b.dataset.prev, { fresh: true });
  }));
  document.querySelectorAll('[data-open]').forEach((b) => b.addEventListener('click', async () => {
    b.disabled = true;
    try {
      const r = await fetch('/api/open', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ name: b.dataset.open }) });
      const d = await r.json();
      if (!d.ok) throw new Error(d.error);
      openStudio(d.url);
    } catch (e) { toast(e.message); }
    b.disabled = false;
  }));
  document.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', () => {
    const name = b.dataset.del;
    openModal({
      title: '移除项目', sub: name, icon: '⌫', tone: 'danger',
      html: '<p>把项目移到 <code>工作区/.trash</code> 回收目录？之后可以从那里找回。</p>',
      buttons: [
        { label: '取消', ghost: true, value: false },
        { label: '移到回收目录', danger: true, onClick: async () => {
            try {
              const r = await fetch('/api/delete', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ name: name }) });
              const d = await r.json();
              closeModal(true);
              if (!d.ok) toast(d.error || '移除失败'); else toast('已移到回收目录：' + name);
              if (previewName === name) closePreview();
              load();
            } catch (e) { closeModal(true); toast('移除失败：' + e.message); }
          } },
      ],
    });
  }));
  document.querySelectorAll('[data-dir]').forEach((b) => b.addEventListener('click', () => {
    fetch('/api/reveal', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ name: b.dataset.dir }) });
  }));
}

/* ---------- sticky header shadow (topbar stays pinned while scrolling) ---------- */
function syncHeaderShadow() {
  document.body.classList.toggle('scrolled', (window.scrollY || document.documentElement.scrollTop || 0) > 2);
}
window.addEventListener('scroll', syncHeaderShadow, { passive: true });
syncHeaderShadow();

/* ---------- preview sidebar ---------- */
let previewName = null;
function fitPreview() {
  const pane = $('#preview');
  if (pane.hidden) return;
  // Sit below the header so update / uninstall / new project stay reachable.
  const hh = document.querySelector('header').getBoundingClientRect().height;
  pane.style.top = Math.max(0, Math.round(hh)) + 'px';
}
window.addEventListener('resize', fitPreview);
function openPreview(name, opts) {
  opts = opts || {};
  const p = PROJECTS.find((x) => x.name === name);
  previewName = name;
  $('#pvTitle').textContent = p ? p.title : name;
  $('#pvSub').textContent = p ? (p.name + ' · ' + p.pages + ' 页') : '';
  $('#pvFrame').src = '/preview/' + encodeURIComponent(name) + '/?t=' + Date.now() + (opts.fresh ? '&fresh=1' : '');
  $('#preview').hidden = false;
  document.body.classList.add('with-preview');
  fitPreview();
}
function closePreview() {
  const pane = $('#preview');
  if (pane.hidden) return;
  pane.hidden = true;
  $('#pvFrame').src = 'about:blank';
  previewName = null;
  document.body.classList.remove('with-preview');
}
$('#pvClose').addEventListener('click', closePreview);
$('#pvRefresh').addEventListener('click', () => { if (previewName) openPreview(previewName, { fresh: true }); });
$('#pvOpen').addEventListener('click', () => { if (previewName) window.open('/preview/' + encodeURIComponent(previewName) + '/', '_blank'); });

/* After the agent finishes a task through MCP (it edits site.json), keep the
   project list fresh. The live preview of an agent task belongs to the agent
   window's own right sidebar, not to this window: here it only opens when the
   user clicks 预览. */
let seenProjects = null;
let pollingProjects = false;
async function pollProjects() {
  if (pollingProjects || document.hidden) return;
  pollingProjects = true;
  try {
    const d = await (await fetch('/api/projects', { cache: 'no-store' })).json();
    const list = d.projects || [];
    const cur = {};
    list.forEach((p) => { cur[p.name] = p.mtime; });
    if (seenProjects) {
      let changed = false;
      for (const p of list) {
        if (!(p.name in seenProjects) || seenProjects[p.name] !== p.mtime) changed = true;
      }
      if (changed) await load();
    }
    seenProjects = cur;
  } catch (e) { /* server restarting */ }
  pollingProjects = false;
}
window.addEventListener('focus', pollProjects);
document.addEventListener('visibilitychange', () => { if (!document.hidden) pollProjects(); });
setInterval(pollProjects, 4000);

/* ---------- workspace location & import (in-app dialogs only) ---------- */
async function pickInto(selector, title) {
  if (window.__picking) return;
  window.__picking = true;
  toast('已打开文件夹选择框…');
  try {
    const r = await fetch('/api/pick-folder', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ title: title || '选择文件夹' }) });
    const d = await r.json();
    if (!d.ok) { toast(d.error || '无法打开选择框，请直接填写路径'); return; }
    if (d.path) { const input = $(selector); if (input) { input.value = d.path; input.focus(); } }
  } catch (e) { toast(e.message); }
  window.__picking = false;
}
function modalError(msg) { const err = $('#mErr'); err.hidden = false; err.textContent = msg; }
$('#wsBtn').addEventListener('click', () => {
  fetch('/api/workspace', { cache: 'no-store' }).then(r => r.json()).then((d) => {
    const n = PROJECTS.length;
    openModal({
      title: '项目存放位置', sub: '所有项目和智能体新建的项目都保存在这个文件夹', icon: '▤', tone: 'brand',
      html: '<p>当前位置：<br><code>' + esc(d.workspace) + '</code></p>' +
        '<p style="margin-top:12px">新的位置：</p>' +
        '<div class="path-row"><input id="wsInput" value="' + esc(d.workspace) + '" spellcheck="false"><button type="button" id="wsPick">浏览…</button></div>' +
        '<label style="display:flex;gap:8px;align-items:flex-start;margin-top:12px;font-size:12.5px;cursor:pointer"><input type="checkbox" id="wsMove" checked style="margin-top:3px"><span>同时把现有的 ' + n + ' 个项目移动到新位置<small style="display:block;color:var(--muted)">取消勾选则只切换位置，原项目留在原处</small></span></label>' +
        '<p style="margin-top:10px;color:var(--muted);font-size:12px">更改后会同步启动脚本、快捷方式和智能体的 MCP 配置；新项目与智能体之后都会使用新位置。</p>',
      buttons: [
        { label: '取消', ghost: true, value: false },
        { label: '确定更改', primary: true, onClick: async () => {
            const path = ($('#wsInput').value || '').trim();
            if (!path) { modalError('请填写文件夹路径'); return; }
            try {
              const r = await fetch('/api/workspace', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ path: path, move: $('#wsMove') ? $('#wsMove').checked : false }) });
              const res = await r.json();
              if (!res.ok) { modalError(res.error || '更改失败'); return; }
              closeModal(true);
              seenProjects = null; closePreview();
              await load();
              const moved = (res.moved || []).length, skipped = (res.skipped || []).length;
              toast('项目位置已更改' + (moved ? '，已移动 ' + moved + ' 个项目' : '') + (skipped ? '，' + skipped + ' 个未移动' : ''));
            } catch (e) { modalError('更改失败：' + e.message); }
          } },
      ],
    });
    $('#wsPick').addEventListener('click', () => pickInto('#wsInput', '选择项目存放位置'));
  });
});
$('#importBtn').addEventListener('click', () => {
  openModal({
    title: '导入项目', sub: '把已有的 Webpage Studio 项目放进工作台', icon: '⤓', tone: 'brand',
    html: '<p>选择一个<b>项目文件夹</b>（里面要有 <code>site.json</code>）。也可以选一个装着多个项目的文件夹，会一起导入。</p>' +
      '<div class="path-row"><input id="imPath" placeholder="例如 D:\\my-site" spellcheck="false"><button type="button" id="imPick">浏览…</button></div>' +
      '<p style="margin-top:8px;color:var(--muted);font-size:12px">导入会复制一份到当前项目位置，不会改动原文件夹；重名时自动加后缀。</p>',
    buttons: [
      { label: '取消', ghost: true, value: false },
      { label: '导入', primary: true, onClick: async () => {
          const path = ($('#imPath').value || '').trim();
          if (!path) { modalError('请先选择或填写文件夹'); return; }
          try {
            const r = await fetch('/api/import', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ path: path }) });
            const res = await r.json();
            if (!res.ok) { modalError(res.error || '导入失败'); return; }
            closeModal(true);
            seenProjects = null;
            await load();
            const first = (res.imported || [])[0];
            if (first) {
              openPreview(first.name, { fresh: true });
              toast('已导入 ' + (res.imported || []).length + ' 个项目：' + first.name);
            } else if ((res.skipped || []).length) {
              toast('没有导入：' + res.skipped[0].reason);
            }
          } catch (e) { modalError('导入失败：' + e.message); }
        } },
    ],
  });
  $('#imPick').addEventListener('click', () => pickInto('#imPath', '选择要导入的项目文件夹'));
});
/* The workbench runs in a same-window iframe on its own local port. To make
   sure a stale cached document can never be paired with a new app.js (which
   would leave an empty editor shell), the iframe URL is cache-busted, the
   workbench reports readiness/errors back via postMessage, and a watchdog
   offers to reload or reopen it in the system browser when it stays silent. */
let studioUrl = '';
let studioReady = false;
let studioModalOpen = false;
let studioWatchdog = 0;
function studioFrameUrl(url) {
  const sep = url.indexOf('?') >= 0 ? '&' : '?';
  return url + sep + 'from=app&v=' + Date.now();
}
function loadStudioFrame() {
  const frame = $('#studioFrame');
  studioReady = false;
  frame.src = 'about:blank';
  clearTimeout(studioWatchdog);
  const target = studioUrl;
  setTimeout(() => {
    if (studioUrl !== target || $('#studioWrap').hidden) return;
    frame.src = studioFrameUrl(target);
  }, 30);
  studioWatchdog = setTimeout(warnStudio, 9000);
}
function openStudio(url) {
  studioUrl = url;
  studioModalOpen = false;
  $('#studioWrap').hidden = false;
  document.body.classList.add('in-studio');
  loadStudioFrame();
}
function openStudioExternal() {
  if (!studioUrl) return;
  const target = studioUrl;
  closeStudio();
  window.open(target, '_blank', 'noopener');
}
function studioDialog(title, html, tone) {
  if ($('#modal').open) return;
  studioModalOpen = true;
  clearTimeout(studioWatchdog);
  openModal({
    title: title, sub: studioUrl.replace(/^https?:\/\//, ''),
    icon: tone === 'danger' ? '!' : '◌', tone: tone || 'brand', html: html,
    buttons: [
      { label: '关闭', ghost: true, value: false },
      { label: '在浏览器打开', onClick: () => { closeModal(false); openStudioExternal(); } },
      { label: '重新载入', primary: true, onClick: () => { closeModal(false); loadStudioFrame(); } },
    ],
  }).then(() => { studioModalOpen = false; });
}
function warnStudio() {
  if (studioReady || $('#studioWrap').hidden) return;
  studioDialog('工作台载入有点慢',
    '<p>内置工作台超过 9 秒没有回应，可能没有在当前窗口里正常载入。可以重新载入，或者改在系统浏览器里打开同一个工作台（编辑与保存位置完全一致）。</p>');
}
function studioFailed(message) {
  if ($('#studioWrap').hidden) return;
  const detail = esc(String(message || '未知错误').slice(0, 300));
  studioDialog('工作台没能载入项目',
    '<p>工作台页面已打开，但读取项目数据时出错：</p><pre class="notes">' + detail + '</pre>' +
    '<p>可以重新载入试试；如果仍然失败，先在系统浏览器里打开工作台继续编辑。</p>', 'danger');
}
function closeStudio() {
  clearTimeout(studioWatchdog);
  studioReady = false;
  studioModalOpen = false;
  studioUrl = '';
  const wrap = $('#studioWrap');
  if (wrap.hidden) return;
  wrap.hidden = true;
  $('#studioFrame').src = 'about:blank';
  document.body.classList.remove('in-studio');
  load();
}
window.addEventListener('message', (e) => {
  const d = e && e.data;
  if (!d || typeof d !== 'object') return;
  if (d.type === 'webpage-studio-home') { closeStudio(); return; }
  if (d.type === 'webpage-studio-ready') {
    if ($('#studioWrap').hidden) return;
    studioReady = true;
    clearTimeout(studioWatchdog);
    if (studioModalOpen) closeModal(false);
    return;
  }
  if (d.type === 'webpage-studio-error') studioFailed(d.message);
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    if ($('#modal').open) return;  // the modal handles its own Escape
    if (!$('#studioWrap').hidden) { closeStudio(); return; }
    if (!$('#preview').hidden) closePreview();
  }
});

/* ---------- new project dialog ---------- */
function openDialog(tpl) {
  tplKey = tpl || 'blank';
  const sel = $('#ptpl');
  if (sel) sel.value = tplKey;
  if ($('#dhint')) $('#dhint').textContent = TEMPLATE_HINTS[tplKey] || '';
  $('#pname').value = defaultName(tplKey);
  const dlg = $('#dlg');
  if (dlg.showModal) dlg.showModal(); else dlg.setAttribute('open', '');
  promoteToast();
  setTimeout(() => { const p = $('#pname'); p.focus(); p.select(); }, 30);
}
let TEMPLATE_HINTS = {};
function defaultName(tpl) {
  const d = new Date();
  const stamp = '' + d.getFullYear() + String(d.getMonth() + 1).padStart(2, '0') + String(d.getDate()).padStart(2, '0')
    + '-' + String(d.getHours()).padStart(2, '0') + String(d.getMinutes()).padStart(2, '0');
  return (tpl === 'blank' ? 'page-' : tpl + '-') + stamp;
}
$('#new').addEventListener('click', () => openDialog('blank'));
$('#ptpl').addEventListener('change', () => {
  tplKey = $('#ptpl').value;
  if ($('#dhint')) $('#dhint').textContent = TEMPLATE_HINTS[tplKey] || '';
  $('#pname').value = defaultName(tplKey);
});
$('#ok').addEventListener('click', async () => {
  const btn = $('#ok');
  const name = $('#pname').value.trim();
  if (!name) { toast('先填项目名'); $('#pname').focus(); return; }
  btn.disabled = true;
  const label = btn.textContent;
  btn.textContent = '创建中…';
  try {
    const r = await fetch('/api/create', { method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ name: name, template: $('#ptpl').value || tplKey }) });
    const d = await r.json();
    if (!d.ok) { toast(d.error || '创建失败'); return; }
    if ($('#dlg').close) $('#dlg').close();
    load();
    toast('已创建：' + name);
  } catch (e) {
    toast('创建失败：' + e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = label;
  }
});
$('#pname').addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); $('#ok').click(); } });

/* ---------- header buttons ---------- */
// Always force-refresh on click: the 6h release cache may still point at an
// older release than the one that is actually latest right now.
$('#upd').addEventListener('click', () => checkUpdate(true));
$('#mcpPill').addEventListener('click', () => openMcpDialog());
$('#mcpConnect').addEventListener('click', () => openMcpDialog());
$('#uninst').addEventListener('click', () => {
  openModal({
    title: '卸载 Webpage Studio', sub: '程序文件、桌面和开始菜单快捷方式都会被移除',
    icon: '!', tone: 'danger',
    html: '<p>你的项目默认会保留；卸载后重新安装还能继续用。为智能体写入的 MCP 配置也会一并清理。</p>',
    check: { label: '同时删除所有项目（不可恢复，不推荐）', checked: false },
    buttons: [
      { label: '取消', ghost: true, value: false },
      { label: '卸载', danger: true, onClick: async () => {
          const removeProjects = $('#mCheck').checked;
          try {
            const r = await fetch('/api/uninstall', { method: 'POST', headers: {'Content-Type':'application/json'},
              body: JSON.stringify({ removeProjects: removeProjects }) });
            const d = await r.json();
            if (!d.ok) throw new Error(d.error || '卸载失败');
            modalLocked = true;
            $('#mIco').textContent = '✓'; $('#mIco').className = 'm-ico ok';
            $('#mTitle').textContent = '已开始卸载'; $('#mSub').hidden = true;
            $('#mBody').innerHTML = '<p>程序文件会在窗口关闭后删除。如果这个窗口没有自动关闭，手动关掉就好。</p>';
            $('#mCheckRow').hidden = true; $('#mActions').innerHTML = ''; $('#mErr').hidden = true;
            setProgress(null);
            setTimeout(() => { try { window.close(); } catch (e) {} }, 600);
          } catch (e) {
            const err = $('#mErr'); err.hidden = false; err.textContent = '卸载失败：' + e.message;
          }
        } },
    ],
  });
});
$('#copy').addEventListener('click', () => {
  navigator.clipboard.writeText($('#mcp').value).then(() => toast('已复制'), () => toast('复制失败，请手动选择'));
});
$('#refresh').addEventListener('click', load);
window.addEventListener('focus', () => refreshMcp());
setInterval(() => refreshMcp(), 9000);
const deepProject = new URLSearchParams(location.search).get('project');
if (deepProject) {
  fetch('/api/open', { method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ name: deepProject }) })
    .then((r) => r.json()).then((d) => { if (d.ok) openStudio(d.url); });
} else {
  // Only warm the project list; preview stays user-triggered (the agent's own
  // sidebar shows the live preview of whatever the agent just built).
  load().then((list) => {
    if (!seenProjects) {
      seenProjects = {};
      (list || []).forEach((p) => { seenProjects[p.name] = p.mtime; });
    }
  });
}
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    server_version = "WebpageStudioHub/1.0"

    def log_message(self, *a):
        pass

    def _json(self, data, code=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n).decode("utf-8") or "{}")

    def _bytes(self, body, ctype, code=200, cache="no-store"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(body)

    def _serve_preview(self, raw_path, query):
        """Serve <project>/dist for the sidebar preview, building it when stale."""
        rest = raw_path[len("/preview/"):]
        name, _, sub = rest.partition("/")
        name = unquote(name)
        sub = unquote(sub) or "index.html"
        if not name or "/" in name or "\\" in name or name.startswith("."):
            return self._bytes(b"bad project", "text/plain; charset=utf-8", 400)
        force = query.get("fresh", ["0"])[0] not in ("0", "", "false")
        try:
            dist = ensure_dist(name, force=force)
        except ValueError as exc:
            msg = ("<meta charset='utf-8'><body style='font:14px/1.6 sans-serif;padding:24px;color:#555'>"
                   "<b>预览暂时不可用</b><p>%s</p></body>" % str(exc)).encode("utf-8")
            return self._bytes(msg, "text/html; charset=utf-8", 404)
        root = os.path.abspath(dist)
        target = os.path.abspath(os.path.join(root, sub))
        if target != root and not target.startswith(root + os.sep):
            return self._bytes(b"forbidden", "text/plain; charset=utf-8", 403)
        if os.path.isdir(target):
            target = os.path.join(target, "index.html")
        if not os.path.isfile(target):
            return self._bytes(b"not found", "text/plain; charset=utf-8", 404)
        ctype = mimetypes.guess_type(target)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json", "image/svg+xml"):
            ctype += "; charset=utf-8"
        with open(target, "rb") as fh:
            data = fh.read()
        return self._bytes(data, ctype)

    def do_GET(self):
        path = urlparse(self.path).path
        query = parse_qs(urlparse(self.path).query)
        if path.startswith("/preview/"):
            return self._serve_preview(path, query)
        if path == "/":
            body = HUB_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/ping":
            self._json({"ok": True, "version": version(), "pid": os.getpid()})
        elif path == "/api/projects":
            self._json({"ok": True, "workspace": WORKSPACE, "projects": projects()})
        elif path == "/api/workspace":
            self._json({"ok": True, "workspace": WORKSPACE,
                        "exists": os.path.isdir(WORKSPACE), "count": len(projects())})
        elif path == "/api/update":
            query = parse_qs(urlparse(self.path).query)
            force = query.get("force", ["0"])[0] not in ("0", "", "false")
            if force or not UPDATE["result"]:
                check_update(force=force)
            self._json({"ok": True, "update": UPDATE["result"], "checked": UPDATE["at"]})
        elif path == "/api/update/job":
            self._json(dict(UPDATE_JOB))
        elif path == "/api/mcp":
            self._json(mcp_state())
        elif path == "/api/config":
            self._json({
                "ok": True,
                "workspace": WORKSPACE,
                "python": sys.executable,
                "mcp": os.path.join(APP, "mcp_server.py"),
                "mcpConfig": mcp_config_text(),
                "mcpConfigPath": os.path.join(APP, "mcp-config.json"),
                "templates": [list(t) for t in TEMPLATES],
                "version": version(),
                "update": UPDATE["result"],
            })
        else:
            self._json({"ok": False, "error": "not found"}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            data = self._body()
            if path == "/api/create":
                p = create(data.get("name"), data.get("template") or "landing")
                return self._json({"ok": True, "path": p})
            if path == "/api/open":
                url = open_project(data.get("name"))
                return self._json({"ok": True, "url": url})
            if path == "/api/window":
                url = data.get("url") or open_project(data.get("name"))
                app = open_app_window(url)
                return self._json({"ok": True, "url": url, "appWindow": app})
            if path == "/api/import":
                return self._json(import_projects(data.get("path")))
            if path == "/api/workspace":
                return self._json(set_workspace(data.get("path"), move=bool(data.get("move"))))
            if path == "/api/pick-folder":
                return self._json(pick_folder(data.get("title") or "选择文件夹"))
            if path == "/api/update/apply":
                return self._json(start_update())
            if path == "/api/mcp/configure":
                return self._json(configure_mcp_clients())
            if path == "/api/uninstall":
                cmd = [sys.executable, os.path.join(APP, "uninstall.py"),
                       "--dest", APP, "--workspace", WORKSPACE, "--yes", "--from-hub"]
                if data.get("removeProjects"):
                    cmd.append("--remove-projects")
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=0x00000008 if os.name == "nt" else 0)
                if SERVER is not None:
                    threading.Timer(1.4, SERVER.shutdown).start()
                return self._json({"ok": True})
            if path == "/api/delete":
                dest = move_to_trash(data.get("name"))
                return self._json({"ok": True, "path": dest})
            if path == "/api/reveal":
                p = os.path.join(WORKSPACE, data.get("name"))
                if os.path.isdir(p):
                    try:
                        if os.name == "nt":
                            os.startfile(p)
                        elif sys.platform == "darwin":
                            subprocess.Popen(["open", p])
                        else:
                            subprocess.Popen(["xdg-open", p])
                    except Exception:
                        pass
                return self._json({"ok": True})
            return self._json({"ok": False, "error": "not found"}, 404)
        except ValueError as exc:
            return self._json({"ok": False, "error": str(exc)}, 400)
        except Exception as exc:
            return self._json({"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}, 500)


class HubServer(ThreadingHTTPServer):
    """HTTP server that never shares its port with a second hub instance.

    Windows' SO_REUSEADDR lets several processes bind the same port, which
    used to leave old hubs (with stale code or workspace) answering requests
    alongside the new one. SO_EXCLUSIVEADDRUSE makes the second bind fail so
    the launcher can hand the user the already-running instance instead.
    """
    daemon_threads = True
    allow_reuse_address = False

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            try:
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            except OSError:
                pass
        return super().server_bind()


def main():
    global WORKSPACE, APP_PROFILE, SERVER, PORT
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", default=None,
                    help="override the saved project folder (defaults to <app>/.workspace)")
    ap.add_argument("--port", type=int, default=5273)
    ap.add_argument("--open", action="store_true", help="open the window once the hub is up")
    ap.add_argument("--browser", action="store_true", help="open in the default browser instead of an app window")
    args = ap.parse_args()
    explicit = bool(args.workspace)
    WORKSPACE = os.path.abspath(os.path.expanduser(
        args.workspace or saved_workspace() or default_workspace()))
    APP_PROFILE = os.path.join(APP, ".app-profile")
    os.makedirs(WORKSPACE, exist_ok=True)
    PORT = args.port
    url = "http://127.0.0.1:%d/" % PORT

    # A second launch (double-clicked shortcut while running, or a relaunch
    # after an update) must not die silently on a busy port: reuse the running
    # hub and just bring up its window.
    if hub_alive(PORT):
        if args.open:
            if args.browser:
                webbrowser.open(url)
            else:
                threading.Timer(0.2, lambda: open_app_window(url)).start()
        return

    try:
        SERVER = HubServer(("127.0.0.1", PORT), Handler)
    except OSError:
        # Either another hub won a simultaneous launch race, or some unrelated
        # program owns the default port. Prefer handing over to a real hub;
        # otherwise listen on the next free port.
        time.sleep(0.5)
        if hub_alive(PORT):
            if args.open:
                if args.browser:
                    webbrowser.open(url)
                else:
                    threading.Timer(0.2, lambda: open_app_window(url)).start()
            return
        PORT = free_port(PORT + 1)
        SERVER = HubServer(("127.0.0.1", PORT), Handler)
        url = "http://127.0.0.1:%d/" % PORT
    try:
        with open(os.path.join(APP, ".hub-port"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write("%d\n" % PORT)
    except OSError:
        pass
    write_local_mcp_config()
    if not explicit:
        if saved_workspace() is None:
            persist_workspace(WORKSPACE)
        threading.Thread(target=sync_mcp_workspace, daemon=True).start()
    print("Webpage Studio")
    print("  workspace: %s" % WORKSPACE)
    print("  hub:       %s" % url)
    print("  press Ctrl+C to stop")
    sys.stdout.flush()
    threading.Thread(target=check_update, daemon=True).start()
    if args.open:
        if args.browser:
            threading.Timer(0.8, lambda: webbrowser.open(url)).start()
        else:
            threading.Timer(0.8, lambda: open_app_window(url)).start()
    try:
        SERVER.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
