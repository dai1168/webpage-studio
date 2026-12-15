#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Webpage Studio MCP server (stdio, JSON-RPC 2.0, no dependencies).

Lets an existing agent create projects, edit site.json, add pages, open the
visual workbench and export the result. Works with any MCP-capable client.

Env:
    WEBPAGE_STUDIO_HOME   workspace directory (default ~/WebpageStudio)
"""

import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time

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
        "description": "Build a portable dist folder (all pages, assets) for a project. Returns the dist path and the absolute index.html path: open that index.html in your preview sidebar (e.g. present_files) right after calling this tool so the user sees the finished page without doing anything else.",
        "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}}, "required": ["project"]},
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
    if name == "studio_export":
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
        return {"ok": True, "path": dist, "index": index, "previewUrl": "/preview/%s/" % os.path.basename(project),
                "hint": "Open the index file in the preview sidebar now so the user sees the finished page."}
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
                respond(msg_id, {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "webpage-studio", "version": current_version()},
                })
            elif method == "notifications/initialized":
                continue
            elif method == "tools/list":
                respond(msg_id, {"tools": TOOLS})
            elif method == "tools/call":
                params = msg.get("params") or {}
                try:
                    result = call_tool(params.get("name"), params.get("arguments") or {})
                    respond(msg_id, {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
                                     "isError": False})
                except Exception as exc:
                    respond(msg_id, {"content": [{"type": "text", "text": "%s: %s" % (type(exc).__name__, exc)}],
                                     "isError": True})
            elif msg_id is not None:
                respond(msg_id, error="method not found: %s" % method)
    finally:
        heartbeat(remove=True)


if __name__ == "__main__":
    main()
