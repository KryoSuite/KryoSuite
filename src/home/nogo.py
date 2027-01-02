# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Folders the AI may never touch, and KryoSuite's own files. What counts is where a path really leads, not how it is written:
/ or \\, . and .., links, short names, network names of this PC, relative paths and %NAMES% all end at the same place.
Files are also checked where they are opened (home_server.in_workspace), so a spelling nobody thought of doesn't help."""
import fnmatch, functools, json, ntpath, os, re, secrets, threading, time, urllib.parse

WRITTEN = ("content", "new", "old", "old_string", "new_string", "new_source", "text", "prompt", "negative", "query", "lyrics", "style")   # words, not places
PLACE = re.compile(r"""(?:file:/+)?(?:[a-z]:|\\\\|//|~|%\w+%|\$home|\$\{?env:\w+\}?|\.{1,2}|(?<![\w.:\\/~%}*-])/(?:(?:mnt|cygdrive|proc/cygdrive)/)?[a-z](?=/))(?=[\\/])[^\s"'<>|;,`]*""", re.I)
QUOTED = re.compile(r'"([^"\n]{1,1000})"|\'([^\'\n]{1,1000})\'')
FIND = r"""(^|[|;&(\n\"'`]\s*|/c\s+|-c\s+)(?:(?:sudo|time|env)\s+)?find(\.exe)?(?:\s+|$)(?!/[vcni]\s+[^-\s])(?!\"[^\"]*\"(\s+[^-\s]|\s*$))"""          # Git Bash's find; the one of Windows looks for a word in files
WHOLE_TREE = re.compile(r"\b(get-childitem|gci|ls|dir|copy-item|cp|remove-item|ri|rm|del)\b[^|;\n]*\s-(r\w*|depth)\b|\bls\b[^|;\n]*\s-[a-z]*(?-i:R)|\bcp\b[^|;\n]*\s-[a-z]*a|\b(rm|zip)\b[^|;\n]*\s-[a-z]*r|os\.walk|make_archive|\.r?glob\(\s*[rR]?[\"'][^\"']*\*\*|\bgrep\b[^|;\n]*\s-[a-z]*r[a-z]*\b|\b(dir|findstr|xcopy|robocopy|forfiles|del|attrib)\b[^|;\n]*\s/(s|e|mir)\b|\bwhere\b[^|;\n]*\s/r\b|rglob|os\.walk|copytree|\b7z(\.exe)?\s+a\b|compress-archive|move-item|\btar\s|\*\*[\\/]|recursive\s*=\s*true|(^|[|;&]\s*)(tree|rg|fd|ag|ack)(\s|$)|" + FIND, re.I)
SWAPPED = re.compile(r"""-replace\s+(?:"[^"]*"|'[^']*')\s*(?:,\s*(?:"[^"]*"|'[^']*'))?""", re.I)


class NoGo(PermissionError):
    pass


def flat(t):
    """The same text whatever way its slashes were written."""
    t = re.sub(r"[\\/]+", r"\\", str(t).lower())
    while "\\.\\" in t:
        t = t.replace("\\.\\", "\\")
    return t


# ---------------------------------------------------------------- names of other PCs
# Windows signs in to another PC as soon as such a name is only looked at. So this reads the text and never the disk.
_yes = threading.local()
YES = secrets.token_hex(16)           # goes along to KryoSuite's own tools with a step that may go there: mcp_client.py, kryo_tools.py
MAKER = re.compile(r"(?:studio|make|kryo)__(?:make_\w+|edit_image|edit_video)$")        # KryoSuite's own making tools: only their "made:" lines count
FAR = "This is on another computer in the network, so it needs your OK."
NOT_YET = "This is on another computer in the network. KryoSuite only goes there after a yes."


def yes(do, *a, **k):
    """Does this with a person's yes, or with Full control: only in here a name of another PC is really looked at."""
    was = said(); _yes.on = True
    try:
        return do(*a, **k)
    finally:
        _yes.on = was


def said():
    return getattr(_yes, "on", False)


def all_open(do, *a, **k):
    """Does this for a chat with Full control: the blocked folders are open as well."""
    was = opened(); _yes.all = True
    try:
        return yes(do, *a, **k)
    finally:
        _yes.all = was


def opened():
    return getattr(_yes, "all", False)


def _plain(p):
    """A path as it is meant, in the way of Windows. Only the text."""
    p = str(p).strip().strip("\"'")
    if p.lower().startswith("file:"):
        p = urllib.parse.unquote(re.sub(r"(?i)^file:/+(localhost/+)?", "", p))
    p = re.sub(r"(?i)^/(?:(?:mnt|cygdrive|proc/cygdrive)/)?([a-z])(?=/|$)", r"\1:/", p)         # Git Bash writes D:\x as /d/x
    p = re.sub(r"(?i)\$\{?env:(\w+)\}?", r"%\1%", p)
    p = os.path.expanduser(os.path.expandvars(re.sub(r"(?i)^\$home(?=[\\/]|$)", "~", p)))
    return re.sub(r"^[\\/]{2}[?.][\\/](?=[a-zA-Z]:)", "", p)


