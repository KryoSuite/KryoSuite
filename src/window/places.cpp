// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// Where KryoSuite's files are, and what the window remembers.
#include "app.h"
#include <bcrypt.h>
#include <cstdio>
#include <cstdlib>
#include <winrt/Windows.Data.Json.h>
#include <winrt/Windows.Foundation.Collections.h>
using namespace winrt::Windows::Data::Json;

std::wstring wide(const std::string& s) {
    int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), nullptr, 0); std::wstring w(n, L'\0'); MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), w.data(), n); return w;
}
std::string utf8(const std::wstring& s) {
    int n = WideCharToMultiByte(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), nullptr, 0, nullptr, nullptr); std::string r(n, '\0'); WideCharToMultiByte(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), r.data(), n, nullptr, nullptr); return r;
}
std::string read_file(const std::wstring& path) {
    HANDLE f = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, 0, nullptr); if (f == INVALID_HANDLE_VALUE) return "";
    std::string r; char b[8192]; DWORD n; while (r.size() < (8u << 20) && ReadFile(f, b, sizeof b, &n, nullptr) && n) r.append(b, n);
    CloseHandle(f); if (r.compare(0, 3, "\xEF\xBB\xBF") == 0) r.erase(0, 3); return r;
}
std::wstring join(const std::wstring& a, const wchar_t* b) { return a.empty() || a.back() == L'\\' ? a + b : a + L"\\" + b; }
std::wstring folder_of(const std::wstring& p) { size_t i = p.find_last_of(L'\\'); if (i == std::wstring::npos) return L""; return i == 2 && p.size() > 3 ? p.substr(0, 3) : i == 2 ? L"" : p.substr(0, i); }

static bool is_file(const std::wstring& p) { DWORD a = GetFileAttributesW(p.c_str()); return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY); }
static std::wstring variable(const wchar_t* n) { wchar_t b[32768]; DWORD l = GetEnvironmentVariableW(n, b, 32768); return l && l < 32768 ? std::wstring(b, l) : L""; }
static std::wstring whole(const std::wstring& base, const std::wstring& p) {
    wchar_t x[32768]; DWORD n = ExpandEnvironmentStringsW(p.c_str(), x, 32768); std::wstring q = n && n <= 32768 ? x : p; if (q.size() < 2 || (q[1] != L':' && q[0] != L'\\')) q = join(base, q.c_str());
    wchar_t f[32768]; n = GetFullPathNameW(q.c_str(), 32768, f, nullptr); return n && n < 32768 ? f : q;
}
// The first 16 signs of the SHA-256 of the folder's name in small letters: a name of its own for every KryoSuite folder on this PC (the same in leave.py and opener.py).
static std::wstring mark(const std::wstring& home) {
    int n = LCMapStringEx(LOCALE_NAME_INVARIANT, LCMAP_LOWERCASE, home.c_str(), static_cast<int>(home.size()), nullptr, 0, nullptr, nullptr, 0); std::wstring l(n, L'\0'); LCMapStringEx(LOCALE_NAME_INVARIANT, LCMAP_LOWERCASE, home.c_str(), static_cast<int>(home.size()), l.data(), n, nullptr, nullptr, 0);
    std::string u = utf8(l); UCHAR h[32]; BCryptHash(BCRYPT_SHA256_ALG_HANDLE, nullptr, 0, reinterpret_cast<PUCHAR>(u.data()), static_cast<ULONG>(u.size()), h, 32); wchar_t t[17]; for (int i = 0; i < 8; i++) swprintf_s(t + i * 2, 3, L"%02x", h[i]); return t;
}

