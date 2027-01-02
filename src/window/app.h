// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// KryoSuite.exe 3.0: KryoSuite's window and the icon beside the clock. One job: show the window, start KryoSuite's server once, close.
// Native C++ with Windows' documented functions and Microsoft's WebView2. It talks only to KryoSuite's own server on this PC and ends no program.
//   (nothing)  open, or bring the open window to the front      --if-none  open only when no window is on the screen
//   --tray     only the icon (the setup is over)                --end      close window and icon, the server stays (the setup asks this before an update)
#pragma once
#include <windows.h>
#include <functional>
#include <map>
#include <memory>
#include <string>
#include <vector>
#include <wrl.h>
#include "WebView2.h"

std::wstring wide(const std::string& s);
std::string utf8(const std::wstring& s);
std::string read_file(const std::wstring& path);             // "" = not there
std::wstring join(const std::wstring& a, const wchar_t* b);
std::wstring folder_of(const std::wstring& path);

// Where everything is: the same rules as places.py.
struct Places {
    std::wstring home, root, data, python, settings, tag; std::string who;      // who: which run of the server answered last
    int app = 8200;
    bool first_install = false, done = false, fine = true, setting_up = false;
    static Places find();
    bool reread();
    std::wstring own() const { return join(data, L"window-profile\\own"); }
    std::wstring window_class() const { return L"KryoSuite.Window." + tag; }
};

// What the window remembers: place, size, zoom, colours, how long the last start took. Plain lines in window.txt.
class Memo {
    std::wstring file; std::map<std::string, std::string> d;
public:
    explicit Memo(const std::wstring& folder);
    std::string text(const char* k) const; double number(const char* k, double other) const; COLORREF colour(const char* k, COLORREF other) const;
    void set(const char* k, const std::string& v) { d[k] = v; } void set(const char* k, double v); void set_colour(const char* k, COLORREF c);
    void save() const;
};

// KryoSuite's server.
struct Reply { int status = 0; std::string body; };
Reply ask_server(int port, const wchar_t* path, const char* json = nullptr, int connect_ms = 1000, int wait_ms = 10000);      // json = send it, else only read
bool find_server(Places& at);                                 // is OUR server answering? sets the port
HANDLE start_python(const Places& at, const std::wstring& arguments);
std::wstring reach_server(Places& at, const std::function<void(const wchar_t*)>& note);       // "" = it answers; "-" = it has said itself what is wrong; else a sentence

class App;
// The page inside the window.
class Page {
    App& a; Microsoft::WRL::ComPtr<ICoreWebView2Environment> env; Microsoft::WRL::ComPtr<ICoreWebView2Controller> ctl; Microsoft::WRL::ComPtr<ICoreWebView2> web;
    std::wstring origin; bool able = false; int tries = 0, falls = 0; ULONGLONG fell = 0; std::shared_ptr<bool> alive = std::make_shared<bool>(true);
    HRESULT made(HRESULT r, ICoreWebView2Controller* c); void rules(ICoreWebView2* w); bool ours(const std::wstring& u) const; void message(const std::wstring& m); void failed(COREWEBVIEW2_PROCESS_FAILED_KIND k); HRESULT new_window(ICoreWebView2NewWindowRequestedEventArgs* e);
public:
    explicit Page(App& app) : a(app) {} ~Page();
    static std::wstring version();                             // "" = WebView2 isn't on this PC
    void make(); void go(); void place(); void focus(); void minimised(bool on); void hand_over(const std::wstring& text, bool send);
    std::vector<HWND> more;                                    // further windows of ours
};

class App {
public:
    Places at; std::string served; Memo memo; HWND w = nullptr, box = nullptr, again = nullptr; std::unique_ptr<Page> page;
    bool shown = false, ready = false, sent = false, full = false, handing = false;
    App(const Places& p) : at(p), memo(p.own()) {}
    int run(HINSTANCE h, bool window, bool icon);
    void post(std::function<void()> f); void later(int ms, std::function<void()> f); void work(std::function<void()> f);
    void open(); void close_window(); void leave(); void reveal(); void hand(); void trouble(const std::wstring& why); void ask_browser(const std::wstring& why); bool keep_typed(); void missing(); void look(COLORREF top, COLORREF all); void full_screen(bool on); void title(const std::wstring& t);
    std::wstring typed() const; COLORREF back = RGB(22, 24, 30);
private:
    HINSTANCE inst = nullptr; HFONT letters = nullptr; HBRUSH box_brush = nullptr; UINT dpi = 96; RECT normal{}, bar{}; WINDOWPLACEMENT before{ sizeof before }; COLORREF fore = 0; bool working = false, bad = false, tray_on = false, opened = false, leaving = false, asking = false; ULONGLONG born = 0; double took = 10;
    std::wstring line, small_line, note; UINT next_timer = 100; std::map<UINT_PTR, std::function<void()>> timers; bool has_pip = false; std::vector<std::pair<std::string, std::wstring>> modes; HICON icon_small = nullptr;
    static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM a, LPARAM b); static LRESULT CALLBACK typing(HWND h, UINT m, WPARAM a, LPARAM b, UINT_PTR id, DWORD_PTR me);
    LRESULT on(UINT m, WPARAM a, LPARAM b); void heard(int what); void paint(); void arrange(); void place_window(); void keep(); void colours(); void title_bar(COLORREF c); void beat(); void begin(); void say(const std::wstring& head, const std::wstring& more);
    int px(double v) const { return static_cast<int>(v * dpi / 96 + .5); }
    void tray(); void menu(); void order(const wchar_t* path, const std::string& json, const wchar_t* told); void balloon(const wchar_t* t); void unsure() { MessageBoxW(w, L"KryoSuite's server didn't answer and may still be running. Please open KryoSuite again and press Exit there.", L"KryoSuite", MB_OK | MB_ICONINFORMATION); }
    void quit(bool now); bool after = false;                    // after: Quit was chosen while the server was still starting
};
constexpr UINT WM_DO = WM_APP + 1, WM_TRAY = WM_APP + 2;
UINT show_message();                                           // the one message a second KryoSuite.exe, the setup and the server send: 0 show, 1 only when hidden, 2 icon, 3 close
