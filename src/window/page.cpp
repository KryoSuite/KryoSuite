// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// The page inside the window, drawn by Microsoft's WebView2 with its official settings only.
#include "app.h"
#include "WebView2EnvironmentOptions.h"
#include <shellapi.h>
#include <shlobj.h>
#include <winrt/Windows.Data.Json.h>
using namespace Microsoft::WRL;
using namespace winrt::Windows::Data::Json;

// Runs only in our own page, not in frames. It says when the message box can be used and which colours the look has, and takes over what was typed before the page was there.
static const wchar_t* SCRIPT = LR"((() => {
  if (window !== top || !window.chrome || !chrome.webview) return;
  const say = o => chrome.webview.postMessage(JSON.stringify(o));
  const box = () => [...document.querySelectorAll('.mg-input,#input')].find(e => e.offsetParent && !e.disabled && !e.closest('[hidden]'));
  const ready = () => { try { return typeof S !== 'undefined' && S.state && S.chat && box(); } catch (e) { return null; } };
  chrome.webview.addEventListener('message', e => {
    const d = e.data, b = box(); if (!d || typeof d.text !== 'string') return;
    const kept = !d.text || !!b;
    if (b && d.text) {
      const own = b.value; b.value = (own ? own + '\n' : '') + d.text; b.dispatchEvent(new Event('input', { bubbles: true })); b.focus(); b.setSelectionRange(b.value.length, b.value.length);
      if (d.send && !own && b.value.trim()) { if (b.form) b.form.requestSubmit(); else document.querySelector('#send-btn').click(); }
    }
    say({ is: 'taken', kept });
  });
  let n = 0; const t = setInterval(() => { if (ready()) { clearInterval(t); say({ is: 'ready' }); } else if (++n > 6000) clearInterval(t); }, 50);
  const paint = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const solid = c => { paint.canvas.width = 1; paint.fillStyle = c; paint.fillRect(0, 0, 1, 1); const p = paint.getImageData(0, 0, 1, 1).data; return p[3] > 250 ? [p[0], p[1], p[2]] : null; };
  const at = (x, y) => { for (const e of [...document.elementsFromPoint(x, y), document.body, document.documentElement]) { const c = solid(getComputedStyle(e).backgroundColor); if (c) return c; } return null; };
  let last = '', soon = 0; const look = () => { soon = 0; const m = document.querySelector('meta[name="theme-color"]'), own = m && solid(m.content), top = own || at(innerWidth / 2, 2), all = own || at(innerWidth / 2, innerHeight / 2) || top; if (!top) return; const k = String([top, all]); if (k !== last) { last = k; say({ is: 'look', top, all }); } };
  const later = () => { clearTimeout(soon); soon = setTimeout(look, 1200); };
  document.addEventListener('DOMContentLoaded', () => { new MutationObserver(later).observe(document.body, { attributes: true, attributeFilter: ['class', 'style', 'data-th', 'data-theme', 'data-look'] }); new MutationObserver(later).observe(document.head, { childList: true, subtree: true, attributes: true, attributeFilter: ['content'] }); later(); });
})())";

static std::wstring taken(LPWSTR s) { std::wstring r = s ? s : L""; CoTaskMemFree(s); return r; }
static bool begins(const std::wstring& a, const std::wstring& b) { return a.size() >= b.size() && _wcsnicmp(a.c_str(), b.c_str(), b.size()) == 0; }
static void outside(const std::wstring& u) { if (begins(u, L"http://") || begins(u, L"https://") || begins(u, L"mailto:")) ShellExecuteW(nullptr, L"open", u.c_str(), nullptr, nullptr, SW_SHOWNORMAL); }      // the internet opens in the person's own browser

std::wstring Page::version() { LPWSTR v = nullptr; return SUCCEEDED(GetAvailableCoreWebView2BrowserVersionString(nullptr, &v)) ? taken(v) : L""; }
Page::~Page() { *alive = false; for (HWND h : std::vector<HWND>(more)) DestroyWindow(h); if (ctl) ctl->Close(); }
bool Page::ours(const std::wstring& u) const { return !origin.empty() && (u == origin || begins(u, origin + L"/")); }

