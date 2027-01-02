# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Sounds from words on AMD and Intel cards: MOSS-SoundEffect v2 by audio.cpp, see makers\\audiobox.py. Started by run_moss.py, same arguments and same answer as moss_worker.py.
The words are handed over unchanged. The program itself evens out spaces, quotes and wide letters before the model reads them, as the model's makers do it; nothing is refused or filtered.
  --try <file.wav>: the test after adding: a tiny sound, then on a card one in full quality, with card, times and kind of error for the problem report."""
import argparse, json, os, sys, time, types, wave
import common, audiobox, trials

FULL = 30                                                   # the model always works on 30 seconds


def need():
    """MB on the card. Measured by the program's makers on another card: 8.9 GB at most."""
    return int(common.CFG.get("need") or 9500)


def save(path, x, rate):
    """24-bit WAV. Very quiet sounds, which this model often makes, are brought to a normal level (at most 50 times; silence stays silent)."""
    import numpy as np
    peak = float(np.abs(x).max()) if len(x) else 0.0
    if 0.001 < peak < 0.25:
        x = x * min(0.7 / peak, 50.0)
    i = (np.clip(x, -1, 1) * 8388607).round().astype("<i4")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(3)
        w.setframerate(rate)
        w.writeframes(np.frombuffer(i.tobytes(), np.uint8).reshape(-1, 4)[:, :3].tobytes())
    return peak


def choose():
    """The card, or None for the processor."""
    if common.CFG.get("device") == "cpu":
        return None
    c = common.pick(need())
    if not c or c["total"] < need() * 0.8:
        return None
    common.make_room(c, need(), "sound")
    return c


def make(words, seconds, steps, cfg, seed, card, tell=None):
    """-> (sound, rate, the card it was made on or None). Silence: once more the simpler way. A card that fails: the processor."""
    import numpy as np
    seconds = round(float(seconds), 1)
    if not 0 < seconds <= FULL:
        raise ValueError("The length has to be between 0.1 and %d seconds." % FULL)
    folder = os.path.join(common.WORK, "job-sound-%d" % os.getpid())
    audiobox.clean(common.WORK)
    os.makedirs(folder, exist_ok=True)
    try:
        for on in [card, card, None] if card else [None]:
            try:
                x, rate = audiobox.sound(os.path.normpath(common.CFG["models"]["sound"]), words, seconds, seed, steps, cfg, on, folder)
            except audiobox.CardFailed as e:
                if not on:
                    raise
                if tell is not None:
                    tell.append(str(e))
            else:
                if len(x) and float(np.abs(x).max()) > 1e-6 or not on:
                    return x, rate, on
                if not audiobox.plain(on):
                    audiobox.make_plain(on)
                    continue
                if tell is not None:
                    tell.append("silent")
            card = None                                     # this one is done with, see below
            break
        common.log("the processor makes the sound")
        audiobox.seen["did"] = "processor"
        return (*audiobox.sound(os.path.normpath(common.CFG["models"]["sound"]), words, seconds, seed, steps, cfg, None, folder), None)
    finally:
        try:
            os.rmdir(folder)
        except OSError:
            pass


def attempt(out):
    """The test after adding."""
    import numpy as np
    t, card, told = trials.Trial("sound"), choose(), []
    t.card, error, wrong = card, "stopped", ""
    try:
        t0 = time.time()
        x, rate, on = make("a small bell", 2, 4, 4, 7, card, told)
        t.part("first", time.time() - t0)
        if on:
            t0 = time.time()
            x, rate, on = make("a small bell", 10, 100, 4, 7, on, told)
            t.part("full", time.time() - t0)
        save(out, x, rate)
        error, wrong = None, "" if float(np.abs(x).max()) > 1e-4 else "no sound"
        if wrong:
            raise SystemExit("no proper sound")
        return {"wav": out, "seconds": round(len(x) / rate, 2), "on": "card" if on else "processor"}
    except BaseException as e:
        error = error and e
        raise
    finally:
        t.done(error, types.SimpleNamespace(trouble=told[-1] if told else "", kept=False), wrong)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--try", dest="attempt")
    ap.add_argument("--prompt")
    ap.add_argument("--prompt-file")
    ap.add_argument("--out")
    for k, t, d in (("seconds", float, 10.0), ("steps", int, 100), ("cfg", float, 4.0), ("seed", int, 0)):
        ap.add_argument("--" + k, type=t, default=d)
    a = ap.parse_args()
    if a.attempt:
        return attempt(a.attempt)
    words = a.prompt
    if a.prompt_file:
        with open(a.prompt_file, "rb") as f:
            words = f.read().decode("utf-8")
    t0 = time.time()
    x, rate, on = make(words, a.seconds, a.steps, a.cfg, a.seed, choose())
    peak = save(a.out, x, rate)
    return {"wav": os.path.abspath(a.out), "seconds": round(len(x) / rate, 2), "seed": a.seed, "peak": round(peak, 3), "generate_s": round(time.time() - t0, 1), "on": "card" if on else "processor"}


trials.WRONG.update({"no sound": "silent"})
if __name__ == "__main__":
    try:
        r, code = dict({"ok": True}, **main()), 0
    except (SystemExit, ValueError) as e:
        r, code = {"ok": False, "error": str(e)}, 2
    except Exception as e:
        full = isinstance(e, (audiobox.CardFull, MemoryError))
        common.log("sound: %s" % type(e).__name__)
        r, code = {"ok": False, "error": "Not enough free memory for this sound." if full else "The sound could not be made."}, 3 if full else 1
    sys.stdout.buffer.write((json.dumps(r, ensure_ascii=False) + "\n").encode("utf-8"))
    sys.stdout.flush()
    os._exit(code)
