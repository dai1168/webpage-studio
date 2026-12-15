/* Webpage Studio — native desktop window (Win32 + WebView2, no browser UI).
 *
 * Starts the local hub (pythonw hub.py) if it is not already answering, then
 * shows the hub inside an embedded WebView2 control in its own window with
 * the app icon. Closing the window stops a hub that this process started.
 *
 * Built with MinGW gcc; WebView2Loader.dll + WebView2.h come from the
 * Microsoft.Web.WebView2 NuGet package (see tools/build_native.py).
 */
#define _WIN32_WINNT 0x0A00
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <objbase.h>
#include <winsock2.h>
#include <ws2tcpip.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <wchar.h>
#include "WebView2.h"

#ifndef STDMETHODCALLTYPE
#define STDMETHODCALLTYPE
#endif

#define WM_APP_ENV_FAILED (WM_APP + 1)

static HWND g_hwnd = NULL;
static ICoreWebView2Controller *g_controller = NULL;
static ICoreWebView2 *g_webview = NULL;
static wchar_t g_app_dir[MAX_PATH];
static wchar_t g_url[256] = L"http://127.0.0.1:5273/";
static HANDLE g_hub_proc = NULL;
static int g_owned_hub = 0;
static int g_detach_hub = 0;
static int g_failed = 0;
static int g_nav_ok = 0;

static void wv_log(const char *fmt, ...) {
    wchar_t path[MAX_PATH + 64];
    wchar_t *tmp = NULL;
    FILE *f;
    va_list ap;
    size_t len;
    DWORD n = GetTempPathW(MAX_PATH, path);
    if (!n) return;
    _snwprintf(path + n, MAX_PATH - n, L"webpage-studio-launcher.log");
    f = _wfopen(path, L"a");
    if (!f) return;
    va_start(ap, fmt);
    vfprintf(f, fmt, ap);
    va_end(ap);
    fputc('\n', f);
    fclose(f);
    (void)tmp; (void)len;
}

/* ---------- small helpers ---------- */

static int port_open(int port) {
    SOCKET s;
    struct sockaddr_in a;
    fd_set wfds, efds;
    struct timeval tv;
    int ok;
    WSADATA wsa;
    WSAStartup(MAKEWORD(2, 2), &wsa);
    s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) return 0;
    u_long nb = 1;
    ioctlsocket(s, FIONBIO, &nb);
    memset(&a, 0, sizeof(a));
    a.sin_family = AF_INET;
    a.sin_port = htons((u_short)port);
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    connect(s, (struct sockaddr *)&a, sizeof(a));
    FD_ZERO(&wfds);
    FD_ZERO(&efds);
    FD_SET(s, &wfds);
    FD_SET(s, &efds);
    tv.tv_sec = 0;
    tv.tv_usec = 200000;
    ok = select(0, NULL, &wfds, &efds, &tv) > 0 && FD_ISSET(s, &wfds);
    if (ok) {
        int err = 0, len = sizeof(err);
        getsockopt(s, SOL_SOCKET, SO_ERROR, (char *)&err, &len);
        ok = (err == 0);
    }
    closesocket(s);
    return ok;
}

static int http_is_hub(int port) {
    SOCKET s;
    struct sockaddr_in a;
    char req[128], buf[512];
    int n, total = 0;
    DWORD timeout = 800;
    WSADATA wsa;
    WSAStartup(MAKEWORD(2, 2), &wsa);
    s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) return 0;
    setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, (const char *)&timeout, sizeof(timeout));
    setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, (const char *)&timeout, sizeof(timeout));
    memset(&a, 0, sizeof(a));
    a.sin_family = AF_INET;
    a.sin_port = htons((u_short)port);
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (connect(s, (struct sockaddr *)&a, sizeof(a)) != 0) { closesocket(s); return 0; }
    n = snprintf(req, sizeof(req),
                 "GET /api/ping HTTP/1.0\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n");
    send(s, req, n, 0);
    while (total < (int)sizeof(buf) - 1) {
        n = recv(s, buf + total, (int)sizeof(buf) - 1 - total, 0);
        if (n <= 0) break;
        total += n;
    }
    buf[total] = 0;
    closesocket(s);
    return strstr(buf, "404") == NULL && strstr(buf, "\"ok\"") != NULL;
}

