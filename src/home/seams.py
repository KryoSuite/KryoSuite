# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# seams.py - puts the pieces of a program or a web page together without a model, and finds what doesn't fit.
# Only plain rules, no guessing: a missing name, an id that is used but not there, the same name twice, broken Python. swarm.py asks the model only about these.
import ast, re

FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,})([^\n]*)\n(.*?)^[ \t]*\1[ \t]*$", re.S | re.M)
NAME = re.compile(r"[\w][\w./\\-]*\.[A-Za-z]\w{0,7}\b")
BAD_NAMES = {"con", "prn", "aux", "nul"} | {a + str(n) for a in ("com", "lpt") for n in range(1, 10)}


def blocks(text):
    """[(file name or "", kind like py or html, code)]. The name stands above the block, behind the three marks, or in the first line of the code."""
    return [b[:3] for b in _blocks(text)]


def _blocks(text):
    """The same, and whether the block is really labelled with that name, not only standing below a sentence that mentions it ("Run it with app.py:")."""
    out, end = [], 0
    for m in FENCE.finditer(text):
        above = [x for x in text[end:m.start()].splitlines() if x.strip()][-1:]
        end, info, first = m.end(), m.group(2).strip(), m.group(3).lstrip().split("\n", 1)[0].strip()
        spots = [info, above[0] if above and len(above[0].split()) <= 12 else "", first if re.match(r"(#|//|/\*|<!--)", first) and len(first.split()) <= 6 else ""]
        found = [NAME.findall(x) for x in spots]; name = next((n[-1] for n in found if n), "")
        sure = bool(found[0] or not found[1] and found[2] or found[1] and re.fullmatch(r"\W*(?:(?:the )?file(?: ?name)?\W+)?%s\W*" % re.escape(found[1][-1]), spots[1], re.I))
        kind = (re.match(r"[A-Za-z+#]*", info).group(0) or name.rsplit(".", 1)[-1]).lower()
        out.append((clean_name(name), {"python": "py", "javascript": "js", "htm": "html"}.get(kind, kind), m.group(3), sure))
    return out


def _document(text):
    """A document with code blocks of its own: everything between its first and its last marks."""
    m = re.search(r"(?m)^[ \t]*(`{3,}|~{3,})[ \t]*(?:markdown|md)\b[^\n]*\n", text)
    if m:
        ends = list(re.finditer(r"(?m)^[ \t]*%s[ \t]*$" % re.escape(m.group(1)), text[m.end():]))
        return text[m.end():m.end() + ends[-1].start()] if ends else text[m.end():]
    return re.sub(r"\A\s*\W*file\W+[\w./\\-]+\W*\n", "", text, flags=re.I).strip() + "\n"


def clean_name(name):
    """A name that stays inside its folder on every PC, or ""."""
    parts = [x for x in name.replace("\\", "/").split("/") if x not in ("", ".")]
    if not parts or any(x == ".." or x.split(".")[0].lower() in BAD_NAMES or not re.fullmatch(r"[\w][\w.-]*", x) for x in parts):
        return ""
    return "/".join(parts)[:120]


def files(pieces):
    """pieces = [(text, the names it was asked for)]. -> {file name: code}. A helper that also wrote a neighbour's file doesn't replace the neighbour's own;
    when several pieces were asked for parts of the same file, the parts follow each other."""
    one = {}                            # Windows: README.md and readme.md are the same file
    same = lambda n: one.setdefault(n.lower(), n)
    pieces = [(text, [same(n) for n in names]) for text, names in pieces]
    out, wanted = {}, {n for _, names in pieces for n in names}
    for text, names in pieces:
        got, bs, maybe = {}, _blocks(text), {}
        if len(names) == 1 and names[0].lower().endswith((".md", ".markdown")):
            bs = []
            got[names[0]] = _document(text)
        for name, kind, code, sure in bs:
            name = same(name) if name else ""
            if not sure and (len(names) == 1 or name in names):       # without a label it is the file only when nothing better comes: the usage example below it must not replace it
                n = name if name in names else names[0]; ext = n.rsplit(".", 1)[-1].lower(); fits = kind in (ext, {"htm": "html", "mjs": "js"}.get(ext))
                if n not in maybe or (fits, len(code)) > maybe[n][0]:
                    maybe[n] = ((fits, len(code)), code)
            elif name and (name in names or name not in wanted):
                got[name] = got[name] + "\n" + code if name in got and name not in names else code     # the last version of one's own file counts
        for n, (_, code) in maybe.items():
            got.setdefault(n, code)
        if not got and not bs and len(names) == 1 and text.strip():
            got[names[0]] = text.strip() + "\n"
        for n, code in got.items():
            out[n] = out[n].rstrip("\n") + "\n\n\n" + code if n in out and n in names else out.get(n, code)
    return out


