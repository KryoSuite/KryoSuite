// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// The window itself: start picture, place and size, the look of the title bar, starting the server.
#include "app.h"
#include <commctrl.h>
#include <dwmapi.h>
#include <process.h>
#include <shellapi.h>
#include <windowsx.h>
#include <winrt/base.h>

static double light(COLORREF c) { return (GetRValue(c) * .299 + GetGValue(c) * .587 + GetBValue(c) * .114) / 255; }
static COLORREF ink(COLORREF back) { return light(back) < .55 ? RGB(236, 238, 243) : RGB(28, 30, 36); }
static COLORREF mix(COLORREF a, COLORREF b, double x) { auto m = [x](int p, int q) { return static_cast<int>(p + (q - p) * x); }; return RGB(m(GetRValue(a), GetRValue(b)), m(GetGValue(a), GetGValue(b)), m(GetBValue(a), GetBValue(b))); }
static HFONT font(double points, UINT dpi) { return CreateFontW(-static_cast<int>(points * dpi / 72 + .5), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI"); }

UINT show_message() { static const UINT m = RegisterWindowMessageW(L"KryoSuite.Show"); return m; }

// ---- work beside the window, and back to it
void App::post(std::function<void()> f) { auto p = new std::function<void()>(std::move(f)); if (!PostMessageW(w, WM_DO, 0, reinterpret_cast<LPARAM>(p))) delete p; }
void App::later(int ms, std::function<void()> f) { UINT id = next_timer++; timers[id] = std::move(f); SetTimer(w, id, ms, nullptr); }
void App::work(std::function<void()> f) {
    auto p = new std::function<void()>(std::move(f));
    auto h = _beginthreadex(nullptr, 0, [](void* a) -> unsigned { std::unique_ptr<std::function<void()>> g(static_cast<std::function<void()>*>(a)); winrt::init_apartment(); (*g)(); winrt::uninit_apartment(); return 0; }, p, 0, nullptr);
    if (h) CloseHandle(reinterpret_cast<HANDLE>(h)); else delete p;
}

int App::run(HINSTANCE h, bool window, bool icon) {
    inst = h; WNDCLASSEXW c{ sizeof c }; const std::wstring name = at.window_class(); c.lpfnWndProc = proc; c.hInstance = h; c.hCursor = LoadCursorW(nullptr, IDC_ARROW); c.hIcon = LoadIconW(h, MAKEINTRESOURCEW(1)); c.lpszClassName = name.c_str(); if (!RegisterClassExW(&c)) return 1;
    back = memo.colour("back", RGB(22, 24, 30)); fore = ink(back); if (!CreateWindowExW(0, name.c_str(), L"KryoSuite", WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN, CW_USEDEFAULT, 0, 800, 600, nullptr, nullptr, h, this)) return 1;
    SetPropW(w, (L"KryoSuite" + at.tag).c_str(), reinterpret_cast<HANDLE>(1));      // the mark by which KryoSuite's server (leave.py, today's as well) finds this window to close it
    if (window) open(); if (icon) tray();
    MSG m; while (GetMessageW(&m, nullptr, 0, 0) > 0) { TranslateMessage(&m); DispatchMessageW(&m); } page.reset(); return 0;
}

// The window comes on the screen, or to the front when it's there.
void App::open() {
    if (leaving) return; after = false;
    if (opened) { if (IsIconic(w)) ShowWindow(w, SW_RESTORE); SetForegroundWindow(w); if (page && shown) page->focus(); if (bad) say(L"", L""); if (!working) work([this] { Places p = at; if (!find_server(p)) post([this] { begin(); }); }); return; }
    if (Page::version().empty()) { missing(); return; }
    opened = true; shown = ready = sent = handing = bad = false; born = GetTickCount64(); double t = memo.number("took", 10); took = t < 1.5 ? 1.5 : t > 60 ? 60 : t; line = L"Getting your AI ready"; small_line.clear(); note.clear();
    SendMessageW(box, EM_SETREADONLY, FALSE, 0); ShowWindow(box, SW_SHOW); ShowWindow(again, SW_HIDE); colours(); title_bar(memo.colour("top", back)); place_window(); ShowWindow(w, memo.text("max") == "1" ? SW_SHOWMAXIMIZED : SW_SHOW); SetForegroundWindow(w); SetFocus(box); UpdateWindow(w);
    SetTimer(w, 1, 60, nullptr); begin(); page = std::make_unique<Page>(*this); page->make();
}
// X: the page is given back to Windows, the icon stays.
void App::close_window() {
    if (!opened) return; if (full) full_screen(false); keep(); ShowWindow(w, SW_HIDE); KillTimer(w, 1); page.reset(); opened = shown = false; SetWindowTextW(w, L"KryoSuite"); if (leaving) return; tray(); if (!tray_on) leave();      // also when the server is still starting: the icon says that it is there
}
void App::leave() { if (leaving) return; leaving = true; close_window(); if (tray_on) { NOTIFYICONDATAW n{ sizeof n }; n.hWnd = w; n.uID = 1; Shell_NotifyIconW(NIM_DELETE, &n); tray_on = false; } DestroyWindow(w); }

// ---- server and page start at the same time
void App::begin() {
    if (working) return; working = true; ready = false; auto p = std::make_shared<Places>(at);
    work([this, p] { std::wstring r = reach_server(*p, [this](const wchar_t* t) { std::wstring s = t; post([this, s] { note = s; }); }); post([this, p, r] {
        working = false; if (after) { after = false; if (r.empty()) { at = *p; quit(true); } else { if (r != L"-") unsure(); leave(); } return; } if (r == L"-") { leave(); return; } if (!r.empty()) { say(L"KryoSuite didn't start", r); return; }
        bool same = shown && p->who == served; at = *p; served = p->who; ready = true; if (bad) say(L"", L""); if (page && !same) page->go();      // the same run of the server: the page stays as it is, with what is written in it
        later(shown ? 1 : 3000, [this] { tray(); }); }); });
}
void App::say(const std::wstring& head, const std::wstring& more) { bad = !head.empty(); line = bad ? head : L"Getting your AI ready"; note = more; ShowWindow(again, bad && !shown ? SW_SHOW : SW_HIDE); InvalidateRect(w, nullptr, FALSE); }
std::wstring App::typed() const { int n = GetWindowTextLengthW(box); std::wstring s(n + 1, L'\0'); s.resize(GetWindowTextW(box, s.data(), n + 1)); return s; }
// The page can be used: what was typed goes into it, then it takes the place of the start picture.
void App::hand() { if (shown || handing) return; handing = true; std::wstring t, s = typed(); for (wchar_t c : s) if (c != L'\r') t += c; SendMessageW(box, EM_SETREADONLY, TRUE, 0); page->hand_over(t, sent); }
void App::reveal() { if (shown || !page) return; shown = true; KillTimer(w, 1); ShowWindow(box, SW_HIDE); SetWindowTextW(box, L""); ShowWindow(again, SW_HIDE); page->place();      // the text is in the page now. X before that: it stays in the box for the next opening
     page->focus(); memo.set("took", (GetTickCount64() - born) / 1000.0); memo.save(); later(600, [this] { if (ready) tray(); }); }

// The window can't work here: said plainly, and the browser is offered.
void App::trouble(const std::wstring& why) { post([this, why] { ask_browser(why); }); }      // never from inside a call of the page
bool App::keep_typed() {
    std::wstring t = opened && !shown ? typed() : L""; if (t.empty() || !OpenClipboard(w)) return false; bool ok = false; { EmptyClipboard(); if (HGLOBAL g = GlobalAlloc(GMEM_MOVEABLE, (t.size() + 1) * 2)) { memcpy(GlobalLock(g), t.c_str(), (t.size() + 1) * 2); GlobalUnlock(g); ok = SetClipboardData(CF_UNICODETEXT, g) != nullptr; if (!ok) GlobalFree(g); } } CloseClipboard(); return ok;
}
// Microsoft's WebView2 isn't on this PC: opener.py offers to get it, or opens the browser. 20 = it is there now, 21 = open in the browser.
void App::missing() {
    if (asking || leaving) return; asking = true; auto p = std::make_shared<Places>(at); work([this, p] {
        DWORD code = 22; if (HANDLE h = start_python(*p, L"-I \"" + join(p->home, L"opener.py") + L"\" --ask --look")) { WaitForSingleObject(h, INFINITE); GetExitCodeProcess(h, &code); CloseHandle(h); }
        post([this, code] { asking = false; if (code == 20 && Page::version().empty()) { ask_browser(L"Microsoft's WebView2 is on this PC but doesn't work."); return; } if (code == 20) open(); else if (code == 21) tray(); if (!opened && !tray_on) leave(); }); });      // noted in Windows but broken: said, never a silent end
}
void App::ask_browser(const std::wstring& why) {
    if (asking || leaving) return; asking = true; bool kept = keep_typed(); std::wstring q = why + L"\n\nOpen KryoSuite in your browser instead? Your chats are the same there." + (kept ? L"\nWhat you typed is on the clipboard." : L""); bool yes = MessageBoxW(opened ? w : nullptr, q.c_str(), L"KryoSuite", MB_YESNO | MB_ICONINFORMATION) == IDYES; asking = false;
    if (yes) { if (HANDLE p = start_python(at, L"-I \"" + join(at.home, L"opener.py") + L"\" --browser")) CloseHandle(p); tray(); } close_window(); if (!tray_on && !leaving) leave();
}

// ---- look
void App::colours() { fore = ink(back); if (box_brush) DeleteObject(box_brush); box_brush = CreateSolidBrush(mix(back, fore, .08)); InvalidateRect(w, nullptr, FALSE); InvalidateRect(box, nullptr, TRUE); }
void App::title_bar(COLORREF c) { COLORREF t = ink(c); BOOL dark = light(c) < .55; DwmSetWindowAttribute(w, DWMWA_USE_IMMERSIVE_DARK_MODE, &dark, sizeof dark); DwmSetWindowAttribute(w, DWMWA_CAPTION_COLOR, &c, sizeof c); DwmSetWindowAttribute(w, DWMWA_TEXT_COLOR, &t, sizeof t); }      // the colour itself: Windows 11; older ones only know dark or light
void App::look(COLORREF top, COLORREF all) { back = all; colours(); title_bar(top); memo.set_colour("back", all); memo.set_colour("top", top); memo.save(); }
void App::title(const std::wstring& t) { if (opened) SetWindowTextW(w, t.c_str()); }

// ---- place and size
void App::place_window() {
    RECT r{ static_cast<LONG>(memo.number("x", 0)), static_cast<LONG>(memo.number("y", 0)), static_cast<LONG>(memo.number("w", 0)), static_cast<LONG>(memo.number("h", 0)) }; bool size = r.right >= 320 && r.bottom >= 240; int pw = size ? r.right : 1500, ph = size ? r.bottom : 950;
    RECT strip{ r.left, r.top, r.left + pw, r.top + 40 }; HMONITOR m = size ? MonitorFromRect(&strip, MONITOR_DEFAULTTONULL) : nullptr; MONITORINFO i{ sizeof i };
    if (m) { GetMonitorInfoW(m, &i); RECT x; if (!IntersectRect(&x, &strip, &i.rcWork) || x.right - x.left < 150 || x.bottom - x.top < 25) m = nullptr; }      // its title bar must be in reach
    bool there = m != nullptr; if (!there) { m = MonitorFromPoint({ 0, 0 }, MONITOR_DEFAULTTOPRIMARY); GetMonitorInfoW(m, &i); }
    SetWindowPos(w, nullptr, i.rcWork.left, i.rcWork.top, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE); dpi = GetDpiForWindow(w); double was = size ? memo.number("dpi", dpi) : 96, k = dpi / (was < 96 ? 96 : was); auto& a = i.rcWork; int x = r.left, y = r.top;      // first onto that screen: only then its size of letters is known
    if (!there || k < .99 || k > 1.01) { pw = min(static_cast<int>(pw * k + .5), static_cast<int>(a.right - a.left)); ph = min(static_cast<int>(ph * k + .5), static_cast<int>(a.bottom - a.top)); x = there ? max(a.left, min(r.left, a.right - pw)) : a.left + (a.right - a.left - pw) / 2; y = there ? max(a.top, min(r.top, a.bottom - ph)) : a.top + (a.bottom - a.top - ph) / 2; }
    SetWindowPos(w, nullptr, x, y, pw, ph, SWP_NOZORDER | SWP_NOACTIVATE); GetWindowRect(w, &normal); arrange();
}
void App::keep() { memo.set("x", normal.left); memo.set("y", normal.top); memo.set("w", normal.right - normal.left); memo.set("h", normal.bottom - normal.top); memo.set("dpi", dpi); if (!IsIconic(w)) memo.set("max", std::string(full ? before.showCmd == SW_SHOWMAXIMIZED ? "1" : "0" : IsZoomed(w) ? "1" : "0")); memo.save(); }
void App::full_screen(bool on) {
    if (on == full || !opened) return; LONG_PTR s = GetWindowLongPtrW(w, GWL_STYLE);
    if (on) { GetWindowPlacement(w, &before); full = true; MONITORINFO i{ sizeof i }; GetMonitorInfoW(MonitorFromWindow(w, MONITOR_DEFAULTTONEAREST), &i); SetWindowLongPtrW(w, GWL_STYLE, s & ~WS_OVERLAPPEDWINDOW); SetWindowPos(w, HWND_TOP, i.rcMonitor.left, i.rcMonitor.top, i.rcMonitor.right - i.rcMonitor.left, i.rcMonitor.bottom - i.rcMonitor.top, SWP_FRAMECHANGED | SWP_NOOWNERZORDER); }
    else { SetWindowLongPtrW(w, GWL_STYLE, s | WS_OVERLAPPEDWINDOW); SetWindowPlacement(w, &before); SetWindowPos(w, nullptr, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED); full = false; title_bar(memo.colour("top", back)); }
}
void App::arrange() {
    RECT c; GetClientRect(w, &c); int bw = min(px(620), c.right - px(48)), bh = px(74), x = (c.right - bw) / 2, y = min(c.bottom / 2 + px(56), c.bottom - bh - px(50)); HFONT gone = letters; letters = font(12, dpi); SendMessageW(box, WM_SETFONT, reinterpret_cast<WPARAM>(letters), TRUE); SendMessageW(again, WM_SETFONT, reinterpret_cast<WPARAM>(letters), TRUE);
    MoveWindow(box, x + px(14), y + px(10), max(50, bw - px(28)), bh - px(20), TRUE); MoveWindow(again, (c.right - px(130)) / 2, y - px(44), px(130), px(34), TRUE); if (gone) DeleteObject(gone); InvalidateRect(w, nullptr, FALSE);
}

// ---- the start picture
void App::paint() {
    PAINTSTRUCT p; HDC s = BeginPaint(w, &p); RECT c; GetClientRect(w, &c); HDC d = CreateCompatibleDC(s); HBITMAP b = CreateCompatibleBitmap(s, max(1L, c.right), max(1L, c.bottom)); HGDIOBJ old = SelectObject(d, b); HBRUSH bg = CreateSolidBrush(back); FillRect(d, &c, bg); DeleteObject(bg);
    if (!shown) {
        int cx = c.right / 2, l = px(72), y = max(px(12), static_cast<int>(c.bottom / 2) - px(150)); SetBkMode(d, TRANSPARENT);
        auto words = [&](const std::wstring& t, double size, COLORREF k, int top) { HFONT f = font(size, dpi); HGDIOBJ o = SelectObject(d, f); RECT r{ px(16), top, c.right - px(16), top + px(400) }; SetTextColor(d, k); const std::wstring u = t.empty() ? L" " : t; int h = DrawTextW(d, u.c_str(), -1, &r, DT_CENTER | DT_WORDBREAK | DT_NOPREFIX); SelectObject(d, o); DeleteObject(f); return h; };
        auto fill = [&](const RECT& r, COLORREF k) { HBRUSH q = CreateSolidBrush(k); FillRect(d, &r, q); DeleteObject(q); };
        if (HICON i = static_cast<HICON>(LoadImageW(inst, MAKEINTRESOURCEW(1), IMAGE_ICON, l, l, 0))) { DrawIconEx(d, cx - l / 2, y, i, l, l, 0, nullptr, DI_NORMAL); DestroyIcon(i); }
        y += l + px(16); y += words(line, 16, fore, y) + px(4); y += words(small_line, 10, mix(back, fore, .68), y) + px(14);
        if (!bad) { bar = { cx - px(110), y, cx + px(110), y + px(4) }; fill(bar, mix(back, fore, .14)); double x = (GetTickCount64() - born) / 1000.0 / took * .9; RECT q = bar; q.right = q.left + static_cast<LONG>((bar.right - bar.left) * (x > .96 ? .96 : x)); fill(q, mix(back, fore, .62)); }      // against the time the last start took on this PC
        RECT r; GetWindowRect(box, &r); MapWindowPoints(nullptr, w, reinterpret_cast<POINT*>(&r), 2); InflateRect(&r, px(14), px(10)); HGDIOBJ o1 = SelectObject(d, box_brush), o2 = SelectObject(d, GetStockObject(NULL_PEN)); RoundRect(d, r.left, r.top, r.right, r.bottom, px(24), px(24)); SelectObject(d, o1); SelectObject(d, o2);
        words(sent ? L"It goes out by itself in a moment. Press Esc to change it." : GetWindowTextLengthW(box) ? L"Press Enter to send it." : L"You can write already. It is answered as soon as your AI is ready.", 9, mix(back, fore, .6), r.bottom + px(10));
    }
    BitBlt(s, 0, 0, c.right, c.bottom, d, 0, 0, SRCCOPY); SelectObject(d, old); DeleteObject(b); DeleteDC(d); EndPaint(w, &p);
}
void App::beat() {
    if (shown) return; double t = (GetTickCount64() - born) / 1000.0; std::wstring s = !note.empty() ? note : ready ? L"Opening your chats" : L"Starting KryoSuite";
    if (note.empty() && t > (took * 1.6 > 15 ? took * 1.6 : 15)) s = memo.text("took").empty() ? L"Still on it. The first time takes a little longer." : L"Still on it. This PC is busy right now.";
    if (s != small_line) { small_line = s; InvalidateRect(w, nullptr, FALSE); } else if (!bad) { RECT r = bar; InflateRect(&r, 2, 2); InvalidateRect(w, &r, FALSE); }
}
// Enter keeps it for sending, Esc takes that back, Ctrl+A marks everything.
LRESULT CALLBACK App::typing(HWND h, UINT m, WPARAM a, LPARAM b, UINT_PTR id, DWORD_PTR me) {
    auto& x = *reinterpret_cast<App*>(me); if (m == WM_NCDESTROY) RemoveWindowSubclass(h, typing, id);
    if (m == WM_KEYDOWN) {
        if (a == VK_F11) { x.full_screen(!x.full); return 0; } if (a == 'A' && GetKeyState(VK_CONTROL) < 0) { SendMessageW(h, EM_SETSEL, 0, -1); return 0; }
        if (a == VK_RETURN && GetKeyState(VK_SHIFT) >= 0) { auto t = x.typed(); if (!x.sent && t.find_first_not_of(L" \t\r\n") != std::wstring::npos) { x.sent = true; SendMessageW(h, EM_SETREADONLY, TRUE, 0); InvalidateRect(x.w, nullptr, FALSE); } return 0; }
        if (a == VK_ESCAPE && x.sent && !x.handing) { x.sent = false; SendMessageW(h, EM_SETREADONLY, FALSE, 0); InvalidateRect(x.w, nullptr, FALSE); return 0; }
    }
    if (m == WM_CHAR && ((a == VK_RETURN && GetKeyState(VK_SHIFT) >= 0) || a == VK_ESCAPE || a == 1)) return 0; return DefSubclassProc(h, m, a, b);
}

LRESULT CALLBACK App::proc(HWND h, UINT m, WPARAM a, LPARAM b) {
    if (m == WM_NCCREATE) { auto x = static_cast<App*>(reinterpret_cast<CREATESTRUCTW*>(b)->lpCreateParams); x->w = h; SetWindowLongPtrW(h, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(x)); }
    auto x = reinterpret_cast<App*>(GetWindowLongPtrW(h, GWLP_USERDATA)); return x ? x->on(m, a, b) : DefWindowProcW(h, m, a, b);
}
void App::heard(int what) {
    if (leaving) return; if (what == 3) { leave(); return; }
    if (what == 2) { if (at.setting_up) { SetEnvironmentVariableW(L"KRYOSUITE_CONFIG", nullptr); Places n = Places::find(); if (n.fine) { at = n; memo = Memo(at.own()); } } tray(); return; }      // the setup is over: from now on the real settings
    if (what == 0 || !opened) open();
}
LRESULT App::on(UINT m, WPARAM a, LPARAM b) {
    static const UINT bar_made = RegisterWindowMessageW(L"TaskbarCreated"); if (m == show_message()) { heard(static_cast<int>(a)); return 0; } if (m == bar_made && tray_on) { tray_on = false; tray(); return 0; }      // Windows' taskbar was started again
    switch (m) {
    case WM_CREATE: dpi = GetDpiForWindow(w); box = CreateWindowExW(0, L"EDIT", L"", WS_CHILD | WS_VISIBLE | WS_TABSTOP | ES_MULTILINE | ES_AUTOVSCROLL, 0, 0, 10, 10, w, reinterpret_cast<HMENU>(2), inst, nullptr); again = CreateWindowExW(0, L"BUTTON", L"Try again", WS_CHILD | WS_TABSTOP, 0, 0, 10, 10, w, reinterpret_cast<HMENU>(3), inst, nullptr); SendMessageW(box, EM_SETLIMITTEXT, 0, 0); SetWindowSubclass(box, typing, 1, reinterpret_cast<DWORD_PTR>(this)); colours(); return 0;
    case WM_DO: { std::unique_ptr<std::function<void()>> f(reinterpret_cast<std::function<void()>*>(b)); if (!leaving) (*f)(); return 0; }
    case WM_TRAY: if (LOWORD(b) == WM_LBUTTONUP) open(); else if (LOWORD(b) == WM_RBUTTONUP || LOWORD(b) == WM_CONTEXTMENU) menu(); return 0;
    case WM_TIMER: { if (a == 1) { beat(); return 0; } KillTimer(w, a); auto i = timers.find(a); if (i != timers.end()) { auto f = std::move(i->second); timers.erase(i); f(); } return 0; }
    case WM_COMMAND: if (LOWORD(a) == 2 && HIWORD(a) == EN_CHANGE) InvalidateRect(w, nullptr, FALSE); if (LOWORD(a) == 3 && HIWORD(a) == BN_CLICKED) { say(L"", L""); born = GetTickCount64(); SetFocus(box); begin(); } return 0;
    case WM_CTLCOLOREDIT: case WM_CTLCOLORSTATIC: SetTextColor(reinterpret_cast<HDC>(a), fore); SetBkColor(reinterpret_cast<HDC>(a), mix(back, fore, .08)); return reinterpret_cast<LRESULT>(box_brush);
    case WM_ERASEBKGND: return 1; case WM_PAINT: paint(); return 0;
    case WM_GETMINMAXINFO: reinterpret_cast<MINMAXINFO*>(b)->ptMinTrackSize = { 320, 240 }; return 0;
    case WM_SIZE: if (opened && a == SIZE_RESTORED && !full && IsWindowVisible(w)) GetWindowRect(w, &normal); if (a != SIZE_MINIMIZED) { arrange(); if (page) page->place(); } if (page) page->minimised(a == SIZE_MINIMIZED); return 0;
    case WM_MOVE: if (opened && !full && !IsIconic(w) && !IsZoomed(w) && IsWindowVisible(w)) GetWindowRect(w, &normal); return 0;
    case WM_EXITSIZEMOVE: keep(); return 0;
    case WM_DPICHANGED: { dpi = LOWORD(a); auto r = reinterpret_cast<RECT*>(b); if (!full) SetWindowPos(w, nullptr, r->left, r->top, r->right - r->left, r->bottom - r->top, SWP_NOZORDER | SWP_NOACTIVATE); arrange(); return 0; }
    case WM_SETFOCUS: if (page && shown) page->focus(); else SetFocus(box); return 0;
    case WM_KEYDOWN: if (a == VK_F11) { full_screen(!full); return 0; } break;
    case WM_CLOSE: close_window(); return 0;
    case WM_ENDSESSION: if (a && opened) keep(); return 0;
    case WM_DESTROY: RemovePropW(w, (L"KryoSuite" + at.tag).c_str()); PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(w, m, a, b);
}