static int read_hub_port(void) {
    wchar_t path[MAX_PATH + 32];
    FILE *f;
    int port = 0;
    _snwprintf(path, MAX_PATH + 32, L"%ls\\.hub-port", g_app_dir);
    f = _wfopen(path, L"rb");
    if (!f) return 0;
    if (fscanf(f, "%d", &port) != 1) port = 0;
    fclose(f);
    if (port < 1024 || port > 65535) return 0;
    return port;
}

static void detect_url(void) {
    int port = read_hub_port();
    if (port && http_is_hub(port)) {
        _snwprintf(g_url, 256, L"http://127.0.0.1:%d/", port);
    } else if (http_is_hub(5273)) {
        _snwprintf(g_url, 256, L"http://127.0.0.1:5273/");
    } else if (port) {
        _snwprintf(g_url, 256, L"http://127.0.0.1:%d/", port);
    } else {
        wcscpy(g_url, L"http://127.0.0.1:5273/");
    }
}

static int ensure_hub(void) {
    wchar_t py[MAX_PATH + 32], hub[MAX_PATH + 32], cmd[MAX_PATH * 2 + 128];
    int port, i;
    if (http_is_hub(5273)) return 1;
    /* hub may have fallen back to another port on a previous run */
    port = read_hub_port();
    if (port && port != 5273 && http_is_hub(port)) return 1;

    _snwprintf(py, MAX_PATH + 32, L"%ls\\python\\pythonw.exe", g_app_dir);
    if (GetFileAttributesW(py) == INVALID_FILE_ATTRIBUTES) {
        _snwprintf(py, MAX_PATH + 32, L"%ls\\python\\python.exe", g_app_dir);
        if (GetFileAttributesW(py) == INVALID_FILE_ATTRIBUTES) return 0;
    }
    _snwprintf(hub, MAX_PATH + 32, L"%ls\\hub.py", g_app_dir);
    if (GetFileAttributesW(hub) == INVALID_FILE_ATTRIBUTES) return 0;
    _snwprintf(cmd, MAX_PATH * 2 + 128, L"\"%ls\" \"%ls\"", py, hub);

    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    memset(&si, 0, sizeof(si));
    si.cb = sizeof(si);
    memset(&pi, 0, sizeof(pi));
    if (!CreateProcessW(NULL, cmd, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, g_app_dir, &si, &pi)) {
        return 0;
    }
    g_hub_proc = pi.hProcess;
    CloseHandle(pi.hThread);
    g_owned_hub = 1;

    for (i = 0; i < 160; i++) {
        DWORD code = 0;
        if (http_is_hub(5273)) return 1;
        port = read_hub_port();
        if (port && port != 5273 && http_is_hub(port)) return 1;
        if (GetExitCodeProcess(g_hub_proc, &code) && code != STILL_ACTIVE) return 0;
        Sleep(150);
    }
    return 0;
}

static void fallback_to_browser(void) {
    if (g_failed) return;
    g_failed = 1;
    g_detach_hub = 1; /* keep the hub alive: the browser page now depends on it */
    MessageBoxW(g_hwnd,
                L"未能启动内置窗口（这台电脑可能缺少 Microsoft Edge WebView2 运行时）。\n\n将改用默认浏览器打开 Webpage Studio。",
                L"Webpage Studio", MB_ICONWARNING | MB_OK);
    ShellExecuteW(NULL, L"open", g_url, NULL, NULL, SW_SHOWNORMAL);
    if (g_hwnd) PostMessageW(g_hwnd, WM_CLOSE, 0, 0);
}