void Page::make() {
    SHCreateDirectoryExW(nullptr, a.at.own().c_str(), nullptr); auto o = Make<CoreWebView2EnvironmentOptions>(); o->put_AreBrowserExtensionsEnabled(FALSE); o->put_AdditionalBrowserArguments(L"--autoplay-policy=no-user-gesture-required --disable-component-update");      // the start sound plays before the first click, as in the browser window; the browser part doesn't look for updates of its small parts by itself (30 Dec: as few contacts as possible)
     o->put_IsCustomCrashReportingEnabled(TRUE); o->put_AllowSingleSignOnUsingOSPrimaryAccount(FALSE);      // a crash report stays in our folder
    auto live = alive; HRESULT r = CreateCoreWebView2EnvironmentWithOptions(nullptr, a.at.own().c_str(), o.Get(), Callback<ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler>([this, live](HRESULT h, ICoreWebView2Environment* e) -> HRESULT {
        if (!*live) return S_OK; if (FAILED(h) || !e) { a.trouble(L"Microsoft's WebView2 didn't start."); return S_OK; } env = e;
        return env->CreateCoreWebView2Controller(a.w, Callback<ICoreWebView2CreateCoreWebView2ControllerCompletedHandler>([this, live](HRESULT h2, ICoreWebView2Controller* c) -> HRESULT { if (!*live) { if (c) c->Close(); return S_OK; } return made(h2, c); }).Get()); }).Get());
    if (FAILED(r)) a.trouble(L"Microsoft's WebView2 didn't start.");
}

HRESULT Page::made(HRESULT r, ICoreWebView2Controller* c) {
    if (FAILED(r) || !c) { a.trouble(L"Microsoft's WebView2 couldn't draw the page."); return S_OK; }
    ctl = c; ctl->get_CoreWebView2(&web); ComPtr<ICoreWebView2Controller2> c2; if (SUCCEEDED(ctl.As(&c2))) c2->put_DefaultBackgroundColor({ 255, GetRValue(a.back), GetGValue(a.back), GetBValue(a.back) });
    rules(web.Get()); double z = a.memo.number("zoom", 1); if (z > .2 && z < 6) ctl->put_ZoomFactor(z); EventRegistrationToken t; auto live = alive;
    ctl->add_ZoomFactorChanged(Callback<ICoreWebView2ZoomFactorChangedEventHandler>([this](ICoreWebView2Controller* x, IUnknown*) -> HRESULT { double f = 1; x->get_ZoomFactor(&f); a.memo.set("zoom", f); a.memo.save(); return S_OK; }).Get(), &t);
    ctl->add_AcceleratorKeyPressed(Callback<ICoreWebView2AcceleratorKeyPressedEventHandler>([this](ICoreWebView2Controller*, ICoreWebView2AcceleratorKeyPressedEventArgs* e) -> HRESULT { COREWEBVIEW2_KEY_EVENT_KIND k; UINT v; e->get_KeyEventKind(&k); e->get_VirtualKey(&v); if (v == VK_F11 && k == COREWEBVIEW2_KEY_EVENT_KIND_KEY_DOWN) { e->put_Handled(TRUE); a.post([this] { a.full_screen(!a.full); }); } return S_OK; }).Get(), &t);
    web->add_WebMessageReceived(Callback<ICoreWebView2WebMessageReceivedEventHandler>([this](ICoreWebView2*, ICoreWebView2WebMessageReceivedEventArgs* e) -> HRESULT { LPWSTR s = nullptr; e->get_Source(&s); if (!ours(taken(s))) return S_OK; if (SUCCEEDED(e->TryGetWebMessageAsString(&s))) message(taken(s)); return S_OK; }).Get(), &t);
    web->add_DocumentTitleChanged(Callback<ICoreWebView2DocumentTitleChangedEventHandler>([this](ICoreWebView2* x, IUnknown*) -> HRESULT { LPWSTR s = nullptr; x->get_DocumentTitle(&s); auto n = taken(s); a.title(n.find(L"KryoSuite") != std::wstring::npos ? n : L"KryoSuite"); return S_OK; }).Get(), &t);
    web->add_ContainsFullScreenElementChanged(Callback<ICoreWebView2ContainsFullScreenElementChangedEventHandler>([this](ICoreWebView2* x, IUnknown*) -> HRESULT { BOOL b = FALSE; x->get_ContainsFullScreenElement(&b); a.full_screen(b); return S_OK; }).Get(), &t);
    web->add_NavigationCompleted(Callback<ICoreWebView2NavigationCompletedEventHandler>([this, live](ICoreWebView2*, ICoreWebView2NavigationCompletedEventArgs* e) -> HRESULT {
        BOOL ok = FALSE; COREWEBVIEW2_WEB_ERROR_STATUS s; e->get_IsSuccess(&ok); e->get_WebErrorStatus(&s);
        if (ok || s == COREWEBVIEW2_WEB_ERROR_STATUS_OPERATION_CANCELED) { tries = 0; if (ok) a.later(4000, [this, live] { if (*live && !a.shown && a.typed().empty()) a.reveal(); });
            if (ok && !a.shown) a.later(30000, [this, live] { if (!*live || a.shown) return; bool kept = a.keep_typed(); a.reveal(); if (kept) MessageBoxW(a.w, L"What you typed is on the clipboard. Press Ctrl+V to put it in.", L"KryoSuite", MB_OK | MB_ICONINFORMATION); });      // a page without a message box: it is shown all the same
            return S_OK; }
        if (++tries < 200) a.later(min(100 * tries, 1500), [this, live] { if (*live) go(); }); return S_OK; }).Get(), &t);      // the server isn't there for a moment: tried again
    web->add_ProcessFailed(Callback<ICoreWebView2ProcessFailedEventHandler>([this](ICoreWebView2*, ICoreWebView2ProcessFailedEventArgs* e) -> HRESULT { COREWEBVIEW2_PROCESS_FAILED_KIND k; e->get_ProcessFailedKind(&k); failed(k); return S_OK; }).Get(), &t);
    place(); ctl->put_IsVisible(TRUE);
    web->AddScriptToExecuteOnDocumentCreated(SCRIPT, Callback<ICoreWebView2AddScriptToExecuteOnDocumentCreatedCompletedHandler>([this, live](HRESULT, LPCWSTR) -> HRESULT { if (*live) { able = true; go(); } return S_OK; }).Get()); return S_OK;
}

