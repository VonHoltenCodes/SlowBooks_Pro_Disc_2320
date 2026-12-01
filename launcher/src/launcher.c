/*
 * SlowBooks Pro 2.32.0 Install Disc launcher.
 *
 * A small Win32 window that sits at the root of the disc and offers:
 *   Install SlowBooks Pro  runs Windows\SlowBooksPro-Setup-x64.exe off the disc
 *   Portable version       shows Windows\SlowBooksPro-windows-x64.zip in Explorer
 *   Read the guides        opens Guides\index.html in the default browser
 *   Browse the disc        opens the disc in Explorer
 *   Close
 *
 * Everything is found relative to this program's own location. It writes
 * nothing, reads only its own resources and checks that files exist, and
 * makes no network calls. Built 32-bit so it starts on any Windows from 7 on.
 *
 * Build with LAUNCHER_TEST defined for a test build: each action then reports
 * its resolved target with OutputDebugString instead of opening it.
 */
#define COBJMACROS
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif

#include <windows.h>
#include <shellapi.h>
#include <shlobj.h>
#include <wincodec.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

#include "resource.h"

/* ---- layout, in logical pixels (96 dpi); keep in step with art/window.html ---- */
#define CLIENT_W 760
#define CLIENT_H 460

enum { ID_INSTALL = 101, ID_PORTABLE, ID_GUIDES, ID_BROWSE, ID_CLOSE, ID_NOTE };
#define NBUTTONS 5

typedef struct {
    int id;
    const wchar_t *text;     /* the accessible name, with its Alt mnemonic */
    int x, y, w, h;
    BOOL primary;
} ButtonSpec;

static const ButtonSpec BUTTONS[NBUTTONS] = {
    { ID_INSTALL,  L"&Install SlowBooks Pro", 466,  80, 244, 54, TRUE  },
    { ID_PORTABLE, L"&Portable version",      466, 142, 244, 48, FALSE },
    { ID_GUIDES,   L"&Read the guides",       466, 198, 244, 48, FALSE },
    { ID_BROWSE,   L"&Browse the disc",       466, 254, 244, 48, FALSE },
    { ID_CLOSE,    L"&Close",                 466, 340, 244, 46, FALSE },
};
#define NOTE_X 40
#define NOTE_Y 312
#define NOTE_W 384
#define NOTE_H 104

/* ---- what is on the disc, relative to this program ---- */
#define REL_SETUP    L"Windows\\SlowBooksPro-Setup-x64.exe"
#define REL_PORTABLE L"Windows\\SlowBooksPro-windows-x64.zip"
#define REL_WINDIR   L"Windows\\"
#define REL_GUIDES   L"Guides\\index.html"

#define TITLE L"SlowBooks Pro 2.32.0 Install Disc"
#define NOTE_PORTABLE L"Copy the zip to your computer and extract it. It runs without installing."
#define NOTE_32BIT L"SlowBooks Pro needs 64-bit Windows that runs x64 programs. This computer " \
                   L"cannot run them, so SlowBooks Pro cannot be installed or run on it."

/* ---- brand colors ---- */
#define C_BLACK   RGB(0x00, 0x00, 0x00)
#define C_CREAM   RGB(0xf6, 0xf1, 0xe4)
#define C_GREEN   RGB(0x25, 0x73, 0x21)
#define C_GREEN_D RGB(0x1a, 0x52, 0x17)
#define C_GREEN_G RGB(0x6c, 0xc4, 0x6a)
#define C_GOLD_L  RGB(0xe6, 0xb8, 0x5c)
#define C_BLUE    RGB(0x5b, 0x9b, 0xd5)
#define C_NAVY_BG RGB(0x07, 0x12, 0x24)
#define C_NAVY_HI RGB(0x10, 0x26, 0x46)
#define C_NAVY_DN RGB(0x04, 0x0b, 0x18)
#define C_DIS_BG  RGB(0x12, 0x12, 0x12)
#define C_DIS_LN  RGB(0x4a, 0x4a, 0x4a)
#define C_DIS_TX  RGB(0x9a, 0x9a, 0x9a)

/* ---- WIC ids, spelled out so the build needs no extra import library ---- */
static const GUID MY_CLSID_WICImagingFactory1 =
    { 0xcacaf262, 0x9370, 0x4615, { 0xa1, 0x3b, 0x9f, 0x55, 0x39, 0xda, 0x4c, 0x0a } };
static const GUID MY_IID_IWICImagingFactory =
    { 0xec5ec8a9, 0xc395, 0x4314, { 0x9c, 0x77, 0x54, 0xd7, 0xa9, 0x35, 0xff, 0x70 } };
static const GUID MY_GUID_WICPixelFormat32bppBGR =
    { 0x6fddc324, 0x4e03, 0x4bfe, { 0xb1, 0x85, 0x3d, 0x77, 0x76, 0x8d, 0xc9, 0x0e } };

/* ---- state ---- */
static HINSTANCE g_inst;
static HWND g_wnd, g_note, g_btn[NBUTTONS], g_hot;
static WNDPROC g_btnProc;
static wchar_t *g_root;            /* folder holding this .exe, ends with a backslash */
static UINT g_dpi = 96;
static BOOL g_hc;                  /* high contrast is on */
static BOOL g_is64;                /* Windows is 64-bit */
static HWND g_lastFocus;           /* the button to give focus back to on activation */
static HBITMAP g_artSrc;           /* the art at 1x or 2x, as decoded */
static int g_artSrcScale;          /* 1 or 2 */
static HBITMAP g_art;              /* the art scaled to the client area */
static HFONT g_fontBtn, g_fontBtnBold, g_fontNote, g_fontHcTitle, g_fontHcSub;

