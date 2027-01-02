# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# jobs.py - the steps ComfyUI does for a video. Wan 2.2 5B exactly as its makers' ComfyUI example does it: 20 steps, CFG 5, 24 pictures a second. The words go in as they are.
FPS, PART = 24, 121         # Wan 2.2 5B was made for clips of 121 pictures (5 seconds). Longer ones go on from the last picture
SIZES = {"full": {"wide": (1280, 704), "tall": (704, 1280), "square": (960, 960)}, "small": {"wide": (960, 544), "tall": (544, 960), "square": (736, 736)}}
# the makers' own list of what a good picture isn't (blur, grey, extra fingers, standing still); it is about quality, not about topics
NOT = "色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走"


def n(kind, **i):
    return {"class_type": kind, "inputs": i}


def save(images, fps):
    return {"film": n("CreateVideo", images=images, fps=float(fps)),
            "out": n("SaveVideo", video=["film", 0], filename_prefix="v", **{"format": "mp4", "format.codec": "h264", "format.codec.encoding": "re-encode", "format.codec.encoding.crf": 16.0})}


def parts(seconds, carry=1):
    """How many pictures each part has: [121, 121, 49]. A later part begins with the last pictures of the one before (carry: 1, 5 or 9), which are not shown twice.
    With more than one, the movement goes on too, and the parts are cut evenly: a very short last one would be poor."""
    if carry > 1 and seconds * FPS > PART - 1:
        rest = (seconds * FPS - (PART - 1)) // 4
        many = -(-rest * 4 // (PART - carry))
        return [PART] + [(rest // many + (k < rest % many)) * 4 + carry for k in range(many)]
    left, out = seconds * FPS, []
    while left > 0:
        k = min(left, PART - 1)
        out.append(k + 1)
        left -= k
    return out


def make(words, size, length, seed, model, reader, vae, start=None, later=0, steps=20, light=False, keep=1):
    """One part. start = names of the pictures it begins with; later = so many of them are from the part before and not shown again; keep = so many of its last pictures are handed on; light = the model in a smaller number format, for cards with little memory."""
    w, h = size
    j = {"model": n("UNETLoader", unet_name=model, weight_dtype="fp8_e4m3fn" if light else "default"), "reader": n("CLIPLoader", clip_name=reader, type="wan", device="default"), "vae": n("VAELoader", vae_name=vae),
         "shift": n("ModelSamplingSD3", model=["model", 0], shift=8.0), "words": n("CLIPTextEncode", text=words, clip=["reader", 0]), "not": n("CLIPTextEncode", text=NOT, clip=["reader", 0]),
         "empty": n("Wan22ImageToVideoLatent", vae=["vae", 0], width=w, height=h, length=length, batch_size=1),
         "paint": n("KSampler", seed=seed, steps=steps, cfg=5.0, sampler_name="uni_pc", scheduler="simple", denoise=1.0, model=["shift", 0], positive=["words", 0], negative=["not", 0], latent_image=["empty", 0]),
         "see": n("VAEDecode", samples=["paint", 0], vae=["vae", 0]),
         "last": n("ImageFromBatch", image=["see", 0], batch_index=length - keep, length=keep), "keep": n("PreviewImage", images=["last", 0])}
    if start:
        at = None
        for k, f in enumerate([start] if isinstance(start, str) else start):
            j["start%d" % k] = n("LoadImage", image=f)
            if at:
                j["both%d" % k] = n("ImageBatch", image1=at, image2=["start%d" % k, 0])
            at = ["both%d" % k if at else "start0", 0]
        j["empty"]["inputs"]["start_image"] = at
    if later:
        see = ["see", 0]
        if later > 1:            # the same picture before and after going through the model: what its colours lost is given back to the whole part
            j["colour"] = n("ColorTransfer", image_target=see, image_ref=["start0", 0], method="reinhard_lab", strength=1.0, **{"source_stats": "target_frame", "source_stats.target_index": 0})
            j["last"]["inputs"]["image"] = see = ["colour", 0]
        j["rest"] = n("ImageFromBatch", image=see, batch_index=later, length=length - later)
    return {**j, **save(["rest" if later else "see", 0], FPS)}


TALK_FPS, TALK_PART, TALK_CARRY = 25, 81, 9          # InfiniteTalk was made for 81 pictures; a later part goes on from the last 9


def talk_parts(seconds):
    """How many new pictures each part brings: [81, 72, 30]. The sound decides how long the video is."""
    left, out = max(TALK_FPS, -(-round(seconds * TALK_FPS * 1000) // 1000)), []
    while left > (3 if out else 0):          # nobody misses a tenth of a second, and it would cost a whole part
        out.append(min(left, TALK_PART - (TALK_CARRY if out else 0)))
        left -= out[-1]
    return out


def talk_size(w, h, area=480 * 640):
    """The picture's own shape, in steps of 16."""
    r = min(2.0, max(0.5, w / h))
    return round((area * r) ** 0.5 / 16) * 16, round((area / r) ** 0.5 / 16) * 16


def talk(words, picture, sound, size, new, seed, names, before=(), more=False):
    """One part of a picture that talks or sings (InfiniteTalk on Wan 2.1, 6 quick steps). sound = the sound of just this part, beginning with the pictures in before; new = how many pictures of it are kept."""
    w, h = size
    j = {"model": n("UNETLoader", unet_name=names["talk_model"], weight_dtype="default"), "quick": n("LoraLoaderModelOnly", model=["model", 0], lora_name=names["talk_quick"], strength_model=1.0),
         "patch": n("ModelPatchLoader", name=names["talk"]), "reader": n("CLIPLoader", clip_name=names["talk_reader"], type="wan", device="default"), "vae": n("VAELoader", vae_name=names["talk_vae"]),
         "words": n("CLIPTextEncode", text=words, clip=["reader", 0]), "not": n("ConditioningZeroOut", conditioning=["words", 0]), "ear": n("AudioEncoderLoader", audio_encoder_name=names["talk_ear"]),
         "sound": n("LoadAudio", audio=sound), "heard": n("AudioEncoderEncode", audio_encoder=["ear", 0], audio=["sound", 0]), "picture": n("LoadImage", image=picture),
         "aim": n("WanInfiniteTalkToVideo", mode="single_speaker", width=w, height=h, length=TALK_PART, motion_frame_count=TALK_CARRY, audio_scale=1.0, model=["quick", 0], model_patch=["patch", 0], positive=["words", 0], negative=["not", 0],
                  vae=["vae", 0], audio_encoder_output_1=["heard", 0], start_image=["picture", 0]),
         "noise": n("RandomNoise", noise_seed=seed), "guide": n("CFGGuider", cfg=1.0, model=["aim", 0], positive=["aim", 1], negative=["aim", 2]), "way": n("KSamplerSelect", sampler_name="euler"),
         "steps": n("BasicScheduler", scheduler="normal", steps=6, denoise=1.0, model=["aim", 0]), "paint": n("SamplerCustomAdvanced", noise=["noise", 0], guider=["guide", 0], sampler=["way", 0], sigmas=["steps", 0], latent_image=["aim", 3]),
         "see": n("VAEDecode", samples=["paint", 0], vae=["vae", 0])}
    at = None
    for k, f in enumerate(before):
        j["was%d" % k] = n("LoadImage", image=f)
        if at:
            j["both%d" % k] = n("ImageBatch", image1=at, image2=["was%d" % k, 0])
        at = ["both%d" % k if at else "was0", 0]
    if at:
        j["aim"]["inputs"]["previous_frames"] = at
    first = len(before)
    j["kept"] = n("ImageFromBatch", image=["see", 0], batch_index=first, length=new)
    if more:
        j["last"] = n("ImageFromBatch", image=["see", 0], batch_index=first + new - TALK_CARRY, length=TALK_CARRY)
        j["keep"] = n("PreviewImage", images=["last", 0])
    return {**j, **save(["kept", 0], TALK_FPS)}


def smooth(film, fps, model, frames, more):
    """Twice the pictures (FILM). more = another part follows; its first picture is this one's last, so it is left out here."""
    return {"load": n("LoadVideo", file=film), "in": n("GetVideoComponents", video=["load", 0]), "model": n("FrameInterpolationModelLoader", model_name=model),
            "double": n("FrameInterpolate", interp_model=["model", 0], images=["in", 0], multiplier=2),
            "cut": n("ImageFromBatch", image=["double", 0], batch_index=0, length=2 * (frames - 1) + (0 if more else 1)), **save(["cut", 0], fps * 2)}



def quick(film, fps, model):
    """Twice as wide and high in one fast go (a small Real-ESRGAN): sharper edges, no new detail."""
    return {"load": n("LoadVideo", file=film), "in": n("GetVideoComponents", video=["load", 0]), "model": n("UpscaleModelLoader", model_name=model), "four": n("ImageUpscaleWithModel", upscale_model=["model", 0], image=["in", 0]),
            "twice": n("ResizeImageMaskNode", input=["four", 0], scale_method="area", **{"resize_type": "scale by multiplier", "resize_type.multiplier": 0.5}), **save(["twice", 0], fps)}


def bigger(film, fps, model, vae, seed):
    """Twice as wide and high, with new fine detail (SeedVR2 7B, one step; the 3B one makes skin blotchy), as in its ComfyUI example. The card's free memory decides how much goes in at once."""
    return {"load": n("LoadVideo", file=film), "in": n("GetVideoComponents", video=["load", 0]), "model": n("UNETLoader", unet_name=model, weight_dtype="default"), "vae": n("VAELoader", vae_name=vae),
            "twice": n("ResizeImageMaskNode", input=["in", 0], scale_method="lanczos", **{"resize_type": "scale by multiplier", "resize_type.multiplier": 2.0}),
            "ready": n("SeedVR2Preprocess", resized_images=["twice", 0]), "code": n("VAEEncode", pixels=["ready", 0], vae=["vae", 0]),
            "split": n("SeedVR2TemporalChunk", latent=["code", 0], temporal_overlap=0, chunking_mode="auto"), "aim": n("SeedVR2Conditioning", model=["model", 0], vae_conditioning=["split", 0]),
            "paint": n("KSampler", seed=seed, steps=1, cfg=1.0, sampler_name="euler", scheduler="simple", denoise=1.0, model=["model", 0], positive=["aim", 0], negative=["aim", 1], latent_image=["split", 0]),
            "join": n("SeedVR2TemporalMerge", latents=["paint", 0], temporal_overlap=["split", 1]), "see": n("VAEDecode", samples=["join", 0], vae=["vae", 0]),
            "end": n("SeedVR2PostProcessing", images=["see", 0], original_resized_images=["twice", 0], color_correction_method="lab"), **save(["end", 0], fps)}
