# SPDX-License-Identifier: GPL-3.0-or-later
# kryo_outline.py - loaded only by the 3D maker's own ComfyUI.
# The background remover keeps the animal and drops what it stands on: "an owl on a branch" lost its branch. On a plain background that is easy to put right:
# whatever touches the object and has a clearly different colour from the background belongs to it. A shadow has the background's own tint, only darker, and stays out.
import numpy as np
from scipy import ndimage


def _lab(rgb):
    x = np.clip(rgb, 0, 1).astype(np.float32)
    x = np.where(x > 0.04045, ((x + 0.055) / 1.055) ** 2.4, x / 12.92) @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]], np.float32) / np.array([0.9505, 1.0, 1.089], np.float32)
    x = np.where(x > 0.008856, np.cbrt(x), 7.787 * x + 16 / 116)
    return np.stack([116 * x[..., 1] - 16, 500 * (x[..., 0] - x[..., 1]), 200 * (x[..., 1] - x[..., 2])], -1)


def keep_on(rgb, mask):
    """rgb: h x w x 3 (0-1), mask: h x w (0-1) from the background remover. -> (mask, how much was added as a share of the object)"""
    h, w = mask.shape
    obj = mask > 0.5
    if not 0.005 < obj.mean() < 0.9:
        return mask, 0.0
    lab = ndimage.gaussian_filter(_lab(rgb), (1.0, 1.0, 0))
    d = max(4, min(h, w) // 100)
    ring = np.zeros((h, w), bool)
    ring[:d], ring[-d:], ring[:, :d], ring[:, -d:] = True, True, True, True
    ring &= ~ndimage.binary_dilation(obj, iterations=d)
    if ring.sum() < 200:
        return mask, 0.0
    bg = np.median(lab[ring], axis=0)
    plain = np.abs(lab[ring] - bg).max(axis=1) < 12
    if plain.mean() < 0.6:                       # a real scene: only the background remover can tell what belongs to what
        return mask, 0.0
    tint = np.hypot(lab[..., 1] - bg[1], lab[..., 2] - bg[2])
    scale = np.clip(lab[..., 0] / max(bg[0], 1.0), 0.0, 1.0)      # a shadow is less light on the same colour, so its tint shrinks along with it
    shade = np.hypot(lab[..., 1] - bg[1] * scale, lab[..., 2] - bg[2] * scale)
    clear = np.minimum(tint, shade)
    least = float(np.clip(2.5 * np.percentile(clear[ring], 80), 4.5, 9))        # a grey-brown branch on pale green differs by 8 to 10, the background itself by less than 2
    other = (clear > least) | (lab[..., 0] > bg[0] + 22)
    s = max(1, min(h, w) // 500)
    other = ndimage.binary_opening(other, iterations=s) & ~obj
    parts, n = ndimage.label(ndimage.binary_dilation(other, iterations=s))
    if not n:
        return mask, 0.0
    near = ndimage.binary_dilation(obj, iterations=s * 4)
    size = ndimage.sum(other, parts, range(1, n + 1))
    touch = ndimage.sum(other & near, parts, range(1, n + 1))
    good = [i + 1 for i in range(n) if size[i] > 0.02 * obj.sum() and touch[i] > 0]
    if good:            # a fox's orange glow on the floor became a puddle under it: a thing has a sharp edge (10 to 21 here), a glow a soft one (under 1)
        slope = ndimage.maximum_filter(np.sqrt(sum(ndimage.sobel(lab[..., c], a) ** 2 for c in range(3) for a in (0, 1))) / 8, 4 * s + 1)
        far = ~ndimage.binary_dilation(obj, iterations=4 * s)

        def sharp(i):
            p = (parts == i) & other
            if (p & far).sum() < 0.005 * obj.sum():       # only a thin rim round the object: the smeared colours of a JPEG photo
                return False
            rim = ndimage.binary_dilation(p) & ~p & far
            return not rim.any() or np.median(slope[rim]) > 3
        strong = ndimage.mean((clear > 9) | (lab[..., 0] > bg[0] + 22), parts, range(1, n + 1))
        away, grey = ndimage.distance_transform_edt(~obj) / np.sqrt(obj.sum()), np.hypot(lab[..., 1], lab[..., 2])

        def floor(i):       # a white patch of ground painted round a car became a plate under it. It has no colour and only hugs the thing (0.13 of its size; a branch or stand reaches 0.44 and more)
            p = (parts == i) & other
            return np.percentile(away[p], 90) < 0.25 and np.median(grey[p]) < 9
        good = [i for i in good if strong[i - 1] > 0.12 and sharp(i) and not floor(i)]
    if not good:
        return mask, 0.0
    add = np.isin(parts, good) & other
    gaps = ndimage.binary_closing(np.pad(add | obj, s * 8, mode="edge"), iterations=s * 5)[s * 8:-s * 8, s * 8:-s * 8] & ~(add | obj)      # bark has spots with the background's colour: bites and small holes in it
    full = obj | add | (gaps & ((np.minimum(tint, shade) > 4) | (np.abs(lab[..., 0] - bg[0]) > 12)))
    holes, k = ndimage.label(~full)
    if k:
        area = ndimage.sum(~full, holes, range(1, k + 1)); full |= np.isin(holes, [i + 1 for i in range(k) if area[i] < 0.002 * obj.sum()])
    full = ndimage.binary_opening(full, iterations=s) | obj
    if full.mean() > 0.9:
        return mask, 0.0
    soft = np.clip(ndimage.gaussian_filter(full.astype(np.float32), 0.7), 0, 1)
    return np.maximum(mask, soft), float((full & ~obj).sum() / obj.sum())


class KryoOutline:
    CATEGORY, FUNCTION, RETURN_TYPES = "KryoSuite", "run", ("MASK",)

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"image": ("IMAGE",), "mask": ("MASK",)}}

    def run(self, image, mask):
        import logging
        import torch
        out = []
        for i in range(mask.shape[0]):
            m = mask[i].cpu().float().numpy()
            try:
                m2, more = keep_on(image[min(i, image.shape[0] - 1), ..., :3].cpu().float().numpy(), m)
                logging.info("KRYO outline: %.0f%% added", more * 100)
            except Exception as e:                # never lose a job over this
                logging.warning("KRYO outline skipped: %s", e)
                m2 = m
            out.append(torch.from_numpy(np.asarray(m2, np.float32)))
        return (torch.stack(out),)


NODE_CLASS_MAPPINGS = {"KryoOutline": KryoOutline}
