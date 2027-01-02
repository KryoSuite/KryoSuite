# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""The warning for "Developer mode: no limits". KryoSuite draws this window itself instead of the page: a page, a model or a program can ask for it, but a click in it
only counts when Windows says it came from a real mouse, finger or keyboard (GetCurrentInputMessageSource). Clicks and keys sent by programs, KryoSuite's own PC control included, do nothing here."""
import ctypes as C, struct, time, zlib
from ctypes import wintypes as T

TITLE = "DEVELOPER: NO LIMITS"
TEXT = [("p", "The AI can do anything on this PC that you can do, without asking you first:"),
        ("li", "change, overwrite and permanently delete files, also outside the project"),
        ("li", "run any command and any program, install and remove software, change settings"),
        ("li", "use the internet, so files or parts of your chats can leave this PC"),
        ("li", "close other programs, even with unsaved work"),
        ("p", "The AI makes mistakes. A web page or a file it reads can also trick it into doing harm. KryoSuite can't undo what happens here."),
        ("p", "You don't need this for normal work. Leave it off unless you understand exactly what it does."),
        ("p", "Before you turn it on:"),
        ("li", "Back up everything that matters to you."),
        ("li", "For stress tests, security tests and looking for weak spots, use a separate PC or a virtual machine without personal files. Never your everyday PC.")]
RISK, FOLDERS = "I understand the risks. What happens is my responsibility.", "Also open the folders I have blocked (separate choice)"
WAIT = "Also run the %d step%s already waiting for my yes in this chat (without the tick they are dropped)"
CANCEL, YES = "Cancel", "Turn on: no limits"
ONLY = "Only for this chat: "
PRIVATE = "This chat is private: it doesn't search the web by itself, but commands can use the internet. For web search, untick Private in the chat."
REST = "It ends when you turn it off, or quit KryoSuite at the snowflake next to the clock. Closing the window is not enough."
STILL = "Blocked folders are closed to the AI's own steps, but a program it runs can still get in."
RECORD = "Every step is written down on this PC, in KryoSuite's folder data\\no-limits. The record goes to the trash with its chat."
SHORT = "This chat is private, so only that a step ran is written down, in KryoSuite's folder data\\no-limits. The record goes to the trash with its chat."
REMOTE = "This click came from a remote control. Turn it on at the PC itself."
WIDE, ARM, LONGEST, HARDWARE = 660, 1.5, 600, 1


class Ask:
    """What is ticked and what a click means. No drawing, no Windows: this is what the tests check."""
    def __init__(self, chat, waiting=0, now=time.monotonic, private=False):
        self.private, self.wide, self.remote = private, WIDE, False
        self.chat, self.waiting, self.now, self.shown = " ".join(str(chat).split())[:80], waiting, now, now()
        self.tick, self.focus, self.end = {"risk": False, "folders": False, "run": False}, "cancel", None
        self.keys = ["risk", "folders"] + (["run"] if waiting else []) + ["cancel", "yes"]

    def words(self):
        """The whole warning as text, for screen readers."""
        ticks = [RISK, FOLDERS] + ([WAIT % (self.waiting, "" if self.waiting == 1 else "s")] if self.waiting else [])
        return "\r\n".join([TITLE, ONLY + self.chat + ". " + REST] + [t for _, t in TEXT] + [STILL, SHORT if self.private else RECORD] + ([PRIVATE] if self.private else []) + ["Tick box: " + t for t in ticks] + ["Tab moves, Space or Enter presses, Escape cancels."])

    def here(self):
        k = self.focus
        name = {"risk": RISK, "folders": FOLDERS, "run": "Also run the waiting steps", "cancel": CANCEL + ", button", "yes": YES + ", button" + ("" if self.ready() else ", tick the first box to use it")}[k]
        return (REMOTE + " " if self.remote else "") + name + ((", ticked" if self.tick[k] else ", not ticked") if k in self.tick else "")

    def ready(self):
        return self.tick["risk"] and self.now() - self.shown >= ARM

    def press(self, what, source):
        """source: what Windows says about this very click or key. Cancel takes any; the ticks and the red button only 1 (a real device)."""
        if self.end is not None or what not in self.keys:
            return False
        if source != HARDWARE and what != "cancel":
            self.remote = True
            return False
        self.focus = what
        if what in self.tick:
            self.tick[what] = not self.tick[what]
        elif what == "cancel":
            self.end = {"yes": False}
        elif self.ready():
            self.end = {"yes": True, "ticked": True, "folders": self.tick["folders"], "run": self.tick["run"]}
        else:
            return False
        return True

    def key(self, vk, source, shift=False):
        if vk == 0x1B:
            return self.press("cancel", source)
        if source != HARDWARE and (vk == 0x09 or self.focus != "cancel"):          # nobody else may put the person's Enter on another button
            self.remote = self.remote or vk in (0x09, 0x0D, 0x20)
            return False
        if vk == 0x09:
            self.focus = self.keys[(self.keys.index(self.focus) + (-1 if shift else 1)) % len(self.keys)]
            return True
        return self.press(self.focus, source) if vk in (0x0D, 0x20) else False


