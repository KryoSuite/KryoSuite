# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# winners.py (0.2.25, P29) - engine settings chosen from measured results instead of from habit.
# winners.json holds what was measured: the same model, the same PC, the same engine, one time with the settings KryoSuite writes and one time with others. "use": false = nothing is changed yet.
# A PC gets a winner only when the model lies the same way there (whole on one card, over two cards, partly in memory) on the same make of card. Our speed is never promised to anybody:
# the sentence about words a second comes from the person's own PC. The first try decides: if the winner doesn't start there, the usual settings are used.
import json, os, re

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "winners.json")
LOSS, GAIN = 5.0, 0.12                  # percent of quality that count as the same; how much sooner the finished answer must be there (about 15 %, two or three give or take)
MAY = {"spec-draft-n-max": r"[1-9]|1[0-6]", "spec-draft-n-min": r"[0-9]", "spec-draft-p-min": r"0(\.\d+)?", "spec-type": r"draft-mtp|draft-dflash2|ngram-mod|none", "ubatch-size": r"128|256|512|1024|2048|4096", "batch-size": r"512|1024|2048|4096|8192",
       "moe-cache-mib": r"\d{3,5}", "moe-cache-cpu-share": r"0(\.\d+)?|1", "split-mode": r"layer|row|none", "threads": r"[1-9]|[12]\d|3[0-2]", "reasoning-budget": r"\d{2,5}"}


def rows():
    """The good rows, [] while they are switched off. A row that isn't right is left out, never repaired by guessing."""
    try:
        with open(FILE, encoding="utf-8-sig") as f:
            d = json.load(f)
        return [r for r in d["rows"] if right(r)] if d.get("use") is True else []
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def right(r):
    try:
        t = r["finished"]
        return (r["lies"] in ("card", "split", "shared") and r["kind"] in ("CUDA", "Vulkan", "ROCm") and bool(r["files"]) and all(re.fullmatch(r"[^\\/:]+\.gguf", f, re.I) for f in r["files"]) and bool(r["engine"])
                and bool(re.fullmatch(r"\d{4}-\d\d-\d\d", r["date"])) and bool(r["to"]) and all(k in MAY and re.fullmatch(MAY[k], v) for k, v in r["to"].items()) and set(r["from"]) == set(r["to"])
                and len(t) >= 2 and all(len(v) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0 for x in v) for v in t.values())
                and isinstance(r["loss_percent"], (int, float)) and not isinstance(r["loss_percent"], bool))
    except (KeyError, TypeError, AttributeError):
        return False


def gain(r):
    """How much sooner the finished answer is there, over all text sizes: 0.2 = a fifth. No size may get clearly slower."""
    q = [now / was for was, now in r["finished"].values()]
    return 0 if max(q) > 1.05 else 1 - sum(q) / len(q)


def lies(plan):
    """-> (how the model lies, make of card) or None"""
    dev = [x for x in plan["lines"].get("device", "").split(",") if x and x != "none"]
    if not dev or plan["fit"] not in ("card", "shared"):
        return None
    return ("shared" if plan["fit"] == "shared" else "split" if len(dev) > 1 else "card"), re.sub(r"\d+$", "", dev[0])


def pick(plan, file, engine="llama.cpp", all_rows=None):
    """The measured winner for this plan, or None. Only one row at a time: two winners together were never measured."""
    at = lies(plan) if plan.get("lines") else None
    if not at:
        return None
    name, x = os.path.basename(file or "").lower(), plan["lines"]
    good = [r for r in (rows() if all_rows is None else [r for r in all_rows if right(r)]) if (r["lies"], r["kind"]) == at and r["engine"] == engine and name in {f.lower() for f in r["files"]}
            and r["loss_percent"] <= LOSS and gain(r) >= GAIN and all(x.get(k) == v for k, v in r["from"].items())          # measured against exactly what would be written here
            and (x.get("spec-type") or not any(k.startswith("spec-") for k in r["to"]))]                                    # a helper the plan left out for lack of room is never added
    return max(good, key=gain, default=None)


def lines(plan, file, engine="llama.cpp", all_rows=None):
    """The settings with the winner in them, or None = the usual ones."""
    r = pick(plan, file, engine, all_rows)
    if not r:
        return None
    x = {**plan["lines"], **r["to"]}
    return {k: v for k, v in x.items() if not (x.get("spec-type") == "none" and k.startswith("spec-") or v is None)} if x.get("spec-type") == "none" else x


def first(plan, file, run, log=lambda t: None):
    """run(lines) = the try on this PC. The winner first; if it doesn't start, or only with safer settings, the usual ones."""
    new = lines(plan, file)
    if new:
        r = run(new)
        if r["kind"] == "stopped" or r["ok"] and not r["second"]:
            return r
        log("the measured settings didn't start here, so the usual ones: stage %s: %s" % (r["stage"], r["why"]))
    return run(plan["lines"])
