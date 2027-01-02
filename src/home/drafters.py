# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""drafters.py - which small second models on this PC can guess ahead for a model. Decided by what the files say about themselves, never by their names.
A drafter writes the next words ahead, and the model only checks them: the same answers, sooner. It fits one model and the changed copies of it: same width, same words (tokenizer), and it reads layers that the model has.
Whether it really is sooner here is not decided in this file: tune.py tries every one that fits on this PC and keeps the best one only if it wins."""
import os, re

K = None
KINDS = (("draft-dspark", lambda a, f: bool(f.get(a + ".has_confidence_head"))), ("draft-dflash2", lambda a, f: a == "dflash" and bool(f.get(a + ".selector_rank"))), ("draft-dflash", lambda a, f: a == "dflash"), ("draft-eagle3", lambda a, f: "eagle" in a))
WORDS = {"draft-dspark": "DSpark", "draft-dflash2": "DFlash2", "draft-dflash": "DFlash", "draft-eagle3": "EAGLE-3"}
_seen = {}


def facts(path):
    """What the file says about itself, read once as long as it stays the same. {} = not readable."""
    try:
        s = os.stat(path); key = (s.st_size, s.st_mtime_ns)
    except OSError:
        return {}
    k = os.path.normcase(path)
    if (_seen.get(k) or (None,))[0] != key:
        import gguf
        try:
            r = gguf.read(path); _seen[k] = (key, {**r["facts"], "_bytes": r["bytes"]})
        except Exception:
            _seen[k] = (key, {})
    return _seen[k][1]


def kind(f):
    """The engine's word for this drafter, or "" when the file is none of these."""
    a = str(f.get("general.architecture") or "").lower()
    return next((w for w, ok in KINDS if ok(a, f)), "")


def made_for(f):
    """The models a file names as its origin: {"liquidai/lfm3-1.7b"}"""
    out = set()
    for i in range(int(f.get("general.base_model.count") or 0)):
        m = re.search(r"huggingface\.co/([^/\s]+/[^/\s?#]+)", str(f.get("general.base_model.%d.repo_url" % i) or ""))
        if m:
            out.add(m[1].lower())
    return out


def _kin_file():
    return os.path.join(K.DATA, "drafter-kin.json")


def kin(ours):
    """What these models were made from, further up than their own files say: learned when somebody looked online (drafters_net.py)."""
    try:
        d = K.jload(_kin_file(), {}); return {y for x in ours for y in (d.get(x) or []) if isinstance(y, str)} if isinstance(d, dict) else set()
    except Exception:
        return set()


def fits(model, draft):
    """-> ("made", "") made for this model or for the one it was made from; ("maybe", why) the shape fits, the origin isn't named; ("", why not)"""
    a, d = str(model.get("general.architecture") or ""), str(draft.get("general.architecture") or ""); get = lambda f, n, x: f.get(x + "." + n)
    if not model or not draft or not kind(draft):
        return "", "it is no drafter this KryoSuite knows"
    wide = get(model, "embedding_length", a), get(draft, "embedding_length", d)
    if None in wide or wide[0] != wide[1]:
        return "", "it was made for a model of another width"
    for n in ("pre", "bos_token_id", "eos_token_id"):
        x, y = model.get("tokenizer.ggml." + n), draft.get("tokenizer.ggml." + n)
        if x is not None and y is not None and x != y:
            return "", "it splits words another way than this model"
    layers, want = get(model, "block_count", a), get(draft, "target_layers", d)
    if layers and want and max(want) >= layers:
        return "", "it reads layers this model doesn't have"
    ours, theirs = made_for(model), made_for(draft); ours = ours | kin(ours)
    if ours & theirs:
        return "made", ""
    return ("maybe", "neither file says that they belong together") if not ours or not theirs else ("", "it was made for " + sorted(theirs)[-1])


def places(x):
    """Folders where a drafter for these lines can lie: beside the model, KryoSuite's models, and every folder a drafter in models.ini comes from."""
    out = [os.path.dirname(x["model"])] if x.get("model") else []
    try:
        out.append(K.shelf.models_dir())
    except Exception:
        pass
    out += [os.path.dirname(s["model-draft"]) for s in K.ini_sections().values() if s.get("model-draft")]
    seen = {}
    for d in out:
        if d and os.path.isdir(d):
            seen.setdefault(os.path.normcase(os.path.normpath(d)), d)
    return list(seen.values())


def here(x):
    """Every drafter on this PC that fits the model of these lines: [{"path", "kind", "word", "mb", "sure", "why"}], the surest and then the smallest first. Never changes anything."""
    m = facts(x.get("model") or ""); out, had = [], set()
    if not m:
        return []
    for top in places(x):
        for d, sub, fs in os.walk(top):
            if os.path.relpath(d, top).count(os.sep) >= 2:
                sub[:] = []
            for n in fs:
                p = os.path.join(d, n); k = os.path.normcase(os.path.realpath(p))
                if not n.lower().endswith(".gguf") or k in had or re.search(r"-0000[2-9]-of-|-000[1-9]\d-of-", n) or not re.fullmatch(r"[^;#\r\n\[\]]+", p):
                    continue
                had.add(k)
                try:
                    if os.path.getsize(p) > m["_bytes"]:          # a drafter is always the smaller one; the big files needn't be opened
                        continue
                except OSError:
                    continue
                f = facts(p); w = kind(f)
                if not w:
                    continue
                how, why = fits(m, f)
                if how:
                    out.append({"path": p, "kind": w, "word": WORDS[w], "mb": round(f["_bytes"] / 2 ** 20), "sure": how == "made", "why": why})
    return sorted(out, key=lambda r: (not r["sure"], r["mb"], r["path"]))


def lines(r, device, ahead):
    """The settings with which this drafter is tried. Small reading pieces and a small memory for it, so that it also fits on a 2 GB card."""
    return {"spec-type": r["kind"], "model-draft": r["path"], "spec-draft-n-max": str(ahead), "spec-draft-ngl": "99", "device-draft": device, "spec-draft-n-ubatch": "64", "spec-draft-type-k": "q8_0", "spec-draft-type-v": "q8_0"}


OFF = ("model-draft", "spec-draft-n-max", "spec-draft-ngl", "device-draft", "spec-draft-n-ubatch", "spec-draft-type-k", "spec-draft-type-v", "spec-draft-sampling")          # what goes when the model writes without a drafter
