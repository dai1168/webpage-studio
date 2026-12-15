/* Webpage Studio — setup wizard (Win32 GUI, no external dependencies).
 *
 * Pages: Welcome -> Choose install folder -> Installing -> Finish.
 * Starts with a welcome page, so the user is never dropped straight into a
 * folder dialog; the folder page clearly explains what is being chosen.
 *
 * Built with MinGW gcc (see tools/build_native.py). Invoked by setup.py
 * inside the self-extracting installer with the staged paths.
 */
#define _WIN32_WINNT 0x0601
#define _WIN32_IE 0x0700
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <shellapi.h>
#include <shlobj.h>
#include <objbase.h>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>

#define APP_TITLE L"Webpage Studio"

#define IDC_TITLE 101
#define IDC_DESC 102
#define IDC_BRAND 104
#define IDC_LABEL 109
#define IDC_EDIT 110
#define IDC_BROWSE 111
#define IDC_INFO 113
#define IDC_NOTE 114
#define IDC_PROGRESS 120
#define IDC_LAUNCH 130
#define IDC_BACK 201
#define IDC_NEXT 202
#define IDC_CANCEL 203
#define WM_APP_INSTALL_DONE (WM_APP + 5)

#define BASE_W 640
#define BASE_H 500
#define FOOTER_H 68

static HWND g_hwnd = NULL;
static HWND hTitle, hDesc, hBrand, hLabel, hEdit, hBrowse, hInfo, hNote, hProg, hLaunch;
static HFONT fBrand, fTitle, fDesc, fSmall, fButton;
static HBRUSH brWhite, brFooter;
static int g_dpi = 96;
static int g_page = 0;
static int g_installing = 0;
static int g_exit_code = 2;

static wchar_t g_python[MAX_PATH * 2] = L"";
static wchar_t g_runtime[MAX_PATH * 2] = L"";
static wchar_t g_installer[MAX_PATH * 2] = L"";
static wchar_t g_app[MAX_PATH * 2] = L"";
static wchar_t g_icon[MAX_PATH * 2] = L"";
static wchar_t g_version[64] = L"";
static wchar_t g_log[MAX_PATH * 2] = L"";
static wchar_t g_default_dest[MAX_PATH * 2] = L"";

static int S(int v) { return MulDiv(v, g_dpi, 96); }

static void make_font(HFONT *out, int pt, int weight) {
    *out = CreateFontW(-MulDiv(pt, g_dpi, 72), 0, 0, 0, weight, FALSE, FALSE, FALSE,
                       DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                       CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_SWISS, L"Microsoft YaHei UI");
}

static int file_exists(const wchar_t *path) {
    return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES;
}

static void read_trim(const wchar_t *path, wchar_t *out, int cch) {
    FILE *f;
    char buf[256];
    size_t n;
    out[0] = 0;
    f = _wfopen(path, L"rb");
    if (!f) return;
    if (!fgets(buf, sizeof(buf), f)) buf[0] = 0;
    fclose(f);
    n = strlen(buf);
    while (n && (buf[n - 1] == '\n' || buf[n - 1] == '\r' || buf[n - 1] == ' ' || buf[n - 1] == '\t')) buf[--n] = 0;
    if (buf[0]) MultiByteToWideChar(CP_UTF8, 0, buf, -1, out, cch);
}

static void default_dest(wchar_t *out, int cch) {
    const wchar_t *local = _wgetenv(L"LOCALAPPDATA");
    if (GetDriveTypeW(L"D:\\") == DRIVE_FIXED || GetDriveTypeW(L"D:\\") == DRIVE_REMOVABLE) {
        _snwprintf(out, cch, L"D:\\WorkBuddy\\WebpageStudio");
    } else if (local && *local) {
        _snwprintf(out, cch, L"%ls\\WebpageStudio", local);
    } else {
        _snwprintf(out, cch, L"C:\\WebpageStudio");
    }
}

