#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Webpage Studio MCP server (stdio, JSON-RPC 2.0, no dependencies).

Lets an existing agent create projects, edit site.json, add pages, open the
visual workbench and export the result. Works with any MCP-capable client.

Env:
    WEBPAGE_STUDIO_HOME   workspace directory (default ~/WebpageStudio)
"""

import json
import mimetypes
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Windows pipes default to the ANSI code page (cp936 on Chinese systems), which
# garbles or crashes UTF-8 JSON-RPC traffic as soon as Chinese text appears
# (tool results with curly quotes / ©, Chinese arguments from the client).
# Force UTF-8 on all three stdio streams for this process.
for _stream in (sys.stdin, sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

APP = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(APP, "engine")
SCRIPTS = os.path.join(ENGINE, "scripts")
sys.path.insert(0, SCRIPTS)


def _workspace_arg():
    argv = sys.argv[1:]
    for i, item in enumerate(argv):
        if item == "--workspace" and i + 1 < len(argv):
            return os.path.abspath(os.path.expanduser(argv[i + 1]))
        if item.startswith("--workspace="):
            return os.path.abspath(os.path.expanduser(item.split("=", 1)[1]))
    return None


WORKSPACE = (_workspace_arg()
             or os.environ.get("WEBPAGE_STUDIO_HOME")
             or os.path.join(os.path.expanduser("~"), "WebpageStudio"))

from studio.render import load_elements, normalize, render_page, load_site  # noqa: E402
from studio.schema import public_schema  # noqa: E402

RUNNING = {}

try:
    from update_check import check as check_release, current_version  # noqa: E402
except Exception:  # pragma: no cover
    check_release = None
    current_version = lambda: "0.0.0"  # noqa: E731

# The desktop hub shows "MCP 已连接" once a client has actually spawned this
# server. A tiny heartbeat in the temp dir is all it takes; the hub treats it
# as stale after ~45s, which also covers a forcefully killed process.
HEARTBEAT_PATH = os.path.join(tempfile.gettempdir(), "webpage-studio-mcp-state.json")


def heartbeat(remove=False):
    try:
        if remove:
            with open(HEARTBEAT_PATH, "r", encoding="utf-8") as fh:
                current = json.load(fh)
            if int(current.get("pid") or 0) != os.getpid():
                return
            os.remove(HEARTBEAT_PATH)
            return
        payload = {"pid": os.getpid(), "ts": time.time(),
                   "version": current_version(), "workspace": WORKSPACE}
        tmp = HEARTBEAT_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        os.replace(tmp, HEARTBEAT_PATH)
    except Exception:
        pass

# MCP Apps (SEP-1865): hosts such as WorkBuddy render a tool's UI resource in
# their side panel as soon as the tool is called, so studio_export can show the
# finished page without the user (or the model) opening anything by hand.
APP_MIME = "text/html;profile=mcp-app"
UI_URI = "ui://webpage-studio/export-preview.html"

APP_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Webpage Studio 预览</title>
<style>
:root{--bg:#f6f5f2;--panel:#fff;--ink:#1c1c1e;--muted:#6b6b72;--line:#e3e1db;--soft:#efede8;--accent:#4e5eeb;--ok:#1f9d55;--warn:#c2410c}
:root[data-theme="dark"]{--bg:#151619;--panel:#1e1f23;--ink:#f1f1f3;--muted:#9b9ba4;--line:#2e3037;--soft:#27282e;--accent:#8c97ff;--ok:#3ecf7a;--warn:#fb923c}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#151619;--panel:#1e1f23;--ink:#f1f1f3;--muted:#9b9ba4;--line:#2e3037;--soft:#27282e;--accent:#8c97ff;--ok:#3ecf7a;--warn:#fb923c}}
*{box-sizing:border-box}
html,body{margin:0;padding:0;height:100%;background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;-webkit-font-smoothing:antialiased}
#root{display:flex;flex-direction:column;height:100vh;min-height:240px}
header{display:flex;align-items:center;gap:8px;padding:8px 12px;min-height:44px;background:var(--panel);border-bottom:1px solid var(--line);font-size:12px;flex:none}
.dot{width:8px;height:8px;border-radius:50%;background:var(--muted);flex:none}
.dot.ok{background:var(--ok)}.dot.busy{background:var(--accent);animation:pulse 1s ease-in-out infinite}.dot.warn{background:var(--warn)}
@keyframes pulse{0%,100%{opacity:.35}50%{opacity:1}}
strong#title{font-size:13px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:45%}
.sub{color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:1;min-width:0}
.sp{flex:none}
.btn{appearance:none;border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:7px;padding:4px 10px;font-size:12px;line-height:1.4;cursor:pointer;font-family:inherit;text-decoration:none;white-space:nowrap;flex:none}
.btn:hover{border-color:var(--accent);color:var(--accent)}
.btn[hidden]{display:none}
#stage{position:relative;flex:1;min-height:0;background:var(--bg)}
#frame{position:absolute;inset:0;width:100%;height:100%;border:0;background:#fff}
#frame[hidden]{display:none}
#empty{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding:24px;text-align:center}
#empty[hidden]{display:none}
.card{max-width:340px;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px 18px 16px}
.card h1{margin:0 0 6px;font-size:14px;font-weight:600}
.card p{margin:0;font-size:12px;line-height:1.6;color:var(--muted);word-break:break-word}
</style>
</head>
<body>
<div id="root">
  <header>
    <span class="dot" id="dot"></span>
    <strong id="title">Webpage Studio</strong>
    <span class="sub" id="sub">等待导出结果…</span>
    <span class="sp"></span>
    <a class="btn" id="openLink" target="_blank" rel="noopener" hidden>新标签打开</a>
    <button class="btn" id="refresh" type="button">刷新</button>
  </header>
  <div id="stage">
    <div id="empty"><div class="card">
      <h1 id="emptyTitle">正在准备预览…</h1>
      <p id="emptyText">导出完成后，成品页面会直接显示在这里。</p>
    </div></div>
    <iframe id="frame" title="导出预览" hidden></iframe>
  </div>
</div>
<script>
(function () {
  'use strict';
  var pending = {}, seq = 0;
  var project = '', currentUrl = '', gotResult = false, refreshTimer = 0;
  var $ = function (id) { return document.getElementById(id); };

  function send(msg) {
    try { window.parent.postMessage(msg, '*'); } catch (e) {}
  }
  function request(method, params) {
    return new Promise(function (resolve, reject) {
      var id = 'wb-preview-' + (++seq);
      pending[id] = { resolve: resolve, reject: reject };
      send({ jsonrpc: '2.0', id: id, method: method, params: params || {} });
      setTimeout(function () {
        if (pending[id]) { delete pending[id]; reject(new Error('timeout')); }
      }, 8000);
    });
  }
  function setStatus(text, mode) {
    $('dot').className = 'dot' + (mode ? ' ' + mode : '');
    $('sub').textContent = text;
  }
  function applyTheme(ctx) {
    var theme = ctx && typeof ctx === 'object' ? ctx.theme : null;
    if (theme === 'dark' || theme === 'light') document.documentElement.setAttribute('data-theme', theme);
  }
  function notifySize() {
    var root = $('root');
    if (!root) return;
    var h = Math.round(root.getBoundingClientRect().height);
    var w = Math.round(document.documentElement.clientWidth);
    if (h > 0) send({ jsonrpc: '2.0', method: 'ui/notifications/size-changed', params: { width: w, height: h } });
  }

  function showPage(data) {
    if (!data || !data.previewUrl) return false;
    if (data.project) project = data.project;
    $('title').textContent = data.title || data.project || '预览';
    $('sub').textContent = data.project || '';
    $('openLink').href = data.previewUrl;
    $('openLink').hidden = false;
    if (data.previewUrl !== currentUrl) {
      currentUrl = data.previewUrl;
      $('frame').hidden = false;
      $('empty').hidden = true;
      $('frame').src = data.previewUrl;
    }
    setStatus('已更新', 'ok');
    return true;
  }

  function unpack(res) {
    if (!res || typeof res !== 'object') return null;
    var body = res.result && typeof res.result === 'object' ? res.result : res;
    if (body.structuredContent && typeof body.structuredContent === 'object') return body.structuredContent;
    var content = Array.isArray(body.content) ? body.content : [];
    for (var i = 0; i < content.length; i++) {
      var c = content[i];
      if (c && c.type === 'text' && typeof c.text === 'string') {
        try {
          var parsed = JSON.parse(c.text);
          if (parsed && typeof parsed === 'object') return parsed;
        } catch (e) {}
      }
    }
    return null;
  }

  function onToolResult(params) {
    gotResult = true;
    clearTimeout(refreshTimer);
    if (params && params.isError) {
      var body = params.content && params.content[0] && params.content[0].text ? params.content[0].text : '导出失败';
      setStatus('导出失败', 'warn');
      $('emptyTitle').textContent = '导出失败';
      $('emptyText').textContent = body;
      return;
    }
    var data = unpack(params);
    if (data) showPage(data);
    else {
      setStatus('已收到导出结果', 'ok');
      $('emptyTitle').textContent = '预览已生成';
      $('emptyText').textContent = '在支持内嵌预览的宿主里会自动显示页面；其他宿主请用返回的 index 路径打开。';
    }
  }

  function onToolInput(params) {
    var args = params && params.arguments;
    if (args && typeof args.project === 'string') {
      project = args.project;
      $('title').textContent = project;
    }
    // Live-open hosts show the panel before the tool finishes. If no result
    // arrives shortly (e.g. a replayed artifact from history), ask for one.
    clearTimeout(refreshTimer);
    refreshTimer = setTimeout(function () {
      if (!currentUrl && project) refresh();
    }, 1500);
  }

  function refresh() {
    if (!project) { setStatus('没有可预览的项目', 'warn'); return; }
    setStatus('正在重新构建…', 'busy');
    request('tools/call', { name: 'studio_preview', arguments: { project: project } })
      .then(function (res) {
        var body = res && res.result ? res.result : res;
        if (body && body.isError) {
          setStatus('刷新失败', 'warn');
          return;
        }
        var data = unpack(res);
        if (!data || !showPage(data)) setStatus('刷新完成，但仍无预览地址', 'warn');
      })
      .catch(function () { setStatus('刷新超时', 'warn'); });
  }

  window.addEventListener('message', function (ev) {
    var m = ev.data;
    if (!m || typeof m !== 'object' || m.jsonrpc !== '2.0') return;
    if (m.id !== undefined && m.id !== null && ('result' in m || 'error' in m)) {
      var p = pending[m.id];
      if (p) {
        delete pending[m.id];
        if (m.error) p.reject(new Error(m.error.message || 'error')); else p.resolve(m.result);
        return;
      }
    }
    if (m.method === 'ui/notifications/tool-result') { onToolResult(m.params); return; }
    if (m.method === 'ui/notifications/tool-input') { onToolInput(m.params); return; }
    if (m.method === 'ui/notifications/host-context-changed') { applyTheme(m.params); return; }
    if (m.method === 'ui/notifications/tool-cancelled') { setStatus('已取消', 'warn'); return; }
    if (m.id !== undefined && m.id !== null && typeof m.method === 'string') {
      if (m.method === 'ping' || m.method === 'ui/resource-teardown') send({ jsonrpc: '2.0', id: m.id, result: {} });
      else send({ jsonrpc: '2.0', id: m.id, error: { code: -32601, message: 'unsupported method: ' + m.method } });
    }
  });

  $('refresh').addEventListener('click', refresh);
  window.addEventListener('resize', notifySize);

  function boot() {
    request('ui/initialize', {
      protocolVersion: '2025-06-18',
      appInfo: { name: 'webpage-studio-preview', version: '1.0.0' },
      appCapabilities: { availableDisplayModes: ['inline', 'fullscreen'] }
    }).then(function (info) {
      send({ jsonrpc: '2.0', method: 'ui/notifications/initialized' });
      if (info && info.hostContext) applyTheme(info.hostContext);
    }).catch(function () {
      send({ jsonrpc: '2.0', method: 'ui/notifications/initialized' });
    });
    setTimeout(notifySize, 60);
    setTimeout(notifySize, 400);
  }
  boot();
})();
</script>
</body>
</html>
"""


