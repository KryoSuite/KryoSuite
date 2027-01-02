# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# studio.py - the picture choices, for the app and the picture maker. Only what is on this PC is offered.
import json, os

DEFAULTS = {"picture_engine": "zimage", "auto_painter": False, "game_safe": False, "picture_reader": "stock", "picture_helper": "off", "picture_speed": "best",
            "video_engine": "ltx25", "video_model": "official", "video_reader": "stock", "video_helper": "off", "video_seconds": 5, "lipsync_model": "infinitetalk"}
PAINTERS = {"zimage": "Z-Image Turbo"}
SIZES = {"square": (1024, 1024), "portrait": (832, 1216), "landscape": (1216, 832), "tall": (768, 1344), "wide": (1344, 768)}


def _file():
    import places
    return os.path.join(places.get("data"), "makers", "pictures", "choices.json")          # one place, whichever picture feature is here


def settings():
    s = dict(DEFAULTS)
    try:
        with open(_file(), encoding="utf-8") as f:
            s.update(json.load(f))
    except (OSError, ValueError, KeyError, TypeError, ImportError):
        pass
    if s["picture_engine"] not in PAINTERS:
        s["picture_engine"] = "zimage"
    return s


def save_settings(new):
    s = settings()
    s.update({k: v for k, v in new.items() if k in DEFAULTS})
    p = _file()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".new", "w", encoding="utf-8") as f:
        json.dump(s, f, indent=1)
    os.replace(p + ".new", p)
    return settings()


def choose_painter(prompt=""):
    return settings()["picture_engine"]


def n(kind, **i):
    return {"class_type": kind, "inputs": i}


def job(prompt, w, h, seed, painter, reader, vae, steps=8, style=None):
    """Z-Image Turbo as its makers' ComfyUI example does it: 8 steps, CFG 1. The words go in as they are."""
    look = {"11": n("LoraLoaderModelOnly", model=["1", 0], lora_name=style[0], strength_model=style[1])} if style else {}        # (file, strength)
    return {**look, "1": n("UNETLoader", unet_name=painter, weight_dtype="default"), "2": n("CLIPLoader", clip_name=reader, type="lumina2", device="default"), "3": n("VAELoader", vae_name=vae),
            "4": n("ModelSamplingAuraFlow", model=["11" if style else "1", 0], shift=3), "5": n("CLIPTextEncode", text=prompt, clip=["2", 0]), "6": n("ConditioningZeroOut", conditioning=["5", 0]),
            "7": n("EmptySD3LatentImage", width=w, height=h, batch_size=1),
            "8": n("KSampler", seed=seed, steps=steps, cfg=1.0, sampler_name="res_multistep", scheduler="simple", denoise=1.0, model=["4", 0], positive=["5", 0], negative=["6", 0], latent_image=["7", 0]),
            "9": n("VAEDecode", samples=["8", 0], vae=["3", 0]), "10": n("PreviewImage", images=["9", 0])}


def edit_job(words, picture, seed, painter, reader, vae, size=0, steps=25):
    """Qwen-Image 2.1 changes a picture as in the makers' ComfyUI example: 25 steps, CFG 1, no prompt helper. size 0 = the picture keeps its own size."""
    return {"1": n("UNETLoader", unet_name=painter, weight_dtype="default"), "2": n("CLIPLoader", clip_name=reader, type="qwen_image", device="default"), "3": n("VAELoader", vae_name=vae),
            "4": n("LoadImage", image=picture), "5": n("TextEncodeQwenImage21", clip=["2", 0], vae=["3", 0], prompt=words, negative_prompt="", resolution=size, **{"images.image_1": ["4", 0]}),
            "6": n("QwenImage21Cache", model=["1", 0], device="auto", dtype="default"),
            "7": n("KSampler", seed=seed, steps=steps, cfg=1.0, sampler_name="euler", scheduler="simple", denoise=1.0, model=["6", 0], positive=["5", 0], negative=["5", 1], latent_image=["5", 2]),
            "8": n("VAEDecode", samples=["7", 0], vae=["3", 0]), "9": n("PreviewImage", images=["8", 0])}