static void get_edit_text(wchar_t *out, int cch) {
    out[0] = 0;
    GetWindowTextW(hEdit, out, cch);
    {
        size_t n = wcslen(out);
        while (n && (out[n - 1] == L' ' || out[n - 1] == L'"')) out[--n] = 0;
        if (n > 1 && out[0] == L'"') { memmove(out, out + 1, (n) * sizeof(wchar_t)); }
    }
}

static void format_size(unsigned long long bytes, wchar_t *out, int cch) {
    double gb = (double)bytes / (1024.0 * 1024.0 * 1024.0);
    if (gb >= 1.0) _snwprintf(out, cch, L"%.1f GB", gb);
    else _snwprintf(out, cch, L"%.0f MB", (double)bytes / (1024.0 * 1024.0));
}

static void update_dir_info(void) {
    wchar_t dest[MAX_PATH * 2], info[512], note[512], bytes[64], ver[64], existing[MAX_PATH * 2];
    ULARGE_INTEGER avail, total, freeto;
    dest[0] = 0;
    if (g_page == 1) get_edit_text(dest, MAX_PATH * 2);
    avail.QuadPart = 0;
    if (dest[0]) {
        wchar_t root[MAX_PATH * 2];
        wcsncpy(root, dest, MAX_PATH * 2 - 1);
        root[MAX_PATH * 2 - 1] = 0;
        if (wcslen(root) >= 2 && root[1] == L':') {
            root[2] = L'\\'; root[3] = 0;
            if (!GetDiskFreeSpaceExW(root, &avail, &total, &freeto)) avail.QuadPart = 0;
        }
    }
    format_size(avail.QuadPart, bytes, 64);
    if (avail.QuadPart > 0) {
        _snwprintf(info, 512, L"需要空间约 60 MB    该磁盘可用空间 %ls", bytes);
    } else {
        _snwprintf(info, 512, L"需要空间约 60 MB");
    }
    SetWindowTextW(hInfo, info);

    note[0] = 0;
    if (dest[0]) {
        _snwprintf(existing, MAX_PATH * 2, L"%ls\\engine\\VERSION", dest);
        read_trim(existing, ver, 64);
        if (ver[0]) {
            _snwprintf(note, 512, L"检测到该文件夹已有旧版本（v%ls），安装会继续并覆盖更新，项目文件不受影响。", ver);
        } else if (file_exists(dest)) {
            _snwprintf(note, 512, L"该文件夹已存在，安装程序会把 Webpage Studio 安装到这里。");
        } else {
            _snwprintf(note, 512, L"该文件夹将在安装时自动创建。");
        }
    }
    SetWindowTextW(hNote, note);
}

static void set_visible(HWND h, int vis) {
    ShowWindow(h, vis ? SW_SHOW : SW_HIDE);
}

