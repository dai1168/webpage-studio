#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Webpage Studio — desktop hub.

A local project manager: create projects from three signature templates, open
any project in the visual workbench, and copy an MCP config so existing agents
can drive the same projects. Standard library only.

Run:  python hub.py [--workspace DIR] [--port 5273] [--open]
"""

import argparse
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import webbrowser
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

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
sys.path.insert(0, SCRIPTS)

WORKSPACE = os.path.join(os.path.expanduser("~"), "WebpageStudio")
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
APP_PROFILE = None  # set from --workspace in main()
REPO_URL = "https://github.com/dai1168/webpage-studio"
SERVER = None


def browser_exe():
    """Locate a Chromium browser for app-mode windows (Edge ships with Windows)."""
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


def open_app_window(url, profile=None):
    """Open `url` as its own window (no tabs, no address bar).

    Chromium's --app mode is the only dependency-free way to get a real window
    on Windows without shipping Electron or WebView2 bindings. A dedicated
    profile keeps it separate from the user's normal browsing session.
    """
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
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=0x00000008 if os.name == "nt" else 0,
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
        })
    return out


def create(name, template):
    name = re.sub(r"[^\w\-\u4e00-\u9fff]+", "-", name or "").strip("-") or "site"
    if os.path.exists(os.path.join(WORKSPACE, name)):
        raise ValueError("项目已存在：%s" % name)
    port = None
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


HUB_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Webpage Studio</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%20256%20256%22%20width%3D%22256%22%20height%3D%22256%22%20role%3D%22img%22%20aria-label%3D%22Webpage%20Studio%22%3E%20%20%20%3Cdefs%3E%20%20%20%20%20%3ClinearGradient%20id%3D%22ws%22%20x1%3D%220%22%20y1%3D%220%22%20x2%3D%221%22%20y2%3D%221%22%20gradientTransform%3D%22rotate%288%20.5%20.5%29%22%3E%20%20%20%20%20%20%20%3Cstop%20offset%3D%220%22%20stop-color%3D%22%235b6cff%22%2F%3E%20%20%20%20%20%20%20%3Cstop%20offset%3D%220.6%22%20stop-color%3D%22%238f5bff%22%2F%3E%20%20%20%20%20%20%20%3Cstop%20offset%3D%221%22%20stop-color%3D%22%23ff7ac2%22%2F%3E%20%20%20%20%20%3C%2FlinearGradient%3E%20%20%20%3C%2Fdefs%3E%20%20%20%3Crect%20x%3D%220%22%20y%3D%220%22%20width%3D%22256%22%20height%3D%22256%22%20rx%3D%2256%22%20fill%3D%22url%28%23ws%29%22%2F%3E%20%20%20%3Crect%20x%3D%2272%22%20y%3D%2272%22%20width%3D%22112%22%20height%3D%22112%22%20fill%3D%22none%22%20stroke%3D%22%23ffffff%22%20stroke-width%3D%2211%22%2F%3E%20%20%20%3Crect%20x%3D%2272%22%20y%3D%2272%22%20width%3D%2256%22%20height%3D%22112%22%20fill%3D%22%23ffffff%22%2F%3E%20%3C%2Fsvg%3E%20">
<style>
:root{--bg:#f3f3f6;--panel:#fff;--line:#e4e4ea;--ink:#17181f;--muted:#70727f;--accent:#5b6cff}
*{box-sizing:border-box}body{margin:0;font:14px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:var(--bg);color:var(--ink)}
header{display:flex;align-items:center;gap:12px;padding:16px 28px;background:var(--panel);border-bottom:1px solid var(--line)}
.ver{font-size:10.5px;padding:2px 7px;border-radius:99px;background:#ececf3;color:var(--muted)}
.upd{padding:5px 11px;border:1px solid var(--line);background:#fff;border-radius:7px;font-size:11.5px;cursor:pointer}
.upd.on{border-color:var(--accent);color:var(--accent);background:#eef0ff}
.gh{font-size:11.5px;color:var(--muted);text-decoration:none;padding:5px 8px;border:1px solid var(--line);border-radius:7px;background:#fff}
.gh:hover{color:var(--accent);border-color:var(--accent)}
.uninst{padding:5px 11px;border:1px solid var(--line);background:#fff;border-radius:7px;font-size:11.5px;color:var(--muted);cursor:pointer}
.uninst:hover{border-color:#d06a6a;color:#b23c3c}
.logo{width:32px;height:32px;border-radius:9px;display:grid;place-items:center;color:#fff;background:linear-gradient(150deg,#5b6cff,#8f5bff 60%,#ff7ac2)}
h1{font-size:16px;margin:0;letter-spacing:-.01em}header small{color:var(--muted);margin-left:auto;font-size:11px}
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
dialog .lab{display:grid;gap:6px;font-size:12px;color:var(--muted)}
dialog select,dialog .hint{font-size:12px}
dialog select{padding:8px 10px;border:1px solid var(--line);border-radius:7px;font:inherit;background:#fff}
dialog .hint{color:var(--muted)}
.projects{display:grid;gap:8px}
.project{display:flex;align-items:center;gap:12px;background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.project b{font-size:13px}.project small{color:var(--muted);font-size:11px}
.project .grow{flex:1;min-width:0}
.project a,.project button{padding:5px 10px;border-radius:7px;font-size:11.5px;border:1px solid var(--line);background:#fff;color:var(--ink);text-decoration:none;cursor:pointer}
.project button.danger{color:#c33}
.empty{color:var(--muted);font-size:12px;padding:22px;text-align:center;border:1px dashed var(--line);border-radius:10px}
.agent{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px}
.agent p{color:var(--muted);font-size:12px;margin:0 0 10px}
.agent textarea{width:100%;height:150px;font:11px/1.6 Consolas,monospace;border:1px solid var(--line);border-radius:8px;padding:10px;resize:vertical}
.agent .row{display:flex;gap:8px;margin-top:8px}
.agent button{padding:6px 12px;border:1px solid var(--line);background:#fff;border-radius:7px;font-size:11.5px;cursor:pointer}
.toast{position:fixed;bottom:22px;left:50%;transform:translateX(-50%);background:#1b1d27;color:#fff;padding:8px 14px;border-radius:8px;font-size:12px;opacity:0;transition:.2s}
.toast.on{opacity:1}
dialog{border:0;border-radius:14px;padding:0;box-shadow:0 40px 80px -30px rgba(0,0,0,.5);width:min(420px,90vw)}
dialog form{padding:20px;display:grid;gap:10px}
dialog input{padding:8px 10px;border:1px solid var(--line);border-radius:7px;font:inherit}
dialog menu{display:flex;justify-content:flex-end;gap:8px;margin:6px 0 0;padding:0}
dialog button{padding:7px 14px;border-radius:7px;border:1px solid var(--line);background:#fff;cursor:pointer}
dialog button.primary{background:var(--accent);color:#fff;border-color:var(--accent)}
</style></head><body>
<header><div class="logo">◧</div><h1>Webpage Studio</h1>
  <span class="ver" id="ver"></span>
  <small id="ws"></small>
  <button class="new" id="new">＋ 新建项目</button>
  <button class="upd" id="upd">检查更新</button>
  <a class="gh" id="gh" href="https://github.com/dai1168/webpage-studio" target="_blank" rel="noopener" title="查看源码与发布页">GitHub ↗</a>
  <button class="uninst" id="uninst" title="卸载 Webpage Studio">卸载</button>
</header>
<main>
  <h2>从模板新建</h2>
  <div class="templates" id="tpl"></div>
  <h2>我的项目</h2>
  <div class="projects" id="list"></div>
  <h2>连接已有智能体</h2>
  <div class="agent">
    <p>把下面这段配置放进支持 MCP 的智能体（WorkBuddy / Claude / Cursor / DeepSeek 等），它就能直接创建、编辑和导出这里的项目。</p>
    <textarea id="mcp" readonly></textarea>
    <div class="row"><button id="copy">复制 MCP 配置</button><button id="refresh">刷新项目</button></div>
  </div>
</main>
<div class="studio-wrap" id="studioWrap" hidden><iframe id="studioFrame" title="工作台"></iframe></div>
<dialog id="dlg"><form method="dialog"><b>新建项目</b>
  <label class="lab">模板<select id="ptpl"></select></label>
  <input id="pname" placeholder="项目名称（目录名，留空用日期）">
  <small class="hint" id="dhint">空白项目从零开始，只有导航与页脚。</small>
  <menu><button value="cancel">取消</button><button type="button" class="primary" id="ok">创建</button></menu>
</form></dialog>
<div class="toast" id="toast"></div>
<script>
let tplKey = 'landing';
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const toast = (t) => { const el = $('#toast'); el.textContent = t; el.classList.add('on'); setTimeout(() => el.classList.remove('on'), 2200); };
fetch('/api/config').then(r => r.json()).then((d) => {
  $('#ws').textContent = d.workspace;
  $('#ver').textContent = 'v' + (d.version || '0.0.0');
  if (d.update) paintUpdate(d.update);
  $('#mcp').value = JSON.stringify({
    mcpServers: { 'webpage-studio': { command: d.python, args: [d.mcp] } }
  }, null, 2);
  $('#tpl').innerHTML = d.templates.map((t) =>
    '<div class="tpl" data-tpl="' + t[0] + '"><b>' + esc(t[1]) + '</b><p>' + esc(t[2]) + '</p>' +
    '<button data-new="' + t[0] + '">用这个模板新建</button></div>').join('');
  $('#ptpl').innerHTML = d.templates.map((t) =>
    '<option value="' + t[0] + '">' + esc(t[1]) + ' — ' + esc(t[2]) + '</option>').join('');
  document.querySelectorAll('[data-new]').forEach((b) => b.addEventListener('click', () => {
    openDialog(b.dataset.new);
  }));
  TEMPLATE_HINTS = {};
  d.templates.forEach((t) => { TEMPLATE_HINTS[t[0]] = t[2]; });
});
function paintUpdate(u) {
  const b = $('#upd');
  if (!u) return;
  if (!u.ok) { b.textContent = '检查更新'; b.classList.remove('on'); b.title = u.error || ''; return; }
  if (u.hasUpdate) { b.textContent = '有新版本 v' + u.latest; b.classList.add('on'); b.title = u.url || ''; }
  else { b.textContent = '已是最新'; b.classList.remove('on'); b.title = 'v' + u.current; }
}

async function checkUpdate(force) {
  const b = $('#upd');
  const old = b.textContent;
  b.disabled = true; b.textContent = '检查中…';
  try {
    const d = await (await fetch('/api/update' + (force ? '?force=1' : ''))).json();
    paintUpdate(d.update);
    if (d.update && d.update.ok && d.update.hasUpdate) {
      if (confirm('发现新版本 v' + d.update.latest + '（当前 v' + d.update.current + '）。\n\n打开下载页？')) {
        window.open(d.update.url, '_blank');
      }
    } else if (d.update && d.update.ok) {
      toast('已是最新版本');
    } else {
      toast('检查失败：' + ((d.update && d.update.error) || '网络不可用'));
    }
  } catch (e) { toast(e.message); }
  b.disabled = false;
  if (b.textContent === '检查中…') b.textContent = old;
}

function load() {
  fetch('/api/projects').then(r => r.json()).then((d) => {
    $('#list').innerHTML = d.projects.length ? d.projects.map((p) =>
      '<div class="project"><div class="grow"><b>' + esc(p.title) + '</b><br><small>' + esc(p.name) + ' · ' + p.pages + ' 页 · ' + esc(p.template) + '</small></div>' +
      '<button data-open="' + esc(p.name) + '">打开工作台</button><button data-dir="' + esc(p.name) + '">目录</button>' +
      '<button class="danger" data-del="' + esc(p.name) + '">移除</button></div>').join('')
      : '<div class="empty">还没有项目。从上面的模板新建一个。</div>';
    bind();
  });
}
function bind() {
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
  document.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', async () => {
    if (!confirm('把项目移到回收目录？可以从 .trash 里找回。')) return;
    const r = await fetch('/api/delete', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ name: b.dataset.del }) });
    const d = await r.json(); if (!d.ok) toast(d.error); load();
  }));
  document.querySelectorAll('[data-dir]').forEach((b) => b.addEventListener('click', () => {
    fetch('/api/reveal', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ name: b.dataset.dir }) });
  }));
}
function openStudio(url) {
  const frame = $('#studioFrame');
  frame.src = url;
  $('#studioWrap').hidden = false;
  document.body.classList.add('in-studio');
}
function closeStudio() {
  const wrap = $('#studioWrap');
  if (wrap.hidden) return;
  wrap.hidden = true;
  $('#studioFrame').src = 'about:blank';
  document.body.classList.remove('in-studio');
  load();
}
window.addEventListener('message', (e) => {
  if (e && e.data && e.data.type === 'webpage-studio-home') closeStudio();
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') closeStudio();
});

function openDialog(tpl) {
  tplKey = tpl || 'blank';
  const sel = $('#ptpl');
  if (sel) sel.value = tplKey;
  const hint = TEMPLATE_HINTS[tplKey] || '';
  if ($('#dhint')) $('#dhint').textContent = hint;
  $('#pname').value = defaultName(tplKey);
  const dlg = $('#dlg');
  if (dlg.showModal) dlg.showModal(); else dlg.setAttribute('open', '');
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
$('#upd').addEventListener('click', () => checkUpdate(true));
$('#uninst').addEventListener('click', async () => {
  if (!confirm('卸载 Webpage Studio？\n\n程序文件、桌面和开始菜单快捷方式都会被移除。')) return;
  const removeProjects = confirm('是否连项目目录一起删除？\n\n确定 = 删除所有项目（不可恢复）\n取消 = 保留项目（推荐）');
  try {
    const r = await fetch('/api/uninstall', { method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ removeProjects: !!removeProjects }) });
    const d = await r.json();
    if (!d.ok) { toast(d.error || '卸载失败'); return; }
    toast('卸载已启动，窗口即将关闭');
    setTimeout(() => window.close(), 1800);
  } catch (e) { toast('卸载失败：' + e.message); }
});
$('#copy').addEventListener('click', () => {
  navigator.clipboard.writeText($('#mcp').value).then(() => toast('已复制'), () => toast('复制失败，请手动选择'));
});
$('#refresh').addEventListener('click', load);
load();
const deepProject = new URLSearchParams(location.search).get('project');
if (deepProject) {
  fetch('/api/open', { method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ name: deepProject }) })
    .then((r) => r.json()).then((d) => { if (d.ok) openStudio(d.url); });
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

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            body = HUB_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/projects":
            self._json({"ok": True, "projects": projects()})
        elif path == "/api/update":
            query = parse_qs(urlparse(self.path).query)
            force = query.get("force", ["0"])[0] not in ("0", "", "false")
            if force or not UPDATE["result"]:
                check_update(force=force)
            self._json({"ok": True, "update": UPDATE["result"], "checked": UPDATE["at"]})
        elif path == "/api/config":
            self._json({
                "ok": True,
                "workspace": WORKSPACE,
                "python": sys.executable,
                "mcp": os.path.join(APP, "mcp_server.py"),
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
            if path == "/api/uninstall":
                cmd = [sys.executable, os.path.join(APP, "uninstall.py"),
                       "--dest", APP, "--workspace", WORKSPACE, "--yes", "--from-hub"]
                if data.get("removeProjects"):
                    cmd.append("--remove-projects")
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=0x00000008 if os.name == "nt" else 0)
                if SERVER is not None:
                    threading.Timer(1.2, SERVER.shutdown).start()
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


def main():
    global WORKSPACE, APP_PROFILE, SERVER
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", default=WORKSPACE)
    ap.add_argument("--port", type=int, default=5273)
    ap.add_argument("--open", action="store_true", help="open the window once the hub is up")
    ap.add_argument("--browser", action="store_true", help="open in the default browser instead of an app window")
    args = ap.parse_args()
    WORKSPACE = os.path.abspath(os.path.expanduser(args.workspace))
    APP_PROFILE = os.path.join(WORKSPACE, ".app-profile")
    os.makedirs(WORKSPACE, exist_ok=True)

    SERVER = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = "http://127.0.0.1:%d/" % args.port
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
