#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local workbench server for webpage-studio.

Serves the visual editor, the live preview of the project, and a tiny JSON API
for saving changes. Standard library only.

Usage:
    python workbench.py <project-dir> [--port 5173] [--open] [--no-open]
"""

import argparse
import base64
import json
import mimetypes
import os
import re
import socket
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from studio.render import (  # noqa: E402
    load_elements, normalize, render_page,
)
from studio.schema import public_schema  # noqa: E402
from check import check_site  # noqa: E402

PROJECT = ""
EDITOR_DIR = os.path.join(SKILL, "assets", "workbench")
LOCK = threading.Lock()

# Unsaved site snapshots rendered purely in memory for the live canvas
# (POST /api/preview -> GET /live/<page>). Never written to the project.
LIVE = {"token": 0, "files": {}}


def prefs_path():
    """Per-user editor preferences (outside any project folder)."""
    base = os.environ.get("LOCALAPPDATA") if os.name == "nt" else None
    if base:
        return os.path.join(base, "WebpageStudio", "prefs.json")
    return os.path.join(os.path.expanduser("~"), ".webpage-studio", "prefs.json")


def load_prefs():
    prefs = {"autosave": True}
    try:
        with open(prefs_path(), encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and isinstance(data.get("autosave"), bool):
            prefs["autosave"] = data["autosave"]
    except Exception:
        pass
    return prefs


def save_prefs(updates):
    prefs = load_prefs()
    if isinstance(updates, dict) and isinstance(updates.get("autosave"), bool):
        prefs["autosave"] = updates["autosave"]
    try:
        path = prefs_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(prefs, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except OSError:
        pass
    return prefs

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
}


def ctype(path):
    return CONTENT_TYPES.get(os.path.splitext(path)[1].lower()) or \
        mimetypes.guess_type(path)[0] or "application/octet-stream"


def safe_path(root, rel):
    root_real = os.path.realpath(root)
    target = os.path.realpath(os.path.join(root_real, rel.lstrip("/")))
    if target != root_real and not target.startswith(root_real + os.sep):
        return None
    return target


def slugify(text, fallback="site"):
    s = re.sub(r"[^A-Za-z0-9\-]+", "-", str(text or "")).strip("-").lower()
    return s or fallback


class Handler(BaseHTTPRequestHandler):
    server_version = "WebpageStudio/1.0"

    def log_message(self, fmt, *args):
        pass

    # ---------------------------------------------------------------- utils
    def _send(self, code, body, ctype_="application/json; charset=utf-8", extra=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype_)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, data, code=200):
        self._send(code, json.dumps(data, ensure_ascii=False))

    def _err(self, message, code=400):
        self._json({"ok": False, "error": message}, code)

    def _file(self, path):
        if not path or not os.path.isfile(path):
            self._err("not found", 404)
            return
        with open(path, "rb") as fh:
            data = fh.read()
        self._send(200, data, ctype(path))

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > 32 * 1024 * 1024:
            raise ValueError("body too large")
        raw = self.rfile.read(length) if length else b""
        return raw

    # ------------------------------------------------------------------ GET
    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            return self._file(os.path.join(EDITOR_DIR, "index.html"))
        if path.startswith("/editor/"):
            return self._file(safe_path(EDITOR_DIR, path[len("/editor/"):]))
        if path.startswith("/preview/"):
            rel = path[len("/preview/"):] or "index.html"
            target = safe_path(PROJECT, rel)
            if target and os.path.isdir(target):
                target = os.path.join(target, "index.html")
            return self._file(target)
        if path.startswith("/live/"):
            rel = path[len("/live/"):] or "index.html"
            html = LIVE["files"].get(rel)
            if html is not None:
                return self._send(200, html, "text/html; charset=utf-8")
            # relative assets (assets/images/...) resolve under /live/ as well
            target = safe_path(PROJECT, rel)
            if target and os.path.isdir(target):
                target = os.path.join(target, "index.html")
            return self._file(target)
        if path == "/api/site":
            return self._json(normalize(self._load_site()))
        if path == "/api/schema":
            return self._json(public_schema(load_elements(PROJECT)))
        if path == "/api/elements":
            return self._json({"ok": True, "elements": load_elements(PROJECT)})
        if path == "/api/prefs":
            return self._json(dict(ok=True, **load_prefs()))
        if path == "/api/export":
            return self._export(query)
        return self._err("not found: %s" % path, 404)

    # ----------------------------------------------------------------- POST
    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path == "/api/save":
                return self._save()
            if path == "/api/preview":
                return self._preview()
            if path == "/api/prefs":
                return self._set_prefs()
            if path == "/api/upload":
                return self._upload()
            if path == "/api/elements":
                return self._save_elements()
            if path == "/api/rebuild":
                site = self._load_site()
                self._write_build(site)
                return self._json({"ok": True})
        except ValueError as exc:
            return self._err(str(exc))
        except Exception as exc:  # keep the workbench alive, report the reason
            return self._err("%s: %s" % (type(exc).__name__, exc), 500)
        return self._err("not found: %s" % path, 404)

    # -------------------------------------------------------------- helpers
    def _load_site(self):
        with open(os.path.join(PROJECT, "site.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def _write_build(self, site):
        site = normalize(site)
        elements = load_elements(PROJECT)
        with LOCK:
            tmp = os.path.join(PROJECT, "site.json.tmp")
            with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(site, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, os.path.join(PROJECT, "site.json"))
            for page in site["pages"]:
                html = render_page(site, page["id"], elements)
                with open(os.path.join(PROJECT, page["file"]), "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(html)
        return True

    def _save(self):
        raw = self._body()
        data = json.loads(raw.decode("utf-8") or "{}")
        site = data.get("site")
        if not isinstance(site, dict):
            return self._err("body must be {site: {...}}")
        site = normalize(site)
        warnings = [i for i in check_site(site, PROJECT) if i["level"] != "FAIL"]
        self._write_build(site)
        self._json({
            "ok": True,
            "version": int(time.time() * 1000),
            "warnings": warnings,
        })

    def _preview(self):
        """Render an unsaved site snapshot into memory only.

        Used by the workbench when auto-save is off: the canvas still shows
        structural changes but site.json / page files stay untouched.
        """
        data = json.loads(self._body().decode("utf-8") or "{}")
        site = data.get("site")
        if not isinstance(site, dict):
            return self._err("body must be {site: {...}}")
        site = normalize(site)
        elements = load_elements(PROJECT)
        files = {}
        for page in site["pages"]:
            files[page["file"]] = render_page(site, page["id"], elements)
        with LOCK:
            LIVE["token"] += 1
            LIVE["files"] = files
            token = LIVE["token"]
        self._json({"ok": True, "token": token, "files": list(files.keys())})

    def _set_prefs(self):
        data = json.loads(self._body().decode("utf-8") or "{}")
        self._json(dict(ok=True, **save_prefs(data)))

    def _upload(self):
        raw = self._body()
        data = json.loads(raw.decode("utf-8") or "{}")
        name = str(data.get("name") or "image.png")
        payload = str(data.get("data") or "")
        m = re.match(r"data:image/([a-zA-Z0-9.+-]+);base64,(.*)$", payload, re.S)
        if not m:
            return self._err("expected a data:image/...;base64 payload")
        ext = m.group(1).lower().replace("jpeg", "jpg").replace("svg+xml", "svg")
        if ext not in ("png", "jpg", "webp", "gif", "svg"):
            return self._err("unsupported image type: %s" % ext)
        blob = base64.b64decode(m.group(2))
        if len(blob) > 12 * 1024 * 1024:
            return self._err("image larger than 12 MB")

        stem = os.path.splitext(os.path.basename(name))[0]
        stem = re.sub(r"[^\w\-\u4e00-\u9fff]+", "-", stem).strip("-") or "image"
        filename = "%s-%d.%s" % (stem[:48], int(time.time() * 1000) % 1000000, ext)
        folder = os.path.join(PROJECT, "assets", "images")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, filename), "wb") as fh:
            fh.write(blob)
        self._json({"ok": True, "url": "assets/images/%s" % filename})

    def _save_elements(self):
        data = json.loads(self._body().decode("utf-8") or "{}")
        elems = data.get("elements")
        if not isinstance(elems, list):
            return self._err("body must be {elements: [...]}")
        clean = []
        seen = set()
        for el in elems:
            if not isinstance(el, dict):
                continue
            t = str(el.get("type") or "").strip()
            if not t or t in seen:
                continue
            seen.add(t)
            clean.append({
                "type": t,
                "label": str(el.get("label") or t),
                "icon": str(el.get("icon") or "◆"),
                "description": str(el.get("description") or ""),
                "fields": el.get("fields") if isinstance(el.get("fields"), list) else [],
                "defaults": el.get("defaults") if isinstance(el.get("defaults"), dict) else {},
                "html": str(el.get("html") or ""),
                "css": str(el.get("css") or ""),
            })
        with LOCK:
            tmp = os.path.join(PROJECT, "elements.json.tmp")
            with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(clean, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, os.path.join(PROJECT, "elements.json"))
        self._json({"ok": True, "elements": clean})

    def _export(self, query):
        site = normalize(self._load_site())
        elements = load_elements(PROJECT)
        html = render_page(site, elements=elements)
        if query.get("download"):
            from build import inline_images, export_zip
            name = slugify((site.get("meta") or {}).get("title"))
            if len(site["pages"]) > 1:
                import tempfile
                tmpdir = tempfile.mkdtemp()
                target = os.path.join(tmpdir, name + ".zip")
                export_zip(PROJECT, site, elements, target)
                with open(target, "rb") as fh:
                    blob = fh.read()
                self._send(200, blob, "application/zip", {
                    "Content-Disposition": 'attachment; filename="%s.zip"' % name,
                })
                return
            html = inline_images(html, PROJECT)
            self._send(200, html, "text/html; charset=utf-8", {
                "Content-Disposition": 'attachment; filename="%s.html"' % name,
            })
            return
        dist = os.path.join(PROJECT, "dist")
        if os.path.isdir(dist):
            import shutil
            shutil.rmtree(dist)
        os.makedirs(dist)
        with open(os.path.join(dist, "index.html"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(html)
        assets = os.path.join(PROJECT, "assets")
        if os.path.isdir(assets):
            import shutil
            shutil.copytree(assets, os.path.join(dist, "assets"))
        return self._json({"ok": True, "path": dist})


class WorkbenchServer(ThreadingHTTPServer):
    """Exclusive loopback listener: never share a port with another workbench.

    Windows' SO_REUSEADDR lets a second process bind a port that is already
    listening, so two workbench instances (or hub + workbench) could silently
    split requests. SO_EXCLUSIVEADDRUSE turns that into a clean bind failure.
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


