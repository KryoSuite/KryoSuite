# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bleeding-edge radar ("I want the app to be on the bleeding edge of everything all the time").

Reads the same public feeds AI news channels draw from, straight at the source, so KryoSuite sees releases the
day they land instead of a week later in a video:
  - Hugging Face trending models (+ trending GGUF builds)   https://huggingface.co/api/models
  - Hugging Face Daily Papers (community-upvoted)            https://huggingface.co/api/daily_papers
  - GitHub: new fast-rising AI repos this week                https://api.github.com/search/repositories
  - GitHub releases of the engines this PC runs (llama.cpp, ComfyUI)

PRIVACY: requests are plain public GETs with a generic user agent. Nothing about this PC, its chats, files, prompts or
projects is sent. Results are stored in HOME\\data\\radar.json and only read locally.
"""
import datetime, json, os, re, threading, urllib.request
import hardware, places

UA = {"User-Agent": "KryoSuite-radar/1.0", "Accept": "application/json"}
MODELS_DIR = places.at("models")
ENGINES = [("llama.cpp", "ggml-org/llama.cpp"), ("ComfyUI", "comfyanonymous/ComfyUI")]
# What this PC's owner actually uses -> relevance. Kept as data so it can grow without code changes.
INTEREST = {
    "chat / agent model": r"instruct|chat|agent|coder|reason|conversational|text-generation|image-text-to-text",
    "runs here (GGUF)": r"gguf|llama\.cpp",
    "3D / CAD / printing": r"\b3d\b|cad|mesh|gaussian|splat|blender|sculpt|print",
    "pictures": r"text-to-image|image-to-image|image edit|diffusion|flux|qwen-image|comfy",
    "video": r"text-to-video|image-to-video|video",
    "voice / music": r"text-to-speech|tts|speech|voice|audio|music|asr|whisper|duplex|stem|separation",
    "uncensored": r"uncensored|abliterat|heretic|unbound",
}
_lock = threading.Lock()


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _tags(text):
    t = text.lower()
    return [k for k, rx in INTEREST.items() if re.search(rx, t)]


def _have():
    try:
        return [n.lower() for n in os.listdir(MODELS_DIR)]
    except OSError:
        return []


def _on_pc(model_id, have):
    base = model_id.split("/")[-1].lower()
    stem = re.sub(r"[-_](gguf|instruct|preview|it|base|hf)$", "", base)
    stem = re.sub(r"[-_]?\d+(\.\d+)?b([-_]a\d+(\.\d+)?b)?.*$", "", stem) or stem
    return any(stem and stem[:10] in h.replace("_", "-") for h in have)


def _size_b(name):
    """Parameters in billions read from the name (e.g. 95B-A7B -> (95, 7)); None if not stated."""
    m = re.search(r"(\d+(?:\.\d+)?)b(?:[-_]a(\d+(?:\.\d+)?)b)?", name.lower())
    return (float(m.group(1)), float(m.group(2)) if m.group(2) else None) if m else (None, None)


def family(name):
    """'Huihui-Qwen4-35B-A3B-abliterated-GGUF' -> 'qwen4-35b-a3b' so rebuilds of one model group together."""
    toks = re.split(r"[-_ ]+", name.split("/")[-1].lower())
    for i, t in enumerate(toks):
        if re.fullmatch(r"\d+(\.\d+)?b", t):
            j = i - 1
            while j > 0 and re.fullmatch(r"v?\d+(\.\d+)?", toks[j]):
                j -= 1
            act = toks[i + 1] if i + 1 < len(toks) and re.fullmatch(r"a\d+(\.\d+)?b", toks[i + 1]) else ""
            return "-".join(toks[max(j, 0):i + 1] + ([act] if act else []))
    base = name.split("/")[-1].lower()
    return re.sub(r"[-_](uncensored|abliterated|heretic|unbound|gguf|gsq|rco|ud|i1|mlx|awq|fp8|int4)(?=[-_]|$)", "", base)


def fit_note(name):
    """Plain guess of whether it runs on this PC's cards and RAM (about 4.5 bits a weight)."""
    vram = max(0, hardware.card_gb() - 2)
    ram = hardware.ram_gb() * 50 / 64
    total, active = _size_b(name)
    if not total:
        return ""
    gb = total * 0.6
    if gb <= vram:
        return "fits on the graphics card" + ("s" if len(hardware.rows()) > 1 else "")
    if active and gb <= vram + ram:
        return "fits using RAM too (only %gB work at a time, so still quick)" % active
    if gb <= vram + ram:
        return "fits using RAM too (slow: every part works at once)"
    return "too big for this PC"


