# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# fit.py - does it really fit? Measured with the solids themselves, not judged by eye. Runs in the parts maker's own Python (trimesh + manifold3d).
# The pieces are drawn where they sit when everything is together. The program carries one line per fit:
#   # FIT: {"move": "drawer", "into": "case", "enters": [0, 1, 0], "travel": 60, "held": [[0, 0, 1], [1, 0, 0]]}
#   move   = name of the piece that moves, or the user's own object: {"cylinder": [d, length], "at": [x, y, z, rx, ry, rz]} or {"box": [w, d, h], "at": [...]} (centred in X and Y, on Z=0, turned, then shifted)
#   into   = name of the piece that stays;  enters = the direction it moves while going in;  travel = how far (mm);  held = directions in which it must NOT come out
# A ring that snaps onto something round carries "snap": true in its FIT line. Then the way in may pass lips that are a little narrower, but only when all of this is measured: it lies free in its place, it can be pushed in along its own
#   length without touching, a bar at least 84 percent as thick passes the mouth, the arms beside the mouth are thin enough to give, and the lips really hold it in. Nothing else is measured more loosely.
# Optional: # NOTE: one sentence the user should know (how to take the drawer out).
# Optional: # LAY: {"drawer": [180, 0, 0]} = how to turn a piece so that it prints flat.
# python fit.py <part.glb> <program.txt> <out folder>  -> {"ok", "why", "fits"}; when all is right also view.glb (pulled a little apart) and print.stl (flat, side by side)
import json, re, sys
import numpy as np

TOUCH = 2.0     # mm3 that may overlap: rounding, faces that just touch


def claims(text):
    """The FIT lines, also when one runs on over two comment lines or has words behind it."""
    out = []
    for m in re.finditer(r"(?m)^\s*#\s*FIT:\s*(?=\{)", text):
        out.append(json.JSONDecoder().raw_decode(re.sub(r"\n\s*#", " ", text[m.end():m.end() + 1500]))[0])
    return out


def solids(glb):
    """name -> manifold in mm, Z up, as the piece lies there"""
    import manifold3d as mf, trimesh
    s = trimesh.load(glb, process=False); up = np.array([[1000, 0, 0, 0], [0, 0, -1000, 0], [0, 1000, 0, 0], [0, 0, 0, 1.0]]); out = {}
    for n in s.graph.nodes_geometry:
        t, g = s.graph[n]; m = s.geometry[g].copy(); m.apply_transform(up @ t); m.merge_vertices(merge_tex=True, merge_norm=True, digits_vertex=4)
        x = mf.Manifold(mf.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))
        if x.is_empty() or x.volume() <= 0:
            raise ValueError("the piece '%s' is not a clean closed solid" % n)
        out[n] = x
    return out


def _unit(v):
    v = np.asarray(v, float); n = np.linalg.norm(v)
    if v.shape != (3,) or not n:
        raise ValueError("a direction must be three numbers, like [0, 1, 0]")
    return v / n


def _where(m):
    b = m.bounding_box()
    return ", in the space X %.1f to %.1f, Y %.1f to %.1f, Z %.1f to %.1f" % (b[0], b[3], b[1], b[4], b[2], b[5]) if not m.is_empty() else ""


def _name(n, parts, other=None):
    """The library renames twins (board.001) and the model mixes up names: take the piece that is clearly meant."""
    if not isinstance(n, str) or n in parts:
        return n
    low = lambda s: re.sub(r"\.\d+$", "", s).lower()
    hit = [p for p in parts if low(p) == low(n)] or [p for p in parts if low(n) in low(p) or low(p) in low(n)]
    if len(hit) != 1:       # "socket_piece" is the "socket_board"
        words = lambda s: set(re.split(r"[^a-z]+", low(s))) - {"", "piece", "board", "part", "body", "the", "male", "female"} or {low(s)}
        hit = [p for p in parts if words(p) & words(n)]
    left = [p for p in parts if p != other]
    return hit[0] if len(hit) == 1 else left[0] if len(left) == 1 else n


