# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# features.py - KryoSuite's feature map: what there is and where it is.
# Meaning (names, words, click paths, fixes) comes from features_curated.json; everything else is discovered from the
# live page files (index.html buttons, app.js slash commands / shortcuts / settings controls) and the live settings,
# so a new button or setting shows up even before anyone writes words for it ("auto": true).
import hashlib, json, os, re, sys
import places
import hardware  # card names in the texts: {big} {small} ... (see hardware.words)

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
CURATED = os.path.join(HERE, "features_curated.json" if places.mine else "features_ship.json")
_cache = {"key": None, "map": None}
# what a line of the map is about -> what this PC must have (home_server.ui_off)
NEEDS = {"studioDialog": "pictures", "studio": "pictures", "gallery": "gallery", "music": "music", "nvidiaDialog": "nvidia", "nvidia-setting": "nvidia", "pc-control": "pc", "browser": "browser",
         "harness": "harness", "default-harness": "harness", "song-planner": "music", "music-library": "songreader", "mashup-studio": "songreader", "mode-work": "modes", "mode-desk": "modes", "keepmodel": "pc", "create": "create"}
NEEDS_WORD = {"game": r"mode-game|data-mode=game|/mode game|/sidekick", "modes": r"data-mode|/mode |mode-(work|desk|game)|Priority: ", "gallery": r"data-gal|/gallery", "pictures": r"st-p|#st-|s-studio", "music": r"#mu-|#mx-|data-mus|[Mm]ashup", "nvidia": r"s-nv", "owner": r"h-pin|addons", "harness": r"[Hh]arness"}


def _read(p):
    try:
        return open(p, encoding="utf-8").read()
    except Exception:
        return ""


def version():
    h = hashlib.sha1()
    for p in (CURATED, os.path.join(WEB, "next.html"), os.path.join(WEB, "app.js"), os.path.join(WEB, "extras.js"), __file__):
        h.update(_read(p).encode("utf-8", "replace"))
    return h.hexdigest()[:12]


def _discover():
    html, js = _read(os.path.join(WEB, "next.html")), _read(os.path.join(WEB, "app.js")) + _read(os.path.join(WEB, "extras.js"))
    found = []
    for m in re.finditer(r'<button([^>]*)>([^<]*)', html):
        attrs, text = m.group(1), re.sub(r"&#?\w+;", "", m.group(2)).strip()
        idm, title = re.search(r'id="([\w-]+)"', attrs), re.search(r'title="([^"]+)"', attrs)
        dm = re.search(r'data-(mode|tab|gal|level)="([\w-]+)"', attrs)
        sel = "#" + idm.group(1) if idm else ('[data-%s=%s]' % dm.groups() if dm else None)
        if not sel:
            continue
        ui = {"tab": dm.group(2)} if dm and dm.group(1) == "tab" else {"sel": sel}
        found.append({"id": "ui:" + sel.strip("#[]").replace("=", "-").replace("data-", ""), "name": text or (title.group(1) if title else sel),
                      "kind": "panel" if dm and dm.group(1) == "tab" else "button", "purpose": title.group(1) if title else "", "ui": ui, "sel": sel})
    for m in re.finditer(r"\['(/[^']+)', '([^']+)'", js):
        found.append({"id": "cmd:" + m.group(1).strip("/").replace(" ", "-"), "name": m.group(1), "kind": "feature",
                      "synonyms": [m.group(1), m.group(2).lower()], "path": ["Message box", "type " + m.group(1)], "purpose": m.group(2), "ui": {"sel": "#input"}})
    for m in re.finditer(r"<label>([^<]+)</label>\s*<(?:select|input|textarea)[^>]*id=\"([\w-]+)\"", js):
        found.append({"id": "ctl:" + m.group(2), "name": m.group(1), "kind": "setting", "sel": "#" + m.group(2), "purpose": m.group(1)})
    keys = {"k": "Ctrl+K", "n": "Ctrl+N", "f": "Ctrl+F", ",": "Ctrl+,", "\\\\": "Ctrl+\\", "l": "Ctrl+Shift+L", "e": "Ctrl+Shift+E"}
    for m in re.finditer(r"e\.ctrlKey(?: && e\.shiftKey)? && (?:k|e\.key) === '([^']+)'\) \{ e\.preventDefault\(\); ([^;}]+)", js):
        found.append({"id": "key:" + keys.get(m.group(1), m.group(1)), "name": keys.get(m.group(1), "Ctrl+" + m.group(1)), "kind": "feature",
                      "synonyms": ["shortcut", "keyboard"], "path": ["Keyboard"], "purpose": "Shortcut: " + m.group(2).strip()[:80]})
    return found


