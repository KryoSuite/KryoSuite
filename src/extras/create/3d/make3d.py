# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# make3d.py - picture -> 3D and words -> 3D for KryoSuite, on any PC. Standard library only; places, models and memory come from the maker.json that "Add features" writes.
#   from make3d import image_to_3d, text_to_3d
#   r = image_to_3d("pic.png")                r["glb"], r["stl"], r["print_check"], r["seconds"]
#   r = text_to_3d("a red toy car")           the words go to the picture maker exactly as typed (helper switched off)
#   python make3d.py --tiny pic.png out.glb   a rough one in a few steps: the try after adding       --print-test out.stl   only the finishing, on the processor
# The pictures engine runs hidden, for this one job, and is closed afterwards, so the card is really free again.
import argparse, datetime, json, os, random, re, shutil, struct, subprocess, sys, threading, time, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import box
sys.path.remove(os.path.dirname(HERE))
OutOfMemory = box.OutOfMemory
CFG = box.config("3d")
OUT = os.environ.get("KRYO_3D_OUT") or os.path.join(CFG.get("work") or HERE, "out")
NEED_FREE_MB = int(CFG.get("need_mb") or 9500)
NAMES = ["trellis_2_int8_convrot.safetensors", "trellis_2_shape_vae_bf16.safetensors", "trellis_2_texture_vae_bf16.safetensors", "dino_v3_vit_l.safetensors"]
MODELS = CFG.get("work") or HERE
NAMES_FREE = ["ss_flow_img_dit_L_16l8_fp16.safetensors", "ss_dec_conv3d_16l8_fp16.safetensors", "slat_flow_img_dit_L_64l8p2_fp16.safetensors", "slat_dec_mesh_swin8_B_64l8m256c_fp16.safetensors", "slat_dec_gs_swin8_B_64l8gs32_fp16.safetensors", "dinov2_large_registers.safetensors"]
_have = lambda names: [box.model(CFG, n) or n for n in names]            # whole paths; one that isn't there stays a bare name
missing = lambda names: [os.path.basename(n) for n in names if not os.path.isfile(os.path.join(MODELS, n))]
# Two makers in colour: "trellis2" (finer, but its picture reader DINOv3 has to be fetched from Meta by the person) and "trellis" (free licences only, nodes\\kryo_trellis1.py).
# The app asks for "trellis2" and means "the one in colour"; what was really used is said in r["engine"].
USES = "trellis" if missing(_have(NAMES)) and not missing(_have(NAMES_FREE)) or CFG.get("model") == "trellis" else "trellis2"
FILES = {"trellis2": _have(NAMES_FREE if USES == "trellis" else NAMES)}
BIREFNET = box.model(CFG, "birefnet.safetensors") or os.path.join(MODELS, "birefnet.safetensors")
DETAIL = 1024                # at 1536 smooth things got rings and grooves, at 1024 they are smooth, and it takes half the time
FULL = {"detail": 1024, "remesh": 768, "faces": 700000, "paint": 4096, "bumps": 2048, "shade": 1024}
SMALL = {"detail": 512, "remesh": 512, "faces": 300000, "paint": 2048, "bumps": 1024, "shade": 512}      # the last resort when memory runs out, always said in r["resolution"]
TINY = {"detail": 1024, "remesh": 256, "faces": 40000, "paint": 1024, "bumps": 512, "shade": 256, "steps": 3}
if USES == "trellis":         # its shape and colours have 256 steps across; the finest paint comes from the picture itself (finish\\repaint.py)
    DETAIL = 256
    FULL = {"detail": 256, "remesh": 512, "faces": 400000, "paint": 4096, "bumps": 2048, "shade": 1024, "steps": 25}
    SMALL = {"detail": 256, "remesh": 384, "faces": 200000, "paint": 2048, "bumps": 1024, "shade": 512, "steps": 25}
    TINY = {"detail": 256, "remesh": 256, "faces": 40000, "paint": 1024, "bumps": 512, "shade": 256, "steps": 3}
PAINT = 300                  # seconds the painting may take; on a very busy PC the model then comes without it
PREFER = None                # name of the card to try first
_lock = threading.Lock()


