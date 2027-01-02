# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# features_guide.py - writes HOW-TO-CHANGE-ANYTHING.md (+ .html) from KryoSuite's live feature map.
# Rebuilt automatically when the map changes (local_api watch_features) and on KryoSuite start..
import html, os, re, time
import places

OUT_MD = places.at("HOW-TO-CHANGE-ANYTHING.md")
OUT_HTML = places.at("HOW-TO-CHANGE-ANYTHING.html")

GROUPS = [
    ("Models & speed", ["model-picker", "default-model", "thinking", "chat-kind", "auto-compact", "context-bar", "stats", "model:"]),
    ("Uncensored / Stock switches", ["uncensored", "freedom", "picture-words", "picture-reader", "picture-helper", "video-reader", "painter"]),
    ("Pictures & video", ["pictures-video", "picture-engine", "picture-speed", "video-engine", "video-seconds", "gallery", "preview"]),
    ("Harness (KryoSuite / Claude Code / OpenCode)", ["harness", "default-harness"]),
    ("Priority (AI / Shared / Sidekick) and Kill", ["mode-work", "mode-desk", "mode-game", "kill"]),
    ("Full control & PC-safety guards", ["full-control", "blocked-paths", "workspace"]),
    ("PC control & browser", ["tool-switches", "pc-control", "browser", "keepmodel"]),
    ("NVIDIA setting & undo", ["nvidia-setting"]),
    ("Editing models / presets (with backups)", ["edit-models", "tools-mcp", "skills"]),
    ("Undo / restore", ["undo-restore"]),
    ("Everything else in the window", ["settings", "new-chat", "search-chats", "projects", "private", "compare", "export", "attach", "message-box", "stop",
                                       "palette", "explain", "ideas", "jobs", "hide-panel", "theme", "tray", "auto-refresh", "help-panel", "cmd:", "key:"]),
    ("Under the hood (the files, for the brave)", ["under-hood", "setting:", "ctl:", "ui:"]),
]

WHERE = {"Header": "Look at the **header**, the rows at the very top of KryoSuite.", "Tool row": "Look at the **tool row**, right above the messages.",
         "Side panel": "Look at the **side panel** on the right (press Ctrl+\\ if it is hidden).", "Left side": "Look at the **left side** list.",
         "Message box": "Click in the **message box** at the bottom.", "⚙ Settings": "Click the **⚙ gear** at the top right (or press Ctrl+,).",
         "Palette (Ctrl+K)": "Press **Ctrl+K** to open the command list.", "Keyboard": "Use the keyboard:", "Windows taskbar": "Look at the **Windows taskbar** by the clock."}
WHERE.update({"Top bar": WHERE["Header"], "Chat header": WHERE["Tool row"], "Right panel": WHERE["Side panel"]})      # older entries


def group_of(f):
    for g, keys in GROUPS:
        for k in keys:
            if f["id"] == k or (k.endswith(":") and f["id"].startswith(k)):
                return g
    return "Everything else in the window"


def steps(f):
    path = [p for p in (f.get("path") or []) if p]
    out = []
    for i, p in enumerate(path):
        last = i == len(path) - 1
        if p in WHERE:
            out.append(WHERE[p])
        elif p.startswith("type "):
            out.append("Type **%s** and press Enter." % p[5:])
        elif p.startswith("(") or ":\\" in p:
            out.append("Open the folder / file: `%s`" % p.strip("()"))
        elif last and f.get("kind") == "setting":
            out.append("Find **%s** and change it to what you want." % p)
        else:
            out.append("Click **%s**." % p)
    if f.get("kind") == "setting" and path and path[0] == "⚙ Settings":
        out.append("Click **Save**.")
    return out


def item_md(f):
    lines = ["### %s" % f["name"], "", "**What it does:** %s" % (f.get("purpose") or "-")]
    if f.get("value") not in (None, "", {}, []):
        v = {True: "Yes", False: "No"}.get(f["value"], f["value"]) if isinstance(f["value"], bool) else f["value"]
        lines.append("**Right now:** `%s`" % (v if not isinstance(v, dict) else ", ".join("%s=%s" % kv for kv in v.items())))
    st = steps(f)
    if st:
        lines += ["", "**Steps:**"] + ["%d. %s" % (i + 1, s) for i, s in enumerate(st)]
    lines += ["", "**How to undo:** %s" % (f.get("undo") or ("Change it back the same way." if f.get("kind") == "setting" else "Nothing to undo."))]
    fx = f.get("fixes") or []
    if fx:
        lines += ["", "**If it goes wrong:**"] + ["- %s → %s" % (x["problem"], x["fix"]) for x in fx]
    if f.get("under_hood"):
        lines += ["", "<sub>Under the hood: %s</sub>" % f["under_hood"]]
    if f.get("synonyms"):
        lines += ["<sub>Also called: %s</sub>" % ", ".join(f["synonyms"][:8])]
    return "\n".join(lines)