def scan():
    have, out, errs = _have(), [], []
    now = datetime.datetime.utcnow()
    def add(kind, title, url, when, why, extra=None):
        tags = _tags(title + " " + why)
        item = {"kind": kind, "title": title, "url": url, "when": when, "why": why[:240], "tags": tags,
                "fit": fit_note(title) if kind == "model" else "", "on_pc": kind == "model" and _on_pc(title, have)}
        item.update(extra or {})
        out.append(item)
    try:
        seen = set()
        for q in ("sort=trendingScore&limit=40", "sort=trendingScore&limit=30&filter=gguf"):
            for m in _get("https://huggingface.co/api/models?" + q):
                if m["id"] in seen:
                    continue
                seen.add(m["id"])
                add("model", m["id"], "https://huggingface.co/" + m["id"], (m.get("createdAt") or "")[:10],
                    " ".join([m.get("pipeline_tag") or ""] + [t for t in m.get("tags", []) if not re.match(r"^[a-z]{2}$|region:|license:|endpoints|autotrain|eval-results", t)]),
                    {"score": m.get("trendingScore", 0), "license": next((t[8:] for t in m.get("tags", []) if t.startswith("license:")), "")})
    except Exception as e:
        errs.append("Hugging Face models: %s" % e)
    try:
        for p in _get("https://huggingface.co/api/daily_papers?limit=25"):
            pp = p.get("paper", {})
            add("paper", pp.get("title", "").strip(), "https://huggingface.co/papers/" + pp.get("id", ""), (p.get("publishedAt") or "")[:10],
                (pp.get("ai_summary") or pp.get("summary") or "")[:400], {"score": pp.get("upvotes", 0)})
    except Exception as e:
        errs.append("Daily papers: %s" % e)
    try:
        since = (now - datetime.timedelta(days=7)).strftime("%Y-%m-%d")
        q = "https://api.github.com/search/repositories?sort=stars&order=desc&per_page=25&q=created:%3E" + since + "+stars:%3E200"
        for r in _get(q).get("items", []):
            if re.search(r"\d{2,}$", r["owner"]["login"]) or not r.get("description") or re.search(r"(?i)generator|nsfw|waifu|futa|hentai|free-?download|crack", r["full_name"]):
                continue  # throw-away accounts / no description: almost always spam or malware lures, never worth their time
            add("repo", r["full_name"], r["html_url"], (r.get("created_at") or "")[:10], (r.get("description") or "") + " " + " ".join(r.get("topics", [])),
                {"score": r.get("stargazers_count", 0), "license": ((r.get("license") or {}).get("spdx_id") or "")})
    except Exception as e:
        errs.append("GitHub new repos: %s" % e)
    for name, repo in ENGINES:
        try:
            r = _get("https://api.github.com/repos/%s/releases/latest" % repo)
            add("engine", "%s %s" % (name, r.get("tag_name", "")), r.get("html_url", ""), (r.get("published_at") or "")[:10], (r.get("name") or "") + " " + (r.get("body") or "")[:200], {"score": 0})
        except Exception as e:
            errs.append("%s release: %s" % (name, e))
    # one line per model family: 9 uncensored rebuilds of the same model are one news item ("+8 other builds")
    fam = {}
    for i in out:
        if i["kind"] != "model":
            continue
        #: uncensored is the goal, so an uncensored build always
        # gets its own line, and the official build never hides it. Only repeat builds of the same kind (official/uncensored) group.
        k = family(i["title"]) + ("|unc" if "uncensored" in i["tags"] else "")
        if k in fam:
            fam[k]["builds"] = fam[k].get("builds", 1) + 1; i["dup"] = True
        else:
            fam[k] = i
    out = [i for i in out if not i.get("dup")]
    for i in out:  # relevance: what they uses first, then popularity
        i["rel"] = len(i["tags"]) + (2 if "runs here (GGUF)" in i["tags"] else 0) + (4 if i["kind"] == "engine" else 0) + (3 if "uncensored" in i["tags"] else 0) - (2 if i.get("on_pc") else 0) - (3 if i.get("fit") == "too big for this PC" else 0)
    out.sort(key=lambda i: (-i["rel"], -(i.get("score") or 0)))
    return {"checked": now.strftime("%Y-%m-%dT%H:%MZ"), "items": out, "errors": errs}


def path(home):
    return os.path.join(home, "data", "radar.json")


def load(home):
    try:
        with open(path(home), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"checked": "", "items": [], "errors": [], "seen": []}


def refresh(home):
    with _lock:
        old = load(home)
        new = scan()
        if not new["items"] and old.get("items"):
            old["errors"] = new["errors"]
            return old
        prev = set(old.get("known", []))
        for i in new["items"]:
            i["new"] = bool(prev) and i["url"] not in prev
        new["known"] = sorted(prev | {i["url"] for i in new["items"]})[-3000:]
        new["seen"] = old.get("seen", [])
        tmp = path(home) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(new, f, ensure_ascii=False)
        os.replace(tmp, path(home))
        return new


def mark_seen(home, url):
    with _lock:
        d = load(home)
        d["seen"] = (d.get("seen", []) + [url])[-2000:]
        with open(path(home), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)


def brief(item):
    """Job text for 'Check it for me': research + fit test, asks before any download."""
    return (("Bleeding-edge check: %s (%s)\n%s\n\n"
            "1. Research it properly: the official page plus at least 3 independent community reports (forums, GitHub issues, benchmarks). Note what is new compared with what this PC already has (" + places.at("models").replace("%", "%%") + ", " + places.at("stack", "models.ini").replace("%", "%%") + ").\n"
            "2. Say in plain words what it would do for the owner here, and whether it fits the %s%s. Quality rule: under 5%% loss keeps, 5-10%% depends, over 10%% is out. Speed: under 20 tok/s unusable.\n"
            "3. Check the license (personal use vs release) and that it runs fully offline with no account or telemetry.\n"
            "3b. The owner's goal is freedom: for chat/agent models, also find the best uncensored build (abliterated/heretic/unbound/RCO) and compare it with the official one on quality and speed.\n"
            "4. Use web_search and read_page for all of this, never a browser. Name only pages you have really read.\n"
            "5. Say your verdict first. Only if it is worth having here: call plan ONCE with the download (exact address, where it goes) and whatever else would be done, so the owner decides on one card. Download nothing before that.\n"
            "Generic web research only; never send anything about this PC's chats or files.") % (item.get("title"), item.get("url"), item.get("why", ""), hardware.pc_text(), " (%s first)" % hardware.small() if hardware.side() is not None else ""))
