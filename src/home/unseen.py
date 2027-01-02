# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""unseen.py - nobody sees KryoSuite's window: nothing is drawn. The window is minimised, wholly covered, or the screen is locked.
The part from Microsoft that shows the page isn't told about that by itself, so the moving background went on for a minute and kept a small graphics chip at full load. Answers, downloads, notices and sounds go on.
Looks only at place and state of windows. No names of other programs, no titles, no pictures, nothing is written down."""
import ctypes
import ctypes.wintypes as w
import hashlib
import os
import threading
import time

K = None
NOW = {"seen": True, "t": 0.0}
U = ctypes.WinDLL("user32"); D = ctypes.WinDLL("dwmapi")
U.GetPropW.argtypes = [w.HWND, w.LPCWSTR]; U.GetPropW.restype = w.HANDLE
MARK = "KryoSuite" + hashlib.sha256(os.path.dirname(os.path.abspath(__file__)).lower().encode()).hexdigest()[:16]          # the window program puts it on its window (as in leave.py)
for f in (U.IsWindowVisible, U.IsIconic):
    f.argtypes = [w.HWND]
U.GetWindowLongW.argtypes = [w.HWND, ctypes.c_int]
U.OpenInputDesktop.restype = w.HANDLE; U.CloseDesktop.argtypes = [w.HANDLE]
U.GetUserObjectInformationW.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD)]
D.DwmGetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]


def start(k):
    global K
    K = k
    threading.Thread(target=_watch, daemon=True).start()


def _frame(h):
    r = w.RECT()
    return (r.left, r.top, r.right, r.bottom) if D.DwmGetWindowAttribute(h, 9, ctypes.byref(r), ctypes.sizeof(r)) == 0 else None


def locked():
    h = U.OpenInputDesktop(0, False, 1)
    if not h:
        return True
    try:
        b, n = ctypes.create_unicode_buffer(64), w.DWORD()
        return bool(U.GetUserObjectInformationW(h, 2, b, 128, ctypes.byref(n))) and b.value.lower() != "default"
    finally:
        U.CloseDesktop(h)


def windows():
    """From the front to the back: [(ours, minimised, frame, lets see through)]"""
    out = []

    @ctypes.WINFUNCTYPE(ctypes.c_int, w.HWND, w.LPARAM)
    def each(h, _):
        if U.IsWindowVisible(h):
            off = w.DWORD(); D.DwmGetWindowAttribute(h, 14, ctypes.byref(off), 4); mine = bool(U.GetPropW(h, MARK))
            if mine or not off.value:          # on another virtual desktop it is "off", too: nobody sees it there
                out.append((mine, bool(mine and off.value) or bool(U.IsIconic(h)), _frame(h), bool(U.GetWindowLongW(h, -20) & 0x80020)))
        return 1
    U.EnumWindows(each, 0)
    return out


def shown(rows):
    """Can anybody see one of our windows? None of ours there = yes: then it isn't ours to say."""
    above, ours = [], False
    for mine, small, f, clear in rows:
        if mine:
            ours = True
            if not small and f and not any(a[0] <= f[0] and a[1] <= f[1] and a[2] >= f[2] and a[3] >= f[3] for a in above):
                return True
        elif not small and f and not clear and f[2] - f[0] > 200:
            above.append(f)
    return not ours


def look():
    rows = windows()
    return not any(r[0] for r in rows) or not locked() and shown(rows)


def _watch():
    wrong = 0
    while not K.state.get("quitting"):
        time.sleep(.5 if K.BUS["subs"] else 3)
        try:
            s = look(); wrong = 0
        except Exception as e:          # not sure = it is seen
            s, wrong = True, wrong + 1
            if wrong == 1:
                K.log("is the window seen: %s" % type(e).__name__)
        if s != NOW["seen"] or not s and time.time() - NOW["t"] > 10:          # said again now and then: the page may be new
            NOW.update(seen=s, t=time.time()); K.publish("seen", {"on": s})
