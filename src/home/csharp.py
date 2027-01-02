# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Newer C# -> C# 5, the version every Windows has a compiler for. Small models write today's C#; the common new forms are turned into old ones here,
line by line where they were, so an error still points at the right line. What can't be turned is left alone: the compiler says so and the model gets a hint."""
import itertools, re

COUNT = itertools.count(1)
KEY = {"if", "while", "for", "foreach", "switch", "return", "using", "lock", "catch", "new", "throw", "else", "do", "try", "finally", "case", "in", "is", "as", "await", "yield", "out", "ref", "var", "goto", "fixed"}


def tokens(s):
    """[(kind, text)]: kind = ws, com, str, int (interpolated), chr, word, num, sym. Joined again they are the same text."""
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c.isspace():
            j = i
            while j < n and s[j].isspace():
                j += 1
            out.append(("ws", s[i:j]))
        elif s.startswith("//", i):
            j = s.find("\n", i); j = n if j < 0 else j
            out.append(("com", s[i:j]))
        elif s.startswith("/*", i):
            j = s.find("*/", i + 2); j = n if j < 0 else j + 2
            out.append(("com", s[i:j]))
        elif c == "#" and not s[s.rfind("\n", 0, i) + 1:i].strip():
            j = s.find("\n", i); j = n if j < 0 else j
            out.append(("com", s[i:j]))
        elif re.match(r'(\$@|@\$|\$)"', s[i:i + 3]):
            pre = re.match(r'(\$@|@\$|\$)"', s[i:i + 3]).group(); verb = "@" in pre; j, deep = i + len(pre), 0
            while j < n:
                d = s[j]
                if deep:
                    if d in "\"'" or s[j:j + 2] in ('$"', '@"'):      # a text inside the braces
                        k = j + (d in "$@"); q = s[k]; k += 1
                        while k < n and s[k] != q:
                            k += 2 if s[k] == "\\" else 1
                        j = k + 1; continue
                    deep += (d in "{(") - (d in "})")
                    j += 1; continue
                if s[j:j + 2] in ("{{", "}}"):
                    j += 2; continue
                if d == "{":
                    deep = 1
                elif d == "\\" and not verb:
                    j += 1
                elif d == '"':
                    if verb and s[j + 1:j + 2] == '"':
                        j += 2; continue
                    break
                j += 1
            out.append(("int", s[i:j + 1])); j += 1
        elif c == '"' or s.startswith('@"', i):
            verb = c == "@"; j = i + 1 + verb
            while j < n and (s[j] != '"' or verb and s[j + 1:j + 2] == '"'):
                j += 2 if (s[j] == "\\" and not verb) or (verb and s[j] == '"') else 1
            j += 1; out.append(("str", s[i:j]))
        elif c == "'":
            j = i + 1
            while j < n and s[j] != "'":
                j += 2 if s[j] == "\\" else 1
            j += 1; out.append(("chr", s[i:j]))
        elif c.isalpha() or c in "_@":
            j = i + 1
            while j < n and (s[j].isalnum() or s[j] == "_"):
                j += 1
            out.append(("word", s[i:j]))
        elif c.isdigit():
            m = re.match(r"0[xX][\da-fA-F_]+[uUlL]*|\d[\d_]*(\.\d[\d_]*)?([eE][+-]?\d+)?[fFdDmMuUlL]*", s[i:]); j = i + m.end()
            out.append(("num", m.group().replace("_", "")))
        else:
            t = next((x for x in ("??=", "?.", "?[", "??", "=>", "==", "!=", "<=", ">=", "&&", "||", "++", "--", "+=", "-=", "*=", "/=", "::") if s.startswith(x, i)), c)
            if t == "?." and s[i + 2:i + 3].isdigit():
                t = "?"
            j = i + len(t); out.append(("sym", t))
        i = max(j, i + 1)
    return out