/* ---------- WebView2 COM callbacks (CINTERFACE) ---------- */

typedef struct EnvHandler {
    ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler iface;
    LONG ref;
} EnvHandler;

typedef struct CtrlHandler {
    ICoreWebView2CreateCoreWebView2ControllerCompletedHandler iface;
    LONG ref;
} CtrlHandler;

typedef struct NewWinHandler {
    ICoreWebView2NewWindowRequestedEventHandler iface;
    LONG ref;
} NewWinHandler;

static HRESULT STDMETHODCALLTYPE NewWin_QI(ICoreWebView2NewWindowRequestedEventHandler *This, REFIID riid, void **ppv);
static ULONG STDMETHODCALLTYPE NewWin_AddRef(ICoreWebView2NewWindowRequestedEventHandler *This);
static ULONG STDMETHODCALLTYPE NewWin_Release(ICoreWebView2NewWindowRequestedEventHandler *This);
static HRESULT STDMETHODCALLTYPE NewWin_Invoke(ICoreWebView2NewWindowRequestedEventHandler *This, ICoreWebView2 *sender, ICoreWebView2NewWindowRequestedEventArgs *args);

static const ICoreWebView2NewWindowRequestedEventHandlerVtbl newwin_vtbl = {
    NewWin_QI, NewWin_AddRef, NewWin_Release, NewWin_Invoke
};

static HRESULT STDMETHODCALLTYPE NewWin_QI(ICoreWebView2NewWindowRequestedEventHandler *This, REFIID riid, void **ppv) {
    if (IsEqualIID(riid, &IID_IUnknown) || IsEqualIID(riid, &IID_ICoreWebView2NewWindowRequestedEventHandler)) {
        *ppv = This;
        return S_OK;
    }
    *ppv = NULL;
    return E_NOINTERFACE;
}
static ULONG STDMETHODCALLTYPE NewWin_AddRef(ICoreWebView2NewWindowRequestedEventHandler *This) {
    return InterlockedIncrement(&((NewWinHandler *)This)->ref);
}
static ULONG STDMETHODCALLTYPE NewWin_Release(ICoreWebView2NewWindowRequestedEventHandler *This) {
    ULONG r = InterlockedDecrement(&((NewWinHandler *)This)->ref);
    if (r == 0) free(This);
    return r;
}
static HRESULT STDMETHODCALLTYPE NewWin_Invoke(ICoreWebView2NewWindowRequestedEventHandler *This, ICoreWebView2 *sender, ICoreWebView2NewWindowRequestedEventArgs *args) {
    LPWSTR uri = NULL;
    (void)This;
    (void)sender;
    if (args && SUCCEEDED(args->lpVtbl->get_Uri(args, &uri)) && uri) {
        /* External links and "open in new window" previews go to the system
           browser; the app window itself stays on the hub. */
        ShellExecuteW(NULL, L"open", uri, NULL, NULL, SW_SHOWNORMAL);
        CoTaskMemFree(uri);
    }
    if (args) args->lpVtbl->put_Handled(args, TRUE);
    return S_OK;
}