def build_md(fmap):
    feats = fmap["features"]
    grouped = {g: [] for g, _ in GROUPS}
    for f in feats:
        grouped.setdefault(group_of(f), []).append(f)
    md = ["# How to change anything in KryoSuite", "",
          "_Made automatically from KryoSuite itself on %s (map version %s). It rebuilds itself whenever KryoSuite changes._" % (time.strftime("%d %b %Y %H:%M"), fmap["version"]), "",
          "## Start here", "",
          "- Almost everything is in 3 places: the **header** at the very top (model, method, priority, Kill), the **⚙ gear** (Settings), and the **right side panel** (Preview, Gallery, Jobs, Help).",
          "- In KryoSuite, open **Help** in the right panel, type what you want, and press **Show me where**: it opens the right spot and makes it glow. Where it fits, a picture shows the row it is in, with the place marked.",
          "- Every change Claude makes is backed up in `%s` and written down in `%s` with how to undo it." % (places.at("backups"), places.at("setup-log.txt")), "",
          "## Which switch do I want?", "", "| I want to... | Use this |", "|---|---|",
          "| answer with no filter | 🔓 model in the model picker + No watering down = On |",
          "| pictures to match my exact words | Your words = Exact |",
          "| pictures/video with no filter on the words | Picture reader / Video reader = 🔓 Heretic |",
          "| more detail added to my picture prompt | Pictures - prompt helper = 🔓 Heretic |",
          "| faster answers | a smaller model, or one marked \"faster\" in the list; Think = low |",
          "| smarter answers | a bigger model (click its name to see what it is best at); Think = high |",
          "| get the graphics card and memory back, for example for a game | Free up my PC |", *(["| play %s with a light assistant beside it | Priority: Sidekick |" % places.get("game")["name"]] if places.get("game") else []), "| leave more room for other programs while the AI works | Priority: Shared |",
          "| stop everything now | Kill everything |", "| a chat to do every step without asking | Full control (the red button at the top) |",
          "| AI to use my mouse/keyboard | PC control tick box |", "| undo something | Undo / restore section |", ""]
    for g, _ in GROUPS:
        items = grouped.get(g) or []
        if not items:
            continue
        md += ["## %s" % g, ""]
        for f in items:
            md += [item_md(f), "", "---", ""]
    return "\n".join(md)


def md_to_html(md):
    out, in_list, in_ol, in_table = [], False, False, False
    def inline(s):
        s = html.escape(s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
        s = re.sub(r"_(.+?)_$", r"<i>\1</i>", s)
        return s.replace("&lt;sub&gt;", "<sub>").replace("&lt;/sub&gt;", "</sub>")
    for line in md.splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if set("".join(cells)) <= set("-"):
                continue
            if not in_table:
                out.append("<table>"); in_table = True
            out.append("<tr>" + "".join("<td>%s</td>" % inline(c) for c in cells) + "</tr>"); continue
        if in_table:
            out.append("</table>"); in_table = False
        m = re.match(r"^(\d+)\. (.*)", line)
        if m:
            if not in_ol:
                out.append("<ol>"); in_ol = True
            out.append("<li>%s</li>" % inline(m.group(2))); continue
        if in_ol:
            out.append("</ol>"); in_ol = False
        if line.startswith("- "):
            if not in_list:
                out.append("<ul>"); in_list = True
            out.append("<li>%s</li>" % inline(line[2:])); continue
        if in_list:
            out.append("</ul>"); in_list = False
        if line.startswith("### "):
            out.append('<h3 id="%s">%s</h3>' % (re.sub(r"\W+", "-", line[4:].lower()), inline(line[4:])))
        elif line.startswith("## "):
            out.append("<h2>%s</h2>" % inline(line[3:]))
        elif line.startswith("# "):
            out.append("<h1>%s</h1>" % inline(line[2:]))
        elif line == "---":
            out.append("<hr>")
        elif line.strip():
            out.append("<p>%s</p>" % inline(line))
    css = ("body{font:16px/1.55 Segoe UI,sans-serif;max-width:900px;margin:30px auto;padding:0 20px;background:#11151c;color:#e6edf3}"
           "h1,h2{color:#7cc8ff}h2{border-bottom:1px solid #2a3340;padding-bottom:4px;margin-top:40px}h3{color:#bfe3ff;margin-bottom:4px}"
           "code{background:#1d2430;padding:1px 5px;border-radius:4px}table{border-collapse:collapse}td{border:1px solid #2a3340;padding:6px 10px}"
           "sub{color:#8b98a8}hr{border:0;border-top:1px solid #222a35}#q{position:sticky;top:0;width:100%;padding:10px;font-size:16px;"
           "background:#1d2430;color:#fff;border:1px solid #3a4656;border-radius:6px}")
    js = ("<script>q.oninput=()=>{const v=q.value.toLowerCase();document.querySelectorAll('h3').forEach(h=>{let e=h,s=[h];"
          "while((e=e.nextElementSibling)&&e.tagName!=='HR'&&e.tagName!=='H3'&&e.tagName!=='H2')s.push(e);"
          "const t=s.map(x=>x.textContent).join(' ').toLowerCase();s.forEach(x=>x.style.display=!v||t.includes(v)?'':'none');});};</script>")
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'><title>How to change anything in KryoSuite</title><style>%s</style></head><body>"
            "<input id='q' placeholder='Type what you want to change (e.g. uncensored, speed, video length)'>%s%s</body></html>") % (css, "\n".join(out), js)


def write(K):
    import features
    fmap = features.build(K)
    md = build_md(fmap)
    for p, text in ((OUT_MD, md), (OUT_HTML, md_to_html(md))):
        tmp = p + ".tmp"
        open(tmp, "w", encoding="utf-8").write(text)
        os.replace(tmp, p)
    return fmap["version"]
