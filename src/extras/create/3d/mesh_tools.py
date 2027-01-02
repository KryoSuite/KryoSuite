# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# mesh_tools.py - small mesh/picture helper, run by make3d.py with the shared Python (processor only).
#   mesh_tools.py cutout IN.png OUT.png           -> {"mode": "alpha"|"plain"|"busy"}
#   mesh_tools.py stl IN.glb OUT.stl SIZE_MM [BED_X BED_Y BED_Z]  -> watertight + size report
import json, os, sys
if os.environ.get("KRYO_MESH"):          # trimesh and manifold3d: a part of their own
    sys.path.insert(0, os.path.join(os.environ["KRYO_MESH"], "site"))

import numpy as np


def cutout(src, dst):
    """Find the object without a model: real transparency first, then a plain one-colour background. 'busy' = needs BiRefNet."""
    from PIL import Image, ImageOps
    from scipy import ndimage
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGBA")
    a = np.asarray(im)
    mode = "busy"
    alpha = a[..., 3]
    if (alpha < 128).mean() > 0.01 and (alpha >= 128).mean() > 0.005:
        mode = "alpha"
    else:
        rgb = a[..., :3].astype(np.int16)
        edge = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
        colour = np.median(edge, axis=0)
        if (np.abs(edge - colour).max(axis=1) <= 14).mean() > 0.97:
            near = np.abs(rgb - colour).max(axis=2) <= 22
            lab, _ = ndimage.label(near)
            ids = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
            obj = ndimage.binary_opening(~np.isin(lab, ids[ids > 0]), iterations=1)
            if 0.005 < obj.mean() < 0.95:
                soft = np.clip(ndimage.gaussian_filter(obj.astype(np.float32), 0.7), 0, 1)
                a = np.dstack([a[..., :3], (soft * 255).astype(np.uint8)])
                mode = "plain"
    Image.fromarray(a, "RGBA" if a.shape[2] == 4 else None).save(dst)
    return {"mode": mode, "width": im.width, "height": im.height}


def tidy(f):
    """Without triangles that have become a line, and without pairs on the same three points: two that look opposite ways are a fold with nothing inside and go together (one alone would be a loose flap), two that look the same way become one."""
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])]
    s = np.sort(f, axis=1)
    way = np.where(((f[:, 0] < f[:, 1]).astype(int) + (f[:, 1] < f[:, 2]) + (f[:, 2] < f[:, 0])) == 2, 1, -1)
    _, one, n = np.unique(s, axis=0, return_inverse=True, return_counts=True)
    one = one.reshape(-1)
    if n.max(initial=1) == 1:
        return f
    total = np.bincount(one, way).round().astype(int)
    keep = way * total[one] > 0
    i = np.flatnonzero(keep)
    first = i[np.unique(one[i], return_index=True)[1]]
    return f[np.sort(first)]


