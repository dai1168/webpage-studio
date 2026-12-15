#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build WebpageStudio-Setup-<version>.exe for Windows.

The .exe is a self-extracting package made with IExpress (shipped with Windows),
so it needs no compiler, no PyInstaller and no network at build time except the
one-time download of the official embeddable Python runtime.

    python tools/build_exe.py                 # build out/WebpageStudio-Setup-X.exe
    python tools/build_exe.py --python-dir D  # reuse an extracted runtime
    python tools/build_exe.py --keep-stage    # leave the staging tree in place

The result installs the desktop edition into %LOCALAPPDATA%\\WebpageStudio with
its own Python runtime, so the target machine needs nothing preinstalled.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY_URL = "https://www.python.org/ftp/python/3.12.8/python-3.12.8-embed-amd64.zip"
PY_ENTRY = "python312._pth"


def version():
    with open(os.path.join(ROOT, "engine", "VERSION"), encoding="utf-8") as fh:
        return fh.read().strip()


SETUP_PY = r'''# -*- coding: utf-8 -*-
"""Entry point of the self-extracting installer.

IExpress launches this through the bundled python.exe. Batch files are not an
option: IExpress runs .bat through the 16-bit command.com, which 64-bit Windows
no longer ships.
"""
import os
import pathlib
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(sys.executable))
if not os.path.isfile(os.path.join(HERE, "setup.py")):
    HERE = os.path.dirname(os.path.abspath(sys.argv[0]))
APP = os.path.join(HERE, "app")
DEST = None
WIZARD_USED = False
LOG_PATH = os.path.join(__import__("tempfile").gettempdir(), "webpage-studio-setup.log")


def unpack():
    shutil.rmtree(APP, ignore_errors=True)
    with zipfile.ZipFile(os.path.join(HERE, "app.zip")) as zf:
        zf.extractall(APP)
    roots = [p for p in pathlib.Path(APP).iterdir() if p.is_dir()]
    return roots[0] if roots else pathlib.Path(APP)


def stage_runtime():
    """Collect the runtime into ./python.

    IExpress flattens the package, so every runtime file lands next to
    setup.py. install.py wants a clean directory it can copy wholesale.
    """
    dst = os.path.join(HERE, "python")
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(dst)
    skip = {"app.zip", "setup.py", "python.exe.bak"}
    for name in os.listdir(HERE):
        low = name.lower()
        if low in skip or os.path.isdir(os.path.join(HERE, name)):
            continue
        if low.startswith("python") or low.endswith((".pyd", ".dll", ".zip", "._pth")):
            shutil.copy2(os.path.join(HERE, name), os.path.join(dst, name))
    return dst


def alert(title, text):
    """Tell the user what happened even when no console is visible.

    A double-clicked installer shows no console, so results must be delivered
    with a message box. It is shown after all work is done, so it cannot block
    the installation itself; unattended runs simply see the process exit after
    the box is closed (or immediately where no desktop is attached).
    """
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, title, 0x00000040)
    except Exception:
        pass


def pick_folder(title):
    """Native Windows folder picker; returns the chosen folder or None.

    A double-clicked installer has no visible console, so asking a question
    with input() just hangs. A real folder dialog is visible and never blocks
    on stdin.
    """
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        ole32 = ctypes.windll.ole32
        shell32 = ctypes.windll.shell32

        class BROWSEINFOW(ctypes.Structure):
            _fields_ = [
                ("hwndOwner", wintypes.HWND),
                ("pidlRoot", ctypes.c_void_p),
                # Must be an inline wchar array. Declaring it as LPWSTR and
                # assigning create_unicode_buffer() raises TypeError ("incompatible
                # types"), which used to be swallowed and silently fell back to
                # the default install location.
                ("pszDisplayName", ctypes.c_wchar * 260),
                ("lpszTitle", wintypes.LPCWSTR),
                ("ulFlags", wintypes.UINT),
                ("lpfn", ctypes.c_void_p),
                ("lParam", wintypes.LPARAM),
                ("iImage", ctypes.c_int),
            ]

        # Critical on 64-bit: the default restype is c_int (32-bit), which
        # truncates the 64-bit PIDL pointer returned by SHBrowseForFolderW.
        # A truncated pointer makes SHGetPathFromIDListW fail, so a folder the
        # user picked is silently treated as "cancelled" and the default path
        # is used instead. Declare pointer/bool types explicitly.
        shell32.SHBrowseForFolderW.restype = ctypes.c_void_p
        shell32.SHBrowseForFolderW.argtypes = [ctypes.POINTER(BROWSEINFOW)]
        shell32.SHGetPathFromIDListW.restype = wintypes.BOOL
        shell32.SHGetPathFromIDListW.argtypes = [ctypes.c_void_p, wintypes.LPWSTR]
        ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        ole32.CoTaskMemFree.restype = None

        ole32.CoInitialize(None)
        try:
            info = BROWSEINFOW()
            info.lpszTitle = title
            # Keep the dialog in front of the installer console when there is one.
            kernel32 = ctypes.windll.kernel32
            kernel32.GetConsoleWindow.restype = wintypes.HWND
            info.hwndOwner = kernel32.GetConsoleWindow()
            # BIF_NEWDIALOGSTYLE | BIF_RETURNONLYFSDIRS | BIF_EDITBOX
            info.ulFlags = 0x40 | 0x1 | 0x10
            print("  opening folder picker (owner=%s)" % info.hwndOwner)
            pidl = shell32.SHBrowseForFolderW(ctypes.byref(info))
            print("  folder picker returned pidl=%s" % bool(pidl))
            if not pidl:
                return None
            buf = ctypes.create_unicode_buffer(1024)
            ok = shell32.SHGetPathFromIDListW(pidl, buf)
            ole32.CoTaskMemFree(pidl)
            chosen = buf.value if ok and buf.value else None
            print("  folder picker path=%r" % chosen)
            return chosen
        finally:
            ole32.CoUninitialize()
    except Exception as exc:
        print("  folder picker failed: %s: %s" % (type(exc).__name__, exc))
        return None


def launch_app(dest):
    """Start the installed app right after setup so a double-click ends with a
    usable window instead of only a 'done' message.

    ShellExecuteW is used instead of subprocess.Popen: IExpress waits on child
    process handles, so a Popen handle kept by setup would leave the installer
    running forever even after the app window appeared.
    """
    try:
        native = os.path.join(dest, "WebpageStudio.exe")
        py = os.path.join(dest, "python", "pythonw.exe")
        hub = os.path.join(dest, "hub.py")
        if not os.path.isfile(py):
            py = os.path.join(dest, "python", "python.exe")
        if os.name == "nt" and os.path.isfile(native):
            import ctypes
            rc = ctypes.windll.shell32.ShellExecuteW(None, "open", native, "", dest, 1)
            return rc > 32
        if not (os.path.isfile(py) and os.path.isfile(hub)):
            return False
        if os.name != "nt":
            import subprocess
            subprocess.Popen([py, hub, "--open"], cwd=dest)
            return True
        import ctypes
        # hub.py reads <dest>/.workspace, so no path is baked into the launch.
        params = '"%s" --open' % hub
        rc = ctypes.windll.shell32.ShellExecuteW(None, "open", py, params, dest, 1)
        return rc > 32
    except Exception:
        return False


def resolve_dest():
    """Choose an install location with a native dialog, never block on stdin."""
    env = os.environ.get("WEBPAGE_STUDIO_DEST")
    if env:
        return env
    default = None
    for drive in ("D:", "E:", "F:"):
        if os.path.isdir(drive + os.sep):
            default = os.path.join(drive + os.sep, "WorkBuddy", "WebpageStudio")
            break
    if not default:
        default = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                               "WebpageStudio")
    chosen = pick_folder("选择 Webpage Studio 的安装位置（取消则使用默认位置）")
    if chosen:
        chosen = chosen.rstrip("\\/")
        if os.path.basename(chosen).lower() == "webpagestudio":
            return chosen
        return os.path.join(chosen, "WebpageStudio")
    return default


def main():
    print("")
    print("  Webpage Studio - setup")
    print("  ---------------------")
    print("")
    runtime = stage_runtime()
    if not os.path.isfile(os.path.join(runtime, "python.exe")):
        print("  Bundled runtime not found. The package is incomplete.")
        return 1

    print("  Unpacking...")
    try:
        pkg = unpack()
    except Exception as exc:
        print("  Could not unpack the application files: %s" % exc)
        return 1
    installer = os.path.join(pkg, "install.py")
    if not os.path.isfile(installer):
        print("  Package layout is unexpected (no install.py).")
        return 1

    env = dict(os.environ)
    env["WEBPAGE_STUDIO_PYTHON"] = runtime
    global DEST, WIZARD_USED
    unattended = bool(os.environ.get("WEBPAGE_STUDIO_DEST"))
    wizard = os.path.join(HERE, "SetupWizard.exe")
    if not unattended and os.path.isfile(wizard):
        # Guided wizard: Welcome -> choose folder -> progress -> finish.
        ver = ""
        try:
            with open(os.path.join(str(pkg), "engine", "VERSION"), encoding="utf-8") as fh:
                ver = fh.read().strip()
        except OSError:
            pass
        wargs = [wizard, "--python", sys.executable, "--runtime", runtime,
                 "--installer", installer, "--app", str(pkg),
                 "--icon", os.path.join(str(pkg), "engine", "assets", "app.ico"),
                 "--version", ver, "--log", LOG_PATH]
        hint = os.environ.get("WEBPAGE_STUDIO_TEST_DEST")
        if hint:
            wargs += ["--default-dest", hint]
        print("  Starting setup wizard...")
        WIZARD_USED = True
        return subprocess.call(wargs)
    DEST = resolve_dest()
    cmd = [sys.executable, installer, "--yes", "--force", "--dest", DEST]

    print("  Installing...")
    code = subprocess.call(cmd, env=env, stderr=subprocess.STDOUT)
    if code != 0:
        print("")
        print("  Setup failed (exit %s). Nothing else was changed." % code)
        return code
    print("")
    print('  Done. Use "Start Webpage Studio.cmd" in the install folder.')
    return 0


if __name__ == "__main__":
    import tempfile
    log_path = os.path.join(tempfile.gettempdir(), "webpage-studio-setup.log")
    class _Tee(object):
        def __init__(self, stream):
            self.stream = stream
            self.buffer = open(log_path, "w", encoding="utf-8", errors="replace")
        def write(self, text):
            try:
                self.stream.write(text)
                self.stream.flush()
            except Exception:
                pass
            self.buffer.write(text)
            self.buffer.flush()
        def flush(self):
            try:
                self.stream.flush()
            except Exception:
                pass
            self.buffer.flush()
    sys.stdout = _Tee(sys.stdout)
    print("cwd=%s" % os.getcwd())
    print("argv=%r" % (sys.argv,))
    print("executable=%s" % sys.executable)
    print("here=%s" % HERE)
    try:
        code = main()
    except Exception as exc:
        print("  Unexpected error: %s" % exc)
        code = 1
    target = DEST or os.environ.get("WEBPAGE_STUDIO_DEST") or os.path.join(
        os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "WebpageStudio")
    if code == 0 and WIZARD_USED:
        # The wizard already showed its finish page and launched the app if asked.
        print("target=%s (wizard)" % target)
    elif code == 0:
        print("target=%s" % target)
        launched = False if os.environ.get("WEBPAGE_STUDIO_NO_LAUNCH") else launch_app(target)
        print("launched=%s" % launched)
        mcp_note = ("\n已自动为智能体写入 MCP 配置。" if os.path.isfile(os.path.join(target, ".mcp-configured")) else "")
        alert("Webpage Studio",
              "安装完成，应用已启动。\n\n位置：%s%s" % (target, mcp_note)
              if launched else
              "安装完成。\n\n位置：%s%s\n\n如未出现窗口，请双击该目录里的 “Start Webpage Studio.cmd” 启动。" % (target, mcp_note))
    else:
        alert("Webpage Studio",
              "安装没有完成（错误码 %s）。\n\n日志：%s" % (code, log_path))
    sys.stdout.buffer.close()
    # The completion message box is the user-facing result. Waiting for a
    # console keypress here would keep the installer alive forever because
    # isatty() is true when IExpress shows the install program window.
    sys.exit(code)
'''