def page(texts):
    """One HTML page from pieces that hold a whole page, parts of its body, styles and scripts."""
    html, css, js = [], [], []
    for t in texts:
        bs = blocks(t) or ([("", "html", t)] if "<" in t else [])
        for _, kind, code in bs:
            if kind == "css":
                css.append(code)
            elif kind in ("js", "ts", "mjs"):
                js.append(code)
            elif "<" in code:
                html.append(code)
    whole = next((h for h in html if re.search(r"<html|<body|<!doctype", h, re.I)), None)
    base = whole or "<!DOCTYPE html>\n<html>\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n</head>\n<body>\n</body>\n</html>\n"
    if not re.search(r"</body\s*>", base, re.I):
        base = re.sub(r"</html\s*>\s*$", "", base.rstrip(), flags=re.I) + "\n</body>\n</html>\n"
    if not re.search(r"</head\s*>", base, re.I):
        base = re.sub(r"(<body\b)", r"<head>\n<meta charset="'"utf-8"'r">\n</head>\n\1", base, count=1, flags=re.I) if re.search(r"<body\b", base, re.I) else "<head>\n<meta charset=\"utf-8\">\n</head>\n" + base
    body = []
    for h in html:
        if h is whole:
            continue
        css += re.findall(r"<style[^>]*>(.*?)</style>", h, re.S | re.I)
        js += [x for x in re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", h, re.S | re.I)]
        h = re.sub(r"<(style|script|head)\b.*?</\1>", "", h, flags=re.S | re.I)
        body.append(re.sub(r"</?(html|body)\b[^>]*>|<!doctype[^>]*>", "", h, flags=re.I).strip())
    put = lambda tag, text, into: (lambda m: into[:m.start()] + text + into[m.start():])(list(re.finditer(tag, into, re.I))[-1])
    # links to files that only existed in the helper's head
    base = re.sub(r"[ \t]*<link\b[^>]*href=[\"'](?!https?:|data:)[^\"']+\.css[\"'][^>]*>\n?", "", base, flags=re.I) if css else base
    base = re.sub(r"[ \t]*<script\b[^>]*src=[\"'](?!https?:|data:|three-kit)[^\"']+[\"'][^>]*>\s*</script>\n?", "", base, flags=re.I) if js else base
    if css:
        base = put(r"</head\s*>", "<style>\n%s\n</style>\n" % "\n".join(x.strip() for x in css), base)
    if body:
        first = re.search(r"<script\b", base[base.lower().rfind("<body"):], re.I)        # the pieces of the page come before its scripts
        at = base.lower().rfind("<body") + first.start() if first else list(re.finditer(r"</body\s*>", base, re.I))[-1].start()
        base = base[:at] + "\n".join(body) + "\n" + base[at:]
    for x in js:
        base = put(r"</body\s*>", "<script>\n%s\n</script>\n" % x.strip(), base)
    return base


# ---------------------------------------------------------------- what doesn't fit
def _top(tree):
    """{name: its function, class or None}, True when the file fills its names in a way that can't be followed"""
    out, star = {}, False
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names):
            star = True
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            out.update({(a.asname or a.name).split(".")[0]: None for a in n.names})
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            out.setdefault(n.id, None)
        if isinstance(n, ast.FunctionDef) and n.name == "__getattr__":
            star = True
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and (n in tree.body or n.name not in out):
            out[n.name] = n
    return out, star


