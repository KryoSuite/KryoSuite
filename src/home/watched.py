# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""watched.py (0.2.24, D16): a video and a changed picture are looked at before anything is said about them, as new pictures already are.
A video: eight pictures from it, in order, compared with the wish (a figure that comes through a closed door, a face out of nothing).
A changed picture: before and after side by side: was exactly that changed, and nothing else?
Wrong = one more try when that is quick, otherwise it is named. Nothing is claimed when the model couldn't say. Setting "look_after", off until it is measured."""
import os, re, subprocess, tempfile, time
import places

TOOLS = ("make_video", "edit_image")
FRAMES, QUICK = 8, 240          # pictures from a video; seconds: a longer one isn't made a second time by itself

FILM = """Someone asked for this video: "%s"
These %d pictures are from the finished video, in the right order, about %.1f seconds apart.%s
First one short line for each picture: which people and things are there, where, and what they do. Only what you see.
Then compare them one after the other. Only clear mistakes count that anybody would notice: somebody or something appears out of nothing or is suddenly gone; something goes through a closed door, a wall or another solid thing; a person or thing turns into another one; a body with too many or missing parts; the main thing that was asked for never happens. Style, taste and small changes of light are never mistakes.
The very last line is only: RIGHT   or   WRONG: <what is wrong, at most fifteen words>"""
EDIT = """The first picture was changed. The order was: "%s"
The second picture is the result. Compare the two closely.
Only clear mistakes count that anybody would notice: what was ordered didn't happen, or only partly; something else changed that nobody asked for (another face, another person, a thing gone or new, another place); something is broken or doubled. Style, taste and small changes of light are never mistakes.
Answer with one line only: RIGHT   or   WRONG: <what is wrong, at most fifteen words>"""


def frames(path, to, n=FRAMES):
    """-> ([pictures in order], seconds between two)"""
    ff = places.tool("ffmpeg")
    if not ff:
        return [], 0
    pr = os.path.join(os.path.dirname(ff), "ffprobe.exe")
    try:
        secs = float(subprocess.run([pr, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, timeout=30, creationflags=0x08000000).stdout.strip())
        if not 0.1 < secs < 3600:
            return [], 0
        subprocess.run([ff, "-v", "error", "-nostdin", "-y", "-i", path, "-vf", "fps=%.5f,scale=448:448:force_original_aspect_ratio=decrease" % (n / secs), "-frames:v", str(n), "-q:v", "3", os.path.join(to, "f%02d.jpg")], capture_output=True, timeout=120, creationflags=0x08000000)
    except (OSError, ValueError, subprocess.SubprocessError):
        return [], 0
    return [os.path.join(to, f) for f in sorted(os.listdir(to)) if re.fullmatch(r"f\d\d\.jpg", f)], secs / n


def verdict(said):
    """'' right, 'what is wrong', None = no usable answer"""
    m = re.findall(r"\b(RIGHT|WRONG)\b\W*(.*)", said or "")
    if not m:
        return None
    return "" if m[-1][0] == "RIGHT" else re.sub(r"\s+", " ", m[-1][1]).strip(" .*`\"'<>")[:140] or "it isn't what you asked for"


def judge(S, K, model, name, words, made, before):
    q = words[:900].replace('"', "'")
    try:
        if name == "edit_image":
            if not before or not os.path.isfile(before):
                return None
            return verdict(K.quick(model, [{"type": "text", "text": EDIT % q}, S._part(before), S._part(made)], 200))
        with tempfile.TemporaryDirectory(prefix="look-") as d:
            fs, gap = frames(made, d)
            if len(fs) < 3:
                return None
            own = " The video began with a picture the person gave: what is in the first picture is right." if before else ""
            return verdict(K.quick(model, [{"type": "text", "text": FILM % (q, len(fs), gap, own)}] + [S._part(f, 448) for f in fs], 700))
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("look at what was made: %s" % type(e).__name__)
        return None


def after(S, K, chat, name, args, make, model, emit, stopped, stage):
    """Around make_video and edit_image: make(args) -> (text, images, paths)."""
    t0 = time.time(); text, imgs, paths = make(args); took = time.time() - t0
    ends = (".mp4", ".webm", ".mov", ".mkv") if name == "make_video" else (".png", ".jpg", ".jpeg", ".webp")
    it = lambda ps: next((p for p in ps if p.lower().endswith(ends) and os.path.isfile(p)), "")
    if str(text).startswith(("Error", "Not done")) or not it(paths) or stopped():
        return text, imgs, paths
    what = "video" if name == "make_video" else "changed picture"
    words = str(args.get("prompt") or args.get("instruction") or K.last_user_text(chat)); before = args.get("start_image") if name == "make_video" else args.get("image_path"); again = False
    try:
        stage("looking at it"); bad = judge(S, K, model, name, words, it(paths), before)
        if bad and took <= QUICK and not stopped():
            emit("notice", "The first try wasn't right (%s). I'm making it once more." % bad)
            t2, i2, p2 = make(args)
            if it(p2) and not str(t2).startswith(("Error", "Not done")):
                again = True; stage("looking at it"); b2 = judge(S, K, model, name, words, it(p2), before)
                text, imgs, paths, bad = t2, i2, p2, b2
    except K.StoppedByUser:
        return text, imgs, paths
    return text + _note(what, bad, again), imgs, paths


def _note(what, bad, again=False):
    if bad:
        return "\n[KryoSuite looked at this %s and it is NOT right: %s.%s Say so honestly in one sentence, don't call it finished or correct, and offer to try it another way.]" % (what, bad, " It was tried twice." if again else "")
    return "\n[KryoSuite couldn't check this %s. Say that it is ready, and claim nothing about how good it is.]" % what if bad is None else "\n[KryoSuite looked at this %s: no clear mistakes.]" % what


ENDS = (".mp4", ".webm", ".mov", ".mkv", ".png", ".jpg", ".jpeg", ".webp")


def outside(S, K, b):
    """The tools of OpenCode and Claude Code ask here before their model hears "saved". They don't say which chat asks: so only when exactly one chat is at work, and it is one of those
    (KryoSuite's own agent looks itself). No second try by itself here. {"say": "" = nothing is claimed}"""
    now = [c for c in list(K.state["live"].values()) if isinstance(c, dict)]; name, made, before = b.get("tool"), str(b.get("path") or ""), str(b.get("before") or "")
    if not K.settings().get("look_after") or len(now) != 1 or K.harness_of(now[0]) == "direct" or now[0]["id"] in K.state["stops"] or name not in TOOLS + ("make_image",):
        return {"say": ""}
    model, shut = K.answer_model(now[0]), K.settings().get("blocked_paths") or []
    if not S.sees(model) or any(p and (not p.lower().endswith(ENDS) or not os.path.isfile(p) or K.nogo.hit(p, shut)) for p in (made, before)) or not made:
        return {"say": ""}
    words = str(b.get("words") or "")[:2000]
    try:
        bad = S.look(model, words, made, [], "") if name == "make_image" else judge(S, K, model, name, words, made, before)
    except K.StoppedByUser:
        return {"say": ""}
    return {"say": _note({"make_video": "video", "edit_image": "changed picture"}.get(name, "picture"), bad)}