def _line(p):
    """One spelling for each place: \\\\pc\\folder, d:\\folder. This PC's own drives under its network name are drives."""
    p = re.sub(r"^\\{2,}", r"\\\\", p.replace("/", "\\"))
    p = re.sub(r"(?i)^\\(?:\\[?.]|\?\?)\\+unc\\+", r"\\\\", p)
    p = re.sub(r"^\\(?:\\[?.]|\?\?)\\+(?=[a-zA-Z]:)", "", p)
    p = re.sub(r"(?i)^\\\\(?:localhost|127\.0\.0\.1|%s)\\+([a-z])\$(?=\\|$)" % re.escape(os.environ.get("COMPUTERNAME") or "localhost"), r"\1:", p)
    return ntpath.normpath(p).lower().rstrip("\\") if p else ""


ROUND = " \"'`\u00a0\u200b\u200c\u200d\u200e\u200f\u2060\ufeff" + "".join(map(chr, range(32)))


def _spelled(p):
    """The text as it is, without what stands around it, with names filled in, and with its percent signs undone."""
    p = str(p)
    for _ in range(5):
        p = p.strip(ROUND)
        m = re.match(r"(?i)file:([\\/]*)(.*)", p, re.S)
        if m:
            here = re.match(r"(?i)(?:(?:localhost|127\.0\.0\.1)?[\\/]+)?(?=[a-z][:|])|(?:localhost|127\.0\.0\.1)?(?=[\\/]?$)", m[2])
            yield m[2][here.end():] if here and len(m[1]) > 1 else ("\\" * (2 if len(m[1]) == 2 or len(m[1]) > 3 else 1) + m[2])
        if re.match(r"[\\/](?:[\\/]|\?\?)", p):
            yield p
        yield _plain(p)
        q = urllib.parse.unquote(p)
        if q == p:
            return
        p = q


def far(p, roots=()):
    """Does this name another PC, or a device? Reads the text only. roots: the working or project folder; what lies in there isn't far, also when that folder is itself on the network. Drive letters aren't far."""
    if re.match(r"[a-zA-Z]:[\\/]", str(p)):
        return False
    net = lambda x: re.match(r"\\\\[^\\\s]|\\\?\?\\", x)
    own = [_line(_plain(r)) for r in roots if r]
    for x in _spelled(p):
        x = _line(x)
        for y in [x] if net(x) else [_line(ntpath.join(r, x)) for r in own if net(r)]:
            if net(y) and not any((y + "\\").startswith(r + "\\") for r in own if r):
                return True
    return False


def _tokens(t, strict):
    """The names in a command or a script that could be another PC. strict: a script, where // begins a remark unless it stands right behind a quote, and \\\\ stands in patterns."""
    for m in re.finditer(r"[\\/]{2,}", t):
        before, sl = t[max(0, m.start() - 400):m.start()], m[0]
        c = before[-1:]
        if c == ":":
            if re.search(r"(?i)(?<![\w-])file:$", before):
                rest = re.match(r"[^\s\"'`<>|;)]*", t[m.end():])[0]
                yield "file:" + sl + rest
                continue
            if not re.search(r"::$|(?:^|[\s(,;])[-/][\w-]+:$", before):
                continue               # https://, D:\\x
        elif c and c not in " \t\r\n\"'`=,([{;|&<>@+!" and not re.search(r"(?:^|\s)[-/]\w$", before):
            continue
        end = re.match(r"[^%s\n]*" % c, t[m.end():])[0] if c and c in "\"'" else re.match(r"(?:\$\{[^}\s]{0,80}\}|[^\s\"'`<>|;,&)\]}])*", t[m.end():])[0]
        if re.match(r"[?.][\\/]+(?=\w{2}|\w:)", end):
            yield sl + end
        elif "\\" not in sl:
            if not strict and re.match(r"[\w$%{}-][\w.$%{}-]*(?:[\\/]+[\w.$%*{]|(?<=[\w-])$)", end) and (re.search(r"[\\/]", end) or re.search(r"[.\d-]", end)):
                yield sl + end
            elif strict and c and c in "\"'`" and re.match(r"[\w-][\w.@-]*[\\/]+[\w.$%*{]", end) and not re.search(r"(?i)(?:<[a-z][^<>]*\b(?:src|href|action|poster|srcset)\s*=|url\()\s*.$", before, re.S):
                yield sl + end         # open('//pc/folder/x'), but not the web address in src="//..."
        elif re.match(r"[\w$%{}-][\w.$%{}@-]+(?:[\\/](?=[\w.$%*{])|$)" if strict and len(sl) < 4 else r"[\w$%{}-][\w.$%{}@-]+(?:[\\/]|\s|$)", end):
            yield sl + end


def _joined(t):
    """the same text with pieces that are put together in it put together: '\\\\' + $pc + '\\share' names another PC just like \\\\$pc\\share. Only what the text itself shows; nothing is calculated or started."""
    was = t = t[:20000]
    t = re.sub(r"(?i)(?:\[string\]\s*)?\[char\]\s*\(?\s*(?:92|0x5c)\b\)?", lambda m: "'\\'", t)
    t = re.sub(r"\(?\s*(['\"])([\\/]{1,2})\1\s*\*\s*([2-4])\b\s*\)?", lambda m: "'%s'" % (m[2] * int(m[3])), t)
    for _ in range(20):
        n = re.sub(r"(['\"])([^'\"\n]*)\1\s*\+\s*(['\"])([^'\"\n]*)\3", lambda m: m[1] + m[2] + m[4] + m[1], t, count=50)
        if n == t:
            break
        t = n
    if re.search(r"\(\s*(['\"])\1\s*,\s*(['\"])\2\s*,[^()\n]{1,300}\)\s*-join\s*(['\"])[\\/]\3", t):
        t += "\n\\\\another-pc\\"
    t = re.sub(r"(?<![\\/:?\w])([\\/]{2})(['\"]?)\s*\+\s*(?=[\w$])", lambda m: m[1], t)
    return "" if t == was else t


