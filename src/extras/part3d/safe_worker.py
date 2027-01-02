# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# safe_worker.py - what the locked-in process runs. Started only by part3d.py through execute\sandbox.py:
#   python -I safe_worker.py <work folder>
# First thing it does: gives up its own right to write anywhere but the work folder (Windows "low integrity"; can't be taken back).
# This holds for everything in the process, also for Blender's own C code, which Python checks can't see.
# Jobs (request.json "job"): part = run the program the model wrote (Sandflow's own worker.py)
#                            finish = 3D model -> one closed solid -> STL     pictures = white background, at most 512x512 pixels
import ctypes, json, math, os, sys
from ctypes import wintypes as W

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "execute"))


def lock_in():
    k, a = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("advapi32", use_last_error=True)

    class Label(ctypes.Structure):
        _fields_ = [("sid", ctypes.c_void_p), ("attributes", W.DWORD)]
    k.GetCurrentProcess.restype = W.HANDLE
    a.OpenProcessToken.argtypes = [W.HANDLE, W.DWORD, ctypes.POINTER(W.HANDLE)]
    a.ConvertStringSidToSidW.argtypes = [W.LPCWSTR, ctypes.POINTER(ctypes.c_void_p)]
    a.SetTokenInformation.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD]
    tok, sid = W.HANDLE(), ctypes.c_void_p()
    ok = a.OpenProcessToken(k.GetCurrentProcess(), 0x0080 | 0x0008, ctypes.byref(tok)) and a.ConvertStringSidToSidW("S-1-16-4096", ctypes.byref(sid))
    lab = Label(sid, 0x20)
    if not ok or not a.SetTokenInformation(tok, 25, ctypes.byref(lab), ctypes.sizeof(lab) + 12):
        raise OSError("could not lock the process in: %d" % ctypes.get_last_error())   # then nothing is run
    k.CloseHandle.argtypes = [W.HANDLE]
    k.CloseHandle(tok)


def part(work):
    import policy, worker
    tighten(policy)
    build = worker.build

    def with_line(*a, **k):   # the model repairs its program better when it knows the line
        try:
            return build(*a, **k)
        except worker.Refused:
            raise
        except Exception as e:
            t, n = e.__traceback__, None
            while t:
                n = t.tb_lineno if t.tb_frame.f_code.co_filename == worker.PROGRAM_NAME else n
                t = t.tb_next
            if n and len(e.args) == 1 and isinstance(e.args[0], str):
                e.args = ("%s (line %d)" % (e.args[0], n),)
            raise
    worker.build = with_line
    worker.main(work)


# Doors the official word list leaves ajar: standard modules that carry sys, os or types as plain attributes (collections.abc.sys, numpy.compat.os).
MORE = {"sys", "os", "compat", "copyreg", "types", "abc", "py3k", "path", "stdin", "stdout", "stderr", "meta_path", "path_hooks", "addaudithook", "exit", "abort",
        "remove_all", "unlink", "rmdir", "removedirs", "makedirs", "mkdir", "rename", "renames", "symlink", "startfile", "fdopen", "exporters", "script", "scripts"}


def tighten(policy):
    policy.DENIED_ATTRIBUTES = frozenset(policy.DENIED_ATTRIBUTES | MORE)


def finish(work):
    import numpy as np, trimesh, manifold3d as mf
    m = trimesh.load("mesh.glb", force="mesh", process=False)
    v = np.asarray(m.vertices, dtype=np.float64) * 1000
    m = trimesh.Trimesh(np.c_[v[:, 0], -v[:, 2], v[:, 1]], m.faces, process=False)   # the viewer file is in metres with Y up; printing wants millimetres with Z up
    if not len(m.faces) or not np.isfinite(m.vertices).all():
        return {"faces": 0, "closed": False}
    out = {"faces": len(m.faces), "size_mm": [round(float(x), 2) for x in m.extents], "closed": False}
    m.merge_vertices(merge_tex=True, merge_norm=True, digits_vertex=4)
    m.update_faces(m.nondegenerate_faces())
    m.remove_unreferenced_vertices()
    solids = []
    for c in m.split(only_watertight=False, repair=False):   # never invent a missing face: a gap is reported, not filled
        if c.volume < 0:
            c.invert()
        try:
            x = mf.Manifold(mf.Mesh(np.asarray(c.vertices, np.float32), np.asarray(c.faces, np.uint32)))
            if x.status() != mf.Error.NoError or x.is_empty():
                return out
        except mf.ManifoldError:   # a gap or a crossed face
            return out
        solids.append(x)
    if not solids:
        return out
    whole = mf.Manifold.batch_boolean(solids, mf.OpType.Add)   # parts that touch or overlap become one
    g = whole.to_mesh()
    trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=False).export("part.stl")
    back = trimesh.load("part.stl")   # judge the file itself, not what we meant to write
    out.update(closed=bool(back.is_watertight and back.is_winding_consistent and back.volume > 0), pieces=len(whole.decompose()), volume_mm3=round(float(back.volume), 1))
    return out


def pictures(work):
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = 200_000_000
    names = [n for n in sorted(os.listdir(".")) if n.startswith("in-")]
    for i, n in enumerate(names):   # same steps as Sandflow's own views.py
        im = ImageOps.exif_transpose(Image.open(n)).convert("RGBA")
        rgb = Image.new("RGB", im.size, "white")
        rgb.paste(im, mask=im.getchannel("A"))
        (w, h), f, top = rgb.size, 32, 512 * 512
        a, b = max(f, round(w / f) * f), max(f, round(h / f) * f)
        if a * b > top:
            s = math.sqrt(w * h / top)
            a, b = max(f, math.floor(w / s / f) * f), max(f, math.floor(h / s / f) * f)
        rgb.resize((a, b), Image.Resampling.LANCZOS).save("view-%d.png" % (i + 1))
    return {"pictures": len(names)}


def runtime():
    """Microsoft's C++ files from KryoSuite's own folder, for a PC that doesn't have them. Before the lock closes."""
    d = os.environ.get("KRYO_VC") or ""
    for n in ("msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll"):
        if os.path.isfile(os.path.join(d, n)):
            ctypes.WinDLL(os.path.join(d, n))
    for s in (sys.stdout, sys.stderr):       # Blender prints its own folder: a name in other letters stopped it here
        if s:
            s.reconfigure(encoding="utf-8", errors="replace")


if __name__ == "__main__":
    runtime()
    lock_in()
    folder = os.path.abspath(sys.argv[1])
    os.chdir(folder)
    with open("request.json", encoding="utf-8") as f:
        job = json.load(f).get("job", "part")
    if job == "part":
        part(folder)
    else:
        sys.stdin.readline()   # the starter has put this process in its job object by now
        try:
            r = {"finish": finish, "pictures": pictures}[job](folder)
        except Exception as e:
            r = {"error": "%s: %s" % (type(e).__name__, e)}
        with open("result.json", "w", encoding="utf-8") as f:
            json.dump(r, f)
