# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Rounds the flat patches with soft ridges between them (like a low-polygon model) that the 3D maker sometimes leaves on the sides
the picture does not show. Everything else stays where it is, and a model that is not clearly such a case is not touched at all.
   new_points, info = round_patches(points, faces)      same number, same order; faces and texture places are not needed or changed
Only numpy and scipy; processor only."""
import time

import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import splu

MILD = (2.5, 24.0)        # degrees: a soft ridge between two patches
FLAT = 5.0                # degrees: how flat a patch has to be
LEAST = 0.02              # share of the surface that has to be patchy before anything is done
CLEAR = 0.08              # the patchy places together must be at least this share of the surface (a shiny elephant with 5% got a faint grain)
FAR = 0.007               # nothing moves further than this share of the model's size


def cross_sum(v, f):
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    return n, np.stack([sum(np.bincount(f[:, k], n[:, c], len(v)) for k in range(3)) for c in range(3)], 1)


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=1), 1e-20)[:, None]


def find(v, f):
    """The patchy places. Gives everything the rounding needs."""
    size = float((v.max(0) - v.min(0)).max())
    x = v.astype(np.float64) / size
    key, back = np.unique(np.round(x * 2e6).astype(np.int64), axis=0, return_inverse=True)      # the same place, cut apart for the paint
    back = back.ravel()
    n = len(key)
    w = np.zeros((n, 3))
    w[back] = x
    t = back[f]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
    fn, N = cross_sum(w, t)
    N = unit(N)
    ar = np.linalg.norm(fn, axis=1) / 6
    area = sum(np.bincount(t[:, k], ar, n) for k in range(3))
    i, j = np.r_[t[:, 0], t[:, 1], t[:, 2]], np.r_[t[:, 1], t[:, 2], t[:, 0]]
    A = sp.csr_matrix((np.ones(2 * len(i)), (np.r_[i, j], np.r_[j, i])), (n, n))
    A.data[:] = 1
    L = sp.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    E = sp.triu(A).tocoo()
    a, b = E.row, E.col
    long_ = np.linalg.norm(w[a] - w[b], axis=1)
    h = float(np.median(long_))
    s = N
    for _ in range(max(2, int(round((0.006 / h) ** 2)))):
        s = L @ s
    s = unit(s)
    bend = np.degrees(np.arccos(np.clip((s[a] * s[b]).sum(1), -1, 1))) / np.maximum(long_, 0.5 * h)      # degrees per model size
    k = np.zeros(n)
    np.maximum.at(k, a, bend)
    np.maximum.at(k, b, bend)
    # patches: places with almost no bend, held apart by lines with bend
    calm = k < 500
    e = calm[a] & calm[b]
    _, lab = connected_components(sp.csr_matrix((np.ones(e.sum()), (a[e], b[e])), (n, n)), directed=False)
    pa = np.bincount(lab, area * calm, lab.max() + 1)
    good = pa > 0.0002 * area.sum()
    lab = np.where(calm & good[lab], lab, -1)
    ids, l2 = np.unique(lab[lab >= 0], return_inverse=True)
    lab[lab >= 0] = l2
    m = len(ids)
    info = {"size": size, "points": n, "edge": h, "patches": m}
    if m < 3:
        return None, dict(info, why="no patches")
    here = lab >= 0
    mean = unit(np.stack([np.bincount(lab[here], (s[:, c] * area)[here], m) for c in range(3)], 1))
    off = np.degrees(np.arccos(np.clip((s[here] * mean[lab[here]]).sum(1), -1, 1)))
    rough = np.sqrt(np.bincount(lab[here], off ** 2 * area[here], m) / np.maximum(np.bincount(lab[here], area[here], m), 1e-20))
    parea = np.bincount(lab[here], area[here], m)
    # let the patches grow over the lines until they touch
    grown = lab.copy()
    for _ in range(int(0.015 / h) + 1):
        for p, q in ((a, b), (b, a)):
            z = (grown[p] >= 0) & (grown[q] < 0)
            grown[q[z]] = grown[p[z]]
    edge = (grown[a] >= 0) & (grown[b] >= 0) & (grown[a] != grown[b])
    ea, eb = grown[a[edge]], grown[b[edge]]
    el = long_[edge]
    ang = np.degrees(np.arccos(np.clip((mean[ea] * mean[eb]).sum(1), -1, 1)))
    # on a plain ridge the surface turns from one side to the other; in a groove or on a rim it swings out further
    mid = unit(N[a[edge]] + N[b[edge]])
    swing = np.maximum(np.degrees(np.arccos(np.clip((mid * mean[ea]).sum(1), -1, 1))), np.degrees(np.arccos(np.clip((mid * mean[eb]).sum(1), -1, 1))))
    soft = (ang > MILD[0]) & (ang < MILD[1]) & (swing < ang + 5)
    steep = ang > 28
    both = lambda q: np.bincount(ea, q, m) + np.bincount(eb, q, m)
    open_ = (grown[a] >= 0) != (grown[b] >= 0)                # rim towards fur, eyes, claws
    side = np.where(grown[a[open_]] >= 0, grown[a[open_]], grown[b[open_]])
    rim = both(el) + np.bincount(side, long_[open_], m)
    share = both(el * soft) / np.maximum(rim, 1e-9)
    flat = rough < FLAT
    return dict(w=w, t=t, N=N, s=s, a=a, b=b, long=long_, h=h, area=area, back=back, grown=grown, lab=lab, share=share, flat=flat, rough=rough, parea=parea, ea=ea, eb=eb, el=el,
                soft=soft, steep=steep, k=k, L=L, size=size, m=m), info


def choose(d):
    """Which patches are rounded: flat ones that sit in a group and touch each other over soft ridges. None and a reason when the model is not such a case."""
    a, m = d["area"].sum(), d["m"]
    ok = d["flat"] & (d["share"] > 0.3)
    e = ok[d["ea"]] & ok[d["eb"]] & d["soft"]
    if not e.any():
        return None, 0.0, "no patches with soft ridges"
    long_ = sp.csr_matrix((d["el"][e], (d["ea"][e], d["eb"][e])), (m, m))
    n, grp = connected_components(long_, directed=False)
    size = np.bincount(grp[ok], minlength=n)
    ok &= size[grp] >= 5                       # two or three flat faces beside each other are a shape somebody meant
    # a line of patches is an edge or a rim; a rounded body has ridges that meet
    line = np.bincount(np.r_[d["ea"][d["soft"]], d["eb"][d["soft"]]], minlength=m)
    ok &= line > 0
    whole = np.bincount(d["grown"][d["grown"] >= 0], d["area"][d["grown"] >= 0], m)
    share = float(whole[ok].sum() / a)
    near = ok[d["ea"]] | ok[d["eb"]]
    hard = float((d["el"] * (d["steep"] & near)).sum() / max(1e-9, (d["el"] * near).sum()))
    if hard > 0.2:
        return None, share, "the patches have hard edges as well: a style somebody meant"
    if share < LEAST:
        return None, share, "hardly any patches"
    # now that it is clear: patches that are a little less clear but hang together with these over soft ridges belong to them
    # and smaller groups elsewhere on the same body are the same fault
    ok |= d["flat"] & (d["share"] > 0.3) & (size[grp] >= 3)
    also = (d["rough"] < 8) & (d["share"] > 0.1)
    for _ in range(4):
        z = d["soft"] & also[d["ea"]] & also[d["eb"]] & (ok[d["ea"]] | ok[d["eb"]])
        ok[d["ea"][z]] = ok[d["eb"][z]] = True
    share = float(whole[ok].sum() / a)
    if share < CLEAR:
        return None, share, "too few patches to be sure they are a fault"
    return ok, share, ""


def cot_laplace(w, t):
    n, rows, cols, val = len(w), [], [], []
    for k in range(3):
        i, j, o = t[:, k], t[:, (k + 1) % 3], t[:, (k + 2) % 3]
        p, q = w[i] - w[o], w[j] - w[o]
        c = (p * q).sum(1) / np.maximum(np.linalg.norm(np.cross(p, q), axis=1), 1e-12)
        c = np.clip(c, 0.02, 20) / 2
        rows += [i, j]
        cols += [j, i]
        val += [c, c]
    W = sp.csr_matrix((np.concatenate(val), (np.concatenate(rows), np.concatenate(cols))), (n, n))
    return sp.diags(np.asarray(W.sum(1)).ravel()) - W


def round_patches(v, f, width=0.1):
    """width: ridges and patches narrower than this share of the model's size are evened out, only inside the patchy places."""
    t0 = time.time()
    v = np.asarray(v)
    info = {"changed": False}
    done = lambda **k: dict(info, seconds=round(time.time() - t0, 1), **k)
    if len(f) < 100000:
        return v, done(why="an exact or simple shape, not one from the 3D maker")
    d, i = find(v, np.asarray(f, np.int64))
    info.update(patches=i["patches"], size=i["size"])
    if d is None:
        return v, done(why=i["why"])
    if d["h"] > 0.008:
        return v, done(why="the points lie too far apart")
    ok, share, why = choose(d)
    info.update(share=round(share, 3))
    if ok is None:
        return v, done(why=why)
    w, L, h = d["w"], d["L"], d["h"]
    zone = np.append(ok, False)[d["grown"]]
    # small gaps between the chosen patches (a crossing of ridges) are taken in, fur and other rough places are not
    rough = L @ (L @ (L @ d["k"])) > 2500
    fill = zone.astype(np.float64)
    reach = int((0.012 / h) ** 2) + 1
    for _ in range(reach):
        fill = L @ fill
    zone |= (fill > 0.55) & ~rough
    # a soft edge to the rest: full strength inside, nothing at the border
    m = zone.astype(np.float64)
    for _ in range(reach):
        m = L @ m
    m = np.where(zone, np.clip((m - 0.5) / 0.45, 0, 1), 0)
    m = m * m * (3 - 2 * m)
    free = np.flatnonzero(m > 0.001)
    info.update(softened=round(float(d["area"][free].sum() / d["area"].sum()), 3))
    if len(free) < 500:
        return v, done(why="hardly any patches")
    if len(free) > 200000:
        return v, done(why="too much of the model is patchy to do it quickly")
    # the smoothest surface near the old one (bends spread out evenly instead of sitting in lines)
    C = cot_laplace(w, d["t"])
    M = d["area"]
    lam = (width / (2 * np.pi)) ** 4 * 4
    K = (C @ sp.diags(1 / np.maximum(M, 1e-12)) @ C).tocsr()
    ka = K[free]
    pull = M[free] / np.maximum(m[free], 0.02) ** 2
    S = (sp.diags(pull) + lam * ka[:, free]).tocsc()
    rest = np.ones(len(w), bool)
    rest[free] = False
    rhs = pull[:, None] * w[free] - lam * (ka[:, rest] @ w[rest])
    new = splu(S, permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options={"SymmetricMode": True}).solve(rhs)
    out = d["s"][free]
    move = ((new - w[free]) * out).sum(1)              # only in and out, never along the surface: the paint stays in place
    # volume kept: what is taken off the ridges comes back spread over the zone
    mw = m[free] * M[free]
    move -= m[free] * (move * M[free]).sum() / max(mw.sum(), 1e-20)
    move = FAR * np.tanh(move / FAR)
    full = np.zeros(len(w))
    full[free] = move
    move = (L @ (L @ full))[free]            # neighbours move together
    x = w.copy()
    x[free] += move[:, None] * out
    # no triangle may turn over: where one would, the move is evened out with the neighbours, and dropped if that does not help
    t = d["t"]
    n0 = cross_sum(w, t)[0]
    side = np.zeros_like(w)
    side[free] = out
    full[:] = 0
    full[free] = move
    for step in range(8):
        flip = ((n0 * cross_sum(x, t)[0]).sum(1) <= 0) & (np.linalg.norm(n0, axis=1) > 1e-12)
        if not flip.any():
            break
        p = np.unique(t[flip])
        full[p] = (L @ full)[p] if step < 6 else 0
        x[p] = w[p] + full[p, None] * side[p]
    res = v.astype(np.float64).copy()
    delta = (x - w)[d["back"]] * d["size"]
    hit = np.abs(delta).max(1) > 0
    res[hit] += delta[hit]
    went = np.linalg.norm(x - w, axis=1)            # what really moved, as a share of the size
    info.update(changed=True, moved_most=round(float(went.max()), 5), moved_mean=round(float(went[free].mean()), 6), flipped=int(flip.sum()))
    return res.astype(v.dtype), done()
