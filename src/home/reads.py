# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
""""I just needed it to gather information about the pc". Looking never asks.
  command(text)   True = this PowerShell line clearly only reads. Not "nothing bad was found", but the other way round: every single piece has one of the few forms below. Anything else is False, and then it asks as before.
  tool(name)      True = a tool that only looks.
It decides nothing about blocked folders or KryoSuite's own chats and keys: those are looked at as well."""
import re

WHY = "only reads"
TOOLS = {"read_file", "list_dir", "search_files", "web_search", "find_photos", "ai_status", "recall_chats", "view_image", "list_voices", "screenshot", "zoom", "cursor_position"}
# the beginning of a line: these read something, and nothing else
FIRST = set("get-computerinfo get-ciminstance get-process get-service get-psdrive get-volume get-disk get-physicaldisk get-pnpdevice get-childitem get-item get-content get-date get-location test-path dir ls gci gi cat gc type ps gsv gdr pwd".split())
# behind a | : these only sort out and show what came before
NEXT = {"select-object": "s", "select": "s", "sort-object": "s", "sort": "s", "format-table": "s", "ft": "s", "format-list": "s", "fl": "s", "where-object": "w", "where": "w", "?": "w", "measure-object": "", "measure": "", "out-string": "", "convertto-json": "j"}
PARAMS = set("""path literalpath filter include exclude recurse file directory force name displayname id classname class namespace property first last skip unique descending expandproperty autosize wrap totalcount tail raw encoding
 compress width erroraction psprovider presentonly status friendlyname driveletter number format sum average maximum minimum line word character pathtype hidden system""".split())
# Windows' own programs, with what may stand behind them
ALONE = r"(?!.*(?:^|\s)/(?:s|u|p)(?:\s|$))"         # not another PC, no password
EXES = {"systeminfo": ALONE + r"(?:(?:/fo (?:list|table|csv)|/nh)\s*)*", "tasklist": ALONE + r"(?:(?:/svc|/v|/m|/nh|/fo (?:list|table|csv))\s*)*", "driverquery": ALONE + r"(?:(?:/v|/si|/nh|/fo (?:list|table|csv))\s*)*",
        "hostname": "", "ipconfig": r"(?:/all)?", "whoami": r"(?:/(?:all|user|groups|priv))?",
        "nvidia-smi": r"(?:-L|-q(?: -d [A-Z_]+(?:,[A-Z_]+)*)?|--list-gpus|--query-(?:gpu|compute-apps)=[\w.]+(?:, ?[\w.]+)*(?: --format=csv(?:, ?(?:noheader|nounits))*)?)?(?: -i \d+)?"}
_Q = r"(?:'[^'\x00-\x1f]*'|\"[^\"$`\x00-\x1f]*\")"              # a text without anything PowerShell would work out
_P = r"\$_\.[A-Za-z]\w*"; _N = r"\d+(?:\.\d+)?(?:[KMGT]B)?"
_X = r"(?:%s(?: ?/ ?%s)?|\[math\]::Round\( ?%s(?: ?/ ?%s)?(?:, ?\d)? ?\))" % (_P, _N, _P, _N)
MADE = r"@\{ ?(?:n|name|l|label) ?= ?(?:'[\w .()%%-]*'|\"[\w .()%%-]*\"|\w+) ?; ?(?:e|expression) ?= ?\{ ?%s ?\} ?;? ?\}" % _X
_V = r"(?:%s|%s|-?%s|\$true|\$false|\$null)" % (_Q, _P, _N); _OP = r"-[ic]?(?:eq|ne|gt|ge|lt|le|like|notlike|match|notmatch)"
_T = r"%s(?: %s %s)?" % (_P, _OP, _V)
WHERE = re.compile(r"(?:-property )?[A-Za-z]\w* %s (?:%s|-?%s|[\w.*-]+)|\{ ?%s(?: -(?:and|or) %s)* ?\}" % (_OP, _Q, _N, _T, _T), re.I)
WORD = r"(?:[A-Za-z]:)?[\w.\\/*?][\w.\\/*?:-]*"
ARG = re.compile(r"-[A-Za-z]+(?=[ ,]|$)|%s(?=[ ,]|$)|%s(?=[ ,]|$)" % (_Q, WORD), re.I)
ARG_S = re.compile(r"%s(?=[ ,]|$)|%s" % (MADE, ARG.pattern), re.I)
PLAIN = re.compile(r"[\x20-\x7e\u00a1-\u024f\u0370-\u1fff\u3040-\ud7ff]*")          # no line breaks inside a piece, no curly quotes, no long dashes, no odd blanks