def _takes(f):
    """(fewest, most) values a function can be called with; None = can't tell"""
    if isinstance(f, ast.ClassDef):
        if f.bases or f.decorator_list or f.keywords:
            return None
        f = next((x for x in f.body if isinstance(x, ast.FunctionDef) and x.name == "__init__"), None)
        if not f:
            return 0, 0
        own = 1
    else:
        own = 0
    if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) or f.decorator_list or f.args.vararg:
        return None
    a = len(f.args.posonlyargs) + len(f.args.args) - own
    return a - len(f.args.defaults), a


def python(fs):
    """Faults between Python files that belong together."""
    out, trees = [], {}
    for n, code in fs.items():
        if n.endswith(".py"):
            try:
                trees[n] = ast.parse(code)
            except (SyntaxError, ValueError) as e:
                out.append("%s: not valid Python, line %s: %s" % (n, getattr(e, "lineno", "?"), getattr(e, "msg", "")))
    mods = {n[:-3].replace("/", ".").removesuffix(".__init__"): _top(t) for n, t in trees.items()}
    for n, t in trees.items():
        from_, as_ = {}, {}
        for x in ast.walk(t):
            if isinstance(x, ast.ImportFrom) and x.module in mods and not x.level:
                names, star = mods[x.module]
                for a in x.names:
                    if a.name != "*" and a.name not in names and not star and x.module + "." + a.name not in mods:
                        out.append("%s: takes %s from %s.py, but it is not there (there are: %s)" % (n, a.name, x.module, ", ".join(sorted(k for k, v in names.items() if v)[:20])))
                    from_[a.asname or a.name] = names.get(a.name)
            elif isinstance(x, ast.Import):
                as_.update({(a.asname or a.name): a.name for a in x.names if a.name in mods})
        own = {x.id for x in ast.walk(t) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)} | {a.arg for x in ast.walk(t) if isinstance(x, ast.arguments) for a in x.args + x.kwonlyargs}
        for x in ast.walk(t):
            if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id in as_ and x.value.id not in own:
                names, star = mods[as_[x.value.id]]
                if x.attr not in names and not star and not x.attr.startswith("__"):
                    out.append("%s: uses %s.%s, but it is not in %s.py" % (n, x.value.id, x.attr, as_[x.value.id]))
            if isinstance(x, ast.Call) and not any(isinstance(a, ast.Starred) for a in x.args) and not x.keywords:
                f, who = x.func, None
                if isinstance(f, ast.Name) and f.id not in own:
                    who, what = from_.get(f.id), f.id
                elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in as_ and f.value.id not in own:
                    who, what = mods[as_[f.value.id]][0].get(f.attr), f.value.id + "." + f.attr
                r = _takes(who) if who is not None else None
                if r and not r[0] <= len(x.args) <= r[1] and not (isinstance(who, ast.FunctionDef) and who.args.kwonlyargs):
                    out.append("%s line %d: calls %s with %d values, it takes %s" % (n, x.lineno, what, len(x.args), r[0] if r[0] == r[1] else "%d to %d" % r))
    return list(dict.fromkeys(out))