# ---------------------------------------------------------------- drawing
class SOURCE(C.Structure):
    _fields_ = [("device", C.c_int), ("origin", C.c_int)]


class PAINT(C.Structure):
    _fields_ = [("hdc", T.HDC), ("erase", T.BOOL), ("rc", T.RECT), ("r", T.BOOL), ("u", T.BOOL), ("b", C.c_byte * 32)]


PROC = C.WINFUNCTYPE(C.c_ssize_t, T.HWND, C.c_uint, C.c_size_t, C.c_ssize_t)


class CLASS(C.Structure):
    _fields_ = [("size", C.c_uint), ("style", C.c_uint), ("proc", PROC), ("a", C.c_int), ("b", C.c_int), ("inst", T.HINSTANCE), ("icon", T.HANDLE), ("cur", T.HANDLE), ("bg", T.HANDLE),
                ("menu", T.LPCWSTR), ("name", T.LPCWSTR), ("small", T.HANDLE)]


def _dlls():
    u, g = C.WinDLL("user32", use_last_error=True), C.WinDLL("gdi32")
    H, I, P = C.c_void_p, C.c_int, C.POINTER
    for f, r, a in ((u.CreateWindowExW, H, [T.DWORD, T.LPCWSTR, T.LPCWSTR, T.DWORD, I, I, I, I, H, H, H, H]), (u.DefWindowProcW, C.c_ssize_t, [H, C.c_uint, C.c_size_t, C.c_ssize_t]),
                    (u.DrawTextW, I, [H, T.LPCWSTR, I, P(T.RECT), C.c_uint]), (u.FillRect, I, [H, P(T.RECT), H]), (u.FrameRect, I, [H, P(T.RECT), H]), (u.BeginPaint, H, [H, P(PAINT)]), (u.EndPaint, I, [H, P(PAINT)]),
                    (u.InvalidateRect, I, [H, H, I]), (u.DestroyWindow, I, [H]), (u.ShowWindow, I, [H, I]), (u.SetForegroundWindow, I, [H]), (u.LoadCursorW, H, [H, H]), (u.GetDC, H, [H]), (u.ReleaseDC, I, [H, H]),
                    (u.SetTimer, C.c_size_t, [H, C.c_size_t, C.c_uint, H]), (u.GetMessageW, I, [H, H, C.c_uint, C.c_uint]), (u.SendMessageW, C.c_ssize_t, [H, C.c_uint, C.c_size_t, C.c_ssize_t]),
                    (u.GetKeyState, C.c_short, [I]), (u.SetWindowTextW, I, [H, T.LPCWSTR]), (u.NotifyWinEvent, None, [T.DWORD, H, C.c_long, C.c_long]), (u.RegisterClassExW, C.c_ushort, [H]), (u.UnregisterClassW, I, [T.LPCWSTR, H]),
                    (g.CreateFontW, H, [I] * 13 + [T.LPCWSTR]), (g.SelectObject, H, [H, H]), (g.DeleteObject, I, [H]), (g.CreateSolidBrush, H, [T.DWORD]), (g.SetTextColor, T.DWORD, [H, T.DWORD]),
                    (g.SetBkMode, I, [H, I]), (g.CreateCompatibleDC, H, [H]), (g.CreateDIBSection, H, [H, H, C.c_uint, P(H), H, T.DWORD]), (g.DeleteDC, I, [H]),
                    (g.BitBlt, I, [H, I, I, I, I, H, I, I, T.DWORD])):
        f.restype, f.argtypes = r, a
    return u, g


