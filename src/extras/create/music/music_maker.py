# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# music_maker.py - songs with YuE2 3B or ACE-Step 1.5 XL through a ComfyUI of its own that is closed afterwards. Standard library only.
#   make_music("warm acoustic folk, 96 BPM", "[Verse]\n...", seconds=120)      model="ace" for the other one, cover_of=<song file> for a cover
#   music_maker.py --once <file.flac>  makes a few seconds of a song and ends (the test after adding). With --cover it then makes a cover of that song: the file is the cover
# Style and lyrics are sent exactly as typed.
import datetime, json, os, random, re, sys, threading, time, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import box  # noqa: E402

SPECS = {
    "yue2": {"title": "YuE2 3B", "job": "yue2.json", "need_mb": 8000, "seconds": (1, 900),
             "needs": ["yue2_3b_int8_convrot.safetensors"]},
    "ace": {"title": "ACE-Step 1.5 XL SFT", "job": "ace.json", "need_mb": 10800, "seconds": (10, 600),
            "needs": ["acestep_v1.5_xl_sft_bf16.safetensors", "qwen_0.6b_ace15.safetensors", "qwen_4b_ace15.safetensors", "ace_1.5_vae.safetensors"]},
}
COVER = "sheetsage2_bf16.safetensors"      # listens to a song for a cover
job_lock = threading.Lock()
NOTE = None        # set for the try after adding: an AMD card is written into the problem report


def small_one():
    """The settings of the song maker for AMD and Intel cards (songs_small.py), {} when that one isn't added. It takes the place of "ace" where the big one isn't here."""
    cfg = box.config("music")
    if cfg and all(box.model(cfg, n) for n in SPECS["ace"]["needs"]):
        return {}
    return next((c for c in box.rows("music") if c.get("program")), {})


def missing(names):
    if names == SPECS["ace"]["needs"] and small_one():
        import songs_small
        return songs_small.missing(small_one())
    cfg = box.config("music")
    return [n for n in names if not box.model(cfg, n)]


# ---- building the job ----
def hints(style):
    """ACE-Step's node demands a tempo, key and beat. Read them from the style when they are there; the text itself is not touched."""
    out = {}
    m = re.search(r"\b(\d{2,3})\s*-?\s*bpm\b", style, re.I)
    if m and 10 <= int(m.group(1)) <= 300:
        out["bpm"] = int(m.group(1))
    m = re.search(r"(?<!\w)(\d)/(4|8)(?!\w)", style)
    if m and m.group(1) in "2346":
        out["timesignature"] = m.group(1)
    m = (re.search(r"(?:\bin|\bkey of|\bkey:)\s+([A-G][#b]?)\s+(major|minor)\b", style)
         or re.search(r"\b([B-G][#b]?|A[#b])\s+(major|minor)\b", style))
    if m and m.group(1) not in ("Cb", "Fb", "E#", "B#"):
        out["keyscale"] = "%s %s" % m.groups()
    return out