static void switch_page(int page) {
    g_page = page;
    SetWindowTextW(hTitle, page == 0 ? L"欢迎安装 Webpage Studio" :
                           page == 1 ? L"选择安装位置" :
                           page == 2 ? L"正在安装 Webpage Studio" :
                                       L"Webpage Studio 安装完成");
    if (page == 0) {
        SetWindowTextW(hDesc,
            L"Webpage Studio 是一个不写代码就能搭建网页的可视化工具，也可以让 AI 智能体先搭好初稿，再由你微调。\r\n\r\n"
            L"本向导将把桌面版安装到这台电脑：\r\n"
            L"    •  独立的桌面应用窗口、项目管理与侧边预览\r\n"
            L"    •  可视化工作台、多页面与模板\r\n"
            L"    •  自动为检测到的智能体配置 MCP 连接\r\n"
            L"    •  桌面和开始菜单快捷方式\r\n\r\n"
            L"点击「下一步」选择安装位置。");
    } else if (page == 1) {
        SetWindowTextW(hDesc,
            L"请选择 Webpage Studio 的安装位置。\r\n"
            L"安装程序会把程序文件、运行环境和快捷方式放到下面这个文件夹里。\r\n"
            L"如果不想使用默认位置，可以点击「浏览…」选择其他文件夹。");
    } else if (page == 2) {
        SetWindowTextW(hDesc,
            L"正在复制程序文件、创建快捷方式和配置智能体连接，请稍候。\r\n安装过程通常只需要十几秒，请不要关闭此窗口。");
    } else {
        wchar_t dest[MAX_PATH * 2], text[1024];
        get_edit_text(dest, MAX_PATH * 2);
        _snwprintf(text, 1024,
                   L"Webpage Studio 已成功安装到：\r\n\r\n    %ls\r\n\r\n"
                   L"桌面和开始菜单已创建快捷方式；检测到的智能体已写入 MCP 配置。\r\n\r\n"
                   L"点击「完成」关闭安装向导。", dest);
        SetWindowTextW(hDesc, text);
    }
    set_visible(hLabel, page == 1);
    set_visible(hEdit, page == 1);
    set_visible(hBrowse, page == 1);
    set_visible(hInfo, page == 1);
    set_visible(hNote, page == 1);
    set_visible(hProg, page == 2);
    set_visible(hLaunch, page == 3);
    if (page == 1) update_dir_info();

    set_visible(GetDlgItem(g_hwnd, IDC_BACK), page == 1);
    set_visible(GetDlgItem(g_hwnd, IDC_NEXT), page != 2);
    set_visible(GetDlgItem(g_hwnd, IDC_CANCEL), page == 0 || page == 1);
    EnableWindow(GetDlgItem(g_hwnd, IDC_BACK), TRUE);
    EnableWindow(GetDlgItem(g_hwnd, IDC_NEXT), TRUE);
    EnableWindow(GetDlgItem(g_hwnd, IDC_CANCEL), TRUE);
    SetWindowTextW(GetDlgItem(g_hwnd, IDC_NEXT),
                   page == 0 ? L"下一步 >" : page == 1 ? L"安装" : L"完成");
    {
        int next_x = S(BASE_W - 36 - 92);
        int back_x = S(BASE_W - 36 - 92 - 8 - 92);
        int cancel_x = S(BASE_W - 36 - 92 - 8 - 92 - 8 - 92);
        SetWindowPos(GetDlgItem(g_hwnd, IDC_CANCEL), NULL, cancel_x, S(BASE_H - 50), S(92), S(32), SWP_NOZORDER);
        /* On the finish page only "完成" is shown, right aligned. */
        SetWindowPos(GetDlgItem(g_hwnd, IDC_NEXT), NULL, page == 3 ? cancel_x : next_x, S(BASE_H - 50), S(92), S(32), SWP_NOZORDER);
        SetWindowPos(GetDlgItem(g_hwnd, IDC_BACK), NULL, back_x, S(BASE_H - 50), S(92), S(32), SWP_NOZORDER);
    }
    if (page == 3) {
        SendMessageW(hLaunch, BM_SETCHECK, BST_CHECKED, 0);
        SetFocus(GetDlgItem(g_hwnd, IDC_NEXT));
    } else if (page == 1) {
        SetFocus(hEdit);
        SendMessageW(hEdit, EM_SETSEL, 0, -1);
    }
    InvalidateRect(g_hwnd, NULL, TRUE);
}

/* ---------- installation thread ---------- */

typedef struct InstallJob {
    wchar_t dest[MAX_PATH * 2];
    wchar_t runtime[MAX_PATH * 2];
    wchar_t python[MAX_PATH * 2];
    wchar_t installer[MAX_PATH * 2];
    wchar_t log[MAX_PATH * 2];
    wchar_t cwd[MAX_PATH * 2];
} InstallJob;