def inter(t):
    """$"a {x:0.0} b" -> string.Format("a {0:0.0} b", x)"""
    pre = re.match(r'(\$@|@\$|\$)"', t).group(); verb = "@" in pre; b, out, args, i = t[len(pre):-1], [], [], 0
    while i < len(b):
        if b[i:i + 2] in ("{{", "}}"):
            out.append(b[i:i + 2]); i += 2; continue
        if b[i] == "{":
            j, deep, cut, ask = i + 1, 0, None, 0
            while j < len(b):
                d = b[j]
                if cut is None and (d in "\"'" or b[j:j + 2] in ('$"', '@"')):
                    k = j + (d in "$@"); q = b[k]; k += 1
                    while k < len(b) and b[k] != q:
                        k += 2 if b[k] == "\\" else 1
                    j = k + 1; continue
                if d in "([":
                    deep += 1
                elif d in ")]":
                    deep -= 1
                elif d == "}" and deep <= 0:
                    break
                elif d == "?" and not deep and b[j + 1:j + 2] not in (".", "?", "[") and b[j - 1] != "?":
                    ask += 1
                elif d == ":" and not deep and cut is None and b[j + 1:j + 2] != ":" and b[j - 1] != ":":
                    if ask:
                        ask -= 1
                    else:
                        cut = j
                elif d == "," and not deep and cut is None and re.match(r",\s*-?\d+\s*[:}]", b[j:]):
                    cut = j
                j += 1
            e = b[i + 1:cut if cut is not None else j]
            out.append("{%d%s}" % (len(args), b[cut:j] if cut is not None else "")); args.append(five(e, True).strip()); i = j + 1; continue
        out.append(b[i]); i += 1
    s = "".join(out)
    if not args:
        return ("@" if verb else "") + '"' + s.replace("{{", "{").replace("}}", "}") + '"'
    return "string.Format(%s\"%s\", %s)" % ("@" if verb else "", s, ", ".join(args))


class Text:
    def __init__(self, s):
        self.t = [list(x) for x in tokens(s)]

    def next(self, i, step=1):        # the next real word or sign
        i += step
        while 0 <= i < len(self.t) and (self.t[i][0] in ("ws", "com") or not self.t[i][1]):
            i += step
        return i if 0 <= i < len(self.t) else -1

    def v(self, i):
        return self.t[i][1] if 0 <= i < len(self.t) and self.t[i][0] not in ("ws", "com", "str", "chr") else ""

    def is_(self, i, x):
        return bool(x) and self.v(i) == x

    def word(self, i):
        return 0 <= i < len(self.t) and self.t[i][0] == "word"

    def pair(self, i, step=1):
        """The bracket that belongs to this one."""
        a = self.t[i][1][-1]; b = {"(": ")", "[": "]", "{": "}", ")": "(", "]": "[", "}": "{", "<": ">", ">": "<"}[a]; deep = 0
        while 0 <= i < len(self.t):
            k, v = self.t[i]
            if k == "sym" and v and v != "=>":
                deep += (v[-1] == a) - (v[-1] == b)
                if deep == 0:
                    return i
            i += step
        return -1

    def end(self, i, stops=(";",)):
        """Where this expression ends: the first of these signs outside all brackets."""
        while 0 <= i < len(self.t):
            k, v = self.t[i]
            if k == "sym" and v:
                if v in stops:
                    return i
                if v in ("(", "[", "{", "?["):
                    i = self.pair(i)
                    if i < 0:
                        return -1
                elif v in (")", "]", "}"):
                    return i
            i += 1
        return -1

    def text(self, a, b):
        return "".join(x[1] for x in self.t[a:b])

    def put(self, a, b, s):
        self.t[a:b] = [list(x) for x in tokens(s)] if s else []

    def primary(self, i):
        """Start of the expression that ends at i: a.b(c)[d]"""
        while i >= 0:
            if self.v(i) in (")", "]"):
                i = self.pair(i, -1); j = self.next(i, -1)
                if self.v(i) == "[" or self.word(j) and self.v(j) not in KEY or self.v(j) == ")":
                    i = j; continue
                if self.v(j) == ">":
                    i = self.next(self.pair(j, -1), -1); continue
            j = self.next(i, -1)
            if self.v(j) == ".":
                i = self.next(j, -1); continue
            return j if self.v(j) == "new" else i
        return i

    def begin(self, i):
        """Start of the whole statement around i; an "else if" goes back to its first "if"."""
        while i >= 0:
            v = self.v(i)
            if v in (")", "]"):
                i = self.pair(i, -1)
            elif v in (";", "{", "}"):
                if v != "{" and self.is_(self.next(i), "else"):
                    i = self.next(self.pair(i, -1) if v == "}" else i, -1); continue
                break
            i -= 1
        return self.next(i)


