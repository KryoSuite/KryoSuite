# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""whole.py - a file is never quietly replaced by half of it.
- A step that was cut off by the length limit writes nothing.
- A file is written beside the old one first and then takes its place, so a missing text, a full disk or a stop in the middle leaves the old file as it was.
- A longer file isn't written over with a much shorter text, or with one from a model that has read only its beginning: the model hears why, once. Does it insist, the file is saved, the person is told, and the old one stays beside it.
- A file that is written in parts stays beside the old one until its last part is there."""
import json, os, re, time

K = None
MORE, UNDONE = "<<<" + "MORE>>>", ".unfinished"
SMALL, MUCH, SOME = 2000, 0.6, 0.95          # letters from which on it is looked at; much shorter; shorter, for a model that hasn't read all of it
GAP = re.compile(r"(?im)^[ \t]*(?://|#|/\*|<!--|--|;|\*)?[ \t]*(?:\.\.\.|\u2026)[ \t]*[(\[]?(?:the )?(?:rest|remaining|existing|previous|other|same|unchanged|omitted)\b[^\n]*$"
                 r"|^[ \t]*(?://|#|/\*|<!--|--)[ \t]*[(\[]?(?:the )?(?:rest|remainder|remaining)\b[^\n]{0,60}\b(?:unchanged|same|omitted|as before|goes here)\b[^\n]*$")


def text(args, *names):
    """The texts of a step, before any file is touched."""
    for n in names:
        if not isinstance(args.get(n), str):
            raise ValueError("%s is missing in this step, so nothing was changed. Call it again with it." % n)
        try:
            args[n].encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("%s has a broken character in it, so nothing was changed. Call it again without it." % n)
    return [args[n] for n in names]


def save(p, t):
    """All of it or nothing."""
    p = os.path.realpath(p); new = "%s.%d-%d.new" % (p, os.getpid(), time.time_ns() % 10 ** 9)
    try:
        with open(new, "w", encoding="utf-8") as f:
            f.write(t); f.flush(); os.fsync(f.fileno())
        if os.path.exists(p) and not os.access(p, os.W_OK):
            raise PermissionError(13, "The file is write-protected", p)
        for n in range(6):
            try:
                os.replace(new, p); return
            except PermissionError:          # another program looks at it right now
                if n == 5:
                    raise
                time.sleep(0.1 * (n + 1))
    finally:
        if os.path.exists(new):
            os.remove(new)


def _read(p):
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def _same(chat, path, p):
    try:
        return os.path.normcase(K.in_workspace(str(path), K._roots(chat)[0], chat)) == os.path.normcase(p)
    except Exception:
        return False


def known(chat, p):
    """Has the model seen this file to its end in this chat, or written it itself?"""
    at, asked = 0, {}
    for m in chat.get("messages") or []:
        for c in m.get("tool_calls") or []:
            f = c.get("function") or {}
            if str(f.get("name", "")).endswith(("read_file", "write_file")):
                asked[c.get("id")] = f
        f = asked.get(m.get("tool_call_id")) if m.get("role") == "tool" else None
        if not f:
            continue
        try:
            a = f["arguments"] if isinstance(f["arguments"], dict) else json.loads(f["arguments"])
            start = max(0, int(a.get("start") or 0))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        t = str(m.get("content") or "")
        if t.startswith(("Error", "Not ", "Blocked", "The user ")) or not _same(chat, a.get("path"), p):
            continue
        if f["name"].endswith("write_file"):
            at = float("inf") if t.startswith("written:") else at
        elif start <= at:
            more = re.search(r"\[KryoSuite: characters \d+ to (\d+) of \d+\. The file goes on", t[-400:])
            cut = "this result is cut off here" in t[-600:] or len(t) == 30000          # the second: older chats, where it was cut without a word
            at = max(at, int(more[1])) if more else max(at, len(t)) if cut else float("inf")
    return at == float("inf")


def _again(t, n):
    """Is it the same text once more, about? Another one is looked at anew."""
    return abs(len(t) - n) <= 0.1 * n


def _lines(t):
    return t.count("\n") + 1


def doubt(chat, p, t):
    """Why this text shouldn't take the place of the file, or ""."""
    old = _read(p); o, n = len(old), len(t)
    if o < SMALL:
        return ""
    gap = next((g[0].strip() for g in GAP.finditer(t) if g[0].strip() not in old), "")
    all_ = chat is None or known(chat, p)
    if not gap and n >= o * (MUCH if all_ else SOME):
        return ""
    return "%s has %d lines (%d characters), your text has %d (%d).%s%s Writing it would take the rest away, so nothing was changed." % (
        os.path.basename(p), _lines(old), o, _lines(t), n, "" if all_ else " You haven't read that file to its end.", " Your text says \"%s\" instead of the lines themselves." % gap[:80] if gap else "")