rgb = lambda r, g, b: r | g << 8 | b << 16
BACK, INK, SOFT, RED, LINE, GREY = rgb(24, 20, 22), rgb(245, 240, 240), rgb(190, 180, 182), rgb(208, 32, 44), rgb(110, 98, 102), rgb(74, 66, 69)


def draw(u, g, dc, ask, z, real=True):
    """Draws the window (or only measures it) and returns (height, {name: rectangle}). z = size of the screen's letters, 1.0 = 100 %."""
    px, spots, fonts = (lambda n: int(round(n * z))), {}, {}
    def font(size, weight):
        if (size, weight) not in fonts:
            fonts[size, weight] = g.CreateFontW(-px(size), 0, 0, 0, weight, 0, 0, 0, 1, 0, 0, 5, 0, "Segoe UI")
        g.SelectObject(dc, fonts[size, weight])
    def box(r, colour, frame=False):
        if real:
            b = g.CreateSolidBrush(colour); (u.FrameRect if frame else u.FillRect)(dc, C.byref(T.RECT(*r)), b); g.DeleteObject(b)
    def words(t, x, y, w, size=15, weight=400, colour=INK, flags=0x10 | 0x800):        # wraps; & is a letter
        font(size, weight); r = T.RECT(x, y, x + w, y); u.DrawTextW(dc, t, -1, C.byref(r), flags | 0x400); h = r.bottom - r.top
        if real:
            g.SetTextColor(dc, colour); r = T.RECT(x, y, x + w, y + h); u.DrawTextW(dc, t, -1, C.byref(r), flags)
        return h
    g.SetBkMode(dc, 1)
    m, w = px(28), px(ask.wide); full = w - 2 * m
    if real:
        box((0, 0, w, 10000), BACK); box((0, 0, w, px(58)), RED)
    words(TITLE, m, px(14), full, 21, 700); y = px(74)
    y += words(ONLY + "\u201c" + ask.chat + "\u201d. " + REST, m, y, full, 15, 600) + px(10)
    for k, t in TEXT:
        if k == "li":
            words("\u2022", m + px(6), y, px(14)); y += words(t, m + px(22), y, full - px(22)) + px(3)
        else:
            y += px(6); y += words(t, m, y, full) + px(4)
    for t in [STILL, SHORT if ask.private else RECORD] + ([PRIVATE] if ask.private else []):
        y += px(6); y += words(t, m, y, full, 15, 600 if t == PRIVATE else 400) + px(4)
    y += px(8)
    for k, t in (("risk", RISK), ("folders", FOLDERS)) + ((("run", WAIT % (ask.waiting, "" if ask.waiting == 1 else "s")),) if ask.waiting else ()):
        h = max(px(22), words(t, m + px(34), y + px(1), full - px(34), 15, 600)); b = (m, y, m + px(22), y + px(22)); box(b, INK if ask.tick[k] else BACK); box(b, INK, True)
        if ask.tick[k]:
            words("\u2713", m + px(3), y - px(1), px(20), 17, 700, BACK)
        if ask.focus == k:
            box((m - px(5), y - px(5), m + full + px(5), y + h + px(5)), SOFT, True)
        spots[k] = (m, y, m + full, y + h); y += h + px(14)
    y += words(REMOTE, m, y, full, 15, 600, INK if ask.remote else BACK)          # its place is always there, so nothing jumps
    y += px(6); bh, bw = px(42), px(200); on = ask.ready()
    for k, t, x, fill, ink in (("cancel", CANCEL, w - m - 2 * bw - px(12), GREY, INK), ("yes", YES, w - m - bw, RED if on else BACK, INK if on else SOFT)):
        r = (x, y, x + bw, y + bh); box(r, fill); box(r, SOFT if ask.focus == k else LINE, True)
        if ask.focus == k:
            box((x - px(4), y - px(4), x + bw + px(4), y + bh + px(4)), SOFT, True)
        words(t, x, y + px(10), bw, 15, 600, ink, 0x1 | 0x20 | 0x800); spots[k] = r
    g.SelectObject(dc, g.GetStockObject(13))
    for f in fonts.values():
        g.DeleteObject(f)
    return y + bh + px(24), spots