def face_job(words, picture, seed, painter, reader, vae, quick=None, steps=40):
    """Qwen Image Edit 2511 as in the makers' ComfyUI example: 40 steps, CFG 4; with the quick add-on 4 steps, CFG 1. It keeps who is in the picture."""
    look = {"13": n("LoraLoaderModelOnly", model=["7", 0], lora_name=quick, strength_model=1.0)} if quick else {}
    return {**look, "1": n("UNETLoader", unet_name=painter, weight_dtype="default"), "2": n("CLIPLoader", clip_name=reader, type="qwen_image", device="default"), "3": n("VAELoader", vae_name=vae),
            "4": n("LoadImage", image=picture), "5": n("FluxKontextImageScale", image=["4", 0]), "6": n("ModelSamplingAuraFlow", model=["1", 0], shift=3.1), "7": n("CFGNorm", model=["6", 0], strength=1.0, pre_cfg=False),
            "8": n("TextEncodeQwenImageEditPlus", clip=["2", 0], vae=["3", 0], image1=["5", 0], prompt=words), "9": n("TextEncodeQwenImageEditPlus", clip=["2", 0], vae=["3", 0], image1=["5", 0], prompt=""),
            "10": n("FluxKontextMultiReferenceLatentMethod", conditioning=["8", 0], reference_latents_method="index_timestep_zero"), "11": n("FluxKontextMultiReferenceLatentMethod", conditioning=["9", 0], reference_latents_method="index_timestep_zero"),
            "12": n("VAEEncode", pixels=["5", 0], vae=["3", 0]),
            "14": n("KSampler", seed=seed, steps=4 if quick else steps, cfg=1.0 if quick else 4.0, sampler_name="euler", scheduler="simple", denoise=1.0, model=["13" if quick else "7", 0], positive=["10", 0], negative=["11", 0], latent_image=["12", 0]),
            "15": n("VAEDecode", samples=["14", 0], vae=["3", 0]), "16": n("PreviewImage", images=["15", 0])}


def bigger_job(picture, seed, sharpener, vae, times):
    """SeedVR2 in one step, as in ComfyUI's example. A see-through background stays."""
    return {"1": n("LoadImage", image=picture), "2": n("JoinImageWithAlpha", image=["1", 0], alpha=["1", 1]),
            "3": n("ResizeImageMaskNode", input=["2", 0], resize_type="scale by multiplier", scale_method="lanczos", **{"resize_type.multiplier": times}), "4": n("SeedVR2Preprocess", resized_images=["3", 0]),
            "5": n("VAELoader", vae_name=vae), "6": n("UNETLoader", unet_name=sharpener, weight_dtype="default"), "7": n("VAEEncode", pixels=["4", 0], vae=["5", 0]), "8": n("SeedVR2Conditioning", model=["6", 0], vae_conditioning=["7", 0]),
            "9": n("KSampler", seed=seed, steps=1, cfg=1.0, sampler_name="euler", scheduler="simple", denoise=1.0, model=["6", 0], positive=["8", 0], negative=["8", 1], latent_image=["7", 0]),
            "10": n("VAEDecode", samples=["9", 0], vae=["5", 0]), "11": n("SeedVR2PostProcessing", images=["10", 0], original_resized_images=["3", 0], color_correction_method="none"), "12": n("PreviewImage", images=["11", 0])}


def cutout_job(picture, finder):
    """BiRefNet finds what is in front; the rest becomes see-through."""
    return {"1": n("LoadImage", image=picture), "2": n("LoadBackgroundRemovalModel", bg_removal_name=finder), "3": n("RemoveBackground", bg_removal_model=["2", 0], image=["1", 0]),
            "4": n("InvertMask", mask=["3", 0]), "5": n("JoinImageWithAlpha", image=["1", 0], alpha=["4", 0]), "6": n("PreviewImage", images=["5", 0])}