def build(model, style, lyrics="", seconds=120, seed=None, loras=(), plan="full", cover=None, steps=None, **ace):
    """Return (ComfyUI API job, seed). plan (YuE2): full | melody | off. ace: bpm, keyscale, timesignature, language."""
    if model not in SPECS:
        raise ValueError("Unknown music model: %s" % model)
    if not (style.strip() or lyrics.strip()):
        raise ValueError("Type a style or some lyrics first.")
    lo, hi = SPECS[model]["seconds"]
    seconds = float(seconds)
    if not lo <= seconds <= hi:
        raise ValueError("%s makes songs of %d to %d seconds." % (SPECS[model]["title"], lo, hi))
    if plan not in ("full", "melody", "off"):
        raise ValueError("plan must be full, melody or off")
    if cover and model != "yue2":
        raise ValueError("Covers are a YuE2 feature.")
    with open(os.path.join(HERE, SPECS[model]["job"]), encoding="utf-8") as f:
        wf = json.load(f)
    seed = random.randint(1, 2**48) if seed is None else int(seed)
    enc = wf["encode"]["inputs"]
    if model == "yue2":
        if ace:
            raise ValueError("Only for ACE-Step: %s" % ", ".join(ace))
        mode = "melody" if cover else ("full" if plan == "off" else plan)
        enc.update(style=style, lyrics=lyrics, max_duration=seconds, seed=seed, mode=mode)
        if cover:
            wf["heard"] = {"class_type": "LoadAudio", "inputs": {"audio": cover}}
            wf["ears"] = {"class_type": "AudioEncoderLoader", "inputs": {"audio_encoder_name": "sheetsage2_bf16.safetensors"}}
            wf["abc"] = {"class_type": "SheetSage2AudioToABC", "inputs": {"audio_encoder": ["ears", 0], "audio": ["heard", 0], "mode": mode}}
        elif plan == "off":
            del wf["abc"]
            enc.update(abc="", cfg_scale=1.01)
        else:
            wf["abc"]["inputs"].update(style=style, lyrics=lyrics, seed=seed, mode=mode)
    else:
        bad = set(ace) - {"bpm", "keyscale", "timesignature", "language"}
        if bad:
            raise ValueError("Unknown setting: %s" % ", ".join(sorted(bad)))
        enc.update(tags=style, lyrics=lyrics, duration=seconds, seed=seed)
        enc.update(hints(style))
        enc.update({k: v for k, v in ace.items() if v is not None})
        wf["latent"]["inputs"]["seconds"] = seconds
    wf["sampler"]["inputs"]["seed"] = seed
    if steps:
        wf["sampler"]["inputs"]["steps"] = int(steps)
    add_loras(wf, model, loras)
    return wf, seed


def add_loras(wf, model, loras):
    """Chain add-ons after the loader. YuE2 add-ons can change composer (CLIP) and sound (MODEL); ACE-Step ones only MODEL."""
    src = "ckpt" if model == "yue2" else "unet"
    last = src
    made = []
    for i, item in enumerate(loras or ()):
        name, strength = (item, 1.0) if isinstance(item, str) else item
        nid = "lora_%d" % i
        if model == "yue2":
            wf[nid] = {"class_type": "LoraLoader", "inputs": {"model": [last, 0], "clip": [last, 1], "lora_name": name,
                                                               "strength_model": float(strength), "strength_clip": float(strength)}}
        else:
            wf[nid] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": [last, 0], "lora_name": name, "strength_model": float(strength)}}
        last = nid
        made.append(nid)
    if made:
        for k, n in wf.items():
            if k not in made:
                for kk, v in n["inputs"].items():
                    if isinstance(v, list) and v[0] == src and v[1] in ((0, 1) if model == "yue2" else (0,)):
                        n["inputs"][kk] = [last, v[1]]


def start_comfy(*a):       # the app says "getting ready" when it passes here
    pass


def run_job(engine, wf, minutes):          # the app says "making the song" when it passes here
    if engine is None:
        return None
    out = engine.run(wf, minutes).get("save")
    if not out:
        raise RuntimeError("No song came back")
    return out[0]