def read_install_bat():
    return SETUP_PY.replace("\n", "\r\n")


def fetch_runtime(cache_dir):
    os.makedirs(cache_dir, exist_ok=True)
    path = os.path.join(cache_dir, os.path.basename(PY_URL))
    if os.path.isfile(path) and os.path.getsize(path) > 8 * 1024 * 1024:
        return path
    print("downloading %s" % PY_URL)
    req = urllib.request.Request(PY_URL, headers={"User-Agent": "webpage-studio-build"})
    with urllib.request.urlopen(req, timeout=120) as res, open(path, "wb") as fh:
        fh.write(res.read())
    return path


def stage_payload(stage, python_dir, desktop_pkg):
    """Stage runtime + a single app.zip.

    IExpress packs everything into one CAB and requires file names to be
    unique across the whole package. The desktop payload contains six
    site.json files and two LICENSE files, so it has to travel as one zip;
    install.bat unpacks it with tar or Expand-Archive (both ship with Windows).
    """
    if os.path.isdir(stage):
        shutil.rmtree(stage)
    os.makedirs(stage)

    shutil.copy2(desktop_pkg, os.path.join(stage, "app.zip"))
    wiz = os.path.join(ROOT, "desktop", "native", "bin", "SetupWizard.exe")
    if not os.path.isfile(wiz):
        raise SystemExit("SetupWizard.exe missing; run: python tools/build_native.py")
    shutil.copy2(wiz, os.path.join(stage, "SetupWizard.exe"))
    # The runtime may come from a previously unpacked IXP*.TMP that still has
    # an old app.zip / setup.py of its own. Copying those over would silently
    # ship a stale app. Only take real runtime files, and never overwrite the
    # app.zip we just staged.
    skip = {"app.zip", "setup.py"}
    for name in os.listdir(python_dir):
        low = name.lower()
        if low in skip or low.endswith((".pyc", ".log")):
            continue
        src = os.path.join(python_dir, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(stage, name))

    with open(os.path.join(stage, "setup.py"), "w", encoding="utf-8", newline="") as fh:
        fh.write(read_install_bat())

    seen = {}
    for root, _dirs, names in os.walk(stage):
        for name in names:
            key = name.lower()
            if key in seen:
                raise SystemExit(
                    "duplicate file name %r (%s and %s); IExpress cannot pack it"
                    % (name, seen[key], os.path.join(root, name))
                )
            seen[key] = os.path.join(root, name)