static int S(int v) { return MulDiv(v, (int)g_dpi, 96); }

#ifdef LAUNCHER_TEST
static void trace(const wchar_t *what, const wchar_t *path)
{
    size_t n = wcslen(what) + wcslen(path) + 32;
    wchar_t *s = malloc(n * sizeof(wchar_t));
    if (!s) return;
    wcscpy(s, L"LAUNCHER ");
    wcscat(s, what);
    wcscat(s, L" [");
    wcscat(s, path);
    wcscat(s, L"]\n");
    OutputDebugStringW(s);
    /* Also to standard output, as UTF-8, for test runs under wine. */
    HANDLE out = GetStdHandle(STD_OUTPUT_HANDLE);
    if (out && out != INVALID_HANDLE_VALUE) {
        int len = WideCharToMultiByte(CP_UTF8, 0, s, -1, NULL, 0, NULL, NULL);
        char *u = len > 0 ? malloc((size_t)len) : NULL;
        if (u) {
            DWORD done;
            WideCharToMultiByte(CP_UTF8, 0, s, -1, u, len, NULL, NULL);
            WriteFile(out, u, (DWORD)(len - 1), &done, NULL);
            free(u);
        }
    }
    free(s);
}
#endif

/* ---------------------------------------------------------------- paths */

static wchar_t *module_dir(void)
{
    DWORD cap = MAX_PATH;
    for (;;) {
        wchar_t *buf = malloc(cap * sizeof(wchar_t));
        if (!buf) return NULL;
        DWORD n = GetModuleFileNameW(NULL, buf, cap);
        if (n == 0) { free(buf); return NULL; }
        if (n < cap - 1) {
            wchar_t *slash = wcsrchr(buf, L'\\');
            if (slash) slash[1] = 0;
            return buf;
        }
        free(buf);
        if (cap >= 32768) return NULL;
        cap *= 2;
    }
}

static wchar_t *on_disc(const wchar_t *rel)
{
    size_t n = wcslen(g_root) + wcslen(rel) + 1;
    wchar_t *p = malloc(n * sizeof(wchar_t));
    if (!p) return NULL;
    wcscpy(p, g_root);
    wcscat(p, rel);
    return p;
}

/* Full path to rel if it is there as a file; otherwise a plain message and NULL. */
static wchar_t *need_file(const wchar_t *rel)
{
    wchar_t *p = on_disc(rel);
    if (!p) return NULL;
    DWORD a = GetFileAttributesW(p);
    if (a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY)) return p;
    free(p);

    static const wchar_t head[] = L"This disc looks incomplete: ";
    static const wchar_t tail[] = L" is missing.";
    size_t n = wcslen(head) + wcslen(rel) + wcslen(tail) + 1;
    wchar_t *msg = malloc(n * sizeof(wchar_t));
    if (msg) {
        wcscpy(msg, head);
        wcscat(msg, rel);
        wcscat(msg, tail);
#ifdef LAUNCHER_TEST
        trace(L"missing", rel);
#endif
        MessageBoxW(g_wnd, msg, L"SlowBooks Pro", MB_OK | MB_ICONWARNING);
        free(msg);
    }
    return NULL;
}

/* ------------------------------------------------------------ platform */

#ifdef LAUNCHER_TEST
/* Test build only: --high-contrast and --32bit pretend the system has them. */
static BOOL g_testHc, g_test32;
#endif

/* TRUE when this Windows can run the x64 installer and app: x64 Windows, or
   Windows on ARM that emulates x64 (Windows 11; Windows 10 on ARM cannot). */
static BOOL windows_is_64bit(void)
{
#ifdef LAUNCHER_TEST
    if (g_test32) return FALSE;
#endif
    HMODULE k32 = GetModuleHandleW(L"kernel32.dll");

    /* Windows 10 1511 and later: ask for the real machine type. */
    typedef BOOL (WINAPI *IsWow64Process2_t)(HANDLE, USHORT *, USHORT *);
    IsWow64Process2_t fn2 = (IsWow64Process2_t)(void *)GetProcAddress(k32, "IsWow64Process2");
    USHORT proc = 0, native = 0;
    if (fn2 && fn2(GetCurrentProcess(), &proc, &native)) {
        if (native == 0x8664) return TRUE;              /* IMAGE_FILE_MACHINE_AMD64 */
        if (native == 0xAA64) {                         /* IMAGE_FILE_MACHINE_ARM64 */
            /* GetMachineTypeAttributes exists only on Windows 11, which is also
               the first Windows on ARM to run x64 programs. */
            typedef HRESULT (WINAPI *GetMachineTypeAttributes_t)(USHORT, int *);
            GetMachineTypeAttributes_t gm = (GetMachineTypeAttributes_t)(void *)GetProcAddress(
                k32, "GetMachineTypeAttributes");
            int attrs = 0;
            if (!gm || FAILED(gm(0x8664, &attrs))) return FALSE;
            return (attrs & 1) != 0;                    /* UserEnabled */
        }
        return FALSE;                                   /* 32-bit x86 Windows */
    }

    /* Older Windows: a 32-bit program runs under WOW64 only on x64 Windows. */
    typedef BOOL (WINAPI *IsWow64Process_t)(HANDLE, PBOOL);
    IsWow64Process_t fn = (IsWow64Process_t)(void *)GetProcAddress(k32, "IsWow64Process");
    BOOL wow = FALSE;
    if (!fn || !fn(GetCurrentProcess(), &wow)) return FALSE;
    return wow;
}