// For the window and for every further one, before its first page.
void Page::rules(ICoreWebView2* x) {
    ComPtr<ICoreWebView2Settings> s; ComPtr<ICoreWebView2Settings4> s4; EventRegistrationToken t; x->get_Settings(&s); s->put_IsStatusBarEnabled(FALSE); s->put_IsBuiltInErrorPageEnabled(FALSE); if (SUCCEEDED(s.As(&s4))) { s4->put_IsGeneralAutofillEnabled(FALSE); s4->put_IsPasswordAutosaveEnabled(FALSE); }
    x->add_NavigationStarting(Callback<ICoreWebView2NavigationStartingEventHandler>([this](ICoreWebView2*, ICoreWebView2NavigationStartingEventArgs* e) -> HRESULT { LPWSTR p = nullptr; e->get_Uri(&p); auto u = taken(p); if (ours(u) || u == L"about:blank" || begins(u, L"blob:" + origin + L"/")) return S_OK; e->put_Cancel(TRUE); BOOL b = FALSE; e->get_IsUserInitiated(&b); if (b) outside(u); return S_OK; }).Get(), &t);
    x->add_NewWindowRequested(Callback<ICoreWebView2NewWindowRequestedEventHandler>([this](ICoreWebView2*, ICoreWebView2NewWindowRequestedEventArgs* e) -> HRESULT { return new_window(e); }).Get(), &t);
    x->add_PermissionRequested(Callback<ICoreWebView2PermissionRequestedEventHandler>([this](ICoreWebView2*, ICoreWebView2PermissionRequestedEventArgs* e) -> HRESULT { LPWSTR p = nullptr; e->get_Uri(&p); if (!ours(taken(p))) return S_OK; COREWEBVIEW2_PERMISSION_KIND k; e->get_PermissionKind(&k);
        switch (k) { case COREWEBVIEW2_PERMISSION_KIND_MICROPHONE: case COREWEBVIEW2_PERMISSION_KIND_CLIPBOARD_READ: case COREWEBVIEW2_PERMISSION_KIND_NOTIFICATIONS: case COREWEBVIEW2_PERMISSION_KIND_MULTIPLE_AUTOMATIC_DOWNLOADS: case COREWEBVIEW2_PERMISSION_KIND_AUTOPLAY: case COREWEBVIEW2_PERMISSION_KIND_FILE_READ_WRITE: e->put_State(COREWEBVIEW2_PERMISSION_STATE_ALLOW); break; default: break; } return S_OK; }).Get(), &t);
    ComPtr<ICoreWebView2_11> x11; if (SUCCEEDED(x->QueryInterface(IID_PPV_ARGS(&x11)))) x11->add_ContextMenuRequested(Callback<ICoreWebView2ContextMenuRequestedEventHandler>([](ICoreWebView2*, ICoreWebView2ContextMenuRequestedEventArgs* e) -> HRESULT {      // entries that would send text to Microsoft
        ComPtr<ICoreWebView2ContextMenuItemCollection> l; UINT32 n = 0; e->get_MenuItems(&l); l->get_Count(&n);
        for (UINT32 i = n; i-- > 0;) { ComPtr<ICoreWebView2ContextMenuItem> m; l->GetValueAtIndex(i, &m); LPWSTR p = nullptr; m->get_Name(&p); auto k = taken(p); for (auto q : { L"webSearch", L"webCapture", L"createQrCode", L"share", L"sendTabToSelf", L"readAloud", L"translate", L"copyLinkToHighlight", L"openInImmersiveReader" }) if (k == q) { l->RemoveValueAtIndex(i); break; } } return S_OK; }).Get(), &t);
}