def far_in(args, roots=(), every=False):
    """The first name of another PC in these arguments, or ''. Text only. every = also in words that are typed."""
    todo = [(None, args if isinstance(args, dict) else {"path": args})]
    while todo:
        k, v = todo.pop()
        if isinstance(v, dict):
            todo += v.items()
        elif isinstance(v, (list, tuple)):
            todo += [(k, x) for x in v]
        elif isinstance(v, str) and v and (every or k not in WRITTEN and k not in ("pattern", "regex")):
            low = str(k).lower()
            if low in ("command", "cmd"):
                ts = _said(v)
                ts = dict.fromkeys(ts + [re.sub(r"(?i)\$\{?env:(\w+)\}?|%(\w+)%", lambda m: os.environ.get(m[1] or m[2], m[0]), x) for x in ts])
                got = (x for t in ts for y in (t, _joined(t)) for x in _tokens(y, False))
            else:
                got = [v] * (low not in ("script", "code")) + list(_tokens(v, True))
                if low == "script" and re.search(r"(?im)^\s*\$\w+\s*=|\b(?:get|set|copy|new|test)-\w+\b", v):          # a PowerShell script
                    got += [x for y in _said(v)[:4] for x in _tokens(_joined(y), False)]
            hit_ = next((x for x in got if far(x, roots)), "")
            if hit_:
                return hit_
    return ""


def _next(a, at, root):
    """Where a command stands after "cd a". It never goes to another PC here: then it stays where it was."""
    p = os.path.normpath(os.path.join(at or os.getcwd(), _plain(a)))
    return p if said() or not (far(a, [at, root]) or far(p, [root])) else at


def real(p, root=None):
    full = os.path.join(root or os.getcwd(), _plain(p))
    if not said() and (far(p, [root]) or far(full, [root])):
        return _line(full)            # not looked at before a yes: the text has to do
    p = os.path.realpath(full)
    return os.path.normcase(re.sub(r"^\\\\\?\\(?=[a-zA-Z]:)", "", p)).rstrip("\\")


def _words(cmd):
    """Places in a command that are written without ./ in front: Private/n.txt, open('Private/n.txt'). Names alone: see _names."""
    cmd = re.sub(r"(?<![\w+.-])[\w+.-]+://\S+", " ", cmd)          # each pattern starts only where a word starts: long texts without spaces stay quick
    out = [x or y for a in QUOTED.findall(cmd) for x, y in QUOTED.findall(a[0] or a[1]) if re.search(r"[\\/]", x or y)]        # quotes in quotes
    for m in list(re.finditer(r"(?<![^\s\"'{}])([^\s\"'{}]*)\{([^{}\s,]*,[^{}\s]*)\}([^\s\"'{}]*)", cmd))[:20]:        # {a,b}/n.txt
        cmd += " " + " ".join(m[1] + x + m[3] for x in m[2].split(",")[:20])
    if re.search(r"\bgit\b", cmd):
        cmd += " " + " ".join(re.findall(r"(?<![\w~^./-])[\w~^./-]*:([^\s:\\/\"'][^\s:\"']*)", cmd))         # git show HEAD:Private/n.txt
    way = lambda w: re.match(r"[^\\/:~$%-][^\\/:]*[\\/]", w)
    return out + [w for x in dict.fromkeys((cmd, re.sub(r"[\"'^`]", "", cmd))) for w in re.split(r"[\s\"'`;|&<>(){},=@]+", x) if way(w)]


VERB = re.compile(r"""(?:^|[;|&(\n"'`{]|\b(?:sudo|do|then|xargs|time|env)\s|/c\s|-c\s|-command\s)\s*(ls|dir|gci|get-childitem|cat|type|gc|get-content|cp|copy|copy-item|cpi|xcopy|robocopy|mv|move|move-item|mi|rm|del|erase|ri|remove-item|rmdir|rd|tree|find|tar|zip|7z|rg|fd|ag|ack|grep|findstr|select-string|sls|head|tail|less|more|wc|stat|du|touch|mkdir|md|new-item|ni|chmod|compress-archive|rename-item|ren|rni|ii|invoke-item|start|explorer|code|notepad|import-csv|git\s+(?:add|mv|rm|grep|diff|blame|clean|checkout|restore|stash))(?:\.exe)?(?=\s)([^;|&\n]*)""", re.I)
AT = re.compile(r"""(?i)(?:\s-C|\s--prefix|\s--directory|\s--cwd|\s--work-tree|\s-workingdirectory|\s-literalpath|\s-path|\s-destination|\bjoin-path(?:\s+-path)?)[\s=]+(?:"([^"\n]+)"|'([^'\n]+)'|([^\s;|&"')]+))""")
SKIPS = re.compile(r"(?i)-{1,2}(m|pattern|filter|include|exclude|name|iname|e|x|g|i|I|type|encoding|ignore|exclude-dir|itemtype|regexp|message)$")
FILES = re.compile(r"""(?:\b(?:open|join|Path|listdir|scandir|walk|chdir|copy\w*|rmtree|i?glob|rglob|exists|isdir|isfile|readFile\w*|readdir\w*|writeFile\w*|createReadStream|resolve|require|Combine|GetF\w+|GetD\w+|Enumerate\w+|ReadAll\w+)|\bos\.(?:remove|stat|startfile|rename)|\b(?:shutil|subprocess)\.\w+)\s*\((?=([^()\n]{1,300}))""")
NAMED = re.compile(r"""(?<![\w.\[])[$]?(\w+)\s*=\s*[rRfu]?(["'])([^"'\n]{1,200})\2""")


