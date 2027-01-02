# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""lostcard.py -. A graphics card has stopped answering: the engine gets a list of models for the cards that are left. models.ini itself is never changed.
path(ini, folder) = the file the engine is to start with. As a program: lostcard.py <models.ini> <folder> prints it."""
import os, re, sys

NAME = "models-cards-left.ini"
WHERE = ("device", "device-draft", "mmproj-device")          # these name cards
EACH = ("fit-target", "tensor-split")                        # one number for each card of "device"
LINE = re.compile(r"^([ \t]*)([A-Za-z][\w-]*)([ \t]*=[ \t]*)(.*?)([ \t]*)$")


def changed(text, gone, left):
    """The list without the cards in gone. The engine counts only cards that answer, so the ones behind a lost card move up. left = numbers of the cards that answer, the biggest first."""
    if not gone or not left:
        return text
    new = {n: i for i, n in enumerate(sorted(left))}
    def cards(v):
        """-> (what the line says now, which places stay). None = names no NVIDIA card, stays as it is."""
        have = [x.strip() for x in v.split(",")]; n = [re.fullmatch(r"(?i)cuda(\d+)", x) for x in have]
        if not all(n):
            return None
        keep = [i for i, m in enumerate(n) if int(m[1]) in new]
        return ",".join("CUDA%d" % new[int(n[i][1])] for i in keep) or "CUDA%d" % new[left[0]], keep, len(have)
    lines, parts, at = text.splitlines(True), [], []
    for i, l in enumerate(lines):
        if l.lstrip().startswith("["):
            parts.append(at); at = []
        at.append(i)
    parts.append(at)
    base = None                                  # how the cards of [*] changed: a model without a "device" of its own follows it
    for at in parts:
        own, say = None, {}
        star = any(lines[i].strip() == "[*]" for i in at)
        for i in at:
            body = lines[i].rstrip("\r\n"); m = LINE.match(body)
            if m and m[2].lower() in WHERE + EACH + ("main-gpu",):
                say[i] = (m, lines[i][len(body):])
        for i, (m, end) in say.items():
            if m[2].lower() in WHERE and (c := cards(m[4])):
                lines[i] = m[1] + m[2] + m[3] + c[0] + m[5] + end
                if m[2].lower() == "device":
                    own = c
            elif m[2].lower() == "device":
                own = (m[4], None, 0)            # "none" or another maker's card
        if star:
            base = own
        cut = own or base
        for i, (m, end) in say.items():
            k = m[2].lower()
            if k == "main-gpu":
                n = int(m[4]) if m[4].isdigit() else None
                lines[i] = m[1] + m[2] + m[3] + "0" + m[5] + end if n is None or n in gone or n >= len(new) else lines[i]
            elif k in EACH and cut and cut[1] is not None and len(cut[1]) < cut[2]:
                v = re.split(r"[,/]", m[4])
                if k == "tensor-split":
                    lines[i] = "; " + body_of(m) + end          # one share for each card: the engine shares it out itself
                elif len(v) == cut[2]:
                    lines[i] = m[1] + m[2] + m[3] + (",".join(v[j].strip() for j in cut[1]) or max(v, key=lambda x: int(re.sub(r"\D", "", x) or 0)).strip()) + m[5] + end
    return "".join(lines)


def body_of(m):
    return m[2] + m[3] + m[4]


def state():
    """-> (numbers that are gone, numbers that answer, biggest first)"""
    import gpu_info
    have = gpu_info.cards() or []
    return {x["index"] for x in gpu_info.lost()}, [int(g["index"]) for g in sorted(have, key=lambda g: (-int(g["total"]), int(g["index"])))]


def path(ini, folder, now=None):
    """Whatever goes wrong here: the person's own list, as before."""
    try:
        gone, left = now or state()
        if not gone or not left:
            return ini
        raw = open(ini, encoding="utf-8", newline="").read(); text = changed(raw, gone, left)
        if text == raw:
            return ini
        os.makedirs(folder, exist_ok=True); p = os.path.join(folder, NAME); t = p + ".new"
        with open(t, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.replace(t, p)
        return p
    except Exception:
        return ini


def used(p):
    """The list this engine was started with, as a plain path. "" = it doesn't say."""
    try:
        c = p.cmdline(); return os.path.normcase(os.path.abspath(c[c.index("--models-preset") + 1]))
    except Exception:
        return ""


K, ASK = None, 15


def start(kryosuite):
    global K
    K = kryosuite


def wanted():
    P = K.places; return path(P.get("models_ini"), os.path.join(P.get("data"), "run"))


def words():
    """What it means for the chat models, for the note that names the lost card."""
    try:
        return " Chat models that used it run without it until then; a big one can be slower." if K.hardware.stuck() and state()[1] else ""
    except Exception:
        return ""


def engine():
    """The engine that is running, ours only. None = none."""
    P = K.places; return next((p for p in P.listeners(P.port("engine")) if P.our_engine(p)), None)


def look():
    """The engine that runs has a list that doesn't fit the cards any more: it starts again with the right one, never in the middle of an answer. -> True when it did"""
    p = engine()
    if not p or K.state.get("quitting") or K.engine_is_off() or K.engine_lock_owner() or K.reply_streaming():
        return False
    want = wanted(); have = used(p)
    mine = [os.path.normcase(os.path.abspath(x)) for x in (K.places.get("models_ini"), os.path.join(K.places.get("data"), "run", NAME))]
    if have not in mine or have == os.path.normcase(os.path.abspath(want)):
        return False
    K.log("ENGINE: %s, it starts again with %s" % ("a graphics card has stopped answering" if want.endswith(NAME) else "all graphics cards answer again", os.path.basename(want)))
    if K.places.mine:                            # this PC's own start script
        import psutil
        hit = p.children(recursive=True) + [p]
        for x in hit:
            try:
                x.kill()
            except psutil.Error:
                pass
        psutil.wait_procs(hit, timeout=10); K.this_pc.script(K, K.MODE_SCRIPTS["start"])
    else:
        K.this_pc.script(K, K.places.at("stack", "Restart-AI-Engine.ps1"))
    return True


def loop():
    import time
    while True:
        time.sleep(ASK)
        try:
            state(); look() and time.sleep(75)
        except Exception as e:
            K.log("LOST CARD: %s %s" % (type(e).__name__, e)); time.sleep(300)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); print(path(sys.argv[1], sys.argv[2]))
