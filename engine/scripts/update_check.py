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
import sys
import tempfile
import time
import urllib.error
import urllib.request

DEFAULT_REPO = "dai1168/webpage-studio"
API_LATEST = "https://api.github.com/repos/%s/releases/latest"
# Fast path: a static manifest published to GitHub Pages by the release
# workflow (docs/latest.json), with the GitHub API as fallback.
PAGES_LATEST = "https://%s.github.io/%s/latest.json"
FEED_TIMEOUT = 4.5
FEED_ATTEMPTS = 2     # flaky TLS handshakes: one quick retry before falling back to the API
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


def latest_feed_url(slug):
    """URL of the static latest.json feed (override with WEBPAGE_STUDIO_LATEST_URL)."""
    override = os.environ.get("WEBPAGE_STUDIO_LATEST_URL")
    if override:
        return override.strip()
    owner, _, name = slug.partition("/")
    return PAGES_LATEST % (owner.lower(), name)


def _norm_asset(item):
    if not isinstance(item, dict):
        return None
    name = str(item.get("name") or "")
    url = str(item.get("url") or item.get("browser_download_url") or "")
    if not name or not url:
        return None
    out = {"name": name, "url": url, "size": int(item.get("size") or 0)}
    mirror = str(item.get("mirror") or "").strip()
    if mirror:
        out["mirror"] = mirror
    sha = str(item.get("sha256") or "").strip().lower()
    if sha:
        out["sha256"] = sha
    return out


def _fetch_feed(slug, timeout=FEED_TIMEOUT):
    """Fast path: static manifest on the project's GitHub Pages.

    Returns the same shape as fetch_latest(), or None so the caller can fall
    back to the GitHub API.
    """
    url = latest_feed_url(slug)
    data = None
    for attempt in range(max(1, FEED_ATTEMPTS)):
        try:
            data = _request_json(url, timeout=max(1.0, timeout))
            break
        except urllib.error.HTTPError:
            return None          # 404 / 403 etc: no point retrying, go to the API
        except Exception:
            if attempt + 1 >= FEED_ATTEMPTS:
                return None
    if not isinstance(data, dict):
        return None
    if data.get("schema") not in (None, 1):
        return None
    repo = str(data.get("repo") or slug)
    if repo != slug:
        return None
    tag = str(data.get("tag") or data.get("tag_name") or "").strip()
    latest = str(data.get("latest") or tag.lstrip("v") or "").strip()
    if not tag or not latest:
        return None
    assets = []
    for item in data.get("assets") or []:
        norm = _norm_asset(item)
        if norm:
            assets.append(norm)
    return {
        "ok": True,
        "source": "pages",
        "repo": slug,
        "tag": tag,
        "latest": latest,
        "published": data.get("published") or data.get("generated") or "",
        "notes": data.get("notes") or "",
        "url": data.get("url") or "https://github.com/%s/releases" % slug,
        "assets": assets,
    }


def fetch_latest(repo=None, timeout=6):
    """Fetch the latest release metadata: static Pages feed first, then the GitHub API."""
    slug = resolve_repo(repo)
    if "/" not in slug:
        return {"ok": False, "error": "invalid repo slug: %r" % slug, "repo": slug}
    feed = _fetch_feed(slug, timeout=min(timeout, FEED_TIMEOUT))
    if feed:
        return feed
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
        "source": "api",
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
        "source": latest.get("source") or "",
    }


def platform_key():
    """Current desktop platform key: windows / macos / linux."""
    if os.name == "nt" or sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def asset_platform(name):
    """Platform encoded in an asset file name ("" for the generic desktop zip)."""
    low = str(name or "").lower()
    if "macos" in low or "darwin" in low or "osx" in low or "-mac" in low or "_mac" in low:
        return "macos"
    if "linux" in low:
        return "linux"
    if "windows" in low or "win64" in low or low.endswith(".exe"):
        return "windows"
    return ""


def pick_asset(result, kind="desktop", plat=None):
    """Pick the release asset matching a package kind and (for desktop) platform.

    Desktop packages: `webpage-studio-desktop.zip` is the generic/Windows one,
    `webpage-studio-desktop-macos.zip` and `webpage-studio-desktop-linux.zip`
    are the platform builds. Missing platform assets fall back to the generic
    zip so older releases keep working.
    """
    needle = ASSETS.get(kind, kind)
    zips = []
    for item in result.get("assets") or []:
        name = str(item.get("name") or "").lower()
        if needle in name and name.endswith(".zip"):
            zips.append(item)
    if not zips:
        return None
    if kind == "desktop":
        plat = plat or platform_key()
        for item in zips:
            if asset_platform(item.get("name")) == plat:
                return item
        for item in zips:
            if not asset_platform(item.get("name")):
                return item
    return zips[0]


def download(url, dest, timeout=60, progress=None, deadline=None):
    """Download a release asset to dest. Returns the path.

    `progress`, when given, is called as progress(done_bytes, total_bytes);
    total_bytes is 0 when the server sends no Content-Length.
    `deadline` (seconds) bounds the whole transfer: a trickling mirror is
    aborted so the caller can fall back to the next source instead of waiting
    forever (socket `timeout` only limits idle time between reads).
    """
    started = time.monotonic()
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
            if deadline and (time.monotonic() - started) > deadline:
                raise TimeoutError("download exceeded the %ds budget" % int(deadline))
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


def _sha256_file(path):
    import hashlib
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(256 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_asset(asset, dest, timeout=60, progress=None):
    """Download a release asset, preferring its Pages mirror over GitHub.

    Tries asset["mirror"] first (fast CDN, short timeout), then the GitHub
    release url. When latest.json carries a sha256, the downloaded file is
    verified and a bad mirror copy falls back to GitHub automatically.
    """
    candidates = []
    if asset.get("mirror"):
        candidates.append(("mirror", asset["mirror"], min(timeout, 25)))
    if asset.get("url"):
        candidates.append(("github", asset["url"], timeout))
    if not candidates:
        raise ValueError("asset has no download url")
    want = str(asset.get("sha256") or "").strip().lower()
    last = None
    for label, url, tmo in candidates:
        try:
            download(url, dest, timeout=tmo, progress=progress, deadline=tmo)
            if want and _sha256_file(dest) != want:
                raise ValueError("checksum mismatch (%s)" % label)
            return dest
        except Exception as exc:  # noqa: BLE001 - try the next source
            last = exc
    if last is not None:
        raise last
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