def names(cs, parts):
    for c in cs:
        a, b = c.get("move"), c.get("into")
        if isinstance(a, str) and len(parts) > 1:
            a = c["move"] = _name(a, parts, b if b in parts else None)
        c["into"] = _name(b, parts, a if isinstance(a, str) and a in parts else None)
    return cs


def pairs(cs, parts):
    """A name that is still unclear must not cost the design: measure every possible pair and take the one that goes together best."""
    for c in cs:
        own = isinstance(c.get("move"), str)
        if c.get("into") in parts and (not own or (c["move"] in parts and c["move"] != c["into"])) or len(parts) > 6 or (own and len(parts) < 2):
            continue
        every = [dict(c, move=a, into=b) for a in parts for b in parts if a != b] if own else [dict(c, into=b) for b in parts]
        best = min(every, key=lambda x: (len(check(x, parts)), _over(x, parts)))
        c.update(move=best["move"], into=best["into"])


def _over(c, parts):
    return (parts[c["move"]] ^ parts[c["into"]]).volume() if isinstance(c["move"], str) else 0


def _same(o, m):
    """Is the stand-in m really the user's object o, with its real size?"""
    k = "cylinder" if "cylinder" in o else "box"; real = [float(x) for x in o[k]]
    if not isinstance(m, dict) or k not in m:
        return False
    v = [float(x) for x in m[k]]
    if k == "cylinder":
        return abs(v[0] - real[0]) <= 0.02 * real[0] + 0.1 and v[1] >= 0.4 * real[1]
    a, b = sorted(v), sorted(real)
    return all(abs(x - y) <= 0.02 * y + 0.1 for x, y in zip(a[:2], b[:2])) and a[2] >= 0.4 * b[2]


def wanted(want, cs, parts):
    """want = what the user's words ask for, written down BEFORE anything was built: {"pieces": 2, "fits": [{"kind": "locked|holder|lid|other", "object": {"cylinder": [56, 225]} or null}]}"""
    bad, n = [], int(want.get("pieces") or 1)
    if len(parts) < n:
        bad.append("The user asked for %d separate pieces, the program makes %d (%s). Give every piece its own solid and return them all" % (n, len(parts), ", ".join(parts)))
    if len(parts) > n:
        bad.append("Only %d separate piece(s) are needed, the program makes %d (%s). s3d.join what belongs together, with 0.5 mm overlap, and return only the finished pieces" % (n, len(parts), ", ".join(parts)))
    fits, free = want.get("fits") or [], list(cs)
    if len(cs) < len(fits):
        bad.append("%d FIT lines are needed (%s), there are %d" % (len(fits), "; ".join(str(f.get("what") or f.get("kind")) for f in fits), len(cs)))
    for f in fits:
        o = f.get("object")
        c = next((c for c in free if (_same(o, c.get("move")) if o else isinstance(c.get("move"), str))), None)      # every fit gets a FIT line of its own
        if c is None:
            bad.append("no FIT line tests this: %s%s" % (f.get("what") or f.get("kind"), " with the real size %s" % json.dumps(o) if o else ""))
            continue
        free.remove(c)
        c["kind"] = f.get("kind") if f.get("kind") in ("locked", "lid", "holder", "inside") else "other"
    return bad


def _across(go):
    """Two directions square to the way in."""
    a = np.eye(3)[int(np.argmin(np.round(abs(go), 3)))]; a = _unit(a - go * float(a @ go))
    return a, np.cross(go, a)


def _span(m, go):
    b = m.bounding_box(); c = np.array([[b[i], b[j], b[k]] for i in (0, 3) for j in (1, 4) for k in (2, 5)]) @ go
    return c.min(), c.max()


def _words(v):
    v = np.round(np.asarray(v, float), 2) + 0.0
    return {(0, 0, -1): "down", (0, 0, 1): "up"}.get(tuple(v), "the direction [%g, %g, %g]" % tuple(v))


def _play(m, stay, go, u, v):
    """How far it can wobble along u, both ways together (measured up to 3 mm). Also lifted by 1 mm, and a little to the side v: what lies in a V or in a dovetail touches both flanks and is still not tight."""
    def free(v, m):
        last = 0.0
        for s in (0.05, 0.08, 0.1, 0.12, 0.15, 0.2, 0.25, 0.3, 1.0, 2.0, 3.0):
            if (m.translate([float(x) for x in v * s]) ^ stay).volume() > 0.3:
                break
            last = s
        return last
    return max(free(u, x) + free(-u, x) for x in (m, *(m.translate([float(i) for i in w]) for w in (-go, v * 0.1, v * -0.1))))