static DWORD WINAPI install_thread(LPVOID p) {
    InstallJob *job = (InstallJob *)p;
    wchar_t cmd[MAX_PATH * 6];
    SECURITY_ATTRIBUTES sa;
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    HANDLE hlog;
    DWORD code = 1;

    sa.nLength = sizeof(sa);
    sa.lpSecurityDescriptor = NULL;
    sa.bInheritHandle = TRUE;
    hlog = CreateFileW(job->log, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, &sa,
                       CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);

    SetEnvironmentVariableW(L"WEBPAGE_STUDIO_PYTHON", job->runtime);
    SetEnvironmentVariableW(L"WEBPAGE_STUDIO_DEST", NULL);

    _snwprintf(cmd, MAX_PATH * 6, L"\"%ls\" \"%ls\" --yes --force --dest \"%ls\"",
               job->python, job->installer, job->dest);
    memset(&si, 0, sizeof(si));
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES | STARTF_USESHOWWINDOW;
    si.wShowWindow = SW_HIDE;
    si.hStdOutput = hlog;
    si.hStdError = hlog;
    si.hStdInput = NULL;
    memset(&pi, 0, sizeof(pi));
    if (CreateProcessW(NULL, cmd, NULL, NULL, TRUE, CREATE_NO_WINDOW, NULL, job->cwd, &si, &pi)) {
        WaitForSingleObject(pi.hProcess, INFINITE);
        GetExitCodeProcess(pi.hProcess, &code);
        CloseHandle(pi.hThread);
        CloseHandle(pi.hProcess);
    }
    if (hlog != INVALID_HANDLE_VALUE) CloseHandle(hlog);
    free(job);
    PostMessageW(g_hwnd, WM_APP_INSTALL_DONE, (WPARAM)code, 0);
    return 0;
}

static void start_install(void) {
    InstallJob *job = (InstallJob *)calloc(1, sizeof(InstallJob));
    HANDLE th;
    if (!job) return;
    get_edit_text(job->dest, MAX_PATH * 2);
    wcsncpy(job->runtime, g_runtime, MAX_PATH * 2 - 1);
    wcsncpy(job->python, g_python, MAX_PATH * 2 - 1);
    wcsncpy(job->installer, g_installer, MAX_PATH * 2 - 1);
    wcsncpy(job->log, g_log, MAX_PATH * 2 - 1);
    wcsncpy(job->cwd, g_python, MAX_PATH * 2 - 1);
    {
        wchar_t *slash = wcsrchr(job->cwd, L'\\');
        if (slash) *slash = 0;
    }
    g_installing = 1;
    switch_page(2);
    SendMessageW(hProg, PBM_SETMARQUEE, TRUE, 30);
    EnableWindow(GetDlgItem(g_hwnd, IDC_BACK), FALSE);
    EnableWindow(GetDlgItem(g_hwnd, IDC_NEXT), FALSE);
    th = CreateThread(NULL, 0, install_thread, job, 0, NULL);
    if (th) CloseHandle(th);
}

static void finish_and_close(void) {
    wchar_t dest[MAX_PATH * 2], exe[MAX_PATH * 2];
    const wchar_t *no_launch = _wgetenv(L"WEBPAGE_STUDIO_NO_LAUNCH");
    if ((!no_launch || !*no_launch) && SendMessageW(hLaunch, BM_GETCHECK, 0, 0) == BST_CHECKED) {
        get_edit_text(dest, MAX_PATH * 2);
        _snwprintf(exe, MAX_PATH * 2, L"%ls\\WebpageStudio.exe", dest);
        if (file_exists(exe)) {
            ShellExecuteW(NULL, L"open", exe, NULL, dest, SW_SHOWNORMAL);
        } else {
            wchar_t hub[MAX_PATH * 2];
            _snwprintf(hub, MAX_PATH * 2, L"%ls\\hub.py", dest);
            _snwprintf(exe, MAX_PATH * 2, L"%ls\\python\\pythonw.exe", dest);
            if (file_exists(exe) && file_exists(hub)) {
                wchar_t params[MAX_PATH * 2 + 32];
                _snwprintf(params, MAX_PATH * 2 + 32, L"\"%ls\" --open", hub);
                ShellExecuteW(NULL, L"open", exe, params, dest, SW_SHOWNORMAL);
            }
        }
    }
    g_exit_code = 0;
    DestroyWindow(g_hwnd);
}