// Something of ours in a window of its own (a picture, a page that was made); everything else goes to the person's browser.
struct Extra { Page* page; std::shared_ptr<bool> alive; ComPtr<ICoreWebView2Controller> ctl; };
static LRESULT CALLBACK extra_proc(HWND h, UINT m, WPARAM a, LPARAM b) {
    auto x = reinterpret_cast<Extra*>(GetWindowLongPtrW(h, GWLP_USERDATA));
    if (x && m == WM_SIZE && x->ctl) { RECT r; GetClientRect(h, &r); x->ctl->put_Bounds(r); }
    if (x && m == WM_NCDESTROY) { if (*x->alive) { auto& l = x->page->more; for (size_t i = 0; i < l.size(); i++) if (l[i] == h) { l.erase(l.begin() + i); break; } } if (x->ctl) x->ctl->Close(); SetWindowLongPtrW(h, GWLP_USERDATA, 0); delete x; }
    return DefWindowProcW(h, m, a, b);
}
HRESULT Page::new_window(ICoreWebView2NewWindowRequestedEventArgs* e) {
    LPWSTR p = nullptr; e->get_Uri(&p); auto u = taken(p); BOOL user = FALSE; e->get_IsUserInitiated(&user); if (!u.empty() && u != L"about:blank" && !begins(u, L"blob:") && !ours(u)) { e->put_Handled(TRUE); if (user) outside(u); return S_OK; }
    static bool known = false; auto inst = GetModuleHandleW(nullptr); if (!known) { WNDCLASSEXW k{ sizeof k }; k.lpfnWndProc = extra_proc; k.hInstance = inst; k.hCursor = LoadCursorW(nullptr, IDC_ARROW); k.hIcon = LoadIconW(inst, MAKEINTRESOURCEW(1)); k.lpszClassName = L"KryoSuite.Extra"; known = RegisterClassExW(&k) != 0; }
    ComPtr<ICoreWebView2WindowFeatures> f; BOOL sized = FALSE; UINT32 fw = 0, fh = 0; if (SUCCEEDED(e->get_WindowFeatures(&f))) { f->get_HasSize(&sized); f->get_Width(&fw); f->get_Height(&fh); }
    RECT o; GetWindowRect(a.w, &o); MONITORINFO i{ sizeof i }; GetMonitorInfoW(MonitorFromWindow(a.w, MONITOR_DEFAULTTONEAREST), &i); auto& s = i.rcWork; int w = min((o.right - o.left) * 4 / 5, s.right - s.left), h = min((o.bottom - o.top) * 9 / 10, s.bottom - s.top);
    if (sized) { RECT r{ 0, 0, static_cast<LONG>(max(300u, fw)), static_cast<LONG>(max(200u, fh)) }; AdjustWindowRectExForDpi(&r, WS_OVERLAPPEDWINDOW, FALSE, 0, GetDpiForWindow(a.w)); w = min(r.right - r.left, s.right - s.left); h = min(r.bottom - r.top, s.bottom - s.top); }
    HWND n = CreateWindowExW(0, L"KryoSuite.Extra", L"KryoSuite", WS_OVERLAPPEDWINDOW, s.left + (s.right - s.left - w) / 2, s.top + (s.bottom - s.top - h) / 2, w, h, nullptr, nullptr, inst, nullptr); if (!n) { e->put_Handled(TRUE); return S_OK; }
    auto x = new Extra{ this, alive, nullptr }; SetWindowLongPtrW(n, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(x)); more.push_back(n); ShowWindow(n, SW_SHOW); ComPtr<ICoreWebView2Deferral> wait; e->GetDeferral(&wait); ComPtr<ICoreWebView2NewWindowRequestedEventArgs> keep = e; auto live = alive;
    HRESULT r = env->CreateCoreWebView2Controller(n, Callback<ICoreWebView2CreateCoreWebView2ControllerCompletedHandler>([this, live, n, keep, wait](HRESULT q, ICoreWebView2Controller* c) -> HRESULT {
        keep->put_Handled(TRUE); auto y = IsWindow(n) ? reinterpret_cast<Extra*>(GetWindowLongPtrW(n, GWLP_USERDATA)) : nullptr;
        if (!*live || FAILED(q) || !c || !y) { if (c) c->Close(); if (y) DestroyWindow(n); wait->Complete(); return S_OK; }
        y->ctl = c; RECT b; GetClientRect(n, &b); c->put_Bounds(b); ComPtr<ICoreWebView2> v; c->get_CoreWebView2(&v); rules(v.Get()); keep->put_NewWindow(v.Get()); EventRegistrationToken t;
        v->add_WindowCloseRequested(Callback<ICoreWebView2WindowCloseRequestedEventHandler>([n](ICoreWebView2*, IUnknown*) -> HRESULT { PostMessageW(n, WM_CLOSE, 0, 0); return S_OK; }).Get(), &t);
        v->add_DocumentTitleChanged(Callback<ICoreWebView2DocumentTitleChangedEventHandler>([n](ICoreWebView2* k, IUnknown*) -> HRESULT { LPWSTR s = nullptr; k->get_DocumentTitle(&s); SetWindowTextW(n, taken(s).c_str()); return S_OK; }).Get(), &t);
        wait->Complete(); return S_OK; }).Get());
    if (FAILED(r)) { e->put_Handled(TRUE); DestroyWindow(n); wait->Complete(); } return S_OK;
}