def five(s, piece=False):
    """The whole translation. piece = only an expression."""
    s = s.replace("\r\n", "\n"); t = []
    for a in tokens(s):
        t += tokens(inter(a[1])) if a[0] == "int" else [a]
    x = Text(""); x.t = [list(a) for a in t]
    _small(x); _null(x)
    if not piece:
        _members(x); _decl(x)
    return x.text(0, len(x.t))


STRUCTS = ("DateTime", "TimeSpan", "Guid", "Point", "Color", "Size", "Rect", "Thickness", "Key", "DateTimeOffset", "MessageBoxResult", "Visibility")


def _small(x):
    i = 0
    while i < len(x.t):
        v = x.v(i); n = x.next(i)
        if v == "nameof" and x.is_(n, "("):
            b = x.pair(n); x.put(i, b + 1, '"%s"' % x.text(n + 1, b).split(".")[-1].strip())
        elif v == "init" and x.is_(n, ";"):
            x.t[i][1] = "set"
        elif v == "required" and x.word(n):
            x.t[i][1] = ""
        elif v == "record" and x.word(n) and x.is_(x.next(n), "(") and x.v(x.next(i, -1)) in ("public", "internal", "sealed", "private", "}", ";", "{"):
            a = x.next(n); b = x.pair(a); e = x.next(b); name = x.v(n); ps = [p.split("=")[0].split() for p in re.split(r",(?![^<]*>)", x.text(a + 1, b)) if p.strip()]
            x.put(i, e + 1, "class %s { %s public %s() { } public %s(%s) { %s } %s" % (name, " ".join("public %s %s { get; set; }" % (" ".join(p[:-1]), p[-1]) for p in ps), name, name, ", ".join("%s _%s" % (" ".join(p[:-1]), p[-1]) for p in ps), " ".join("%s = _%s;" % (p[-1], p[-1]) for p in ps), "}" if x.is_(e, ";") else ""))
        elif v == "!" and i and x.t[i - 1][0] != "ws" and (x.word(i - 1) and x.v(i - 1) not in KEY or x.v(i - 1) in (")", "]")) and x.v(n) in (".", ";", ")", ",", "[", "?."):
            x.t[i][1] = ""        # value! only calms newer compilers
        elif v == "?" and i and (x.word(i - 1) and re.match(r"(string|object|[A-Z]\w*)$", x.v(i - 1)) and x.v(i - 1) not in STRUCTS or x.v(i - 1) in (">", "]")) and (x.v(i + 1) in (")", ">", ",", "[") or i + 1 < len(x.t) and x.t[i + 1][0] == "ws" and re.match(r"\s*[a-z_A-Z]\w*\s*(=[^=>]|;|\{|\)|,|\(|=>|in\b)", x.text(i + 1, i + 8))) and not x.is_(x.end(i + 1, (";", ":", ",", "{")), ":"):
            x.t[i][1] = ""        # string? = string
        elif v == "=>" and x.is_(x.next(i, -1), ")"):
            b = x.next(i, -1); a = x.pair(b, -1)
            if re.fullmatch(r"\s*_\s*,\s*_\s*", x.text(a + 1, b)):
                x.put(a + 1, b, "_, __")
        i += 1
    s = x.text(0, len(x.t))
    s2 = re.sub(r"\bis\s+null\b", "== null", re.sub(r"\bis\s+not\s+null\b", "!= null", s))
    s2 = re.sub(r"(\{|,)(\s*)\[(\"[^\"\n]*\"|'[^'\n]*'|[\w.]+)\]\s*=(?!=)\s*([^,{}\n]+(?:\([^\n]*?\))?)(?=\s*[,}\n])", r"\1\2{ \3, \4 }", s2)       # new Dictionary { ["a"] = 1 }
    s2 = re.sub(r"(?m)^(\s*)global\s+using\b", r"\1using", s2)
    if s2 != s:
        x.t = [list(q) for q in tokens(s2)]