TOOLS = [
    {
        "name": "studio_list_templates",
        "description": "List built-in page templates and theme presets.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "studio_list_projects",
        "description": "List projects in the studio workspace.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "studio_create_project",
        "description": "Create a project from a template (blank, landing, portfolio, product, event, form). For a premium / high-end look do not pick a template: set theme.style=premium and follow references/premium-prompt.md.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "template": {"type": "string"},
                "title": {"type": "string"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "studio_list_pages",
        "description": "List pages of a project with their files and section counts.",
        "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}}, "required": ["project"]},
    },
    {
        "name": "studio_add_page",
        "description": "Add a page to a project, optionally copying the current home page sections.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "name": {"type": "string"},
                "copy_home": {"type": "boolean"},
                "in_nav": {"type": "boolean"},
            },
            "required": ["project", "name"],
        },
    },
    {
        "name": "studio_get_site",
        "description": "Read the full site.json model of a project (pages, sections, theme).",
        "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}}, "required": ["project"]},
    },
    {
        "name": "studio_update_site",
        "description": "Replace the project's site model and rebuild every page. Send the whole normalized site object.",
        "inputSchema": {
            "type": "object",
            "properties": {"project": {"type": "string"}, "site": {"type": "object"}},
            "required": ["project", "site"],
        },
    },
    {
        "name": "studio_update_page",
        "description": "Replace one page's sections and rebuild the project.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "page": {"type": "string"},
                "sections": {"type": "array"},
            },
            "required": ["project", "page", "sections"],
        },
    },
    {
        "name": "studio_list_elements",
        "description": "List built-in and project custom elements with their fields.",
        "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}}},
    },
    {
        "name": "studio_open_workbench",
        "description": "Start the visual workbench for a project and return its local URL.",
        "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}}, "required": ["project"]},
    },
    {
        "name": "studio_check_update",
        "description": "Compare this install with the latest GitHub release. Returns current/latest version, whether an update exists, release notes and download links. Safe when offline.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string", "description": "owner/name override, defaults to WEBPAGE_STUDIO_REPO"},
                "force": {"type": "boolean", "description": "ignore the 6 hour cache"},
            },
        },
    },
    {
        "name": "studio_export",
        "description": "Build a portable dist folder (all pages, assets) for a project and return the dist path, the absolute index.html path and a previewUrl. In hosts with MCP Apps support (WorkBuddy) this tool opens the finished page in the right-hand preview panel automatically, so do not call present_files afterwards. In other hosts (Claude Desktop, Cursor, etc.) open the returned index path with the host preview tool (e.g. present_files) right after calling this.",
        "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}}, "required": ["project"]},
        "_meta": {"ui": {"resourceUri": UI_URI}},
    },
    {
        "name": "studio_preview",
        "description": "Rebuild a project and return a fresh previewUrl. Used by the export preview panel to refresh itself; not meant to be called directly by the model.",
        "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}}, "required": ["project"]},
        "_meta": {"ui": {"visibility": ["app"]}},
    },
]


