# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""told.py - the yellow "Report this" button of the first setup. It uses KryoSuite's own home\\tell.py (the same lock, the same mailbox, the same place for what couldn't be sent), only
with the setup's facts under it: KryoSuite itself isn't running yet. Nothing goes out without a click on Send, and the person has seen everything before."""
import importlib.util, os, sys, types

# the only words of a step that may go out. What comes after them in the report on this PC (a model's name, an error, lines of a log) stays there
STEPS = ("The small guide starts", "The small guide answers", "Stopped while", "A file is held by another program", "Unexpected problem while", "Looking for models and engines", "Web search", "Noting what was tried", "The engine starts",
         "Model test", "Copied from a folder", "Downloaded", "The file's own data", "Step", "A look", "Setup finished", "The engine is put in its place", "The report button")
PC = ("Windows", "Processor", "Memory", "Graphics card", "Card driver", "Microsoft Visual C++ files", "Disk speed where KryoSuite is")


def facts(d):
    """What the setup knows, in fixed words: a few facts about the PC, and for each step only its name, passed or failed, and the seconds."""
    pc = [str(x) for x in d.get("pc") or [] if str(x).startswith(tuple(k + ":" for k in PC))]; rows = []
    for r in (d.get("rows") or [])[-40:]:
        name = next((x for x in STEPS if str(r.get("what") or "").startswith(x)), "Another step"); s = r.get("s")
        rows.append("  %-6s %s%s" % ({True: "passed", False: "FAILED"}.get(r.get("ok"), "-"), name, " (%.1f s)" % s if isinstance(s, (int, float)) else ""))
    return "\n\nThis PC\n  " + "\n  ".join(pc or ["not looked at yet"]) + "\n\nSteps of the setup\n" + "\n".join(rows or ["  none yet"])


def load(w):
    """home\\tell.py with three small stand-ins for the parts of the running KryoSuite."""
    lines = w.report.text().split("\n", 2); version = lines[1].rsplit(" ", 1)[-1] if len(lines) > 1 else ""
    own = {"about": types.SimpleNamespace(number=lambda: version if version[:1].isdigit() else ""), "places": types.SimpleNamespace(get=lambda k, *a: w.cfg["data"]), "report": types.SimpleNamespace(text=lambda: facts(w.report.d))}
    had = {k: sys.modules.get(k) for k in own}
    try:
        sys.modules.update(own)
        q = importlib.util.spec_from_file_location("problems", os.path.join(w.cfg["home"], "problems.py")); own["problems"] = importlib.util.module_from_spec(q); had["problems"] = sys.modules.get("problems"); sys.modules["problems"] = own["problems"]; q.loader.exec_module(own["problems"])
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
            return {"text": "", "problem": t.problems.note("other", "setup", said=str(b.get("said") or "")), "can": bool(t.address()), "who": t.readers()}
        if do == "show":
            return t.show({"kind": "bug", "text": b.get("text"), "contact": b.get("contact"), "problem": b.get("problem")})
        return t.send(b.get("id")) if do == "send" else {"error": "not here"}
    except Exception as e:
        w.report.add("The report button", False, None, type(e).__name__)
        return {"say": "That didn't work here. When KryoSuite is open, you can write to us under Settings, Tell us.", "error": "That didn't work here. When KryoSuite is open, you can write to us under Settings, Tell us."}
