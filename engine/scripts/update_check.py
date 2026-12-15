#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Update check for Webpage Studio (stdlib only).

Compares the locally installed version against the latest GitHub release and
returns download links. Works offline: any network problem is reported as
{"ok": false, "error": ...} instead of raising.

Repository slug resolution, in order:
    1. --repo argument
    2. WEBPAGE_STUDIO_REPO environment variable
    3. DEFAULT_REPO below (edit this once before publishing your fork)

CLI:
    python update_check.py                # human readable
    python update_check.py --json         # machine readable
    python update_check.py --force        # ignore the 6h cache
"""

import argparse
import json
import os
import tempfile
import time
import urllib.error
import urllib.request

DEFAULT_REPO = "dai1168/webpage-studio"
API_LATEST = "https://api.github.com/repos/%s/releases/latest"
CACHE_TTL = 6 * 3600
CACHE_PATH = os.path.join(tempfile.gettempdir(), "webpage-studio-update.json")
UA = "webpage-studio-updater"

# asset name fragments per package
ASSETS = {
    "skill": "skill",
    "desktop": "desktop",
    "plugin": "deepseek",
    "deepseek": "deepseek",
}


def engine_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def current_version():
    root = engine_root()
    for name in ("VERSION", "version.txt"):
        path = os.path.join(root, name)
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    value = fh.read().strip()
                if value:
                    return value
            except OSError:
                pass
    manifest = os.path.join(root, "manifest.json")
    if os.path.isfile(manifest):
        try:
            with open(manifest, "r", encoding="utf-8") as fh:
                return str(json.load(fh).get("version") or "0.0.0")
        except (OSError, ValueError):
            pass
    return "0.0.0"


def _norm(version):
    text = str(version or "").strip().lower().lstrip("v")
    parts = []
    for chunk in text.split("."):
        digits = ""
        for ch in chunk:
            if ch.isdigit():
                digits += ch
            else:
                break
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def is_newer(latest, current):
    return _norm(latest) > _norm(current)


def resolve_repo(repo=None):
    return (repo or os.environ.get("WEBPAGE_STUDIO_REPO") or DEFAULT_REPO).strip()


def _cache_read():
    try:
        with open(CACHE_PATH, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _cache_write(payload):
    try:
        tmp = CACHE_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)
        os.replace(tmp, CACHE_PATH)
    except OSError:
        pass


def _request_json(url, timeout=6):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/vnd.github+json",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def fetch_latest(repo=None, timeout=6):
    """Fetch the latest release metadata from GitHub."""
    slug = resolve_repo(repo)
    if "/" not in slug:
        return {"ok": False, "error": "invalid repo slug: %r" % slug, "repo": slug}
    url = API_LATEST % slug
    try:
        data = _request_json(url, timeout=timeout)
    except urllib.error.HTTPError as exc:
        hint = "repository not published yet" if exc.code == 404 else "HTTP %d" % exc.code
        return {"ok": False, "error": hint, "repo": slug, "url": "https://github.com/%s/releases" % slug}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"ok": False, "error": "network unavailable: %s" % exc, "repo": slug}
    except ValueError as exc:
        return {"ok": False, "error": "bad release payload: %s" % exc, "repo": slug}

    tag = str(data.get("tag_name") or data.get("name") or "")
    assets = []
    for item in data.get("assets") or []:
        assets.append({
            "name": item.get("name") or "",
            "url": item.get("browser_download_url") or "",
            "size": item.get("size") or 0,
        })
    return {
        "ok": True,
        "repo": slug,
        "tag": tag,
        "latest": tag.lstrip("v") or "0.0.0",
        "published": data.get("published_at") or "",
        "notes": data.get("body") or "",
        "url": data.get("html_url") or "https://github.com/%s/releases" % slug,
        "assets": assets,
    }


def check(repo=None, timeout=6, force=False):
    """Return a comparable result for the locally installed copy."""
    current = current_version()
    cached = None if force else _cache_read()
    if cached and cached.get("repo") == resolve_repo(repo) and (time.time() - cached.get("ts", 0)) < CACHE_TTL:
        latest = cached.get("release") or {}
    else:
        latest = fetch_latest(repo, timeout=timeout)
        _cache_write({"ts": time.time(), "repo": resolve_repo(repo), "release": latest})

    if not latest.get("ok"):
        return {
            "ok": False,
            "current": current,
            "hasUpdate": False,
            "error": latest.get("error") or "unknown error",
            "repo": latest.get("repo") or resolve_repo(repo),
            "url": latest.get("url") or "",
        }
    return {
        "ok": True,
        "current": current,
        "latest": latest.get("latest"),
        "hasUpdate": is_newer(latest.get("latest"), current),
        "tag": latest.get("tag"),
        "published": latest.get("published"),
        "notes": latest.get("notes"),
        "url": latest.get("url"),
        "assets": latest.get("assets") or [],
        "repo": latest.get("repo"),
    }


def pick_asset(result, kind="desktop"):
    """Pick the release asset matching a package kind."""
    needle = ASSETS.get(kind, kind)
    for item in result.get("assets") or []:
        name = (item.get("name") or "").lower()
        if needle in name and name.endswith(".zip"):
            return item
    return None


def download(url, dest, timeout=60, progress=None):
    """Download a release asset to dest. Returns the path.

    `progress`, when given, is called as progress(done_bytes, total_bytes);
    total_bytes is 0 when the server sends no Content-Length.
    """
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    parent = os.path.dirname(os.path.abspath(dest))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)
    with urllib.request.urlopen(req, timeout=timeout) as resp, open(dest, "wb") as fh:
        try:
            total = int(resp.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            total = 0
        done = 0
        while True:
            chunk = resp.read(64 * 1024)
            if not chunk:
                break
            fh.write(chunk)
            done += len(chunk)
            if progress:
                try:
                    progress(done, total)
                except Exception:
                    pass
    return dest


def summary(result):
    if not result.get("ok"):
        return "update check failed: %s" % result.get("error")
    if result.get("hasUpdate"):
        return "update available: %s -> %s (%s)" % (result.get("current"), result.get("latest"), result.get("url"))
    return "up to date (%s)" % result.get("current")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check Webpage Studio releases on GitHub")
    ap.add_argument("--repo", default=None, help="owner/name, defaults to WEBPAGE_STUDIO_REPO")
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--force", action="store_true", help="ignore the local cache")
    ap.add_argument("--timeout", type=float, default=6.0)
    args = ap.parse_args(argv)

    result = check(args.repo, timeout=args.timeout, force=args.force)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(summary(result))
        if result.get("ok") and result.get("hasUpdate"):
            notes = (result.get("notes") or "").strip()
            if notes:
                print()
                print(notes[:1200])
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