def write(chat, p, t):
    """write_file over a file that is there. -> the path that was written."""
    asked = chat.setdefault("_whole", {}) if chat else {}; key = os.path.normcase(p); old = _read(p)
    if chat and t.rstrip().endswith(MORE) and old.strip() and MORE not in old:          # the first part of several
        to = p + UNDONE
        if os.path.exists(to) and os.path.normcase(to) not in (chat.get("_parts") or []):
            K.keep_copy(to)
        save(to, t)
        for k in ("_parts", "own_files"):
            chat[k] = list(dict.fromkeys((chat.get(k) or []) + [os.path.normcase(to)]))[-500:]
        return to
    why = doubt(chat, p, t) if chat else ""
    if why and not (key in asked and _again(t, asked[key])):
        asked[key] = len(t); K.log("whole: a shorter text for a longer file was held back (%d instead of %d)" % (len(t), len(old)))
        raise ValueError(why + " To change a place in it use edit_file. To write it anew, read it to its end first and write all of it. Only if the rest really is to go: call write_file once more.")
    K.keep_copy(p); save(p, t); asked.pop(key, None)
    if why:
        _say(chat, p, old, t)
    return p


def claude(q):
    """Claude Code's own write step, before it runs (nogo_hook.py). It reads a file before it writes over it, so only much shorter texts and left-out parts are looked at. Once: what was said stands in its own record of the talk."""
    a = q.get("tool_input") or {}; p, t = a.get("file_path"), a.get("content")
    if q.get("tool_name") != "Write" or not isinstance(p, str) or not isinstance(t, str):
        return ""
    why = doubt(None, os.path.join(q.get("cwd") or "", p), t)
    if not why:
        return ""
    try:
        with open(q["transcript_path"], "rb") as f:
            f.seek(0, 2); f.seek(max(0, f.tell() - 3000000)); said = f.read().decode("utf-8", "replace")
    except (OSError, KeyError, TypeError):
        said = ""
    head = re.escape(why.split(", your text has")[0])
    if any(_again(t, int(n)) for n in re.findall(head + r", your text has \d+ \((\d+)\)", said)):
        return ""
    return why + " To change a place in it use Edit. To write it anew, write all of it. Only if the rest really is to go: call Write once more."


TEXT = re.compile(r"(?i)\.(?:c|cc|cpp|cxx|h|hh|hpp|inl|cs|java|kt|rs|go|py|pyw|js|mjs|jsx|ts|tsx|css|scss|html?|xml|json|ya?ml|toml|ini|cfg|md|txt|rst|lua|gd|glsl|hlsl|vert|frag|sql|sh|ps1|bat|cmd|cmake|php|rb|swift|svg)$")


def after(chat, rec):
    """The answer is over: which text files are much shorter now, or still wait for their next part? For every way a file can be changed that isn't seen beforehand (OpenCode, commands). Only said, nothing is changed."""
    out = []
    for c in (rec or {}).get("changed") or []:
        was, now = (rec["files"].get(c["rel"]) or [0])[0], (c.get("after") or [0])[0]; p = os.path.join(rec["root"], c["rel"])
        if c.get("what") != "changed" or c.get("late") or not TEXT.search(p) or os.path.normcase(os.path.realpath(p)) in (chat.get("_said_short") or []):
            continue
        if was >= SMALL and now < MUCH * was:
            out.append("%s is much shorter now (%d KB instead of %d KB)" % (os.path.basename(p), round(now / 1024), round(was / 1024)))
        elif now < 4e6 and _read(p).rstrip().endswith(MORE):
            out.append("%s isn't finished, its last part is missing" % os.path.basename(p))
    chat.pop("_said_short", None)
    if out:
        K.publish("notice", {"text": "%s%s. The version from before this answer is kept, you can put it back below the answer." % ("; ".join(out[:3]), " and %d more" % (len(out) - 3) if len(out) > 3 else ""), "toast": True, "keep": True}, chat.get("id"))
    return out


def _say(chat, p, old, t):
    if chat:
        chat["_said_short"] = (chat.get("_said_short") or [])[-50:] + [os.path.normcase(os.path.realpath(p))]
    K.publish("notice", {"text": "%s is much shorter now: %d lines instead of %d. The old one is kept beside it." % (os.path.basename(p), _lines(t), _lines(old)), "toast": True, "keep": True}, (chat or {}).get("id"))


def part(chat, p, old):
    """edit_file: a further part of a file that is being written in parts belongs to the one beside it."""
    to = p + UNDONE
    return to if chat and MORE in old and os.path.normcase(to) in (chat.get("_parts") or []) and os.path.isfile(to) else p


def edited(chat, p, t):
    """Saves the changed text. -> the path: a file in parts takes the place of the old one with its last part."""
    parts = (chat or {}).get("_parts") or []
    if os.path.normcase(p) not in parts:
        K.keep_copy(p); save(p, t); return p
    save(p, t)
    if MORE in t:
        return p
    real = p[:-len(UNDONE)]; old = _read(real)
    if os.path.exists(real):
        K.keep_copy(real)
    save(real, t); os.remove(p); chat["_parts"] = [x for x in parts if x != os.path.normcase(p)]
    if len(old) >= SMALL and len(t) < MUCH * len(old):
        _say(chat, real, old, t)
    return real
