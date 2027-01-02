# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""python round_glb.py in.glb out.glb     The same step for a finished .glb: points, their directions and the frame numbers are renewed, all else stays byte for byte."""
import json
import os
import shutil
import struct
import sys

import numpy as np

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import repaint as R  # noqa: E402  (its .glb reader)
import round_patches as Q  # noqa: E402


def round_glb(src, dst):
    try:
        g = R.glb_open(src)
    except R.Leave as e:
        shutil.copyfile(src, dst)
        return {"changed": False, "why": str(e)}
    v, f = g["v"], g["f"]
    new, info = Q.round_patches(v, f)
    if not info["changed"]:
        shutil.copyfile(src, dst)
        return info
    j, b = json.loads(json.dumps(g["j"])), bytearray(g["b"])
    at = [p for m in j["meshes"] for p in m["primitives"]][0]["attributes"]
    moved = np.abs(new - v).max(1) > 0
    touched = np.zeros(len(v), bool)
    touched[f[moved[f].any(1)]] = True

    def put(i, x):
        a = j["accessors"][i]
        o = j["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)
        d = x.astype("<f4").tobytes()
        b[o:o + len(d)] = d
    put(at["POSITION"], new)
    a = j["accessors"][at["POSITION"]]
    a["min"], a["max"] = [[float(q) for q in new.min(0)], [float(q) for q in new.max(0)]]
    if "NORMAL" in at:
        _, back = np.unique(np.round(v.astype(np.float64) / info["size"] * 2e6).astype(np.int64), axis=0, return_inverse=True)
        back = back.ravel()
        w = np.zeros((back.max() + 1, 3))
        w[back] = new
        n = R.accessor(j, g["b"], at["NORMAL"]).copy()
        fresh = Q.unit(Q.cross_sum(w, back[f])[1])[back]
        n[touched] = fresh[touched]
        put(at["NORMAL"], n)
        if "TANGENT" in at:
            t = R.accessor(j, g["b"], at["TANGENT"]).copy()
            q = t[touched, :3] - (t[touched, :3] * n[touched]).sum(1)[:, None] * n[touched]
            t[touched, :3] = Q.unit(q)
            put(at["TANGENT"], t)
    t = json.dumps(j, separators=(",", ":")).encode()
    t += b" " * (-len(t) % 4)
    with open(dst + ".part", "wb") as o:
        o.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(t) + len(b), len(t), b"JSON") + t + struct.pack("<I4s", len(b), b"BIN\0") + b)
    os.replace(dst + ".part", dst)
    return info


if __name__ == "__main__":
    print(json.dumps(round_glb(sys.argv[1], sys.argv[2])))
