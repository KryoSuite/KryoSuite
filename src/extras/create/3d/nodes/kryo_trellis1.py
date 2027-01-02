# SPDX-License-Identifier: GPL-3.0-or-later
# kryo_trellis1.py - loaded only by the 3D maker's own ComfyUI.
# A 3D model from a picture with TRELLIS image-large (MIT) and DINOv2 (Apache 2.0): both free for everybody, also for work. Out come the same two things
# the TRELLIS.2 steps give, a shape and a field of colours, so all steps after it (closing, paint, finishing) stay the same.
import logging
import os
import sys

import comfy.model_management as mm
import comfy.utils
import folder_paths
import numpy as np
import torch
from comfy_api.latest import Types
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from trellis1 import net, surface  # noqa: E402

KIND = "trellis1"
FILES = {"reader": "dinov2_large_registers.safetensors", "where": "ss_flow_img_dit_L_16l8_fp16.safetensors", "where_out": "ss_dec_conv3d_16l8_fp16.safetensors",
         "what": "slat_flow_img_dit_L_64l8p2_fp16.safetensors", "shape": "slat_dec_mesh_swin8_B_64l8m256c_fp16.safetensors", "colour": "slat_dec_gs_swin8_B_64l8gs32_fp16.safetensors"}
MEAN = (-2.1687545776367188, -0.004347046371549368, -0.13352349400520325, -0.08418072760105133, -0.5271206498146057, 0.7238689064979553, -1.1414450407028198, 1.2039363384246826)
STD = (2.377650737762451, 2.386378288269043, 2.124418020248413, 2.1748552322387695, 2.663944721221924, 2.371192216873169, 2.6217446327209473, 2.684523105621338)


def cut(image, mask):
    """The object in the middle of a black 518 x 518 picture, as the makers do it."""
    a = (mask.clamp(0, 1).cpu().numpy() * 255).round().astype(np.uint8)
    rgb = (image[..., :3].clamp(0, 1).cpu().numpy() * 255).round().astype(np.uint8)
    ys, xs = np.nonzero(a > 0.8 * 255)
    if not len(xs):
        raise ValueError("No object was found in this picture")
    cx, cy, size = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2, int(max(xs.max() - xs.min(), ys.max() - ys.min()) * 1.2)
    p = Image.fromarray(np.dstack([rgb, a]), "RGBA").crop((cx - size // 2, cy - size // 2, cx + size // 2, cy + size // 2)).resize((518, 518), Image.Resampling.LANCZOS)
    p = np.asarray(p).astype(np.float32) / 255
    return torch.from_numpy(((p[..., :3] * p[..., 3:]) * 255).astype(np.uint8).astype(np.float32) / 255).permute(2, 0, 1)[None]


def flow(model, x, cond, steps, cfg, tick):
    """The makers' sampler: straight steps with time 3 x stretched; the pull towards the picture only in the first half."""
    ts = np.linspace(1, 0, steps + 1)
    ts, no = 3 * ts / (1 + 2 * ts), torch.zeros_like(cond)
    for t, after in zip(ts[:-1], ts[1:]):
        mm.throw_exception_if_processing_interrupted()
        at = torch.tensor([1000 * t], device=x.device, dtype=torch.float32)
        v = model(x, at, cond)
        if t >= 0.5 and cfg:
            v = (1 + cfg) * v - cfg * model(x, at, no)
        x = x - float(t - after) * v
        tick()
    return x


@torch.no_grad()
def run(image, mask, seed, steps, cfg, dev, dtype, find, tick=lambda: None, note=logging.info):
    def use(cls, key, job):                     # one net at a time on the card
        m = net.load(cls, find(FILES[key]), dev, dtype)
        try:
            return job(m)
        finally:
            del m
            mm.soft_empty_cache()
    rnd = torch.Generator().manual_seed(seed)
    cond = use(net.Reader, "reader", lambda m: m(cut(image, mask).to(dev)))
    tick()
    z = use(net.StructureFlow, "where", lambda m: flow(m, torch.randn(8, 4096, generator=rnd).T.to(dev), cond, steps, cfg, tick))
    cells = use(net.StructureDecoder, "where_out", lambda m: torch.nonzero(m(z.T.reshape(1, 8, 16, 16, 16))[0, 0] > 0))
    note("KRYO 3D: %d cells" % len(cells))
    if len(cells) < 50:
        raise RuntimeError("No object came out of this picture")

    def details(m):
        m.prepare(cells)
        return flow(m, torch.randn(len(cells), 8, generator=rnd).to(dev), cond, steps, cfg, tick)
    s = use(net.DetailFlow, "what", details)
    s = s * torch.tensor(STD, device=dev) + torch.tensor(MEAN, device=dev)
    out = use(net.MeshDecoder, "shape", lambda m: m(s, cells))
    p, tri, _ = surface.surface(out[1], out[0])
    del out
    col = paint(p, *use(net.ColourDecoder, "colour", lambda m: m(s, cells)))
    tick()
    p = torch.stack([p[:, 0], p[:, 2], -p[:, 1]], 1)          # the makers' "up" is the third number, the file's is the second
    note("KRYO 3D: %d points, %d triangles" % (len(p), len(tri)))
    return p, tri, col


def paint(p, at, colour, solid, size, turn, near=24):
    """The colour of every point of the surface: the soft dots around it, each as much as it covers the point."""
    from scipy.spatial import cKDTree
    keep = solid > 0.02
    if not keep.any():          # nothing solid enough to take a colour from: one grey, the shape is still good
        return torch.full((len(p), 3), 0.5, device=p.device)
    at, colour, solid, size, turn = at[keep], colour[keep], solid[keep], size[keep], turn[keep]
    out, tree = torch.empty(len(p), 3, device=p.device), cKDTree(at.cpu().numpy())
    w, x, y, z = turn.unbind(-1)
    R = torch.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y), 2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x), 2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1).view(-1, 3, 3)
    for a in range(0, len(p), 1 << 16):
        q = p[a:a + (1 << 16)]
        d, i = tree.query(q.float().cpu().numpy(), k=min(near, len(at)), workers=4)
        i = torch.from_numpy(i).to(p.device).view(len(q), -1)
        far = torch.einsum("nkji,nkj->nki", R[i], q[:, None] - at[i]) / size[i]           # in the dot's own directions and sizes
        m = -0.5 * (far ** 2).sum(-1)
        share = torch.softmax(m + solid[i].log(), 1)
        out[a:a + (1 << 16)] = (share[..., None] * colour[i]).sum(1)
    return out