def web(html, scripts=()):
    """Faults between the parts of a page."""
    out, inline = [], re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S | re.I); js = [re.sub(r"/\*.*?\*/|(?<![:\"'])//[^\n]*", "", x, flags=re.S) for x in [*inline, *scripts]]
    marks = re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S | re.I); code = "\n".join(js)
    ids = re.findall(r"""\bid\s*=\s*["']([^"'\s$]+)["']""", marks); made = set(re.findall(r"""\bid\s*[=:]\s*\\?["'`]([^"'`\\\s]+)""", code)) | set(re.findall(r"""setAttribute\(\s*["']id["']\s*,\s*["'`]([^"'`]+)""", code))
    free = re.search(r"""\bid\s*[=:]\s*(?:\\?["'`][^"'`]*\$\{|[A-Za-z_])|setAttribute\(\s*["']id["']\s*,\s*[^"']""", code) is not None      # ids that are made up while it runs
    for x in dict.fromkeys(re.findall(r"""getElementById\(\s*["'`]([^"'`$]+)["'`]\s*\)|querySelector(?:All)?\(\s*["'`]#([\w-]+)["'`]\s*\)""", code)):
        x = x[0] or x[1]
        if x not in ids and x not in made and not free:
            out.append('the script uses id="%s", but nothing on the page has it' % x)
    out += ['id="%s" is there %d times' % (x, ids.count(x)) for x in dict.fromkeys(ids) if ids.count(x) > 1]
    seen = {}
    for k, x in enumerate(js):
        depth = 0
        for line in x.splitlines():
            m = re.match(r"(const|let|class|function|async function)\s+([A-Za-z_$][\w$]*)", line)       # at the very beginning of a line = not inside anything
            if m and depth <= 0:
                was = seen.setdefault(m.group(2), (k, m.group(1)))
                if was != (k, m.group(1)) and ("function" not in was[1] or "function" not in m.group(1)):
                    out.append("%s is declared in two scripts, so the second one stops with an error" % m.group(2))
            depth += line.count("{") - line.count("}")
    for x in dict.fromkeys(re.findall(r"""\bon\w+\s*=\s*["']\s*([A-Za-z_$][\w$]*)\s*\(""", marks)):
        if not re.search(r"\b(function\s+%s\b|(?:const|let|var)\s+%s\b|%s\s*=)" % ((re.escape(x),) * 3), code) and x not in ("alert", "confirm", "print", "open", "close", "if", "return", "history", "location"):
            out.append("a button calls %s(), but no script has it" % x)
    return list(dict.fromkeys(out))


def faults(fs):
    """Everything that doesn't fit between these files."""
    out = python(fs); pages = [n for n in fs if n.lower().endswith((".html", ".htm"))]
    if len(pages) == 1:
        js = [fs[n] for n in fs if n.lower().endswith((".js", ".mjs"))]
        out += [pages[0] + ": " + x for x in web(fs[pages[0]], js)]
    return out[:12]


# ---------------------------------------------------------------- small repairs, worded by the model
HOW = """Change as little as possible. For each change write exactly this and nothing else (the old lines are copied letter for letter and stand only once in the file):
FILE: name
<<<<<<<
old lines
=======
new lines
>>>>>>>"""


def repair(fs, text):
    """Puts the changes in. -> the new files; a change that doesn't fit is left out."""
    out, name = dict(fs), next(iter(fs), "") if len(fs) == 1 else ""
    for m in re.finditer(r"^[ \t#*`]*FILE:\s*`?([^\n`*]+?)`?\**[ \t]*$|^<{5,}[^\n]*\n(.*?)^={5,}[ \t]*\n(.*?)^>{5,}", text, re.S | re.M):
        if m.group(1):
            name = clean_name(m.group(1).strip()) or name
            continue
        old, new = m.group(2), m.group(3)
        if name in out and old.strip():
            for a, b in ((old, new), (old.strip("\n"), new.strip("\n"))):
                if out[name].count(a) == 1:
                    out[name] = out[name].replace(a, b)
                    break
    return out


def show(fs):
    """The files the way they are shown in a chat."""
    kind = lambda n: {"py": "python", "js": "javascript"}.get(n.rsplit(".", 1)[-1].lower(), n.rsplit(".", 1)[-1].lower())
    mark = lambda code: "`" * max([2] + [len(x) for x in re.findall(r"^[ \t]*(`{3,})", code, re.M)]) + "`"
    return "\n\n".join("**%s**\n%s%s\n%s\n%s" % (n, mark(c), kind(n), c.rstrip("\n"), mark(c)) for n, c in fs.items())


def put_back(text, fs, new):
    """The changed files in place of the old ones, inside a text that shows them."""
    for n in fs:
        if new[n] != fs[n] and text.count(fs[n]) == 1:
            text = text.replace(fs[n], new[n])
    return text