static BOOL high_contrast_on(void)
{
#ifdef LAUNCHER_TEST
    if (g_testHc) return TRUE;
#endif
    HIGHCONTRASTW hc;
    memset(&hc, 0, sizeof hc);
    hc.cbSize = sizeof hc;
    if (!SystemParametersInfoW(SPI_GETHIGHCONTRAST, sizeof hc, &hc, 0)) return FALSE;
    return (hc.dwFlags & HCF_HIGHCONTRASTON) != 0;
}

/* DPI of the window's monitor: Windows 10 first, then 8.1, then the system DPI. */
static UINT window_dpi(HWND w)
{
    typedef UINT (WINAPI *GetDpiForWindow_t)(HWND);
    typedef HRESULT (WINAPI *GetDpiForMonitor_t)(HMONITOR, int, UINT *, UINT *);
    GetDpiForWindow_t gdfw = (GetDpiForWindow_t)(void *)GetProcAddress(
        GetModuleHandleW(L"user32.dll"), "GetDpiForWindow");
    if (gdfw) {
        UINT d = gdfw(w);
        if (d) return d;
    }
    HMODULE shcore = LoadLibraryExW(L"shcore.dll", NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!shcore) shcore = LoadLibraryW(L"shcore.dll");
    if (shcore) {
        GetDpiForMonitor_t gdfm = (GetDpiForMonitor_t)(void *)GetProcAddress(shcore, "GetDpiForMonitor");
        UINT x = 0, y = 0;
        if (gdfm && SUCCEEDED(gdfm(MonitorFromWindow(w, MONITOR_DEFAULTTONEAREST), 0, &x, &y)) && x) {
            FreeLibrary(shcore);
            return x;
        }
        FreeLibrary(shcore);
    }
    HDC dc = GetDC(NULL);
    int d = GetDeviceCaps(dc, LOGPIXELSX);
    ReleaseDC(NULL, dc);
    return d > 0 ? (UINT)d : 96;
}

static void window_rect_for_client(RECT *r, DWORD style, DWORD exstyle)
{
    typedef BOOL (WINAPI *AdjustForDpi_t)(LPRECT, DWORD, BOOL, DWORD, UINT);
    AdjustForDpi_t fn = (AdjustForDpi_t)(void *)GetProcAddress(
        GetModuleHandleW(L"user32.dll"), "AdjustWindowRectExForDpi");
    if (fn) fn(r, style, FALSE, exstyle, g_dpi);
    else AdjustWindowRectEx(r, style, FALSE, exstyle);
}

static void dark_title_bar(HWND w, BOOL on)
{
    typedef HRESULT (WINAPI *DwmSet_t)(HWND, DWORD, LPCVOID, DWORD);
    HMODULE dwm = LoadLibraryExW(L"dwmapi.dll", NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!dwm) dwm = LoadLibraryW(L"dwmapi.dll");
    if (!dwm) return;
    DwmSet_t fn = (DwmSet_t)(void *)GetProcAddress(dwm, "DwmSetWindowAttribute");
    if (fn) {
        BOOL v = on;
        if (FAILED(fn(w, 20 /* DWMWA_USE_IMMERSIVE_DARK_MODE */, &v, sizeof v)))
            fn(w, 19, &v, sizeof v);   /* the same switch on Windows 10 before 20H1 */
    }
    FreeLibrary(dwm);
}

/* ----------------------------------------------------------------- art */

static HBITMAP load_png_resource(int id)
{
    HRSRC rs = FindResourceW(g_inst, MAKEINTRESOURCEW(id), (LPCWSTR)RT_RCDATA);
    if (!rs) return NULL;
    HGLOBAL rh = LoadResource(g_inst, rs);
    BYTE *data = rh ? (BYTE *)LockResource(rh) : NULL;
    DWORD size = SizeofResource(g_inst, rs);
    if (!data || !size) return NULL;

    HBITMAP out = NULL;
    IWICImagingFactory *fac = NULL;
    IWICStream *stream = NULL;
    IWICBitmapDecoder *dec = NULL;
    IWICBitmapFrameDecode *frame = NULL;
    IWICFormatConverter *conv = NULL;

    if (FAILED(CoCreateInstance(&MY_CLSID_WICImagingFactory1, NULL, CLSCTX_INPROC_SERVER,
                                &MY_IID_IWICImagingFactory, (void **)&fac)))
        goto done;
    if (FAILED(IWICImagingFactory_CreateStream(fac, &stream))) goto done;
    if (FAILED(IWICStream_InitializeFromMemory(stream, data, size))) goto done;
    if (FAILED(IWICImagingFactory_CreateDecoderFromStream(fac, (IStream *)stream, NULL,
                                                          WICDecodeMetadataCacheOnDemand, &dec)))
        goto done;
    if (FAILED(IWICBitmapDecoder_GetFrame(dec, 0, &frame))) goto done;
    if (FAILED(IWICImagingFactory_CreateFormatConverter(fac, &conv))) goto done;
    if (FAILED(IWICFormatConverter_Initialize(conv, (IWICBitmapSource *)frame,
                                              &MY_GUID_WICPixelFormat32bppBGR,
                                              WICBitmapDitherTypeNone, NULL, 0.0,
                                              WICBitmapPaletteTypeCustom)))
        goto done;

    UINT w = 0, h = 0;
    if (FAILED(IWICFormatConverter_GetSize(conv, &w, &h)) || !w || !h) goto done;

    BITMAPINFO bi;
    memset(&bi, 0, sizeof bi);
    bi.bmiHeader.biSize = sizeof bi.bmiHeader;
    bi.bmiHeader.biWidth = (LONG)w;
    bi.bmiHeader.biHeight = -(LONG)h;
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    bi.bmiHeader.biCompression = BI_RGB;
    void *bits = NULL;
    HBITMAP bmp = CreateDIBSection(NULL, &bi, DIB_RGB_COLORS, &bits, NULL, 0);
    if (!bmp) goto done;
    if (FAILED(IWICFormatConverter_CopyPixels(conv, NULL, w * 4, w * 4 * h, (BYTE *)bits))) {
        DeleteObject(bmp);
        goto done;
    }
    out = bmp;

done:
    if (conv) IWICFormatConverter_Release(conv);
    if (frame) IWICBitmapFrameDecode_Release(frame);
    if (dec) IWICBitmapDecoder_Release(dec);
    if (stream) IWICStream_Release(stream);
    if (fac) IWICImagingFactory_Release(fac);
    return out;
}