# ---------- the job ----------
def build(image_name, seed, has_cutout, level=None):
    v = dict(FULL, **(level or {}))
    with open(os.path.join(HERE, "workflows", "trellis2_image_to_glb.json"), encoding="utf-8") as f:
        wf = json.load(f)
    put = lambda k, **i: wf[k]["inputs"].update(i)
    put("image", image=image_name)
    if has_cutout:           # the PNG carries the outline itself; the mask of the loading step is 1-alpha, so turn it round
        wf.pop("bg_model")
        wf["mask"] = {"class_type": "InvertMask", "inputs": {"mask": ["image", 1]}}
    else:                    # "an owl on a branch" keeps its branch (nodes\\kryo_outline.py)
        wf["mask_first"] = wf["mask"]
        wf["mask"] = {"class_type": "KryoOutline", "inputs": {"image": ["image", 0], "mask": ["mask_first", 0]}}
    if USES == "trellis":    # one step of our own takes the place of all TRELLIS.2 steps; closing, paint and light stay
        for k in ("crop", "model", "shape_vae", "tex_vae", "dino", "cond", "shape", "colors") + tuple(k for k in wf if re.match(r"s\d_", k)):
            wf.pop(k)
        wf["make"] = {"class_type": "KryoPictureTo3D", "inputs": {"image": ["image", 0], "mask": ["mask", 0], "seed": seed, "steps": v["steps"], "cfg": 5.0}}
        for n in wf.values():
            for k, x in n["inputs"].items():
                if x in (["shape", 0], ["colors", 0]):
                    n["inputs"][k] = ["make", int(x[0] == "colors")]
    elif v["detail"] < 1024:   # the finer pass is left out: least memory
        wf.pop("s3_stage")
        wf.pop("s3_sample")
        put("shape", samples=["s2_sample", 0])
        put("s4_stage", positive=["s2_stage", 0], negative=["s2_stage", 1], shape_latent=["s2_sample", 0])
    else:                    # the makers' limit on surface points (nodes\\kryo_detail.py)
        wf["s3_stage"]["class_type"] = "KryoShapeStage"
        put("s3_stage", target_resolution=v["detail"], limit=49152)
    put("solid", resolution=v["remesh"])
    put("light", target_face_count=v["faces"])
    put("uv", resolution=v["paint"])
    put("bake", texture_size=v["paint"])
    put("normal", resolution=v["bumps"])
    put("ao", resolution=v["shade"])
    for i, k in enumerate(k for k, n in wf.items() if n["class_type"] == "KSampler"):
        put(k, seed=seed + i, **({"steps": v["steps"]} if v.get("steps") else {}))
    return wf


def levels():
    """What this PC makes, best first."""
    first = dict(FULL, **(CFG.get("level") or {}))
    return [first] + ([SMALL] if first["detail"] > SMALL["detail"] or first["paint"] > SMALL["paint"] else [])