def field(p, col, res=256):
    """Colours of the points as a field of small cubes, the form the paint step reads: colour, metal, roughness, solid."""
    c = ((p + 0.5) * res).floor().clamp(0, res - 1).long()
    key, inv = torch.unique((c[:, 0] * res + c[:, 1]) * res + c[:, 2], return_inverse=True)
    rgb = torch.zeros(len(key), 3, device=p.device).index_add_(0, inv, col) / torch.bincount(inv)[:, None]
    n = len(key)
    rest = torch.tensor([0.0, 0.7, 1.0], device=p.device).expand(n, -1)
    return torch.stack([torch.zeros_like(key), key // (res * res), key // res % res, key % res], 1), torch.cat([rgb, rest], 1)


class KryoPictureTo3D:
    CATEGORY, FUNCTION = "KryoSuite", "make"
    RETURN_TYPES, RETURN_NAMES = ("MESH", "VOXEL"), ("mesh", "voxel_colors")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"image": ("IMAGE",), "mask": ("MASK",), "seed": ("INT", {"default": 0, "min": 0, "max": 2 ** 63}),
                             "steps": ("INT", {"default": 25, "min": 1, "max": 100}), "cfg": ("FLOAT", {"default": 5.0, "min": 0.0, "max": 20.0})}}

    def make(self, image, mask, seed, steps, cfg):
        def find(name):
            p = folder_paths.get_full_path(KIND, name)
            if not p:
                raise RuntimeError("A model file is missing: " + name)
            return p
        dev = mm.get_torch_device()
        mm.unload_all_models()
        mm.soft_empty_cache()
        bar = comfy.utils.ProgressBar(2 * steps + 2)
        cpu, at = mm.is_device_cpu(dev), [0]
        told = os.path.join(folder_paths.get_temp_directory(), "kryo-step.txt")          # how far it is, for make3d.py

        def tick():
            bar.update(1)
            at[0] += 1
            try:
                with open(told, "w") as f:
                    f.write("%d %d" % (at[0], steps))
            except OSError:
                pass
        p, tri, col = run(image[0], mask[0], seed, steps, cfg, dev, torch.float32 if cpu else torch.float16, find, tick)
        cells, paint = field(p, col)
        return Types.MESH(vertices=p[None].float().cpu(), faces=tri[None].int().cpu()), Types.VOXEL(cells.cpu(), paint.cpu(), 256)


NODE_CLASS_MAPPINGS = {"KryoPictureTo3D": KryoPictureTo3D}
