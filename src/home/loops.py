# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
""" (A1 and A2): a model that goes round in circles is stopped by KryoSuite, not by the person.
  Mouth    watches what is being written: the answer, the thinking and a long step. At a circle it raises Looped; what was written is cut back to one round.
  Steps    the same step with the same result again and again: told once, stopped the next time.
Nothing here knows a model's name. No wish, no text and no step is written into the log."""
import hashlib, json, re, time
import aimless

NOT = re.compile(r"(?i)\b(?:how many|how much|many|some|several|few|all|at|other|old|most|mal|a few|free|real|office|opening) times\b|\b(?:don'?t|do not|never|stop|without|no|avoid|nicht|ohne) (?:\w+ ){0,2}(?:repeat\w*|wiederhol\w*)|\b(?:keeps?|kept|is|was|were|just|only|are|you) repeating\b|\bwhy\b[^.?!]{0,60}\brepeat\w*")          # talk about times and repeats, no wish for them
ASKED = re.compile(r"(?i)\b(?:times|mal|fois|veces|volte|vezes|keer|raz|repeat\w*|wiederhol\w*|r[ée]p[èeé]t\w*|repit\w*|ripet\w*|over and over|immer wieder|lots of|endless\w*)\b|\b\d{2,}\s*x\b|[次回遍]")
LEAST = 1000            # letters that must be the same circle before anything is stopped
HINT = {
    "answer": "(KryoSuite, not the user: you began to write the same thing again and again. The repeats were removed. Go on after the last line with what is still missing, in new words, or end the answer if nothing is missing. Don't mention this message.)",
    "thinking": "(KryoSuite, not the user: you were thinking in circles. Decide now with what you know and give the answer. Don't mention this message.)",
    "step": "(KryoSuite, not the user: your last step held the same lines again and again, so it wasn't run. Do it once more, shorter and without repeats. Don't mention this message.)"}
SAY = "it kept writing the same thing over and over, also in a second try with other settings. Small models do that more often. A bigger size of this model, or another one from Settings, Add features, helps."


class Enough(Exception):
    """it thought as long as makes sense on this PC, or the person pressed "Answer now"."""
    def __init__(self, reasoning, asked):
        super().__init__("enough thinking"); self.reasoning, self.asked = reasoning, asked


NOW = "(KryoSuite, not the user: you have thought long enough. Answer now with what you have. Your last thoughts were: %s\nDon't mention this message.)"
ENOUGH = "That is enough thinking. Now the answer."


class Looped(Exception):
    def __init__(self, where, content, reasoning, cut=0):
        super().__init__("circle in " + where); self.where, self.content, self.reasoning, self.cut = where, content, reasoning, cut


def _flat(t):
    return re.sub(r"\s+", " ", re.sub(r"\d+", "0", t)).strip().lower()


