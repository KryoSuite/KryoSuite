# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# songs_small.py - songs with ACE-Step 1.5 through acestep.cpp: one small program for AMD and Intel cards (Vulkan), or the processor. Used by music_maker.py when maker.json has "program".
# Style and lyrics go out exactly as typed: the part of the program that would rewrite the style or make up lyrics is switched off for every song.
import json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import box, small  # noqa: E402

WHAT = "song maker"


def files(cfg):
    return [os.path.join(os.path.normpath(cfg["program"]), "ace-server.exe")] + [os.path.join(os.path.normpath(cfg["songs"]), n) for n in (cfg["composer"], cfg["sound"], cfg["reader"], cfg["finisher"])]


def missing(cfg):
    return [os.path.basename(p) for p in files(cfg) if not os.path.isfile(p)]


def request(cfg, style, lyrics, seconds, seed, steps=None, **known):
    """known: bpm, keyscale, timesignature that stand in the style already (music_maker.hints)."""
    stem = lambda n: os.path.splitext(n)[0]
    r = {"caption": style if style else " ", "lyrics": lyrics if lyrics.strip() else "[Instrumental]", "use_cot_caption": False, "lm_mode": "generate", "duration": float(seconds), "seed": int(seed) % 2**31, "lm_seed": int(seed) % 2**31,
         "lm_batch_size": 1, "synth_batch_size": 1, "guidance_scale": float(cfg.get("guidance", 7.0)), "shift": 3.0, "lm_model": stem(cfg["composer"]), "synth_model": stem(cfg["sound"]), "vae": stem(cfg["finisher"]), "output_format": "wav24"}
    if steps:
        r["inference_steps"] = int(steps)
    if known.get("language"):
        r["vocal_language"] = known.pop("language")
    r.update({k: v for k, v in known.items() if v is not None})
    return r


def _job(p, path, body, end):
    i = json.loads(p.ask("POST", path, body))["id"]
    if not re.fullmatch(r"[\w-]{1,64}", str(i)):
        raise small.Trouble("no answer", WHAT)
    while time.time() < end:
        p.alive()
        s = json.loads(p.ask("GET", "/job?id=%s" % i)).get("status")
        if s == "done":
            return p.ask("GET", "/job?id=%s&result=1" % i, timeout=600)
        if s != "running":
            raise small.Trouble(p.kind("stopped"), WHAT)
        time.sleep(0.5)
    raise small.Trouble("too slow", WHAT)


def sound_in(body):
    """The WAV out of the program's answer. It says itself how long it is, so nothing in the sound can be taken for the end."""
    at = body.find(b"\r\n\r\n") + 4
    if at < 4 or body[at:at + 4] != b"RIFF" or body[at + 8:at + 12] != b"WAVE":
        raise small.Trouble("no sound", WHAT)
    n = int.from_bytes(body[at + 4:at + 8], "little") + 8
    if n < 1000 or at + n > len(body):
        raise small.Trouble("no sound", WHAT)
    return body[at:at + n]


def ways(cfg, card):
    """How it is tried, one after the other: as it should be, with less memory, on the processor."""
    dev = ["--device", card["device"]] if card and card["device"] else []
    return ([(card, dev), (card, dev + ["--no-batch-cfg", "--vae-chunk", "256"])] if card else []) + [(None, ["--device", "CPU"])]


def make(cfg, req, minutes=120, tell=lambda *a: None, note=None, port=0):
    """-> ((name, sound), card or None). note: a name for it in the problem report, every try gets a line there."""
    exe, end, last = files(cfg)[0], time.time() + minutes * 60, None
    card = small.card(cfg)
    small.make_room(card, int(cfg.get("need_mb") or 8000), WHAT)
    for c, more in ways(cfg, card):
        if last and c and last.kind != "memory":
            continue                             # only a lack of memory gets better with less memory
        n = note and small.Note(cfg, note, c)
        try:
            with small.Program(cfg, [exe, "--models", os.path.normpath(cfg["songs"])] + more, what=WHAT, port=port) as p:
                tell()
                song = json.loads(_job(p, "/lm", req, end))[0]
                song.update({k: req[k] for k in ("caption", "lyrics", "seed", "duration")})         # whatever it wrote there: the person's own words stay
                out = sound_in(_job(p, "/synth", song, end))
            if n:
                n.done()
            return ("song.wav", out), c
        except small.Trouble as e:
            if n:
                n.done(e)
            if e.kind == "too slow":
                raise                        # no time left for another way
            last = e
        except BaseException as e:
            if n:
                n.done(e)
            raise
    raise box.OutOfMemory("out of memory") if last.kind == "memory" else last
