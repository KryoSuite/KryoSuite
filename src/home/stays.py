# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""stays.py - after every change of a program file the program itself looks: does it still load, and is a class or function gone that others still use?
One short line for the AI, at once. Nothing is changed and nothing is forbidden. Only rules, no model. Quiet when all is well.
Python is really read; JSON too. For other languages only names at the start of a line are compared, nothing is said about whether they load."""
import ast, json, os, re

PY = (".py", ".pyw")
KINDS = {".js": "js", ".mjs": "js", ".ts": "js", ".tsx": "js", ".jsx": "js", ".cs": "cs", ".java": "cs", ".cpp": "cpp", ".cc": "cpp", ".h": "cpp", ".hpp": "cpp", ".rs": "rs", ".go": "go", ".lua": "lua", ".gd": "gd"}
FAMILY = {"js": (".js", ".mjs", ".ts", ".tsx", ".jsx", ".html", ".htm"), "cs": (".cs", ".java"), "cpp": (".cpp", ".cc", ".h", ".hpp", ".c"), "rs": (".rs",), "go": (".go",), "lua": (".lua",), "gd": (".gd", ".tscn")}
NAMES = {"js": r"(?m)^(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function\*?|class|const|let|var)\s+([A-Za-z_$][\w$]*)",
         "cs": r"(?m)^[ \t]*(?:\[[^\]\n]*\][ \t]*)*(?:(?:public|private|protected|internal|static|sealed|abstract|partial|final|readonly|file)[ \t]+)*(?:class|struct|interface|enum|record)[ \t]+([A-Za-z_]\w*)",
         "cpp": r"(?m)^(?:class|struct|enum(?:[ \t]+class)?|union|namespace)[ \t]+([A-Za-z_]\w*)(?![^\n]*;[ \t]*$)",
         "rs": r"(?m)^(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?(?:fn|struct|enum|trait|mod|const|static|type)\s+([A-Za-z_]\w*)",
         "go": r"(?m)^(?:func|type|var|const)\s+([A-Za-z_]\w*)", "lua": r"(?m)^(?:local\s+)?function\s+([A-Za-z_][\w.:]*)", "gd": r"(?m)^(?:func|class|class_name|signal|const)\s+([A-Za-z_]\w*)"}
SKIP = {"node_modules", ".git", "__pycache__", "bin", "obj", "dist", "build", "target", ".venv", "venv", "site-packages", "library"}
ROUGH = re.compile(r"(?m)^(class|def|async def)\s+([^\W\d]\w*)")          # for a text that didn't load before: only what stands at the start of a line
FILES, SIZE = 600, 400000


def _tree(t):
    """-> (tree or None, what is wrong)"""
    try:
        return ast.parse(t.lstrip("\ufeff")), ""
    except SyntaxError as e:
        return None, "line %s: %s" % (e.lineno or "?", (e.msg or "it isn't right").split("\n")[0][:120])
    except (ValueError, RecursionError, MemoryError):
        return None, ""


def _of(tree):
    """The names at the top of a Python file, also those inside if/try there."""
    out, todo = {}, list(tree.body)
    while todo:
        n = todo.pop(0)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out[n.name] = "class" if isinstance(n, ast.ClassDef) else "function"
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            for t in n.targets if isinstance(n, ast.Assign) else [n.target]:
                out.update({x.id: "name" for x in ast.walk(t) if isinstance(x, ast.Name)})
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            out.update({(a.asname or a.name).split(".")[0]: "name" for a in n.names})
        elif isinstance(n, (ast.If, ast.Try, ast.With)):
            for part in ("body", "orelse", "finalbody"):
                todo += getattr(n, part, None) or []
            for h in getattr(n, "handlers", None) or []:
                todo += h.body
    return out


def _uses(tree, stem, own):
    """What a Python file reads: of this file itself (own) or of the module `stem`."""
    out, made, also = set(), set(), {stem}
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            if (n.module or "").split(".")[-1] == stem:
                out |= {a.name for a in n.names}
            also |= {a.asname or a.name for a in n.names if a.name == stem}
        elif isinstance(n, ast.Import):
            also |= {a.asname for a in n.names if a.asname and a.name.split(".")[-1] == stem}
    for n in ast.walk(tree):
        if own and isinstance(n, ast.Name):
            (out if isinstance(n.ctx, ast.Load) else made).add(n.id)
        elif own and isinstance(n, ast.arg):
            made.add(n.arg)
        elif own and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            made.add(n.name)
        elif own and isinstance(n, (ast.Import, ast.ImportFrom)):
            made |= {(a.asname or a.name).split(".")[0] for a in n.names}
        elif own and isinstance(n, ast.ExceptHandler) and n.name:
            made.add(n.name)
        elif not own and isinstance(n, ast.Attribute):
            v = n.value
            if (v.id if isinstance(v, ast.Name) else v.attr if isinstance(v, ast.Attribute) else "") in also:
                out.add(n.attr)
    return out - made if own else out


def _others(p, root, ends):
    """The program files around it, not more than FILES."""
    top = os.path.realpath(root) if root else os.path.dirname(p); n = 0
    if not os.path.normcase(p).startswith(os.path.normcase(top).rstrip("\\/") + os.sep):
        top = os.path.dirname(p)
    for d, ds, fs in os.walk(top):
        ds[:] = [x for x in ds if x.lower() not in SKIP and not x.startswith(".") and not os.path.islink(os.path.join(d, x))]
        for f in fs:
            q = os.path.join(d, f)
            if f.lower().endswith(ends) and os.path.normcase(q) != os.path.normcase(p):
                n += 1
                if n > FILES:
                    return
                try:
                    if os.path.getsize(q) <= SIZE:
                        with open(q, encoding="utf-8-sig", errors="replace") as h:
                            yield q, h.read()
                except OSError:
                    pass


def look(p, old, new, root=None):
    """old = the text before (None = the file is new). -> "" or one line for the AI."""
    end = os.path.splitext(p)[1].lower(); f = os.path.basename(p)
    if old == new or len(new) > SIZE * 3:
        return ""
    if end == ".json":
        try:
            json.loads(new.lstrip("\ufeff")); return ""
        except ValueError as e:
            try:
                json.loads((old or "").lstrip("\ufeff"))
            except ValueError:
                if old is not None:
                    return ""          # it wasn't plain JSON before either: settings with remarks and the like
            return "[KryoSuite: %s is saved, but it can't be read as JSON now: %s.]" % (f, str(e)[:120])
    if end in PY:
        now, bad = _tree(new)
        if bad:
            return "[KryoSuite: %s is saved, but it doesn't load now: %s.]" % (f, bad)
        was = _tree(old or "")[0]
        if not now:
            return ""
        a, b = _of(was) if was else {n: "class" if k == "class" else "function" for k, n in ROUGH.findall(old or "")}, _of(now); gone = [x for x in a if x not in b]
        if not gone or any(isinstance(n, ast.ImportFrom) and n.names[0].name == "*" for n in now.body):
            return ""
        stem = os.path.splitext(f)[0] if f != "__init__.py" else os.path.basename(os.path.dirname(p)); at = {}
        for x in _uses(now, stem, True) & set(gone):
            at.setdefault(x, []).append(f + " itself")
        for q, t in _others(p, root, PY):
            if stem in t and any(x in t for x in gone):
                tree = _tree(t)[0]
                for x in (_uses(tree, stem, False) & set(gone)) if tree else ():
                    at.setdefault(x, []).append(os.path.basename(q))
        kind = a
    elif end in KINDS:
        k = KINDS[end]; r = re.compile(NAMES[k]); b = set(r.findall(new)); gone = [x for x in dict.fromkeys(r.findall(old or "")) if x not in b]; at = {}; kind = {}
        if not gone:
            return ""
        word = {x: re.compile(r"(?<![\w$.])%s(?=\s*[(.<]|\s+\w)" % re.escape(x)) for x in gone}; clean = lambda t: re.sub(r"(?s)/\*.*?\*/|(?m:(?://|--|#)[^\n]*$)", " ", t)
        for q, t in [(p, new)] + list(_others(p, root, FAMILY[k])):
            if any(x in t for x in gone):
                t = clean(t)
                for x in gone:
                    if word[x].search(t) and (q == p or x not in r.findall(t)):
                        at.setdefault(x, []).append(f + " itself" if q == p else os.path.basename(q))
    else:
        return ""
    lost = [x for x in gone if x in at]
    if not lost:
        return ""
    one = "; ".join("%s%s (used in %s%s)" % ("%s " % kind[x] if kind.get(x) not in (None, "name") else "", x, ", ".join(at[x][:3]), " and %d more" % (len(at[x]) - 3) if len(at[x]) > 3 else "") for x in lost[:4])
    return "[KryoSuite: with this change %s is gone from %s: %s. If you didn't mean that, put it back now. If you did, change the places that use it, too.]" % ("something others need" if len(lost) == 1 else "more than one thing others need", f, one)


def say(p, old, new, root=None):
    """The same as an extra line below the result. A fault in here never costs the step."""
    try:
        t = look(p, old, new, root)
    except Exception:
        return ""
    return "\n" + t if t else ""
