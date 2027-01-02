# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# tatami.py - a surface for 3D and games: a picture of it, or words -> colour, bumps, height, roughness and shadows. On any PC; places, models and memory come from the maker.json that "Add features" writes.
#   from tatami import run
#   run(image="wall.png")            r["files"] = {basecolor, normal, height, roughness, ao}     run(prompt="old red bricks")   the words go to the painter exactly as typed; also r["files"]["texture"]
#   python tatami.py --tiny pic.png out.png      the try after adding: all five maps, small
# The pictures engine runs hidden, for this one job, and is closed afterwards, so the card is really free again. Standard library only.
import json, os, random, re, shutil, subprocess, sys, time, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import box  # noqa: E402
sys.path.remove(os.path.dirname(HERE))
CFG = box.config("materials")
MODELS = CFG.get("work") or HERE
NEED_FREE_MB = int(CFG.get("need_mb") or 9500)
MAPS = ("basecolor", "normal", "height", "roughness", "ao")
MAX_SIDE = 2048                  # the maps were made for squares of 1024 to 2048
PAINTERS = ("z_image_turbo_int8_convrot.safetensors", "z_image_turbo_bf16.safetensors")
READERS = ("qwen_3_4b_fp8_mixed.safetensors", "qwen_3_4b.safetensors", "qwen_3_4b_fp4_mixed.safetensors")
NAMES = ["qwen_image_edit_2509_int8_convrot.safetensors"] + ["comfy_tatami_%s.safetensors" % m for m in MAPS]
missing = lambda names: [n for n in names if not box.model(CFG, n)]


def fit(w, h):
    """Whole steps of 16, longest side at most MAX_SIDE."""
    s = min(1.0, MAX_SIDE / max(w, h))
    return max(16, round(w * s / 16) * 16), max(16, round(h * s / 16) * 16)


def build(image=None, prompt=None, seamless=True, seed=1, size=None, side=1024, maps=MAPS):
    """image = its name inside the engine; size = its width and height."""
    with open(os.path.join(HERE, "workflows", "tatami_i2mat.json" if image else "tatami_t2mat_zimage.json"), encoding="utf-8") as f:
        wf = json.load(f)
    of = lambda kind: [k for k, n in wf.items() if n["class_type"] == kind]
    if image:
        load = of("LoadImage")[0]
        wf[load]["inputs"] = {"image": image}
        if size and fit(*size) != tuple(size):
            w, h = fit(*size)
            for n in wf.values():
                for k, v in n["inputs"].items():
                    if v == [load, 0]:
                        n["inputs"][k] = ["fit", 0]
            wf["fit"] = {"class_type": "ImageScale", "inputs": {"image": [load, 0], "upscale_method": "lanczos", "width": w, "height": h, "crop": "disabled"}}
        for k in of("SeamlessTiling") + of("SeamlessTilingVAE"):
            wf[k]["inputs"].update(tile_x=bool(seamless), tile_y=bool(seamless))
    else:
        wf["57:27"]["inputs"]["text"] = prompt
        wf["57:3"]["inputs"]["seed"] = seed
        wf["57:13"]["inputs"].update(width=side, height=side)
        for k, names in (("57:28", PAINTERS), ("57:30", READERS)):
            have = [n for n in names if box.model(CFG, n)]
            if not have:
                raise RuntimeError("Missing model files: " + names[0])
            wf[k]["inputs"]["unet_name" if k == "57:28" else "clip_name"] = have[0]
    for k in of("SaveImageAdvanced"):
        if wf[k]["inputs"]["filename_prefix"][len("tatami_"):] not in maps:
            wf.pop(k)
    need, todo = set(), [k for k, n in wf.items() if n["class_type"].startswith("SaveImage")]          # only what these maps need
    while todo:
        k = todo.pop()
        if k not in need:
            need.add(k)
            todo += [v[0] for v in wf[k]["inputs"].values() if isinstance(v, list) and len(v) == 2 and v[0] in wf]
    return {k: n for k, n in wf.items() if k in need}


