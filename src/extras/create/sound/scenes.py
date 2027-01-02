# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""One sound for each scene of a video, laid under it. "Sound from a description of your video": it fits what is to be seen, it does not follow single steps or hits.
  plan(video)            -> [{"from", "to", "pictures": [times]}], from the cuts in the video; nothing is made, no model needed
  pictures(video, plan, folder)  two small pictures of each scene, for a chat model that can see
  ASK                    what that model is asked; its answer is one plain sentence, shown to the person, who can change it
  lines(text, n)         the person's text -> one line for each scene, unchanged
  lay(video, plan, wavs, out)    the sounds one after the other with short soft changes, under the untouched pictures
Standard library only. ff = the folder with ffmpeg.exe and ffprobe.exe."""
import json, os, re, subprocess

NOWIN = 0x08000000
LONGEST, SHORTEST, SOFT = 30.0, 1.0, 0.25                   # seconds: the sound model's longest; shorter scenes join the one before; how long one sound goes over into the next
ASK = "These pictures are from one scene of a video, in order. Write one plain English sentence that says which sounds are heard there: what makes them, where, and how loud. No music and no speech unless they can be seen. Only the sentence."


def run(ff, tool, args, err=False):
    r = subprocess.run([os.path.join(ff, tool + ".exe"), "-hide_banner"] + args, capture_output=True, stdin=subprocess.DEVNULL, timeout=3600, creationflags=NOWIN)
    if r.returncode:
        raise ValueError("This video could not be read." if tool == "ffprobe" or err else "The video could not be put together.")
    return (r.stderr if err else r.stdout).decode("utf-8", "replace")


def length(ff, video):
    d = json.loads(run(ff, "ffprobe", ["-v", "error", "-show_streams", "-show_format", "-of", "json", video]))
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")), None)
    if not v:
        raise ValueError("There are no moving pictures in this file.")
    return float(v.get("duration") or d.get("format", {}).get("duration") or 0)


def split(seconds, cuts):
    """Scenes from the times of the cuts: none under a second, none over 30."""
    at = [0.0]
    for c in sorted(cuts):
        if c - at[-1] >= SHORTEST and seconds - c >= SHORTEST:
            at.append(c)
    out = []
    for a, b in zip(at, at[1:] + [seconds]):
        n = int((b - a - 1e-6) // (LONGEST - SOFT)) + 1
        out += [{"from": round(a + (b - a) * i / n, 3), "to": round(a + (b - a) * (i + 1) / n, 3)} for i in range(n)]
    return out


def plan(ff, video):
    s = length(ff, video)
    if s < 0.5:
        raise ValueError("This video is too short for a sound.")
    said = run(ff, "ffmpeg", ["-i", video, "-an", "-vf", "scale=320:-2,select='gt(scene,0.3)',showinfo", "-f", "null", "-"], True)
    out = split(s, [float(x) for x in re.findall(r"pts_time:([\d.]+)", said)])
    for p in out:
        p["pictures"] = [round(p["from"] + (p["to"] - p["from"]) * k, 3) for k in (0.25, 0.75)]
    return out


def pictures(ff, video, scenes, folder):
    """-> [[file, file], ...]"""
    out = []
    for i, p in enumerate(scenes):
        out.append([os.path.join(folder, "scene%02d-%d.jpg" % (i + 1, k)) for k in range(len(p["pictures"]))])
        for t, f in zip(p["pictures"], out[-1]):
            run(ff, "ffmpeg", ["-v", "error", "-y", "-ss", "%.3f" % t, "-i", video, "-frames:v", "1", "-vf", "scale='min(768,iw)':-2", f])
    return out


def lines(text, n):
    """The words as they were typed: one line for all scenes, or one for each."""
    rows = [r for r in text.replace("\r\n", "\n").split("\n") if r.strip()]
    if len(rows) == 1:
        return rows * n
    if len(rows) != n:
        raise ValueError("Your video has %d scene%s. Write one line for each, or one line for all of them." % (n, "" if n == 1 else "s"))
    return rows


def seconds(scenes, i):
    """How long the sound of this scene has to be: a little longer than the scene where the next one comes in softly."""
    return min(LONGEST, scenes[i]["to"] - scenes[i]["from"] + (SOFT if i + 1 < len(scenes) else 0))


def lay(ff, video, scenes, wavs, out, only=None):
    """wavs: one for each scene, seconds() long. out = the video with sound, only = the sound alone (.wav)"""
    chain, last = [], "a0"
    for i in range(len(wavs)):
        chain.append("[%d:a]aresample=48000,apad,atrim=0:%.3f,asetpts=N/SR/TB[a%d]" % (i, seconds(scenes, i), i))
    for i in range(1, len(wavs)):
        chain.append("[%s][a%d]acrossfade=d=%.2f:c1=tri:c2=tri[m%d]" % (last, i, SOFT, i))
        last = "m%d" % i
    wav = only or out + ".sound.wav"
    run(ff, "ffmpeg", ["-v", "error", "-y"] + [x for w in wavs for x in ("-i", w)] + ["-filter_complex", ";".join(chain), "-map", "[%s]" % last, "-c:a", "pcm_s24le", wav])
    try:
        run(ff, "ffmpeg", ["-v", "error", "-y", "-i", video, "-i", wav, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out])
    finally:
        if not only and os.path.exists(wav):
            os.remove(wav)
