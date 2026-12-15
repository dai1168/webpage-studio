#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the native Windows helpers (MinGW-w64 gcc, no MSVC needed).

    python tools/build_native.py

Outputs into desktop/native/bin/ (committed so the zip / CI builds work on
machines without MinGW):

    WebpageStudio.exe     standalone desktop window (WebView2 host)
    SetupWizard.exe       installer wizard (Win32 GUI)
    WebView2Loader.dll    WebView2 loader from Microsoft.Web.WebView2

The WebView2 SDK (headers + loader) is downloaded once into tools/.cache/.
"""
import argparse
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NATIVE = os.path.join(ROOT, "desktop", "native")
BIN = os.path.join(NATIVE, "bin")
ICON = os.path.join(ROOT, "engine", "assets", "app.ico")
WV_VERSION = "1.0.4402.50"
WV_URL = ("https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/"
          "%s/microsoft.web.webview2.%s.nupkg" % (WV_VERSION, WV_VERSION))


def find_mingw():
    cands = [os.environ.get("MINGW_BIN"), r"D:\g++\MinGW\bin",
             r"C:\msys64\mingw64\bin", r"C:\mingw64\bin"]
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "gcc.exe")):
            return c
    gcc = shutil.which("gcc")
    if gcc:
        return os.path.dirname(gcc)
    raise SystemExit("MinGW gcc not found; set MINGW_BIN to its bin folder")


def ensure_sdk(cache):
    inc = os.path.join(cache, "include", "WebView2.h")
    dll = os.path.join(cache, "WebView2Loader.dll")
    if os.path.isfile(inc) and os.path.isfile(dll):
        return os.path.dirname(inc), dll
    os.makedirs(cache, exist_ok=True)
    nupkg = os.path.join(cache, "webview2.nupkg")
    if not os.path.isfile(nupkg):
        print("downloading Microsoft.Web.WebView2 %s ..." % WV_VERSION)
        req = urllib.request.Request(WV_URL, headers={"User-Agent": "webpage-studio-build"})
        with urllib.request.urlopen(req, timeout=120) as r, open(nupkg, "wb") as fh:
            fh.write(r.read())
    os.makedirs(os.path.dirname(inc), exist_ok=True)
    with zipfile.ZipFile(nupkg) as zf:
        for name in zf.namelist():
            low = name.lower()
            if low.endswith("/include/webview2.h"):
                with open(inc, "wb") as out:
                    out.write(zf.read(name))
            elif low.endswith("runtimes/win-x64/native/webview2loader.dll"):
                with open(dll, "wb") as out:
                    out.write(zf.read(name))
    if not (os.path.isfile(inc) and os.path.isfile(dll)):
        raise SystemExit("WebView2 SDK extraction failed")
    return os.path.dirname(inc), dll


def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write((r.stdout or "")[-2000:] + "\n" + (r.stderr or "")[-3000:])
        raise SystemExit("command failed: %s" % " ".join(cmd))
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=os.path.join(HERE, ".cache"))
    args = ap.parse_args()
    mingw = find_mingw()
    gcc = os.path.join(mingw, "gcc.exe")
    windres = os.path.join(mingw, "windres.exe")
    sdk_inc, loader = ensure_sdk(os.path.join(args.cache, "webview2"))

    build = os.path.join(args.cache, "native-build")
    if os.path.isdir(build):
        shutil.rmtree(build)
    os.makedirs(build)
    shutil.copy2(ICON, os.path.join(build, "app.ico"))
    for name in ("launcher.c", "wizard.c", "app.rc", "setup.rc", "app.manifest", "setup.manifest"):
        shutil.copy2(os.path.join(NATIVE, name), os.path.join(build, name))

    run([windres, "app.rc", "-O", "coff", "-o", "app.res.o"], cwd=build)
    run([windres, "setup.rc", "-O", "coff", "-o", "setup.res.o"], cwd=build)
    os.makedirs(BIN, exist_ok=True)

    common = ["-O2", "-s", "-municode", "-mwindows", "-static"]
    def compile_one(src, res, out, libs, extra=()):
        cmd = [gcc] + common + list(extra) + [src, res, "-o", os.path.join(BIN, out)] + libs
        r = subprocess.run(cmd, cwd=build, capture_output=True, text=True)
        if r.returncode != 0:
            sys.stderr.write((r.stderr or "")[-4000:])
            raise SystemExit("compile failed: %s" % out)
        print("  built %-22s %6d KB" % (out, os.path.getsize(os.path.join(BIN, out)) // 1024))

    compile_one("launcher.c", "app.res.o", "WebpageStudio.exe",
                ["-lole32", "-loleaut32", "-ladvapi32", "-luuid", "-lws2_32",
                 "-lshell32", "-luser32", "-lgdi32"], extra=["-I" + sdk_inc])
    compile_one("wizard.c", "setup.res.o", "SetupWizard.exe",
                ["-lcomctl32", "-lole32", "-loleaut32", "-luuid", "-lshell32",
                 "-luser32", "-lgdi32", "-ladvapi32"])
    shutil.copy2(loader, os.path.join(BIN, "WebView2Loader.dll"))
    print("  copied WebView2Loader.dll  %6d KB" % (os.path.getsize(os.path.join(BIN, "WebView2Loader.dll")) // 1024))
    print("done -> %s" % BIN)


if __name__ == "__main__":
    main()
