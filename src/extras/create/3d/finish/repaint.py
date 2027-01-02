# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Puts the real detail of the picture back on the paint of a 3D model that was made from that picture.
   python repaint.py picture.png in.glb out.glb [--mask cutout.png] [--no-mirror] [--threads 6]
Prints one JSON line. When anything is in doubt, out.glb is an exact copy of in.glb and "why" says why.
Only numpy, scipy and Pillow; processor only."""
import os

THREADS = min(6, max(1, (os.cpu_count() or 4) - 2))          # small PCs keep two for the person
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")          # the work is shared out below, not inside the maths library
import argparse
import io
import json
import shutil
import struct
import time
import warnings
import zlib
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

Image.MAX_IMAGE_PIXELS = None
F = np.float32
MIRROR_BEFORE = 18           # seconds: on a very busy PC the second half is left out rather than making the user wait
GAIN = 0.17                   # cars, owls and the puppy gain 0.19 to 0.45; models whose paint is already crisp only get streaks (fox: 0.16)
MAX_BYTES = 78 * 2**20        # the app's quick look refuses more than 80 MB


class Leave(Exception):
    """A reason to leave the model exactly as it is."""


def quiet():
    """Lowest priority: the user is using this PC."""
    try:
        if os.name == "nt":
            import ctypes
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x40)
        else:
            os.nice(15)
    except Exception:
        pass


def pmap(f, items):
    with ThreadPoolExecutor(THREADS) as ex:
        return list(ex.map(f, items))


# ---------------------------------------------------------------- the .glb file
def mul(a, b):
    """Matrix times matrix (or list) without the maths library: that one crashes the whole program when several threads use it at once
    and it was not told beforehand to stay single (seen here)."""
    return np.einsum("ij,jk->ik" if b.ndim == 2 else "ij,j->i", a, b)


def glb_read(path):
    with open(path, "rb") as f:
        d = f.read()
    if len(d) < 28 or d[:4] != b"glTF":
        raise Leave("the 3D file could not be read")
    n = struct.unpack("<I", d[12:16])[0]
    j = json.loads(d[20:20 + n])
    if d[24 + n:28 + n] != b"BIN\0":
        raise Leave("the 3D file has no data part")
    m = struct.unpack("<I", d[20 + n:24 + n])[0]
    return j, d[28 + n:28 + n + m]


def view(j, b, i):
    v = j["bufferViews"][i]
    o = v.get("byteOffset", 0)
    return b[o:o + v["byteLength"]]


def accessor(j, b, i):
    a = j["accessors"][i]
    t = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]]
    n = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    v = j["bufferViews"][a["bufferView"]]
    if v.get("byteStride", 0) not in (0, n * np.dtype(t).itemsize):
        raise Leave("the 3D file is laid out in a way this step does not know")
    x = np.frombuffer(b, t, a["count"] * n, v.get("byteOffset", 0) + a.get("byteOffset", 0))
    return x.reshape(-1, n) if n > 1 else x


def glb_open(path):
    """Points, triangles, texture places and paint of a one-piece painted model."""
    j, b = glb_read(path)
    prims = [p for m in j.get("meshes", []) for p in m["primitives"]]
    moved = any(k in n for n in j.get("nodes", []) for k in ("matrix", "rotation", "scale", "translation"))
    if len(prims) != 1 or moved or "indices" not in prims[0] or "TEXCOORD_0" not in prims[0]["attributes"] or prims[0].get("mode", 4) != 4:
        raise Leave("this 3D file is not a single painted piece")
    p = prims[0]
    tex = (j["materials"][p["material"]] if "material" in p else {}).get("pbrMetallicRoughness", {}).get("baseColorTexture")
    if not tex:
        raise Leave("this model has no paint picture")
    img = j["textures"][tex["index"]]["source"]
    im = Image.open(io.BytesIO(view(j, b, j["images"][img]["bufferView"])))
    a = p["attributes"]
    return {"j": j, "b": b, "img": img, "mode": im.mode, "tex": np.asarray(im.convert("RGB")), "alpha": im.getchannel("A") if im.mode == "RGBA" else None,
            "v": accessor(j, b, a["POSITION"]).astype(F), "uv": accessor(j, b, a["TEXCOORD_0"]).astype(F), "f": accessor(j, b, p["indices"]).reshape(-1, 3).astype(np.int64)}


def png(rgb, alpha=None, level=5):
    """A normal PNG, squeezed by several threads at once (Pillow does it with one)."""
    if alpha is not None:
        rgb = np.dstack([rgb, np.asarray(alpha)])
    h, w, n = rgb.shape
    rows = rgb.reshape(h, w * n)
    size = max(1, -(-h // (THREADS * 3)))

    def block(a):
        b = min(h, a + size)
        x = rows[a:b].astype(np.int16)
        up = np.vstack([rows[a - 1:a] if a else np.zeros((1, w * n), np.uint8), rows[a:b - 1]]).astype(np.int16)
        left, corner = np.zeros_like(x), np.zeros_like(x)
        left[:, n:], corner[:, n:] = x[:, :-n], up[:, :-n]
        q = left + up - corner
        da, db, dc = np.abs(q - left), np.abs(q - up), np.abs(q - corner)
        near = np.where((da <= db) & (da <= dc), left, np.where(db <= dc, up, corner))
        ways = [(1, left), (2, up), (4, near)]
        out = [(x - g).astype(np.uint8) for _, g in ways]
        best = np.argmin([np.abs(o.view(np.int8).astype(np.int16)).sum(1) for o in out], 0)
        data = np.empty((b - a, w * n + 1), np.uint8)
        for i, o in enumerate(out):
            data[best == i, 0], data[best == i, 1:] = ways[i][0], o[best == i]
        raw = data.tobytes()
        c = zlib.compressobj(level, zlib.DEFLATED, -15)
        return c.compress(raw) + c.flush(zlib.Z_FINISH if b == h else zlib.Z_FULL_FLUSH), raw
    done = pmap(block, range(0, h, size))
    check = 1
    for _, raw in done:
        check = zlib.adler32(raw, check)
    body = b"\x78\x5e" + b"".join(c for c, _ in done) + struct.pack(">I", check)
    chunk = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if n == 4 else 2, 0, 0, 0)) + chunk(b"IDAT", body) + chunk(b"IEND", b"")


def glb_write(g, picture, path):
    """The same file with its paint exchanged (None = keep it), and the metal picture when that was put right; everything else is copied byte for byte."""
    j = json.loads(json.dumps(g["j"]))
    fresh = {}
    for img, d in ((g["img"], picture), g.get("matt") or (None, None)):
        if d is not None:
            j["images"][img]["mimeType"] = "image/png"
            fresh[j["images"][img]["bufferView"]] = d
    parts, at = [], 0
    for i, v in enumerate(j["bufferViews"]):
        d = fresh[i] if i in fresh else view(g["j"], g["b"], i)
        v["byteOffset"], v["byteLength"] = at, len(d)
        d += b"\0" * (-len(d) % 4)
        parts.append(d)
        at += len(d)
    j["buffers"][0]["byteLength"] = at
    t = json.dumps(j, separators=(",", ":")).encode()
    t += b" " * (-len(t) % 4)
    size = 28 + len(t) + at
    if size > MAX_BYTES:
        raise Leave("the finished file would be too big")
    with open(path + ".part", "wb") as f:
        f.write(struct.pack("<4sIII4s", b"glTF", 2, size, len(t), b"JSON") + t + struct.pack("<I4s", at, b"BIN\0"))
        for d in parts:
            f.write(d)
    os.replace(path + ".part", path)


# ---------------------------------------------------------------- drawing triangles
def raster(t2, w, h, take, keep=None):
    """Which pixels each flat triangle covers. take(triangle numbers, pixel numbers, share of corner 1, share of corner 2) per batch."""
    lo = np.ceil(t2.min(1) - 0.5 - 1e-4).astype(np.int32)
    hi = np.floor(t2.max(1) - 0.5 + 1e-4).astype(np.int32)
    lo = np.maximum(lo, 0)
    hi = np.minimum(hi, [w - 1, h - 1])
    n = hi - lo + 1
    e1, e2 = t2[:, 1] - t2[:, 0], t2[:, 2] - t2[:, 0]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    ok = (n > 0).all(1) & (np.abs(det) > 1e-9)
    if keep is not None:
        ok &= keep
    steps = np.array([1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384])
    cx, cy = np.searchsorted(steps, np.maximum(n[:, 0], 1)), np.searchsorted(steps, np.maximum(n[:, 1], 1))
    cls = np.where(ok, cx * 32 + cy, -1)
    order = np.argsort(cls, kind="stable")
    cs = cls[order]
    jobs = []
    for c in np.unique(cs[cs >= 0]):
        a, b = np.searchsorted(cs, [c, c + 1])
        kw, kh = int(steps[c // 32]), int(steps[c % 32])
        size = max(1, 400000 // (kw * kh))
        jobs += [(kw, kh, a + i, min(b, a + i + size)) for i in range(0, b - a, size)]

    def one(job):
        kw, kh, a, b = job
        idx = order[a:b]
        gx, gy = [q.ravel() for q in np.meshgrid(np.arange(kw), np.arange(kh))]
        x, y = lo[idx, 0, None] + gx, lo[idx, 1, None] + gy
        px, py = x + F(0.5) - t2[idx, 0, 0, None], y + F(0.5) - t2[idx, 0, 1, None]
        inv = 1 / det[idx, None]
        s1 = (px * e2[idx, 1, None] - py * e2[idx, 0, None]) * inv
        s2 = (py * e1[idx, 0, None] - px * e1[idx, 1, None]) * inv
        q = (s1 >= -1e-4) & (s2 >= -1e-4) & (s1 + s2 <= 1 + 1e-4) & (x < w) & (y < h)
        r, k = np.nonzero(q)
        return take(idx[r], y[r, k].astype(np.int64) * w + x[r, k], s1[r, k].astype(F), s2[r, k].astype(F))

    return pmap(one, jobs)


# ---------------------------------------------------------------- the camera: yaw, pitch, roll, nearness, log size, shift x, shift y
def turn(p):
    cy, sy, cp, sp, cr, sr = np.cos(p[0]), np.sin(p[0]), np.cos(p[1]), np.sin(p[1]), np.cos(p[2]), np.sin(p[2])
    Y = np.array([[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]])
    X = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    Z = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return mul(mul(Z, X), Y).astype(F)


def project(p, x):
    """x: points around the middle of the model. Gives picture x, picture y, height towards the camera, stretch."""
    c = mul(x, turn(p).T)
    k = 1 / np.maximum(1 - F(p[3]) * c[:, 2], 0.05)
    s = F(np.exp(p[4])) * k
    return F(p[5]) + s * c[:, 0], F(p[6]) - s * c[:, 1], c[:, 2], k


def facing(p, x, n):
    """How straight the camera looks at each place: 1 = straight, 0 = edge on, below 0 = from behind."""
    r = turn(p)
    c, m = mul(x, r.T), mul(n, r.T)
    d = np.stack([-F(p[3]) * c[:, 0], -F(p[3]) * c[:, 1], 1 - F(p[3]) * c[:, 2]], 1)
    return (d * m).sum(1) / np.sqrt((d * d).sum(1))


def sh(n):
    x, y, z = n[:, 0], n[:, 1], n[:, 2]
    return np.stack([np.ones_like(x), x, y, z, x * y, y * z, x * z, x * x - y * y, 3 * z * z - 1], 1)


def cloud(g, count, rng):
    """Points spread evenly over the surface, with paint and direction."""
    v, f = g["x"], g["f"]
    fn, area = g["fn"], g["area"]
    c = np.cumsum(area, dtype=np.float64)
    i = np.searchsorted(c, (np.arange(count) + rng.random(count)) / count * c[-1]).clip(0, len(f) - 1)
    a, b = rng.random(count).astype(F), rng.random(count).astype(F)
    o = a + b > 1
    a[o], b[o] = 1 - a[o], 1 - b[o]
    t = f[i]
    q = lambda z: z[t[:, 0]] * (1 - a - b)[:, None] + z[t[:, 1]] * a[:, None] + z[t[:, 2]] * b[:, None]
    uv = q(g["uv"])
    s = g["small"]
    h, w = s.shape[:2]
    col = s[(uv[:, 1] * h).astype(int).clip(0, h - 1), (uv[:, 0] * w).astype(int).clip(0, w - 1)]
    return q(v), fn[i], col


def splat(p, pts, size, scale):
    """A quick small drawing of the model from points: paint, direction, where the model is."""
    x, n, col = pts
    R = turn(p)
    n = mul(n, R.T)
    c = mul(x, R.T)
    near = F(p[3])
    front = np.flatnonzero(n[:, 2] * (1 - near * c[:, 2]) - near * (c[:, 0] * n[:, 0] + c[:, 1] * n[:, 1]) > 0)
    c, n, col = c[front], n[front], col[front]
    z = c[:, 2]
    s = F(np.exp(p[4]) * scale) / np.maximum(1 - near * z, F(0.05))
    u, v = np.floor(F(p[5] * scale) + s * c[:, 0]).astype(np.int64), np.floor(F(p[6] * scale) - s * c[:, 1]).astype(np.int64)
    ok = (u >= 0) & (v >= 0) & (u < size) & (v < size)
    at = v[ok] * size + u[ok]
    z = z[ok]
    top = np.full(size * size, -9, F)
    np.maximum.at(top, at, z)
    win = z >= top[at]
    i = np.nonzero(ok)[0][win]
    C, N, M = np.zeros((size * size, 3), F), np.zeros((size * size, 3), F), np.zeros(size * size, F)
    C[at[win]], N[at[win]], M[at[win]] = col[i], n[i], 1
    return C, N, M


def dress(C, N, M, P, B, W=None):
    """The drawing lit like the picture (soft light worked out from the picture itself) on the picture's own background."""
    m = M > 0
    if m.sum() < 60:
        return None
    s, c, y = sh(N[m]), C[m] + 0.02, P[m]
    out = B.copy()
    gain = np.ones(3, F)
    w = np.ones(len(y), F)
    ridge = 0.001 * m.sum() * np.eye(9)
    for _ in range(3):
        a = s * (c * gain).mean(1)[:, None]
        aw = a * w[:, None]
        k = np.linalg.solve(mul(aw.T, a) + ridge, mul(aw.T, y.mean(1)) + ridge[0])
        lit = c * mul(s, k).clip(0.15, 4)[:, None]
        gain = ((lit * y * w[:, None]).sum(0) / ((lit * lit * w[:, None]).sum(0) + 1e-6)).clip(0.4, 2.5).astype(F)
        w = (1 / (1 + ((y - lit * gain) / 0.12) ** 2)).mean(1)
    out[m] = np.clip(lit * gain, 0, 1.2)
    return out