def write_sed(sed_path, stage, target_exe):
    files = []
    for root, dirs, names in os.walk(stage):
        dirs.sort()
        for name in sorted(names):
            rel = os.path.relpath(os.path.join(root, name), stage)
            files.append(rel.replace(os.sep, "\\"))
    if not files:
        raise SystemExit("nothing staged")

    lines = [
        "[Version]",
        "Class=IEXPRESS",
        "SEDVersion=3",
        "[Options]",
        "PackagePurpose=InstallApp",
        "ShowInstallProgramWindow=0",
        "HideExtractAnimation=1",
        "UseLongFileName=1",
        "InsideCompressed=0",
        "CAB_FixedSize=0",
        "CAB_ResvCodeSigning=0",
        "RebootMode=N",
        "InstallPrompt=",
        "DisplayLicense=",
        "FinishMessage=",
        "TargetName=%s" % os.path.abspath(target_exe),
        "FriendlyName=Webpage Studio Setup",
        "AppLaunched=python.exe setup.py",
        "PostInstallCmd=<None>",
        "AdminQuietInstCmd=",
        "UserQuietInstCmd=",
        "SourceFiles=SourceFiles",
        "[Strings]",
    ]
    for i, rel in enumerate(files):
        lines.append("FILE%d=%s" % (i, rel))
    lines += ["[SourceFiles]", "SourceFiles0=%s\\" % os.path.abspath(stage), "[SourceFiles0]"]
    for i in range(len(files)):
        lines.append("%%FILE%d%%=" % i)
    with open(sed_path, "w", encoding="ascii", newline="\r\n") as fh:
        fh.write("\n".join(lines) + "\n")
    return len(files)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--python-dir", default=None, help="already extracted embeddable runtime")
    ap.add_argument("--desktop-pkg", default=None, help="desktop zip (defaults to out/)")
    ap.add_argument("--cache", default=os.path.join(HERE, ".cache"), help="runtime cache dir")
    ap.add_argument("--out", default=os.path.join(ROOT, "out"))
    ap.add_argument("--keep-stage", action="store_true")
    args = ap.parse_args()

    if os.name != "nt":
        raise SystemExit("the .exe installer can only be built on Windows (IExpress)")
    iexpress = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "iexpress.exe")
    if not os.path.isfile(iexpress):
        raise SystemExit("iexpress.exe not found; enable it under Windows components")

    ver = version()
    desktop_pkg = args.desktop_pkg or os.path.join(args.out, "webpage-studio-desktop.zip")
    if not os.path.isfile(desktop_pkg):
        raise SystemExit("build the desktop zip first: python tools/build.py")

    stage = os.path.join(tempfile.gettempdir(), "ws-exe-stage-%s" % ver)
    if args.python_dir:
        python_dir = args.python_dir
    else:
        cache = fetch_runtime(args.cache)
        python_dir = os.path.join(tempfile.gettempdir(), "ws-py-embed")
        if not os.path.isdir(python_dir):
            with zipfile.ZipFile(cache) as zf:
                zf.extractall(python_dir)
    print("staging payload (runtime: %s)" % python_dir)
    stage_payload(stage, python_dir, desktop_pkg)

    os.makedirs(args.out, exist_ok=True)
    target = os.path.join(args.out, "WebpageStudio-Setup-%s.exe" % ver)
    if os.path.isfile(target):
        os.remove(target)
    sed = os.path.join(stage, "..", "ws-exe-%s.sed" % ver)
    count = write_sed(sed, stage, target)
    print("packing %d files with iexpress" % count)
    # IExpress wants a plain path with no forward slashes
    code = subprocess.call([iexpress, "/N", "/Q", os.path.abspath(sed)])
    if code != 0 or not os.path.isfile(target):
        raise SystemExit("iexpress failed (exit %s)" % code)
    size = os.path.getsize(target) / 1024.0 / 1024.0
    print("built: %s (%.1f MB)" % (target, size))
    if not args.keep_stage:
        shutil.rmtree(stage, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