def look(path):
    """{"w", "h", "seamless"} of a picture. seamless: opposite edges go on into each other, so the maps have to as well. Runs in the makers' Python, which can read pictures."""
    r = subprocess.run([box.python(CFG), "-X", "utf8", "-X", "pycache_prefix=" + box.work(CFG, "pycache"), box.START, CFG["file"], os.path.abspath(__file__), "--look", path], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120, env={k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}, creationflags=box.NOWIN)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        raise ValueError("That picture could not be read. Use a PNG or JPG.")


def _look(path):
    from PIL import Image, ImageOps
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        w, h = im.size
        n, raw = 256, im.convert("L").resize((256, 256), Image.BOX).tobytes()
    col = lambda a, b: sum(abs(raw[y * n + a] - raw[y * n + b]) for y in range(n)) / n
    row = lambda a, b: sum(abs(raw[a * n + x] - raw[b * n + x]) for x in range(n)) / n
    whole = True
    for diff in (col, row):
        inside = sorted(diff(i, i + 1) for i in range(0, n - 1, 3))
        whole = whole and diff(n - 1, 0) <= 1.6 * inside[int(len(inside) * 0.9)] + 1.0
    return {"w": w, "h": h, "seamless": whole}


def run(image=None, prompt=None, seamless=None, painter=None, seed=None, out=None, progress=None, side=1024, maps=MAPS, lock=False):
    """-> {"files": {map: path}, "path", "seconds_taken", ...}. painter is there for the first install's page; here there is one painter."""
    if bool(image) == bool((prompt or "").strip()):
        raise ValueError("Give a picture of a surface or words, one of the two.")
    if image and not os.path.isfile(image):
        raise ValueError("Picture not found.")
    gone = missing(NAMES) if CFG else NAMES[:1]
    if gone:
        raise RuntimeError("Missing model files: " + ", ".join(gone))
    seen = look(image) if image else None
    whole = True if prompt else seen["seamless"] if seamless is None else bool(seamless)
    seed = random.randint(1, 2 ** 48) if seed is None else int(seed)
    t0, files = time.time(), {}
    job = lambda e: e.run(build(e.put(image) if image else None, prompt, whole, seed, (seen["w"], seen["h"]) if seen else None, side, maps))
    back, card = box.on_cards(CFG, NEED_FREE_MB, job, progress, what="material maker")
    folder = os.path.join(out or os.path.join(box.work(CFG), "out"), "%s_%s" % (time.strftime("%Y-%m-%d_%H%M%S"), uuid.uuid4().hex[:4]))
    os.makedirs(folder)
    for rows in back.values():
        for name, data in rows:
            m = re.match(r"tatami_([a-z]+)_", name)
            if m:
                files[m[1]] = os.path.join(folder, m[1] + os.path.splitext(name)[1])
                with open(files[m[1]], "wb") as f:
                    f.write(data)
    gone = [m for m in maps if m not in files]
    if gone:
        shutil.rmtree(folder, ignore_errors=True)
        raise RuntimeError("Not all maps came back: " + ", ".join(gone))
    return {"kind": "material", "files": files, "path": files[maps[0]], "prompt_sent": prompt, "source": image, "seamless": whole, "seed": seed, "card": card["name"] if card else None, "seconds_taken": round(time.time() - t0, 1)}


if __name__ == "__main__":
    if sys.argv[1] == "--look":
        print(json.dumps(_look(sys.argv[2])))
    elif sys.argv[1] == "--tiny":              # both ways: a picture's maps, then words -> texture and one map
        with box.turn():
            d = box.work(CFG, "try-" + uuid.uuid4().hex[:8])
            try:
                a = run(image=sys.argv[2], out=d)
                b = run(prompt="old red bricks", seed=7, side=512, maps=("normal",), out=d) if not missing(PAINTERS[:1]) or not missing(PAINTERS[1:]) else {}
                shutil.copyfile(a["path"], sys.argv[3])
                print(json.dumps({"maps": sorted(a["files"]), "words": sorted(b.get("files") or []), "seconds": a["seconds_taken"]}))
            finally:
                shutil.rmtree(d, ignore_errors=True)
