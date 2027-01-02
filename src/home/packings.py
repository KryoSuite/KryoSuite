# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""packings.py - the same model in another package. Faster or better isn't always a setting: others pack the same model smaller, bigger or with more care.
Only on the person's own click; only the model's name leaves this PC. Nothing is downloaded here: a row leads to Add features, with the licence, the checksum and the sizes as always.
"The same model" goes by its own name. What a file calls its base is often the original it was changed from, and that is another model (an uncensored one would come back censored)."""
import os, re, threading, time

K = None
LOOKS, _mx, MOST = {}, threading.Lock(), 12          # pages looked into, so a search ends within a minute
FASTER, EVEN = 1.15, .9
CUT = r"(?i)[-_. ](?:(?:i1|imat|imatrix|gguf|uncensored-gguf|(?:ud-)?i?q\d\w*|tq\d\w*|bf?16|f16|f32|mxfp4))$"


def bare(name):
    """A file's or a page's name without what only says how it is packed."""
    name = re.sub(r"(?i)\.gguf$", "", name.strip()); old = None
    while name != old:
        old, name = name, re.sub(CUT, "", name)
    return name


def _key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def names(path, facts):
    """Every way this model is called: by its file (some put the maker in front: Maker_Model-3B) and by what the file says. -> {key: readable}"""
    stem, out = bare(os.path.basename(path)), {}
    for n in (stem, stem.split("_", 1)[1] if re.match(r"[A-Za-z][\w.-]*?_[^_]*\d", stem) else "", bare(str(facts.get("general.name") or "")).replace(" ", "-")):
        if len(_key(n)) > 5 and re.search(r"\d", n):          # "model" or "ggml" says nothing
            out.setdefault(_key(n), n)
    return out


def source(facts):
    m = re.search(r"huggingface\.co/([\w.-]+/[\w.-]+)", str(facts.get("general.source.url") or ""))
    return m[1] if m else ""


def find(path, m, hub, plan, tell=lambda t: None):
    """-> (rows, how many pages). m = gguf.read(path); plan(bytes) -> {"fit", "speed"} for this model in that size on this PC."""
    import more
    keys, src, pages, broken = names(path, m["facts"]), source(m["facts"]), {}, None
    for q in ([dict(filter=["gguf", "base_model:quantized:" + src])] if src else []) + [dict(search=n, filter="gguf") for n in keys.values()]:
        try:
            for r in hub("models", sort="downloads", direction="-1", limit="60", **q):
                i = str(r.get("id") or "") if isinstance(r, dict) else ""
                if not re.fullmatch(r"[\w.-]+/[\w.-]+", i):
                    continue
                n = bare(i.split("/")[1])
                if _key(n) in keys or "_" in n and _key(n.split("_", 1)[1]) in keys or "filter" in q and "search" not in q:
                    pages.setdefault(i, r)
        except Exception as e:
            broken = e
    if broken and not pages:
        raise broken
    own = m["bytes"]; mine = plan(own); q0 = more.QUANT.search(os.path.basename(path)); q0 = q0[1].upper() if q0 else ""; careful = any(k.startswith("quantize.imatrix") for k in m["facts"]); best, looked = {}, sorted(pages, key=lambda i: -(pages[i].get("downloads") or 0))[:MOST]
    for n, i in enumerate(looked):
        tell("Looking into %d of %d" % (n + 1, len(looked)))
        try:
            d = hub("models/" + i, blobs="true")
        except Exception:
            continue
        for c in more.choices(d.get("siblings") or [])[0]:
            if not c["quant"] or re.search(r"F16|F32", c["quant"]) or abs(c["bytes"] - own) < 4096:          # the same file, or the unpacked model
                continue
            p = plan(c["bytes"]); a, b = p.get("speed"), mine.get("speed"); i1 = bool(re.search(r"(?i)[-_.]i1[-_.]", i + "-" + c["files"][0]["file"]))
            if p["fit"] == "no":
                continue
            quick = bool(a and b and a >= b * FASTER); kind = "care" if c["quant"] == q0 and i1 and not careful else "faster" if quick and c["bytes"] < own else "better" if c["bytes"] > own * 1.05 and (not b or a and a >= b * EVEN) else "slower" if c["bytes"] > own * 1.05 and a and a >= 12 else ""
            if not kind:
                continue
            r = {"repo": i, "page": more.HUB + "/" + i, "by": i.split("/")[0], "quant": c["quant"], "i1": i1, "file": c["files"][0]["file"], "bytes": c["bytes"], "mb": round(c["bytes"] / 2 ** 20), "speed": round(a) if a else None, "than": round(b) if b else None, "kind": kind, "locked": bool(d.get("gated")), "license": more.licence(d) or "not stated", "weak": kind == "faster" and 0 < more.bits(c["quant"]) < 4 and c["bytes"] * 8 / (more.bits(c["quant"]) + .85) < 4e9}          # a small model loses a lot below 4 bits
            old = best.get(c["quant"])
            if not old or i1 and not old["i1"]:          # the page people take most comes first, but a file packed with more care goes before a plain one of the same kind
                best[c["quant"]] = r
    out = []
    for kind, order in (("faster", lambda r: -r["mb"]), ("care", lambda r: 0), ("better", lambda r: -r["mb"]), ("slower", lambda r: -r["mb"])):          # the best one first: the biggest loses the least
        out += sorted((r for r in best.values() if r["kind"] == kind), key=order)[:3]
    return out, len(looked)


def _look(mid, path):
    L = LOOKS[mid]
    try:
        import gguf, more, rules
        m = gguf.read(path); base = more.numbers(m); pc = rules.roomy(K.inuse.look())
        def plan(size):
            p = rules.plan(pc, more.shape_of(more.scaled(base, size))); return {"fit": p["fit"], "speed": rules._v(p)}
        rows, n = find(path, m, more.hub, plan, lambda t: L.update(say=t))
        L.update(state="done", rows=rows, say="" if rows else "%s pages have this model, but none of their files would be faster or better here than yours." % n if n > 1 else "Nobody else has packed this model, as far as KryoSuite can find.")
    except Exception as e:
        K.log("packings: " + type(e).__name__); L.update(state="done", rows=[], say=str(e) if type(e).__name__ in ("Fail", "Offline") else "The search didn\u2019t work. Try again in a few minutes.")
    L["t"] = time.time()


def look(mid, path):
    with _mx:
        if (LOOKS.get(mid) or {}).get("state") != "looking":
            LOOKS[mid] = {"state": "looking", "rows": [], "say": "Searching on huggingface.co", "t": time.time()}; threading.Thread(target=_look, args=(mid, path), daemon=True).start()
    return {"ok": True}


PIECE = r"(?i)-\d{5}-of-\d{5}(?=\.gguf$)"


def quant(path):
    """Only what the file's name says about the packing: Q4_K_M, i1-IQ3_XXS."""
    n = re.sub(r"(?i)\.gguf$", "", re.sub(PIECE, "", os.path.basename(path))); return n[len(bare(n)):].strip("-_. ")


