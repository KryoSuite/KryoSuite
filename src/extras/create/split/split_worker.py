# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""The song splitter itself; started by split_song.py. Works on the card it is shown, or on the processor. Piece after piece with soft edges, so a long song needs no more memory on the card than a short one.
Every track comes out as long as the song, at its own rate, as 32-bit sound."""
import argparse, importlib, json, os, sys, time, types

with open(os.environ["KRYO_MAKER"], encoding="utf-8-sig") as _f:
    CFG = json.load(_f)
MODEL = os.path.normpath(CFG["split_model"])          # the maker's folder: model.safetensors, config.json and his two small programs
NAMES = ("bass", "drums", "other", "vocals")          # the order in which the model gives them


def read(path):
    """Any sound or video file -> (2 x samples, rate). One channel becomes two."""
    import av
    try:
        return _read(path)
    except (av.error.InvalidDataError, av.error.EOFError):
        raise ValueError("This file can't be read as sound.") from None


def _read(path):
    import av, numpy as np
    with av.open(path) as f:
        if not f.streams.audio:
            raise ValueError("There is no sound in this file.")
        s = f.streams.audio[0]
        rate = s.rate
        turn, rows = av.AudioResampler(format="fltp", layout="stereo", rate=rate), []
        good = False
        for packet in f.demux(s):
            try:
                frames = packet.decode()
            except av.error.InvalidDataError:       # a damaged spot: silence of the same length, the rest of the song is still good
                rows.append(np.zeros((2, int((packet.duration or 0) * packet.time_base * rate)), "float32"))
                continue
            good = good or bool(frames)
            for frame in frames:
                rows += [x.to_ndarray() for x in turn.resample(frame)]
        rows += [x.to_ndarray() for x in turn.resample(None)]
    if not good:
        raise ValueError("There is no sound in this file.")
    return np.nan_to_num(np.concatenate(rows, 1), nan=0.0, posinf=1.0, neginf=-1.0), rate


def save(path, rate, x):
    """Under its real name only when it is whole."""
    from scipy.io import wavfile
    wavfile.write(path + ".new", rate, x)
    os.replace(path + ".new", path)


def load(device):
    """The maker's own two programs, read from the folder they were checked in; the weights only as safetensors."""
    import torch
    from safetensors.torch import load_file
    pack = types.ModuleType("kryo_split")
    pack.__path__ = [MODEL]
    sys.modules["kryo_split"] = pack
    m = importlib.import_module("kryo_split.modeling_bs_roformer")
    with open(os.path.join(MODEL, "config.json"), encoding="utf-8") as f:
        c = json.load(f)
    net = m.BSRoformerForMaskedEstimation(m.BSRoformerConfig(**{k: v for k, v in c.items() if k not in ("architectures", "auto_map", "transformers_version", "dtype", "torch_dtype", "model_type")}))
    have = load_file(os.path.join(MODEL, "model.safetensors"))
    r = net.load_state_dict(have, strict=False)
    fixed = [k for k in r.missing_keys if not k.endswith("inv_freq")]       # worked out by the program, not learned
    if fixed or r.unexpected_keys:
        raise RuntimeError("The model file doesn't fit its program.")
    kind = torch.bfloat16 if device == "cuda" and next(iter(have.values())).dtype == torch.bfloat16 else torch.float32
    for k, p in net.named_parameters():
        p.data = p.data.to(kind)
    return net.eval().to(device), c


def separate(net, c, x, overlap, say):
    import torch
    size = int(c.get("wave_chunk_size") or 44100 * 6)
    step, n = max(1, int(size * (1 - overlap))), x.shape[-1]
    count = max(0, -(-(n - size) // step)) + 1
    fade = size // 10
    w = torch.ones(size)
    w[:fade], w[-fade:] = torch.linspace(0, 1, fade), torch.linspace(1, 0, fade)
    w.clamp_(min=1e-4)                       # the very first and last moment has only one piece
    full = (count - 1) * step + size
    x = torch.nn.functional.pad(x, (0, full - n))
    out, weight = torch.zeros(len(NAMES), 2, full), torch.zeros(full)
    device = next(net.parameters()).device
    with torch.inference_mode():
        for i in range(count):
            a = i * step
            y = net(x[None, :, a:a + size].to(device))
            y = (y[0] if isinstance(y, (tuple, list)) else y)[0].float().cpu()
            out[..., a:a + size] += y * w
            weight[a:a + size] += w
            say(i + 1, count)
    return (out / weight)[..., :n]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("song", nargs="?")
    a.add_argument("--stems")
    a.add_argument("--out")
    a.add_argument("--overlap", type=float, default=0.5)
    a.add_argument("--once")
    o = a.parse_args()
    import numpy as np, torch, torchaudio
    t0, device = time.time(), "cuda" if torch.cuda.is_available() else "cpu"
    want = o.stems.split(",") if o.stems else ["vocals", "drums", "bass", "other"]
    if any(s not in NAMES for s in want) or not 0 <= o.overlap <= 0.95:
        raise ValueError("That instrument isn't on the list.")
    if o.once:                               # a tone and clicks, three seconds
        t = np.arange(44100 * 3) / 44100
        wav, rate = np.stack([0.2 * np.sin(2 * np.pi * 110 * t) + 0.3 * (t % 0.5 < 0.005)] * 2).astype("float32"), 44100
    else:
        wav, rate = read(o.song)
    net, c = load(device)
    own = int(c.get("wave_sample_rate") or 44100)
    x = torch.from_numpy(wav).float()
    y = torchaudio.functional.resample(x, rate, own) if rate != own else x
    z = separate(net, c, y, o.overlap, lambda i, n: print("PROGRESS %d/%d" % (i, n), flush=True))
    if rate != own:
        z = torchaudio.functional.resample(z, own, rate)
    if not torch.isfinite(z).all():
        raise RuntimeError("The tracks came out broken.")
    z = torch.nn.functional.pad(z, (0, max(0, x.shape[-1] - z.shape[-1])))[..., :x.shape[-1]]
    if o.once:
        save(o.once, rate, z[NAMES.index("bass")].numpy().T)
        return {"ok": True}
    folder = os.path.join(o.out or os.getcwd(), time.strftime("%Y-%m-%d_%H%M%S_stems"))
    os.makedirs(folder, exist_ok=True)
    files = {}
    for s in want:
        files[s] = os.path.join(folder, s + ".wav")
        save(files[s], rate, z[NAMES.index(s)].numpy().T)
    return {"kind": "stems", "files": files, "path": folder, "source": o.song, "overlap": o.overlap, "song_seconds": round(x.shape[-1] / rate, 1), "seconds_taken": round(time.time() - t0, 1),
            "peak_vram_mb": torch.cuda.max_memory_reserved() // 2**20 if device == "cuda" else 0}


if __name__ == "__main__":
    try:
        print(json.dumps(main()), flush=True)
    except Exception as e:
        memory = "OutOfMemory" in type(e).__name__ or isinstance(e, MemoryError)
        print(json.dumps({"error": "There wasn't enough memory for this." if memory else str(e) if isinstance(e, ValueError) else "The song could not be split (%s)." % type(e).__name__}), flush=True)
        print("%s: %s" % (type(e).__name__, str(e)[:300]), file=sys.stderr)
        sys.exit(3 if memory else 1)