/* Pick the 1x or 2x art for the DPI and scale it once to the client size. */
static void prepare_art(void)
{
    int want = g_dpi > 96 ? 2 : 1;
    if (!g_artSrc || g_artSrcScale != want) {
        if (g_artSrc) DeleteObject(g_artSrc);
        g_artSrc = load_png_resource(want == 2 ? IDR_ART2X : IDR_ART1X);
        g_artSrcScale = g_artSrc ? want : 0;
    }
    if (g_art) { DeleteObject(g_art); g_art = NULL; }
    if (!g_artSrc) return;

    BITMAP sb;
    GetObjectW(g_artSrc, sizeof sb, &sb);
    int cw = S(CLIENT_W), ch = S(CLIENT_H);
    HDC screen = GetDC(NULL);
    HDC src = CreateCompatibleDC(screen), dst = CreateCompatibleDC(screen);
    g_art = CreateCompatibleBitmap(screen, cw, ch);
    if (g_art) {
        HGDIOBJ os = SelectObject(src, g_artSrc), od = SelectObject(dst, g_art);
        if (sb.bmWidth == cw && sb.bmHeight == ch) {
            BitBlt(dst, 0, 0, cw, ch, src, 0, 0, SRCCOPY);
        } else {
            SetStretchBltMode(dst, HALFTONE);
            SetBrushOrgEx(dst, 0, 0, NULL);
            StretchBlt(dst, 0, 0, cw, ch, src, 0, 0, sb.bmWidth, sb.bmHeight, SRCCOPY);
        }
        SelectObject(src, os);
        SelectObject(dst, od);
    }
    DeleteDC(src);
    DeleteDC(dst);
    ReleaseDC(NULL, screen);
}

/* Paint the piece of art that lies under child window `child` into its dc. */
static void paint_art_under(HWND child, HDC dc, const RECT *rc)
{
    if (g_hc || !g_art) {
        FillRect(dc, rc, g_hc ? GetSysColorBrush(COLOR_WINDOW) : (HBRUSH)GetStockObject(BLACK_BRUSH));
        return;
    }
    POINT p = { 0, 0 };
    MapWindowPoints(child, g_wnd, &p, 1);
    HDC mem = CreateCompatibleDC(dc);
    HGDIOBJ old = SelectObject(mem, g_art);
    BitBlt(dc, rc->left, rc->top, rc->right - rc->left, rc->bottom - rc->top,
           mem, p.x + rc->left, p.y + rc->top, SRCCOPY);
    SelectObject(mem, old);
    DeleteDC(mem);
}

/* --------------------------------------------------------------- fonts */

static HFONT make_font(int px, int weight)
{
    return CreateFontW(-S(px), 0, 0, 0, weight, FALSE, FALSE, FALSE, DEFAULT_CHARSET,
                       OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY,
                       DEFAULT_PITCH | FF_SWISS, L"Segoe UI");
}

static void make_fonts(void)
{
    HFONT old[] = { g_fontBtn, g_fontBtnBold, g_fontNote, g_fontHcTitle, g_fontHcSub };
    g_fontBtn = make_font(17, FW_SEMIBOLD);
    g_fontBtnBold = make_font(18, FW_BOLD);
    g_fontNote = make_font(16, FW_NORMAL);
    g_fontHcTitle = make_font(34, FW_BOLD);
    g_fontHcSub = make_font(20, FW_NORMAL);
    for (size_t i = 0; i < sizeof old / sizeof old[0]; i++)
        if (old[i]) DeleteObject(old[i]);
    if (g_note) SendMessageW(g_note, WM_SETFONT, (WPARAM)g_fontNote, FALSE);
}

/* -------------------------------------------------------------- layout */

static void layout(void)
{
    for (int i = 0; i < NBUTTONS; i++)
        MoveWindow(g_btn[i], S(BUTTONS[i].x), S(BUTTONS[i].y), S(BUTTONS[i].w), S(BUTTONS[i].h), FALSE);
    MoveWindow(g_note, S(NOTE_X), S(NOTE_Y), S(NOTE_W), S(NOTE_H), FALSE);
    InvalidateRect(g_wnd, NULL, TRUE);
    RedrawWindow(g_wnd, NULL, NULL, RDW_INVALIDATE | RDW_ERASE | RDW_ALLCHILDREN);
}