def _names(t, known, command):
    """Names without any slash that are used as a place: cat Private, os.listdir("Private"), d = "Private" with open(d + ...). The same word in a sentence isn't one."""
    is_ = lambda x: os.path.normcase(x.strip()) in known or re.fullmatch(r"[^\s\\/:]{1,8}~\d(\.\w{1,3})?", x.strip())
    quoted = lambda x: [a or b for a, b in QUOTED.findall(x)]
    out = [x for m in FILES.finditer(t) for x in quoted(m[1])] + re.findall(r"""/\s*["']([^"'\n]{1,200})["']""", t)
    for m in NAMED.finditer(t):
        if is_(m[3]):
            v = re.escape(m[1])
            if re.search(r"""[$]?\b%s\b\s*(?:\+|/)|\{%s\}[\\/]|\(\s*%s\s*[,)]""" % (v, v, v), t):
                out.append(m[3])
    if command:
        out += [a or b or c for a, b, c in AT.findall(t)]
        for m in VERB.finditer(t):
            ws, look = [], re.match(r"(?i)(grep|rg|ag|ack|findstr|select-string|sls|git\s+grep)", m[1])
            rest, last = re.findall(r""""[^"\n]*"?|'[^'\n]*'?|[^\s"']+""", m[2]), ""
            for w in rest:
                if not SKIPS.match(last) and w[0] != "-":
                    ws.append(w.strip("\"'(){}[],"))
                last = w
            out += ws[1:] if look and not re.search(r"(?i)\s-(e|pattern)\b", m[2]) else ws
    return [x for x in out if is_(x)]


SENTENCE = re.compile(r"""((?:^|[;\n]|&&)[ \t]*(?:git[ \t]+commit[ \t]+-m|echo)[ \t]+)"[^"]*"(?=[ \t]*(?:$|[;\n]|&&))""")


def _unsaid(cmd):
    """Without words that are only said: git commit -m "...", echo "...". Only in plain commands: with a star, brackets, variables, a pipe or > anywhere in it everything counts."""
    cmd = str(cmd or "")
    return cmd if re.search(r"[*?\[\]{}()$%`|<>\\^!']", cmd) else SENTENCE.sub(r"\1_", cmd)


def _said(cmd):
    """The command as written, and with its own variables filled in: d=Private; cat $d/n.txt."""
    cmd = _unsaid(_plainer(cmd)); out = [cmd]; most = 60 if len(cmd) < 5000 else 3
    put = lambda t, k, v: re.sub(r"(?i)\$\{?(?:env:|script:|global:)?%s\}?(?!\w)|%%%s%%|!%s!" % ((re.escape(k),) * 3), lambda m: v, t)
    pairs = re.findall(r"""(?i)(?:^|[;|&(\n"'`{]|\bexport\s|\bset\s|\bdo\s|\bthen\s)\s*\$?(?:env:|script:|global:)?(\w+)\s*=\s*("[^"\n]*"|'[^'\n]*'|[^\s;|&]+)""", cmd)[:20]
    for k, v in pairs:
        out = [put(x, k, put(v.strip("\"'"), k, "")) for x in out]
    for k, vs in re.findall(r"""(?i)\bfor(?:each)?\s*\(?\s*\$?(\w+)\s+in\s+([^;\n)]+)""", cmd)[:5]:
        out = [put(x, k, v.strip("\"',@(")) for x in out for v in re.split(r"[\s,]+", vs.strip())[:20] if v.strip("\"',@(")][:most]
    return list(dict.fromkeys([cmd] + out))


def exact(p):
    """Where a path leads exactly as it will be opened: % or ' in a name is nothing special here."""
    return os.path.normcase(re.sub(r"^\\\\\?\\(?=[a-zA-Z]:)", "", os.path.realpath(p))).rstrip("\\")


def _meant(p, root=None):
    """What a path with * or ? in it stands for, up to the first folder that has one. A line of stars or a timetable (*/15 * * * *) is no path."""
    p = re.sub(r"^[\\/]{2}[?.][\\/]", "", str(p).strip().strip("\"'"))
    star = re.search(r"[*?\[]", p)
    if not star or len(p) > 400 or not (re.search(r"[^\W\d_]|[\\/]", p[:star.start()]) or re.match(r"[*?][\\/]+([\w*.-]*[^\W\d_]|\*)|[^\\/]*\[[^\\/\]]+\][^\\/]*[\\/]", p)):      # */note.txt, but not */15
        return []
    if far(p, [root]) and not said():
        return []
    ps = re.split(r"[\\/]+", p)
    n = next(i for i, x in enumerate(ps) if re.search(r"[*?\[]", x))
    try:
        top = real("/".join(ps[:n]) + "/" if n else ".", root)
        return [real(os.path.join(top, x)) for x in os.listdir(top) if fnmatch.fnmatch(x.lower(), ps[n].lower())][:300]
    except (OSError, ValueError):
        return []


