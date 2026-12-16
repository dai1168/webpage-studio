#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MCP configuration helpers for the desktop edition (stdlib only).

Shared by install.py (auto-configure after install), hub.py (status + "connect"
dialog) and uninstall.py (remove the entry again). The desktop app never edits
anything but the `webpage-studio` entry inside `mcpServers`; other servers and
other top-level keys are preserved, and files that cannot be parsed are left
untouched.

Client config locations:
    WorkBuddy        ~/.workbuddy/mcp.json                    (created if missing)
    Cursor           ~/.cursor/mcp.json                       (only if ~/.cursor exists)
    Claude Desktop   %APPDATA%/Claude/claude_desktop_config.json
                     ~/Library/Application Support/Claude/claude_desktop_config.json
                     ~/.config/Claude/claude_desktop_config.json
                                                              (only if the app dir exists)
"""

import json
import os
import sys
import tempfile
import time

ENTRY_KEY = "webpage-studio"
HEARTBEAT_NAME = "webpage-studio-mcp-state.json"
HEARTBEAT_TTL = 45  # mcp_server refreshes its heartbeat every 15s


def command_for(python=None):
    """Use pythonw.exe when available so MCP clients never flash a console."""
    exe = python or sys.executable
    if os.name == "nt":
        sibling = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.isfile(sibling):
            return sibling
    return exe


def entry(python, mcp_path, workspace=None):
    """The {command, args} block for mcpServers."""
    args = [os.path.abspath(mcp_path)]
    if workspace:
        args += ["--workspace", os.path.abspath(workspace)]
    return {"command": command_for(python), "args": args}


def targets():
    """Config files for the clients present on this machine."""
    home = os.path.expanduser("~")
    out = [{
        "id": "workbuddy", "label": "WorkBuddy",
        "path": os.path.join(home, ".workbuddy", "mcp.json"), "create_dir": True,
    }]
    cursor = os.path.join(home, ".cursor")
    if os.path.isdir(cursor):
        out.append({"id": "cursor", "label": "Cursor", "path": os.path.join(cursor, "mcp.json")})
    if os.name == "nt":
        claude_dir = os.path.join(os.environ.get("APPDATA") or "", "Claude")
    elif sys.platform == "darwin":
        claude_dir = os.path.join(home, "Library", "Application Support", "Claude")
    else:
        claude_dir = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "Claude")
    if claude_dir and os.path.isdir(claude_dir):
        out.append({"id": "claude", "label": "Claude Desktop",
                    "path": os.path.join(claude_dir, "claude_desktop_config.json")})
    return out


def _read_config(path):
    if not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read().strip()
    if not text:
        return {}
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("顶层不是 JSON 对象")
    return data


def _write_config(path, data):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


def _entry_server(data):
    if not isinstance(data, dict):
        return None
    servers = data.get("mcpServers")
    if not isinstance(servers, dict):
        return None
    srv = servers.get(ENTRY_KEY)
    return srv if isinstance(srv, dict) else None


def _points_at(srv, mcp_path):
    try:
        args = srv.get("args") or []
        if not args:
            return False
        return os.path.normcase(os.path.abspath(str(args[0]))) == os.path.normcase(os.path.abspath(mcp_path))
    except Exception:
        return False


def configure(python, mcp_path, workspace=None, only=None):
    """Merge the webpage-studio entry into every target config.

    Returns a list of {id, label, path, ok, created, error}. Unparseable
    configs are reported as errors and never overwritten.
    """
    srv = entry(python, mcp_path, workspace)
    results = []
    for target in targets():
        if only and target["id"] not in only:
            continue
        result = {"id": target["id"], "label": target["label"], "path": target["path"],
                  "ok": False, "created": False, "error": ""}
        try:
            if target.get("create_dir"):
                os.makedirs(os.path.dirname(target["path"]), exist_ok=True)
            existed = os.path.isfile(target["path"])
            data = _read_config(target["path"]) if existed else {}
            servers = data.get("mcpServers")
            if servers is None:
                servers = {}
            if not isinstance(servers, dict):
                raise ValueError("mcpServers 不是 JSON 对象")
            servers[ENTRY_KEY] = srv
            data["mcpServers"] = servers
            _write_config(target["path"], data)
            result["ok"] = True
            result["created"] = not existed
        except Exception as exc:  # noqa: BLE001 - report, never crash the installer
            result["error"] = "%s: %s" % (type(exc).__name__, exc)
        results.append(result)
    return results


def remove(mcp_path, only=None):
    """Delete the webpage-studio entry if it points at `mcp_path`."""
    results = []
    for target in targets():
        if only and target["id"] not in only:
            continue
        path = target["path"]
        if not os.path.isfile(path):
            continue
        try:
            data = _read_config(path)
            srv = _entry_server(data)
            if srv and _points_at(srv, mcp_path):
                del data["mcpServers"][ENTRY_KEY]
                _write_config(path, data)
                results.append({"id": target["id"], "label": target["label"], "path": path,
                                "ok": True, "removed": True})
        except Exception as exc:  # noqa: BLE001
            results.append({"id": target["id"], "label": target["label"], "path": path,
                            "ok": False, "removed": False, "error": str(exc)})
    return results


def status(mcp_path=None):
    """Where the MCP entry is configured, and whether it points at this install."""
    mcp_norm = os.path.normcase(os.path.abspath(mcp_path)) if mcp_path else ""
    out = []
    for target in targets():
        item = {"id": target["id"], "label": target["label"], "path": target["path"],
                "exists": os.path.isfile(target["path"]), "configured": False,
                "current": False, "error": ""}
        if item["exists"]:
            try:
                srv = _entry_server(_read_config(target["path"]))
                if srv:
                    item["configured"] = True
                    item["current"] = (not mcp_norm) or _points_at(srv, mcp_path)
            except Exception as exc:  # noqa: BLE001
                item["error"] = "配置文件无法解析：%s" % str(exc)[:120]
        out.append(item)
    return out


def heartbeat_path():
    return os.path.join(tempfile.gettempdir(), HEARTBEAT_NAME)


def _pid_alive(pid):
    """Is a process with this pid still running? Best effort, never raises."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            SYNCHRONIZE = 0x00100000
            WAIT_TIMEOUT = 0x00000102
            k32 = ctypes.windll.kernel32
            k32.OpenProcess.restype = ctypes.c_void_p
            k32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
            k32.WaitForSingleObject.restype = ctypes.c_ulong
            k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            k32.CloseHandle.argtypes = [ctypes.c_void_p]
            handle = k32.OpenProcess(SYNCHRONIZE, 0, pid)
            if not handle:
                return False
            try:
                return k32.WaitForSingleObject(handle, 0) == WAIT_TIMEOUT
            finally:
                k32.CloseHandle(handle)
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def heartbeat_state(ttl=HEARTBEAT_TTL):
    """Has an MCP server process checked in recently? Used by the hub badge.

    The timestamp alone is not enough: a crashed or killed server leaves a
    fresh-looking file behind for the whole TTL, so also confirm that the pid
    that wrote it is still running.
    """
    try:
        with open(heartbeat_path(), "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {"alive": False}
    try:
        age = time.time() - float(data.get("ts") or 0)
    except (TypeError, ValueError):
        return {"alive": False}
    pid = data.get("pid")
    return {
        "alive": age <= ttl and _pid_alive(pid),
        "pid": pid,
        "version": data.get("version") or "",
        "workspace": data.get("workspace") or "",
        "age": max(0, int(age)),
    }