def thin(parts, least=0.8, enough=20.0):
    """Walls that no printer makes: places between two parallel faces that are thinner than this, together at least 20 mm2."""
    import trimesh
    bad = []
    for n, m in parts.items():
        g = m.to_mesh(); t = trimesh.Trimesh(np.asarray(g.vert_properties, float)[:, :3], np.asarray(g.tri_verts), process=False)
        p, f = trimesh.sample.sample_surface(t, 1500, seed=1); d = -t.face_normals[f]
        with np.errstate(all="ignore"):
            hit, ray, tri = t.ray.intersects_location(p + d * 1e-3, d, multiple_hits=False)
        w = np.linalg.norm(hit - p[ray], axis=1); at = (np.einsum("ij,ij->i", t.face_normals[tri], d[ray]) > 0.98) & (w > 0.02) & (w < least)
        if at.sum() >= 3 and t.area * at.sum() / len(p) >= enough:
            q = hit[at]; bad.append("the piece '%s' has walls that are only %.1f mm thick, around X %.0f, Y %.0f, Z %.0f: make every wall at least 1.6 mm" % ((n, np.median(w[at])) + tuple(np.median(q, axis=0))))
    return bad


def _round(c):
    """The round thing of a FIT line, d mm thick -> (solid, the direction of its length)"""
    import manifold3d as mf
    def make(d):
        p = [float(x) for x in c["move"]["at"]] + [0.0] * 3; h = float(c["move"]["cylinder"][1]); return mf.Manifold.cylinder(h, d / 2, d / 2, 96).rotate(p[3:6]).translate(p[:3])
    p = [float(x) for x in c["move"]["at"]] + [0.0] * 3; q = np.array(mf.Manifold.cube([1, 1, 1000], True).rotate(p[3:6]).to_mesh().vert_properties)[:, :3]
    far = q[int(np.argmax(np.linalg.norm(q, axis=1)))]; return make, _unit(np.round(_unit(far), 2))


def mouth(c, stay):
    """How thick a bar passes the mouth without touching, in mm."""
    import manifold3d as mf
    make, _ = _round(c); go = _unit(c["enters"]); d = float(c["move"]["cylinder"][0]); lo, hi = 0.0, d
    way = lambda x: (mf.Manifold.batch_hull([make(x), make(x).translate([float(v) for v in -go * (float(c["travel"]) + d)])]) ^ stay).volume()
    if way(d) <= 0.5:
        return d
    for _ in range(10):
        m = (lo + hi) / 2; lo, hi = (m, hi) if way(m) <= 0.01 else (lo, m)
    return lo


def snaps(c, stay, name):
    """It goes in past lips that spring open: is that true? -> what is wrong"""
    import manifold3d as mf
    if not isinstance(c.get("move"), dict) or "cylinder" not in c["move"]:
        return ["snap is only for the user's own round thing (a pipe, a rod)"]
    make, along = _round(c); go = _unit(c["enters"]); d, h = map(float, c["move"]["cylinder"]); m = make(d)
    if abs(float(along @ go)) > 0.05:
        return ["snap needs a way in that is square to the length of the round thing"]
    a, b = _span(m, along), _span(stay, along); out = [b[1] - a[0] + 1, b[0] - a[1] - 1]; bad = []
    if min((mf.Manifold.batch_hull([m, m.translate([float(x) for x in along * s])]) ^ stay).volume() for s in out) > TOUCH:
        bad.append("%s does not fit through the ring along its own length either: the ring is too tight or closed at both ends" % name)
    w = mouth(c, stay)
    if w < 0.84 * d:
        bad.append("the mouth is too narrow to snap: only %.1f mm open for a %.1f mm thing. Leave at least %.1f mm between the lips" % (w, d, 0.88 * d))
    p = (np.array(m.bounding_box()[:3]) + np.array(m.bounding_box()[3:])) / 2; at = float(-go @ p)          # the arms: from the middle a quarter of its thickness towards the mouth
    half = stay.trim_by_plane([float(x) for x in -go], at).trim_by_plane([float(x) for x in go], -at - 0.25 * d); stiff = (half - make(d + 2 * (3 + 0.12 * d))).volume()
    if w < d and stiff > 0.12 * max(half.volume(), 1e-6):
        bad.append("the arms beside the mouth are too thick to spring open: %.0f mm3 lies more than %.1f mm away from %s. Make a ring of even thickness, 2.4 to 4 mm" % (stiff, 3 + 0.12 * d, name))
    side = _unit(np.cross(go, along)); o = m.translate([float(x) for x in -go * 0.25 * d]) ^ stay          # on its way out it has to meet a lip on both sides: one lip alone is no grip
    if w < d and min(o.trim_by_plane([float(x) for x in side * s], float(side @ p) * s).volume() for s in (1, -1)) < 0.1:
        bad.append("only one side of the mouth holds %s: the ring must reach past its middle on both sides" % name)
    return bad


