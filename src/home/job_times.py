# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# job_times.py - how long heavy jobs really took on this PC. Standard library only.
# KryoSuite, the picture maker and the voice maker each add one line per finished job: a short key (kind, model, size) and seconds.
# Never words, titles or file names: key() turns anything that isn't a short code into "other".
import json, math, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import places
sys.path.pop(0)

FILE = places.at("KryoSuite", "data", "create-times.jsonl")
FFPROBE = places.at("tools", "ffmpeg", "bin", "ffprobe.exe")
LOGS = {"picture": places.at("logs", "image-gateway.log"), "mode": places.at("stack", "modes", "switch-mode.log"), "desk": places.at("logs", "desk-mode.log")}
FIRST = "First time, so I don't know yet how long it takes."


def key(kind, settings=None):
    safe = lambda v: v if re.fullmatch(r"[A-Za-z0-9_.-]{1,24}", v) else "other"
    return "|".join([safe(str(kind))] + ["%s=%s" % (safe(str(k)), safe(str(v))) for k, v in sorted((settings or {}).items()) if v is not None])


def note(kind, settings, secs, when=None):
    """Never raises: a job must not fail because its time could not be written down."""
    try:
        with open(FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps({"key": key(kind, settings), "secs": round(float(secs), 1), "time": round(when or time.time())}) + "\n")
    except (OSError, ValueError):
        pass


class Runs(list):
    """The last runs, shortest first; late = how much longer than promised it really took (1 = the promises were kept)."""
    late = 1.0


def late(old):
    """F4 row 53: promise less, deliver more. Goes through the runs in the order they happened: what was promised before each one, and what it took. When more than one of the last 8 took longer than promised, the next promise gets that much longer, at most twice."""
    over = []
    for i in range(1, len(old)):
        lo, hi = spread(sorted(old[max(0, i - 8):i])); over.append(old[i] / hi if hi else 1)
    over = sorted(over[-8:], reverse=True)
    return max(1.0, min(2.0, over[1])) if len(over) > 2 else 1.0


def runs(kind, settings=None):
    """The last 8 real runs with exactly these settings, shortest first."""
    k, out = key(kind, settings), []
    try:
        with open(FILE, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    r = json.loads(line)
                    if r["key"] == k:
                        out.append(float(r["secs"]))
                except Exception:
                    continue
    except OSError:
        pass
    r = Runs(sorted(out[-8:])); r.late = late(out[-16:])
    return r


def spread(r):
    """(low, high) of the last runs; from 6 on, the odd one out at each end is left out. One run alone says little, so it is widened by a fifth."""
    if not r:
        return None
    if len(r) < 3:
        return r[0] * 0.8, r[-1] * 1.2
    at = lambda p: r[int(p * (len(r) - 1) + 0.5)]
    return at(0.1), at(0.9)


def words(lo, hi):
    """'40 to 65 seconds'. Rounded outwards, never more exact than it is."""
    if 60 < hi <= 90:
        return "about a minute"          # rule 270: seconds only under a minute
    if hi <= 60:
        unit, step, name = 1, 5, "seconds"
    elif hi <= 5400:
        unit, step, name = 60, 1, "minutes"
    else:
        unit, step, name = 3600, 0.5, "hours"
    a = max(step, math.floor(lo / unit / step) * step)
    b = max(a + step, math.ceil(hi / unit / step) * step)
    return "%g to %g %s" % (a, b, name)


def usually(r, guess=None):
    """r = the real runs here; guess = first(...), only used while there are none."""
    s = spread(r)
    if s:
        s = (s[0], s[1] * getattr(r, "late", 1.0))
    return "It usually takes %s." % words(*s) if s else "This is the first one like it on this PC, so I'm going by its graphics card: about %s." % words(*guess) if guess else FIRST


# ---- before the first run. Only jobs that were really timed are here (21 to); for all others FIRST stays the honest answer.
BIG, SMALL = 32.3, 7.6      # hardware.pace() of the two cards they were timed on


def first(kind, s, pace):
    """(shortest, longest) seconds to expect for a job this PC has never done, or None. pace = hardware.pace() of the card it will run on."""
    if not pace:
        return None
    n, t, on = s.get("len") or 0, None, BIG
    if kind == "picture" and s.get("engine") == "qwen21":           # 8 steps: 6 s, or 30 s when it has to be loaded first; best = 25 steps
        t = (6, 30) if s.get("speed") == "turbo" else (15, 75)
        t = (t[0] * 1.5, t[1] * 1.6) if s.get("edit") else t
    elif kind == "video" and not s.get("tool") and not s.get("model") and n:      # 5 seconds of video: 55 to 92 s
        t = (30 + 5 * n, 40 + 11 * n)
    elif kind in ("3d_picture", "3d_words") and s.get("engine") == "trellis2":    # 103 s; from words a picture comes first
        t = (80, 180) if kind == "3d_picture" else (90, 255)
    elif kind == "song" and s.get("engine") == "yue2" and n:        # 79 s, on the smaller card
        t, on = (25 + 0.35 * n, 60 + 0.9 * n), SMALL
    elif s.get("tool") in ("precise_edit", "upscale_image"):
        t = {"precise_edit": (80, 180), "upscale_image": (25, 60)}[s["tool"]]
    elif s.get("tool") in ("quick_upscale", "smooth_video", "upscale_video", "sing_long") and n:      # seconds of work: some to start, some for every second of the clip
        a, b, c, d = {"quick_upscale": (5, 0.6, 15, 3), "smooth_video": (10, 1, 20, 6), "upscale_video": (30, 120, 60, 220), "sing_long": (30, 25, 60, 45)}[s["tool"]]
        t = (a + b * n, c + d * n)
    if not t:
        return None
    f = max(0.5, (on / pace) ** 0.8)        # twice the card is not quite half the time; loading from the disk never gets faster
    return t[0] * f * 0.8, t[1] * f * 1.25


# ---- the settings that decide how long a job takes. The makers and KryoSuite use the same functions, so the keys match.
def _len(path):
    try:
        r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, timeout=20, creationflags=0x08000000)
        return float(r.stdout.strip().splitlines()[0])
    except Exception:
        return None


