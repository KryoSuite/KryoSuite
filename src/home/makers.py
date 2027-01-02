# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""makers.py - how a model's maker says it should be asked, with and without thinking. Most GGUF files don't carry these numbers, and then the engine used its own, which fit no small model:
Qwen3.5 2B wrote the same line for minutes. Only what nobody has set is filled in: what stands in the model list (from the file or from the person) always counts more.
The numbers are from the makers' own pages (read). data\\makers.json holds what was read for models that were added later; same form: {"name in the file": {"off": {...}, "on": {...}}}."""
import json
import os
import re

K = None
OWN = ("temp", "temperature", "top-p", "top-k", "min-p", "presence-penalty", "repeat-penalty", "frequency-penalty", "dry-multiplier", "samplers")
_q = lambda t, p, k, pp: {"temperature": t, "top_p": p, "top_k": k, "min_p": 0.0, "presence_penalty": pp, "repeat_penalty": 1.0}
SMALL = {"off": _q(1.0, 1.0, 20, 2.0), "on": _q(1.0, .95, 20, 1.5)}
TABLE = [(re.compile(r"(?i)qwen3\.5[-_ ]?(?:0\.8|2)b"), SMALL),
         (re.compile(r"(?i)qwen3\.5[-_ ]?(?:4|9)b"), {"off": _q(.7, .8, 20, 1.5), "on": _q(1.0, .95, 20, 1.5)}),
         (re.compile(r"(?i)lfm3[-_ ]?1\.7b"), {"both": {"temperature": .1, "top_k": 50, "repeat_penalty": 1.1}}),
         (re.compile(r"(?i)ling-?3\.0[-_ ]?tiny"), {"off": {"temperature": .7, "top_p": .8, "top_k": 20}, "on": {"temperature": 1.0, "top_p": .95, "top_k": 20}})]
LIMITS = {"temperature": (0, 2), "top_p": (.05, 1), "top_k": (0, 1000), "min_p": (0, 1), "presence_penalty": (0, 2), "repeat_penalty": (1, 1.5)}
_kept = {"mt": None, "d": {}}


def _read():
    p = os.path.join(K.HOME, "data", "makers.json")
    try:
        mt = os.stat(p).st_mtime_ns
        if _kept["mt"] != mt:
            with open(p, encoding="utf-8") as f:
                _kept.update(mt=mt, d=json.load(f))
        return _kept["d"]
    except (OSError, ValueError):
        return {}


def clean(d):
    """Only known names with sensible numbers."""
    return {k: v for k, v in (d or {}).items() if k in LIMITS and isinstance(v, (int, float)) and not isinstance(v, bool) and LIMITS[k][0] <= v <= LIMITS[k][1]}


def of(names, thinks):
    """What the maker says for one of these names, or {}."""
    way = "on" if thinks else "off"
    for n in names:
        for key, row in _read().items():
            if key and key.lower() in str(n).lower():
                return clean(row.get(way) or row.get("both"))
    for n in names:
        for r, row in TABLE:
            if r.search(str(n)):
                return dict(row.get(way) or row.get("both"))
    return {}


def ask(model, kwargs):
    """What goes into a question to this model beside its words. {} = it has settings of its own, or its maker says nothing we know."""
    try:
        sec = K.ini_sections().get(model)
        mine = K.modelpage.asks(model) if sec and hasattr(K, "modelpage") else set()          # set on the model's own page: that one counts, and the maker's other numbers stay
        if not sec or any(k in sec and {"temp": "temperature"}.get(k, k.replace("-", "_")) not in mine for k in OWN):
            return {}
        p = K.model_profile(model) or {}
        thinks = (kwargs or {}).get("enable_thinking"); thinks = bool(thinks) if thinks is not None else p.get("style") not in (None, "none")
        return {k: v for k, v in of([os.path.basename(sec.get("model") or ""), p.get("name") or ""], thinks).items() if k not in mine}
    except Exception as e:          # an answer with the engine's own settings is better than none
        K.log("maker's settings: %s" % type(e).__name__)
        return {}