static void size_window(const RECT *suggested)
{
    RECT r = { 0, 0, S(CLIENT_W), S(CLIENT_H) };
    DWORD style = (DWORD)GetWindowLongPtrW(g_wnd, GWL_STYLE);
    DWORD ex = (DWORD)GetWindowLongPtrW(g_wnd, GWL_EXSTYLE);
    window_rect_for_client(&r, style, ex);
    int w = r.right - r.left, h = r.bottom - r.top, x, y;
    if (suggested) {
        x = suggested->left;
        y = suggested->top;
    } else {
        MONITORINFO mi;
        mi.cbSize = sizeof mi;
        GetMonitorInfoW(MonitorFromWindow(g_wnd, MONITOR_DEFAULTTOPRIMARY), &mi);
        x = mi.rcWork.left + ((mi.rcWork.right - mi.rcWork.left) - w) / 2;
        y = mi.rcWork.top + ((mi.rcWork.bottom - mi.rcWork.top) - h) / 2;
        if (x < mi.rcWork.left) x = mi.rcWork.left;
        if (y < mi.rcWork.top) y = mi.rcWork.top;
    }
    SetWindowPos(g_wnd, NULL, x, y, w, h, SWP_NOZORDER | SWP_NOACTIVATE);
}

static int button_index(HWND h)
{
    for (int i = 0; i < NBUTTONS; i++)
        if (g_btn[i] == h) return i;
    return -1;
}

static HWND button_by_id(int id)
{
    for (int i = 0; i < NBUTTONS; i++)
        if (BUTTONS[i].id == id) return g_btn[i];
    return NULL;
}

/* ------------------------------------------------------------- drawing */

static void round_box(HDC dc, const RECT *r, int radius, COLORREF fill, COLORREF line, int width)
{
    HBRUSH b = CreateSolidBrush(fill);
    HPEN p = CreatePen(PS_INSIDEFRAME, width, line);
    HGDIOBJ ob = SelectObject(dc, b), op = SelectObject(dc, p);
    RoundRect(dc, r->left, r->top, r->right, r->bottom, radius, radius);
    SelectObject(dc, ob);
    SelectObject(dc, op);
    DeleteObject(b);
    DeleteObject(p);
}

static void ring(HDC dc, const RECT *r, int radius, COLORREF line, int width)
{
    HPEN p = CreatePen(PS_INSIDEFRAME, width, line);
    HGDIOBJ ob = SelectObject(dc, GetStockObject(NULL_BRUSH)), op = SelectObject(dc, p);
    RoundRect(dc, r->left, r->top, r->right, r->bottom, radius, radius);
    SelectObject(dc, ob);
    SelectObject(dc, op);
    DeleteObject(p);
}

static void draw_button(const DRAWITEMSTRUCT *d)
{
    int i = button_index(d->hwndItem);
    if (i < 0) return;
    const ButtonSpec *spec = &BUTTONS[i];
    BOOL pressed = (d->itemState & ODS_SELECTED) != 0;
    BOOL focused = (d->itemState & ODS_FOCUS) != 0;
    BOOL disabled = (d->itemState & ODS_DISABLED) != 0;
    BOOL hot = (g_hot == d->hwndItem) && !disabled;
    UINT dt = DT_CENTER | DT_VCENTER | DT_SINGLELINE;
    if (d->itemState & ODS_NOACCEL) dt |= DT_HIDEPREFIX;

    wchar_t text[64];
    GetWindowTextW(d->hwndItem, text, 64);

    /* Draw off-screen, then copy, so the art never flickers through. */
    RECT rc = d->rcItem;
    int w = rc.right - rc.left, h = rc.bottom - rc.top;
    HDC dc = CreateCompatibleDC(d->hDC);
    HBITMAP bmp = CreateCompatibleBitmap(d->hDC, w, h);
    HGDIOBJ obmp = SelectObject(dc, bmp);
    RECT all = { 0, 0, w, h };
    SetBkMode(dc, TRANSPARENT);

    if (g_hc) {
        /* High contrast: a plain system push button in system colors. */
        FillRect(dc, &all, GetSysColorBrush(COLOR_BTNFACE));
        DrawFrameControl(dc, &all, DFC_BUTTON,
                         DFCS_BUTTONPUSH | (pressed ? DFCS_PUSHED : 0) | (disabled ? DFCS_INACTIVE : 0));
        HGDIOBJ of = SelectObject(dc, spec->primary ? g_fontBtnBold : g_fontBtn);
        SetTextColor(dc, GetSysColor(disabled ? COLOR_GRAYTEXT : COLOR_BTNTEXT));
        RECT t = all;
        if (pressed) OffsetRect(&t, 1, 1);
        DrawTextW(dc, text, -1, &t, dt);
        SelectObject(dc, of);
        if (focused) {
            RECT f = all;
            InflateRect(&f, -S(4), -S(4));
            HBRUSH hb = GetSysColorBrush(COLOR_BTNTEXT);
            FrameRect(dc, &f, hb);
            InflateRect(&f, -1, -1);
            FrameRect(dc, &f, hb);
        }
    } else {
        paint_art_under(d->hwndItem, dc, &all);
        RECT b = all;
        InflateRect(&b, -S(4), -S(4));
        int rad = S(14);
        COLORREF fill, line, tx;
        if (disabled) {
            fill = C_DIS_BG; line = C_DIS_LN; tx = C_DIS_TX;
        } else if (spec->primary) {
            fill = pressed ? C_GREEN_D : C_GREEN; line = C_GREEN_G; tx = C_CREAM;
        } else {
            fill = pressed ? C_NAVY_DN : (hot ? C_NAVY_HI : C_NAVY_BG); line = C_BLUE; tx = C_CREAM;
        }
        if (spec->primary && hot && !pressed) fill = RGB(0x2d, 0x86, 0x28);
        round_box(dc, &b, rad, fill, line, S(2) > 1 ? S(2) : 2);
        HGDIOBJ of = SelectObject(dc, spec->primary ? g_fontBtnBold : g_fontBtn);
        SetTextColor(dc, tx);
        RECT t = b;
        if (pressed) OffsetRect(&t, 0, 1);
        DrawTextW(dc, text, -1, &t, dt);
        SelectObject(dc, of);
        if (focused) {
            /* A gold ring outside the button: visible on every fill. */
            RECT f = all;
            ring(dc, &f, rad + S(6), C_GOLD_L, S(3) > 2 ? S(3) : 3);
        }
    }

    BitBlt(d->hDC, rc.left, rc.top, w, h, dc, 0, 0, SRCCOPY);
    SelectObject(dc, obmp);
    DeleteObject(bmp);
    DeleteDC(dc);
}