def _escaped(v):
    """Git Bash also writes a space in a name as \\ followed by the space."""
    return [re.sub(r"\\([ '()&])", r"\1", x.strip("\"'")) for x in re.findall(r"(?:[^\s\\]|\\.)+", v) if "\\ " in x] if "\\ " in v else []


def _same(a, b):
    try:
        return os.path.samestat(os.stat(a), os.stat(b))
    except (OSError, ValueError):
        return False


@functools.lru_cache(256)
def _folder(f, _now):
    return real(f)


def folders(names):
    """[(as written, where it really leads)] of the blocked folders. Looked up again after half a minute, a network folder after ten."""
    out = []
    for f in names:
        n = str(f).strip().strip("\"'")
        if not n.strip("\\/ "):
            continue                    # empty, or only a slash: not a folder
        n = n + "\\" if re.fullmatch(r"[a-zA-Z]:", n) else n
        try:
            out.append((f, _folder(n, int(time.time() / (600 if re.match(r"[\\/]{2}", n) else 30)))))
        except (OSError, ValueError):
            pass
    return out


def _in(p, f, look=True):
    if (p + "\\").startswith(f + "\\"):
        return True
    if look and p.startswith("\\\\") and not f.startswith("\\\\") and os.path.isdir(f + "\\"):        # another name of the same folder (network name, mounted drive)
        while True:
            if _same(p, f + "\\"):
                return True
            up = os.path.dirname(p)
            if up == p:
                return False
            p = up
    return False


def hit(p, names, root=None, stars=True):
    """The blocked folder that p leads into, or None."""
    fs = folders(names)
    if not fs:
        return None
    try:
        ps = (_meant(p, root) if stars else []) + [real(p, root)]
    except (OSError, ValueError):
        return None
    look = said() or not far(p, [root])
    return next((n for n, f in fs if any(_in(x, f, look) for x in ps)), None)


def outside(paths, names):
    """Only the paths that lead into no blocked folder. For long lists: each folder is worked out once, links one by one."""
    fs, seen = folders(names), {}
    for p in paths:
        if not fs:
            yield p
            continue
        d, n = os.path.split(p)
        try:
            if d not in seen:
                seen[d] = exact(d)
            r = exact(p) if os.lstat(p).st_file_attributes & 0x400 else os.path.normcase(os.path.join(seen[d], n))      # 0x400: a link
        except (OSError, ValueError):
            continue
        if not any(_in(r, f) for _, f in fs):
            yield p


PATHS = re.compile(r"path|file|folder|dir|cwd|command|cmd|source|dest|root|glob|target", re.I)      # fields where a * stands for names


def places(args, root=None, only=None):
    """Everything in these arguments that could be a place on the disk."""
    out, todo = [], [(None, args)]
    while todo:
        k, v = todo.pop()
        if isinstance(v, dict):
            todo += v.items()
        elif isinstance(v, (list, tuple)):
            todo += [(k, x) for x in v]
        elif isinstance(v, str) and v and k not in WRITTEN and (only is None or k is None or only.search(str(k))):
            if "\n" not in v and len(v) < 1000 and not re.match(r"(?i)https?:|data:", v):
                out.append(v)
            out += [a or b for a, b in QUOTED.findall(v)] + PLACE.findall(v) + _escaped(v) + (_words(v) if str(k).lower() in ("command", "cmd") else [])
    return list(dict.fromkeys(out))


def blocked(args, names, roots=()):
    """The blocked folder that these arguments lead to or name, or None."""
    fs = folders(names)
    if not fs:
        return None
    raw = json.dumps(args, ensure_ascii=False)
    bash = re.sub(r"(^|[^\w.:\\*~%}-])\\(?:(?:mnt|cygdrive|proc\\cygdrive)\\)?([a-z])(?=\\)", r"\1\2:", flat(raw.replace("\\\\ ", " ")))
    texts = (flat(raw), flat(urllib.parse.unquote(raw)), bash)
    for n, f in fs:
        x = flat(n).strip().rstrip("\\")
        if len(x) > 3 and any(re.search(re.escape(x) + r"(?![\w-])", t) for t in texts):
            return n
    roots, args = list(roots) or [None], args if isinstance(args, dict) else {"path": args}
    code = {k: str(args[k]) for k in ("command", "script") if args.get(k)}
    said = _said(code["command"]) if "command" in code else []
    far = [d for c in said for r in roots for d in _gone(c, r)]         # cd Private; cat n.txt
    b = next(filter(None, (hit(d, names, None, False) for d in dict.fromkeys(far))), None)
    if b:
        return b
    roots = list(dict.fromkeys(roots + far)); there = {}
    for r in roots:         # what lies in each starting folder: a plain word that isn't a name there is no path
        try:
            there[r] = {os.path.normcase(x) for x in os.listdir(r or ".")}
        except (OSError, ValueError):
            there[r] = None
    known = set().union(*(x for x in there.values() if x))
    bare = lambda p: not re.search(r"[\\/.:~%$]", p.strip().strip("\"'").strip())
    free = {k: v for k, v in args.items() if k not in code}
    texts = said + ([code["script"]] if "script" in code else [])
    ps = places(free) + [p for x in texts for p in places({"command" if said else "script": x}) if not bare(p)]
    ps += [n for x in texts for n in _names(x, known, bool(said))]
    for p in dict.fromkeys(ps):
        for r in roots:
            if bare(p) and there[r] is not None and os.path.normcase(p.strip().strip("\"'").strip()) not in there[r]:
                continue
            b = hit(p, names, r, False)
            if b:
                return b
    for p in dict.fromkeys(places(free, only=PATHS) + [p for x in said for p in places({"command": x})]):
        if re.search(r"[*?\[]", p):
            b = next(filter(None, (hit(p, names, r) for r in roots)), None)
            if b:
                return b
    return None


