# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# run_moss.py - sounds from words with MOSS-SoundEffect v2 (48 kHz, up to 30 seconds). Starts the real work (moss_worker.py) with the makers' own Python and passes its answer on.
#   run_moss.py --prompt-file words.txt --out rain.wav --seconds 10 [--steps 100 --cfg 4 --seed 0 --card <part of a card's name>]
#   run_moss.py --once <file.wav>  makes one whole sound, which must not be silent, and ends (the test after adding)
# The last line is one JSON object. Ends with 0 = fine, 2 = something about the input, 3 = not enough memory on the card.
import json, os, pathlib, subprocess, sys, wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import box  # noqa: E402

CFG = box.config("sound")
MODEL = pathlib.Path(CFG.get("sound_model") or CFG.get("box") or os.path.join(HERE, "not here"))      # the app looks here
NEED = 10000                                                                        # MB free for the usual way


def silent(path):
    """Nothing to hear in this file: less than a hundredth of full loudness everywhere."""
    with wave.open(path) as w:
        n, b = w.getsampwidth(), w.readframes(w.getnframes())
    top = b[n - 1::n]                          # the highest byte of each value is enough
    low = b[n - 2::n]
    return not any(abs(int.from_bytes(bytes((l, t)), "little", signed=True)) > 327 for l, t in zip(low, top))


def main(args):
    if not CFG:
        print(json.dumps({"ok": False, "error": "The sound maker isn't here."}))
        return 2
    if CFG.get("box"):                       # AMD and Intel cards: moss_box.py finds the card itself
        if "--card" in args:
            del args[args.index("--card"):args.index("--card") + 2]
        if "--once" in args:
            args = ["--try", args[args.index("--once") + 1]]
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
        return subprocess.run([os.path.normpath(CFG["python"]), "-X", "utf8", "-X", "pycache_prefix=" + box.work(CFG, "pycache"), box.START, CFG["file"], os.path.join(HERE, "moss_box.py"), "--with", str(os.getpid())] + args,
                              env=env, stdin=subprocess.DEVNULL, creationflags=box.NOWIN | int(CFG.get("priority", 0))).returncode
    prefer, once = None, None
    if "--card" in args:
        i = args.index("--card")
        prefer = args[i + 1]
        del args[i:i + 2]
    if "--once" in args:
        once = args[args.index("--once") + 1]          # a whole sound with the normal number of steps: with 4 steps only silence came out
        args = ["--prompt", "heavy rain on a tin roof, distant thunder", "--out", once, "--seconds", "10", "--steps", "100", "--cfg", "4", "--seed", "7"]
    left, code = box.pick(CFG, NEED, prefer), 1
    while left:
        card = left.pop(0)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
        env.update(CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=card["id"] if card else "-1")
        cmd = [box.python(CFG), "-X", "utf8", "-X", "pycache_prefix=" + box.work(CFG, "pycache"), box.START, CFG["file"], os.path.join(HERE, "moss_worker.py"), "--with", str(os.getpid())] + args
        p = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, creationflags=box.NOWIN | int(CFG.get("priority", 0)))
        last = b""
        for line in p.stdout:
            last = line if line.strip() else last
        code = p.wait()
        if code != 3 or not left:
            break
    if once and not code and silent(once):
        last, code = b'{"ok": false, "error": "Only silence came out."}', 1
    sys.stdout.buffer.write(last.strip() + b"\n")
    return code


if __name__ == "__main__":
    if "--once" in sys.argv and CFG:
        with box.turn():
            sys.exit(main(sys.argv[1:]))
    sys.exit(main(sys.argv[1:]))