def workspace():
    os.makedirs(WORKSPACE, exist_ok=True)
    return WORKSPACE


def project_path(name):
    p = name if os.path.isabs(name) else os.path.join(workspace(), name)
    p = os.path.abspath(p)
    if not os.path.isfile(os.path.join(p, "site.json")):
        raise ValueError("project not found: %s" % name)
    return p


def list_projects():
    ws = workspace()
    out = []
    for name in sorted(os.listdir(ws)):
        p = os.path.join(ws, name)
        if os.path.isfile(os.path.join(p, "site.json")):
            try:
                data = load_site(p)
            except (ValueError, OSError):
                continue
            out.append({
                "name": name,
                "title": (data.get("meta") or {}).get("title") or name,
                "pages": len(data.get("pages") or []),
                "path": p,
            })
    return out


def create_project(name, template="landing", title=None):
    name = re.sub(r"[^\w\-\u4e00-\u9fff]+", "-", name or "").strip("-") or "site"
    target = os.path.join(workspace(), name)
    if os.path.exists(target):
        raise ValueError("project exists: %s" % name)
    cmd = [sys.executable, os.path.join(SCRIPTS, "init_project.py"), name,
           "--dir", workspace(), "--template", template or "landing"]
    if title:
        cmd += ["--title", title]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise ValueError(res.stderr.strip() or "create failed")
    return {"name": name, "path": target}