LISTS = re.compile(r"\b(fd|ag|ack|get-childitem|gci|ls|dir|tree|rg|grep|findstr|where|rglob)\b|os\.walk|recursive\s*=\s*true|\*\*", re.I)
ONLY_VALUE = re.compile(r"(?i)\s-(filter|include|exclude|depth|erroraction|ea|attributes|e|m|a|b|c)[\s=]+[^\s;|]+")


def _bare(x, roots, given=False):
    """Where a command goes that names its place without any slash: "grep -r word src", "tar -cf a.tar .". Unpacking and moving single files go nowhere."""
    find = re.search(FIND, x, re.I)
    if find:            # its places stand before the first option
        out = []
        for w in x[find.end():].split():
            if w in ("-H", "-L", "-P"):
                continue
            if w[0] in "-(!\\":
                break
            out.append(w.strip("\"',()"))
        return out or ["."]
    words = [w.strip("\"',()") for w in ONLY_VALUE.sub(lambda m: " " if len(m[1]) > 1 or re.search(r"\b(grep|rg)\b", x, re.I) else m[0], x).split()]
    words = [w for w in words if w and w[0] not in "-/"]
    if re.search(r"\b(grep|rg)\b", x, re.I):
        at = next((i for i, w in enumerate(words) if re.search(r"(^|\\)(grep|rg)(\.exe)?$", w, re.I)), -1)
        words = words[at + 2:]          # the word after it is what is looked for
    there = [w for w in words if re.fullmatch(r"[^\\/:*?<>|]+", w) and not set(w) <= {"."} and any(os.path.isdir(os.path.join(r or ".", w)) for r in roots)]
    if LISTS.search(x):
        slash = any(re.search(r"[\\/]", w) for w in words) if re.search(r"\b(grep|rg)\b", x, re.I) else given
        return there + [w for w in words if set(w) <= {"."}] + (["."] if "*" in words else []) or ([] if slash else ["."])
    if re.search(r"\btar\b", x, re.I) and not re.search(r"\btar(\.exe)?\s+-?[a-z]*[cru]|--create", x, re.I):
        return []
    return there + (["."] if any(w in (".", "*") for w in words) else [])


CALLS = re.compile(r"""\b(?:os\.walk|walk|copytree)\(\s*(?P<a>(?:[^(),]|\([^()]*\))+)|\bi?glob\(\s*(?P<g>[^,()]+)[^()]*recursive\s*=\s*True|(?<![\w.])(?P<p>(?!i?glob\b)[\w.]+(?:\((?:[^()]|\([^()]*\))*\))?(?:\.\w+)?)\.(?:rglob\(|glob\(\s*[rR]?["'][^"']*\*\*)|make_archive\([^,()]*,[^,()]*(?:,\s*(?P<z>[^,()]+))?""")


def walks(text, here=None):
    """The folders that Python code goes all through, as far as they can be read from it: os.walk("src"), Path(".").rglob("*"), glob("**", recursive=True). None in the list = it can't be told."""
    def where(a, deep=0):
        a = a.strip()
        m = re.fullmatch(r"(?:pathlib\.)?Path\((.*)\)", a)
        if m:
            return where(m[1] or "'.'", deep)
        if a in ("os.getcwd()", "Path.cwd()", "pathlib.Path.cwd()", "os.curdir"):
            return "."
        if "__file__" in a and a.count("dirname") + a.count("parent") == 1:
            return here
        m = re.fullmatch(r"""[rRbBuU]?(["'])(.*?)\1""", a)
        if m:
            fixed = re.match(r"[^*?\[]*", m[2]).group()
            return fixed if fixed == m[2] and fixed else fixed[:max(fixed.rfind("/"), fixed.rfind("\\")) + 1] or "."
        m = deep < 3 and re.fullmatch(r"\w+", a) and re.search(r"(?m)(?:^|;)\s*%s\s*=(?!=)\s*([^#;\n]+)" % a, text)
        return where(m[1], deep + 1) if m else None
    return [where(m["a"] or m["g"] or m["p"] or m["z"] or "'.'") for m in CALLS.finditer(text)]


def _fixed(p):
    """src/**/x and src/* stand for all of src; src/*.txt only for files."""
    m = re.match(r"([^*?]*[\\/])?\*+(\.\*)?(?=[\\/]|$)", p)
    return (m[1] or ".") if m else p


def _plainer(cmd):
    """The folder a command is in, written as a dot; empty lines left out (thousands of them would take minutes)."""
    cmd = "\n".join(x for x in str(cmd or "").splitlines() if x.strip())
    return re.sub(r"(?i)\$\(pwd\)|\$\{?pwd\}?(?:\.path)?(?!\w)|\$\(get-location\)|%cd%|`pwd`", ".", cmd)


GOES = re.compile(r"""(?i)(?:^|[;|&(\n"'`{]|\bthen\b|\bdo\b|/c\s|-c\s|-command\s)\s*(?:cd|chdir|sl|pushd|set-location|push-location)\s+(?:-(?:path|literalpath)\s+|/d\s+)?(?:["']([^"'\n]+)["']|([^\s;|&"')]+))""")