static void draw_note(const DRAWITEMSTRUCT *d)
{
    RECT rc = d->rcItem;
    int w = rc.right - rc.left, h = rc.bottom - rc.top;
    HDC dc = CreateCompatibleDC(d->hDC);
    HBITMAP bmp = CreateCompatibleBitmap(d->hDC, w, h);
    HGDIOBJ obmp = SelectObject(dc, bmp);
    RECT all = { 0, 0, w, h };
    paint_art_under(d->hwndItem, dc, &all);

    int n = GetWindowTextLengthW(d->hwndItem);
    if (n > 0) {
        wchar_t *text = malloc((size_t)(n + 1) * sizeof(wchar_t));
        if (text) {
            GetWindowTextW(d->hwndItem, text, n + 1);
            SetBkMode(dc, TRANSPARENT);
            SetTextColor(dc, g_hc ? GetSysColor(COLOR_WINDOWTEXT) : C_CREAM);
            HGDIOBJ of = SelectObject(dc, g_fontNote);
            RECT t = all;
            DrawTextW(dc, text, -1, &t, DT_LEFT | DT_TOP | DT_WORDBREAK | DT_NOPREFIX);
            SelectObject(dc, of);
            free(text);
        }
    }
    BitBlt(d->hDC, rc.left, rc.top, w, h, dc, 0, 0, SRCCOPY);
    SelectObject(dc, obmp);
    DeleteObject(bmp);
    DeleteDC(dc);
}

static void paint_window(HDC dc)
{
    RECT rc;
    GetClientRect(g_wnd, &rc);
    if (!g_hc && g_art) {
        HDC mem = CreateCompatibleDC(dc);
        HGDIOBJ old = SelectObject(mem, g_art);
        BitBlt(dc, 0, 0, rc.right, rc.bottom, mem, 0, 0, SRCCOPY);
        SelectObject(mem, old);
        DeleteDC(mem);
        return;
    }
    /* High contrast, or the art could not be read: the same words in plain text. */
    FillRect(dc, &rc, g_hc ? GetSysColorBrush(COLOR_WINDOW) : (HBRUSH)GetStockObject(BLACK_BRUSH));
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, g_hc ? GetSysColor(COLOR_WINDOWTEXT) : C_CREAM);
    RECT t = { S(40), S(40), S(430), S(100) };
    HGDIOBJ of = SelectObject(dc, g_fontHcTitle);
    DrawTextW(dc, L"SlowBooks Pro", -1, &t, DT_LEFT | DT_TOP | DT_SINGLELINE | DT_NOPREFIX);
    SelectObject(dc, g_fontHcSub);
    RECT a = { S(40), S(104), S(430), S(140) };
    DrawTextW(dc, L"The Midnight Special", -1, &a, DT_LEFT | DT_TOP | DT_SINGLELINE | DT_NOPREFIX);
    RECT b = { S(40), S(144), S(430), S(180) };
    DrawTextW(dc, L"Version 2.32.0 \x00B7 Install Disc", -1, &b, DT_LEFT | DT_TOP | DT_SINGLELINE | DT_NOPREFIX);
    SelectObject(dc, of);
}

/* ------------------------------------------------------------- actions */

static void set_note(const wchar_t *text)
{
    SetWindowTextW(g_note, text);
    InvalidateRect(g_note, NULL, FALSE);
}

static void failed_to_open(const wchar_t *what, INT_PTR code)
{
    if (code == SE_ERR_ACCESSDENIED || code == ERROR_CANCELLED) return;  /* the user said no */
    if (code == SE_ERR_NOASSOC) {
        MessageBoxW(g_wnd, L"There is no program set up to open this. The files are in the folders on this disc.",
                    L"SlowBooks Pro", MB_OK | MB_ICONINFORMATION);
        return;
    }
    MessageBoxW(g_wnd, what, L"SlowBooks Pro", MB_OK | MB_ICONWARNING);
}

static INT_PTR shell_open(const wchar_t *what, const wchar_t *path, const wchar_t *dir)
{
#ifdef LAUNCHER_TEST
    trace(what, path);
    (void)dir;
    return 33;
#else
    (void)what;
    return (INT_PTR)ShellExecuteW(g_wnd, L"open", path, NULL, dir, SW_SHOWNORMAL);
#endif
}

