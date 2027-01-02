# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# split_song.py - splits a song into drums, bass, vocals and the rest with Mini-BS-RoFormer. Starts the real work (split_worker.py) with the makers' own Python and passes its answer on.
#   split_song.py song.mp3 [--stems vocals,drums] [--overlap 0.5] [--out folder]
#   split_song.py --once <file.wav>  splits a few made-up seconds and ends (the test after adding)
# Prints "PROGRESS 3/20" while it works; the last line is one JSON object. Ends with 0 = fine, 1 = an error, 3 = not enough memory on the card.
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import box  # noqa: E402

CFG = box.config("split")
STEMS = ("vocals", "drums", "bass", "other")
CKPT = os.path.join(CFG.get("split_model") or os.path.join(HERE, "not here"), "model.safetensors")      # the app looks here
NEED = int(CFG.get("need_mb") or 3000)


def main(args):
    if not CFG:
        print('{"error": "The song splitter isn\'t here."}')
        return 1
    left, code, last = box.pick(CFG, NEED), 1, b""
    left += [None] if left[-1] else []           # no room on any card: then slower, on the processor
    while left:
        card = left.pop(0)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
        env.update(CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=card["id"] if card else "-1")
        cmd = [box.python(CFG), "-X", "utf8", "-X", "pycache_prefix=" + box.work(CFG, "pycache"), box.START, CFG["file"], os.path.join(HERE, "split_worker.py"), "--with", str(os.getpid())] + args
        p = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, creationflags=box.NOWIN | int(CFG.get("priority", 0)))
        for line in p.stdout:
            if line.startswith(b"PROGRESS "):
                sys.stdout.buffer.write(line)
                sys.stdout.flush()
            elif line.strip():
                last = line.strip()
        code = p.wait()
        if code != 3:
            break
    sys.stdout.buffer.write(last + b"\n")
    return code


if __name__ == "__main__":
    if "--once" in sys.argv and CFG:
        with box.turn():
            sys.exit(main(sys.argv[1:]))
    sys.exit(main(sys.argv[1:]))