def twins(mid):
    """The same model that is also on this PC, in another packing: [{"model", "label", "quant", "mb"}]. By the files' names only, so opening the page stays quick."""
    def path(m):
        sec = K.inuse._sec(m)
        return os.path.realpath(sec.get("model") or K.model_file(m) or "") if sec is not None and not K.engines.owner_of(m) else ""
    def keys(p):
        return set(names(re.sub(PIECE, "", p), {}))
    mine = path(mid); out, seen = [], {os.path.normcase(mine)}
    if not mine or not os.path.isfile(mine):
        return []
    import gguf
    for m in K.models():
        p = path(m["id"]) if m["id"] != mid else ""; c = os.path.normcase(p)
        if p and c not in seen and os.path.isfile(p) and keys(p) & keys(mine):
            seen.add(c); out.append({"model": m["id"], "label": m.get("name") or m["id"], "quant": quant(p), "mb": round(sum(os.path.getsize(x) for x in gguf.parts(p) if os.path.isfile(x)) / 1048576), "mine": {"quant": quant(mine), "mb": round(sum(os.path.getsize(x) for x in gguf.parts(mine) if os.path.isfile(x)) / 1048576)}})
    return out


def view(mid):
    L = LOOKS.get(mid) or {}
    return {"state": L.get("state", ""), "say": L.get("say", ""), "rows": L.get("rows") or []}