def background(P):
    """The smooth background behind the object, worked out from the rim of the picture."""
    h, w = P.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(F)
    x, y = x / w * 2 - 1, y / h * 2 - 1
    t = np.stack([np.ones_like(x), x, y, x * y, x * x, y * y], -1).reshape(-1, 6)
    d = np.minimum(np.minimum(np.arange(w)[None], np.arange(w)[::-1][None]), np.minimum(np.arange(h)[:, None], np.arange(h)[::-1][:, None]))
    rim = (d < max(2, w // 16)).ravel()
    q = P.reshape(-1, 3)
    wt = np.ones(rim.sum(), F)
    for _ in range(8):
        k = np.linalg.solve(mul((t[rim] * wt[:, None]).T, t[rim]) + 1e-3 * np.eye(6), mul((t[rim] * wt[:, None]).T, q[rim]))
        r = np.abs(q[rim] - mul(t[rim], k)).max(1)
        wt = 1 / (1 + (r / 0.02) ** 2)
    return mul(t, k).reshape(h, w, 3).astype(F).clip(0, 1)


def shrink(a, size):
    """Smaller copy by averaging. a: square, float."""
    im = [np.asarray(Image.fromarray(a[..., c]).resize((size, size), Image.BOX)) for c in range(a.shape[2])]
    return np.stack(im, -1)


def outline(P, B, given=None):
    """Where the object probably is, by difference from the background; a soft shadow (darker, same colour) does not count."""
    if given is not None:
        return given > 0.5
    d = P - B
    lum = d.mean(2)
    tint = np.abs(d - lum[..., None]).max(2)
    noise = max(0.02, float(np.median(np.abs(d).max(2))) * 2)
    grad = np.hypot(ndi.sobel(P.mean(2), 0), ndi.sobel(P.mean(2), 1)) / 4
    m = (tint > noise * 1.5) | (np.abs(lum) > max(0.22, 4 * noise)) | (grad > 0.05)
    m = ndi.binary_fill_holes(ndi.binary_closing(np.pad(m, 6), iterations=3))[6:-6, 6:-6]
    m = ndi.binary_opening(m, iterations=1)
    lab, n = ndi.label(m)
    if not n:
        return m
    area = ndi.sum(m, lab, np.arange(1, n + 1))
    return np.isin(lab, 1 + np.nonzero(area > 0.05 * area.max())[0])


def cost(p, pts, P, B, size, scale, soft):
    """How far the drawing is from the picture, place by place."""
    C, N, M = splat(p, pts, size, scale)
    D = dress(C, N, M, P, B)
    if D is None:
        return None
    r = (D - P).reshape(size, size, 3)
    if soft:
        r = np.stack([ndi.gaussian_filter(r[..., c], soft, truncate=3) for c in range(3)], -1)
        wide = 0.03 * size          # edges and marks count more than broad brightness: a shadow on the floor must not pull the model down
        r = r - F(0.8) * np.stack([ndi.gaussian_filter(r[..., c], wide, truncate=2) for c in range(3)], -1)
    return r, M.reshape(size, size), D


def robust(r, far=0.1):
    return float((1 - 1 / (1 + (r / F(far)) ** 2)).mean())


def refine(p, pts, P, B, size, side, rounds, far, soft=1.2):
    """Small steps (Gauss-Newton) that bring the drawing closer to the picture."""
    scale = size / side
    Ps, Bs = shrink(P, size).reshape(-1, 3), shrink(B, size).reshape(-1, 3)
    px = side / size
    reach = 0.5 * np.exp(p[4])                      # half the model's size in picture pixels
    step = np.array([px / reach, px / reach, px / reach, 3 * px / reach, px / reach, px, px])
    lam = 0.02
    c = cost(p, pts, Ps, Bs, size, scale, soft)
    if c is None:
        return p, 9.0
    best = robust(c[0], far)
    for _ in range(rounds):
        def one(i):
            out = []
            for s in (1, -1):
                q = p.copy()
                q[i] += s * step[i]
                e = cost(q, pts, Ps, Bs, size, scale, soft)
                out.append(e[0] if e else c[0])
            return ((out[0] - out[1]) / 2).ravel()
        J = np.stack([one(i) for i in range(7)], 1)
        r = c[0].ravel()
        w = 1 / (1 + (r / F(far)) ** 2) ** 2
        A, b = mul((J * w[:, None]).T, J), mul((J * w[:, None]).T, r)
        moved = False
        for _t in range(4):
            d = -np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-9), b)
            d = d.clip(-8, 8)
            q = p + d * step
            q[3] = q[3].clip(0.0, 1.1)
            q[1] = q[1].clip(-0.7, 1.5)
            q[2] = q[2].clip(-0.5, 0.5)
            e = cost(q, pts, Ps, Bs, size, scale, soft)
            s = robust(e[0], far) if e else 9
            if s < best:
                gain, moved = best - s, True
                p, c, best, lam = q, e, s, max(lam / 4, 1e-3)
                break
            lam = lam * 6 + 1e-3
        if not moved or (gain < best * 0.002 and np.abs(d).max() < 0.5):
            break
    return p, best


