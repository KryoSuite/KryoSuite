# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# firstjob.py - a short real job after the first answer: a tool call, a picture, a long text. The model's file can say that it knows tools or pictures; only doing it shows that it works here.
# Every question has an answer that is made up at that moment, so it can't be guessed. Nothing about the person or the PC is in it.
import base64, json, os, random, re, struct, time, urllib.error, zlib
import conf

MOST = 60               # seconds for each part. Longer = not known, never "can't"
COLOURS = {"red": (220, 20, 20), "green": (20, 170, 40), "blue": (20, 50, 220), "yellow": (245, 220, 20)}
def _tool(called, what, **p):
    return {"type": "function", "function": {"name": called, "description": what, "parameters": {"type": "object", "properties": {k: {"type": "string", "description": v} for k, v in p.items()}, "required": list(p)}}}


TOOLS = [_tool("read_note", "Reads one note and gives its text.", name="the note's name"), _tool("save_note", "Saves a text as a new note.", name="the new note's name", text="the whole text of the note")]


def picture(rgb, n=224):
    def part(k, b):
        return struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress((b"\0" + bytes(rgb) * n) * n)) + part(b"IEND", b"")


def call(m, name):
    """The arguments of this call, or None: no call, another tool, or arguments that can't be read."""
    c = (m.get("tool_calls") or [None])[0]
    if not c or (c.get("function") or {}).get("name") != name:
        return None
    a = c["function"].get("arguments")
    try:
        a = json.loads(a) if isinstance(a, str) else a
    except ValueError:
        return None
    return a if isinstance(a, dict) else None


def tools(ask):
    """Two calls, one after the other. The second needs two values, one of them long: some models send it empty."""
    n, plain = str(random.randint(10000, 99999)), lambda s: re.sub(r"\W+", " ", str(s)).strip().lower()
    note = "The gate is painted green. Behind it a path of flat stones leads to the pond, past two apple trees and a wooden bench. The shed stands on the left; its door sticks when it rains. The number on the shed is %s. Water the roses in the evening, never at noon." % n
    ms = [{"role": "user", "content": "Read the note \"garden\" with the tool. Then save exactly the same text as a new note with the name \"copy\". After that tell me the number that stands in it."}]

    def answered(m, said):
        c = m["tool_calls"][0]
        ms.extend([{"role": "assistant", "content": m.get("content") or "", "tool_calls": [c]}, {"role": "tool", "tool_call_id": c.get("id") or "1", "content": said}])
    m = ask(ms, tools=TOOLS)
    if "garden" not in str((call(m, "read_note") or {}).get("name")).lower():
        return False
    answered(m, note)
    m = ask(ms, tools=TOOLS)
    a = call(m, "save_note") or {}
    if "copy" not in str(a.get("name")).lower() or plain(note) not in plain(a.get("text")):
        return False
    answered(m, "Saved.")
    return n in re.sub(r"[,. ]", "", ask(ms, tools=TOOLS).get("content") or "")


def pictures(ask):
    w = random.choice(sorted(COLOURS))
    s = (ask([{"role": "user", "content": [{"type": "text", "text": "Which colour fills this picture: red, green, blue or yellow? Answer with one word."},
                                           {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(picture(COLOURS[w])).decode()}}]}]).get("content") or "").lower()
    return [x for x in COLOURS if re.search(r"\b%s\b" % x, s)] == [w]


def long(ask, tokens):
    n, lines = str(random.randint(10000, 99999)), max(20, tokens // 16)
    t = ["Line %d: the garden gate was painted and the path was swept." % i for i in range(1, lines + 1)]
    t[lines // 3] = "Line %d: the code of the garden shed is %s." % (lines // 3 + 1, n)
    return n in re.sub(r"[,. ]", "", ask([{"role": "user", "content": "\n".join(t) + "\n\nWhat is the code of the garden shed? Answer with the number only."}]).get("content") or "")


def do(http, url, name, lines, first=None, tell=lambda t, s: None, stop=lambda: False):
    """-> {"tools", "pictures", "long"}: True = done right, False = done wrong, None = not known (no picture reader, too slow, or the engine broke off). first = the engine's times of the first answer."""
    def ask(ms, **k):
        b = {"model": name, "messages": ms, "max_tokens": 400, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}, **k}
        return ((http(url + "/v1/chat/completions", b, MOST).get("choices") or [{}])[0].get("message")) or {}
    room = int(lines.get("ctx-size") or 4096)
    read = float((first or {}).get("prompt_per_second") or 200)
    much = int(max(1000, min(room // 2, 12000, read * MOST / 3)))          # a text this PC reads in about 20 seconds
    out = {"tools": None, "pictures": None, "long": None, "reader": bool(lines.get("mmproj")), "tokens": much}
    for k, say, f in (("tools", "Trying a tool with it", tools), ("pictures", "Showing it a picture", pictures), ("long", "Giving it a longer text", lambda a: long(a, much))):
        if stop():
            break
        if k == "pictures" and not lines.get("mmproj"):
            continue
        tell(say, None)
        for _ in (1, 2):                    # one slip isn't "can't"
            try:
                out[k] = bool(f(ask))
            except urllib.error.HTTPError as e:
                out[k] = False if e.code in (400, 500, 501) else None       # the engine refuses it for this model
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                out[k] = None
                break
            if out[k]:
                break
    return out


def words(can):
    """In plain words what was tried and how it went."""
    if not can:
        return ""
    yes = {True: "yes", False: "no", None: "not known"}
    s = ["Answers: yes", "Uses tools: " + yes[can.get("tools")], "Sees pictures: " + ("no picture reader" if can.get("reader") is False else yes[can.get("pictures")]),
         "Longer text: " + ("yes, tried with about %s words" % format(int(round(can["tokens"] * .75, -2)), ",") if can.get("long") and can.get("tokens") else yes[can.get("long")])]
    return ". ".join(s) + "." + (" Without tools it can talk, but it can't work with files or the web." if can.get("tools") is False else "")


def key(path):
    """One model = its file's name and size, wherever it lies."""
    return "%s|%d" % (os.path.basename(path).lower(), os.path.getsize(path))


def facts(file):
    try:
        with open(file, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def keep(file, path, r, engine):
    """The facts of one model, noted on this PC only. r = what trial.run gave."""
    if r.get("can"):
        d = facts(file)
        d[key(path)] = {**r["can"], "date": time.strftime("%Y-%m-%d"), "engine": engine, "speed": r.get("speed"), "settings": {k: v for k, v in r["lines"].items() if k not in ("model", "mmproj", "model-draft")}}
        try:
            conf.write(file, json.dumps(d, indent=1))
        except OSError:
            pass            # only a help: the model works without the note
    return r


def everyday(file, path):
    """May this model be offered as the everyday one? Not when it was tried and can't use tools."""
    try:
        return facts(file).get(key(path), {}).get("tools") is not False
    except OSError:
        return True
