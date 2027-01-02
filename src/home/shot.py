# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""shot.py: the AI sees the window of the program it has just built. Only that.
- Only a window of a program that this job itself started and that lies in the job's own folder, found by its process number and start time. No browser, no other program.
- The window is asked to draw itself into a picture. The screen is never read, so nothing that lies on top or beside it can be in it.
- Minimized, hung, empty or not surely ours: no picture, and a plain sentence why.
The pictures stay in the job's folder (.looks, the newest 8)."""
import ctypes as C, glob, os, threading, time

BROWSERS = {"brave.exe", "chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "vivaldi.exe", "iexplore.exe", "msedgewebview2.exe", "explorer.exe"}
KEEP, WAIT, SMALL = 8, 6, 40          # pictures kept; seconds a window may take to draw itself; a window smaller than this is none
SEEN = "(Picture of the program's own window: %s)"


def inside(path, roots):
    try:
        p = os.path.normcase(os.path.realpath(path))
        return bool(path) and any(os.path.commonpath([p, r]) == r for r in (os.path.normcase(os.path.realpath(x)) for x in roots if x))
    except (ValueError, OSError):
        return False


def ours(rec, roots):
    """Does this running program lie in the job's folder?"""
    exe = rec.get("exe") or ""; prog = rec.get("prog") or ""
    if os.path.basename(exe).lower() in BROWSERS:
        return False
    return inside(exe, roots) or any(inside(p, roots) and os.path.isfile(p) for p in ([prog] if os.path.isabs(prog) else [os.path.join(r, prog) for r in roots] if prog else []))


def _api():
    u, g = C.WinDLL("user32"), C.WinDLL("gdi32"); H, I = C.c_void_p, C.c_int
    for f, a, r in ((u.IsWindowVisible, [H], I), (u.IsIconic, [H], I), (u.IsHungAppWindow, [H], I), (u.GetWindowRect, [H, H], I), (u.GetDC, [H], H), (u.ReleaseDC, [H, H], I), (u.PrintWindow, [H, H, C.c_uint], I),
                    (u.GetWindowThreadProcessId, [H, H], C.c_uint32), (u.InternalGetWindowText, [H, C.c_wchar_p, I], I), (g.CreateCompatibleDC, [H], H), (g.CreateCompatibleBitmap, [H, I, I], H), (g.SelectObject, [H, H], H),
                    (g.DeleteObject, [H], I), (g.DeleteDC, [H], I), (g.GetDIBits, [H, H, C.c_uint, C.c_uint, H, H, C.c_uint], I)):
        f.argtypes, f.restype = a, r
    try:
        u.SetThreadDpiAwarenessContext.argtypes, u.SetThreadDpiAwarenessContext.restype = [H], H; u.SetThreadDpiAwarenessContext(H(-4))
    except AttributeError:
        pass
    return u, g


def windows(u, pids):
    got = []; kind = C.WINFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)
    def one(h, _):
        n = C.c_uint32(); u.GetWindowThreadProcessId(h, C.byref(n))
        if n.value in pids and u.IsWindowVisible(h):
            r = (C.c_long * 4)(); u.GetWindowRect(h, r); b = C.create_unicode_buffer(200); u.InternalGetWindowText(h, b, 200)
            got.append({"h": h, "pid": n.value, "title": b.value, "w": r[2] - r[0], "t": r[3] - r[1], "min": bool(u.IsIconic(h))})
        return 1
    u.EnumWindows(kind(one), None)
    return got


def _draw(u, g, w, way=2):
    """The window draws itself into our own picture. The screen isn't touched."""
    from PIL import Image
    dc = u.GetDC(None); mem = g.CreateCompatibleDC(dc); bmp = g.CreateCompatibleBitmap(dc, w["w"], w["t"]); u.ReleaseDC(None, dc); old = g.SelectObject(mem, bmp)
    try:
        if not u.PrintWindow(w["h"], mem, way):          # 2 = also what the graphics card draws, 0 = the older way
            return None
        g.SelectObject(mem, old); head = (C.c_uint32 * 10)(40, w["w"], C.c_uint32(-w["t"]).value, 1 | 32 << 16); buf = C.create_string_buffer(w["w"] * w["t"] * 4)
        if g.GetDIBits(mem, bmp, 0, w["t"], buf, head, 0) != w["t"]:
            return None
        return Image.frombuffer("RGB", (w["w"], w["t"]), buf.raw, "raw", "BGRX", 0, 1)
    finally:
        g.SelectObject(mem, old); g.DeleteObject(bmp); g.DeleteDC(mem)


def take(recs, roots, folder):
    """recs = runner.still(job). -> (path or "", what is told to the model)"""
    mine = {r["pid"]: r for r in recs if ours(r, roots)}
    if not mine:
        return "", ""
    out = {}
    def work():
        try:
            import psutil
            u, g = _api(); W = [w for w in windows(u, set(mine))]
            if not W:
                out["why"] = "its window is gone"; return
            up = [w for w in W if not w["min"] and w["w"] >= SMALL and w["t"] >= SMALL]
            if not up:
                out["why"] = "its window is minimized"; return
            w = max(up, key=lambda x: x["w"] * x["t"])
            if u.IsHungAppWindow(w["h"]):
                out["why"] = "its window doesn't answer"; return
            n = C.c_uint32(); u.GetWindowThreadProcessId(w["h"], C.byref(n))
            if n.value != w["pid"] or psutil.Process(w["pid"]).create_time() != mine[w["pid"]]["born"]:
                out["why"] = "its window is gone"; return
            empty = lambda x: x is None or all(a == b for a, b in x.getextrema())
            im = _draw(u, g, w)
            if empty(im):          # a window outside the screen draws only the older way
                try:          # in the window's own measure, or an older program fills only a corner of the picture
                    u.GetWindowDpiAwarenessContext.argtypes, u.GetWindowDpiAwarenessContext.restype = [C.c_void_p], C.c_void_p; u.SetThreadDpiAwarenessContext(u.GetWindowDpiAwarenessContext(w["h"]))
                    r = (C.c_long * 4)(); u.GetWindowRect(w["h"], r); w.update(w=r[2] - r[0], t=r[3] - r[1])
                except AttributeError:
                    pass
                im = _draw(u, g, w, 0)
            if empty(im):
                out["why"] = "its window gave only an empty picture"; return
            out["im"], out["title"] = im, w["title"]
        except Exception as e:
            out["why"] = "Windows didn't allow it (%s)" % type(e).__name__
    t = threading.Thread(target=work, daemon=True); t.start(); t.join(WAIT)
    if "im" not in out:
        return "", "No picture of the program could be taken: %s. Nobody has seen yet how it looks; say so if it matters." % out.get("why", "its window doesn't answer")
    try:
        d = os.path.join(folder, ".looks"); os.makedirs(d, exist_ok=True); p = os.path.join(d, time.strftime("look-%Y%m%d-%H%M%S.png")); im = out["im"]; im.thumbnail((1280, 1280)); im.save(p)
        for x in sorted(glob.glob(os.path.join(glob.escape(d), "look-????????-??????.png")))[:-KEEP]:
            os.remove(x)
    except OSError:
        return "", "No picture of the program could be saved."
    return p, SEEN % (out["title"] or "no title") + " Look at it: is everything there, readable, in its place, and as the user wants it? Repair what isn't."
