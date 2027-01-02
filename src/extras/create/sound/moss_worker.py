# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""The sound maker itself; started by run_moss.py. Works on the card it is shown, or on the processor.
The words reach the model character for character: its text cleaner (repairing, joining spaces, cutting ends) is switched off. The model takes its length as text, so " duration: 10.0s" follows the words, as its makers do it."""
import argparse, inspect, json, os, re, socket, sys, time, wave

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.update(TOKENIZERS_PARALLELISM="false", TORCHDYNAMO_DISABLE="1", HF_DATASETS_OFFLINE="1")
with open(os.environ["KRYO_MAKER"], encoding="utf-8-sig") as _f:
    CFG = json.load(_f)
MODEL, CODE, DECODER = (os.path.normpath(CFG[k]) for k in ("sound_model", "sound_code", "sound_decoder"))      # three folders: weights, the makers' own code, the converted decoder
RATE, LONGEST = 48000, 30
DAC = dict(encoder_dim=128, encoder_rates=[2, 3, 4, 5, 8], latent_dim=128, decoder_dim=2048, decoder_rates=[8, 5, 4, 3, 2], n_codebooks=9, codebook_size=1024, codebook_dim=8,
           quantizer_dropout=False, sample_rate=RATE, continuous=True)      # as written in the makers' own file


def stay_here():
    """Any connection or name lookup that would leave this PC raises."""
    def local(h):
        h = h.decode("ascii", "replace") if isinstance(h, bytes) else h
        return h in (None, "", "localhost", "::1") or str(h).startswith("127.")
    connect, find = socket.socket.connect, socket.getaddrinfo

    def connect2(self, a):
        if isinstance(a, tuple) and not local(a[0]):
            raise OSError("no way out")
        return connect(self, a)

    def find2(host, *a, **k):
        if not local(host):
            raise OSError("no way out")
        return find(host, *a, **k)
    socket.socket.connect, socket.getaddrinfo = connect2, find2


def load_decoder(cls, *_a, **_k):
    from safetensors.torch import load_file
    p = next(os.path.join(DECODER, f) for f in sorted(os.listdir(DECODER)) if f.endswith(".safetensors"))
    known = inspect.signature(cls).parameters
    m = cls(**{k: v for k, v in DAC.items() if k in known})
    m.load_state_dict(load_file(p), strict=True)
    return m.eval().requires_grad_(False)


def load(device):
    import torch
    sys.path[:0] = [os.path.join(HERE, "standins"), CODE]
    real = torch.load
    torch.load = lambda *a, **k: real(*a, **dict(k, weights_only=True))
    from moss_soundeffect_v2.diffsynth.pipelines import wan_audio
    wan_audio.DAC.load = classmethod(load_decoder)
    exists = os.path.exists
    wan_audio.os.path.exists = lambda p: True if str(p).endswith("vae_128d_48k.pth") else exists(p)      # the decoder comes from its own folder, see load_decoder
    try:
        e = wan_audio.WanAudioPipeline.from_pretrained(MODEL, device="cpu", torch_dtype=torch.bfloat16)
    finally:
        wan_audio.os.path.exists = exists
    e.vram_management_enabled = True      # the three parts take turns on the card
    e.device = device
    if device == "cpu":
        plain = e.vae.decode

        def decode(x):
            with torch.autocast("cpu", enabled=False):
                return plain(x.float())
        e.vae.decode = decode
    t = e.prompter.tokenizer
    t.clean = None
    for n in ("refiners", "extenders"):
        getattr(e.prompter, n, []).clear()
    return e


def make(e, words, seconds, steps, cfg, seed, full=LONGEST):
    import torch
    seconds = round(float(seconds), 1)
    if not 0 < seconds <= full:
        raise SystemExit("The length has to be between 0.1 and %d seconds." % full)
    text, t = "%s duration: %.1fs" % (words, seconds), e.prompter.tokenizer
    n = len(t.tokenizer(text, add_special_tokens=True).input_ids)
    if n > t.seq_len:
        raise SystemExit("Your words are too long for the sound maker: it reads about %d words. Nothing was cut or made." % (t.seq_len * 3 // 4))
    kind = torch.device(e.device).type
    with torch.no_grad(), torch.autocast(kind, dtype=torch.bfloat16):
        a = e(prompt=text, negative_prompt="", seed=int(seed), cfg_scale=float(cfg), sigma_shift=5.0, num_inference_steps=int(steps), num_samples=RATE * full, num_channels=1)
    return a[0, :, :int(RATE * seconds)]


def save(path, audio):
    """24-bit WAV. Very quiet sounds, which this model often makes, are brought to a normal level (at most 50 times; silence stays silent)."""
    import numpy as np
    x = audio.detach().float().cpu().numpy()
    if not np.isfinite(x).all():
        raise RuntimeError("the model returned no usable sound")
    peak = float(np.abs(x).max())
    if 0.001 < peak < 0.25:
        x = x * min(0.7 / peak, 50.0)
    i = (np.clip(x, -1, 1).T * 8388607).round().astype("<i4")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(i.shape[1])
        w.setsampwidth(3)
        w.setframerate(RATE)
        w.writeframes(np.frombuffer(i.tobytes(), np.uint8).reshape(-1, 4)[:, :3].tobytes())
    return peak


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--prompt")
    g.add_argument("--prompt-file")
    ap.add_argument("--out", required=True)
    for k, t, d in (("seconds", float, 10.0), ("steps", int, 100), ("cfg", float, 4.0), ("seed", int, 0)):
        ap.add_argument("--" + k, type=t, default=d)
    a = ap.parse_args()
    words = a.prompt
    if a.prompt_file:
        with open(a.prompt_file, "rb") as f:
            words = f.read().decode("utf-8")
    stay_here()
    t0 = time.time()
    import torch
    card = torch.cuda.is_available()
    e = load("cuda:0" if card else "cpu")
    t1 = time.time()
    x = make(e, words, a.seconds, a.steps, a.cfg, a.seed)
    peak = save(a.out, x)
    return {"wav": os.path.abspath(a.out), "seconds": round(x.shape[-1] / RATE, 2), "seed": a.seed, "peak": round(peak, 3), "load_s": round(t1 - t0, 1), "generate_s": round(time.time() - t1, 1),
            "most_mb": int(torch.cuda.max_memory_reserved() / 2 ** 20) if card else 0}


if __name__ == "__main__":
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)               # what the model's code prints goes to the log, only the answer comes back
    try:
        r, code = dict({"ok": True}, **main()), 0
    except SystemExit as e:
        if not isinstance(e.code, str):
            raise
        r, code = {"ok": False, "error": e.code}, 2
    except Exception as e:
        oom = type(e).__name__ == "OutOfMemoryError" or "not enough memory" in str(e)
        if not oom:
            import traceback
            print("".join(traceback.format_tb(e.__traceback__)), type(e).__name__, file=sys.stderr)      # where, never the words
        r, code = {"ok": False, "error": "Not enough free memory for this sound." if oom else re.sub(r"\s+", " ", "%s: %s" % (type(e).__name__, e))[:300]}, 3 if oom else 1
    print(json.dumps(r, ensure_ascii=False), file=out, flush=True)
    sys.exit(code)