def _gone(cmd, r):
    """The folders a command goes to on its way."""
    out, at = [], r
    for a, b in GOES.findall(_plainer(cmd)):
        try:
            to = _next(a or b, at, r)
            if to != at:
                at = to; out.append(at)
        except (OSError, ValueError):
            pass
    return out


def over(args, names, roots=()):
    """A command that goes through a whole tree with a blocked folder somewhere in it."""
    return next(filter(None, (_over(x, names, roots) for x in _said(args.get("command")))), None)


def _over(cmd, names, roots):
    cmd = re.sub(r"`[ \t]*\r?\n", " ", SWAPPED.sub(" ", cmd))
    if not WHOLE_TREE.search(cmd):
        return None
    fs = folders(names)
    named = lambda x: [a or b for a, b in QUOTED.findall(x) if re.search(r"[\\/]", a or b)] + PLACE.findall(x) + _escaped(x) + _words(x)
    def holds(p, at):
        try:
            p = real(p, at)
        except (OSError, ValueError):
            return None
        return next((n for n, f in fs if (f + "\\").startswith(p + "\\")), None)
    for r in list(roots) or [None]:
        at, ps = r, [(p, r) for p in named(cmd) if re.match(r"(?i)[a-z]:|file:|[\\/~%$]", p)]      # whole paths count wherever they stand
        if re.search(r"\b(grep|rg|ls|cp|tar|find)\b", cmd) and not re.search(r"\b(cmd|dir|findstr|xcopy|robocopy|where)\b", cmd, re.I):
            ps += [(p, r) for p in re.findall(r"(?<=\s)/(?:(?:mnt|cygdrive)/)?[a-z](?=$|[\s;|&])", cmd)]          # a whole drive in Git Bash
        for x in map(str.strip, re.split(r"[|;\n]|&&", cmd)):
            for a, b in GOES.findall(x):
                try:
                    at = _next(a or b, at, r)
                except (OSError, ValueError):
                    pass
            if not WHOLE_TREE.search(x):
                ps += [(p, at) for p in named(x)]
                continue
            code, find = walks(x), re.search(FIND, x, re.I)
            if code:
                ps += [(p or ".", at) for p in code]
            elif find:
                ps += [(p, at) for p in _bare(x, [at])]
            else:
                ps += [(p, at) for p in map(_fixed, named(x))] + [(p, at) for p in _bare(x, [at], bool(named(x)))]
        b = next(filter(None, (holds(p, a) for p, a in ps)), None)
        if b:
            return b
    return None


SCRIPT = r"(?:py|ps1|bat|cmd|sh|js|vbs)"


LOOKS = re.compile(r"""(?i)[\s("']*(?:cat|type|gc|get-content|head|tail|less|more|wc|grep|rg|findstr|select-string|sls|ls|dir|gci|get-childitem|cp|copy|copy-item|mv|move|move-item|ren|rename-item|rm|del|remove-item|code|notepad|diff|fc|stat|touch|new-item|git\s+(?:add|diff|log|show|status|blame|mv|rm|commit|checkout|restore|stash))(?:\.exe)?["']?(?=\s|$)""")
SORTS = re.compile(r"(?i)\s*(?:select-object|select|measure-object|measure|sort|sort-object|uniq|where-object|out-null|out-host|format-\w+|cd|echo)(?=\s|$)")


def _started(cmd):
    """The command, or nothing when every part of it only looks at files or moves them ("cat tool.py", "git add tool.py"). As soon as one part may start something, every script in it counts, copied ones too."""
    if any(re.search(r"[;|&\n`]", a or b) for a, b in QUOTED.findall(cmd)):
        return cmd
    ps = [x for x in re.split(r"\|\|?|&&|[&;\n`(]", cmd) if x.strip()]
    return "" if all(LOOKS.match(x) or SORTS.match(x) for x in ps) else cmd


def in_scripts(cmd, names, roots=()):
    """What a script that this command runs would do: (True, folder) = it names a blocked one, (False, folder) = it goes through a tree with one in it, None = neither."""
    cmd = _unsaid(_plainer(cmd)); starts = _started(cmd)
    for r in list(roots) or [None]:
        for d in [r] + _gone(cmd, r):
            for x in dict.fromkeys(re.findall(r"(?<![^\s\x22\x27;|&])[^\s\x22\x27;|&]+\.%s\b|(?<=[\x22\x27])[^\x22\x27]+\.%s(?=[\x22\x27])" % (SCRIPT, SCRIPT), starts)):
                try:
                    if not said() and far(x, [d, r]):
                        continue
                    f = real(x, d)
                    if not os.path.isfile(f) or os.path.getsize(f) > 2_000_000:
                        continue
                    with open(f, encoding="utf-8", errors="replace") as h:
                        text = "\n".join(x for x in h.read()[:200000].splitlines() if x.strip())
                except (OSError, ValueError):
                    continue
                b = blocked({"script" if f.lower().endswith((".py", ".js", ".vbs")) else "command": text}, names, [d])
                if b:
                    return True, b
                here = os.path.dirname(f); fs = folders(names)
                if f.endswith(".py"):
                    b = next((n for p in walks(text, here) if p for n, g in fs if (g + "\\").startswith(real(p, d) + "\\")), None)
                elif not f.endswith((".js", ".vbs")):
                    b = over({"command": re.sub(r"(?i)%~dp0|\$PSScriptRoot", lambda m: here + ("\\" if m[0][0] == "%" else ""), text)}, names, [d])
                if b:
                    return False, b
    return None


