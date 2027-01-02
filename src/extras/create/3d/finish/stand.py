# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""python stand.py in.glb out.glb [base] [cut=0.012]     Does the model stand by itself? If not: flatten its underside a little, or say that it needs a base.
  base        add a thin plain base when flattening is not enough
  cut=SHARE   no thinking, only this slice (share of the height): the print copy must get what the coloured one got
Points below the slice are moved up onto it, so no hole appears: paint, texture places and triangles stay exactly as they were. Processor only."""
import json
import os
import struct
import sys
import time

import numpy as np
from scipy.spatial import ConvexHull, QhullError

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repaint as R  # noqa: E402  (its .glb reader)

TIP = 5                        # degrees: it must still stand when tipped this far
MOST = 0.025                   # the thickest slice, share of the height
LEAN = 2                       # degrees: feet this little out of level are no fault
SAY = "This model does not stand by itself, so it needs a base."


def load(path):
    j, b = R.glb_read(path)
    prims = [p for m in j.get("meshes", []) for p in m["primitives"]]
    moved = any(k in n for n in j.get("nodes", []) for k in ("matrix", "rotation", "scale", "translation"))
    if len(prims) != 1 or moved or "indices" not in prims[0] or prims[0].get("mode", 4) != 4:
        raise R.Leave("this 3D file is not a single piece")
    p = prims[0]
    return j, b, p, R.accessor(j, b, p["attributes"]["POSITION"]).astype(np.float64), R.accessor(j, b, p["indices"]).reshape(-1, 3).astype(np.int64)


def middle(v, f):
    """Centre of mass: of the solid, or of the skin when the model is open."""
    o = v.mean(0)
    a, b, c = (v[f[:, i]] - o for i in range(3))
    n = np.cross(b - a, c - a)
    area = np.linalg.norm(n, axis=1)
    six = (a * n).sum(1)
    mid = a + b + c
    box = np.ptp(v, axis=0)
    com = (mid * six[:, None]).sum(0) / 4 / six.sum() if abs(six.sum()) > 1e-9 else np.full(3, np.inf)
    closed = np.linalg.norm(n.sum(0)) < 0.01 * area.sum()
    if not closed or abs(six.sum()) / 6 < 1e-3 * box.prod() or (np.abs(com + o - (v.min(0) + v.max(0)) / 2) > box / 2).any():
        com = (mid * area[:, None]).sum(0) / 3 / area.sum()
    return com + o, n / 2


def outer(p):
    """Only the outermost points: those are all a table can touch."""
    try:
        return p[ConvexHull(p).vertices]
    except (QhullError, ValueError):
        return p


def settle(p, com):
    """Put down on a table and let go: a model rolls until its centre of mass lies as low as it can. p: its outermost points.
    Gives (lean in degrees from its own upright, up to how many degrees it can be tipped from there and still falls back); 0 = it does not stand."""
    p = p - com

    def height(d):
        """Of the centre of mass above the table, when d points straight down."""
        return np.concatenate([(p @ q.T).max(0) for q in np.array_split(d, len(d) // 200 + 1)])
    at, step = np.zeros(2), np.tan(np.radians(5)) / 8
    while step > 2e-5:
        g = at + np.stack(np.meshgrid(np.arange(-8, 9), np.arange(-8, 9)), -1).reshape(-1, 2) * step
        d = np.c_[g[:, 0], np.full(len(g), -1.0), g[:, 1]]
        at = g[height(d / np.linalg.norm(d, axis=1)[:, None]).argmin()]
        step /= 4
    lean = float(np.degrees(np.arctan(np.hypot(*at))))
    down = np.array([at[0], -1, at[1]]) / np.sqrt(1 + at @ at)
    x = np.cross(down, [0, 0, 1.0])
    x /= np.linalg.norm(x)
    a = np.radians(np.arange(0, 360, 7.5))
    out = np.cos(a)[:, None] * x + np.sin(a)[:, None] * np.cross(down, x)
    tip = 0
    for t in range(3, 46):                         # tipped t degrees any way, it must still be on its way up
        h0, h1 = (height(np.cos(np.radians(q)) * down + np.sin(np.radians(q)) * out) for q in (t - 0.5, t))
        if (h1 <= h0 + 1e-6 * h0).any():
            break
        tip = t
    return lean, tip


def rolls(v, touch, size):
    """Wheels and balls: going round some level axis, the outline above the touching place is a true circle for most of its lower half."""
    pts = v[:: len(v) // 100000 + 1]
    seen = []
    t = touch[np.argsort(touch[:, 1])]
    for q in t[:: max(1, len(t) // 3000)]:
        if all(np.hypot(*(q - s)[[0, 2]]) > 0.06 * size for s in seen):
            seen.append(q)
        if len(seen) == 8:
            break
    edges = np.radians(np.arange(-100, 101, 10))
    for q in seen:
        d = pts - q
        for a in np.radians(np.arange(0, 180, 7.5)):
            s = np.abs(d[:, 0] * np.sin(a) - d[:, 2] * np.cos(a)) < 0.008 * size
            x, y = d[s, 0] * np.cos(a) + d[s, 2] * np.sin(a), d[s, 1]
            up = y > 0.02 * size
            if up.sum() < 20:
                continue
            for r in np.geomspace(0.04, 0.55, 80) * size:
                # the true circle may touch a little to the side of this point
                for sx in (-0.06 * r, 0, 0.06 * r):
                    e, w = np.hypot(x - sx, y - r) / r, np.arctan2(x - sx, r - y)
                    on = np.abs(e - 1) < 0.015
                    out = (e > 1.04) & (e < 1.25) & (np.abs(w) < np.radians(70))
                    if out.sum() > 0.03 * on.sum():
                        continue
                    if (np.histogram(w[on], edges)[0] > 0).mean() > 0.9:
                        return True
    return False


def look(v, f):
    """What to do. Gives {stands, leans, tips_at (degrees), cut (share of the height), ...} and the centre of mass."""
    lo, hi = v.min(0), v.max(0)
    tall, size = hi[1] - lo[1], float((hi - lo).max())
    com, n = middle(v, f)
    y = v[:, 1] - lo[1]
    skin = outer(v)
    lean, tip = settle(skin, com)
    r = {"stands": tip >= TIP and lean <= LEAN, "leans": round(lean, 1), "tips_at": tip, "cut": 0.0}
    if r["stands"] or tall <= 0:
        return r, com
    top = y[f].max(1)
    for q in np.arange(1, 26) / 25 * MOST:
        h = q * tall
        inside = top <= h                          # these triangles end up flat on the table
        ny = n[inside, 1]
        if ny[ny > 0].sum() > 0.1 * -ny[ny < 0].sum() and inside.sum() > 20:
            r["why"] = "a thin part would be squashed"
            break
        low = v[y <= h][:, [0, 2]]
        if len(low) < 3:
            continue
        low = outer(low)
        new = np.vstack([skin[skin[:, 1] > lo[1] + h], np.c_[low[:, 0], np.full(len(low), lo[1] + h), low[:, 1]]])
        lean2, tip2 = settle(new, com)
        if tip2 > TIP and lean2 < 0.5:
            if rolls(v, v[y <= max(0.001 * tall, y.min())], size):
                r["why"] = "it is round where it touches the table"
                break
            r.update(stands=True, leans=round(lean2, 1), tips_at=tip2, tipped_before=tip, leaned_before=round(lean, 1), cut=round(float(q), 4))
            return r, com
    r["stands"] = tip >= TIP and lean <= 4          # it leans a little more than is pretty, but it does not fall
    return r, com


def write(j, b, path):
    t = json.dumps(j, separators=(",", ":")).encode()
    t += b" " * (-len(t) % 4)
    with open(path + ".part", "wb") as o:
        o.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(t) + len(b), len(t), b"JSON") + t + struct.pack("<I4s", len(b), b"BIN\0") + b)
    os.replace(path + ".part", path)


def flatten(j, b, p, share):
    """Everything below the slice goes up onto it."""
    j, b = json.loads(json.dumps(j)), bytearray(b)
    at = p["attributes"]

    def change(i, moved, col, val):
        a = j["accessors"][i]
        x = R.accessor(j, bytes(b), i).copy()
        x[moved, col] = val
        o = j["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)
        b[o:o + x.nbytes] = x.tobytes()
        return x
    v = R.accessor(j, bytes(b), at["POSITION"])
    h = np.float32(v[:, 1].min() + share * np.ptp(v[:, 1]))
    low = v[:, 1] < h
    x = change(at["POSITION"], low, 1, h)
    j["accessors"][at["POSITION"]].update(min=[float(q) for q in x.min(0)], max=[float(q) for q in x.max(0)])
    if "NORMAL" in at:
        change(at["NORMAL"], low, slice(None), np.float32([0, -1, 0]))
    if "TANGENT" in at:
        change(at["TANGENT"], low, slice(0, 3), np.float32([1, 0, 0]))
    return j, bytes(b)


def block(q, y0, y1):
    """A straight block with the outline q (going round) between two heights: points, directions, triangles."""
    k = len(q)
    level = lambda y: np.c_[q[:, 0], np.full(k, y), q[:, 1]]
    e = np.roll(q, -1, 0) - np.roll(q, 1, 0)
    side = np.c_[e[:, 1], np.zeros(k), -e[:, 0]]
    side /= np.linalg.norm(side, axis=1)[:, None]
    i, i2, fan = np.arange(k), (np.arange(k) + 1) % k, np.arange(1, k - 1)
    return (np.vstack([level(y1), level(y0), level(y1), level(y0)]), np.vstack([np.tile([0, 1, 0], (k, 1)), np.tile([0, -1, 0], (k, 1)), side, side]),
            np.vstack([np.c_[fan * 0, fan + 1, fan], np.c_[fan * 0, fan, fan + 1] + k, np.c_[i, i2, i2 + k] + 2 * k, np.c_[i, i2 + k, i + k] + 2 * k]))


def add_base(j, b, p, v, com):
    """A thin plain plate under the touching points and the centre of mass, in the colour found where it touches. Where nothing near the middle
    touches it (an owl whose branch hangs by one leaf), a short post carries the weight."""
    lo, tall = v[:, 1].min(), np.ptp(v[:, 1])
    size = float(np.ptp(v, axis=0).max())
    thick, sink = 0.03 * size, 0.012 * tall
    touch = np.flatnonzero(v[:, 1] <= lo + sink)
    a = np.arange(64) / 64 * 2 * np.pi
    ring = np.c_[np.cos(a), np.sin(a)]
    c = com[[0, 2]]
    q = np.vstack([(outer(v[touch][:, [0, 2]])[:, None] + ring * 0.03 * size).reshape(-1, 2), c + ring * max(0.05 * size, 2 * np.tan(np.radians(TIP)) * (com[1] - lo + thick))])
    made = [block(outer(q), lo + sink - thick, lo + sink)]
    under = v[np.hypot(*(v[:, [0, 2]] - c).T) < 0.035 * size, 1]
    if len(under) and under.min() > lo + sink:
        made.append(block(c + ring * 0.035 * size, lo + sink - thick / 2, under.min() + 0.03 * size))
    pos, nor = (np.vstack([m[i] for m in made]) for i in (0, 1))
    tri = np.vstack([m[2] + sum(len(o[0]) for o in made[:i]) for i, m in enumerate(made)])
    new = {"POSITION": pos, "NORMAL": nor, "TANGENT": np.tile([1.0, 0, 0, 1], (len(pos), 1))}
    j = json.loads(json.dumps(j))
    fresh = {}

    def put(i, x):
        a = j["accessors"][i]
        w = a["bufferView"]
        if a.get("byteOffset", 0) or sum(q.get("bufferView") == w for q in j["accessors"]) > 1:
            raise R.Leave("the 3D file is laid out in a way this step does not know")
        a["count"], fresh[w] = len(x), x.tobytes()
        return a
    one = touch[:1]                               # one place of the paint for the whole base: the middle colour of what it touches
    try:
        im = j["images"][j["textures"][j["materials"][p["material"]]["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]]
        im = np.asarray(R.Image.open(R.io.BytesIO(R.view(j, b, im["bufferView"]))).convert("RGB"))
        uv = R.accessor(j, b, p["attributes"]["TEXCOORD_0"])[touch]
        col = im[(uv[:, 1] * len(im)).astype(int).clip(0, len(im) - 1), (uv[:, 0] * im.shape[1]).astype(int).clip(0, im.shape[1] - 1)].astype(float)
        one = touch[[np.abs(col - np.median(col, 0)).sum(1).argmin()]]
    except (KeyError, IndexError):
        pass
    for n, i in p["attributes"].items():
        x = R.accessor(j, b, i)
        x = np.vstack([x, (new[n] if n in new else np.repeat(x[one], len(pos), 0)).astype(x.dtype)])
        a = put(i, x)
        if n == "POSITION":
            a.update(min=[float(z) for z in x.min(0)], max=[float(z) for z in x.max(0)])
    f = R.accessor(j, b, p["indices"]).astype("<u4")
    put(p["indices"], np.concatenate([f, (tri + len(v)).astype("<u4").ravel()]))["componentType"] = 5125
    parts, at = [], 0
    for i, w in enumerate(j["bufferViews"]):
        d = fresh[i] if i in fresh else R.view(j, b, i)
        w["byteOffset"], w["byteLength"] = at, len(d)
        parts.append(d + b"\0" * (-len(d) % 4))
        at += len(parts[-1])
    j["buffers"][0]["byteLength"] = at
    return j, b"".join(parts)


def stand(src, dst, base=False, cut=None):
    """Writes dst only when something changed ("changed")."""
    t = time.time()
    j, b, p, v, f = load(src)
    if cut is None:
        r, com = look(v, f)
    else:
        r, com = {"stands": True, "cut": cut}, None
    r["changed"] = r["cut"] > 0
    if r["cut"]:
        write(*flatten(j, b, p, r["cut"]), dst)
    elif not r["stands"]:
        r["needs_base"], r["say"] = True, SAY
        if base:
            write(*add_base(j, b, p, v, com), dst)
            r["leans"], r["tips_at"] = settle(outer(load(dst)[3]), com)
            r["leans"], r["stands"] = round(r["leans"], 1), r["tips_at"] >= TIP
            r.update(changed=True, base_added=True, needs_base=False, say="A thin base was added so that it stands.")
    r["stands"] = bool(r["stands"])
    r["seconds"] = round(time.time() - t, 1)
    return r


def options(words):
    return {"base": "base" in words, "cut": next((float(w[4:]) for w in words if w.startswith("cut=")), None)}


if __name__ == "__main__":
    print(json.dumps(stand(sys.argv[1], sys.argv[2], **options(sys.argv[3:]))))