static void browse_folder(void) {
    BROWSEINFOW bi;
    wchar_t cur[MAX_PATH * 2], chosen[MAX_PATH * 2];
    LPITEMIDLIST pidl;
    memset(&bi, 0, sizeof(bi));
    memset(chosen, 0, sizeof(chosen));
    bi.hwndOwner = g_hwnd;
    bi.lpszTitle = L"选择 Webpage Studio 的安装目录\n（将在这个位置创建或使用 WebpageStudio 文件夹）";
    bi.ulFlags = BIF_RETURNONLYFSDIRS | BIF_NEWDIALOGSTYLE | BIF_EDITBOX;
    pidl = SHBrowseForFolderW(&bi);
    if (!pidl) return;
    if (SHGetPathFromIDListW(pidl, chosen)) {
        size_t n = wcslen(chosen);
        const wchar_t *base;
        while (n > 3 && (chosen[n - 1] == L'\\' || chosen[n - 1] == L'/')) chosen[--n] = 0;
        base = wcsrchr(chosen, L'\\');
        base = base ? base + 1 : chosen;
        if (_wcsicmp(base, L"WebpageStudio") != 0) {
            if (n + 15 < MAX_PATH * 2) wcscat(chosen, L"\\WebpageStudio");
        }
        SetWindowTextW(hEdit, chosen);
        update_dir_info();
    }
    CoTaskMemFree(pidl);
}

static void on_next(void) {
    if (g_page == 0) {
        switch_page(1);
    } else if (g_page == 1) {
        wchar_t dest[MAX_PATH * 2];
        size_t n;
        get_edit_text(dest, MAX_PATH * 2);
        n = wcslen(dest);
        if (n == 0) {
            MessageBoxW(g_hwnd, L"请先填写或选择安装位置。", APP_TITLE, MB_ICONINFORMATION | MB_OK);
            SetFocus(hEdit);
            return;
        }
        if ((n == 3 && dest[1] == L':' && dest[2] == L'\\') || (n == 2 && dest[1] == L':')) {
            MessageBoxW(g_hwnd, L"请不要直接安装到磁盘根目录，请选择一个文件夹（例如 D:\\WorkBuddy\\WebpageStudio）。",
                        APP_TITLE, MB_ICONINFORMATION | MB_OK);
            SetFocus(hEdit);
            return;
        }
        if (n >= 2 && dest[1] == L':') {
            wchar_t root[4] = { dest[0], L':', L'\\', 0 };
            if (GetDriveTypeW(root) == DRIVE_NO_ROOT_DIR) {
                MessageBoxW(g_hwnd, L"找不到这个磁盘，请检查路径是否正确。", APP_TITLE, MB_ICONWARNING | MB_OK);
                SetFocus(hEdit);
                return;
            }
        }
        start_install();
    } else if (g_page == 3) {
        finish_and_close();
    }
}