def _values(K):
    s = K.settings()
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "image"))
        import studio
        st = studio.settings()
    except Exception:
        st = {}
    snap = {}
    try:
        snap = K.snapshot()
    except Exception:
        pass
    model = snap.get("model") or s.get("default_model")
    lab = K.MODEL_LABELS.get(model, (model, "", "", False, None)) if model else ("", "", "", False, None)
    return s, st, snap, {"chat_model": "%s (%s)" % (K.names.label(model), model) if model else "none loaded", "chat_uncensored": bool(lab[3]),
                         "mode": snap.get("mode"), "executive_left": snap.get("executive_left"), "health": snap.get("health"),
                         "chat_harness": s.get("default_harness"), "chat_kind": "per chat", "nvidia": "see ⚙ Settings → NVIDIA AI setting"}


def _value(ref, s, st, live):
    if not isinstance(ref, str) or not ref.startswith("@"):
        return ref
    ref = ref[1:]
    if ref.startswith("settings."):
        return s.get(ref[9:])
    if ref.startswith("studio."):
        return st.get(ref[7:])
    return live.get(ref)


def build(K):
    cur = json.loads(_read(CURATED) or '{"features": []}')["features"]
    s, st, snap, live = _values(K)
    out, seen_sel, seen_ids = [], set(), set()
    used = {f.get("value", "")[10:] for f in cur if str(f.get("value", "")).startswith("@settings.")}
    off = set(K.ui_off())
    here = lambda f: not (off & {NEEDS.get(f["id"]), NEEDS.get(str((f.get("ui") or {}).get("tab"))), NEEDS.get(str((f.get("ui") or {}).get("dialog")))})
    for f in filter(here, cur):
        f = hardware.words(f)
        f["value"] = _value(f.get("value"), s, st, live)
        out.append(f)
        seen_ids.add(f["id"])
        if f.get("ui", {}).get("sel"):
            seen_sel.add(f["ui"]["sel"])
        if f.get("ui", {}).get("tab"):
            seen_sel.add("[data-tab=%s]" % f["ui"]["tab"])
    cur_names = {f["name"].lower() for f in out}
    for f in _discover():
        if f.get("sel") in seen_sel or f["id"] in seen_ids or f["name"].lower() in cur_names or not here(f) or off and re.search("|".join(NEEDS_WORD[x] for x in NEEDS_WORD if x in off) or "$^", json.dumps(f)):
            continue
        f.pop("sel", None)
        f.setdefault("synonyms", [f["name"].lower()])
        f.setdefault("path", [])
        f["auto"] = True  # found in the page, no hand-written words yet
        out.append(f)
        seen_ids.add(f["id"])
    called = {m["id"]: m["label"] for m in K.models()}        # asked once, not three times per model
    for mid, lab in K.MODEL_LABELS.items():
        name = called.get(mid) or lab[0]
        out.append({"id": "model:" + mid, "name": name, "kind": "setting", "synonyms": [mid, lab[0].lower(), name.lower()] + (["uncensored"] if lab[3] else []),
                    "path": ["Header", "model picker", name], "purpose": lab[1], "value": {"group": lab[2], "uncensored": lab[3], "write_tps": lab[4]},
                    "under_hood": "models.ini preset [%s]" % mid, "ui": {"sel": "#model"}, "related": ["model-picker"]})
    for k, v in s.items():
        if k not in used and k not in ("hard_ask_patterns",):
            out.append({"id": "setting:" + k, "name": k.replace("_", " "), "kind": "setting", "synonyms": [k, k.replace("_", " ")], "path": ["⚙ Settings"],
                        "purpose": "", "value": v, "under_hood": os.path.join(K.CFG, "settings.json") + " " + k, "auto": True})
    return {"version": version(), "count": len(out), "features": out}


