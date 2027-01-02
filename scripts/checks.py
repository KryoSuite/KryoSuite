# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks that the build and the tests share."""
import hashlib, json, os, re, sys


def section(text, version):
    """What the changelog says about one version, None = nothing."""
    m = re.search(r"^## \[%s\][^\n]*\n(.*?)(?=^## |\Z)" % re.escape(version), text, re.S | re.M)
    return m[1].strip() if m else None


def notes(root, version, checksum, name):
    """The text of a release on GitHub, always in the same form."""
    t = open(os.path.join(root, "CHANGELOG.md"), encoding="utf-8").read(); s = section(t, version) or section(t, "Unreleased") or ""
    part = {k: [l for l in b.split("\n") if l.startswith("- ")] for k, b in re.findall(r"^### ([^\n]+)\n(.*?)(?=^### |\Z)", s + "\n", re.S | re.M)}
    intro = s.split("### ")[0].strip(); out, about = [], []; since = ""
    if intro:        # a version with a few words of its own is one for newcomers: what KryoSuite is stands there, too, and the long lists are folded. The news come first: the small update window takes its words from the top
        front = open(os.path.join(root, "README.md"), encoding="utf-8").read(); what = re.search(r"^## What it does\n(.*?)(?=^## |\Z)", front, re.S | re.M)
        out = [intro, ""]; about = ["## What KryoSuite is", "", "An AI that runs on your own Windows PC, without an account.", ""] + [l for l in (what[1] if what else "").split("\n") if l.startswith("- ")][:6] + ["", "What it needs and what isn't finished: [the front page](../../blob/v%s/README.md)." % version, ""]
        older = re.findall(r"^## \[(\d+\.\d+\.\d+)\]", t.split("## [%s]" % version, 1)[-1], re.M); since = " since " + older[0] if older else ""
    for title, keys in (("Security", ("Security",)), ("New" + since if since else "Highlights", ("Added", "Changed")), ("Fixed" + since, ("Fixed",)), ("Removed" + since, ("Removed",))):
        got = [l for k in keys for l in part.get(k, [])]
        if got and (since or len(got) > 12) and title != "Security": out += ["<details><summary>%s (%d)</summary>" % (title, len(got)), ""] + got + ["", "</details>", ""]
        elif got: out += ["## " + title, ""] + got + [""]
    out += about + ["## Known issues", ""] + part.get("Known issues", []) + ["- This release is not signed. Windows can warn, and a virus scanner can report the window program. What to do: [docs/install.md](../../blob/v%s/docs/install.md)." % version, "- More: [docs/troubleshooting.md](../../blob/v%s/docs/troubleshooting.md)." % version, "",
            "## Install", "", "1. Download `%s` below." % name, "2. Double-click it, choose a folder, click **Install**. For an update choose the same folder as before; chats and models stay.", "", "[Code signing policy](../../blob/v%s/docs/code-signing-policy.md)" % version, "", "## License and source code", "", "KryoSuite is free software: GPL-3.0-or-later, with an additional permission for a few Microsoft files, see [LICENSE-NOTICE.md](../../blob/v%s/LICENSE-NOTICE.md). The source code of exactly this version is below, under \"Source code (zip)\"." % version, "", "## Checksums", "", "```", "%s  %s" % (checksum, name), "```", ""]
    return "\n".join(out)


def package(f):
    """Does the package fit together? f = {place: bytes or path}. -> [what is wrong]"""
    bad = []; at = lambda d: {k[len(d):-3].lower() for k in f if k.startswith(d) and k.endswith(".py") and "/" not in k[len(d):]}
    home, first, own = at("app/home/"), at("setup/"), {n.lower() for n in sys.stdlib_module_names}
    bad += ["%s.py is in both app/home and setup" % n for n in sorted(home & first)] + ["%s.py has the name of a part of Python" % n for n in sorted((home | first) & own)]
    v = f["setup/features_offers.json"]; d = json.loads((v if isinstance(v, bytes) else open(v, "rb").read()).decode("utf-8-sig")); low = {k.lower() for k in f}; low |= {k[:i] for k in list(low) for i, c in enumerate(k) if c == "/"}
    ship = {i: p["ship"].strip("/") for i, p in d["parts"].items() if isinstance(p, dict) and p.get("ship")}
    bad += ["part %s: the folder %s isn't packed" % (i, s) for i, s in ship.items() if s.lower() not in low]
    def walk(x, who):
        if isinstance(x, dict): [walk(y, who) for y in x.values()]
        elif isinstance(x, list): [walk(y, who) for y in x]
        elif isinstance(x, str):
            for root, rest in re.findall(r"\{(part:[^{}]+|app|root)\}((?:[\\/]+[\w.+-]+)*)", x):
                rest = re.sub(r"[\\/]+", "/", rest); top = {"app": "app/home", "root": ""}.get(root, ship.get(root[5:]))
                if root.startswith("part:") and root[5:] not in d["parts"]: bad.append("%s names the part %s, which isn't in the list" % (who, root[5:]))
                if top is not None and rest and (top + rest).strip("/").lower() not in low: bad.append("%s names %s, which isn't packed" % (who, (top + rest).strip("/")))
    for o in d["features"]:
        walk(o, "offer " + str(o.get("id")))
        bad += ["offer %s needs the part %s, which isn't in the list" % (o.get("id"), q) for w in o.get("ways", []) for q in w.get("parts", []) if q not in d["parts"]]
    walk(d["parts"], "a part"); return sorted(set(bad))