static LRESULT CALLBACK wnd_proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
    case WM_CREATE: {
        HICON icon = NULL;
        if (g_icon[0]) icon = (HICON)LoadImageW(NULL, g_icon, IMAGE_ICON, S(40), S(40), LR_LOADFROMFILE);
        if (icon) {
            SendMessageW(hwnd, WM_SETICON, ICON_BIG, (LPARAM)icon);
            SendMessageW(hwnd, WM_SETICON, ICON_SMALL, (LPARAM)icon);
        }
        hBrand = CreateWindowExW(0, L"STATIC", L"Webpage Studio 安装程序", WS_CHILD | WS_VISIBLE | SS_LEFT,
                                 S(84), S(36), S(400), S(26), hwnd, (HMENU)IDC_BRAND, NULL, NULL);
        hTitle = CreateWindowExW(0, L"STATIC", L"", WS_CHILD | WS_VISIBLE | SS_LEFT,
                                 S(36), S(82), S(568), S(36), hwnd, (HMENU)IDC_TITLE, NULL, NULL);
        hDesc = CreateWindowExW(0, L"STATIC", L"", WS_CHILD | WS_VISIBLE | SS_LEFT,
                                S(36), S(128), S(568), S(252), hwnd, (HMENU)IDC_DESC, NULL, NULL);
        hLabel = CreateWindowExW(0, L"STATIC", L"安装到：", WS_CHILD | SS_LEFT,
                                 S(36), S(236), S(200), S(22), hwnd, (HMENU)IDC_LABEL, NULL, NULL);
        hEdit = CreateWindowExW(WS_EX_CLIENTEDGE, L"EDIT", L"", WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL,
                                S(36), S(262), S(462), S(28), hwnd, (HMENU)IDC_EDIT, NULL, NULL);
        hBrowse = CreateWindowExW(0, L"BUTTON", L"浏览…", WS_CHILD | WS_VISIBLE | BS_PUSHBUTTON,
                                  S(508), S(261), S(96), S(30), hwnd, (HMENU)IDC_BROWSE, NULL, NULL);
        hInfo = CreateWindowExW(0, L"STATIC", L"", WS_CHILD | WS_VISIBLE | SS_LEFT,
                                S(36), S(304), S(568), S(22), hwnd, (HMENU)IDC_INFO, NULL, NULL);
        hNote = CreateWindowExW(0, L"STATIC", L"", WS_CHILD | WS_VISIBLE | SS_LEFT,
                                S(36), S(330), S(568), S(56), hwnd, (HMENU)IDC_NOTE, NULL, NULL);
        hProg = CreateWindowExW(0, PROGRESS_CLASSW, NULL, WS_CHILD | PBS_MARQUEE,
                                S(36), S(304), S(568), S(18), hwnd, (HMENU)IDC_PROGRESS, NULL, NULL);
        hLaunch = CreateWindowExW(0, L"BUTTON", L"立即启动 Webpage Studio",
                                  WS_CHILD | BS_AUTOCHECKBOX, S(36), S(330), S(360), S(26),
                                  hwnd, (HMENU)IDC_LAUNCH, NULL, NULL);
        CreateWindowExW(0, L"BUTTON", L"< 上一步", WS_CHILD | BS_PUSHBUTTON,
                        S(312), S(BASE_H - 50), S(92), S(32), hwnd, (HMENU)IDC_BACK, NULL, NULL);
        CreateWindowExW(0, L"BUTTON", L"下一步 >", WS_CHILD | WS_VISIBLE | BS_DEFPUSHBUTTON,
                        S(412), S(BASE_H - 50), S(92), S(32), hwnd, (HMENU)IDC_NEXT, NULL, NULL);
        CreateWindowExW(0, L"BUTTON", L"取消", WS_CHILD | WS_VISIBLE | BS_PUSHBUTTON,
                        S(512), S(BASE_H - 50), S(92), S(32), hwnd, (HMENU)IDC_CANCEL, NULL, NULL);
        {
            HWND kids[] = { hBrand, hTitle, hDesc, hLabel, hEdit, hBrowse, hInfo, hNote, hLaunch,
                            GetDlgItem(hwnd, IDC_BACK), GetDlgItem(hwnd, IDC_NEXT), GetDlgItem(hwnd, IDC_CANCEL) };
            HFONT fonts[] = { fBrand, fTitle, fDesc, fDesc, fDesc, fButton, fSmall, fSmall, fDesc,
                              fButton, fButton, fButton };
            int i;
            for (i = 0; i < (int)(sizeof(kids) / sizeof(kids[0])); i++) {
                if (kids[i]) SendMessageW(kids[i], WM_SETFONT, (WPARAM)fonts[i], TRUE);
            }
        }
        switch_page(0);
        return 0;
    }
    case WM_CTLCOLORSTATIC: {
        HDC hdc = (HDC)wp;
        SetBkMode(hdc, TRANSPARENT);
        return (LRESULT)brWhite;
    }
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC hdc = BeginPaint(hwnd, &ps);
        RECT rc, footer;
        HBRUSH line = CreateSolidBrush(RGB(226, 226, 233));
        GetClientRect(hwnd, &rc);
        /* footer strip */
        footer.left = 0; footer.right = rc.right;
        footer.top = rc.bottom - S(FOOTER_H); footer.bottom = rc.bottom;
        FillRect(hdc, &footer, brFooter);
        {
            RECT top = footer;
            top.bottom = top.top + 1;
            FillRect(hdc, &top, line);
        }
        /* app icon at top-left (drawn from file so no resource is needed) */
        if (g_icon[0]) {
            HICON ic = (HICON)LoadImageW(NULL, g_icon, IMAGE_ICON, S(40), S(40), LR_LOADFROMFILE);
            if (ic) {
                DrawIconEx(hdc, S(36), S(28), ic, S(40), S(40), 0, NULL, DI_NORMAL);
                DestroyIcon(ic);
            }
        }
        DeleteObject(line);
        EndPaint(hwnd, &ps);
        return 0;
    }
    case WM_GETMINMAXINFO: {
        MINMAXINFO *mmi = (MINMAXINFO *)lp;
        RECT rc = { 0, 0, S(BASE_W), S(BASE_H) };
        AdjustWindowRectEx(&rc, WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU, FALSE, 0);
        mmi->ptMinTrackSize.x = mmi->ptMaxTrackSize.x = rc.right - rc.left;
        mmi->ptMinTrackSize.y = mmi->ptMaxTrackSize.y = rc.bottom - rc.top;
        return 0;
    }
    case WM_COMMAND: {
        int id = LOWORD(wp);
        if (id == IDC_NEXT && HIWORD(wp) == BN_CLICKED) { on_next(); return 0; }
        if (id == IDC_BACK && HIWORD(wp) == BN_CLICKED) { if (g_page == 1) switch_page(0); return 0; }
        if (id == IDC_CANCEL && HIWORD(wp) == BN_CLICKED) { if (!g_installing) DestroyWindow(hwnd); return 0; }
        if (id == IDC_BROWSE && HIWORD(wp) == BN_CLICKED) { browse_folder(); return 0; }
        if (id == IDC_EDIT && HIWORD(wp) == EN_CHANGE) { update_dir_info(); return 0; }
        return 0;
    }
    case WM_APP_INSTALL_DONE: {
        DWORD code = (DWORD)wp;
        g_installing = 0;
        SendMessageW(hProg, PBM_SETMARQUEE, FALSE, 0);
        if (code == 0) {
            g_exit_code = 0;
            switch_page(3);
        } else {
            wchar_t msg[1024];
            _snwprintf(msg, 1024,
                       L"安装没有完成（错误码 %lu）。\r\n\r\n可以检查安装位置后重试，或查看日志：\r\n%ls",
                       (unsigned long)code, g_log);
            MessageBoxW(hwnd, msg, APP_TITLE, MB_ICONERROR | MB_OK);
            g_exit_code = 1;
            EnableWindow(GetDlgItem(hwnd, IDC_BACK), TRUE);
            EnableWindow(GetDlgItem(hwnd, IDC_NEXT), TRUE);
            switch_page(1);
        }
        return 0;
    }
    case WM_CLOSE:
        if (g_installing) return 0; /* do not interrupt a running install */
        DestroyWindow(hwnd);
        return 0;
    case WM_DESTROY:
        PostQuitMessage(g_exit_code);
        return 0;
    }
    return DefWindowProcW(hwnd, msg, wp, lp);
}