void Page::message(const std::wstring& m) {
    JsonObject j{ nullptr }; if (!JsonObject::TryParse(m, j)) return;
    try {
        auto is = j.GetNamedString(L"is", L""); if (is == L"ready") a.hand(); else if (is == L"taken") { bool lost = !j.GetNamedBoolean(L"kept", true) && a.keep_typed(); a.reveal(); if (lost) a.post([this] { MessageBoxW(a.w, L"What you typed is on the clipboard. Press Ctrl+V to put it in.", L"KryoSuite", MB_OK | MB_ICONINFORMATION); }); }
        else if (is == L"look") { auto c = [&](const wchar_t* k) { auto l = j.GetNamedArray(k); return RGB(static_cast<int>(l.GetNumberAt(0)) & 255, static_cast<int>(l.GetNumberAt(1)) & 255, static_cast<int>(l.GetNumberAt(2)) & 255); }; a.look(c(L"top"), c(L"all")); }
    } catch (const winrt::hresult_error&) {}
}
void Page::hand_over(const std::wstring& text, bool send) { JsonObject j; j.SetNamedValue(L"text", JsonValue::CreateStringValue(text)); j.SetNamedValue(L"send", JsonValue::CreateBooleanValue(send)); if (!web || FAILED(web->PostWebMessageAsJson(j.Stringify().c_str()))) a.reveal(); }
void Page::go() { if (!web || !able || !a.ready) return; origin = L"http://127.0.0.1:" + std::to_wstring(a.at.app); web->Navigate((origin + (a.at.first_install ? L"/" : L"/next")).c_str()); }
// Until the page is ready it waits below the visible part, in its full size: the start picture stays to be seen.
void Page::place() { if (!ctl) return; RECT r; GetClientRect(a.w, &r); if (!a.shown) OffsetRect(&r, 0, r.bottom + 10); if (r.right > r.left && r.bottom > r.top) ctl->put_Bounds(r); }
void Page::focus() { if (ctl) ctl->MoveFocus(COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC); }
void Page::minimised(bool on) { ComPtr<ICoreWebView2_19> x; if (web && SUCCEEDED(web.As(&x))) x->put_MemoryUsageTargetLevel(on ? COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_LOW : COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_NORMAL); }
// The browser part crashed: the page is loaded again, the answer goes on in the server. More than three times in a minute = the person is asked.
void Page::failed(COREWEBVIEW2_PROCESS_FAILED_KIND k) {
    if (k != COREWEBVIEW2_PROCESS_FAILED_KIND_BROWSER_PROCESS_EXITED && k != COREWEBVIEW2_PROCESS_FAILED_KIND_RENDER_PROCESS_EXITED) return; ULONGLONG now = GetTickCount64(); falls = now - fell < 60000 ? falls + 1 : 1; fell = now; auto live = alive;
    if (falls > 3) { a.post([this, live] { if (*live) a.trouble(L"The page stopped several times."); }); return; }
    a.later(300, [this, live, k] { if (!*live) return; if (k == COREWEBVIEW2_PROCESS_FAILED_KIND_RENDER_PROCESS_EXITED) { web->Reload(); return; } able = false; for (HWND h : std::vector<HWND>(more)) DestroyWindow(h); web.Reset(); if (ctl) ctl->Close(); ctl.Reset(); env.Reset(); make(); });
}
