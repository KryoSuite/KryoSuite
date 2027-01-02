# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""plans.py: free, complete plans that come with KryoSuite, read by the AI one task or one chapter part at a time, never whole.
The model writes game-engine-plan/<file> or game-engine-plan/<file>#<part> into read_file. A folder of that name in the person's own working folder comes first."""
import os, re

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plans")
NAME, WHOLE, MOST, PART = "game-engine-plan", 12000, 40000, 9000          # letters: a file given whole; one answer; one chapter part beside a task
WHERE = re.compile(r"^(?:\.[\\/])?game-engine-plan(?:[\\/]([^#]*))?(?:#(.+))?$", re.I)


def mine(path, root):
    m = WHERE.match(str(path or "").strip())
    return m if m and not os.path.exists(os.path.join(root, NAME)) else None


def _heads(t):
    return [(m.start(), len(m[1]), m[2].strip()) for m in re.finditer(r"(?m)^(#{1,5}) (.+)$", re.sub(r"(?ms)^```.*?^```", lambda c: re.sub(r"(?m)^#", " ", c[0]), t))]


def _part(t, n):
    """The chapter part with this number, with everything below it."""
    H = _heads(t); i = next((k for k, h in enumerate(H) if re.match(r"\W*%s(?![\d.]*\d)" % re.escape(n), h[2])), None)
    if i is None:
        return ""
    end = next((h[0] for h in H[i + 1:] if h[1] <= H[i][1]), len(t))
    return t[H[i][0]:end].strip()


def _list(t, name):
    return "%s is long, so this is only its list. Read one part: %s/%s#<number>\n%s" % (name, NAME, name, "\n".join("  " * (h[1] - 1) + h[2] for h in _heads(t)))


def _tasks(t):
    """The list of all tasks: number and name."""
    out = []
    for l in t.splitlines():
        a = re.match(r"### (M\d+\b.*)", l); b = re.match(r"\| (M\d+\.\d+) \| \*\*(.+?)\*\*", l)
        if a or b:
            out.append(a[1] if a else "  %s %s" % (b[1], b[2]))
    return "All tasks in order. Read one: %s/16-ImplementationPlan.md#M0.1\n%s" % (NAME, "\n".join(out))


def _task(t, n):
    lines = t.splitlines(); i = next((k for k, l in enumerate(lines) if re.match(r"\| %s \|" % re.escape(n), l)), None)
    if i is None:
        return ""
    k = next(j for j in range(i, -1, -1) if lines[j].startswith("### ")); h = next(j for j in range(i, k, -1) if lines[j].startswith("| ID"))
    out = ["\n".join([x for x in lines[k:h] if x.strip()] + [lines[h], lines[h + 1], lines[i]])]
    for f, s in dict.fromkeys(re.findall(r"\[(\d\d-[\w-]+\.md) \u00a7([\d.]*\d)", lines[i])):
        p = _part(_file(f), s) if f[:2] != "16" else ""
        if p:
            out.append("----- %s, part %s -----\n%s" % (f, s, p if len(p) <= PART else p[:PART] + "\n[This part goes on: read %s/%s#%s]" % (NAME, f, s)))
    return "\n\n".join(out)


def _file(name):
    base = os.path.realpath(os.path.join(HERE, NAME)); p = os.path.realpath(os.path.join(base, name))
    if os.path.commonpath([base, p]) != base or not os.path.isfile(p) or not re.search(r"(?i)(?:\.(?:md|txt)|LICENSE)$", p):
        raise ValueError("There is no text %s in the plan. Read %s/README.md first." % (name, NAME))
    with open(p, encoding="utf-8") as f:
        return f.read()


def read(m, start=0):
    name = (m[1] or "").strip(" /\\").replace("\\", "/") or "README.md"; part = (m[2] or "").strip(" #\u00a7"); t = _file(name); plan = name.startswith("16-")
    if part:
        out = _task(t, part.upper()) if plan and re.match(r"(?i)M\d+\.\d+$", part) else _part(t, part)
        if not out:
            raise ValueError("There is no part %s in %s. Read %s/%s without a part to see its list." % (part, name, NAME, name))
    else:
        out = t if len(t) <= WHOLE else _tasks(t) if plan else _list(t, name)
    at = max(0, int(start or 0))
    return out[at:at + MOST] + ("\n\n[Letters %d to %d of %d. Go on with start=%d.]" % (at, at + MOST, len(out), at + MOST) if len(out) > at + MOST else "")