def save_out(data, src_name, style, root, info):
    folder = os.path.join(root, datetime.date.today().isoformat())
    os.makedirs(folder, exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", style)[:50].strip("-").lower() or "song"
    base = os.path.join(folder, "%s_%s_%s" % (time.strftime("%H%M%S"), slug, uuid.uuid4().hex[:4]))
    path = base + (os.path.splitext(src_name)[1] or ".flac")
    with open(path, "wb") as f:
        f.write(data)
    with open(base + ".prompt.json", "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    return path


def make_music(style, lyrics="", seconds=120, model="yue2", loras=(), seed=None, cover_of=None, out_dir=None, minutes=120, **settings):
    """Make one song and return the path of the file."""
    wf, seed = build(model, style, lyrics, seconds, seed, loras, cover=cover_of, **settings)      # wrong settings fail before any card is touched
    if cover_of and not os.path.isfile(cover_of):
        raise ValueError("That song isn't there any more.")
    spec, cfg = SPECS[model], box.config("music")
    if model == "ace" and small_one():
        return make_small(small_one(), style, lyrics, seconds, seed, out_dir, minutes, settings)
    gone = missing(spec["needs"] + ([COVER] if cover_of else []) + [l if isinstance(l, str) else l[0] for l in loras or ()])
    if gone:
        raise RuntimeError("%d of its files are missing: %s" % (len(gone), ", ".join(gone)))
    with job_lock:
        t0 = time.time()
        start_comfy(None)

        def job(engine):
            if cover_of:
                wf["heard"]["inputs"]["audio"] = engine.put(cover_of)
            return run_job(engine, wf, minutes)
        (name, data), card = box.on_cards(cfg, spec["need_mb"], job, what="song maker", note=NOTE)
        return save_out(data, name, style, out_dir or box.work(cfg, "out"), {
            "kind": "music", "engine": spec["title"], "style": style, "lyrics": lyrics, "seed": seed, "asked_seconds": seconds,
            "loras": list(loras or ()), "settings": settings, "cover_of": cover_of, "card": card and card["name"], "took_seconds": round(time.time() - t0, 1)})


def make_small(cfg, style, lyrics, seconds, seed, out_dir, minutes, settings, note=None):
    import songs_small
    gone = songs_small.missing(cfg)
    if gone:
        raise RuntimeError("%d of its files are missing: %s" % (len(gone), ", ".join(gone)))
    known = dict(hints(style), **{k: v for k, v in settings.items() if k in ("bpm", "keyscale", "timesignature", "language") and v is not None})
    with job_lock:
        t0 = time.time()
        start_comfy(None)
        (name, data), card = songs_small.make(cfg, songs_small.request(cfg, style, lyrics, seconds, seed, settings.get("steps"), **known), minutes, tell=lambda: run_job(None, None, minutes), note=note)
        return save_out(data, name, style, out_dir or box.work(cfg, "out"), {
            "kind": "music", "engine": cfg.get("title") or "ACE-Step 1.5", "style": style, "lyrics": lyrics, "seed": seed, "asked_seconds": seconds, "loras": [], "settings": settings, "cover_of": None,
            "card": card and card["name"], "took_seconds": round(time.time() - t0, 1)})


def try_small(cfg, to):
    """The try after adding: ten seconds with few steps. Card, times and the kind of an error go into the problem report, no words."""
    made = make_small(cfg, "calm piano, 90 BPM", "", 10, 7, os.path.dirname(os.path.abspath(to)), 60, {"steps": 8}, "song")
    os.replace(made, to)
    os.remove(os.path.splitext(made)[0] + ".prompt.json")


if __name__ == "__main__":
    if "--once" in sys.argv and small_one():
        with box.turn():
            try_small(small_one(), sys.argv[sys.argv.index("--once") + 1])
        print(json.dumps({"ok": True, "engine": "small"}))
    elif "--once" in sys.argv:
        import shutil
        NOTE = "song"
        to = sys.argv[sys.argv.index("--once") + 1]
        which = next((k for k, s in SPECS.items() if not missing(s["needs"])), "yue2")
        lo = SPECS[which]["seconds"][0]
        place = os.path.dirname(os.path.abspath(to))
        with box.turn():
            made = make_music("calm piano, 90 BPM", "" if which == "ace" else "[Verse]\nLa la la", seconds=max(5, lo), model=which, seed=7, steps=8, out_dir=place)
            if "--cover" in sys.argv:
                first, made = made, make_music("slow strings", seconds=5, seed=7, steps=8, cover_of=made, plan="melody", out_dir=place)
                os.remove(first)
                os.remove(os.path.splitext(first)[0] + ".prompt.json")
        shutil.move(made, to)
        os.remove(os.path.splitext(made)[0] + ".prompt.json")
        print(json.dumps({"ok": True, "engine": which}))