def rebuild(project, site):
    site = normalize(site)
    path = os.path.join(project, "site.json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(site, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    elements = load_elements(project)
    for page in site["pages"]:
        with open(os.path.join(project, page["file"]), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(render_page(site, page["id"], elements))
    return site


def free_port(start=5400):
    for port in range(start, start + 40):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("no free port")


def open_workbench(project):
    key = os.path.basename(project)
    if key in RUNNING and RUNNING[key][0].poll() is None:
        return RUNNING[key][1]
    port = free_port(5400 + len(RUNNING))
    proc = subprocess.Popen(
        [sys.executable, os.path.join(SCRIPTS, "workbench.py"), project, "--no-open", "--port", str(port)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    url = "http://127.0.0.1:%d/" % port
    for _ in range(50):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.1)
    RUNNING[key] = (proc, url)
    return url


# ---------------------------------------------------------------------------
# In-process static preview server for the MCP App panel. Bound to 127.0.0.1
# on an ephemeral port, serves project files (so relative assets and videos
# resolve) and dies together with this MCP server process.
# ---------------------------------------------------------------------------
PREVIEW = {"httpd": None, "port": None}


class PreviewHandler(BaseHTTPRequestHandler):
    server_version = "WebpageStudioPreview/1.0"

    def log_message(self, *args):
        pass

    def do_GET(self):
        self._serve(False)

    def do_HEAD(self):
        self._serve(True)

    def _serve(self, head_only):
        path = urllib.parse.urlsplit(self.path).path
        rel = urllib.parse.unquote(path).lstrip("/")
        parts = [p for p in rel.replace("\\", "/").split("/") if p not in ("", ".")]
        if not parts or any(p == ".." or ":" in p for p in parts):
            return self.send_error(404)
        root = os.path.realpath(workspace())
        target = os.path.realpath(os.path.join(root, *parts))
        if target != root and not target.startswith(root + os.sep):
            return self.send_error(404)
        if os.path.isdir(target):
            target = os.path.join(target, "index.html")
        if not os.path.isfile(target):
            return self.send_error(404)
        size = os.path.getsize(target)
        ctype = mimetypes.guess_type(target)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json", "image/svg+xml"):
            ctype += "; charset=utf-8"
        start, end, status = 0, size - 1, 200
        rng = self.headers.get("Range") or ""
        if rng.startswith("bytes="):
            spec = rng[6:].split(",")[0].strip()
            first, _, last = spec.partition("-")
            try:
                if first == "":
                    start = max(0, size - int(last))
                else:
                    start = int(first)
                    if last:
                        end = min(int(last), size - 1)
                if start >= size or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", "bytes */%d" % size)
                    self.end_headers()
                    return
                status = 206
            except ValueError:
                start, end, status = 0, size - 1, 200
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-store")
        if status == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        if head_only:
            return
        try:
            with open(target, "rb") as fh:
                fh.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = fh.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass


class PreviewHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False


def preview_origin():
    """Start the loopback preview server on first use and return its origin."""
    if PREVIEW["httpd"] is None:
        try:
            httpd = PreviewHTTPServer(("127.0.0.1", 0), PreviewHandler)
        except OSError:
            return None
        PREVIEW["httpd"] = httpd
        PREVIEW["port"] = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, name="studio-preview-http", daemon=True).start()
    return "http://127.0.0.1:%d" % PREVIEW["port"]


def export_project(project):
    dist = os.path.join(project, "dist")
    site = normalize(load_site(project))
    elements = load_elements(project)
    if os.path.isdir(dist):
        import shutil
        shutil.rmtree(dist)
    os.makedirs(dist)
    for page in site["pages"]:
        with open(os.path.join(dist, page["file"]), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(render_page(site, page["id"], elements))
    assets = os.path.join(project, "assets")
    if os.path.isdir(assets):
        import shutil
        shutil.copytree(assets, os.path.join(dist, "assets"))
    index = os.path.join(dist, "index.html")
    name = os.path.basename(project)
    title = (site.get("meta") or {}).get("title") or name
    out = {
        "ok": True,
        "project": name,
        "title": title,
        "path": dist,
        "index": index,
        "previewUrl": None,
        "hint": ("The export opens automatically in the side preview panel on hosts that support MCP Apps. "
                 "On other hosts, open `index` with the host preview tool (e.g. present_files)."),
    }
    origin = preview_origin()
    if origin:
        mtime = int(os.path.getmtime(index) * 1000)
        out["previewUrl"] = "%s/%s/dist/index.html?v=%d" % (origin, urllib.parse.quote(name), mtime)
    return out


def call_tool(name, args):
    args = args or {}
    if name == "studio_list_templates":
        return {"templates": ["blank", "landing", "portfolio", "product", "event", "form"],
                "presets": [p["key"] for p in public_schema()["presets"]]}
    if name == "studio_list_projects":
        return {"projects": list_projects()}
    if name == "studio_create_project":
        return create_project(args.get("name"), args.get("template") or "landing", args.get("title"))
    project = project_path(args["project"]) if args.get("project") else None
    if name == "studio_list_pages":
        site = normalize(load_site(project))
        return {"pages": [{"id": p["id"], "name": p["name"], "file": p["file"],
                           "inNav": p.get("inNav"), "sections": len(p.get("sections") or [])}
                          for p in site["pages"]]}
    if name == "studio_add_page":
        site = normalize(load_site(project))
        slug = re.sub(r"[^a-z0-9]+", "-", str(args.get("name") or "page").lower()).strip("-") or "page"
        base = slug
        n = 1
        while any(p["id"] == slug for p in site["pages"]):
            n += 1
            slug = "%s-%d" % (base, n)
        sections = []
        if args.get("copy_home"):
            sections = json.loads(json.dumps(site["pages"][0]["sections"]))
            for sec in sections:
                sec["id"] = "%s-%s" % (sec.get("id"), slug)
        site["pages"].append({"id": slug, "name": args.get("name") or slug,
                              "file": slug + ".html", "inNav": bool(args.get("in_nav", True)),
                              "sections": sections})
        rebuild(project, site)
        return {"ok": True, "page": slug, "file": slug + ".html"}
    if name == "studio_get_site":
        return normalize(load_site(project))
    if name == "studio_update_site":
        site = rebuild(project, args.get("site") or {})
        return {"ok": True, "pages": len(site["pages"])}
    if name == "studio_update_page":
        site = normalize(load_site(project))
        page = next((p for p in site["pages"] if p["id"] == args.get("page") or p["file"] == args.get("page")), None)
        if not page:
            raise ValueError("page not found: %s" % args.get("page"))
        page["sections"] = args.get("sections") or []
        rebuild(project, site)
        return {"ok": True, "page": page["id"]}
    if name == "studio_list_elements":
        schema = public_schema(load_elements(project) if project else None)
        return {"elements": [{"type": e["type"], "label": e["label"], "fields": [f["key"] for f in e["fields"]]}
                             for e in schema["elements"]]}
    if name == "studio_open_workbench":
        return {"ok": True, "url": open_workbench(project)}
    if name == "studio_check_update":
        if check_release is None:
            return {"ok": False, "error": "updater module missing"}
        return check_release(repo=args.get("repo"), force=bool(args.get("force")))
    if name in ("studio_export", "studio_preview"):
        return export_project(project)
    raise ValueError("unknown tool: %s" % name)


def respond(msg_id, result=None, error=None):
    payload = {"jsonrpc": "2.0", "id": msg_id}
    if error:
        payload["error"] = {"code": -32000, "message": str(error)}
    else:
        payload["result"] = result
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    heartbeat()

    def _tick():
        while True:
            time.sleep(15)
            heartbeat()

    threading.Thread(target=_tick, daemon=True).start()
    try:
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            method = msg.get("method")
            msg_id = msg.get("id")
            if method == "initialize":
                params = msg.get("params") or {}
                respond(msg_id, {
                    "protocolVersion": params.get("protocolVersion") or "2025-06-18",
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"listChanged": False, "subscribe": False},
                        "extensions": {"io.modelcontextprotocol/ui": {"mimeTypes": [APP_MIME]}},
                    },
                    "serverInfo": {"name": "webpage-studio", "version": current_version()},
                    "instructions": ("After studio_export, the exported page opens automatically in the host's side "
                                     "preview panel when the host supports MCP Apps; otherwise open the returned "
                                     "index path with the host's preview tool."),
                })
            elif method == "notifications/initialized":
                continue
            elif method == "ping":
                respond(msg_id, {})
            elif method == "tools/list":
                respond(msg_id, {"tools": TOOLS})
            elif method == "resources/list":
                respond(msg_id, {"resources": [{
                    "uri": UI_URI,
                    "name": "Webpage Studio export preview",
                    "description": "Live preview panel shown after studio_export.",
                    "mimeType": APP_MIME,
                }]})
            elif method == "resources/templates/list":
                respond(msg_id, {"resourceTemplates": []})
            elif method == "resources/read":
                uri = (msg.get("params") or {}).get("uri")
                if uri != UI_URI:
                    respond(msg_id, error="resource not found: %s" % uri)
                    continue
                origin = preview_origin()
                csp = {}
                if origin:
                    csp = {"resourceDomains": [origin], "connectDomains": [origin], "frameDomains": [origin]}
                respond(msg_id, {"contents": [{
                    "uri": UI_URI,
                    "mimeType": APP_MIME,
                    "text": APP_HTML,
                    "_meta": {"ui": {"csp": csp, "prefersBorder": True}},
                }]})
            elif method == "tools/call":
                params = msg.get("params") or {}
                try:
                    result = call_tool(params.get("name"), params.get("arguments") or {})
                    payload = {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
                               "isError": False}
                    if isinstance(result, dict):
                        payload["structuredContent"] = result
                    respond(msg_id, payload)
                except Exception as exc:
                    respond(msg_id, {"content": [{"type": "text", "text": "%s: %s" % (type(exc).__name__, exc)}],
                                     "isError": True})
            elif msg_id is not None:
                respond(msg_id, error="method not found: %s" % method)
    finally:
        heartbeat(remove=True)


if __name__ == "__main__":
    main()