def flaps(m, most=200):
    """Triangles that hang on a closed surface: one side free, another where there are three."""
    gone = 0
    for _ in range(20):
        e = np.sort(m.faces[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
        _, i, n = np.unique(e, axis=0, return_inverse=True, return_counts=True)
        n = n[i.reshape(-1)].reshape(-1, 3)
        out = (n == 1).any(1) & (n > 2).any(1)
        if not out.any() or gone + out.sum() > most:
            break
        m.update_faces(~out)
        gone += int(out.sum())
    m.remove_unreferenced_vertices()
    return gone


def apart(v, f, by=0.01):
    """Where a solid touches itself, two of its points lie on the same spot. In an STL they would become one, and the file would count as not closed. Each goes a hundredth of a millimetre towards its own side."""
    v = v.copy()
    for _ in range(4):
        _, same, n = np.unique(np.round(v, 4), axis=0, return_inverse=True, return_counts=True)
        twin = n[same.reshape(-1)] > 1
        if not twin.any():
            break
        e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
        e = e[twin[e[:, 0]]]
        to, k = np.zeros_like(v), np.zeros(len(v))
        np.add.at(to, e[:, 0], v[e[:, 1]])
        np.add.at(k, e[:, 0], 1)
        i = np.flatnonzero(twin & (k > 0))
        d = to[i] / k[i, None] - v[i]
        far = np.linalg.norm(d, axis=1, keepdims=True)
        v[i] += d / np.maximum(far, 1e-9) * np.minimum(by, far / 3)
    return v


def stl(src, dst, size_mm, bed=(220.0, 220.0, 270.0)):
    """Welded, Z-up, standing on the bed, longest side = size_mm. Reports honestly whether it is closed."""
    import trimesh
    import manifold3d
    scene = trimesh.load_scene(src)
    m = scene.to_mesh() if hasattr(scene, "to_mesh") else scene.dump(concatenate=True)
    m = trimesh.Trimesh(vertices=np.asarray(m.vertices, np.float64), faces=np.asarray(m.faces), process=False)
    if not len(m.faces):
        raise SystemExit("the 3D file has no surface")
    m.vertices = np.column_stack([m.vertices[:, 0], -m.vertices[:, 2], m.vertices[:, 1]])  # glTF Y-up -> printer Z-up
    m.apply_scale(size_mm / float(max(m.extents)))
    m.apply_translation([-m.bounds.mean(axis=0)[0], -m.bounds.mean(axis=0)[1], -m.bounds[0][2]])
    m.merge_vertices(merge_tex=True, merge_norm=True, digits_vertex=5)
    m.faces = tidy(m.faces)
    m.remove_unreferenced_vertices()
    repaired = []
    if not m.is_watertight and flaps(m):
        repaired.append("took loose flaps away")
    if not m.is_watertight:
        trimesh.repair.fill_holes(m)
        repaired.append("filled holes")
    if not m.is_winding_consistent or m.volume < 0:
        trimesh.repair.fix_normals(m)
        repaired.append("fixed inside/outside")
    solid = None
    try:
        mm = manifold3d.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32))
        mm.merge()
        solid = manifold3d.Manifold(mm)
        if solid.status() != manifold3d.Error.NoError or solid.is_empty():
            solid = None
    except Exception:
        solid = None
    if solid is not None and not m.is_watertight:
        out = solid.to_mesh()
        m = trimesh.Trimesh(vertices=apart(np.asarray(out.vert_properties, np.float64)[:, :3], np.asarray(out.tri_verts)), faces=np.asarray(out.tri_verts), process=False)
        repaired.append("rebuilt as a solid")
    m.export(dst)
    back = trimesh.load_mesh(dst)  # check the file really written, not the copy in memory
    ext = [float(x) for x in back.extents]
    fits = any(all(e <= b for e, b in zip(o, bed)) for o in (ext, [ext[1], ext[0], ext[2]]))
    return {"stl": dst, "watertight": bool(back.is_watertight), "manifold": solid is not None,
            "winding_ok": bool(back.is_winding_consistent), "size_mm": [round(e, 2) for e in ext], "fits_bed": fits, "bed_mm": list(bed),
            "volume_cm3": round(float(back.volume) / 1000, 3), "faces": int(len(back.faces)), "bodies": int(back.body_count),
            "repairs": repaired, "bytes": os.path.getsize(dst)}


def sample(dst):
    """A simple closed shape with a hole knocked into it, for the try after adding."""
    import trimesh
    m = trimesh.creation.cylinder(radius=0.3, height=1.0, sections=48)
    m.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))
    m.update_faces(np.arange(len(m.faces)) != 5)
    m.export(dst)
    return {"faces": int(len(m.faces)), "watertight": bool(m.is_watertight)}


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "cutout":
        r = cutout(a[0], a[1])
    elif cmd == "sample":
        r = sample(a[0])
    elif cmd == "stl":
        r = stl(a[0], a[1], float(a[2]), tuple(float(x) for x in a[3:6]) if len(a) >= 6 else (220.0, 220.0, 270.0))
    else:
        raise SystemExit("unknown command")
    print(json.dumps(r))
