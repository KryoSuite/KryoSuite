// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// KryoSuite's server: is it there, is it really ours, start it once. Only 127.0.0.1, through WinHTTP.
#include "app.h"
#include <bcrypt.h>
#include <winhttp.h>
#include <winrt/Windows.Data.Json.h>
#include <winrt/Windows.Foundation.Collections.h>
using namespace winrt::Windows::Data::Json;

Reply ask_server(int port, const wchar_t* path, const char* json, int connect_ms, int wait_ms) {
    Reply r; HINTERNET s = WinHttpOpen(L"KryoSuite window", WINHTTP_ACCESS_TYPE_NO_PROXY, nullptr, nullptr, 0), c = nullptr, q = nullptr;
    if (s && WinHttpSetTimeouts(s, 1000, connect_ms, wait_ms, wait_ms) && (c = WinHttpConnect(s, L"127.0.0.1", static_cast<INTERNET_PORT>(port), 0)) && (q = WinHttpOpenRequest(c, json ? L"POST" : L"GET", path, nullptr, nullptr, nullptr, 0))) {
        DWORD n = json ? static_cast<DWORD>(strlen(json)) : 0, code = 0, size = sizeof code; DWORD off = WINHTTP_DISABLE_REDIRECTS; WinHttpSetOption(q, WINHTTP_OPTION_DISABLE_FEATURE, &off, sizeof off);
        if (WinHttpSendRequest(q, json ? L"Content-Type: application/json" : nullptr, json ? static_cast<DWORD>(-1) : 0, const_cast<char*>(json), n, n, 0) && WinHttpReceiveResponse(q, nullptr)) {
            WinHttpQueryHeaders(q, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, nullptr, &code, &size, nullptr); r.status = static_cast<int>(code); char b[8192];
            while (r.body.size() < (1u << 20) && WinHttpReadData(q, b, sizeof b, &n) && n) r.body.append(b, n);
        }
    }
    if (q) WinHttpCloseHandle(q); if (c) WinHttpCloseHandle(c); if (s) WinHttpCloseHandle(s); return r;
}

static std::string hex(const UCHAR* b, int n) { std::string s; for (int i = 0; i < n; i++) { const char* h = "0123456789abcdef"; s += h[b[i] >> 4]; s += h[b[i] & 15]; } return s; }

// The server writes app.json when it really listens: its port and a word to prove itself with. It gets a random word and must give back the right check value; another program that has the port can't. Nothing else is sent before that.
bool find_server(Places& at) {
    try {
        JsonObject j{ nullptr }; if (!JsonObject::TryParse(wide(read_file(join(at.data, L"run\\app.json"))), j)) return false;
        std::string key = utf8(std::wstring(j.GetNamedString(L"key", L""))); int id = static_cast<int>(j.GetNamedNumber(L"pid", 0)), port = at.app; if (key.empty() || !id) return false;
        if (j.HasKey(L"ports") && j.Lookup(L"ports").ValueType() == JsonValueType::Object) port = static_cast<int>(j.GetNamedObject(L"ports").GetNamedNumber(L"app", port));
        UCHAR rnd[16], sum[32]; if (BCryptGenRandom(nullptr, rnd, 16, BCRYPT_USE_SYSTEM_PREFERRED_RNG) < 0) return false; std::string word = hex(rnd, 16), all = word + ":" + std::to_string(id) + ":" + std::to_string(port);
        Reply r = ask_server(port, wide("/api/hello?n=" + word).c_str(), nullptr, 300, 3000); if (r.status != 200) return false;
        if (BCryptHash(BCRYPT_HMAC_SHA256_ALG_HANDLE, reinterpret_cast<PUCHAR>(key.data()), static_cast<ULONG>(key.size()), reinterpret_cast<PUCHAR>(all.data()), static_cast<ULONG>(all.size()), sum, 32) < 0) return false;
        while (!r.body.empty() && isspace(static_cast<unsigned char>(r.body.back()))) r.body.pop_back(); if (r.body != hex(sum, 32)) return false;
        at.app = port; at.who = std::to_string(id) + key; return true;
    } catch (const winrt::hresult_error&) { return false; }
}

HANDLE start_python(const Places& at, const std::wstring& arguments) {
    SetEnvironmentVariableW(L"KRYOSUITE_BOX", L"1");      // a person opened it: a problem at the start is said in a box
    std::wstring line = L"\"" + at.python + L"\" " + arguments; STARTUPINFOW s{ sizeof s }; PROCESS_INFORMATION p{};
    if (!CreateProcessW(at.python.c_str(), line.data(), nullptr, nullptr, FALSE, 0, nullptr, (at.first_install ? at.home : at.root).c_str(), &s, &p)) return nullptr;
    CloseHandle(p.hThread); return p.hProcess;
}

static bool leaving(const Places& at) { HANDLE m = OpenMutexW(SYNCHRONIZE, FALSE, (L"Local\\KryoSuiteQuit" + at.tag).c_str()); if (m) CloseHandle(m); return m != nullptr; }

// Runs beside the window.
std::wstring reach_server(Places& at, const std::function<void(const wchar_t*)>& note) {
    for (int i = 0; i < 90 && leaving(at); i++) { note(L"Closing the last one first"); Sleep(500); } note(L"");      // Exit was pressed a moment ago
    if (find_server(at)) return L""; at.reread(); if (find_server(at)) return L"";
    if (at.setting_up) { for (int i = 0; i < 100; i++) { Sleep(200); if (find_server(at)) return L""; } return L"The setup doesn't answer. Please close this window and double-click the setup file again."; }      // while the setup runs, only the setup answers here: KryoSuite isn't started beside it
    HANDLE p = start_python(at, L"-I \"" + join(at.home, L"home_server.py") + L"\""); if (!p) return L"A file of KryoSuite is missing. Double-click the setup file again and choose Repair. Your chats and settings stay.";
    ULONGLONG until = 0; const ULONGLONG began = GetTickCount64(); std::wstring why;
    while (true) {
        if (find_server(at)) break; DWORD code = 0; if (!until && GetTickCount64() - began > 240000) { why = L"It is taking unusually long. It may still be starting: please try again in a moment."; break; }
        if (!until && WaitForSingleObject(p, 40) == WAIT_OBJECT_0) {
            GetExitCodeProcess(p, &code); if (code == 75) { why = L"-"; break; }                                       // it has said itself what is wrong
            if (code != 0 && code != 76) { why = L"Please try again in a moment. If that doesn't help, double-click the setup file again and choose Repair. Your chats and settings stay."; break; }
            until = GetTickCount64() + 15000; at.reread();                                                             // 76: it runs already with these chats
        } else if (until) { if (GetTickCount64() > until) { why = L"KryoSuite is running but doesn't answer right now. Your chats are saved. Please try again in a moment."; break; } Sleep(100); }
    }
    CloseHandle(p); return why;
}
