// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// The icon beside the clock. Every entry is one order to KryoSuite's own server.
#include "app.h"
#include <shellapi.h>
#include <windowsx.h>
#include <winrt/Windows.Data.Json.h>
#include <winrt/Windows.Foundation.Collections.h>
using namespace winrt::Windows::Data::Json;

void App::tray() {
    if (tray_on || leaving || at.setting_up) return; NOTIFYICONDATAW n{ sizeof n }; n.hWnd = w; n.uID = 1; n.uFlags = NIF_ICON | NIF_MESSAGE | NIF_TIP | NIF_SHOWTIP; n.uCallbackMessage = WM_TRAY; n.hIcon = icon_small = static_cast<HICON>(LoadImageW(inst, MAKEINTRESOURCEW(1), IMAGE_ICON, GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON), LR_SHARED)); wcscpy_s(n.szTip, L"KryoSuite - click to open, right-click for more");
    tray_on = Shell_NotifyIconW(NIM_ADD, &n) != 0; if (!tray_on) { later(5000, [this] { tray(); }); return; }
    auto p = std::make_shared<Places>(at); work([this, p] {      // the server says which entries this PC has
        if (!find_server(*p)) return; Reply r = ask_server(p->app, L"/api/tray"); JsonObject j{ nullptr }; if (r.status != 200 || !JsonObject::TryParse(wide(r.body), j)) return;
        try { bool pip = j.GetNamedBoolean(L"pip", false); std::vector<std::pair<std::string, std::wstring>> l; if (j.HasKey(L"modes")) for (auto v : j.GetNamedArray(L"modes")) { auto o = v.GetObject(); l.emplace_back(utf8(std::wstring(o.GetNamedString(L"mode"))), std::wstring(o.GetNamedString(L"text"))); } post([this, pip, l] { has_pip = pip; modes = l; }); } catch (const winrt::hresult_error&) {} });
}
void App::balloon(const wchar_t* t) { NOTIFYICONDATAW n{ sizeof n }; n.hWnd = w; n.uID = 1; n.uFlags = NIF_INFO; n.dwInfoFlags = NIIF_INFO; wcscpy_s(n.szInfoTitle, L"KryoSuite"); wcsncpy_s(n.szInfo, t, _TRUNCATE); Shell_NotifyIconW(NIM_MODIFY, &n); }
void App::order(const wchar_t* path, const std::string& json, const wchar_t* told) {
    auto p = std::make_shared<Places>(at); std::wstring u = path, ok = told ? told : L"";
    work([this, p, u, json, ok] {
        Reply r; bool done = find_server(*p) && (r = ask_server(p->app, u.c_str(), json.c_str(), 1000, 120000)).status == 200; std::wstring left;
        try { JsonObject j{ nullptr }; if (done && JsonObject::TryParse(wide(r.body), j) && j.HasKey(L"left")) for (auto v : j.GetNamedArray(L"left")) left += (left.empty() ? L"" : L", ") + std::wstring(v.GetString()); } catch (const winrt::hresult_error&) {}
        if (!left.empty()) { post([this, left] { balloon((L"Still running: " + left + L". Please try Kill everything again.").c_str()); }); return; }
        std::wstring why = L"KryoSuite didn't answer. Please open it and try again."; try { JsonObject j{ nullptr }; if (!done && r.status && JsonObject::TryParse(wide(r.body), j)) { std::wstring e(j.GetNamedString(L"error", L"")); if (!e.empty()) why = e; } } catch (const winrt::hresult_error&) {}      // the server's own sentence, when it has one
        if (!done) post([this, why] { balloon(why.c_str()); }); else if (!ok.empty()) post([this, ok] { balloon(ok.c_str()); }); });
}
void App::menu() {
    HMENU m = CreatePopupMenu(); auto add = [m](UINT id, const wchar_t* t) { AppendMenuW(m, MF_STRING, id, t); }; auto gap = [m] { AppendMenuW(m, MF_SEPARATOR, 0, nullptr); };
    add(1, L"Open KryoSuite"); if (has_pip) { add(2, L"Open Pip"); add(3, L"Restart Pip"); } gap(); for (size_t i = 0; i < modes.size(); i++) add(static_cast<UINT>(20 + i), modes[i].second.c_str()); if (!modes.empty()) gap(); add(4, L"Kill everything"); gap(); add(5, L"Quit KryoSuite");
    POINT p; GetCursorPos(&p); SetForegroundWindow(w); int c = TrackPopupMenuEx(m, TPM_RETURNCMD | TPM_RIGHTBUTTON | TPM_NONOTIFY, p.x, p.y, w, nullptr); PostMessageW(w, WM_NULL, 0, 0); DestroyMenu(m);
    if (c == 1) open(); else if (c == 2) order(L"/api/pip-app", "{\"action\":\"open\"}", nullptr); else if (c == 3) order(L"/api/pip-app", "{\"action\":\"restart\"}", L"Pip is starting again."); else if (c == 5) quit(false);
    else if (c == 4) { if (MessageBoxW(w, L"Stop every AI job, unload all models and stop the AI engine?", L"KryoSuite", MB_YESNO | MB_ICONWARNING) == IDYES) order(L"/api/kill", "{\"engine\":true}", L"Everything stopped."); }
    else if (c >= 20 && static_cast<size_t>(c - 20) < modes.size()) { auto& x = modes[c - 20]; std::wstring t = L"Switching: " + x.second; JsonObject o; o.SetNamedValue(L"mode", JsonValue::CreateStringValue(wide(x.first))); balloon(t.c_str()); order(L"/api/mode", utf8(std::wstring(o.Stringify())), nullptr); }
}
// The same as Exit in the page: the server ends everything, writes down that it was on purpose, and closes this window with message 3.
void App::quit(bool now) {
    if (working) { after = true; close_window(); balloon(L"KryoSuite is still starting. It closes as soon as that is done."); return; }      // else the server would come up alone and stay
    auto p = std::make_shared<Places>(at); work([this, p, now] {
        bool there = false; for (int i = 0; i < 4 && !(there = find_server(*p)); i++) { if (p->who.empty()) break; Sleep(1500); }      // it was there before: it may only be busy
        if (!there) { post([this, was = !p->who.empty()] { if (was) unsure(); leave(); }); return; } Reply r = ask_server(p->app, L"/api/exit", now ? "{\"now\":true}" : "{}", 1000, 20000); JsonObject j{ nullptr }; std::wstring busy;
        try { if (r.status == 200 && JsonObject::TryParse(wide(r.body), j)) busy = std::wstring(j.GetNamedString(L"busy", L"")); } catch (const winrt::hresult_error&) {}
        if (!busy.empty()) { post([this, busy] { if (MessageBoxW(w, busy.c_str(), L"KryoSuite", MB_YESNO | MB_ICONQUESTION) == IDYES) quit(true); }); return; }
        post([this, bad_ = r.status != 200] { if (bad_) unsure(); leave(); }); });
}