def _null(x):
    """a?.b, a?[0], a ??= b, new() with a known type"""
    for _ in range(400):
        i = next((n for n in range(len(x.t)) if x.t[n][0] == "sym" and x.t[n][1] in ("?.", "?[")), -1)
        if i < 0:
            break
        prev = x.next(i, -1); a = x.primary(prev); j = x.pair(i) if x.t[i][1] == "?[" else x.next(i)
        while True:       # the whole rest of the chain: .Name(...)[...]?.Name
            n = x.next(j)
            if x.v(n) in ("(", "[", "?["):
                j = x.pair(n)
            elif x.is_(n, "<") and re.match(r"<[\w\s,.<>\[\]]*>\s*\(", x.text(n, n + 20)):
                j = x.pair(n)
            elif x.v(n) in (".", "?."):
                j = x.next(n)
            else:
                break
        obj, v = x.text(a, prev + 1), "_v%d" % next(COUNT); rest = ("[" if x.t[i][1] == "?[" else ".") + x.text(i + 1, j + 1).lstrip()
        before, after = x.next(a, -1), x.next(j); plain = "?." not in rest and "?[" not in rest and "(" not in obj
        if x.is_(after, ";") and rest.endswith(")") and (before < 0 or x.v(before) in (";", "{", "}", ")", "else", "=>")):
            if x.is_(before, "=>") or not plain:
                q = five(v + rest + ";", True).rstrip(";")
                x.put(a, j + 1, "Old.Do(%s, %s => %s)" % (obj, v, q if not q.startswith("if (") else "{ " + q + "; }"))
            else:
                x.put(a, after + 1, "{ if (%s != null) %s%s; }" % (obj, obj, rest))
        elif x.is_(after, "??"):
            e = x.end(after + 1, (";", ",", ":", "&&", "||", "?")); other = x.text(after + 1, e).strip(); q = five(v + rest, True)
            x.put(a, e, ("Old.With(%s, %s => %s)" % (obj, v, q)) if other.startswith("throw") else "Old.Or(%s, %s => (object)%s, %s)" % (obj, v, q, other))
        else:
            x.put(a, j + 1, "Old.With(%s, %s => %s)" % (obj, v, five(v + rest, True)))
    i = 0
    while i < len(x.t):
        if x.is_(i, "??="):
            a = x.begin(i); e = x.end(i + 1); left = x.text(a, i).strip()
            x.put(a, e, "if (%s == null) %s = %s" % (left, left, x.text(i + 1, e).strip()))
        elif x.is_(i, "new") and x.is_(x.next(i), "("):          # Type name = new(...)
            p = x.next(i, -1)
            if x.v(p) in ("=", "=>"):
                a = x.begin(p); b = x.next(p, -1)
                if x.is_(b, "}"):
                    a = x.begin(x.next(x.pair(b, -1), -1))
                m = re.match(r"(?s)\s*((?:(?:public|private|internal|protected|static|readonly|const|volatile)\s+)*)((?:[\w.]+)(?:\s*<.+>)?(?:\[\])?)\s+\w+\s*(\{[^}]*\}\s*)?=", x.text(a, i))
                if m and m.group(2) != "var":
                    x.put(i, i + 1, "new " + m.group(2))
        i += 1


HEAD = re.compile(r"(?s)\s*((?:\[[^\]]*\]\s*)*(?:(?:public|private|protected|internal|static|override|virtual|sealed|async|new|readonly|abstract)\s+)*)([\w.]+(?:\s*<.+?>)?(?:\[\]|\?)?\s+)?(\w+(?:<[\w, ]+>)?)\s*(\(.*\))?(\s*where .*)?\s*")