def picture(path, ask, z=1.5):
    """The same window drawn into a PNG, nothing appears on the screen."""
    u, g = _dlls(); dc = g.CreateCompatibleDC(None); g.GetStockObject.restype = C.c_void_p
    h, _ = draw(u, g, dc, ask, z, False); w = int(round(ask.wide * z)); bits = C.c_void_p()
    head = C.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)); bmp = g.CreateDIBSection(None, head, 0, C.byref(bits), None, 0)
    old = g.SelectObject(dc, bmp); draw(u, g, dc, ask, z); g.GdiFlush(); raw = C.string_at(bits, w * h * 4)
    g.SelectObject(dc, old); g.DeleteObject(bmp); g.DeleteDC(dc)
    rows = bytearray()
    for y in range(h):
        r = raw[y * w * 4:(y + 1) * w * 4]; o = bytearray(w * 3); o[0::3], o[1::3], o[2::3] = r[2::4], r[1::4], r[0::4]; rows += b"\0" + o
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(bytes(rows))) + part(b"IEND", b""))


def size(u, g, dc, ask, z, high):
    """Letters as large as the person has them, smaller only when the screen is too low; then wider."""
    for ask.wide in (WIDE, 960):
        a = z
        while True:
            h = draw(u, g, dc, ask, a, False)[0]
            if h <= high - 80:
                return a, h
            if a <= 0.8:
                break
            a = max(0.8, a - 0.1)
    return a, h


