// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// The beginning: one KryoSuite window per folder.
#include "app.h"
#include <shobjidl.h>
#include <winrt/base.h>

// Tells the KryoSuite of this folder that is open already. false = there is none.
static bool tell(const Places& at, int what) {
    HWND h = FindWindowW(at.window_class().c_str(), nullptr); if (!h) return false;
    DWORD id = 0; GetWindowThreadProcessId(h, &id); AllowSetForegroundWindow(id); return PostMessageW(h, show_message(), static_cast<WPARAM>(what), 0) != 0;
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE, PWSTR line, int) {
    winrt::init_apartment(winrt::apartment_type::single_threaded); auto said = [line](const wchar_t* w) { return wcsstr(line, w) != nullptr; }; const bool if_none = said(L"--if-none"), tray = said(L"--tray"), end = said(L"--end");
    if (tray) SetEnvironmentVariableW(L"KRYOSUITE_CONFIG", nullptr); Places at = Places::find();
    if (end) { for (int i = 0; i < 80 && tell(at, 3); i++) Sleep(100); return 0; }
    if (!at.first_install && (!at.fine || !at.done)) { if (!if_none && !tray) if (HANDLE p = start_python(at, L"\"" + join(at.root, L"setup\\start.py") + L"\"")) CloseHandle(p); return 0; }      // not set up yet: start.py knows what to do and say
    SetCurrentProcessExplicitAppUserModelID(L"KryoSuite.App"); HANDLE one = CreateMutexW(nullptr, FALSE, (L"Local\\KryoSuiteWindow" + at.tag).c_str()); if (!one) return 1;
    for (int i = 0; ; i++) { DWORD r = WaitForSingleObject(one, 100); if (r == WAIT_OBJECT_0 || r == WAIT_ABANDONED) break; if (tell(at, tray ? 2 : if_none ? 1 : 0) || i > 450) { CloseHandle(one); return 0; } }      // it is open: that one shows itself. Just ending: up to 45 seconds
    App* a = new App(at); int r = a->run(inst, !tray, tray);      // not given back: work beside the window may still look at it, the end of the program frees everything
    ReleaseMutex(one); CloseHandle(one); return r;
}