def _members(x):
    """Type Name(...) => e;   Type Name => e;   get => e;   { get; set; } = e;"""
    i = 0
    while i < len(x.t):
        if x.is_(i, "=>"):
            p = x.next(i, -1)
            if x.v(p) in ("get", "set", "add", "remove") and x.v(x.next(p, -1)) in ("{", ";", "}", "private", "protected", "internal"):
                e = x.end(i + 1); body = x.text(i + 1, e).strip(); x.put(i, e + 1, "{ %s%s; }" % ("return " if x.v(p) == "get" and not body.startswith("throw ") else "", body)); i += 1; continue
            a = x.begin(p); m = HEAD.fullmatch(x.text(a, i)) if _member(x, a) else None
            if m and (m.group(2) or m.group(4)) and (m.group(2) or "").strip() not in ("return", "throw", "await", "new", "var"):
                e = x.end(i + 1)
                if x.is_(e, ";"):
                    body, typ = x.text(i + 1, e).strip(), (m.group(2) or "").strip(); ret = "" if not typ or typ == "void" or typ == "Task" and "async" in m.group(1) or body.startswith("throw ") else "return "
                    x.put(i, e + 1, "{ %s%s; }" % (ret, body) if m.group(4) else "{ get { %s%s; } }" % (ret, body))
        elif x.is_(i, "=") and x.is_(x.next(i, -1), "}"):
            c = x.next(i, -1); o = x.pair(c, -1); inner = re.sub(r"\s+", " ", x.text(o + 1, c)).strip()
            if re.fullmatch(r"get;( ?(private|protected|internal)? ?set;)?", inner):
                a = x.begin(x.next(o, -1)); m = re.fullmatch(r"(?s)\s*((?:\[[^\]]*\]\s*)*)((?:(?:public|private|protected|internal|static|virtual|override|sealed)\s+)*)(.+?)\s+(\w+)\s*", x.text(a, o)); e = x.end(i + 1)
                if m and e > 0:
                    f = "_%s%s_" % (m.group(4)[0].lower(), m.group(4)[1:]); how = re.search(r"(private|protected|internal) set", inner); val = x.text(i + 1, e).strip()
                    how = how.group(1) + " " if how else "" if "set" in inner or "public" not in m.group(2) else "private "
                    lines = x.text(a, e + 1).count("\n"); new = "%s%s %s = %s; %s%s%s %s { get { return %s; } %sset { %s = value; } }" % ("static " if "static" in m.group(2) else "", m.group(3), f, val, m.group(1), m.group(2), m.group(3), m.group(4), f, how, f)
                    x.put(a, e + 1, new + "\n" * max(0, lines - new.count("\n"))); i = a
        elif x.is_(i, "get") and x.is_(x.next(i), ";") and x.is_(x.next(x.next(i)), "}") and x.is_(x.next(i, -1), "{") and x.v(x.next(x.next(x.next(i)))) != "=" and "abstract" not in x.text(x.begin(x.next(x.next(i, -1), -1)), i) and _member(x, x.begin(x.next(x.next(i, -1), -1))) != "interface":
            x.put(i, x.next(i) + 1, "get; private set;")
        i += 1


def _member(x, a):
    """class / struct / interface when the statement at a stands directly in one (not in a method)."""
    i = a - 1
    while i >= 0:
        v = x.v(i)
        if v == "}":
            i = x.pair(i, -1)
        elif v == "{":
            m = re.search(r"\b(class|struct|interface)\s+\w+", x.text(x.begin(x.next(i, -1)), i))
            return m.group(1) if m else ""
        i -= 1
    return ""


KNOWN = {"int": "int", "double": "double", "decimal": "decimal", "long": "long", "float": "float", "bool": "bool", "byte": "byte", "short": "short", "uint": "uint", "DateTime": "DateTime", "TimeSpan": "TimeSpan", "Guid": "Guid", "Int32": "int", "Double": "double", "Decimal": "decimal", "Boolean": "bool", "Int64": "long", "Single": "float", "DateTimeOffset": "DateTimeOffset", "Version": "Version"}
VALUE = r"((?:[\w.]+)(?:<[^;=(){}]*?>)?(?:\[\])?)"