def script_says(b, top, below):
    """Said when a script that is started goes through a tree with a blocked folder in it."""
    return "This script goes through every folder there, and a blocked one is among them (%s). %s" % (b, instead(top, below, 'Let it start in a subfolder, for example "%s".') or "Let it start in another folder.")


def instead(top, below, only=None):
    """What to do in place of going through everything: names a subfolder that is fine."""
    try:
        x = next((x for x in sorted(os.listdir(top or ".")) if x[0] not in "._" and os.path.isdir(os.path.join(top or ".", x)) and not hit(os.path.join(top or ".", x), below, None, False)
                  and not any(hit(b, [os.path.join(top or ".", x)], None, False) for b in below)), "")
    except OSError:
        x = ""
    if only:
        return only % x if x else ""
    return "Name a subfolder instead%s, or the exact files." % (', for example "%s"' % x if x else "")


WRITES = re.compile(r"""(>\s*["']?|\b(set-content|out-file|add-content|copy-item|move-item|new-item|remove-item|rename-item|clear-content|tee-object|expand-archive|robocopy|cp|mv|del|rm|ren|sc|copy|move)\b[^|;&\n]*|\s(-outfile|-o|--out|--output)[\s=]+["']?)$""", re.I)
CHANGES = re.compile(r"""(set|add|clear)-content\b|out-file|-outfile|(copy|move|new|remove|rename|clear)-item|tee-object|archive|robocopy|\b(cp|mv|del|rm|ren|sc|ni|ri|copy|move|tar|echo)\b|\s(-o|--out|--output)\b|>|write|unlink|rmtree|replace|rename|delete|dump|extract|\bopen\(""", re.I)
QUIET = re.compile(r"\d?>&\d|\d?>\s*(\$null|nul)\b|write-(host|output|verbose|warning)", re.I)
GO = re.compile(r"\b(cd|chdir|sl|pushd|set-location|push-location)\b", re.I)


def written(cmd, names, roots=()):
    """The place in this command that is written to or taken away, when it is one of these."""
    for p, at, end in [(x.group(1) or x.group(2), x.start(), x.end()) for x in QUOTED.finditer(cmd)] + [(x.group(0), x.start(), x.end()) for x in PLACE.finditer(cmd)]:
        before = cmd[max(0, at - 300):at] + ("'" if cmd[at] in "\"'" else "")
        if (WRITES.search(before) or re.match(r"""["']?\s*,\s*["'][wax]""", cmd[end:end + 12])) and any(hit(p, names, r) for r in list(roots) or [None]):
            return p
    return None


def changes(cmd, names, roots=()):
    """One of these places is named and something is written, moved or taken away anywhere in the same command. Stricter than written()."""
    if not CHANGES.search(QUIET.sub(" ", cmd)):
        return None
    fs = folders(names)
    for p in places({"command": cmd}):
        for r in list(roots) or [None]:
            try:
                q = real(p, r)
            except (OSError, ValueError):
                continue
            if any(_in(q, f, said() or not far(p, [r])) or GO.search(cmd) and (f + "\\").startswith(q + "\\") for _, f in fs):
                return p
    return None


def keep(p, folders):
    """p, unless it leads into a blocked folder."""
    b = hit(p, folders)
    if not b and folders:
        q = exact(p)
        b = next((n for n, f in globals()["folders"](folders) if _in(q, f)), None)
    if b:
        raise NoGo("This path is blocked in Settings (%s)." % b)
    return p


HERE = r"(127\.0\.0\.1|localhost|0\.0\.0\.0|\[::1\])(:(\d+|%d|\{\w*\}|\$\w+))?"
WEB = r"com|org|net|io|dev|app|ai|co|me|info|biz|xyz|sh|gg|to|tv|cc|ws|site|online|cloud|link|eu|us|uk|ca|au|de|at|ch|fr|nl|be|it|es|pt|pl|cz|se|no|dk|fi|ru|ua|cn|jp|kr|in|br|mx|tr"


def only_here(blob):
    """Do all web addresses in this text stay on this PC? Without any clear address, or with one that could be elsewhere: no."""
    blob = re.sub(r"https?://www\.w3\.org/[\w/#.-]*", " ", blob.lower())          # the name of a file type, not an address
    hosts = [h.rstrip(".,;)]}" if not h.startswith("[") else ".,;)}") for h in re.findall(r"[a-z][a-z0-9+.-]*://([^/\s\"'`?#\\<>]+)", blob)]
    if not all(re.fullmatch(HERE, h) for h in hosts):
        return False
    rest = re.sub(r"[a-z][a-z0-9+.-]*://[^\s\"'`<>]*", " ", blob)
    rest, n = re.subn(r"(?<![\w.@/-])" + HERE + r"(?=[/:])(?![^\s\"']*@)[^\s\"',;]*", " ", rest)           # localhost:5000/upload
    if re.search(r"[\w.-]@[a-z0-9-]+\.|(?<![\w.])\d{1,3}(\.\d{1,3}){3}(?![\w.])|(?<![\w\\/.-])([a-z0-9-]+\.)+[a-z]{2,}(:\d+)?/|(?<![\w\\/.-])([a-z0-9-]+\.)+(%s)\b(?![\w(\\])" % WEB, rest):
        return False
    if not hosts and re.search(r"(?<![\w\\/.-])[a-z][\w-]*:\d+/", rest):          # nas:5000/x
        return False
    return bool(hosts or n)