def check(c, parts, before=(), fine=False):
    """One FIT line -> list of what is wrong, measured. before = pieces that are already in their place when this one goes in."""
    import manifold3d as mf
    stay = parts.get(c.get("into"))
    if stay is None:
        return ["FIT names a piece '%s' that is not there. The pieces are: %s" % (c.get("into"), ", ".join(parts))]
    mv = c.get("move"); own = isinstance(mv, str)
    if own:
        if mv not in parts or mv == c["into"]:
            return ["FIT names a piece '%s' that is not there. The pieces are: %s. For the user's own object write its stand-in, for example {\"cylinder\": [56, 200], \"at\": [0, 0, 5]}" % (mv, ", ".join(parts))]
        m = parts[mv]
    else:
        if "cylinder" in mv:
            d, h = mv["cylinder"]; m = mf.Manifold.cylinder(h, d / 2, d / 2, 96)
        else:
            w, d, h = mv["box"]; m = mf.Manifold.cube([w, d, h]).translate([-w / 2, -d / 2, 0])
        p = [float(x) for x in mv["at"]] + [0.0] * 3; m = m.rotate(p[3:6]).translate(p[:3])
    go, bad, name = _unit(c["enters"]), [], mv if own else "the object"
    shift = lambda v: m.translate([float(x) for x in v]); over = lambda v: (shift(v) ^ stay).volume()
    a, b = _span(m, go), _span(stay, go); free_at = max(0.0, a[1] - b[0])          # so far back it is outside for certain
    travel = min(float(c["travel"]), free_at + 5)
    if travel < 1.5:
        bad.append("travel must be the full way in, until it is completely outside")
    x = over([0, 0, 0])
    if x > TOUCH:
        w = m ^ stay; deep = 2 * x / max(w.surface_area(), 1e-6)      # about how thick the overlap is
        bad.append("%s and '%s' overlap by %.0f mm3 when together%s%s" % (name, c["into"], x, _where(w), (". It is only about %.2f mm thick: the clearance is missing or shrinks to nothing right there. Use the same corner points for both, and move EVERY edge of the opening out by the clearance" % deep) if deep < 0.4 else ""))
    if over(-go * (travel + 0.5)) > TOUCH:
        bad.append("%s is not free yet at the start of the way in: travel is too short, or something is in the way" % name)
    way = stay
    for n in before:
        if n in parts and n not in (c["into"], mv if own else None):
            way = way + parts[n]
    snap = c.get("snap") is True
    if snap and x <= TOUCH:
        bad += snaps(c, stay, name)
    elif x <= TOUCH:
        if not own:          # a plain solid: the whole way in one go, nothing can slip between two steps
            w = mf.Manifold.batch_hull([m, shift(-go * travel)]) ^ way; hit, at = w.volume(), None
        else:
            k = int(min(500, max(24, travel / 0.75))) if fine else 24
            vols = [(shift(-go * travel * i / k) ^ way).volume() for i in range(1, k)]; hit = max(vols); at = travel * (int(np.argmax(vols)) + 1) / k; w = shift(-go * at) ^ way
        if hit > TOUCH:
            bad.append("%s can't be moved in: %s%.0f mm3 of it runs into solid material%s. The way in must be open" % (name, "" if at is None else "%.0f mm before the end, " % at, hit, _where(w)))
    stops = lambda u, start=np.zeros(3), far=(1.0, 2.0, 4.0): max(over(start + u * s) for s in far) > TOUCH      # does anything stop it within 4 mm?
    kind = c.get("kind"); need = [_unit(h) for h in c.get("held") or []]
    if x <= TOUCH and kind != "inside":          # it must still go in after printing
        p, q = _across(go); room = [_play(m, stay, go, p, q), _play(m, stay, go, q, p)]; least = 0.15 if own and kind == "other" else 0.23
        if min(room) < least - 0.001:
            bad.append("%s is too tight: only %.2f mm of play in all, a printed part will not go in. Leave 0.25 mm on EACH side" % (name, min(room)))
        if kind == "lid" and max(room) >= 3:
            bad.append("%s sits too loosely: it can slide %.0f mm or more to and fro. Leave 0.25 mm on each side" % (name, max(room)))
    if kind == "locked":          # once in, it may only come out the way it went in
        p, q = _across(go); need += [p, -p, q, -q]
    elif kind == "lid":
        need += [np.array(u, float) for u in ([1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, -1])]
    elif kind == "inside":        # things kept in a box: they get in, they lie on its floor, its walls go all the way round them; they may lie loose
        g, s = m.bounding_box(), stay.bounding_box(); need = [np.array([0, 0, -1.0])]
        if any(g[i] < s[i] - 0.01 or g[i + 3] > s[i + 3] + 0.01 for i in range(3)):
            bad.append("%s does not lie completely inside '%s': the room is too small" % (name, c["into"]))
    elif kind in ("holder", "other"):
        up = go[2] > 0.5           # it hangs on the thing (a hook over a door), the thing doesn't rest in it
        need = [go] + ([] if up or kind == "other" else [np.array([0, 0, -1.0])])
        back = -go * min(8.0, 0.15 * (a[1] - a[0])); far = tuple(4 + np.linalg.norm(back) * f for f in (0, 0.5, 1))        # lifted a little it must still be held: a tiny edge is no hold
        if not any(stops(u) and stops(-u) and stops(u, back, far) and stops(-u, back, far) for u in _across(go)):
            bad.append("%s is not really held: it can be pushed off sideways. It needs walls, a cup, a lip or a groove on two opposite sides that reach at least %.0f mm past where it rests" % (name, max(3, np.linalg.norm(back) + 1)))
        if kind == "holder" and not up:
            if over([0, 0, -4.3]) > TOUCH:        # everything it leans or stands on
                g = m.bounding_box(); area = (shift([0, 0, -4.3]) ^ stay).project().hull()
                if (area ^ mf.CrossSection.square([2, 2], True).translate([(g[0] + g[3]) / 2, (g[1] + g[4]) / 2])).area() < 0.5:
                    bad.append("%s would tip over: its middle is not above the place it rests on" % name)
    elif not need and not snap:
        bad.append("held is empty: say in which directions it must stay put")
    if snap:          # only the lips keep it in, so they have to
        side = _unit(np.cross(go, _round(c)[1])); need += [-go, side, -side]
    seen = set()
    for u in need:
        k = tuple(np.round(u, 2) + 0.0)
        if k not in seen and not stops(u):
            bad.append("nothing holds %s in %s: it can be pulled straight out that way (moved 4 mm, touched nothing)" % (name, _words(u)))
        seen.add(k)
    a, b = m.bounding_box(), stay.bounding_box()
    if all(min(a[i + 3], b[i + 3]) - max(a[i], b[i]) <= 0 for i in range(3)):
        bad.append("%s is not in or on '%s' at all" % (name, c["into"]))
    if bad and not own:
        span = lambda b: ", ".join("%s %.1f to %.1f" % (a, b[k], b[k + 3]) for k, a in enumerate("XYZ"))
        bad.append("(The object, as your FIT line places it, fills %s; '%s' fills %s. A stand-in cylinder stands upright along Z until rx or ry turns it: does it really lie in its place?)" % (span(a), c["into"], span(b)))
    return bad


