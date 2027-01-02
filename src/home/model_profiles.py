# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# model_profiles.py - makes KryoSuite model-agnostic.
# Instead of hard-coding what each model wants, read the model's own chat template from its GGUF file and work out:
#   - how thinking is switched (Qwen-style enable_thinking, an effort setting, or nothing)
#   - which effort levels the template actually accepts
# KryoSuite's thinking picker (off / low / medium / high / max) is then mapped onto whatever the model supports.
# Manual overrides for quirks the template can't show live in config\model_profiles.json.
import json, os, re, struct
import places

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = places.at("KryoSuite", "data", "model_profiles_cache.json")
OVERRIDES = places.at("KryoSuite", "config", "model_profiles.json")
ORDER = ["none", "minimal", "low", "medium", "high", "xhigh", "max"]  # weakest -> strongest
KRYO_LEVELS = ["off", "low", "medium", "high", "max"]
LEVELS = ["off", "minimal", "low", "medium", "high", "extra", "max"]          # "extra" = Extra high. Chats and settings save the strongest as "xhigh", since long before: it keeps that meaning
WORD = {"xhigh": "extra high"}


def offers(prof):
    """what a person can choose for this model, weakest first: [{"id": saved word, "word": shown word}]. Only what its own template knows. [] = nothing to set."""
    lv, style = prof.get("levels") or [], prof.get("style")
    if style == "none":
        if prof.get("seen"):
            return []
        return [{"id": "xhigh" if x == "max" else x, "word": x} for x in KRYO_LEVELS]          # its file can't be read or has no template: the usual ones, nothing is claimed
    out = [{"id": "off", "word": "off"}] if prof.get("off") else []
    if not lv:
        return out + [{"id": "high", "word": "on"}]
    return out + [{"id": "xhigh" if x == lv[-1] and x in ("xhigh", "max") else "extra" if x == "xhigh" else x, "word": WORD.get(x, x)} for x in lv]


def shown(level, prof):
    """Which of the offered ones a saved level is on this model: the one that sends the same."""
    o, want = offers(prof), thinking_kwargs(level, prof)
    return level if any(x["id"] == level for x in o) else next((x["id"] for x in o if thinking_kwargs(x["id"], prof) == want), o[-1]["id"] if o else "")

# ---------- GGUF metadata (just enough to read strings) ----------
_T = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}


def _str(f):
    n = struct.unpack("<Q", f.read(8))[0]
    return f.read(n).decode("utf-8", "replace")


def _skip(f, t):
    if t == 8:
        f.seek(struct.unpack("<Q", f.read(8))[0], 1)
    elif t == 9:
        it, n = struct.unpack("<IQ", f.read(12))
        if it == 8:
            for _ in range(n):
                _skip(f, 8)
        else:
            f.seek(struct.calcsize(_T[it]) * n, 1)
    else:
        f.seek(struct.calcsize(_T[t]), 1)


def gguf_strings(path, keys):
    """Read selected string keys from a GGUF header without loading the model."""
    out = {}
    with open(path, "rb") as f:
        if f.read(4) != b"GGUF":
            return out
        ver = struct.unpack("<I", f.read(4))[0]
        if ver < 2:
            return out
        _, nkv = struct.unpack("<QQ", f.read(16))
        for _ in range(nkv):
            k = _str(f)
            t = struct.unpack("<I", f.read(4))[0]
            if t == 8 and k in keys:
                out[k] = _str(f)
            elif k.startswith("general.sampling.") and t in (4, 5, 6, 12):  # model maker's recommended sampler, if stored
                out[k] = round(struct.unpack(_T[t], f.read(struct.calcsize(_T[t])))[0], 4)
            else:
                _skip(f, t)
    return out


# ---------- template analysis ----------
def analyse_template(tpl):
    """-> {"style": "switch"|"effort"|"none", "off": bool, "levels": [...], "uses_enable_thinking": bool}"""
    tpl = tpl or ""
    has_switch = "enable_thinking" in tpl
    levels = set()
    for m in re.finditer(r"reasoning_effort[^\n]{0,160}", tpl):
        for v in re.findall(r"['\"]([a-z]+)['\"]", m.group(0)):
            if v in ORDER:
                levels.add(v)
    # templates often list the allowed values in a set/list: ['low', 'medium', 'high']
    for m in re.finditer(r"\[\s*(['\"][a-z]+['\"]\s*,\s*)+['\"][a-z]+['\"]\s*\]", tpl):
        vals = re.findall(r"['\"]([a-z]+)['\"]", m.group(0))
        if vals and all(v in ORDER for v in vals) and "reasoning_effort" in tpl:
            levels.update(vals)
    # 0.2.24: some templates copy the level into a name of their own first ("set effort = reasoning_effort") and compare that one (K2 Horizon)
    for name in set(re.findall(r"set\s+(\w+)\s*=\s*reasoning_effort\b", tpl)):
        for a, b in re.findall(r"\b%s\s*==\s*['\"]([a-z]+)['\"]|['\"]([a-z]+)['\"]\s*==\s*%s\b" % (name, name), tpl):
            if (a or b) in ORDER:
                levels.add(a or b)
    levels.discard("none")
    lv = [x for x in ORDER if x in levels]
    if "reasoning_effort" in tpl and lv:
        style = "effort"
    elif has_switch:
        style = "switch"
    else:
        style = "none"
    return {"style": style, "off": has_switch, "levels": lv, "uses_enable_thinking": has_switch,
            "tools": not tpl or bool(re.search(r"\btools?\b|tool_call", tpl)),          # False = its template has no place for tools; no template = not known
            "back": "reasoning_content" in tpl}          # 0.2.24: reads its own earlier thinking when it gets it back