FIND = {"a fixed folder of one PC": r"\b[cd]:[\\/]{1,2}(?:ai|dev)\b(?![\\/]{1,2}my-app)", "a user folder": r"[a-z]:[\\/]+users[\\/]+(?!default\b|public\b|all users\b|x\b|you\b|name\b|\.\.\.|<|%|\||\"|'|\(|\[|\{|\\)[\w. -]+",
        "a mail address": r"(?<![\w/@.])[\w.+-]{1,64}@(?!playwright\b|latest\b|opencode\b)[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?!js\b|css\b|py\b|json\b)[a-z]{2,24}\b",
        "a key or token": r"\b(?:sk-[A-Za-z0-9_-]{16,}|hf_[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16})|-----BEGIN [A-Z ]*PRIVATE KEY"}


def clean(root, find=None, skip=re.compile(r"(^|/)(licenses/|LICENSE|three-kit|model-viewer|fonts/)")):
    """Things that must not be in a public folder. Says the file, the line and the kind, never the thing itself."""
    bad = []
    for d, ds, fs in os.walk(root):
        ds[:] = [x for x in ds if x not in (".git", ".cache", "out", "__pycache__")]
        for x in fs:
            p = os.path.join(d, x); rel = os.path.relpath(p, root).replace("\\", "/"); n = os.path.getsize(p)
            if n > 50e6: bad.append("%s: %.0f MB, too big for this page" % (rel, n / 1e6))
            if re.search(r"\.(exe|dll|gguf|safetensors|pt|pth|zip|whl|nupkg|7z|db|sqlite)$|(^|/)(owner|kryosuite)\.json$", x, re.I): bad.append(rel + ": this kind of file doesn't belong here")
            if skip.search(rel) or n > 50e6: continue
            b = open(p, "rb").read(); t = b.decode("utf-8", "replace") if b"\0" not in b[:4000] else b.decode("latin-1") + b.decode("utf-16-le", "replace")
            for what, rx in {**FIND, **(find or {})}.items():
                if b"\0" in b[:4000] and what in FIND and what != "a user folder": continue      # pictures and fonts: chance hits only
                bad += ["%s:%d: %s" % (rel, t.count("\n", 0, m.start()) + 1, what) for m in list(re.finditer(rx, t, re.I))[:20]]
    return bad


def release(root):
    """Is everything there that every release needs? -> [what is missing]"""
    rd = lambda *p: open(os.path.join(root, *p), encoding="utf-8").read(); bad = []; v = rd("VERSION").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", v): bad.append("VERSION isn't a number like 0.2.23")
    t = rd("CHANGELOG.md"); m = re.search(r"^## \[%s\] - \d{4}-\d\d-\d\d$" % re.escape(v), t, re.M)
    if not m: bad.append("CHANGELOG.md has no part [%s] with a date" % v)
    elif re.search(r"^## \[\d", t, re.M).start() != m.start(): bad.append("[%s] isn't the newest part of CHANGELOG.md" % v)
    if m and not section(t, v): bad.append("the part [%s] of CHANGELOG.md is empty" % v)
    for f in ("README.md", "LICENSE", "THIRD_PARTY_NOTICES.md", "PRIVACY.md", "SECURITY.md", "SUPPORT.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "docs/install.md", "docs/build.md", "docs/code-signing-policy.md", "docs/my-choices.md"):
        if not os.path.isfile(os.path.join(root, *f.split("/"))): bad.append(f + " is missing")
    if "New in %s" % v not in rd("docs", "my-choices.md"): bad.append("docs/my-choices.md says nothing about %s" % v)
    if hashlib.sha256(rd("LICENSE").replace("\r\n", "\n").encode()).hexdigest() != "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986": bad.append("LICENSE isn't the unchanged GPL-3.0 text")
    if "section 7" not in rd("LICENSE-NOTICE.md"): bad.append("LICENSE-NOTICE.md doesn't have the additional permission")
    for f in ("README.md", "CONTRIBUTING.md", "LICENSE-NOTICE.md", "docs/license-and-thanks.md"):
        if re.search(r"(?i)private test version|invited testers|don't pass it on", rd(f)): bad.append(f + " still says that this is a private test version")
    listed = rd("THIRD_PARTY_NOTICES.md")
    for p in json.loads(rd("src", "setup", "features_offers.json").lstrip("\ufeff"))["parts"].values():
        if p.get("license") != "KryoSuite" and re.sub(r"\s+", " ", p.get("name", "")).replace("|", "/") not in listed: bad.append("THIRD_PARTY_NOTICES.md doesn't name: " + p.get("name", "?"))
    return bad