def loose(parts):
    """Every piece is one solid, and no two are in the same place."""
    bad = []
    for n, m in parts.items():
        k = sum(x.volume() > 0.01 for x in m.decompose())
        if k > 1:
            bad.append("the piece '%s' falls apart into %d loose bits: every bit must touch the rest with 0.5 mm overlap, nothing may float" % (n, k))
    every = list(parts)
    for i, a in enumerate(every):
        for b in every[i + 1:]:
            w = parts[a] ^ parts[b]
            if w.volume() > TOUCH:
                bad.append("'%s' and '%s' are in the same place: they overlap by %.0f mm3%s" % (a, b, w.volume(), _where(w)))
    return bad


def _flat(q):
    """mm2 of the piece that really lies on the bed."""
    z = q.bounds[0][2]; low = (q.triangles[:, :, 2] < z + 0.02).all(axis=1)
    return float(q.area_faces[low].sum())


BED = (220.0, 220.0, 270.0)     # a normal printer


def _air(q):
    """mm2 that start in the air or stick out more than 2 mm past the layer below: what needs supports when it is printed as it lies."""
    import manifold3d as mf
    m = mf.Manifold(mf.Mesh(np.asarray(q.vertices, np.float32), np.asarray(q.faces, np.uint32))); b = m.bounding_box(); h = max(1.0, (b[5] - b[2]) / 400); low, sum_ = m.slice(b[2] + 0.1), 0.0
    for z in np.arange(b[2] + 0.1 + h, b[5], h):
        now = m.slice(float(z)); sum_ += sum(a for a in (c.area() for c in (now - low.offset(2.0 + h * 0.2)).decompose()) if a > 6); low = now
    return sum_