typedef struct NavHandler {
    ICoreWebView2NavigationCompletedEventHandler iface;
    LONG ref;
} NavHandler;
static HRESULT STDMETHODCALLTYPE Nav_QI(ICoreWebView2NavigationCompletedEventHandler *This, REFIID riid, void **ppv) {
    if (IsEqualIID(riid, &IID_IUnknown) || IsEqualIID(riid, &IID_ICoreWebView2NavigationCompletedEventHandler)) { *ppv = This; return S_OK; }
    *ppv = NULL; return E_NOINTERFACE;
}
static ULONG STDMETHODCALLTYPE Nav_AddRef(ICoreWebView2NavigationCompletedEventHandler *This) { return InterlockedIncrement(&((NavHandler *)This)->ref); }
static ULONG STDMETHODCALLTYPE Nav_Release(ICoreWebView2NavigationCompletedEventHandler *This) { ULONG r = InterlockedDecrement(&((NavHandler *)This)->ref); if (!r) free(This); return r; }
static HRESULT STDMETHODCALLTYPE Nav_Invoke(ICoreWebView2NavigationCompletedEventHandler *This, ICoreWebView2 *sender, ICoreWebView2NavigationCompletedEventArgs *args) {
    BOOL ok = 0; COREWEBVIEW2_WEB_ERROR_STATUS st = 0; LPWSTR src = NULL;
    (void)This;
    if (args) { args->lpVtbl->get_IsSuccess(args, &ok); args->lpVtbl->get_WebErrorStatus(args, &st); }
    if (ok) { g_nav_ok = 1; if (g_hwnd) KillTimer(g_hwnd, 1); }
    if (sender && SUCCEEDED(sender->lpVtbl->get_Source(sender, &src)) && src) { wv_log("nav completed ok=%d err=%d src=%ls", (int)ok, (int)st, src); CoTaskMemFree(src); }
    else wv_log("nav completed ok=%d err=%d", (int)ok, (int)st);
    return S_OK;
}
static const ICoreWebView2NavigationCompletedEventHandlerVtbl nav_vtbl = { Nav_QI, Nav_AddRef, Nav_Release, Nav_Invoke };

static void attach_webview(ICoreWebView2 *wv) {
    NewWinHandler *nh;
    EventRegistrationToken tok;
    RECT rc;
    g_webview = wv;
    if (!wv) return;
    nh = (NewWinHandler *)calloc(1, sizeof(NewWinHandler));
    if (nh) {
        nh->iface.lpVtbl = &newwin_vtbl;
        nh->ref = 1;
        wv->lpVtbl->add_NewWindowRequested(wv, &nh->iface, &tok);
    {
        NavHandler *navh = (NavHandler *)calloc(1, sizeof(NavHandler));
        if (navh) {
            navh->iface.lpVtbl = &nav_vtbl;
            navh->ref = 1;
            wv->lpVtbl->add_NavigationCompleted(wv, &navh->iface, &tok);
        }
    }
    }
    {
        HRESULT hr = wv->lpVtbl->Navigate(wv, g_url);
        wv_log("Navigate(%ls) hr=0x%08lx", g_url, (unsigned long)hr);
    }
    if (g_controller) {
        HRESULT hb, hv;
        GetClientRect(g_hwnd, &rc);
        hb = g_controller->lpVtbl->put_Bounds(g_controller, rc);
        hv = g_controller->lpVtbl->put_IsVisible(g_controller, TRUE);
        { BOOL vis = -1; g_controller->lpVtbl->get_IsVisible(g_controller, &vis); wv_log("put_Bounds hr=0x%08lx (%ldx%ld) put_IsVisible hr=0x%08lx get_IsVisible=%d", (unsigned long)hb, (long)(rc.right - rc.left), (long)(rc.bottom - rc.top), (unsigned long)hv, (int)vis); }
        g_controller->lpVtbl->MoveFocus(g_controller, COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC);
    }
    if (g_hwnd) SetTimer(g_hwnd, 1, 12000, NULL);
}

static HRESULT STDMETHODCALLTYPE Ctrl_QI(ICoreWebView2CreateCoreWebView2ControllerCompletedHandler *This, REFIID riid, void **ppv);
static ULONG STDMETHODCALLTYPE Ctrl_AddRef(ICoreWebView2CreateCoreWebView2ControllerCompletedHandler *This);
static ULONG STDMETHODCALLTYPE Ctrl_Release(ICoreWebView2CreateCoreWebView2ControllerCompletedHandler *This);
static HRESULT STDMETHODCALLTYPE Ctrl_Invoke(ICoreWebView2CreateCoreWebView2ControllerCompletedHandler *This, HRESULT result, ICoreWebView2Controller *controller);