Places Places::find() {
    Places p; wchar_t me[32768]; GetModuleFileNameW(nullptr, me, 32768); p.home = folder_of(folder_of(me)); p.tag = mark(p.home);
    std::wstring f = variable(L"KRYOSUITE_CONFIG"), first = variable(L"KRYOSUITE_FIRST");
    if (first.empty() && f.empty()) for (auto d = p.home; !d.empty(); d = folder_of(d)) if (is_file(join(d, L"kryosuite.json"))) { f = join(d, L"kryosuite.json"); break; }
    const std::wstring end = L"\\stack\\home"; auto up = folder_of(folder_of(p.home)); if (up.empty()) up = p.home;
    p.first_install = !first.empty() || (f.empty() && p.home.size() > end.size() && _wcsicmp(p.home.c_str() + p.home.size() - end.size(), end.c_str()) == 0);
    if (p.first_install) { p.root = first.empty() ? up : first; p.data = join(p.root, L"KryoSuite"); p.python = join(p.root, L"comfyui\\ComfyUI_windows_portable\\python_embeded\\pythonw.exe"); p.done = true; }
    else { p.settings = f.empty() ? join(up, L"kryosuite.json") : whole(L"", f); p.root = folder_of(p.settings); p.python = join(up, L"runtime\\python\\pythonw.exe"); p.data = join(p.root, L"data"); p.fine = p.reread(); }
    return p;
}
// false = the settings file isn't there, is held by another program or damaged: start.py then says so or opens the setup.
bool Places::reread() {
    if (first_install) return true;
    for (int i = 0; i < 10; i++) {
        if (!is_file(settings)) return false;
        try {
            JsonObject j{ nullptr }; if (!JsonObject::TryParse(wide(read_file(settings)), j)) { Sleep(100); continue; }
            done = false; setting_up = j.GetNamedBoolean(L"setting_up", false);
            if (j.HasKey(L"ports") && j.Lookup(L"ports").ValueType() == JsonValueType::Object) app = static_cast<int>(j.GetNamedObject(L"ports").GetNamedNumber(L"app", app));
            if (j.HasKey(L"setup") && j.Lookup(L"setup").ValueType() == JsonValueType::Object) done = j.GetNamedObject(L"setup").GetNamedBoolean(L"done", false);
            if (j.HasKey(L"data") && j.Lookup(L"data").ValueType() == JsonValueType::String && !j.GetNamedString(L"data").empty()) data = whole(root, std::wstring(j.GetNamedString(L"data")));
            return true;
        } catch (const winrt::hresult_error&) { Sleep(100); }
    }
    return false;
}

Memo::Memo(const std::wstring& folder) : file(join(folder, L"window.txt")) {
    std::string t = read_file(file); size_t i = 0;
    while (i < t.size()) { size_t e = t.find('\n', i); if (e == std::string::npos) e = t.size(); std::string l = t.substr(i, e - i); if (!l.empty() && l.back() == '\r') l.pop_back(); size_t q = l.find('='); if (q != std::string::npos && q) d[l.substr(0, q)] = l.substr(q + 1); i = e + 1; }
}
std::string Memo::text(const char* k) const { auto i = d.find(k); return i == d.end() ? "" : i->second; }
double Memo::number(const char* k, double other) const { auto t = text(k); char* e = nullptr; double v = strtod(t.c_str(), &e); return !t.empty() && e && !*e && v > -1e6 && v < 1e6 ? v : other; }
COLORREF Memo::colour(const char* k, COLORREF other) const { auto t = text(k); char* e = nullptr; unsigned long v = strtoul(t.c_str(), &e, 16); return t.size() == 6 && e && !*e ? RGB(v >> 16 & 255, v >> 8 & 255, v & 255) : other; }
void Memo::set(const char* k, double v) { char b[40]; sprintf_s(b, "%.3f", v); std::string t = b; while (t.back() == '0') t.pop_back(); if (t.back() == '.') t.pop_back(); d[k] = t; }
void Memo::set_colour(const char* k, COLORREF c) { char b[8]; sprintf_s(b, "%02X%02X%02X", GetRValue(c), GetGValue(c), GetBValue(c)); d[k] = b; }
void Memo::save() const {
    std::string t; for (auto& x : d) t += x.first + "=" + x.second + "\r\n"; std::wstring n = file + L".new"; HANDLE f = CreateFileW(n.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, 0, nullptr); if (f == INVALID_HANDLE_VALUE) return;
    DWORD w = 0; bool ok = WriteFile(f, t.data(), static_cast<DWORD>(t.size()), &w, nullptr) && w == t.size(); CloseHandle(f); if (ok) MoveFileExW(n.c_str(), file.c_str(), MOVEFILE_REPLACE_EXISTING);
}