def _turned(q, step):
    """width and depth on the bed, turned by this many degrees"""
    a = np.radians(step); v = q.vertices; return np.ptp(v[:, 0] * np.cos(a) - v[:, 1] * np.sin(a)), np.ptp(v[:, 0] * np.sin(a) + v[:, 1] * np.cos(a))


def _fits_bed(q):
    return np.ptp(q.vertices[:, 2]) <= BED[2] and any(x <= BED[0] and y <= BED[1] for x, y in (_turned(q, s) for s in range(0, 90, 5)))


def finish(glb, text, out):
    """view.glb: the pieces as they go together, moving ones pulled back so you see how. print.stl: every piece flat on the bed, side by side."""
    import os, trimesh
    cs = claims(text); m = re.search(r"(?m)^\s*#\s*LAY:\s*(\{.*\})\s*$", text); lay = json.loads(m.group(1)) if m else {}
    s = trimesh.load(glb, process=False); zup = np.array([[1000, 0, 0, 0], [0, 0, -1000, 0], [0, 1000, 0, 0], [0, 0, 0, 1.0]]); back = np.linalg.inv(zup)
    every = list(s.graph.nodes_geometry); names(cs, every); pairs(cs, solids(glb)); flat, x, view = [], 0.0, trimesh.Scene(); info = {"supports": [], "too_big": [], "files": []}
    m = re.search(r"(?m)^#\s*NOTE:\s*(.{5,300})$", text)
    if m:
        info["note"] = m.group(1).strip()
    pull = {c["move"]: -_unit(c["enters"]) * float(c["travel"]) * 0.6 for c in cs if isinstance(c.get("move"), str)}
    for n in every:
        t, g = s.graph[n]; w = zup @ t; v = np.eye(4); v[:3, 3] = pull.get(n, [0, 0, 0]); view.add_geometry(s.geometry[g], node_name=n, geom_name=n, transform=back @ v @ w)
        q = s.geometry[g].copy(); q.apply_transform(w); q = trimesh.Trimesh(q.vertices, q.faces, process=False)
        said = next((v for k, v in lay.items() if _name(k, every) == n), None); said = said if isinstance(said, list) and len(said) == 3 else [0, 0, 0]
        tries = []
        for turn in [said] + [[0, 0, 0], [180, 0, 0], [90, 0, 0], [-90, 0, 0], [0, 90, 0], [0, -90, 0]]:
            y = q.copy()
            for a, ax in zip(turn, ([1, 0, 0], [0, 1, 0], [0, 0, 1])):
                y.apply_transform(trimesh.transformations.rotation_matrix(np.radians(float(a)), ax))
            y.merge_vertices(digits_vertex=4); tries.append((_flat(y), y))
        most = max(f for f, _ in tries); size = lambda y: y.bounds[1] - y.bounds[0]
        good = [(f, y) for f, y in tries if f > 1 and f >= 0.2 * most and size(y)[2] <= 8 * min(size(y)[:2])] or [max(tries, key=lambda x: x[0])]       # lies well and does not topple
        air = [(_air(y), not _fits_bed(y), f, y) for f, y in good]; least = min(a for a, big, _, _ in air if big == min(x[1] for x in air))
        near = [x for x in air if x[1] == min(y[1] for y in air) and x[0] <= least * 1.1 + 40]          # as good as without supports; of these the way the program says, else the flattest
        a, big, f, q = near[0] if near[0][3] is tries[0][1] and near[0][2] >= 0.25 * most else max(near, key=lambda x: x[2])
        info["supports"] += [n] * (a > 150); info["too_big"] += [n] * big
        lo, hi = q.bounds; q.apply_translation([-lo[0], -lo[1], -lo[2]]); flat.append(q)
    y0, deep = 0.0, 0.0          # side by side; a new row when the bed is full
    for q in flat:
        w, d, _ = q.bounds[1]
        if x and x + w > BED[0]:
            x, y0, deep = 0.0, y0 + deep + 10, 0.0
        q.apply_translation([x, y0, 0]); x += w + 10; deep = max(deep, d)
    if len(flat) > 1 and (y0 + deep > BED[1] or max(q.bounds[1][0] for q in flat) > BED[0]):          # not all on one bed: a file for every piece as well
        for n, q in zip(every, flat):
            f = "print-%s.stl" % re.sub(r"[^\w-]+", "_", n); q.export(os.path.join(out, f)); info["files"].append(f)
    lift = np.eye(4); lift[1, 3] = -view.bounds[0][1]; view.apply_transform(lift)
    view.export(os.path.join(out, "view.glb")); trimesh.util.concatenate(flat).export(os.path.join(out, "print.stl")); return info