def far(e, say):
    """What is being done right now, in plain words. The free maker's step writes how far it is into the job's own folder."""
    last, p = [None], os.path.join(getattr(e, "dir", None) or "", "temp", "temp", "kryo-step.txt")          # ComfyUI makes a "temp" of its own in the folder it is given

    def tick():
        try:
            with open(p) as f:
                n, steps = map(int, f.read().split())
        except (OSError, ValueError):
            return
        n -= 1
        s = "Closing the surface and painting it" if n > 2 * steps else "%s: %d%%" % (("Working out the details and colors", (n - steps) * 100 // steps) if n >= steps else ("Finding its shape", n * 100 // steps))
        if s != last[0]:
            last[0] = s
            say(s)
    return tick


def make(staged, seed, has_cutout, say, tiny=False):
    """-> ({step: [(name, bytes)]}, card, level, notes). Short of memory: the other card first, less detail only after that."""
    todo, notes = [TINY] if tiny else levels(), []
    while True:
        v = todo.pop(0)
        try:
            files, card = box.on_cards(CFG, NEED_FREE_MB, lambda e: e.run(build(e.put(staged), seed, has_cutout, v), tick=far(e, say)), say, PREFER, os.path.join(HERE, "nodes"), "3D maker")
            return files, card, v, notes
        except OutOfMemory as e:
            notes.append("detail %d: %s" % (v["detail"], e))
            if not todo:
                raise OutOfMemory("Not enough graphics memory. " + " | ".join(notes))
            say("Trying it with less detail")


# ---------- checking and finishing, on the processor ----------
def check_glb(data):
    """Beginning and contents of the 3D file itself."""
    if len(data) < 20 or data[:4] != b"glTF" or struct.unpack("<I", data[8:12])[0] != len(data):
        raise RuntimeError("The 3D file that came back is damaged")
    j = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]])
    prims = [p for m in j.get("meshes", []) for p in m.get("primitives", [])]
    faces = sum(j["accessors"][p["indices"]]["count"] // 3 for p in prims if "indices" in p)
    if not faces:
        raise RuntimeError("The 3D file that came back is empty")
    base = any("baseColorTexture" in m.get("pbrMetallicRoughness", {}) for m in j.get("materials", []))
    return {"faces": faces, "textured": base, "pictures_inside": len(j.get("images", [])), "bytes": len(data)}


def helper(script, args, seconds):
    """One of our own small programs, with the shared Python and its packages; the card is out of its sight."""
    cmd = [box.python(CFG), "-X", "utf8", "-X", "pycache_prefix=" + box.work(CFG, "pycache"), box.START, CFG["file"], os.path.join(HERE, *script)] + [str(a) for a in args]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=seconds, creationflags=box.NOWIN | 0x4000, env=dict(env, CUDA_VISIBLE_DEVICES="-1", KRYO_MESH=os.path.normpath(CFG["mesh"])))
    if r.returncode:
        raise RuntimeError("The shape check failed: " + (r.stderr or r.stdout).strip()[-600:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def mesh_tool(*args):
    return helper(["mesh_tools.py"], args, 1200)


def finish(step, glb, *more):
    """Finishing (finish\\finish.py). It can only make the model better: on any trouble the file stays as it was."""
    try:
        return helper(["finish", "finish.py"], [step, glb] + list(more), PAINT if step == "paint" else 180)
    except Exception as e:
        try:
            os.remove(glb + ".new.glb")
        except OSError:
            pass
        return {"step": step, "done": False, "why": type(e).__name__}


def front_turns(yaw, error):
    """Quarter turns that bring the side the picture shows to the front. 0 when nobody can say from where the picture was taken."""
    return round(yaw / 90) % 4 if yaw is not None and error is not None and error < 0.25 else 0


def make_stl(glb, size_mm=100.0, bed=(220, 220, 270), out=None):
    return mesh_tool("stl", glb, out or os.path.splitext(glb)[0] + ".stl", size_mm, *bed)


def image_to_3d(image_path, engine="trellis2", seed=None, size_mm=100.0, bed=None, progress=None, name=None, extra=None, add_base=False, alone=False, metal=False, **_):
    """Picture in, GLB + print-ready STL out. Returns a dict; r["glb"] is the file path. add_base=True: a thin base when it cannot stand by itself.
    r["stand"]: {"stands", "needs_base", "say", ...}; "say" is one plain sentence for the user, only there when there is something to say."""
    say = progress or (lambda s: None)
    if engine not in FILES:
        raise ValueError("That 3D maker isn't on this PC.")
    if not image_path or not os.path.isfile(image_path):
        raise ValueError("Picture not found: %s" % image_path)
    gone = missing(FILES[engine])
    if gone or not CFG:
        raise RuntimeError("Missing model files: " + ", ".join(gone))
    engine = USES
    seed = random.randint(1, 2**48) if seed is None else int(seed)
    bed = tuple(bed or CFG.get("bed") or (220, 220, 270))
    with _lock:
        t0 = time.time()
        tmp = box.work(CFG, "job-%d-%s" % (os.getpid(), uuid.uuid4().hex[:8]))          # box.py tidies such a folder up when a job was cut off
        try:
            staged = os.path.join(tmp, "in.png")
            say("Finding the object in the picture")
            cut = mesh_tool("cutout", image_path, staged)
            if cut["mode"] == "plain" and os.path.isfile(BIREFNET):       # a plain background still has the shadow on it, and that became a solid puddle under the model
                cut["mode"] = "busy"
            if cut["mode"] == "busy" and not os.path.isfile(BIREFNET):
                raise RuntimeError("This picture has a busy background and the background remover isn't here. A picture with a plain or see-through background works.")
            if cut["mode"] == "busy":
                staged = os.path.join(tmp, "whole" + os.path.splitext(image_path)[1].lower())
                shutil.copyfile(image_path, staged)
            say("Building the 3D model")
            files, card, level, notes = make(staged, seed, cut["mode"] != "busy", say)
            if not files.get("save"):
                raise RuntimeError("No 3D model came back")
            model = files["save"][0][1]
            info = check_glb(model)
            day = os.path.join(OUT, datetime.date.today().isoformat())
            os.makedirs(day, exist_ok=True)
            slug = re.sub(r"[^a-zA-Z0-9]+", "-", name or os.path.splitext(os.path.basename(image_path))[0])[:50].strip("-").lower() or "model"
            base = os.path.join(day, "%s_%s" % (time.strftime("%H%M%S"), slug))
            n, b0 = 1, base
            while os.path.exists(base + ".glb"):                          # two in the same second must not replace each other
                n, base = n + 1, "%s-%d" % (b0, n + 1)
            with open(base + ".glb", "wb") as f:
                f.write(model)
            say("Smoothing and painting the fine details")
            loose = finish("whole", base + ".glb", *([] if alone else ["many"]))          # what floats beside it goes first: the rest of the finishing measures the whole file
            done = [finish("round", base + ".glb"), loose]
            stand = finish("stand", base + ".glb")
            done.append(stand)
            painter = threading.Thread(target=lambda: done.append(finish("paint", base + ".glb", image_path, *(["metal"] if metal else []))), daemon=True)
            painter.start()
            prt = os.path.join(tmp, "print.glb")
            try:
                with open(prt, "wb") as f:
                    f.write(files["save_print"][0][1] if files.get("save_print") else model)
                done.append(dict(finish("whole", prt, *([] if alone else ["many"])), step="whole print"))
                if done[0].get("done"):
                    done.append(dict(finish("round", prt), step="round print"))
                flat = stand.get("info", {}).get("cut", 0)
                if flat or (add_base and stand.get("info", {}).get("needs_base")):      # the print gets the same slice or base
                    done.append(dict(finish("stand", prt, "cut=%s" % flat if flat else "base"), step="stand print"))
                pc = make_stl(prt, size_mm, bed, base + ".stl")
            except Exception as e:            # the coloured model is still good even if the print version fails
                pc = {"error": str(e)}
            finally:
                painter.join(PAINT + 20)
            if add_base and stand.get("info", {}).get("needs_base"):       # after the painting: the picture shows no base
                stand = finish("stand", base + ".glb", "base")
                done.append(dict(stand, step="stand base"))
            seen = next((x.get("info", {}) for x in done if x.get("step") == "paint"), {})
            turns = front_turns(seen.get("yaw"), seen.get("error"))
            if turns:
                done.append(finish("front", base + ".glb", turns, *([base + ".stl"] if "error" not in pc else [])))
                if done[-1].get("done") and turns % 2 and pc.get("size_mm"):
                    pc["size_mm"][:2] = pc["size_mm"][1::-1]
            r = {"kind": "3d", "path": base + ".glb", "glb": base + ".glb", "stl": base + ".stl" if "error" not in pc else None, "engine": engine, "seed": seed,
                 "resolution": level["detail"], "card": card["name"] if card else None, "cutout": "birefnet" if cut["mode"] == "busy" else cut["mode"],
                 "glb_check": info, "finish": done, "stand": stand.get("info", {}), "print_check": pc, "notes": notes, "image_path": image_path, "seconds": round(time.time() - t0, 1)}
            r.update(extra or {})
            with open(base + ".prompt.json", "w", encoding="utf-8") as f:
                json.dump(r, f, ensure_ascii=False, indent=1)
            return r
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def picture_from_words(prompt, seed=None):
    """The picture maker's normal way, with every prompt helper off: the words go out exactly as typed."""
    if not (prompt or "").strip():
        raise ValueError("Type what you want to see first.")
    body = {"prompt": prompt, "shape": "square", "helper": "off", "uncensored_chat": False, "tag": "for3d_"}
    if seed is not None:
        body["seed"] = seed
    try:
        import places
        url = places.url("pictures")
    except ImportError:
        url = "http://127.0.0.1:8190"
    req = box.urllib.request.Request(url + "/api/studio/picture", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with box._open(req, timeout=1800) as a:
        r = json.loads(a.read())
    if (r.get("prompt_sent") or "").strip() != prompt.strip() or r.get("helper_text"):
        raise RuntimeError("The picture maker changed the words; stopped before making the 3D model.")
    return r


def text_to_3d(prompt, seed=None, progress=None, **kw):
    if progress:
        progress("Making the picture")
    pic = picture_from_words(prompt, seed)
    kw.setdefault("name", prompt)
    return image_to_3d(pic["path"], seed=seed, progress=progress, extra={"prompt_sent": pic["prompt_sent"], "picture_seconds": pic.get("seconds")}, **kw)


# ---------- the try after adding ----------
def tiny(picture, out):
    """Every step of the real way, only rough: proves that all files, packages and the card work together."""
    with box.turn():
        files, card, level, _ = make(picture, 7, False, print, tiny=True)
    data = files["save"][0][1]
    info = check_glb(data)
    with open(out, "wb") as f:
        f.write(data)
    print(json.dumps(dict(info, card=card["total"] if card else 0)))
    return info["textured"]


def print_test(out):
    """A cup-like shape with a hole goes through the finishing and has to come out closed, 80 mm and standing."""
    glb = os.path.splitext(out)[0] + ".glb"
    mesh_tool("sample", glb)
    st, pc = finish("stand", glb), make_stl(glb, 80, out=out)
    print(json.dumps([st, pc]))
    return st.get("info", {}).get("stands") is True and pc["watertight"] and abs(max(pc["size_mm"]) - 80) < 0.1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--image")
    g.add_argument("--text")
    g.add_argument("--tiny", nargs=2)
    g.add_argument("--print-test")
    ap.add_argument("--size-mm", type=float, default=100.0)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--base", action="store_true", help="add a thin base when the model cannot stand by itself")
    a = ap.parse_args()
    if a.tiny or a.print_test:
        sys.exit(0 if (tiny(*a.tiny) if a.tiny else print_test(a.print_test)) else 1)
    kw = dict(size_mm=a.size_mm, seed=a.seed, add_base=a.base, progress=lambda s: print("..", s, flush=True))
    print(json.dumps(image_to_3d(a.image, **kw) if a.image else text_to_3d(a.text, **kw), ensure_ascii=False, indent=1))