def _small(unit):
    """abab -> ab"""
    for n in range(1, len(unit) // 2 + 1):
        if len(unit) % n == 0 and unit == unit[:n] * (len(unit) // n):
            return n
    return len(unit)


def _exact(t, step=False):
    """How long one round is when the end is the same text again and again, else 0."""
    code = step or t.count("```") % 2 or t[t.rfind("\n") + 1:].lstrip().startswith("|")
    t = t.rstrip()[-30000 if step else -9000:]
    for n in range(1, min(len(t) // 4, 2250) + 1):
        if t[-1] != t[-1 - n] or t[-2 * n:-n] != t[-n:]:
            continue
        unit = t[-n:]; words = len(re.findall(r"[^\W\d_]", unit))
        most = max(6 if n < 200 else 4, -(-LEAST // n))
        if words < 10:                       # rules, dots, "0, 0, 0": belongs into tables and drawings
            most = -(-24000 // n) if step else max(most, 60, 3000 // n) if re.search(r"\w", unit.replace("_", "")) else 6000 // n
        elif code:
            most = max(most, 40 if n < 150 else 12, 3000 // n)
        if most * n <= len(t) and t.endswith(unit * most):
            return _small(unit)
    return 0


def _nearly(t, thinking):
    """The same few sentences in another order or with other numbers. -> True / False"""
    if not thinking and (t.count("```") % 2 or "|" in t[-300:]):
        return False
    s = [_flat(x) for x in re.split(r"(?<=[.!?。！？])\s+|\n+", t[-9000:])]
    s = [x for x in s if len(x) >= 25 and (thinking or x[-1] in ".!?。！？")]          # rows of numbers and lists may look alike
    if len(s) < 40:
        return False
    s = s[-60:]
    if len(set(s)) > (len(s) // 5 if thinking else len(s) // 10):
        return False
    if thinking:
        return True
    return not _counts(t)


def _counts(t):
    """"Test 7 took 49 ms." sixty times is a list of results when its numbers really say something. A number that only counts on says nothing."""
    rows = {}
    for x in re.split(r"(?<=[.!?\u3002\uff01\uff1f])\s+|\n+", t[-9000:]):
        if len(x) >= 25:
            rows.setdefault(_flat(x), []).append([int(n) for n in re.findall(r"\d{1,15}", x)])
    for seen in rows.values():
        seen = [r for r in seen[:-1] if len(r) == len(seen[0])]          # the last one may be half written
        if len(seen) >= 8:
            for col in zip(*seen):
                if len({b - a for a, b in zip(col, col[1:])}) > 3:
                    return True
    return False


NUMBER = re.compile(r"^\s*(?:\(?\d{1,4}[.):]|[-*+\u2022])\s+")
PARTS = re.compile(r"(?<=[.!?\u3002\uff01\uff1f])\s+|\n+")


def _rows(t):
    """[(where it begins, the words without the list number, where it ends)] of the last part of a text."""
    from_ = max(0, len(t) - 9000); out = []
    for line in re.finditer(r"[^\n]+", t[from_:]):
        head = NUMBER.match(line.group()); a = from_ + line.start(); i = head.end() if head else 0; first = True
        for x in PARTS.split(line.group()[i:]):
            k = line.group().find(x, i); i = k + len(x)
            if x.strip():
                out.append((a if first else a + k, re.sub(r"\s+", " ", x).strip().lower(), a + i)); first = False
    return out


def _again(t):
    """the same line or the same few lines again and again, also when only the number in front of it counts on. -> (where the second round begins) or None. Said early: a small model on a slow PC needs half a minute for 1,000 letters.
    Code, tables and drawings keep the patient rules above; a refrain comes back a few times and is short."""
    if t.count("```") % 2 or "|" in t[-300:]:
        return None
    r = _rows(t)
    if len(r) < 5:
        return None
    w = [x[1] for x in r]
    for end in (len(w), len(w) - 1):                 # the last line may be half written
        for p in range(1, min(12, end // 4) + 1):
            one = w[end - p:end]; n = sum(map(len, one))
            if sum(len(re.findall(r"[^\W\d_]", x)) for x in one) < 25 or w[end - 2 * p:end - p] != one:
                continue
            k = 2
            while end - (k + 1) * p >= 0 and w[end - (k + 1) * p:end - k * p] == one:
                k += 1
            if k < (4 if p == 1 else 5) or k * n < (480 if n >= 80 else 700):
                continue
            if end < len(w) and not one[0].startswith(w[-1]):
                continue
            return r[end - (k - 1) * p][0]
    return None


def _tales(t):
    """a story that tells the same paragraph again with a few other words. Five in a row that share four fifths of their words in their order. -> where the second one begins, or None"""
    if t.count("```") % 2 or "|" in t[-300:]:
        return None
    from_ = max(0, len(t) - 14000); ps = [(from_ + m.start(), re.findall(r"[^\W\d_]+", m.group().lower())) for m in re.finditer(r"[^\n]+", t[from_:])]
    ps = [(a, w) for a, w in ps if len(w) >= 25]
    for end in (len(ps), len(ps) - 1):          # the last one may be half written
        for p in (1, 2, 3):
            k = end - 1
            while k - p >= 0 and _alike(ps[k][1], ps[k - p][1]):
                k -= 1
            if end - 1 - k >= 4 * p:          # the run begins at paragraph k - p + 1; one round of it stays
                return None if _counts(t) else ps[k + 1][0]
    return None


def _alike(a, b):
    x, y = set(zip(a, a[1:])), set(zip(b, b[1:]))
    return len(x & y) >= .66 * max(len(x), len(y))          # two words in a row: one other word in ten changes two pairs in ten


COUNT = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20, "zwei": 2, "drei": 3, "vier": 4, "f\u00fcnf": 5, "sechs": 6, "acht": 8, "zehn": 10}
WANTS = re.compile(r"(?i)\b(\d{1,3}|%s)[\s-]+(?:\w+[\s-]+)?(?:paragraphs?|abs\u00e4tzen?|abschnitten?)\b" % "|".join(COUNT))


def asked_for(messages):
    """How many paragraphs the person's newest message wants, or 0."""
    for m in reversed(messages or []):
        if m.get("role") == "user":
            c = m.get("content"); c = " ".join(x.get("text") or "" for x in c if isinstance(x, dict)) if isinstance(c, list) else str(c or "")
            if c.lstrip().startswith("(KryoSuite, not the user"):
                continue
            n = [x.lower() for x in WANTS.findall(c)]
            return (int(n[0]) if n[0].isdigit() else COUNT[n[0]]) if len(n) == 1 and not re.search(r"(?i)\b(?:at least|or more|minimum|mindestens|each|every|per|chapters?|kapitel)\b", c) else 0
    return 0


def plenty(messages, t):
    """ten paragraphs were asked for and it writes on and on. -> how many there are, or 0. Only far beyond the wish (speech in a story makes short paragraphs of its own), and only at the end of one."""
    if not t.endswith("\n\n") or t.count("```"):
        return 0
    n = asked_for(messages); have = sum(len(re.findall(r"[^\W\d_]+", x)) >= 20 for x in re.split(r"\n\s*\n", t)) if n else 0
    return have if n and have >= max(2 * n, n + 4) else 0


def circle(t, thinking=False, step=False):
    """0 = none, n = one round is n letters long, -1 = the same few sentences in turns, -2 = the same lines, only their number counts on"""
    return _exact(t, step) or (-2 if not step and _again(t) is not None else 0) or (-3 if not step and not thinking and _tales(t) is not None else 0) or (-1 if not step and _nearly(t, thinking) else 0)


def cut(t, n):
    """The text with only one round of what came again and again."""
    t = t.rstrip()
    if n in (-2, -3):
        at = (_again if n == -2 else _tales)(t)
        return t if at is None else t[:at].rstrip()
    if n > 0:
        unit = t[-n:]
        while t.endswith(unit * 2):
            t = t[:-n]
        k = 0                                # the round before may have begun in the middle of a line
        while k < n and len(t) > n + k and t[-1 - k] == t[-1 - k - n]:
            k += 1
        return (t[:-k] if k else t).rstrip()
    seen, out = set(), []
    parts = re.split(r"((?<=[.!?。！？])\s+|\n+)", t)
    num = []          # "12." waits for its sentence: a number whose sentence is gone goes, too
    for i in range(0, len(parts), 2):
        f = _flat(parts[i])
        if re.fullmatch(r"\s*\(?\d{1,4}[.)]", parts[i]):
            num = parts[i:i + 2]; continue
        if len(f) >= 25 and f in seen:
            num = []; continue
        seen.add(f); out += num + parts[i:i + 2]; num = []
    return "".join(out).rstrip()


def wanted(messages, t, n):
    """Did the person ask for exactly this (a line a hundred times, a pattern)?"""
    said = []
    for m in reversed(messages or []):
        if m.get("role") == "user":
            c = m.get("content")
            c = " ".join(x.get("text") or "" for x in c if isinstance(x, dict)) if isinstance(c, list) else str(c or "")
            if c.lstrip().startswith("(KryoSuite, not the user"):          # our own advice speaks of repeats, too
                continue
            said.append(c)
            if len(said) == 3:
                break
    said = " ".join(said)
    unit = _flat(t.rstrip()[-n:]) if n > 0 else ""
    return bool(ASKED.search(NOT.sub(" ", said)) or len(unit) > 1 and unit.strip(" .,;:!?-") and unit.strip(" .,;:!?-") in _flat(said))


class Mouth:
    """One per question to the model. feed() costs nothing until something new of some length is there."""
    def __init__(self, messages):
        self.messages, self.at, self.off = messages, {}, set()

    def feed(self, where, t):
        if where in self.off or len(t) - self.at.get(where, 0) < (240 if len(t) < 60000 else 1000):
            return 0
        self.at[where] = len(t)
        n = circle(t, where == "thinking", where == "step")
        if n and where != "thinking" and wanted(self.messages, t, n):
            self.off.add(where); return 0
        return n


# ---------------------------------------------------------------- the same step again and again
WAITS = re.compile(r"(?i)\b(?:wait|sleep|timeout|poll|status|progress)\b|_wait|wait_|start-sleep")
STILL = re.compile(r"(?i)\b(?:still (?:running|working|loading|building|waiting)|in progress|not (?:ready|finished|done) yet|pending|queued|loading|läuft noch)\b")
HANDS = re.compile(r"(?i)(?:click|press|key|scroll|type|move|drag|hold|mouse|swipe|navigate|screenshot|snapshot)")
LISTS = re.compile(r"(?i)(?:^|_)(?:glob|grep|ls|dir|list|find|search|tree)(?:_|$)|^list|^search|^find")          # they give the same names in another order each time
SIDE = re.compile(r"(?i)^(?:time_?out\w*|max_?wait\w*|description|explanation|reason)$")          # settings that say nothing about what is done
AGAIN = "(KryoSuite: exactly the same result as the last time, %d letters; it stands further up. It began: %s ...)"
SAME, HAND, WAITING, ASKING = 3, 20, 60, 12          # so often the same step may bring the same result: any / mouse and keys / waiting for something slow / asking quickly how far something is
NOTE = "\n\n(KryoSuite: this same step has now brought the same result %d times. Don't do it again. Take another way, or finish and say plainly what couldn't be done.)"
TRIES, NEW, ALL_TRIES = 2, 12, 6          # so many changed ways by itself, then the person is asked; after NEW new results it was another problem and the count begins anew; ALL_TRIES in one answer at most
WAY = "(KryoSuite, not the user: %s brought the same result again and again, so it isn't run any more. This is try %d of %d to get past it by yourself. First say in one or two plain sentences what you tried and what didn't work. Then look at the CAUSE: read the file or the first error as it is now, not from memory. Then take a really different way: a smaller case, another tool, another order, or leave this part out for now and go on with the next one. Change one thing and check it. Don't mention this message.)"
WROTE = "(KryoSuite, not the user: you keep writing the same text into the same files (%s), and nothing was built or run in between, so these steps aren't run any more. This is try %d of %d to get past it by yourself. What you wrote last is in the files already. If you write a file whole and then change a part of it, the next whole write takes that change away again: that is one circle. Write nothing now. First say in one or two plain sentences where the work stands. Then run the build or the program, read its FIRST error, look at that place in the file as it is now, and change only that. Don't mention this message.)"
ASK = "(KryoSuite, not the user: %d different ways didn't get past this. Use no tools now. Tell the user in plain words, short: what works already, what you tried, what didn't work. End with ONE clear question about the one thing that is missing. Don't mention this message.)"
TRYING = "The same step kept giving the same result. It now tries a different way by itself (%d of %d)."
ASKING_NOW = "Two different ways didn't help either, so it asks you now."
END = "I stopped here: the same step kept giving the same result, and nothing new came of it. Everything done so far is saved. Tell me what to change, or press the button below to let me try another way."


BUSY = "\n\n(KryoSuite: nothing new yet, and that is normal: %s from this job is still running. Wait for its end before you look again: run_command with Wait-Process -Id %d -Timeout 280 -ErrorAction SilentlyContinue)"          #


# refused for the same reason again and again, with other words each time. A small model did that 13 times for "what can I cook with eggs"
REFUSED = re.compile(r"\s*Error\b")
NO_MORE = "\n\n(KryoSuite: %s was refused %d times for the same reason. Don't call it again in this answer. If the user only asked a question, answer it now in plain words, from what you know.)"
PLAIN = "(KryoSuite, not the user: that step isn't needed and isn't run any more. Use no tools now. Answer the user's last message directly in plain words, from what you know. If something can't be done without the step, say so in one sentence. Don't mention this message.)"

NO_WORDS = "I couldn't answer that: this model kept trying a step that doesn't work here. Small models do that more often. Ask once more in other words, or choose a bigger model at the top."


ROUNDS = 3
MAKES = re.compile(r"(?i)(?:write|edit|create|make|move|copy|rename|delete|save|append)")          # steps that change something
LOOKING = re.compile(r"(?i)(?:read_file|list_dir|search_files|ai_status)$")
SEARCHES, EMPTY = re.compile(r"(?i)find|search|list_dir|glob|grep"), re.compile(r"(?i)\s*(?:$|\[\]|\{\}|no (?:files?|match\w*|results?)\b|nothing (?:was )?found|0 (?:files|matches|results)|\(?(?:empty|none)\)?\s*$|not found)")
NOTHING = "\n\n(KryoSuite: the third search in a row that found nothing. It isn't here under another name either. Don't search further: answer with what you know, or ask the user where it is.)"


class Steps:
    """One per answer."""
    def __init__(self):
        self.seen, self.stale, self.barred, self.hits = {}, 0, set(), 0
        self.tries, self.all_tries, self.fresh_, self.asking = 0, 0, 0, False
        self.wrote = {}          # files written again with the same text since something new happened
        self.full = {}          # where the whole text of a result stands
        self.blank = 0; self.simple, self.looks, self.empty = False, 0, 0          # a plain question; rounds of steps for it; finds in a row that brought nothing
        self.same, self.made, self.enough, self.found, self.span, self.news = {}, False, "", time.monotonic(), 0, 0          # how often the same thing was looked at, whatever lies between; did anything get made; why the round ends (same, time); when something new was found last
        self.refused, self.shut, self.good, self.plain = {}, set(), 0, 0          # (tool, reason) -> how often in a row; tools that are over for now; steps that brought something; 1 = told to answer in words, 2 = without tools

    def other_way(self, calls):
        """stuck. -> what the model is told now, or None = it was asked for its question already and still wants the same step"""
        if self.plain == 1:
            self.plain = 2          # told and it still calls: one last time, and now it has no tools
            return PLAIN
        if self.asking:
            return None
        if self.enough:          #
            self.asking, self.plain = True, 2
            return aimless.SUM % aimless.WHY[self.enough]
        if self.shut and not self.good or self.simple and self.looks >= ROUNDS:          # nothing was done yet and nothing needs to be: a question, not a job
            self.asking, self.plain = True, 1
            return PLAIN
        f = (calls[0].get("function") or {}) if calls else {}; what = str(f.get("name") or "the step").split("__")[-1]
        try:
            a = json.loads(f.get("arguments") or "{}"); more = str(a.get("command") or a.get("path") or a.get("pattern") or "")
        except (ValueError, AttributeError):
            more = ""
        if self.tries >= TRIES or self.all_tries >= ALL_TRIES:
            self.asking = True
            return ASK % self.tries
        self.tries += 1; self.all_tries += 1; self.fresh_ = 0
        if what in ("write_file", "edit_file") and all(str((c.get("function") or {}).get("name") or "").endswith(("write_file", "edit_file")) for c in calls):
            self.wrote[re.split(r"[\\/]", more)[-1]] = 1
            return WROTE % (", ".join(x for x in list(self.wrote)[:8] if x) or "see above", self.tries, TRIES)
        return WAY % ("the step %s%s" % (what, " (%s)" % " ".join(more[:160].split()) if more else ""), self.tries, TRIES)

    @staticmethod
    def call(c):
        f = c.get("function") or {}
        a = f.get("arguments")
        try:
            a = json.loads(a) if isinstance(a, str) else a
            if isinstance(a, dict):
                a = {k: v for k, v in a.items() if not SIDE.search(k)}
            a = json.dumps(a, sort_keys=True, ensure_ascii=False)
        except ValueError:
            pass
        return hashlib.sha256(("%s\n%s" % (f.get("name"), a)).encode("utf-8", "replace")).hexdigest()

    @staticmethod
    def values(a):
        """What the step says, without the names of its settings and without bare numbers: "timeout": 60 is no waiting."""
        try:
            d = json.loads(a) if isinstance(a, str) else a
        except ValueError:
            return str(a or "")
        return " ".join(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False) for x in d.values() if isinstance(x, (str, list, dict))) if isinstance(d, dict) else str(d or "")

    def again(self, calls):
        """The model was told and wants the very same once more, and nothing else: this answer ends here."""
        if calls and self.enough:          #
            return True
        if calls and self.simple and self.looks >= ROUNDS:          # looked around long enough for a plain question
            return True
        return bool(calls) and bool(self.barred or self.shut) and all(self.call(c) in self.barred or (c.get("function") or {}).get("name") in self.shut for c in calls)

    def _seen_before(self, c, name, text, there, m, ends):
        """the same file, folder or search with the same result. Counted for the whole answer, also over a summing up and with other steps between; only a step that makes something begins anew. -> told?"""
        try:
            a = json.loads((c.get("function") or {}).get("arguments") or "{}")
        except ValueError:
            a = {}
        a = a if isinstance(a, dict) else {}
        k = hashlib.sha256(json.dumps([name, str(a.get("path") or ".").lower().replace("/", "\\").rstrip("\\"), a.get("pattern"), a.get("glob"), text], ensure_ascii=False).encode("utf-8", "replace")).hexdigest()
        n, was, then = self.same.get(k, (0, None, 0))
        if not n and not EMPTY.match(text):          # never seen: a finding
            self.found = time.monotonic(); self.news += 1
        self.same[k] = (n + (not n or then == self.news), was if was is not None and (not there or there(was)) else m, self.news)          # a list looked at again after each new find is work, no circle
        if not n:
            return False
        m["content"] = aimless.HAVE if self.same[k][1] is not m and len(text) > 60 else text + aimless.TWICE
        if self.same[k][0] >= SAME and ends and not self.made:
            self.enough = "same"
        return True

    def look(self, calls, messages, secs=0, busy=None, there=None, limit=0, ends=False):
        """After a round of steps. messages = what was added to the chat since. there(message) = does the model still read it? -> how many steps were told to stop"""
        out = {m.get("tool_call_id"): i for i, m in enumerate(messages) if m.get("role") == "tool"}
        told = 0
        self.looks += 1
        for c in calls:
            i = out.get(c.get("id"))
            if i is None:
                continue
            m, name = messages[i], str((c.get("function") or {}).get("name") or "")
            text = str(m.get("content") or "")
            if REFUSED.match(text):          #
                r = self.refused[(name, text)] = self.refused.get((name, text), 0) + 1
                if r >= SAME:
                    self.shut.add(name); m["content"] = text + NO_MORE % (name.split("__")[-1], r); told += 1
                    continue
            else:
                self.refused.clear(); self.shut.clear(); self.good += 1
                if MAKES.search(name.split("__")[-1]):          # it began to make something: a job now, whatever the question looked like. Never cut off between two changes
                    self.simple = False
            if SEARCHES.search(name.split("__")[-1]):          # three finds in a row without anything
                self.empty = self.empty + 1 if EMPTY.match(text) else self.empty if REFUSED.match(text) else 0          # an error found nothing, either
                self.blank = self.blank if EMPTY.match(text) or REFUSED.match(text) else 0
                if self.empty >= ROUNDS:
                    m["content"] = text = text + NOTHING; told += 1; self.empty = 0; self.blank += 1
                    if self.blank > 1 and ends and not self.made:          # told once and went on with other words: three more in vain are enough
                        self.enough = "same"
            if not busy and not REFUSED.match(text):          #
                if LOOKING.match(name.split("__")[-1]):
                    told += self._seen_before(c, name, text, there, m, ends)
                else:
                    self.found = time.monotonic(); self.made = self.made or not name.endswith("run_command")
                    if not name.endswith("run_command"):
                        self.same.clear()
            seen = [text] + [json.dumps(x.get("content"), ensure_ascii=False) for x in messages[i + 1:i + 2] if x.get("auto") and isinstance(x.get("content"), list)]      # a picture that came with it
            if LISTS.search(name.split("__")[-1]):          # the order of a list says nothing; of everything else (a file, a page) it does
                seen[0] = "\n".join(sorted(x.rstrip(" ,\r") for x in text.split("\n")))
            who = self.call(c)
            key = who + hashlib.sha256("\n".join(seen).encode("utf-8", "replace")).hexdigest()
            n = self.seen[key] = self.seen.get(key, 0) + 1
            if busy and n > 1 and not name.endswith(("write_file", "edit_file")):          # a build or download of this job still runs, so looking again is waiting
                if n >= WAITING:
                    self.barred.add(who); m["content"] = text + NOTE % n; told += 1
                elif "Still running:" not in text:
                    m["content"] = text + BUSY % busy
                continue
            if n == 1:
                self.full[key] = m; self.stale = 0; self.barred.clear(); self.fresh_ += 1; self.wrote.clear()
                if self.fresh_ >= NEW:
                    self.tries = 0
                for k in self.seen:          # something new happened: the old ones may be looked at again
                    if k != key: self.seen[k] = 1
                continue
            self.stale += 1
            if name.endswith(("write_file", "edit_file")):
                try:
                    self.wrote[re.split(r"[\\/]", str(json.loads((c.get("function") or {}).get("arguments") or "{}").get("path") or ""))[-1]] = 1
                except (ValueError, AttributeError):
                    pass
            if len(text) > 400 and len(seen) == 1:
                if there and not there(self.full.get(key)):          # summed up since, or a new step of the plan with a fresh memory: "further up" would be wrong
                    self.full[key] = m
                else:
                    text = m["content"] = AGAIN % (len(text), " ".join(text[:120].split()))
            args = self.values((c.get("function") or {}).get("arguments"))
            waits = WAITS.search(name + " " + args)
            most = WAITING if secs >= 5 * len(calls) or STILL.search(text[-2000:]) or waits and not 0 < secs < 1.5 * len(calls) else ASKING if waits else HAND if HANDS.search(name.split("__")[-1]) else SAME
            if n >= most and self.stale >= most - 1:
                self.barred.add(who); m["content"] = text + NOTE % n; told += 1
        if ends and limit and not busy and not self.enough and time.monotonic() - self.found > limit:          #
            self.enough, self.span = "time", time.monotonic() - self.found
        return told


# ---------------------------------------------------------------- the same for OpenCode and Claude Code: they do the steps, KryoSuite only sees what they report
OUT_HINT = {
    "answer": "(KryoSuite, not the user: you began to write the same thing again and again, so it was stopped and the repeats were taken off the screen. Go on after the last line that wasn't a repeat with what is still missing, in new words, or end the answer if nothing is missing. Don't mention this message.)",
    "thinking": HINT["thinking"],
    "step": "(KryoSuite, not the user: the same step has now brought the same result several times, so it was stopped. Don't do it again. Take another way with the task, or finish and say plainly what couldn't be done. Don't mention this message.)"}
END_TEXT = "I stopped here: I kept writing the same thing over and over, also in a second try. Everything done so far is saved. Tell me what to change, or press the button below to let me try another way."


class Outside:
    """Stands between such a program and the page. At a circle it ends the program (stop) and says in .why what was wrong; .over = it had been told already, the answer ends."""
    def __init__(self, messages, emit, stop=None):
        self.emit, self.stop, self.messages, self.steps, self.why, self.over, self.told = emit, stop, messages, Steps(), "", False, 0
        self.fresh()

    def __getattr__(self, name):
        return getattr(self.emit, name)

    def fresh(self):
        self.mouth, self.said, self.thought, self.calls = Mouth(self.messages), "", "", {}

    def go_on(self):
        """After a word of advice: the counters of the steps stay, the text begins anew."""
        w, self.why = self.why, ""; self.fresh()
        return OUT_HINT[w]

    def _hit(self, where, over):
        self.why, self.over = where, over
        if where != "step":
            self.told += 1
        if self.stop:
            self.stop()

    def __call__(self, ev, d=None):
        self.emit(ev, d)
        if self.why:
            return
        if ev == "delta" and isinstance(d, str):
            self.said += d; self.thought = ""
            if self.mouth.feed("answer", self.said):
                self._hit("answer", self.told > 0)
        elif ev == "rewind":
            self.said = self.said[:max(0, len(self.said) - int(d or 0))]
        elif ev == "thinking" and isinstance(d, str):
            self.thought += d
            if self.mouth.feed("thinking", self.thought):
                self._hit("thinking", self.told > 0)
        elif ev == "tool_start" and isinstance(d, dict):
            self.calls[d.get("id")] = (d, time.time())
        elif ev == "tool_end" and isinstance(d, dict):
            was, t = self.calls.pop(d.get("id"), ({}, time.time())); self.said = self.thought = ""; self.mouth = Mouth(self.messages)
            c = {"id": d.get("id"), "function": {"name": d.get("tool") or was.get("tool"), "arguments": json.dumps(d.get("args") or was.get("args") or {}, ensure_ascii=False)}}
            again = self.steps.again([c])
            if self.steps.look([c], [{"role": "tool", "tool_call_id": d.get("id"), "content": str(d.get("text") or "")}], time.time() - t):
                self._hit("step", again)


def tidy(t):
    """What stays on the screen of an answer that went round in circles."""
    n = circle(t)
    if not n:
        return t
    k = cut(t, n)
    m = re.match(r"[^.!?。！？\n]{0,%d}[.!?。！？]+" % max(n, 0), t[len(k):]) if n > 0 and t.startswith(k) and k and k[-1] not in ".!?。！？\n" else None      # its last sentence is kept whole
    return k + m.group(0) if m else k