def run(glb, text, want=None):
    try:
        cs, parts = claims(text), solids(glb); names(cs, parts); pairs(cs, parts); bad = (wanted(want, cs, parts) if want else []) or loose(parts)
        if bad:
            return {"ok": False, "fits": len(cs), "why": "\n".join(bad)}
        if not cs and (not want.get("fits") if want else re.search(r"(?m)^\s*#\s*FIT:\s*none", text) and len(parts) == 1):
            bad = thin(parts)
            return {"ok": not bad, "fits": 0, "why": "\n".join(bad)}
        if not cs:
            return {"ok": False, "fits": 0, "why": "There is no FIT line. Add one for every pair that goes together, or for the user's object."}
        bad, inside = thin(parts), []
        for c in cs:
            bad += check(c, parts, inside, True)
            inside.append(c.get("move") if isinstance(c.get("move"), str) else None)
        used = {n for c in cs for n in (c.get("into"), c.get("move")) if isinstance(n, str)}
        bad += ["the piece '%s' is in no FIT line: what does it fit to?" % n for n in parts if n not in used and len(parts) > 1]
        out = {"ok": not bad, "fits": len(cs), "why": "\n".join(bad)}
        for c in cs:
            if c.get("snap") is True and not bad:
                out["snap"] = "it snaps on: the mouth is %.1f mm wide for the %g mm thing, so the ring springs open a little when it is pressed in" % (mouth(c, parts[c["into"]]), float(c["move"]["cylinder"][0]))
        return out
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as e:
        return {"ok": False, "fits": 0, "why": "The FIT line can't be used: %s" % e}


if __name__ == "__main__":
    with open(sys.argv[2], encoding="utf-8") as f:
        text = f.read()
    r = run(sys.argv[1], text, json.loads(sys.argv[4]) if len(sys.argv) > 4 else None)
    if r["ok"]:
        r["print"] = finish(sys.argv[1], text, sys.argv[3])
    print(json.dumps(r))
