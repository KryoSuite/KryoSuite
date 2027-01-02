# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""The side the picture shows becomes the front: the finished model and its print file go round by quarter turns, nothing else in them changes.
In a GLB the front looks along +Z, in the print file along -Y (towards the person at the printer)."""
import json, os, struct
import numpy as np


def _glb(src, dst, k):
    b = bytearray(open(src, "rb").read())
    if b[:4] != b"glTF":
        raise ValueError("not a GLB")
    n = struct.unpack_from("<I", b, 12)[0]
    j, at = json.loads(bytes(b[20:20 + n])), 20 + n + 8
    if any(x in q for q in j.get("nodes", []) for x in ("matrix", "rotation", "translation", "scale")) or j.get("skins") or j.get("animations"):
        raise ValueError("this file has places of its own inside")
    todo = {p["attributes"][a] for m in j["meshes"] for p in m["primitives"] for a in ("POSITION", "NORMAL", "TANGENT") if a in p["attributes"]}
    for i in todo:
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        w = {"VEC3": 3, "VEC4": 4}[a["type"]]
        if a["componentType"] != 5126 or a.get("sparse") or v.get("extensions"):
            raise ValueError("numbers of another kind")
        step = (v.get("byteStride") or 4 * w) // 4
        d = np.frombuffer(b, "<f4", (a["count"] - 1) * step + w, at + v.get("byteOffset", 0) + a.get("byteOffset", 0))
        row = np.arange(a["count"]) * step
        x, z = d[row].copy(), d[row + 2].copy()
        for _ in range(k):
            x, z = -z, x
        d[row], d[row + 2] = x, z
        if "min" in a:
            for key, f in (("min", np.min), ("max", np.max)):
                a[key][0], a[key][2] = float(f(x)), float(f(z))
    t = json.dumps(j, separators=(",", ":")).encode()
    t += b" " * (-len(t) % 4)
    rest = bytes(b[20 + n:])
    with open(dst, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 20 + len(t) + len(rest)) + struct.pack("<I4s", len(t), b"JSON") + t + rest)


def _stl(src, dst, k):
    b = bytearray(open(src, "rb").read())
    n = struct.unpack_from("<I", b, 80)[0]
    if len(b) != 84 + 50 * n:
        raise ValueError("not a plain print file")
    d = np.frombuffer(b, np.dtype([("v", "<f4", (4, 3)), ("a", "<u2")]), n, 84)["v"]
    x, y = d[..., 0].copy(), d[..., 1].copy()
    for _ in range(k):
        x, y = y, -x
    d[..., 0], d[..., 1] = x, y
    with open(dst, "wb") as f:
        f.write(b)


def front(glb, stl, k):
    """Both new files are made first, then both take their places."""
    pairs = [(glb, glb + ".new.glb", _glb)] + ([(stl, stl + ".new", _stl)] if stl else [])
    try:
        for src, new, f in pairs:
            f(src, new, k)
        for src, new, _ in pairs:
            os.replace(new, src)
    finally:
        for _, new, _ in pairs:
            if os.path.exists(new):
                os.remove(new)