static void act_install(void)
{
    wchar_t *setup = need_file(REL_SETUP);
    if (!setup) return;
    wchar_t *dir = on_disc(REL_WINDIR);
    INT_PTR r = shell_open(L"install", setup, dir);
    free(dir);
    free(setup);
    if (r > 32) DestroyWindow(g_wnd);
    else failed_to_open(L"The installer could not be started.", r);
}

static void act_portable(void)
{
    wchar_t *zip = need_file(REL_PORTABLE);
    if (!zip) return;
    set_note(NOTE_PORTABLE);
#ifdef LAUNCHER_TEST
    trace(L"portable", zip);
#else
    BOOL shown = FALSE;
    PIDLIST_ABSOLUTE pidl = ILCreateFromPathW(zip);
    if (pidl) {
        shown = SUCCEEDED(SHOpenFolderAndSelectItems(pidl, 0, NULL, 0));
        ILFree(pidl);
    }
    if (!shown) {
        wchar_t *dir = on_disc(REL_WINDIR);
        if (dir) {
            INT_PTR r = shell_open(L"portable", dir, NULL);
            if (r <= 32) failed_to_open(L"The Windows folder on this disc could not be opened.", r);
            free(dir);
        }
    }
#endif
    free(zip);
}

static void act_guides(void)
{
    wchar_t *page = need_file(REL_GUIDES);
    if (!page) return;
    INT_PTR r = shell_open(L"guides", page, NULL);
    if (r <= 32) failed_to_open(L"The guides could not be opened. They are in the Guides folder on this disc.", r);
    free(page);
}

static void act_browse(void)
{
    INT_PTR r = shell_open(L"browse", g_root, NULL);
    if (r <= 32) failed_to_open(L"The disc could not be opened in File Explorer.", r);
}

/* ------------------------------------------------------- window procs */

static LRESULT CALLBACK button_proc(HWND h, UINT m, WPARAM wp, LPARAM lp)
{
    switch (m) {
    case WM_MOUSEMOVE:
        if (g_hot != h) {
            HWND old = g_hot;
            g_hot = h;
            if (old) InvalidateRect(old, NULL, FALSE);
            InvalidateRect(h, NULL, FALSE);
            TRACKMOUSEEVENT t = { sizeof t, TME_LEAVE, h, 0 };
            TrackMouseEvent(&t);
        }
        break;
    case WM_MOUSELEAVE:
        if (g_hot == h) {
            g_hot = NULL;
            InvalidateRect(h, NULL, FALSE);
        }
        break;
    case WM_ERASEBKGND:
        return 1;
    }
    return CallWindowProcW(g_btnProc, h, m, wp, lp);
}

static void apply_contrast_mode(void)
{
    g_hc = high_contrast_on();
    dark_title_bar(g_wnd, !g_hc);
    RedrawWindow(g_wnd, NULL, NULL, RDW_INVALIDATE | RDW_ERASE | RDW_ALLCHILDREN | RDW_FRAME);
}

static LRESULT CALLBACK main_proc(HWND h, UINT m, WPARAM wp, LPARAM lp)
{
    switch (m) {
    case WM_COMMAND:
        /* Owner-draw buttons also send BN_DOUBLECLICKED; act once per click. */
        if (lp && HIWORD(wp) != BN_CLICKED) break;
        switch (LOWORD(wp)) {
        case ID_INSTALL:  act_install();  return 0;
        case ID_PORTABLE: act_portable(); return 0;
        case ID_GUIDES:   act_guides();   return 0;
        case ID_BROWSE:   act_browse();   return 0;
        case ID_CLOSE:
        case IDCANCEL:    DestroyWindow(h); return 0;
        }
        break;
    case WM_DRAWITEM: {
        const DRAWITEMSTRUCT *d = (const DRAWITEMSTRUCT *)lp;
        if (d->CtlID == ID_NOTE) draw_note(d);
        else draw_button(d);
        return TRUE;
    }
    case WM_ACTIVATE:
        /* A plain window does not keep its focused child across activation the
           way a dialog does: remember it on the way out, restore it on return. */
        if (LOWORD(wp) == WA_INACTIVE) {
            HWND f = GetFocus();
            if (button_index(f) >= 0) g_lastFocus = f;
        } else {
            HWND f = (g_lastFocus && IsWindowEnabled(g_lastFocus))
                         ? g_lastFocus : button_by_id(g_is64 ? ID_INSTALL : ID_GUIDES);
            if (f) {
                SetFocus(f);
                return 0;
            }
        }
        break;
    case WM_ERASEBKGND:
        return 1;
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        paint_window(dc);
        EndPaint(h, &ps);
        return 0;
    }
    case WM_DPICHANGED: {
        g_dpi = HIWORD(wp) ? HIWORD(wp) : 96;
        make_fonts();
        prepare_art();
        size_window((const RECT *)lp);
        layout();
        return 0;
    }
    case WM_SETTINGCHANGE:
    case WM_SYSCOLORCHANGE:
    case WM_THEMECHANGED:
        apply_contrast_mode();
        break;
    case WM_CLOSE:
        DestroyWindow(h);
        return 0;
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(h, m, wp, lp);
}

/* Keyboard: Tab and Shift+Tab move between buttons (IsDialogMessage), Enter
   presses the focused button, Esc closes, Alt+letter presses that button. */
