# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# lab.py - measures songs (tempo, bars, key, sections) and mixes two songs into one. Starts the real work (lab_worker.py) with the makers' own Python and passes its answer on.
#   lab.py read <song> [<out.json>]          on the processor
#   lab.py mix <beat song> <vocal song> <folder> [--vocals A|B|auto] [--shift N]
#   lab.py --once <file.wav>                 makes two tiny songs, measures and mixes them (the test after adding)
# The last line is one JSON object. Ends with 0 = fine.
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import box  # noqa: E402

CFG = box.config("songreader")
NEED = int(CFG.get("need_mb") or 3000)


def main(args):
    if not CFG:
        print('{"error": "The song reader isn\'t here."}')
        return 1
    left, code, last = [None] if args[:1] == ["read"] else box.pick(CFG, NEED), 1, b""
    left += [None] if left[-1] else []           # no room on any card: then slower, on the processor
    while left:
        card = left.pop(0)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
        env.update(CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=card["id"] if card else "-1")
        cmd = [box.python(CFG), "-X", "utf8", "-X", "pycache_prefix=" + box.work(CFG, "pycache"), box.START, CFG["file"], os.path.join(HERE, "lab_worker.py"), "--with", str(os.getpid())] + args
        p = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=box.NOWIN | int(CFG.get("priority", 0)))
        rows, code = [x for x in p.stdout.splitlines() if x.strip()], p.returncode
        last = rows[-1].strip() if rows else b""
        if code != 3:
            break
    sys.stdout.buffer.write(last + b"\n")
    if code:
        try:
            said = json.loads(last)["error"]
        except (ValueError, KeyError, TypeError):
            said = "The song reader stopped in the middle. Try again."
        sys.stderr.write(said)                       # the app shows this one
    return code


if __name__ == "__main__":
    if "--once" in sys.argv and CFG:
        with box.turn():
            sys.exit(main(sys.argv[1:]))
    sys.exit(main(sys.argv[1:]))