def find(K, fid):
    for f in build(K)["features"]:
        if f["id"] == fid:
            return f
    return None

# the same three on the first install, where there is no setup program: the button starts a sentence in a chat (web/setup_here.js)
HERE_TOO = {"add-model": {"what": "Finds a model that suits this PC and sets it up for you.", "how": ["Open Settings, the gear at the top right.", "Click Add features.", "Finish the sentence and send it."]},
            "add-features": {}, "setup-again": {"what": "Add a model, see the model list, choose folders, pick a theme."}}


SIDEKICK = " Sidekick: only a small, light model is loaded. It stays in the background, whatever you\u2019re doing, and is there when you ask it something. You can type to it, or talk to it if voice is set up. For big jobs, take AI or Shared."


def priority_here(e, info, side):
    """The Help entry about Priority: the general words stay, behind them comes what this PC really does. info = modes.info() or None, side = is there a Sidekick here?"""
    e = dict(e)
    if info:
        e["what"] += " On this PC: " + ("; ".join(n + ": " + info["say"][m] for m, n, there in (("desk", "Shared", info.get("shared", True)), ("game", "Sidekick", side)) if there and info["say"].get(m)) if info["on"] else info["why"])
    if not side:
        e.update(name="Priority: AI or Shared", how=["Click AI or Shared at the top."], what=e["what"].replace(SIDEKICK, ""))
    return e


def help_page(K):
    """GET /api/help: the texts of the Help inside the app (help.json), one entry per function of the application, only what this PC has.
    After them everything else the old list knows: makers, modes, a companion. {"entries": [...]}"""
    P = sys.modules.get("places")
    mine = getattr(P, "mine", True)
    own = [e for e in json.loads(_read(os.path.join(HERE, "help.json")) or "[]") if not (mine and e.get("need") == "package" and e["id"] not in HERE_TOO)]
    own = [dict(e, **HERE_TOO[e["id"]]) if mine and e["id"] in HERE_TOO else e for e in own]
    try:
        own = [priority_here(e, None if mine else __import__("modes").info(), "game" not in K.ui_off()) if e["id"] == "priority" else e for e in own]
    except Exception:          # the general words are true everywhere
        pass
    said = {"model-picker", "uncensored", "chat-kind", "thinking", "stats", "kill", "theme", "settings", "default-model", "auto-compact", "context-bar", "workspace", "blocked-paths", "edit-models",
            "tools-mcp", "skills", "new-chat", "search-chats", "projects", "private", "compare", "export", "attach", "message-box", "stop", "palette", "preview", "explain", "ideas", "jobs", "hide-panel", "tray", "auto-refresh",
            "under-hood", "undo-restore", "help-panel", "tool-switches", "clear-preview", "mid-task", "health", "always-ask", "full-control", "desk", "status-board", "status-line", "parked-models"}
    more = []
    for f in build(K)["features"] if own else []:
        if f.get("auto") or f["id"] in said or f["id"].startswith(("model:", "setting:", "cmd:", "key:", "ui:", "ctl:")):
            continue
        u = f.get("ui") or {}
        at = {k: u[k] for k in ("tab", "dialog", "call") if u.get(k)}
        at["s"] = [x for x in (u.get("sel"), u.get("tab") and "[data-tab=%s]" % u["tab"], u.get("dialog") and "#dialog-body h3") if x]
        more.append({"id": "old-" + f["id"], "g": "More", "name": f["name"], "what": f.get("purpose") or "", "say": f.get("synonyms") or [], "how": [str(x) for x in f.get("path") or []] or ["Open it."], "ui": at if at["s"] else {}})
    try:
        import knowhow
        more += knowhow.pages() if own else []
    except Exception:          # the Help never stays empty because of one text
        pass
    return {"entries": own + more}