def _load(p, default):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default


def profile(model_id, gguf_path, template=None):
    """Profile for a model: cached by file path + size + mtime; manual overrides win. template = a template file beside the model (models.ini, chat-template-file): the engine uses it instead of the one inside, so we do, too (0.2.24)."""
    cache = _load(CACHE, {})
    key = None
    if gguf_path and os.path.exists(gguf_path):
        st = os.stat(gguf_path)
        key = "%s|%d|%d" % (gguf_path.lower(), st.st_size, int(st.st_mtime))
        if template and os.path.isfile(template):
            st = os.stat(template)
            key += "|%s|%d|%d" % (template.lower(), st.st_size, st.st_mtime_ns)
        else:
            template = None
    prof = cache.get(model_id) if key and cache.get(model_id, {}).get("_key") == key and "back" in cache[model_id] and ("seen" in cache[model_id] or str(cache[model_id].get("source")).startswith("unreadable")) and ("tools" in cache[model_id] or str(cache[model_id].get("source")).startswith("unreadable")) else None
    if prof is None and key:
        try:
            meta = gguf_strings(gguf_path, {"tokenizer.chat_template", "general.name", "general.architecture"})
            tpl = open(template, encoding="utf-8", errors="replace").read() if template else meta.get("tokenizer.chat_template", "")
            prof = dict(analyse_template(tpl), _key=key, seen=bool(tpl.strip()), source="template file" if template else "template",
                        name=meta.get("general.name", ""), arch=meta.get("general.architecture", ""),
                        sampling={k.split(".")[-1]: v for k, v in meta.items() if k.startswith("general.sampling.")})
        except Exception as e:
            prof = {"style": "none", "off": False, "levels": [], "back": False, "source": "unreadable: %s" % e, "_key": key}
        cache[model_id] = prof
        try:
            os.makedirs(os.path.dirname(CACHE), exist_ok=True)
            json.dump(cache, open(CACHE, "w", encoding="utf-8"), indent=1)
        except Exception:
            pass
    prof = dict(prof or {"style": "none", "off": False, "levels": [], "source": "no file"})
    prof.update(_load(OVERRIDES, {}).get(model_id, {}))
    return prof


def thinking_kwargs(level, prof):
    """Map KryoSuite's thinking level onto what this model accepts. Never sends a value the template doesn't list."""
    level = {"xhigh": "max", "on": "high", None: "medium", "": "medium"}.get(level, level)
    if level not in LEVELS:
        level = "medium"
    lv, style = prof.get("levels") or [], prof.get("style")
    if style == "none":
        return {}
    if level == "off":
        if prof.get("off"):
            return {"enable_thinking": False}
        return {"reasoning_effort": lv[0]} if lv else {}
    kw = {"enable_thinking": True} if prof.get("uses_enable_thinking") else {}
    if not lv:
        return kw
    want = {"max": lv[-1], "extra": "xhigh"}.get(level, level)
    if want in lv:
        pick = want
    else:  # nearest available at or above what was asked, else the strongest
        rank = ORDER.index(want)
        pick = next((x for x in lv if ORDER.index(x) >= rank), lv[-1])
    kw["reasoning_effort"] = pick
    return kw


def level_from_kwargs(kw):
    """Old-style (Qwen) kwargs -> KryoSuite level, so older callers keep working."""
    kw = kw or {}
    if kw.get("enable_thinking") is False:
        return "off"
    return {"xhigh": "extra", "max": "max", "high": "high", "medium": "medium", "low": "low", "minimal": "minimal"}.get(kw.get("reasoning_effort"), "medium")


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        tpl = gguf_strings(p, {"tokenizer.chat_template"}).get("tokenizer.chat_template", "")
        a = analyse_template(tpl)
        print(os.path.basename(p), len(tpl), a, {l: thinking_kwargs(l, a) for l in KRYO_LEVELS})
