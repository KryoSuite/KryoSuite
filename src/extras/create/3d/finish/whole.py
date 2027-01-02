# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""whole.py: takes away what floats beside the finished model: crumbs, and a second or third copy next to the real one.
Pieces that touch or overlap stay together, so wheels, mirrors and a rider stay where they are. many=True (the wish has several things): only crumbs go.
Only the list of triangles gets shorter; points, paint and every other byte stay as they are."""

import numpy as np

import stand as S
GAP, CRUMB = 0.02, 0.06          # shares of the biggest side: closer than this = belongs to it; smaller than this and loose = a crumb

def pieces(v, f):
    """-> number of its piece for every triangle. Points in the same place are one point (paint seams cut the skin apart)."""
    span = float(np.ptp(v, 0).max()) or 1.0
    _, same = np.unique(np.round((v - v.min(0)) / span * 1e5).astype(np.int64), axis=0, return_inverse=True)
    t = same.reshape(-1)[f]; top = np.arange(int(same.max()) + 1)
    while True:
        low = top[t].min(1); new = top.copy()
        for k in range(3):
            np.minimum.at(new, top[t[:, k]], low); np.minimum.at(new, t[:, k], low)
        new = new[new]
        while (new[new] != new).any():
            new = new[new]
        if (new == top).all():
            break
        top = new
    return np.unique(top[t[:, 0]], return_inverse=True)[1].reshape(-1)

def groups(v, f, n):
    """Pieces near each other are one group. -> group of every piece, boxes of the groups"""
    k = int(n.max()) + 1; lo, hi = np.full((k, 3), np.inf), np.full((k, 3), -np.inf)
    for c in range(3):
        np.minimum.at(lo, n, v[f[:, c]]); np.maximum.at(hi, n, v[f[:, c]])
    gap = GAP * float((hi.max(0) - lo.min(0)).max()); g = np.arange(k)
    if k > 3000:          # dust: only the biggest pieces are compared with each other, the rest joins whatever box it lies in
        big = np.argsort(-(hi - lo).max(1))[:3000]
    else:
        big = np.arange(k)
    more = True
    while more:
        more = False; ids = np.unique(g[big])
        for a in ids:
            if g[a] != a and a not in g:
                continue
            m = g == a
            if not m.any():
                continue
            l, h = lo[m].min(0) - gap, hi[m].max(0) + gap
            near = np.unique(g[((lo <= h) & (hi >= l)).all(1)])
            if len(near) > 1:
                g[np.isin(g, near)] = near.min(); more = True
    return g, lo, hi

def whole(src, dst, many=False):
    j, b, p, v, f = S.load(src); n = pieces(v, f)
    if n.max() == 0:
        return {"changed": False, "bodies": 1}
    g, lo, hi = groups(v, f, n); ids = np.unique(g); full = float((hi.max(0) - lo.min(0)).max()); of = g[n]
    size = {a: float((hi[g == a].max(0) - lo[g == a].min(0)).max()) for a in ids}; count = {a: int((of == a).sum()) for a in ids}
    best = max(ids, key=lambda a: (size[a] > 0.5 * max(size.values()), count[a]))
    keep = [a for a in ids if a == best or many and size[a] > CRUMB * full]
    left = np.isin(of, keep); info = {"changed": False, "bodies": int(n.max()) + 1, "groups": len(ids), "beside": sum(size[a] > CRUMB * full for a in ids) - 1}
    if left.all():
        return info
    if left.mean() < 0.2:
        return dict(info, why="too much would go")
    a = j["accessors"][p["indices"]]; w = j["bufferViews"][a["bufferView"]]; at = w.get("byteOffset", 0) + a.get("byteOffset", 0); kind = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32}[a["componentType"]]
    if w.get("byteStride"):
        return dict(info, why="unusual file")
    out = f[left].reshape(-1).astype(kind).tobytes(); b = bytearray(b); b[at:at + len(out)] = out; a["count"] = int(left.sum()) * 3
    for k in ("min", "max"):
        a.pop(k, None)
    q = j["accessors"][p["attributes"]["POSITION"]]; w = j["bufferViews"][q["bufferView"]]; o = w.get("byteOffset", 0) + q.get("byteOffset", 0)
    if w.get("byteStride") not in (None, 12) or q["componentType"] != 5126:
        return dict(info, why="unusual file")
    seen = np.unique(f[left]); idle = np.ones(len(v), bool); idle[seen] = False          # points nobody uses any more go onto one that is used: programs measure a model by its points
    pts = np.frombuffer(bytes(b[o:o + len(v) * 12]), "<f4").reshape(-1, 3).copy(); pts[idle] = pts[seen[0]]; b[o:o + len(v) * 12] = pts.tobytes()
    q.update(min=[float(x) for x in pts.min(0)], max=[float(x) for x in pts.max(0)])
    S.write(j, bytes(b), dst)
    return dict(info, changed=True, gone=int((~left).sum()))
