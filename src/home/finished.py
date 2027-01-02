# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""finished.py: OpenCode and Claude Code write into finished things of this chat in My Creations without a word. The version before is kept beside it.
before.py keeps what lies in the chat's own folder; My Creations is another place. Copies are taken before the answer, looked at when it ends, and a restart in between is caught up on.
Nothing in here may stop or spoil an answer: every way in catches its own faults."""
import hashlib, json, os, re, shutil
import filing

K = None
ONE, ALL, MOST = 300 << 20, 600 << 20, 200          # a file; all of one answer; how many


AWAY = re.compile(r"(?i)\b(?:delet\w*|remov\w*|get rid|throw\w* (?:\w+ ){0,3}away|trash|bin|clean\w*|l\u00f6sch\w*|entfern\w*|supprim\w*|borr\w*|elimin\w*)\b")          # the person asked for it to go


def start(k):
    global K
    K = k


def _box(cid):
    return os.path.join(K.DATA, "finished", str(cid))


def _sum(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def theirs(chat):
    """The finished files of this chat in My Creations, the newest first."""
    ps = [p for m in chat.get("messages") or [] for p in m.get("made") or []] + list(chat.get("ho_made") or []); out = {}
    for p in reversed(ps):
        if isinstance(p, str) and filing.inside(p) and os.path.isfile(p) and not os.path.islink(p):
            out.setdefault(os.path.normcase(os.path.abspath(p)), os.path.abspath(p))
    return list(out.values())[:MOST]


def begin(chat):
    try:
        if not chat.get("id"):
            return
        end(chat, None)                      # an answer that was cut off by a restart
        d, room, rows = _box(chat["id"]), ALL, []
        for i, p in enumerate(theirs(chat)):
            s = os.stat(p)
            if s.st_size > min(ONE, room):
                continue
            os.makedirs(d, exist_ok=True); c = os.path.join(d, "%d.bin" % i); shutil.copyfile(p, c); s2 = os.stat(p)
            if (s2.st_size, s2.st_mtime_ns) != (s.st_size, s.st_mtime_ns):
                continue
            room -= s.st_size; rows.append([p, c, s.st_size, s.st_mtime_ns])
        if rows:
            with open(os.path.join(d, "list.json"), "w", encoding="utf-8") as f:
                json.dump(rows, f)
    except Exception as e:
        K.log("finished files, before: %s" % type(e).__name__)


def _beside(p):
    stem, ext = os.path.splitext(p)
    for i in range(1, 1000):
        q = "%s-before%s%s" % (stem, "" if i == 1 else "-%d" % i, ext)
        if not os.path.lexists(q):
            return q
    raise OSError("no free name")


def end(chat, emit):
    """-> the copies that were put beside a changed file"""
    kept, over = [], True
    try:
        d = _box(chat["id"]); f = os.path.join(d, "list.json")
        if not os.path.isfile(f):
            return []
        with open(f, encoding="utf-8") as h:
            rows = json.load(h)
        for p, c, size, at in rows:
            try:
                s = os.stat(p) if os.path.isfile(p) else None
                if s and (s.st_size, s.st_mtime_ns) == (size, at) or not os.path.isfile(c) or s and s.st_size == size and _sum(p) == _sum(c):
                    continue
                if not s and (AWAY.search(K.last_user_text(chat) or "") or not os.path.isdir(os.path.dirname(p))):          # asked for, or the whole thing was moved: that is theirs
                    continue
                q = _beside(p) if s else p; shutil.copyfile(c, q)
                if s:
                    filing.set_card(q, dict(filing.card(p) or {}, chat=chat["id"]))
                kept.append((p, q, bool(s)))
            except OSError as e:
                over = False; K.log("finished files, one not kept: %s" % type(e).__name__)
        if over:
            shutil.rmtree(d, ignore_errors=True)          # our own copies of this answer
        if kept and emit:
            n = lambda i: ", ".join(os.path.basename(x[i]) for x in kept[:3]) + (" and %d more" % (len(kept) - 3) if len(kept) > 3 else "")
            emit("notice", "This answer changed %s. The version before is kept beside it: %s." % (n(0), n(1)) if all(x[2] for x in kept) else "This answer changed or removed %s. The version before is kept in the same folder: %s." % (n(0), n(1)))
    except Exception as e:
        K.log("finished files, after: %s" % type(e).__name__)
    return [q for _, q, _ in kept]