def _decl(x):
    """out int n, out var n, x is Type n, using var x = ...;, namespace X;"""
    done, i = set(), 0
    while i < len(x.t):
        v, a = x.v(i), x.next(i)
        if v == "out" and x.word(a):
            m = re.match(r"((?:[\w.]+)(?:<[^()]*?>)?(?:\[\])?\??)\s+(\w+)\s*(?=[,)])", x.text(a, a + 24))
            if m:
                typ, name = m.group(1), m.group(2); o = i; deep = 0
                while o >= 0 and not (x.is_(o, "(") and deep == 0):
                    deep += x.is_(o, ")") - x.is_(o, "("); o -= 1
                if o >= 0 and typ != "var":          # "bool Read(string s, out int n) {": here the method itself is written down, nothing to change
                    after, name_ = x.next(x.pair(o)), x.next(o, -1); front = x.next(name_, -1)
                    if x.v(after) in ("{", "=>", "where") or x.is_(after, ";") and x.word(name_) and x.word(front) and x.v(front) not in KEY:
                        i += 1; continue
                q = re.sub(r"\s", "", x.text(x.primary(x.next(o, -1)), o)).split(".")
                if typ == "var":
                    g = re.match(r"TryParse<([\w.]+)>", q[-1]); typ = g.group(1) if g else KNOWN.get(q[-2]) if len(q) > 1 and q[-1].startswith("TryParse") else None
                    if not typ and q[-1] == "TryGetValue":
                        n, all_ = re.escape(q[-2]), x.text(0, len(x.t)); g = re.search(r"Dictionary\s*<\s*[\w.]+\s*,\s*%s\s*>\s+%s\b" % (VALUE, n), all_) or re.search(r"\b%s\s*=\s*new\s+\w*Dictionary\s*<\s*[\w.]+\s*,\s*%s\s*>" % (n, VALUE), all_)
                        typ = g.group(1) if g else None
                if typ:
                    e = a
                    while len(x.text(a, e)) < len(m.group(0).rstrip()):
                        e += 1
                    name = "_skip" if name == "_" else name; x.put(a, e, name); i += _before(x, i, typ, name, done)
        elif v == "is" and x.word(a) and x.v(a) not in ("null", "not") or v == "is" and x.is_(a, "not") and re.match(r"not\s+[A-Z]\w*\s+[a-z_]\w*\s*\)", x.text(a, a + 12)):
            no = x.is_(a, "not"); a = x.next(a) if no else a
            m = re.match(r"([A-Za-z_][\w.]*(?:<[^()&|]*?>)?)\s+([a-z_]\w*)\b(?!\s*[.(<])", x.text(a, a + 20))
            if m and m.group(2) not in ("and", "or", "when") and m.group(1) not in KNOWN:
                p = x.primary(x.next(i, -1)); obj = x.text(p, i).strip(); e = a
                while len(x.text(a, e)) < len(m.group(0)):
                    e += 1
                x.put(p, e, "(%s = %s as %s) %s null" % (m.group(2), obj, m.group(1), "==" if no else "!=")); i = p + _before(x, p, m.group(1), m.group(2), done)
        elif v == "using" and x.word(a) and re.match(r"(var|[\w.]+(<[^;=]*>)?)\s+\w+\s*=", x.text(a, a + 16)) and _member(x, i) == "" and "{" in x.text(0, i):
            e = x.end(i + 1); inner = x.text(a, e); deep, j = 0, e + 1
            while j < len(x.t) and not (x.is_(j, "}") and deep == 0):
                deep += x.is_(j, "{") - x.is_(j, "}"); j += 1
            x.put(j, j + 1, "} }"); x.put(i, e + 1, "using (%s) {" % inner)
        elif v == "namespace":
            e = a
            while e > 0 and x.v(e) not in ("{", ";"):
                e = x.next(e)
            if x.is_(e, ";"):
                x.put(e, e + 1, " {"); x.put(len(x.t), len(x.t), "\n}")
        i += 1


def _before(x, i, typ, name, done):
    """Declares the name in front of the whole statement (once for each block). -> how many pieces were put in front"""
    b = x.begin(i); o, deep = b - 1, 0
    while o >= 0 and not (x.is_(o, "{") and deep == 0):
        deep += x.is_(o, "}") - x.is_(o, "{"); o -= 1
    key = sum(1 for q in range(o + 1) if x.is_(q, "{")), name
    if key in done or b < 0:
        return 0
    done.add(key); n = len(x.t); x.put(b, b, "%s %s = default(%s); " % (typ, name, typ))
    return len(x.t) - n
