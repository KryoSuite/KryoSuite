# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# cards.py - "who is using the graphics cards", in plain words. The lines of a card always add up to what the card itself says is in use.
# Windows' per-program numbers read too high for the desktop, so only KryoSuite's own parts use them; everything else is the rest of the real total.
import re

PLAIN = {"dwm": "Windows desktop", "explorer": "File Explorer", "msedge": "Edge", "msedgewebview2": "Edge (inside apps)", "csrss": "Windows system", "brave": "Brave", "chrome": "Chrome", "claude": "Claude",
         "windowsterminal": "Terminal", "discord": "Discord", "snippingtool": "Snipping Tool", "searchhost": "Windows search", "startmenuexperiencehost": "Start menu", "textinputhost": "Windows keyboard"}
OTHER = "Windows and other apps"


def plain(name):
    return PLAIN.get((name or "?").lower(), name or "?")


def kind(name, cmd, known=()):
    """-> (part of KryoSuite, a test) for one program; part None = not ours. known: names of the models this KryoSuite has."""
    n, cmd = (name or "").lower(), cmd or ""
    if n == "llama-server":
        m = re.search(r"--alias\s+(\S+)", cmd)
        return "engine", not (m and m.group(1) in known)
    if n.startswith("python") and "ComfyUI" in cmd and "main.py" in cmd:
        return ("maker3d" if re.search(r"--port\s+8195\b", cmd) else "pictures"), False
    if n.startswith("python") and "python_embeded" in cmd:
        return "tools", False
    return None, False


NAMES = {"engine": "AI engine", "maker3d": "3D maker", "pictures": "Picture and video maker", "tools": "Voice and sound tools"}


def ram(p, level):
    """Memory of this program in PC memory: None, "planned" (put there on purpose) or "problem" (more than usual AND it really runs slow)."""
    mb = p.get("shared_mb") or 0
    if mb <= 300:
        return None
    base = p.get("normal_shared_mb")
    return "problem" if level in ("slow", "crawl", "spill") and p.get("part") == "engine" and not p.get("test") and base is not None and mb > base + 1536 else "planned"


def view(real, procs, making=(), writing=False, util=None):
    """real: [{name, used_mb, free_mb, total_mb}]; making: titles of this KryoSuite's own running maker jobs; util: {card: percent}"""
    out = []
    for c in real:
        parts, own3d = {}, [x for x in making if "3D" in x]
        for p in procs:
            mb = (p.get("cards") or {}).get(c["name"], 0)
            if p.get("part") and mb > 0:
                k = (p["part"], bool(p.get("test")) or (p["part"] == "maker3d" and not own3d))   # a 3D maker that is not working for this window works for a test
                parts[k] = parts.get(k, 0) + mb
        used, ours = max(0, int(c["used_mb"])), sum(parts.values())
        about, scale = ours > used, (used / ours if ours > used else 1)
        lines = [{"name": NAMES[k] + (" (test)" if t else ""), "mb": int(mb * scale), "about": about} for (k, t), mb in sorted(parts.items(), key=lambda x: -x[1])]
        rest = used - sum(x["mb"] for x in lines)
        if rest > 0:
            lines.append({"name": OTHER, "mb": rest, "about": False})
        busy, doing = (util or {}).get(c["name"], 100) >= 5, []
        for k, t in parts:
            if k == "engine":
                doing.append(("Answering test questions (test)" if busy else "Test model loaded, resting (test)") if t else "Writing an answer" if writing else "AI model loaded, resting")
            elif k == "maker3d":
                doing.append("Making a 3D model (test)" if t else "Making: %s" % own3d[0])
            elif k == "pictures":
                doing.append("Making: %s" % next(x for x in making if x not in own3d) if len(making) > len(own3d) else "Making a picture or video" if busy and len(parts) == 1 else "Picture maker loaded, resting")
        out.append(dict(c, lines=lines, doing=doing or ["Nothing from KryoSuite right now"]))
    return out