static BOOL handle_key(MSG *msg)
{
    if (msg->message == WM_KEYDOWN && msg->wParam == VK_ESCAPE) {
        DestroyWindow(g_wnd);
        return TRUE;
    }
    if (msg->message == WM_KEYDOWN && msg->wParam == VK_RETURN) {
        HWND f = GetFocus();
        if (button_index(f) >= 0 && IsWindowEnabled(f)) {
            SendMessageW(f, BM_CLICK, 0, 0);
            return TRUE;
        }
    }
    if (msg->message == WM_SYSCHAR || (msg->message == WM_CHAR && GetFocus() && button_index(GetFocus()) >= 0)) {
        wchar_t c = (wchar_t)towlower((wint_t)msg->wParam);
        for (int i = 0; i < NBUTTONS; i++) {
            const wchar_t *amp = wcschr(BUTTONS[i].text, L'&');
            if (amp && towlower(amp[1]) == c) {
                if (IsWindowEnabled(g_btn[i])) {
                    SetFocus(g_btn[i]);
                    SendMessageW(g_btn[i], BM_CLICK, 0, 0);
                }
                return TRUE;
            }
        }
    }
    return FALSE;
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, PWSTR cmd, int show)
{
    (void)prev;
    (void)cmd;
    g_inst = inst;
#ifdef LAUNCHER_TEST
    g_testHc = cmd && wcsstr(cmd, L"--high-contrast") != NULL;
    g_test32 = cmd && wcsstr(cmd, L"--32bit") != NULL;
#endif

    /* Never search the current directory (the disc) for system DLLs. */
    {
        typedef BOOL (WINAPI *SetDefaultDllDirectories_t)(DWORD);
        SetDefaultDllDirectories_t fn = (SetDefaultDllDirectories_t)(void *)GetProcAddress(
            GetModuleHandleW(L"kernel32.dll"), "SetDefaultDllDirectories");
        if (fn) fn(LOAD_LIBRARY_SEARCH_SYSTEM32);
        SetDllDirectoryW(L"");
    }

    g_root = module_dir();
    if (!g_root) {
        MessageBoxW(NULL, L"This program could not find the disc it is on.", L"SlowBooks Pro", MB_OK | MB_ICONWARNING);
        return 1;
    }
    HRESULT co = CoInitializeEx(NULL, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE);
    g_is64 = windows_is_64bit();
    g_hc = high_contrast_on();

    WNDCLASSEXW wc;
    memset(&wc, 0, sizeof wc);
    wc.cbSize = sizeof wc;
    wc.lpfnWndProc = main_proc;
    wc.hInstance = inst;
    wc.hIcon = LoadIconW(inst, MAKEINTRESOURCEW(IDI_DISC));
    wc.hIconSm = (HICON)LoadImageW(inst, MAKEINTRESOURCEW(IDI_DISC), IMAGE_ICON,
                                   GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON), 0);
    wc.hCursor = LoadCursorW(NULL, (LPCWSTR)IDC_ARROW);
    wc.hbrBackground = (HBRUSH)GetStockObject(BLACK_BRUSH);
    wc.lpszClassName = L"SlowBooksProInstallDisc";
    RegisterClassExW(&wc);

    DWORD style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX;
    DWORD ex = WS_EX_CONTROLPARENT;
    g_wnd = CreateWindowExW(ex, wc.lpszClassName, TITLE, style, CW_USEDEFAULT, CW_USEDEFAULT,
                            CLIENT_W, CLIENT_H, NULL, NULL, inst, NULL);
    if (!g_wnd) return 1;
    g_dpi = window_dpi(g_wnd);
    dark_title_bar(g_wnd, !g_hc);
    make_fonts();
    prepare_art();

    for (int i = 0; i < NBUTTONS; i++) {
        g_btn[i] = CreateWindowExW(0, L"BUTTON", BUTTONS[i].text,
                                   WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_OWNERDRAW | (i == 0 ? WS_GROUP : 0),
                                   0, 0, 10, 10, g_wnd, (HMENU)(INT_PTR)BUTTONS[i].id, inst, NULL);
        g_btnProc = (WNDPROC)SetWindowLongPtrW(g_btn[i], GWLP_WNDPROC, (LONG_PTR)button_proc);
    }
    g_note = CreateWindowExW(0, L"STATIC", L"", WS_CHILD | WS_VISIBLE | SS_OWNERDRAW,
                             0, 0, 10, 10, g_wnd, (HMENU)(INT_PTR)ID_NOTE, inst, NULL);
    SendMessageW(g_note, WM_SETFONT, (WPARAM)g_fontNote, FALSE);

    HWND first = button_by_id(ID_INSTALL);
    if (!g_is64) {
        EnableWindow(button_by_id(ID_INSTALL), FALSE);
        EnableWindow(button_by_id(ID_PORTABLE), FALSE);
        SetWindowTextW(g_note, NOTE_32BIT);
        first = button_by_id(ID_GUIDES);
    }

    size_window(NULL);
    layout();
    ShowWindow(g_wnd, show);
    UpdateWindow(g_wnd);
    g_lastFocus = first;
    SetFocus(first);
    SendMessageW(g_wnd, WM_CHANGEUISTATE, MAKEWPARAM(UIS_CLEAR, UISF_HIDEFOCUS | UISF_HIDEACCEL), 0);

    MSG msg;
    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        if (handle_key(&msg)) continue;
        if (IsDialogMessageW(g_wnd, &msg)) continue;
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }

    if (g_art) DeleteObject(g_art);
    if (g_artSrc) DeleteObject(g_artSrc);
    if (SUCCEEDED(co)) CoUninitialize();
    free(g_root);
    return (int)msg.wParam;
}
