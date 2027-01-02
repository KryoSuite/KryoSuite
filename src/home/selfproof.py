# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""selfproof.py - after a Self-improve job KryoSuite itself says what came of it. Seen on a weak laptop on the model "switched" to the model that was running already, tested nothing, and reported success.
Before: the copy of selfback.py and, for "it is too slow", one short speed measurement. After: what is different from the copy, can it be read, is it faster. No gain or a broken file = everything goes back.
The result line is KryoSuite's. The model's report stays below it without the sentences that claim a repair, a change or a test nobody has seen."""
import configparser, json, os, re
import improve, selfback

K = None
GAIN = 1.08             # less than this is the usual up and down between two measurements
SLOW = re.compile(r"(?i)\b(?:slow\w*|faster|speed|too long|forever|langsam\w*|schneller)\b")
CLAIM = re.compile(r"(?i)\b(?:fix(?:ed|es)?|repaired|solved|resolved|chang(?:ed|es?)|switch(?:ed)?|swapp?(?:ed)?|replaced|updated?|optimi[sz]ed|improved?|tested|verified|confirmed|measured|implement(?:ed)?|applied|installed|configured|enabled|disabled|set to|"
                   r"undo|revert|back ?up|success\w*|works? now|now (?:works|runs|uses)|faster|done|completed?|behoben|repariert|ge\u00e4ndert|getestet|gewechselt|schneller|erledigt|erfolgreich\w*)\b")
ASK = "Write the numbers from one to fifty in words, separated by commas. Nothing else."


def measure(model):
    """Tokens per second of one short answer, or None."""
    seen = []
    try:
        K.quick(model, ASK, 64, temp=0, seen=seen)
        t = (seen or [{}])[-1] or {}
        return round(float(t["predicted_per_second"]), 1) if (t.get("predicted_n") or 0) >= 10 and t.get("predicted_per_second") else None
    except Exception as e:
        if type(e).__name__ == "StoppedByUser":
            raise
        K.log("self-improve: not measured: " + type(e).__name__); return None


def _fixed():
    try:
        with open(improve.FIXED, "rb") as f:
            return f.read().decode("utf-8", "replace")
    except OSError:
        return None


def begin(chat, text, vid, emit, again=False):
    """Before the model is asked. A job that is carried on keeps its first measurement."""
    job = chat.get("proof") if again else None
    if not job:
        words = str(text or "").split("What this PC shows right now", 1)[0]
        job = {"slow": bool(SLOW.search(words)), "model": K.answer_model(chat), "was": None, "fixed": _fixed()}
        if job["slow"]:
            emit("notice", "Measuring how fast it is now...")
            job["was"] = measure(job["model"])
    job["vid"] = job.get("vid") or vid
    chat["proof"] = job


def _equal(name, old, new):
    """The same settings written in another way are no change."""
    try:
        a, b = (open(p, encoding="utf-8-sig", errors="replace").read() for p in (old, new))
        if name.endswith(".json"):
            return json.loads(a) == json.loads(b)
        if name.endswith(".ini"):
            rows = lambda t: [re.sub(r"\s*=\s*", "=", x.strip()) for x in t.splitlines() if x.strip() and not x.strip().startswith(("#", ";"))]
            return rows(a) == rows(b)
        return a.replace("\r\n", "\n") == b.replace("\r\n", "\n")
    except (OSError, ValueError):
        return False


def changes(chat, vid):
    """{name: (path now or None, kind)} of what this job really made different."""
    have, now, out = selfback._sheet(vid).get("sums") or {}, selfback._files(), {}
    for n in set(have) | set(now):
        kind, p = have.get(n, {}).get("kind") or now[n][1], now.get(n, (None,))[0]
        if n in have and p and (selfback._same(p, have[n]) or _equal(n, os.path.join(K.VERSIONS, vid, n), p)) or kind == "settings" and not selfback.touched(chat, n):
            continue
        out[n] = (p, kind)
    return out


def broken(got):
    """A changed file that can't be read by the program it belongs to. -> its name or \"\""""
    for n, (p, _) in got.items():
        try:
            if p and n.endswith((".py", ".json", ".ini")):
                with open(p, encoding="utf-8-sig") as f:
                    t = f.read()
                if n.endswith(".py"):
                    compile(t, n, "exec")
                elif n.endswith(".json"):
                    json.loads(t)
                else:
                    configparser.ConfigParser(strict=False, interpolation=None, allow_no_value=True).read_string(t)
        except (OSError, SyntaxError, ValueError, configparser.Error):
            return os.path.basename(n)
    return ""


