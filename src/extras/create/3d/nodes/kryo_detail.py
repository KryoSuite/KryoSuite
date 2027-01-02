# SPDX-License-Identifier: GPL-3.0-or-later
# kryo_detail.py - loaded only by the 3D maker's own ComfyUI.
# The official TRELLIS.2 lowers the detail step by step until the shape has fewer than 49,152 surface points. ComfyUI's node leaves that out, so a castle
# got far more points than a car and one step took 109 s instead of a few. This is the official rule: 1536, 1408, 1280, 1152, never below 1024.
import logging
from comfy_extras.nodes_trellis2 import Trellis2UpsampleStage

LIMIT = 49152


class KryoShapeStage:
    CATEGORY, FUNCTION = "KryoSuite", "run"
    RETURN_TYPES, RETURN_NAMES = ("CONDITIONING", "CONDITIONING", "LATENT"), ("positive", "negative", "latent")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"positive": ("CONDITIONING",), "negative": ("CONDITIONING",), "shape_latent": ("LATENT",), "vae": ("VAE",),
                             "target_resolution": ("INT", {"default": 1536, "min": 1024, "max": 2048, "step": 128}), "limit": ("INT", {"default": LIMIT, "min": 4096, "max": 1 << 20})}}

    def run(self, positive, negative, shape_latent, vae, target_resolution, limit=LIMIT):
        res = target_resolution
        while True:
            out = Trellis2UpsampleStage.execute(positive, negative, shape_latent, vae, res)
            out = tuple(getattr(out, "result", None) or out.args)
            n = int(out[2]["samples"].shape[2])
            logging.info("KRYO detail %d: %d surface points (limit %d)", res, n, limit)
            if n < limit or res <= 1024:
                return out
            res -= 128


NODE_CLASS_MAPPINGS = {"KryoShapeStage": KryoShapeStage}