def find_camera(g, P, B, mask, rng):
    side = P.shape[0]
    few, mid, many = cloud(g, 30000, rng), cloud(g, 60000, rng), cloud(g, 180000, rng)
    size = 64
    Ps, Bs = shrink(P, size), shrink(B, size)
    ms = shrink(mask[..., None].astype(F), size)[..., 0] > 0.5
    if ms.sum() < 40:
        raise Leave("the object could not be told apart from the background")
    # the maker may have left out thin things (a branch, a string): so the frame without them is tried as well
    # a pale thing on a pale floor: small differences must count for more
    far = float((0.3 * np.percentile(np.abs(P - B).max(2)[mask], 80)).clip(0.03, 0.1))
    boxes, big = [], ms.sum()
    for thin in (0, 2, 5):
        q = np.pad(ms, 8)
        q = ndi.binary_opening(q, iterations=thin)[8:-8, 8:-8] if thin else ms
        if q.sum() < 0.35 * big:
            break
        yy, xx = np.nonzero(q)
        b = np.array([xx.min(), yy.min(), xx.max() + 1, yy.max() + 1]) * side / size
        if all(np.abs(b - o[0]).max() > 0.05 * side for o in boxes):
            boxes.append((b, q))

    def guess(a):
        yaw, pitch, near, (box, ms) = a
        p = np.array([yaw, pitch, 0, near, 0, 0, 0], np.float64)
        u, v, _, _ = project(p, few[0][::8])
        l, t, r, b = u.min(), v.min(), u.max(), v.max()
        s = np.sqrt((box[2] - box[0]) / (r - l) * (box[3] - box[1]) / (b - t))
        p[4] = np.log(s)
        p[5], p[6] = (box[0] + box[2]) / 2 - s * (l + r) / 2, (box[1] + box[3]) / 2 - s * (t + b) / 2
        e = cost(p, few, Ps.reshape(-1, 3), Bs.reshape(-1, 3), size, size / side, 0)
        if e is None:
            return 9, p
        M = e[1] > 0
        iou = (M & ms).sum() / max(1, (M | ms).sum())
        either = M | ms
        return 1 - iou + 2 * float((1 - 1 / (1 + (e[0][either] / 0.12) ** 2)).mean()), p
    tries = [(np.radians(y), np.radians(t), n, b) for i, b in enumerate(boxes) for y in range(0, 360, 12) for t in (-8, 6, 20, 35, 52, 72) for n in ((0.4,) if i else (0.25, 0.65))]
    got = sorted(pmap(guess, tries), key=lambda q: q[0])
    pick = []
    for s, p in got:
        if all(abs((p[0] - q[0] + np.pi) % (2 * np.pi) - np.pi) > 0.3 or abs(p[1] - q[1]) > 0.3 for q in pick):
            pick.append(p)
        if len(pick) == 8:
            break
    a = sorted(pmap(lambda p: refine(p, mid, P, B, 96, side, 8, far), pick), key=lambda q: q[1])[:3]
    b = sorted(pmap(lambda q: refine(q[0], many, P, B, 160, side, 8, far), a), key=lambda q: q[1])
    # the best two are brought into place and judged by their marks and edges
    ends = []
    for q, s in b[:2]:
        if s < b[0][1] * 1.15:
            q = settle(g, q, P, B, 384, 2)
            d = draw(g, q * [1, 1, 1, 1, 1, 0.375, 0.375] + [0, 0, 0, 0, np.log(0.375), 0, 0], 384)
            D = dress(d["C"] * d["ao"], d["N"], d["M"], shrink(P, 384).reshape(-1, 3), shrink(B, 384).reshape(-1, 3)).reshape(384, 384, 3)
            ends.append((alike(D, shrink(P, 384), d["M"].reshape(384, 384), 0.05 * np.exp(q[4]) * 0.375), q, s))
    ends.sort(key=lambda q: -q[0])
    _, p, s = ends[0]
    p = settle(g, p, P, B, 512, 2)
    rival = next((q[1] for q in b if abs((p[0] - q[0][0] + np.pi) % (2 * np.pi) - np.pi) > 0.35), None)
    return p, {"first": got[0][0], "score": s, "far": far, "score192": b[0][1], "rival": rival}


def settle(g, p, P, B, side=512, rounds=4):
    """The last pixels: see where the model's own marks and edges sit in the picture, and move the camera to fit all of them at once."""
    k = side / P.shape[0]
    Ps, Bs = shrink(P, side), shrink(B, side)
    p = p.copy()
    p[4] += np.log(k)
    p[5:] *= k
    for _round in range(rounds):
        d = draw(g, p, side)
        D = dress(d["C"] * d["ao"], d["N"], d["M"], Ps.reshape(-1, 3), Bs.reshape(-1, 3)).reshape(side, side, 3)
        fl, sure = drift(D, Ps, side, 0.05 * np.exp(p[4]))
        at = np.nonzero(d["M"] & (d["cos"].ravel() > 0.2))[0]
        x, w = d["pos"][at], sure.ravel()[at]
        u0, v0, _, _ = project(p, x)
        tu, tv = u0 + fl[0].ravel()[at], v0 + fl[1].ravel()[at]
        q = p.copy()
        reach = 0.5 * np.exp(p[4])
        step = np.array([1 / reach, 1 / reach, 1 / reach, 3 / reach, 1 / reach, 1, 1]) * 0.5
        for _ in range(6):
            u, v, _, _ = project(q, x)
            ru, rv = u - tu, v - tv
            l = np.hypot(ru, rv)
            t = w / (1 + (l / max(1.0, 1.5 * float(np.median(l)))) ** 2) ** 2
            J = []
            for i in range(7):
                e = q.copy()
                e[i] += step[i]
                a, b, _, _ = project(e, x)
                J.append(np.concatenate([a - u, b - v]))
            J = np.stack(J, 1)
            tt = np.concatenate([t, t])
            A = mul((J * tt[:, None]).T, J)
            q = q - np.linalg.solve(A + 1e-3 * np.diag(np.diag(A)), mul((J * tt[:, None]).T, np.concatenate([ru, rv]))) * step
            q[3] = q[3].clip(0.0, 1.1)
        p, moved = q, float(np.median(np.hypot(*[a - b for a, b in zip(project(q, x)[:2], (u0, v0))])))
        if moved < 0.3:
            break
    p[4] -= np.log(k)
    p[5:] /= k
    return p