static const ICoreWebView2CreateCoreWebView2ControllerCompletedHandlerVtbl ctrl_vtbl = {
    Ctrl_QI, Ctrl_AddRef, Ctrl_Release, Ctrl_Invoke
};

static HRESULT STDMETHODCALLTYPE Ctrl_QI(ICoreWebView2CreateCoreWebView2ControllerCompletedHandler *This, REFIID riid, void **ppv) {
    if (IsEqualIID(riid, &IID_IUnknown) || IsEqualIID(riid, &IID_ICoreWebView2CreateCoreWebView2ControllerCompletedHandler)) {
        *ppv = This;
        return S_OK;
    }
    *ppv = NULL;
    return E_NOINTERFACE;
}
static ULONG STDMETHODCALLTYPE Ctrl_AddRef(ICoreWebView2CreateCoreWebView2ControllerCompletedHandler *This) {
    return InterlockedIncrement(&((CtrlHandler *)This)->ref);
}
static ULONG STDMETHODCALLTYPE Ctrl_Release(ICoreWebView2CreateCoreWebView2ControllerCompletedHandler *This) {
    ULONG r = InterlockedDecrement(&((CtrlHandler *)This)->ref);
    if (r == 0) free(This);
    return r;
}
static HRESULT STDMETHODCALLTYPE Ctrl_Invoke(ICoreWebView2CreateCoreWebView2ControllerCompletedHandler *This, HRESULT result, ICoreWebView2Controller *controller) {
    (void)This;
    wv_log("controller callback result=0x%08lx controller=%p", (unsigned long)result, (void *)controller);
    if (FAILED(result) || !controller) {
        fallback_to_browser();
        return S_OK;
    }
    g_controller = controller;
    controller->lpVtbl->AddRef(controller);
    {
        ICoreWebView2 *wv = NULL;
        HRESULT hr = controller->lpVtbl->get_CoreWebView2(controller, &wv);
        wv_log("get_CoreWebView2 hr=0x%08lx wv=%p", (unsigned long)hr, (void *)wv);
        if (SUCCEEDED(hr) && wv) {
            attach_webview(wv);
        } else {
            fallback_to_browser();
        }
    }
    return S_OK;
}

static HRESULT STDMETHODCALLTYPE Env_QI(ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler *This, REFIID riid, void **ppv);
static ULONG STDMETHODCALLTYPE Env_AddRef(ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler *This);
static ULONG STDMETHODCALLTYPE Env_Release(ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler *This);
static HRESULT STDMETHODCALLTYPE Env_Invoke(ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler *This, HRESULT result, ICoreWebView2Environment *env);

static const ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandlerVtbl env_vtbl = {
    Env_QI, Env_AddRef, Env_Release, Env_Invoke
};

static HRESULT STDMETHODCALLTYPE Env_QI(ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler *This, REFIID riid, void **ppv) {
    if (IsEqualIID(riid, &IID_IUnknown) || IsEqualIID(riid, &IID_ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler)) {
        *ppv = This;
        return S_OK;
    }
    *ppv = NULL;
    return E_NOINTERFACE;
}
static ULONG STDMETHODCALLTYPE Env_AddRef(ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler *This) {
    return InterlockedIncrement(&((EnvHandler *)This)->ref);
}
static ULONG STDMETHODCALLTYPE Env_Release(ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler *This) {
    ULONG r = InterlockedDecrement(&((EnvHandler *)This)->ref);
    if (r == 0) free(This);
    return r;
}
static HRESULT STDMETHODCALLTYPE Env_Invoke(ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler *This, HRESULT result, ICoreWebView2Environment *env) {
    (void)This;
    wv_log("env callback result=0x%08lx env=%p", (unsigned long)result, (void *)env);
    if (FAILED(result) || !env) {
        fallback_to_browser();
        return S_OK;
    }
    {
        CtrlHandler *ch = (CtrlHandler *)calloc(1, sizeof(CtrlHandler));
        if (!ch) { fallback_to_browser(); return S_OK; }
        ch->iface.lpVtbl = &ctrl_vtbl;
        ch->ref = 1;
        if (FAILED(env->lpVtbl->CreateCoreWebView2Controller(env, g_hwnd, &ch->iface))) {
            fallback_to_browser();
        }
    }
    return S_OK;
}