def pick_port(preferred, strict=False):
    last = None
    for port in range(preferred, preferred + 30):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            else:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError as exc:
                last = exc
                if strict:
                    break
                continue
    raise SystemExit("port %d is not available: %s" % (preferred, last))


def main():
    global PROJECT
    ap = argparse.ArgumentParser(description="webpage-studio workbench")
    ap.add_argument("project")
    ap.add_argument("--port", type=int, default=5173)
    ap.add_argument("--open", action="store_true", help="open the editor in a browser")
    ap.add_argument("--no-open", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()

    PROJECT = os.path.abspath(args.project)
    if not os.path.isfile(os.path.join(PROJECT, "site.json")):
        raise SystemExit("site.json not found in %s" % PROJECT)
    if not os.path.isdir(EDITOR_DIR):
        raise SystemExit("editor assets missing: %s" % EDITOR_DIR)

    # --no-open means hub / MCP started us for a specific URL; fail loudly
    # instead of silently moving to another port that the caller won't know.
    port = pick_port(args.port, strict=bool(args.no_open))
    server = WorkbenchServer(("127.0.0.1", port), Handler)
    url = "http://127.0.0.1:%d/" % port

    print("Webpage Studio")
    print("  project: %s" % PROJECT)
    print("  editor:  %s" % url)
    print("  press Ctrl+C to stop")
    sys.stdout.flush()

    if args.open and not args.no_open:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