static void arg_value(int argc, wchar_t **argv, const wchar_t *key, wchar_t *out, int cch) {
    int i;
    for (i = 1; i + 1 < argc; i++) {
        if (_wcsicmp(argv[i], key) == 0) {
            wcsncpy(out, argv[i + 1], cch - 1);
            out[cch - 1] = 0;
            return;
        }
    }
}

int WINAPI wWinMain(HINSTANCE hInst, HINSTANCE prev, LPWSTR cmdline, int show) {
    WNDCLASSEXW wc;
    HWND hwnd;
    MSG msg;
    RECT rc;
    int argc = 0;
    wchar_t **argv;
    wchar_t dest[MAX_PATH * 2];
    HDC sdc;
    (void)prev; (void)cmdline; (void)show;

    argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (argv) {
        arg_value(argc, argv, L"--python", g_python, MAX_PATH * 2);
        arg_value(argc, argv, L"--runtime", g_runtime, MAX_PATH * 2);
        arg_value(argc, argv, L"--installer", g_installer, MAX_PATH * 2);
        arg_value(argc, argv, L"--app", g_app, MAX_PATH * 2);
        arg_value(argc, argv, L"--icon", g_icon, MAX_PATH * 2);
        arg_value(argc, argv, L"--version", g_version, 64);
        arg_value(argc, argv, L"--log", g_log, MAX_PATH * 2);
        arg_value(argc, argv, L"--default-dest", g_default_dest, MAX_PATH * 2);
        LocalFree(argv);
    }
    if (!g_log[0]) {
        wchar_t tmp[MAX_PATH];
        DWORD n = GetTempPathW(MAX_PATH, tmp);
        if (n) { _snwprintf(g_log, MAX_PATH * 2, L"%lsws-wizard.log", tmp); }
    }
    sdc = GetDC(NULL);
    g_dpi = GetDeviceCaps(sdc, LOGPIXELSX);
    ReleaseDC(NULL, sdc);
    if (g_dpi < 96) g_dpi = 96;

    CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    InitCommonControls();
    make_font(&fBrand, 11, FW_SEMIBOLD);
    make_font(&fTitle, 15, FW_BOLD);
    make_font(&fDesc, 10, FW_NORMAL);
    make_font(&fSmall, 9, FW_NORMAL);
    make_font(&fButton, 9, FW_NORMAL);
    brWhite = CreateSolidBrush(RGB(255, 255, 255));
    brFooter = CreateSolidBrush(RGB(244, 244, 247));

    memset(&wc, 0, sizeof(wc));
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = wnd_proc;
    wc.hInstance = hInst;
    wc.hCursor = LoadCursorW(NULL, IDC_ARROW);
    wc.hbrBackground = brWhite;
    wc.lpszClassName = L"WebpageStudioSetupWizard";
    RegisterClassExW(&wc);

    rc.left = 0; rc.top = 0; rc.right = S(BASE_W); rc.bottom = S(BASE_H);
    AdjustWindowRectEx(&rc, WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU, FALSE, 0);
    hwnd = CreateWindowExW(0, L"WebpageStudioSetupWizard",
                           g_version[0] ? L"Webpage Studio 安装向导" : L"Webpage Studio 安装向导",
                           WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_VISIBLE,
                           (GetSystemMetrics(SM_CXSCREEN) - (rc.right - rc.left)) / 2,
                           (GetSystemMetrics(SM_CYSCREEN) - (rc.bottom - rc.top)) / 2,
                           rc.right - rc.left, rc.bottom - rc.top, NULL, NULL, hInst, NULL);
    if (!hwnd) return 1;
    g_hwnd = hwnd;
    if (g_default_dest[0]) wcsncpy(dest, g_default_dest, MAX_PATH * 2 - 1), dest[MAX_PATH * 2 - 1] = 0;
    else default_dest(dest, MAX_PATH * 2);
    SetWindowTextW(hEdit, dest);
    g_page = 0; /* WM_CREATE already switched to page 0; keep edit value for page 1 */
    ShowWindow(hwnd, SW_SHOWNORMAL);
    UpdateWindow(hwnd);

    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        if (IsDialogMessageW(hwnd, &msg)) continue;
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    CoUninitialize();
    return (int)msg.wParam;
}