def prepare(g):
    v, f = g["v"], g["f"]
    lo, hi = v.min(0), v.max(0)
    g["mid"], g["size"] = (lo + hi) / 2, float((hi - lo).max())
    g["x"] = (v - g["mid"]) / F(g["size"])
    a, b, c = (g["x"][f[:, i]] for i in range(3))
    n = np.cross(b - a, c - a)
    l = np.linalg.norm(n, axis=1)
    g["area"], g["fn"] = l / 2, n / np.maximum(l, 1e-20)[:, None]
    h, w = g["tex"].shape[:2]
    k = max(1, w // 1024)
    g["small"] = g["tex"][:h // k * k, :w // k * k].reshape(h // k, k, w // k, k, 3).mean((1, 3), dtype=F) / 255


# ---------------------------------------------------------------- one exact drawing, and what the picture gives there
def smooth(x, a, b):
    t = ((x - a) / (b - a)).clip(0, 1)
    return t * t * (3 - 2 * t)


def blur(a, s):
    if a.ndim == 2:
        k = int(s / 4)
        if k > 1:             # a wide blur on a smaller copy: the same to the eye, many times quicker
            h, w = a.shape
            q = Image.fromarray(a.astype(F)).resize((max(1, round(w / k)), max(1, round(h / k))), Image.BOX)
            q = ndi.gaussian_filter(np.asarray(q), s * q.width / w, mode="nearest", truncate=3)
            return np.asarray(Image.fromarray(q).resize((w, h), Image.BICUBIC))
        return ndi.gaussian_filter(a, s, mode="nearest", truncate=3)
    return np.stack(pmap(lambda c: ndi.gaussian_filter(a[..., c], s, mode="nearest", truncate=3), range(a.shape[2])), -1)


def pick(img, u, v):
    """Soft reading of a picture at places between its pixels (pixel middles at .5)."""
    h, w = img.shape[:2]
    u, v = (u - F(0.5)).clip(0, w - 1.001), (v - F(0.5)).clip(0, h - 1.001)
    x, y = u.astype(np.int32), v.astype(np.int32)
    a, b = u - x, v - y
    if img.ndim == 3:
        a, b = a[:, None], b[:, None]
    q = img.reshape(h * w, -1) if img.ndim == 3 else img.ravel()
    i = y * w + x
    return (q[i] * (1 - a) + q[i + 1] * a) * (1 - b) + (q[i + w] * (1 - a) + q[i + w + 1] * a) * b


def draw(g, p, side, flip=None):
    """The model from the camera, triangle by triangle. flip = (direction, offset): the mirrored model instead."""
    x, fn = g["x"], g["fn"]
    if flip is not None:
        x, fn = mirror(x, flip), mirror(fn, (flip[0], 0))
    f = g["f"]
    u, v, z, k = project(p, x)
    t = np.stack([np.stack([u[f[:, i]], v[f[:, i]]], 1) for i in range(3)], 1).astype(np.float64)
    mid = (x[f[:, 0]] + x[f[:, 1]] + x[f[:, 2]]) / 3
    cos = facing(p, mid, fn)
    fz = z[f]
    n = side * side
    parts = raster(t, side, side, lambda i, px, a, b: (i, px, a, b, fz[i, 0] * (1 - a - b) + fz[i, 1] * a + fz[i, 2] * b), cos > 0)
    i, px, a, b, d = [np.concatenate(q) for q in zip(*parts)]
    top = np.full(n, -9, F)
    np.maximum.at(top, px, d)
    w = d >= top[px]
    i, px, a, b = i[w], px[w], a[w], b[w]
    uv = g["uv"][f[i, 0]] * (1 - a - b)[:, None] + g["uv"][f[i, 1]] * a[:, None] + g["uv"][f[i, 2]] * b[:, None]
    C, N, c = np.zeros((n, 3), F), np.zeros((n, 3), F), np.zeros(n, F)
    s = g["small"]
    M = top > -9
    C[px] = pick(s, uv[:, 0] * s.shape[1], uv[:, 1] * s.shape[0])
    ao = np.ones(n, F)
    near = lambda q: (ndi.gaussian_filter(q * M, side / 400) / np.maximum(ndi.gaussian_filter(M.astype(F), side / 400), 0.05)).ravel()
    if g["ao"] is not None:
        ao[px] = pick(g["ao"], uv[:, 0] * g["ao"].shape[1], uv[:, 1] * g["ao"].shape[0])
        M = M.reshape(side, side)
        ao = near(ao.reshape(side, side))
        M = M.ravel()
    N[px], c[px] = mul(fn[i], turn(p).T), cos[i]
    met = np.zeros(n, F)
    if g["metal"] is not None:
        m = g["metal"]
        met[px] = pick(m, uv[:, 0] * m.shape[1], uv[:, 1] * m.shape[0])
    pos = np.zeros((n, 3), F)
    pos[px] = g["x"][f[i, 0]] * (1 - a - b)[:, None] + g["x"][f[i, 1]] * a[:, None] + g["x"][f[i, 2]] * b[:, None]
    return {"pos": pos, "ao": ao[:, None], "C": C, "N": N, "M": M, "z": top.reshape(side, side), "cos": c.reshape(side, side), "metal": met.reshape(side, side), "ids": i}


def drift(D, P, side, most):
    """Small soft shifts that bring the picture's features onto the model's own (the shape is never an exact copy)."""
    f = np.zeros((2, side, side), F)
    for size in (side // 8, side // 4, side // 2):
        a, b = blur(shrink(D, size), 1), blur(shrink(P, size), 1)
        k = side / size
        fl = np.stack([np.asarray(Image.fromarray(f[i]).resize((size, size), Image.BILINEAR)) for i in range(2)]) / k
        yy, xx = np.mgrid[0:size, 0:size].astype(F) + F(0.5)
        win = max(3.0, 0.035 * size)
        for _ in range(4):
            q = pick(b, (xx + fl[0]).ravel(), (yy + fl[1]).ravel()).reshape(size, size, 3)
            m = (a + q) / 2
            gx, gy, r = ndi.sobel(m, 1) / 8, ndi.sobel(m, 0) / 8, a - q
            w = (1 / (1 + (r / 0.12) ** 2)).mean(2, keepdims=True)
            A, B_, C, E, G = [blur((w * t).sum(2), win) for t in (gx * gx, gx * gy, gy * gy, gx * r, gy * r)]
            e = 3e-5
            det = (A + e) * (C + e) - B_ * B_
            fl += np.stack([((C + e) * E - B_ * G) / det, ((A + e) * G - B_ * E) / det]).clip(-1, 1)
            fl = np.stack([blur(fl[i], win / 2) for i in range(2)])
            l = np.hypot(*fl)
            fl *= np.minimum(1, most / k / np.maximum(l, 1e-6))
        f = np.stack([np.asarray(Image.fromarray(fl[i]).resize((side, side), Image.BILINEAR)) for i in range(2)]) * k
    # how sure: only places with marks in both directions say where they belong
    sure = det / (A + C + 2 * e)
    return f, np.asarray(Image.fromarray(sure.astype(F)).resize((side, side), Image.BILINEAR))


def palette(lg, Q, C, w, metal, size):
    """What to multiply the picture's colours with to get the maker's own: learned per colour, near by, and only where both agree on what is painted there.
    Working per colour keeps a blue coat from tinting the orange leg next to it."""
    from scipy.cluster.vq import kmeans2
    l = Q.mean(2)
    feat = np.stack([(Q[..., 0] - Q[..., 1]) * 1.2, (Q[..., 0] + Q[..., 1]) / 2 - Q[..., 2], l * 0.6, smooth(metal, 0.35, 0.65) * 0.3], -1)
    at = np.flatnonzero(w.ravel() > 0.2)
    if len(at) < 500:
        at = np.flatnonzero(w.ravel() > 0)
    few = feat.reshape(-1, 4)[at[:: max(1, len(at) // 6000)]].astype(np.float64)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")         # an empty colour group is fine
        mid = kmeans2(few, few[np.linspace(0, len(few) - 1, 10).astype(int)], iter=12, minit="matrix")[0]
    top = bot = 0
    small = max(1, int(size / 200))            # the learning happens on a small copy
    h, wd = w.shape
    sh_ = (wd // small, h // small)
    less = lambda q: np.asarray(Image.fromarray(q.astype(F)).resize(sh_, Image.BOX))
    lg_, w_, f_ = np.stack([less(lg[..., c]) for c in range(3)], -1), less(w), np.stack([less(feat[..., c]) for c in range(4)], -1)

    def one(m):
        near = np.exp(-((f_ - m) ** 2).sum(2) / (2 * 0.09 ** 2)) * w_
        if near.sum() < 1e-3:
            return None
        flat, v = near.ravel(), lg_.reshape(-1, 3)
        base = (v * flat[:, None]).sum(0) / flat.sum()
        for _ in range(6):
            t = flat / (1 + (np.abs(v - base).max(1) / 0.2) ** 2) ** 2
            base = (v * t[:, None]).sum(0) / t.sum()
        t = (flat / (1 + (np.abs(v - base).max(1) / 0.3) ** 2) ** 2).reshape(near.shape)
        s = 0.035 * size / small
        low = ndi.gaussian_filter(t, s) + 0.15
        g = np.stack([(ndi.gaussian_filter(lg_[..., c] * t, s) + 0.15 * base[c]) / low for c in range(3)], -1)
        # one paint colour may be off as a whole (the maker likes strong colours), but its hue may not wander much from place to place
        # (only towards a stronger colour, and only as far as the maker is of one mind about it: smeared paint is always duller, that is no guide)
        own = base - base.mean()
        hue = v - v.mean(1, keepdims=True) - own
        apart = float((np.abs(hue).max(1) * flat).sum() / flat.sum())
        a, c = m[0] / 1.2, m[1] / 3
        stronger = own[0] * (c + a / 2) + own[1] * (c - a / 2) - own[2] * 2 * c > 0
        most = 0.16 + 0.54 * stronger * float(1 - smooth(np.float64(apart), 0.15, 0.28))
        a = g.mean(2, keepdims=True)
        g = a + own.clip(-most, most) + (g - a - own).clip(-0.12, 0.12)
        up = np.stack([np.asarray(Image.fromarray(g[..., c].astype(F)).resize((wd, h), Image.BICUBIC)) for c in range(3)], -1)
        k = np.exp(-((feat - m.astype(F)) ** 2).sum(2) / F(2 * 0.09 ** 2)) + F(1e-6)
        return up * k[..., None], k
    for q in pmap(one, mid):
        if q is not None:
            top, bot = top + q[0], bot + q[1]
    g = top / bot[..., None]
    a = g.mean(2, keepdims=True)
    return np.exp(a.clip(-0.9, 0.7) + (g - a).clip(-0.8, 0.8)).astype(F)


def as_soft(Q, C, w, m3, px):
    """The picture made as soft as the maker's paint. Compared sharp against smeared, a thin black line next to orange would count as
    'should be lighter' and come out grey."""
    def soft(a, s):
        return a if not s else blur(a * m3[..., None], s) / np.maximum(blur(m3, s), 1e-3)[..., None]
    c = C - soft(C, 16 * px)
    t = w[..., None]

    def fit(s):
        q = soft(Q, s)
        h = q - soft(Q, 16 * px)
        return float((c * h * t).sum() / np.sqrt((c * c * t).sum() * (h * h * t).sum() + 1e-12)), q
    best = (-2, Q)
    for s in (0, 1.2, 2.2, 3.5, 5.5):
        got = fit(s * px)
        if got[0] <= best[0] + 0.002:
            break
        best = got
    return best[1]


# ---------------------------------------------------------------- the model's colours, pulled towards those of the picture
def lab(c):
    """Colours as the eye sees them (OKLab): lightness, green to red, blue to yellow."""
    c = np.asarray(c, F).clip(0, 1)
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(F)
    q = np.cbrt(np.einsum("...j,ij->...i", c, np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]], F)))
    return np.einsum("...j,ij->...i", q, np.array([[0.2104542553, 0.793617785, -0.0040720468], [1.9779984951, -2.428592205, 0.4505937099], [0.0259040371, 0.7827717662, -0.808675766]], F))


def unlab(c):
    q = np.einsum("...j,ij->...i", c, np.array([[1, 0.3963377774, 0.2158037573], [1, -0.1055613458, -0.0638541728], [1, -0.0894841775, -1.291485548]], F)) ** 3
    c = np.einsum("...j,ij->...i", q, np.array([[4.0767416621, -3.3077115913, 0.2309699292], [-1.2684380046, 2.6097574011, -0.3413193965], [-0.0041960863, -0.7034186147, 1.7076147010]], F)).clip(0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055).astype(F)


def learn_colours(C, Q, W, size):
    """For each main colour of the model: what the picture shows in the same places. Gives a table that turns any paint colour into a better one;
    colours the picture does not show stay as they are. Returns (table, how far off before, after)."""
    # only from even patches: where two colours run into each other in the maker's soft paint, the mixture is no colour of its own
    r = 0.006 * size
    even = np.abs(C - blur(C, r)).max(2) < 0.045
    w = ((W > 0.3) & even).astype(F)
    s = 0.0015 * size
    n = blur(w, s)
    at = np.flatnonzero(((n > 0.5) & (w > 0)).ravel())
    if len(at) < 2000:
        return None
    at = at[:: max(1, len(at) // 60000)]
    m, q = [lab((blur(c * w[..., None], s).reshape(-1, 3)[at] / n.ravel()[at, None])) for c in (C, Q)]
    # a picture in dim light is darker than the paint; one that is lighter than the paint says the paint is too dark
    tone = lambda c: np.log(np.maximum(c[:, 0], F(0.05)))
    bright = tone(q) - tone(m)
    common = min(0.0, float(np.percentile(bright, 92)) - 0.04)
    # small boxes of nearly the same colour; two shades of the model that are one in the picture so become one
    cell = np.floor(m / F([0.08, 0.016, 0.016]) + F(0.5)).astype(np.int64)
    cell = ((cell[:, 0] + 100) * 1000 + cell[:, 1] + 500) * 1000 + cell[:, 2] + 500
    keys, moves, many = [], [], []
    for i, n in zip(*np.unique(cell, return_counts=True)):
        if n < max(40, 0.001 * len(m)):
            continue
        k = cell == i
        a, b = np.median(m[k], 0), np.median(q[k], 0)
        b = b * a[0] / max(b[0], 0.05)            # as if both were equally bright
        # the picture must be of one mind about this colour: smeared or misplaced paint teaches nothing
        near = q[k][:, 1:] * (a[0] / np.maximum(q[k][:, :1], 0.05)) - b[1:]
        apart = float(np.percentile(np.hypot(*near.T), 70))
        sure = float(1 - smooth(np.float64(apart), 0.025, 0.055))
        ca, cb = np.hypot(*a[1:]), np.hypot(*b[1:])
        turn_ = (np.arctan2(b[2], b[1]) - np.arctan2(a[2], a[1]) + np.pi) % (2 * np.pi) - np.pi
        turn_ = 0.0 if abs(turn_) > 1.2 else np.clip(turn_, -0.5, 0.5)        # another colour altogether: that is not the same paint
        turn_ *= sure * float(smooth(np.float64(min(ca, cb)), 0.02, 0.05))
        # a picture is often a little hazy: strong colours may only lose a little, or they turn muddy (haze hardly turns the hue: when that is off, the picture is right)
        # and the maker's soft paint is always a little duller than the picture: only a clear difference makes a colour stronger
        strong = np.log(np.clip(cb / max(ca, 1e-3), max(0.75, 0.92 - max(0.0, abs(float(turn_)) - 0.15)), 1.3))
        strong = min(strong, max(0.0, strong - 0.1)) * sure * float(smooth(np.float64(min(ca, cb)), 0.02, 0.05))
        # darker in the picture may just be shade, so nothing gets darker; clearly lighter means the paint is too dark
        off = float(np.percentile(bright[k], 70)) - 0.04 - common        # judged where the light falls
        light = np.clip(off - 0.04, 0, 0.08) * sure
        # grey strokes of the maker where the picture is clearly coloured: they take the colour of the picture
        gone = sure ** 2 * float(smooth(np.float64(cb - 1.5 * ca), 0.0, 0.03) * smooth(np.float64(cb), 0.05, 0.08))
        turn_, strong = turn_ * (1 - gone), strong * (1 - gone)
        keys.append(a)
        many.append(n)
        moves.append((turn_, strong, light, *((b - a)[1:] * gone)))
    if not keys:
        return None
    keys, moves = np.array(keys, F), np.array(moves, F)
    side = 48
    ax = np.linspace(0, 1, side, dtype=F)
    grid = lab(np.stack(np.meshgrid(ax, ax, ax, indexing="ij"), -1)).reshape(-1, 3)
    many = np.array(many, F)

    def soften(at, moves):
        far = (((at[:, None] - keys[None]) * F([0.3, 1, 1])) ** 2).sum(2)
        k = np.exp(-far / F(2 * 0.014 ** 2)) + F(0.05) * np.exp(-far / F(2 * 0.035 ** 2))      # near by exactly, a little further off roughly
        each = k * many                            # colours seen often have more to say
        return mul(each, moves) / (each.sum(1) + F(1e-6))[:, None] * (k.sum(1) / (k.sum(1) + F(0.015)))[:, None]
    # neighbours pull at each other: an orange chest beside a yellow head stayed too red and the head went too yellow. So each hue is told how far it still is off
    want = moves[:, 0].copy()
    for _ in range(4):
        moves[:, 0] = (moves[:, 0] + F(0.8) * (want - soften(keys, moves)[:, 0])).clip(want - F(0.15), want + F(0.15))
    t = soften(grid, moves)
    out = grid.copy()
    c, s_ = [k(t[:, 0]) * np.exp(t[:, 1] + t[:, 2]) for k in (np.cos, np.sin)]
    out[:, 1], out[:, 2] = grid[:, 1] * c - grid[:, 2] * s_, grid[:, 1] * s_ + grid[:, 2] * c
    out[:, 1:] += t[:, 3:]
    out[:, 0] *= np.exp(t[:, 2])
    table = (unlab(out) - unlab(grid)).reshape(side, side, side, 3)
    new = lab(recolour(C.reshape(-1, 3)[at], table))
    old = lab(C.reshape(-1, 3)[at])
    fair = lambda z: z[:, 1:] / np.maximum(z[:, :1], F(0.2)) * F(0.7)
    d = [float((np.hypot(*(fair(z) - fair(q)).T) + F(0.5) * np.maximum(tone(q) - tone(z) - F(common + 0.08), 0)).mean()) * 100 for z in (old, new)]
    return table, d[0], d[1]


def recolour(c, table):
    """The table read softly between its entries. c: many colours, 0 to 1."""
    n = len(table)
    x = c.clip(0, 1) * F(n - 1)
    i = np.minimum(x.astype(np.int32), n - 2)
    x = x - i
    t = table.reshape(-1, 3)
    at = (i[:, 0] * n + i[:, 1]) * n + i[:, 2]
    out = 0
    for a in (0, 1):
        for b in (0, 1):
            for e in (0, 1):
                k = (x[:, 0] if a else 1 - x[:, 0]) * (x[:, 1] if b else 1 - x[:, 1]) * (x[:, 2] if e else 1 - x[:, 2])
                out = out + t[at + (a * n + b) * n + e] * k[:, None]
    return (c + out).clip(0, 1)


def recolour_all(tex, table):
    out = np.empty_like(tex)

    def one(a):
        part = tex[a:a + 128]
        out[a:a + 128] = (recolour(part.reshape(-1, 3) / F(255), table) * 255 + F(0.5)).astype(np.uint8).reshape(part.shape)
    pmap(one, range(0, len(tex), 128))
    return out


def rim_free(P, B, inside, size):
    """How far each place of the picture lies inside the object, not counting single hairs and whiskers: at a ragged outline the
    background shines through, and that is not paint."""
    k = max(1, int(round(0.004 * size)))
    core = ndi.binary_opening(np.pad(inside, k), iterations=k)[k:-k, k:-k]
    return ndi.distance_transform_edt(core).astype(F)


def unlike(R, C, size):
    """1 where the new paint would be paler and lighter than anything the model has near by: background, white hairs, shine.
    Dark marks are left alone: panel gaps and eyes are often missing in the maker's soft paint."""
    span = max(3, int(0.03 * size))
    grey, light = lambda c: c.max(2) - c.min(2), lambda c: c.mean(2)
    c = blur(C, 1)
    paler = ndi.minimum_filter(grey(c), span) - grey(R)
    lighter = light(R) - ndi.maximum_filter(light(c), span)
    return smooth(paler, 0.05, 0.12) * smooth(lighter, 0.02, 0.1)


def offer(d, P, B, side, reach, inside=None, learn=False):
    """What the picture can give to this drawing: shifts, brightness and colour match, and how far to trust each place."""
    px = side / 1024
    M = d["M"].reshape(side, side)
    D = dress(d["C"] * d["ao"], d["N"], d["M"], P.reshape(-1, 3), B.reshape(-1, 3)).reshape(side, side, 3)
    C = d["C"].reshape(side, side, 3)
    yy, xx = np.mgrid[0:side, 0:side].astype(F) + F(0.5)
    fl, _ = drift(D, P, side, 0.03 * reach * 2)
    Q = pick(P, (xx + fl[0]).ravel(), (yy + fl[1]).ravel()).reshape(side, side, 3)
    # trust: straight on, away from outlines and steps in depth
    z = np.where(M, d["z"], -9)
    lap = np.abs(np.stack([2 * z - np.roll(z, 1, a) - np.roll(z, -1, a) for a in (0, 1)])).max(0)
    away = ndi.distance_transform_edt(M & (lap < 0.02))
    m3 = M.astype(F)
    size = 2 * reach
    cos = blur(d["cos"] * m3, 2 * px) / np.maximum(blur(m3, 2 * px), 1e-3)
    W = smooth(cos, 0.12, 0.4) * smooth(away, 0.004 * size, 0.016 * size)
    # background colour near an outline
    near = ndi.distance_transform_edt(M) < 0.05 * size
    toD = np.abs(Q - D).max(2)
    k = (Q * B).sum(2) / (B * B).sum(2)            # the floor in a shadow is the background, only darker
    bad = near & (np.abs(Q - B * k[..., None]).max(2) < 0.04) & (k > 0.3) & (k < 1.08) & (toD > 0.09)
    bad = ndi.binary_propagation(bad & (ndi.distance_transform_edt(M) < 0.012 * size), mask=bad)
    W = W * (1 - ndi.gaussian_filter(ndi.binary_dilation(bad, iterations=max(1, int(3 * px))).astype(F), 2 * px).clip(0, 1))
    if inside is not None:                        # the same rim in the picture itself
        deep = pick(inside, (xx + fl[0]).ravel(), (yy + fl[1]).ravel()).reshape(side, side)
        W = W * np.where(ndi.distance_transform_edt(M) < 0.06 * size, smooth(deep, 0.003 * size, 0.014 * size), 1)
    # places where picture and model clearly show different things
    s = 0.02 * size
    nb = np.maximum(blur(m3, s), 1e-3)
    gap = np.abs(blur(Q * m3[..., None], s) - blur(D * m3[..., None], s)).max(2) / nb
    # bare metal is a mirror: how light it looks says little, so there only the colour has to agree
    tone = smooth(blur(d["metal"], px), 0.35, 0.65)
    # where the picture had to be pulled far or unevenly, model and picture have different shapes: lines would land in the wrong place
    far = np.hypot(*fl) / size
    pull = np.sqrt(sum(q * q for i in range(2) for q in np.gradient(blur(fl[i], 0.01 * size))))
    W = W * (1 - smooth(blur(far, 0.01 * size), 0.018, 0.028)) * (1 - smooth(pull, 0.2, 0.45))
    W = W * (1 - smooth(gap * (1 - 0.6 * tone), 0.22, 0.42))
    # a shine in the picture is light, not paint
    lq, lc = blur(Q.mean(2), 2 * px), blur(D.mean(2), 2 * px)
    lc = ndi.maximum_filter(np.maximum(lc, C.mean(2)), max(3, int(0.03 * reach * 2)))
    grey = Q.max(2) - Q.min(2)
    W = W * (1 - smooth(lq - lc, 0.12, 0.3) * (1 - smooth(grey, 0.25, 0.45)))
    # the maker's broad colour and brightness stay; metal and not-metal are matched apart
    e = 0.06
    lit = blur(D.mean(2) * m3, 3 * px) / np.maximum(blur(C.mean(2) * m3, 3 * px), 0.02)
    lit = np.where(M, lit / max(1e-3, float(np.median(lit[M]))), 1).clip(0.8, 1.25)[..., None]      # the light that lies on the picture, taken off again
    table = learn_colours(C, Q, W * m3 * (Q.max(2) < 0.985), size)      # (overexposed places have lost their colour) if learn else None
    if table:
        C = recolour(C.reshape(-1, 3), table[0]).reshape(C.shape) * m3[..., None]
    lg = np.log((C + e) / (as_soft(Q / lit, C, W * m3, m3, px) + e)).clip(-1.6, 1.6)
    G = palette(lg, Q / lit, C, W * m3 + 0.01 * m3, d["metal"], size) / lit
    # light and shade are not paint: where the colour is the same and only the brightness drifts softly, the maker's paint stays
    gap = (Q + e) * G - e - C
    keep = blur(m3, 0.006 * size)
    soft = blur(gap * m3[..., None], 0.006 * size) / np.maximum(keep, 1e-3)[..., None]
    lum = soft.mean(2)
    tint = np.abs(soft - lum[..., None]).max(2)
    real = np.maximum(smooth(tint, 0.03, 0.08), smooth(np.abs(lum), 0.1, 0.24))
    real = blur(ndi.maximum_filter(real, max(3, int(0.018 * size))), 0.004 * size)       # with its whole surroundings, or a halo stays
    X = soft * (1 - real.clip(0, 1))[..., None]
    most_ = ndi.maximum_filter(C.mean(2), max(3, int(0.03 * size)))         # nothing gets broadly lighter than the maker's lightest paint near by
    X = X + np.maximum(blur(C.mean(2), 0.004 * size) + (soft - X).mean(2) - most_ - 0.04, 0)[..., None]
    odd = unlike(((Q + e) * G - e - X).clip(0, 1), C, size)
    W = W * (1 - blur(ndi.maximum_filter(odd, max(3, int(3 * px))), px).clip(0, 1))
    return {"table": table, "odd": odd, "D": D, "Q": Q, "W": W.astype(F), "G": G.astype(F), "fl": fl, "M": M, "z": z.astype(F), "C": C, "e": e, "X": X.astype(F), "pull": round(float(np.percentile(pull[M], 80)), 3)}


def alike(a, b, m, s):
    """How alike two pictures are in their shapes and edges (1 = the same), without broad brightness."""
    if m.sum() < 400:
        return 0.0
    if a.shape[0] >= 1024:          # half the size says the same
        a, b = shrink(a, a.shape[0] // 2), shrink(b, b.shape[0] // 2)
        m, s = m[::2, ::2], s / 2
    m = m.astype(F)
    def hp(q):
        q = q - blur(q * m[..., None], s) / np.maximum(blur(m, s), 1e-3)[..., None]
        return q[m > 0]
    x, y = hp(a), hp(b)
    return float((x * y).sum() / np.sqrt((x * x).sum() * (y * y).sum() + 1e-9))


# ---------------------------------------------------------------- mirror halves
def mirror(x, flip):
    n = np.asarray(flip[0], F)
    return x - 2 * (mul(x, n) - F(flip[1]))[:, None] * n


def find_mirror(g, rng):
    """The upright plane whose two halves have the same shape and, broadly, the same paint. None when there is no clear one."""
    x, n, c = cloud(g, 60000, rng)
    tree = cKDTree(x)
    few = rng.choice(len(x), 2500, replace=False)
    # broad paint: the average of the neighbours
    _, nn = tree.query(x[few], 60, workers=THREADS)
    soft = c[nn].mean(1)

    def miss(a, o, idx=few):
        f = ([np.cos(a), 0, np.sin(a)], o)
        return tree.query(mirror(x[idx], f), workers=THREADS)

    def bad(a, o, idx=few):
        return float(np.minimum(miss(a, o, idx)[0], 0.05).mean())
    first = sorted((bad(np.radians(a), o, few[:500]), np.radians(a), o) for a in range(0, 180, 10) for o in np.arange(-0.16, 0.17, 0.04))
    good, seen = [], []
    for s, a, o in first:
        if len(seen) == 3:
            break
        if any(abs((a - q + np.pi / 2) % np.pi - np.pi / 2) < 0.3 for q in seen):
            continue
        seen.append(a)
        da, do = 0.09, 0.01
        s = bad(a, o, few[:1200])
        for _ in range(40):
            if da < 0.002:
                break
            s2, a2, o2 = min((bad(a + i * da, o + k * do, few[:1200]), a + i * da, o + k * do) for i in (-1, 0, 1) for k in (-1, 0, 1))
            if s2 < s - 1e-6:
                s, a, o = s2, a2, o2
            else:
                da, do = da / 2, do / 2
        dist, at = miss(a, o)
        turned = mirror(n[few], ([np.cos(a), 0, np.sin(a)], 0))
        same = (dist < 0.02) & ((turned * n[at]).sum(1) > 0.5)
        _, nm = tree.query(mirror(x[few], ([np.cos(a), 0, np.sin(a)], o)), 60, workers=THREADS)
        diff = np.abs(c[nm].mean(1) - soft).max(1)
        mix = np.abs(soft[rng.permutation(len(few))] - soft).max(1)
        good.append({"flip": ([float(np.cos(a)), 0.0, float(np.sin(a))], float(o)), "shape": round(float(same.mean()), 3),
                     "paint_gap": round(float(diff[same].mean()) if same.any() else 1.0, 3), "chance_gap": round(float(mix.mean()), 3)})
    good.sort(key=lambda q: q["paint_gap"] - q["shape"])
    return good[0]


def one_sided(P, M, reach):
    """Letters, numbers and badges in the picture: small clear marks in a row, or one clear lopsided mark on a plain patch."""
    side = P.shape[0]
    out = np.zeros((side, side), bool)
    size = 2 * reach
    broad = blur(P, 0.03 * size)
    d = blur(P, 0.7) - broad
    steep = ndi.gaussian_gradient_magnitude(P.mean(2), 1.0)
    for sign in (1, -1):
        lum = d.mean(2) * sign
        lab, n = ndi.label((lum > 0.07) & M, np.ones((3, 3)))
        rows = []
        for i, sl in enumerate(ndi.find_objects(lab), 1):
            h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
            if not (0.012 * size < h < 0.22 * size and w < 0.22 * size) or h < 6:
                continue
            own = lab[sl] == i
            fill = own.mean()
            if fill < 0.12:
                continue
            rim = own & ~ndi.binary_erosion(own)
            if np.median(steep[sl][rim]) < 0.035:       # a soft edge is light and shade, not print
                continue
            rows.append((sl[1].start + w / 2, sl[0].start + h / 2, w, h, sl))
            if h > 0.035 * size and w > 0.02 * size and 0.15 < fill < 0.8:      # one big mark by itself
                pad = max(3, int(0.015 * size))
                a = (slice(max(0, sl[0].start - pad), sl[0].stop + pad), slice(max(0, sl[1].start - pad), sl[1].stop + pad))
                ring = ~ndi.binary_dilation(lab[a] == i, iterations=2) & M[a]
                flat = ring.sum() > 30 and P[a][ring].std(0).max() < 0.06
                lop = (own & own[:, ::-1]).sum() / (own | own[:, ::-1]).sum()
                if flat and lop < 0.7:
                    out[a] |= ndi.binary_dilation(lab[a] == i, iterations=pad)
        link = {i: {i} for i in range(len(rows))}
        for i, a in enumerate(rows):
            for k in range(i):
                b = rows[k]
                h = max(a[3], b[3])
                if min(a[3], b[3]) > 0.7 * h and abs(a[0] - b[0]) < 0.75 * (a[2] + b[2]) + 0.35 * h and abs(a[1] - b[1]) < 0.45 * h and abs(a[0] - b[0]) > 0.4 * min(a[2], b[2]):
                    s = link[i] | link[k]
                    for q in s:
                        link[q] = s
        for s in link.values():
            if len(s) >= 3:
                for i in s:
                    sl = rows[i][4]
                    pad = max(3, int(0.6 * rows[i][3]))
                    out[max(0, sl[0].start - pad):sl[0].stop + pad, max(0, sl[1].start - pad):sl[1].stop + pad] = True
    return out


# ---------------------------------------------------------------- the paint
def bake(g, p, side, sides, big):
    """New paint for every texture place that the picture reaches. sides = [(offer, flip or None), ...], best first."""
    tex = g["tex"]
    h, w = tex.shape[:2]
    f, x, uv = g["f"], g["x"], g["uv"]
    new = tex.copy().reshape(-1, 3)
    share = np.zeros(h * w, np.uint8)
    owned = np.zeros(h * w, bool)
    kinds = np.zeros(len(sides))
    t = np.stack([uv[f[:, i]] * [w, h] for i in range(3)], 1).astype(np.float64)
    zoom = big.shape[0] / side

    def give(i, at, a, b):
        owned[at] = True
        pos = x[f[i, 0]] * (1 - a - b)[:, None] + x[f[i, 1]] * a[:, None] + x[f[i, 2]] * b[:, None]
        left = np.ones(len(i), F)
        col = np.zeros((len(i), 3), F)
        amount = []
        for o, flip in sides:
            q, m = (pos, g["fn"][i]) if flip is None else (mirror(pos, flip), mirror(g["fn"][i], (flip[0], 0)))
            u, v, z, _ = project(p, q)
            ok = (facing(p, q, m) > 0.1) & (u > 1) & (v > 1) & (u < side - 1) & (v < side - 1)
            k = np.nonzero(ok)[0]
            u, v, z = u[k], v[k], z[k]
            top = o["ztop"].ravel()[v.astype(np.int64) * side + u.astype(np.int64)]
            wt = pick(o["W"], u, v) * (1 - smooth(top - z, 0.008, 0.02)) * left[k]
            s = wt > 0.004
            k, u, v, wt = k[s], u[s], v[s], wt[s]
            fx, fy = pick(o["fl"][0], u, v), pick(o["fl"][1], u, v)
            c = pick(big, (u + fx) * F(zoom), (v + fy) * F(zoom))
            c = ((c + o["e"]) * pick(o["G"], u, v) - o["e"] - pick(o["X"], u, v)).clip(0, 1)
            col[k] += c * wt[:, None]
            left[k] -= wt
            amount.append(float(wt.sum()))
        s = left < 0.996
        new[at[s]] = ((tex.reshape(-1, 3)[at[s]] / F(255) * left[s, None] + col[s]) * 255 + F(0.5)).clip(0, 255).astype(np.uint8)
        share[at[s]] = ((1 - left[s]) * 255).astype(np.uint8)
        return amount, len(i)
    got = raster(t, w, h, give)
    kinds = np.sum([a for a, _ in got], 0) / max(1, owned.sum())
    # the thin rim round every patch of paint, so that no old colour shines through at the joins
    new = new.reshape(h, w, 3)
    share, owned = share.reshape(h, w), owned.reshape(h, w)
    done = owned.copy()
    for _ in range(3):
        for ax, st in ((0, 1), (0, -1), (1, 1), (1, -1)):
            src = np.roll(done, st, ax)
            put = np.flatnonzero((src & ~done).ravel())
            step = -st * (w if ax == 0 else 1)
            fr = (put + step) % (h * w)
            hit = share.ravel()[fr] > 0
            new.reshape(-1, 3)[put[hit]] = new.reshape(-1, 3)[fr[hit]]
            share.ravel()[put[hit]] = share.ravel()[fr[hit]]
            done.ravel()[put] = True
    return new, share, kinds


def load_picture(path, mask):
    im = ImageOps.exif_transpose(Image.open(path))
    al = None
    if mask:
        q = ImageOps.exif_transpose(Image.open(mask))
        al = q.getchannel("A") if q.mode in ("RGBA", "LA") else q.convert("L")
        al = al.resize(im.size, Image.BILINEAR)
    elif im.mode in ("RGBA", "LA", "PA") and np.mean(np.asarray(im.getchannel("A")) < 128) > 0.01:
        al = im.getchannel("A")
    if al is not None:
        flat = Image.new("RGB", im.size, (128, 128, 128))
        flat.paste(im.convert("RGB"), (0, 0), al)
        im = flat
    im = im.convert("RGB")
    s = max(im.size)
    x, y = (s - im.width) // 2, (s - im.height) // 2
    a = np.pad(np.asarray(im), ((y, s - im.height - y), (x, s - im.width - x), (0, 0)), "edge")
    if al is not None:
        al = np.pad(np.asarray(al), ((y, s - im.height - y), (x, s - im.width - x)))
    return a, al


METAL = False               # True = the wish says it is metal


def matt(q):
    """The metal picture without half metal on rough places, or None when there is nothing to put right. q: roughness in green, metal in blue.
    Nothing real is half metal. Where the maker could not decide (at most about 0.6) and says rough as well, it is fur, wood, cloth or skin, and half
    metal makes that look like copper. Measured fur, paws and a branch 0.3 to 0.6 metal with roughness 0.56 to 0.84; car paint of the same
    half metal has roughness below 0.45, and bare metal is above 0.65 metal. A model that is mostly clear metal is left alone altogether."""
    a = np.asarray(q)
    few = a[::4, ::4].reshape(-1, 3)
    few = few[few[:, 1] > 0]                     # the empty places between the pieces of paint do not count
    if not len(few) or (few[:, 2] > 0.7 * 255).mean() > 0.25:
        return None
    r, m = np.mgrid[0:256, 0:256].astype(F) / 255
    table = (m * 255 * (1 - smooth(r, 0.46, 0.54) * (1 - smooth(m, 0.61, 0.69))) + F(0.5)).astype(np.uint8)
    if np.abs(table[few[:, 1], few[:, 2]].astype(int) - few[:, 2]).mean() < 2:
        return None
    out = a.copy()
    out[..., 2] = table[a[..., 1], a[..., 2]]
    return out


def repaint(picture, src, dst, mask=None, use_mirror=True, debug=None):
    t0 = time.time()
    r = {"ok": True, "changed": False}
    times = {}
    better = None                # the whole paint with the picture's colours, when that is clearly nearer to the picture

    def lap(k):
        times[k] = round(time.time() - t0 - sum(times.values()), 1)
    try:
        g = glb_open(src)
        prepare(g)
        mr = g["j"]["materials"][[q for m in g["j"]["meshes"] for q in m["primitives"]][0]["material"]]["pbrMetallicRoughness"].get("metallicRoughnessTexture")
        g["metal"] = g["ao"] = None
        if mr:
            at = g["j"]["textures"][mr["index"]]["source"]
            q = Image.open(io.BytesIO(view(g["j"], g["b"], g["j"]["images"][at]["bufferView"]))).convert("RGB")
            dull = matt(q) if at != g["img"] and not METAL else None
            if dull is not None:
                g["matt"], r["half_metal_removed"] = (at, png(dull)), True
            if g["j"]["materials"][0].get("occlusionTexture", {}).get("index") == mr["index"]:
                g["ao"] = np.asarray(q.getchannel("R").reduce(max(1, q.width // 1024)), F) / 255
            g["metal"] = np.asarray(q.getchannel("B").reduce(max(1, q.width // 1024)), F) / 255
        a, al = load_picture(picture, mask)
        r["picture"] = [a.shape[1], a.shape[0]]
        side = 1024
        im = Image.fromarray(a)
        P = np.asarray(im.resize((side, side), Image.LANCZOS), F) / 255
        fine = min(4096, max(2048, a.shape[0]))
        big = np.asarray(im.resize((fine, fine), Image.LANCZOS), F) / 255
        given = np.asarray(Image.fromarray(al).resize((side, side)), F) / 255 if al is not None else None
        B = background(P) if given is None else np.full_like(P, 128 / 255)
        lap("read")
        rng = np.random.default_rng(0)
        p, m = find_camera(g, P, B, outline(P, B, given), rng)
        lap("camera")
        reach = float(0.5 * np.exp(p[4]))
        d = draw(g, p, side)
        inside = rim_free(P, B, outline(P, B, given), 2 * reach)
        o = offer(d, P, B, side, reach, inside, learn=True)
        lap("match")
        s = 0.05 * 2 * reach
        plain = P.copy()
        fit = {"error": round(m["score"], 3), "next_best": None if m["rival"] is None else round(m["rival"], 3), "alike": round(alike(o["D"], o["Q"], o["M"], s), 3), "alike_before_shift": round(alike(o["D"], plain, o["M"], s), 3),
               "shift": round(float(np.hypot(*o["fl"])[o["M"]].mean() / (2 * reach)), 4), "pull": o["pull"], "shift_px": round(float(np.hypot(*o["fl"])[o["M"]].mean()), 1), "trusted": round(float(o["W"][o["M"]].mean()), 3)}
        r.update(match=fit, camera={"yaw": round(float(np.degrees(p[0])), 1), "pitch": round(float(np.degrees(p[1])), 1), "roll": round(float(np.degrees(p[2])), 1), "distance": round(float(1 / max(p[3], 1e-3)), 2), "raw": [round(float(q), 5) for q in p]})
        if debug is not None:
            debug.update(p=p, offer=o, P=P, B=B, g=g)
        judge(fit, r)
        if o["table"]:
            table, far0, far1 = o["table"]
            r["colour"] = {"before": round(far0, 2), "after": round(far1, 2), "used": far0 > 1 and far1 < 0.9 * far0}      # what already matches is left alone
            if r["colour"]["used"]:
                g["tex"] = recolour_all(g["tex"], table)
                prepare(g)
                D = dress(o["C"].reshape(-1, 3) * d["ao"], d["N"], d["M"], P.reshape(-1, 3), B.reshape(-1, 3))
                o["D"] = D.reshape(side, side, 3)
                better = g["tex"]
            else:
                o = offer(d, P, B, side, reach, inside)
        lap("colour")
        if "apart" in r:
            raise Leave(r.pop("apart"))
        o["ztop"] = ndi.minimum_filter(o["z"], 3)
        sides = [(o, None)]
        r["mirror"] = {"used": False}
        if use_mirror and time.time() - t0 > MIRROR_BEFORE:
            r["mirror"]["why"] = "no time left on this busy PC"
        elif use_mirror:
            half, why = other_half(g, p, P, B, side, reach, o, rng, inside)
            r["mirror"] = why
            if half:
                sides.append(half)
                if debug is not None:
                    debug["half"] = half
        lap("mirror")
        new, share, kinds = bake(g, p, side, sides, big)
        lap("paint")
        r["painted"] = {"from_picture": round(float(kinds[0]), 3), "from_mirror": round(float(kinds[1]), 3) if len(kinds) > 1 else 0.0}
        if kinds[0] < 0.02:
            raise Leave("too little of the picture could be used safely")
        # last check: from the same camera the new paint must look more like the picture than the old one
        k = max(1, new.shape[1] // 2048)
        old = g["small"]
        g["small"] = new[::k, ::k].astype(F) / 255
        d2 = draw(g, p, side)
        lit = dress(d2["C"] * d2["ao"], d2["N"], d2["M"], o["Q"].reshape(-1, 3), B.reshape(-1, 3)).reshape(side, side, 3)
        before, after = alike(o["D"], o["Q"], o["W"] > 0.3, s), alike(lit, o["Q"], o["W"] > 0.3, s)
        g["small"] = old
        r["detail"] = {"before": round(before, 3), "after": round(after, 3)}
        if after < before + GAIN:
            raise Leave("the new paint would not have been better than the old one")
        glb_write(g, png(new, g["alpha"]), dst)
        lap("write")
        r["changed"] = True
        if debug is not None:
            debug.update(new=new, share=share)
    except Leave as e:
        r["why"] = str(e)
        if better is not None or r.get("half_metal_removed"):       # no fine detail then, but the right colours
            try:
                glb_write(g, None if better is None else png(better, g["alpha"]), dst)
                lap("write")
                r["changed"], r["only_colour"] = True, True
                if debug is not None:
                    debug.update(new=better)
            except Exception as e2:
                r["why"] += "; colours: %s" % e2
    except Exception as e:       # whatever goes wrong here must never cost the user the model
        r.update(ok=False, why="%s: %s" % (type(e).__name__, e))
    if not r["changed"] and os.path.abspath(src) != os.path.abspath(dst):
        shutil.copyfile(src, dst)
    r["times"] = times
    r["seconds"] = round(time.time() - t0, 1)
    return r


def judge(fit, r):
    """Refuse when the model and the picture do not clearly belong together from this camera."""
    if fit["alike"] < 0.33 or fit["alike_before_shift"] < 0.25 or fit["error"] > 0.3 or fit["trusted"] < 0.2:
        raise Leave("the picture and the model do not match well enough")
    if fit["shift"] > 0.0095 or fit["pull"] > 0.25:
        r["apart"] = "the model's shape differs too much from the picture"        # too far off for fine detail; the main colours can still be learned


def other_half(g, p, P, B, side, reach, o, rng, inside=None):
    q = find_mirror(g, rng)
    why = {"used": False, "shape": q["shape"], "paint_gap": q["paint_gap"], "chance_gap": q["chance_gap"]}
    if q["shape"] < 0.7:
        return None, dict(why, why="the two halves have different shapes")
    if q["paint_gap"] > 0.12 or q["paint_gap"] > 0.75 * q["chance_gap"] + 0.02:
        return None, dict(why, why="the two halves are painted differently")
    d = draw(g, p, side, q["flip"])
    h = offer(d, P, B, side, reach, inside)
    s = 0.05 * 2 * reach
    why["alike"] = round(alike(h["D"], h["Q"], h["M"], s), 3)
    if why["alike"] < 0.33 or why["alike"] < 0.6 * alike(o["D"], o["Q"], o["M"], s):
        return None, dict(why, why="the mirrored half does not match the picture")
    # only where both halves have the same shape and broadly the same paint, and nothing that must not be mirrored
    both = h["M"] & o["M"]
    m3 = both.astype(F)
    s = 0.04 * 2 * reach
    nb = np.maximum(blur(m3, s), 1e-3)
    gap = np.abs(blur(h["C"] * m3[..., None], s) - blur(o["C"] * m3[..., None], s)).max(2) / nb
    marks = one_sided(P, o["M"], reach)
    marks = ndi.binary_dilation(marks, iterations=4) if marks.any() else marks
    why["marks_kept_out"] = round(float(marks.sum() / o["M"].sum()), 3)
    fits = both * (1 - smooth(np.abs(h["z"] - o["z"]), 0.015, 0.035)) * (1 - smooth(gap, 0.12, 0.25))
    fits = ndi.gaussian_filter(np.minimum(fits, ~marks).astype(F), 6) ** 2 * o["W"].clip(0, 1) ** 0.5
    h["W"] = (h["W"] * fits).astype(F)
    h["ztop"] = ndi.minimum_filter(h["z"], 3)
    why["used"] = True
    return (h, q["flip"]), why


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("picture")
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--mask", help="the maker's own cut-out (see-through PNG or black and white)")
    ap.add_argument("--no-mirror", action="store_true")
    a = ap.parse_args()
    quiet()
    print(json.dumps(repaint(a.picture, a.src, a.dst, a.mask, not a.no_mirror)))


if __name__ == "__main__":
    main()