def picture(painter, speed=None, edit=False, helper=None):
    if painter != "qwen21":
        return {"engine": painter}
    return {"engine": painter, "speed": speed, "edit": 1 if edit else None, "helper": None if helper == "off" else helper}


def video(seconds, model="official", start=False):
    return {"len": seconds, "model": None if model == "official" else model, "from": "picture" if start else None}


def tool(name, video_path=None, audio_path=None, lipsync=None):
    src = video_path if name in ("upscale_video", "quick_upscale", "smooth_video") else audio_path if name == "sing_long" else None
    n = _len(src) if src else None
    return {"tool": name, "len": int(math.ceil(n / 5.0) * 5) if n else None, "model": lipsync if name == "sing" else None}


def voice(mode, text):
    return {"mode": mode, "len": int(math.ceil(len(text or "") / 200.0) * 200)}


# ---- once per PC: the real times the makers already wrote in their own logs. Only numbers and model names are taken.
def learn_logs():
    if runs("learned"):
        return 0
    found, stamp = [], lambda s: time.mktime(time.strptime(s, "%Y-%m-%dT%H:%M:%S"))
    lines = lambda f: open(f, encoding="utf-8-sig", errors="replace") if os.path.isfile(f) else ()
    painters = {"Qwen-Image 2.1": "qwen21", "Ming-Image 0.2 Design": "ming", "Z-Image Turbo": "zimage"}
    for x in lines(LOGS["picture"]):
        try:
            m = re.match(r"(\S{19}) STUDIO (PICTURE|VIDEO) OK ([\d.]+)s (\{.*?\}) llm_unloaded", x)
            if m:
                i = json.loads(m.group(4))
                if m.group(2) == "VIDEO":
                    found.append((stamp(m.group(1)), "video", video(int(i["seconds"])), float(m.group(3))))
                elif i.get("engine") in painters and i.get("speed") in (None, "turbo", "best"):
                    found.append((stamp(m.group(1)), "picture", picture(painters[i["engine"]], i.get("speed"), str(i.get("template")).endswith("_edit"), i.get("helper")), float(m.group(3))))
                continue
            m = re.match(r"(\S{19}) OK ([\d.]+)s \d+x\d+ ", x)
            if m:
                found.append((stamp(m.group(1)), "picture", {"engine": "zimage", "way": "quick"}, float(m.group(2))))
        except (ValueError, KeyError, TypeError):
            continue
    began = None
    for x in lines(LOGS["mode"]):
        m = re.match(r"(\S{19}) \[(work|game)\] (?:start mode=\w+ model=(\S+)|.*(Mode ready))", x)
        if m and m.group(3):
            began = (stamp(m.group(1)), m.group(2), m.group(3))
        elif m and began and m.group(2) == began[1]:
            found.append((stamp(m.group(1)), "mode", {"mode": began[1], "model": began[2] if began[1] == "work" else None}, stamp(m.group(1)) - began[0]))
            began = None
    began = None
    for x in lines(LOGS["desk"]):
        m = re.match(r"(\S{19}) (?:Step (1) of 4|Step 3 of 4: loading (\S+)|check: status=(loaded))", x)
        if m and m.group(2):
            began = [stamp(m.group(1)), None]
        elif m and began and m.group(3):
            began[1] = m.group(3)
        elif m and began and m.group(4):
            found.append((stamp(m.group(1)), "mode", {"mode": "desk", "model": began[1]}, stamp(m.group(1)) - began[0]))
            began = None
    for when, kind, settings, secs in sorted(found, key=lambda f: f[0]):
        if secs >= 2:
            note(kind, settings, secs, when)
    note("learned", None, len(found) + 1)
    return len(found)
