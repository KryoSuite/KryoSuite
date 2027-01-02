# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# trials.py - what the try after "Add" found out, for "Copy problem report": kinds, numbers and the card's name only. Never words, files, folders or an error's text.
#   t = Trial("make");  t.part("small", secs);  t.done(None or the error, engine);  the app's report.py checks every value once more before it shows it
import ctypes, json, os, re, threading, time
import common

ERRORS = ("OutOfMemoryError", "RuntimeError", "AcceleratorError", "NotImplementedError", "OSError", "FileNotFoundError", "ImportError", "ModuleNotFoundError", "ValueError", "TypeError", "KeyError", "AttributeError", "AssertionError", "MemoryError", "SafetensorError")
STEPS = ("UNETLoader", "CLIPLoader", "VAELoader", "CLIPTextEncode", "KSampler", "VAEDecode", "VAEEncode", "LoraLoaderModelOnly", "TextEncodeQwenImage21", "TextEncodeQwenImageEditPlus", "LoadBackgroundRemovalModel", "SeedVR2Preprocess")
WRONG = {"one flat colour": "flat", "only colour noise": "noise", "another shape": "shape", "another size": "size", "not bigger": "not bigger", "not cut out": "not cut out"}


def place():
    try:
        return os.path.join(common.places.get("data"), "makers", "tries.jsonl")
    except Exception:
        return os.path.join(common.WORK, "tries.jsonl")


class _Ram(ctypes.Structure):
    _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "free", "ptotal", "pfree", "vtotal", "vfree", "ext")]


def ram():
    """(MB of memory in this PC, MB free)"""
    r = _Ram()
    r.size = ctypes.sizeof(r)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(r))
    return r.total >> 20, r.free >> 20


class Trial:
    def __init__(self, what):
        self.row = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "what": what, "maker": common.CFG.get("maker") or "nvidia", "family": common.CFG.get("family") or "", "secs": {}}
        self.card, self.low, self.free, self.end = None, 1 << 40, None, threading.Event()
        self.watcher = threading.Thread(target=self._watch, daemon=True)
        self.watcher.start()

    def _watch(self):
        while not self.end.wait(1):
            self.low = min(self.low, ram()[1])
            if self.card:
                n = next((c["free"] for c in common.cards() if c["id"] == self.card["id"]), None)
                self.free = n if self.free is None or n is not None and n < self.free else self.free

    def part(self, name, secs):
        self.row["secs"][name] = round(secs, 1)

    def done(self, error, engine, wrong=""):
        """error = a code of our own ("no card") or an exception or None"""
        self.end.set()
        self.watcher.join(5)
        kind = getattr(engine, "trouble", "") or (type(error).__name__ if isinstance(error, BaseException) else "")
        self.row.update(ok=not error and not wrong, wrong=WRONG.get(wrong, "other") if wrong else "", where=next((w for w in ("start", "stopped") if kind.startswith(w + ":")), ""), error=next((e for e in ERRORS if re.search(r"\b%s\b" % e, kind)), "other" if error else ""),
                        step=next((s for s in STEPS if kind.endswith(" in " + s)), ""), look=common.amd_trouble() if common.AMD else "", kept=getattr(engine, "kept", False), ram=ram()[0], ram_low=min(self.low, ram()[1]))
        if self.card:
            self.row.update(card=self.card.get("name") or "", card_mb=self.card["total"], card_low=self.card["free"] if self.free is None else self.free)
        try:
            p = place()
            os.makedirs(os.path.dirname(p), exist_ok=True)
            rows = []
            if os.path.exists(p):
                with open(p, encoding="utf-8", errors="replace") as f:
                    rows = f.read().splitlines()[-19:]
            with open(p + ".new", "w", encoding="utf-8") as f:
                f.write("\n".join(rows + [json.dumps(self.row)]) + "\n")
            os.replace(p + ".new", p)
        except OSError:
            pass
