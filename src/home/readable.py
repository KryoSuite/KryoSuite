# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""readable.py (0.2.19): what Windows says about reading. Only reads: how big the person wants text everywhere (Windows' own setting "Text size"), and how much each screen enlarges anyway.
The page needs both, because the window may follow the text size by itself already; then nothing is made bigger a second time. Stronger contrast and less motion the page hears from the browser part."""
import ctypes, winreg
SIZES = (90, 100, 110, 125, 150, 175, 200)      # the same as in web/readable.js


def text_size():
    """100 to 225 percent; 100 when nothing is set."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Accessibility") as k:
            return max(100, min(225, int(winreg.QueryValueEx(k, "TextScaleFactor")[0])))
    except (OSError, ValueError, TypeError):
        return 100


def screens():
    """How much Windows enlarges on each screen, in percent."""
    out = []
    try:
        u, s = ctypes.WinDLL("user32"), ctypes.WinDLL("shcore")
        u.SetThreadDpiAwarenessContext.restype, u.SetThreadDpiAwarenessContext.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
        old = u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))       # only for this question: else Windows says 100 for every screen
        try:
            Seen = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)

            def one(m, dc, r, x):
                a, b = ctypes.c_uint(), ctypes.c_uint()
                if s.GetDpiForMonitor(ctypes.c_void_p(m), 0, ctypes.byref(a), ctypes.byref(b)) == 0:
                    out.append(round(a.value / 0.96))
                return 1
            u.EnumDisplayMonitors(None, None, Seen(one), None)
        finally:
            if old:
                u.SetThreadDpiAwarenessContext(old)
    except (OSError, AttributeError):
        pass
    return sorted(set(out)) or [100]


def for_page(saved):
    """What the page gets with its first line: {"size", "strong"} as chosen by the person (missing = not chosen), "text" and "screens" as Windows has them."""
    saved = saved if isinstance(saved, dict) else {}
    out = {k: saved[k] for k, good in (("size", saved.get("size") in SIZES), ("strong", isinstance(saved.get("strong"), bool))) if good}
    text = text_size()
    return {**out, "text": text, "screens": screens() if text > 100 else [100]}


SAID = {"type": "function", "function": {"name": "files__kryosuite_text", "description": "Change how big KryoSuite's OWN text is on this screen, or its contrast. Only when the user means KryoSuite's window itself (\"I can't read this, make your text bigger\"), never for text in something you made or wrote.",
        "parameters": {"type": "object", "properties": {"size": {"type": "string", "enum": ["bigger", "smaller", "normal"] + [str(n) for n in SIZES]}, "contrast": {"type": "string", "enum": ["stronger", "normal"]}}}}}


def said(args, saved):
    """The AI's tool. -> (new value of the setting "readable" or None, the answer). The open window takes it over by itself and offers Undo."""
    v = {k: x for k, x in for_page(saved).items() if k in ("size", "strong")}
    now = v.get("size") or min(SIZES, key=lambda n: abs(n - text_size()))
    size, contrast = str(args.get("size") or "").strip(" %").lower(), str(args.get("contrast") or "").lower()
    i = SIZES.index(now)
    to = {"bigger": SIZES[min(i + 1, len(SIZES) - 1)], "smaller": SIZES[max(i - 1, 0)], "normal": 100}.get(size)
    if to is None and size.isdigit():
        to = min(SIZES, key=lambda n: abs(n - int(size)))
    if to:
        v["size"] = to
    if contrast in ("stronger", "normal"):
        v["strong"] = contrast == "stronger"
    if not to and "strong" not in v or not (to or contrast in ("stronger", "normal")):
        return None, "Nothing was changed. size is bigger, smaller, normal or one of %s; contrast is stronger or normal." % ", ".join(map(str, SIZES))
    return v, "Done: %s. The window changes within a few seconds and shows Undo." % ", ".join(x for x in ("text size %d%%" % to if to else "", "%s contrast" % contrast if contrast in ("stronger", "normal") else "") if x)