typedef HRESULT (STDAPICALLTYPE *CreateEnvFn)(PCWSTR, PCWSTR, ICoreWebView2EnvironmentOptions *,
                                              ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler *);

static void start_webview(void) {
    wchar_t dll_path[MAX_PATH + 32], data_dir[MAX_PATH + 64];
    HMODULE loader;
    CreateEnvFn create_env;
    EnvHandler *eh;
    const wchar_t *local = _wgetenv(L"LOCALAPPDATA");

    if (local && *local) _snwprintf(data_dir, MAX_PATH + 64, L"%ls\\WebpageStudio\\WebView2", local);
    else _snwprintf(data_dir, MAX_PATH + 64, L"%ls\\.webview2", g_app_dir);
    CreateDirectoryW(data_dir, NULL);

    _snwprintf(dll_path, MAX_PATH + 32, L"%ls\\WebView2Loader.dll", g_app_dir);
    loader = LoadLibraryW(dll_path);
    if (!loader) loader = LoadLibraryW(L"WebView2Loader.dll");
    if (!loader) { fallback_to_browser(); return; }
    create_env = (CreateEnvFn)GetProcAddress(loader, "CreateCoreWebView2EnvironmentWithOptions");
    if (!create_env) { fallback_to_browser(); return; }

    eh = (EnvHandler *)calloc(1, sizeof(EnvHandler));
    if (!eh) { fallback_to_browser(); return; }
    eh->iface.lpVtbl = &env_vtbl;
    eh->ref = 1;
    {
        HRESULT hr = create_env(NULL, data_dir, NULL, &eh->iface);
        wv_log("CreateCoreWebView2EnvironmentWithOptions hr=0x%08lx data=%ls", (unsigned long)hr, data_dir);
        if (FAILED(hr)) {
            fallback_to_browser();
        }
    }
}

/* ---------- window ---------- */

static LRESULT CALLBACK wnd_proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
    case WM_SIZE:
        if (g_controller) {
            RECT rc;
            GetClientRect(hwnd, &rc);
            g_controller->lpVtbl->put_Bounds(g_controller, rc);
        }
        return 0;
    case WM_TIMER:
        if (wp == 1 && !g_nav_ok) {
            KillTimer(hwnd, 1);
            wv_log("navigation timeout -> fallback to browser");
            fallback_to_browser();
        }
        return 0;
    case WM_GETMINMAXINFO: {
        MINMAXINFO *mmi = (MINMAXINFO *)lp;
        mmi->ptMinTrackSize.x = 900;
        mmi->ptMinTrackSize.y = 620;
        return 0;
    }
    case WM_SETFOCUS:
        if (g_controller) g_controller->lpVtbl->MoveFocus(g_controller, COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC);
        return 0;
    case WM_CLOSE:
        DestroyWindow(hwnd);
        return 0;
    case WM_DESTROY:
        if (g_webview) { g_webview->lpVtbl->Release(g_webview); g_webview = NULL; }
        if (g_controller) { g_controller->lpVtbl->Close(g_controller); g_controller->lpVtbl->Release(g_controller); g_controller = NULL; }
        if (g_owned_hub && g_hub_proc && !g_detach_hub) {
            TerminateProcess(g_hub_proc, 0);
            CloseHandle(g_hub_proc);
            g_hub_proc = NULL;
        }
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(hwnd, msg, wp, lp);
}

