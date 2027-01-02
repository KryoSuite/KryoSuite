# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# shown.py - every finished file a job makes stands in the chat and opens in the preview, also when a command or a script made it.
# The working folder is looked at before and after; only kinds a person looks at count, never source code.
import os, threading

K = before = None          # set by home_server
KIND = {**dict.fromkeys(("png", "jpg", "jpeg", "webp", "gif", "svg", "bmp"), "Pictures"), **dict.fromkeys(("mp4", "webm", "mov"), "Videos"), **dict.fromkeys(("wav", "mp3", "flac", "ogg"), "Sounds"),
        **dict.fromkeys(("glb", "stl", "3mf", "blend"), "3D models"), **dict.fromkeys(("pdf", "docx", "xlsx", "pptx", "csv"), "Documents"), "html": "Web pages", "htm": "Web pages"}
SAY, MOST = "Files this step made:", 12
_seen, _mx = {}, threading.Lock()


def kind(p):
    return KIND.get(os.path.splitext(str(p))[1].lower()[1:])


def _look(root):
    if not root or K.nogo.far(root) or K.shut_out(root) or not os.path.isdir(root):
        return None
    all_, _, more = before._walk(root, before.LOOK)
    return {os.path.join(root, r): s for r, s in all_.items() if kind(r) and ".bak-" not in r}, more


def begin(chat, root):
    """Before a step (or a whole answer of another engine) that may leave files."""
    try:
        got = _look(os.path.abspath(root))
    except Exception as e:
        K.log("SHOWN: not looked before (%s)" % type(e).__name__); got = None
    with _mx:
        _seen[chat.get("id")] = (os.path.abspath(root), got)


def end(chat):
    """-> the finished files that are new or changed since begin, the newest last"""
    with _mx:
        root, was = _seen.pop(chat.get("id"), (None, None))
    if not was:
        return []
    try:
        now = _look(root)
    except Exception as e:
        K.log("SHOWN: not looked after (%s)" % type(e).__name__); return []
    if not now or was[1] or now[1]:          # a huge folder that couldn't be seen whole: nothing is claimed
        return []
    new = sorted((p for p, s in now[0].items() if s[0] and was[0].get(p) != s), key=lambda p: now[0][p][1])
    chat["_shown"] = list(dict.fromkeys((chat.get("_shown") or []) + new))[-60:]
    return new[-MOST:]


def say(paths):
    return "\n\n%s\n%s" % (SAY, "\n".join(paths)) if paths else ""


def used(p, others):
    """Does a page or a text beside it name this file? Then it stays where that looks for it."""
    n = os.path.basename(p).lower()
    for f in others:
        try:
            if os.path.getsize(f) < 3_000_000 and n in open(f, encoding="utf-8", errors="replace").read().lower():
                return True
        except OSError:
            return True
    return False