def tool(name):
    return str(name).split("__")[-1] in TOOLS


def command(text):
    t = str(text or "").strip()
    if not t or len(t) > 3000:
        return False
    t = re.sub(r"[ \t]+", " ", re.sub(r" *\r?\n *", ";", re.sub(r"\|[ \t]*\r?\n", "| ", t)))
    if not PLAIN.fullmatch(t) or re.search(r"(?i)(?:win32|cim)_(?:product|software)|::(?!Round\()", t):          # asking for Win32_Product makes Windows check every program
        return False
    lines = _cut(t, ";")
    return bool(lines) and all(_line(x) for x in lines if x.strip())


def _cut(t, at):
    """Split where the sign stands outside of texts and brackets. [] = they don't fit together."""
    out, word, deep, i = [], "", 0, 0
    while i < len(t):
        c = t[i]
        if c in "'\"":
            m = re.compile(_Q).match(t, i)
            if not m:
                return []
            word += m[0]; i = m.end(); continue
        deep += (c in "{(") - (c in "})")
        if deep < 0:
            return []
        if c == at and not deep:
            out.append(word); word = ""
        else:
            word += c
        i += 1
    return [] if deep else out + [word]


def _line(t):
    t = t.strip()
    m = re.fullmatch(r"\[math\]::Round\( ?(\(.+) ?, ?\d ?\)", t, re.I) or re.fullmatch(r"\((.+)\)(?:\.[A-Za-z]\w*)?(?: ?/ ?%s)*" % _N, t, re.I)
    if m:                                # (what reads something).Sum/1GB, also rounded: a value is taken out and divided, nothing is called
        return _line(m[1])
    parts = [x.strip() for x in _cut(t, "|")]
    if not parts or not all(parts):
        return False
    name, _, rest = parts[0].partition(" "); name = name.lower(); exe = re.sub(r"\.exe$", "", name)
    if exe in EXES:
        if not re.fullmatch(EXES[exe], rest.strip(), re.I if exe != "nvidia-smi" else 0):
            return False
    elif name not in FIRST or not _args(rest, ARG):
        return False
    for p in parts[1:]:
        name, _, rest = p.partition(" "); kind = NEXT.get(name.lower())
        if kind is None:
            return False
        if kind == "w":
            if not WHERE.fullmatch(rest.strip()): return False
        elif kind == "j":
            if not re.fullmatch(r"(?:(?:-Depth \d+|-Compress) ?)*", rest, re.I): return False
        elif not _args(rest, ARG_S if kind == "s" else ARG):
            return False
    return True


def _args(t, form):
    """Plain words, numbers, texts and known settings, one after another with a blank or a comma between."""
    i = 0
    while i < len(t):
        if t[i] in " ,":
            i += 1; continue
        m = form.match(t, i)
        if not m:
            return False
        w = m[0]; i = m.end()
        if re.fullmatch(r"-[A-Za-z]+", w):
            if w[1:].lower() not in PARAMS: return False
        elif not w.startswith("@"):
            w = w.strip("'\"").strip()
            if re.match(r"[\\/]{2}|~", w) or re.match(r"(?!(?:hklm|hkcu):)[^\s:=]{2,}:", w, re.I):          # another PC, a web address, env: and other drives that aren't folders
                return False
    return True