static DWORD WINAPI hub_watch(LPVOID param) {
    (void)param;
    if (WaitForSingleObject(g_hub_proc, INFINITE) == WAIT_OBJECT_0) {
        /* Hub exited (update restart, uninstall, or crash): close this window
           so a fresh launcher can take over. */
        Sleep(100);
        if (g_hwnd) PostMessageW(g_hwnd, WM_CLOSE, 0, 0);
    }
    return 0;
}

static int acquire_single(void) {
    int i;
    for (i = 0; i < 40; i++) {
        HANDLE m = CreateMutexW(NULL, TRUE, L"Local\\WebpageStudio.SingleInstance");
        if (m) {
            if (GetLastError() != ERROR_ALREADY_EXISTS) return 1; /* keep handle open */
            CloseHandle(m);
            {
                HWND existing = FindWindowW(L"WebpageStudioMain", NULL);
                if (existing) {
                    ShowWindow(existing, SW_RESTORE);
                    SetForegroundWindow(existing);
                    return 0;
                }
            }
        }
        Sleep(100);
    }
    return 0;
}

int WINAPI wWinMain(HINSTANCE hInst, HINSTANCE prev, LPWSTR cmdline, int show) {
    WNDCLASSEXW wc;
    DWORD style = WS_OVERLAPPEDWINDOW;
    int w = 1440, h = 940;
    RECT wa;
    HWND hwnd;
    MSG msg;
    wchar_t icon_path[MAX_PATH + 32];
    HICON icon = NULL;
    (void)prev; (void)cmdline; (void)show;

    SetProcessDPIAware();
    CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    GetModuleFileNameW(NULL, g_app_dir, MAX_PATH);
    {
        wchar_t *slash = wcsrchr(g_app_dir, L'\\');
        if (slash) *slash = 0;
    }
    if (!acquire_single()) return 0;

    detect_url();
    {
        const wchar_t *test_url = _wgetenv(L"WEBPAGE_STUDIO_TEST_URL");
        if (test_url && *test_url) wcsncpy(g_url, test_url, 255), g_url[255] = 0;
    }
    if (!ensure_hub()) {
        MessageBoxW(NULL,
                    L"无法启动 Webpage Studio 本地服务。\n\n请确认安装目录完整，或重新运行安装程序。",
                    L"Webpage Studio", MB_ICONERROR | MB_OK);
        return 1;
    }

    memset(&wc, 0, sizeof(wc));
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = wnd_proc;
    wc.hInstance = hInst;
    wc.hCursor = LoadCursorW(NULL, IDC_ARROW);
    wc.hbrBackground = (HBRUSH)GetStockObject(WHITE_BRUSH);
    wc.lpszClassName = L"WebpageStudioMain";
    _snwprintf(icon_path, MAX_PATH + 32, L"%ls\\engine\\assets\\app.ico", g_app_dir);
    icon = (HICON)LoadImageW(NULL, icon_path, IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE);
    if (!icon) icon = LoadIconW(NULL, IDI_APPLICATION);
    wc.hIcon = icon;
    wc.hIconSm = icon;
    RegisterClassExW(&wc);

    SystemParametersInfoW(SPI_GETWORKAREA, 0, &wa, 0);
    if (wa.right - wa.left < w) w = wa.right - wa.left;
    if (wa.bottom - wa.top < h) h = wa.bottom - wa.top;
    hwnd = CreateWindowExW(0, L"WebpageStudioMain", L"Webpage Studio", style,
                           wa.left + ((wa.right - wa.left) - w) / 2,
                           wa.top + ((wa.bottom - wa.top) - h) / 2,
                           w, h, NULL, NULL, hInst, NULL);
    if (!hwnd) return 1;
    g_hwnd = hwnd;
    if (g_owned_hub && g_hub_proc) {
        HANDLE th = CreateThread(NULL, 0, hub_watch, NULL, 0, NULL);
        if (th) CloseHandle(th);
    }
    ShowWindow(hwnd, SW_SHOWNORMAL);
    UpdateWindow(hwnd);
    start_webview();

    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    CoUninitialize();
    return 0;
}
