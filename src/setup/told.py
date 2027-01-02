# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""told.py - the yellow "Report this" button of the first setup. It uses KryoSuite's own home\\tell.py (the same lock, the same mailbox, the same place for what couldn't be sent), only
with the setup's facts under it: KryoSuite itself isn't running yet. Nothing goes out without a click on Send, and the person has seen everything before."""
import importlib.util, os, sys, types

MOST = 8000          # letters of the setup's report that go along: the PC first, and the newest steps


def facts(text):
    """The setup's report without its first three lines (title, version, a sentence about itself)."""
    t = "\n\n" + "\n".join(text.replace("\r\n", "\n").split("\n")[3:]).strip("\n")          # "This file stays on this PC" isn't true for what is sent. tell.py leaves out two lines itself
    return t if len(t) <= MOST else t[:MOST // 3] + "\n  ...\n" + t[-MOST * 2 // 3:]


def load(w):
    """home\\tell.py with three small stand-ins for the parts of the running KryoSuite."""
    lines = w.report.text().split("\n", 2); version = lines[1].rsplit(" ", 1)[-1] if len(lines) > 1 else ""
    own = {"about": types.SimpleNamespace(number=lambda: version if version[:1].isdigit() else ""), "places": types.SimpleNamespace(get=lambda k, *a: w.cfg["data"]), "report": types.SimpleNamespace(text=lambda: facts(w.report.text()))}
    had = {k: sys.modules.get(k) for k in own}
    try:
        sys.modules.update(own)
        s = importlib.util.spec_from_file_location("kryo_setup_tell", os.path.join(w.cfg["home"], "tell.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    finally:
        for k, v in had.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return m


def press(w, b):
    """What the page asks for: the words for the box, the whole text, or Send."""
    try:
        t = w._tell = getattr(w, "_tell", None) or load(w); do = b.get("do")
        if do == "problem":
            return {**t.problem({"said": b.get("said"), "where": "setup"}), "can": bool(t.address()), "who": t.readers()}
        if do == "show":
            return t.show({"kind": "bug", "text": b.get("text"), "contact": b.get("contact")})
        return t.send(b.get("id")) if do == "send" else {"error": "not here"}
    except Exception as e:
        w.report.add("The report button", False, None, type(e).__name__)
        return {"say": "That didn't work here. When KryoSuite is open, you can write to us under Settings, Tell us.", "error": "That didn't work here. When KryoSuite is open, you can write to us under Settings, Tell us."}