def show(chat, waiting=0, visible=True, tell=None, private=False):
    """Shows the warning and waits. -> {"yes": False} or {"yes": True, "ticked": True, "folders", "run"}; None when this Windows can't say where a click comes from."""
    u, g = _dlls(); g.GetStockObject.restype = C.c_void_p
    try:
        asks = u.GetCurrentInputMessageSource; asks.argtypes = [C.POINTER(SOURCE)]
    except AttributeError:
        return None
    try:
        f = u.SetThreadDpiAwarenessContext; f.restype, f.argtypes = C.c_void_p, [C.c_void_p]; f(C.c_void_p(-4))
    except AttributeError:
        pass
    def origin():
        s = SOURCE()
        return s.origin if asks(C.byref(s)) else 0
    ask, spots, z, reader = Ask(chat, waiting, private=private), {}, 1.0, []
    try:
        z = max(1.0, u.GetDpiForSystem() / 96)
    except AttributeError:
        pass
    dc = u.GetDC(None)
    z, h = size(u, g, dc, ask, z, u.GetSystemMetrics(1)); spots = draw(u, g, dc, ask, z, False)[1]
    u.ReleaseDC(None, dc); w = int(round(ask.wide * z)); inst = C.c_void_p(C.WinDLL("kernel32").GetModuleHandleW(None) or None); name = "KryoSuiteNoLimits%d" % time.monotonic_ns()

    def proc(hw, msg, a, b):
        try:
            if msg == 0x0F:
                ps = PAINT(); to = u.BeginPaint(hw, C.byref(ps)); mem = g.CreateCompatibleDC(to); bits = C.c_void_p()
                bmp = g.CreateDIBSection(None, C.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)), 0, C.byref(bits), None, 0); old = g.SelectObject(mem, bmp)
                draw(u, g, mem, ask, z); g.BitBlt(to, 0, 0, w, h, mem, 0, 0, 0xCC0020); g.SelectObject(mem, old); g.DeleteObject(bmp); g.DeleteDC(mem); u.EndPaint(hw, C.byref(ps))
                return 0
            if msg == 0x14:
                return 1
            if msg == 0x0202:
                x, y = C.c_short(b & 0xFFFF).value, C.c_short(b >> 16 & 0xFFFF).value
                k = next((k for k, r in spots.items() if r[0] <= x < r[2] and r[1] <= y < r[3]), None)
                k and ask.press(k, origin())
            elif msg == 0x0100:
                ask.key(a, origin(), u.GetKeyState(0x10) < 0)
            elif msg == 0x0010:         # the window is being closed, by whomever: that is a no
                ask.end = ask.end or {"yes": False}
            elif msg == 0x0113:
                if ask.now() - ask.shown > LONGEST:
                    ask.end = ask.end or {"yes": False}
            elif msg == 0x0002:
                u.PostQuitMessage(0)
                return 0
            else:
                return u.DefWindowProcW(hw, msg, a, b)
            u.InvalidateRect(hw, None, 0)
            if reader and reader[1] != ask.here():          # a screen reader hears where it is and what is ticked
                reader[1] = ask.here(); u.SetWindowTextW(reader[0], reader[1]); u.NotifyWinEvent(0x8019, reader[0], -4, 0)
            if ask.end is not None and msg != 0x0002:
                u.DestroyWindow(hw)
            return 0
        except Exception:
            ask.end = {"yes": False}; u.DestroyWindow(hw)
            return 0
    keep = PROC(proc); k = CLASS(C.sizeof(CLASS), 0, keep, 0, 0, inst, None, u.LoadCursorW(None, C.c_void_p(32512)), None, None, name, None)
    if not u.RegisterClassExW(C.byref(k)):
        return None
    try:
        r = T.RECT(0, 0, w, h); style = 0x00C80000; u.AdjustWindowRectEx(C.byref(r), style, 0, 0x8); W, H = r.right - r.left, r.bottom - r.top
        hw = u.CreateWindowExW(0x8, name, "KryoSuite - Developer: no limits", style, max(0, (u.GetSystemMetrics(0) - W) // 2), max(0, (u.GetSystemMetrics(1) - H) // 2), W, H, None, None, inst, None)
        if not hw:
            return None
        u.CreateWindowExW(0, "STATIC", ask.words(), 0x50000000, 0, 0, 1, 1, hw, None, inst, None)          # one dot on the red bar: only their text matters, no click is ever taken from them
        reader[:] = [u.CreateWindowExW(0, "STATIC", ask.here(), 0x50000000, 1, 0, 1, 1, hw, None, inst, None), ask.here()]
        u.SetTimer(hw, 1, 250, None)
        if visible:
            u.ShowWindow(hw, 5); u.SetForegroundWindow(hw)
        ask.shown = ask.now()
        if tell:
            tell(hw, ask, spots, u)
        m = T.MSG()
        while u.GetMessageW(C.byref(m), None, 0, 0) > 0:
            u.TranslateMessage(C.byref(m)); u.DispatchMessageW(C.byref(m))
        return ask.end or {"yes": False}
    finally:
        u.UnregisterClassW(name, inst)