def _again(got, model):
    """A changed model list counts only after the model is loaded again."""
    if any(n.endswith("models.ini") for n in got):
        K.reload_model(model)


def verdict(chat, job, emit):
    """-> (the result in plain words, is the model's claim proven?)"""
    vid, was, got = job["vid"], job.get("was"), changes(chat, job["vid"])
    if not got:
        return "Nothing in KryoSuite was changed, so nothing is fixed yet." + (" It writes %s tokens/s, as before." % was if was else ""), False
    what = "%d file%s changed: %s." % (len(got), "" if len(got) == 1 else "s", ", ".join(sorted(os.path.basename(n) for n in got)[:5]) + (" and more" if len(got) > 5 else ""))
    undo = " To undo it: Settings, Versions."

    def back(why):
        selfback.after(vid, chat); r = selfback.restore(vid)
        if r.get("ok"):
            _again(got, job["model"]); return why + " KryoSuite put everything back as it was."
        return why + " Putting it back didn't work: " + r.get("error", "") + undo
    bad = broken(got)
    if bad:
        return back("The change didn't work: the file %s can't be read any more." % bad), False
    if not job["slow"]:
        return what + " The files can be read. Whether the problem is gone isn't proven yet, you will see it in use." + undo, False
    if all(k == "program" for _, k in got.values()):
        return what + " They count from KryoSuite's next start, so whether it is faster isn't measured yet." + undo, False
    emit("notice", "Measuring how fast it is now...")
    model = K.settings().get("default_model") or job["model"] if any(n.endswith("settings.json") for n in got) else job["model"]
    try:
        _again(got, model)
    except Exception as e:
        if type(e).__name__ == "StoppedByUser":
            raise
        return back("The change didn't work: the model couldn't be loaded with it."), False
    now = measure(model)
    if now is None:
        return back("After the change the speed couldn't be measured."), False
    if was is None:
        return what + " It writes %s tokens/s now. There is no measurement from before, so whether that is faster isn't known." % now + undo, False
    if now < was * GAIN:
        return back("The change brought no gain: %s tokens/s before, %s tokens/s after." % (was, now)), False
    return "Faster: %s tokens/s before, %s tokens/s now. %s" % (was, now, what) + undo, True


def honest(text):
    """The model's report without the sentences that claim something nobody has seen."""
    out = []
    for line in text.split("\n"):
        keep = "".join(s for s in re.split(r"(?<=[.!?])(?=\s)", line) if not CLAIM.search(s))
        if re.search(r"\w", keep) and not re.fullmatch(r"[\s#*_>\-\d.]*[^.!?]{0,60}:[\s*_]*", keep) and not keep.lstrip().startswith("#"):
            out.append(keep.rstrip())
    return "\n".join(out).strip()


def end(chat, emit):
    """After the model's last word. Not for a job that was stopped, asks something, or isn't over."""
    job, last = chat.get("proof"), (chat.get("messages") or [{}])[-1]
    text = last.get("content") if last.get("role") == "assistant" and isinstance(last.get("content"), str) else ""
    if not job or chat.get("go_on") or text.rstrip(" *_").endswith("?") and not changes(chat, job["vid"]):
        return
    wait = K.piles.waiting(chat)
    said, proven = ("Nothing was changed yet. %s for your yes, below. After it the job goes on." % ("One step waits" if wait == 1 else "%d steps wait" % wait), False) if wait and not changes(chat, job["vid"]) else verdict(chat, job, emit)
    if not proven and _fixed() != job.get("fixed"):          # "this error is repaired" hides an error: only with proof
        try:
            if job.get("fixed") is None:
                os.remove(improve.FIXED)
            else:
                with open(improve.FIXED, "w", encoding="utf-8", newline="") as f:
                    f.write(job["fixed"])
        except OSError:
            pass
    rest = text.strip() if proven else honest(text)
    new = "**Result, checked by KryoSuite:** " + said + ("\n\n**What the AI wrote%s:**\n\n" % ("" if proven else " (not checked)") + rest if rest else "")
    if text:
        emit("rewind", len(text))
        last["content"] = new
    else:
        new = "\n\n" + new; chat["messages"].append({"role": "assistant", "content": new.strip(), "complete": True})
    emit("delta", new)
    if not wait:
        chat.pop("proof", None)
    K.log("self-improve: %s" % ("proven" if proven else "not proven")); K.save_chat(chat)
