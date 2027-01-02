# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""what KryoSuite knows about a special field, given to the model only when a message is about it. One text file per field in knowhow\\; nothing of it is in any other chat, no tool, no line that is always there.
A file: "title:", "short:" (at most 350 letters), then the text; parts under "[[engine]]" come along only when that engine is named. The first time all of it (at most 3,600 letters), later in the same chat only the short line, until a summary has swallowed the text."""
import os
import re

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowhow")
MOST, SHORT, ALL = 3600, 350, 6000          # one field, its short line, two fields together
GAME = r"\b(?:games?|gamedev|shooter|fps|platformer|racing|racer|fighting|arena|brawler|rpg|rts|moba|unity|godot|unreal|three\.?js|phaser|babylon\.?js|pixi\.?js)\b"
NET = r"\b(?:online|multiplayer|multi-player|netcode|networking|networked|co-?op|pvp|dedicated servers?|matchmaking|lobby|lobbies|rollback|prediction|lag|desync\w*|(?:over|through) the internet|play(?:s|ing)? (?:together|against each other)|with (?:my |his |her |their )?friends)\b"
ALONE = r"\b(?:netcode|client.?side prediction|rollback (?:netcode|networking)|server reconciliation|lag compensation|purrnet|purrdiction|cheetah (?:netcode|prediction|multiplayer|client))\b|\bcheetah\b(?=.{0,80}\b(?:prediction|multiplayer|netcode|networking)\b)"
NOT = r"\b(?:no|not|without|never|isn't|don't (?:need|want)|single.?player only|only single.?player|offline only)\b[^.!?\n]{0,25}\b(?:online|multiplayer|netcode|co-?op|networking)\b"
MAKE = r"\b(?:build|make|create|develop|write|program|code|design)\b"
THING = r"(?:programs?|apps?|applications?|software|games?|suites?|systems?|platforms?|web ?sites?|web ?shops?|engines?)"
BIG = r"\b(?:game|physics|rendering|render|3d) engine\b|\boperating system\b|\b(?:big|large|huge|complete|full|whole|entire|full-featured|complex)\b(?: [\w-]+){0,3} %s\b" % THING
MANY = r"\b%s\b[^.!?\n]{0,40}\b(?:with|that has|including)\b(?:[^.!?\n]*?(?:,|\band\b)){3}" % THING          # an app with four parts or more
ASKS = r"\W*(?:how|what|why|when|where|who|which|is|are|does|do|did|should|explain|tell me)\b"
def big(t): return bool(not re.match(ASKS, t) and not re.search(r"\b(?:pictures?|images?|photos?|drawings?|posters?|logos?|songs?|story|stories|poem|letter)\b(?: \w+){0,3} (?:of|about|for)\b", t) and re.search(MAKE, t) and (re.search(BIG, t) or re.search(MANY, t) and not re.search(r"\b(?:small|simple|tiny|little|quick)\b", t)))
FILM = r"(?:films?|movies?|animations?|animated \w+|cartoons?|clips?|scenes?|short|shorts|sequences?|fly-?throughs?|walk cycles?|videos?)"
def film3d(t): return bool((re.search(r"\b3-?d[ -](?:\w+[ -]){0,2}%s\b|\b%s\b[^.!?\n]{0,40}\bin 3-?d\b|\banimat\w+\b[^.!?\n]{0,50}\bin 3-?d\b" % (FILM, FILM), t) or re.search(r"\bin blender\b|\bwith blender\b|\bblender (?:%s|file|render|model|project|python)\b" % FILM, t) and not re.search(r"\b(?:smoothies?|soup|recipes?|kitchen|juice|shakes?)\b", t))
    and not re.search(r"\b(?:3-?d.?print\w*|printer|stl|slicer|cura|filament|three\.?js|webgl|babylon\w*|unity|godot|unreal|games?|web ?(?:site|page))\b|\b3-?d[ -](?:\w+[ -])?(?:style|look)\b|\bpixar\b", t))
WORDS = {"film-3d.md": ["3d film", "3d animation", "blender", "3d movie", "3d scene"], "multiplayer.md": ["netcode", "multiplayer", "online game", "rollback", "prediction", "lag", "cheetah", "purrnet"], "big-build.md": ["big project", "game engine", "whole program", "big build", "plan", "large game"]}
FIELDS = {"big-build.md": big, "film-3d.md": film3d, "multiplayer.md": lambda t: bool(re.search(ALONE, t) or re.search(GAME, t) and re.search(NET, t)) and not re.search(NOT, t)}
ENGINES = {"unity": r"\bunity\b", "godot": r"\bgodot\b", "unreal": r"\bunreal\b|\bue5\b", "web": r"\bthree\.?js\b|\bphaser\b|\bbabylon|\bpixi\.?js\b|\bbrowser game\b|\bweb game\b"}


def read(name):
    """-> (title, short, {part: text}); the part "" is for everybody"""
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        t = f.read().replace("\r\n", "\n")
    head, body = t.split("\n\n", 1); h = dict(x.split(": ", 1) for x in head.splitlines() if ": " in x)
    bits = re.split(r"(?m)^\[\[(\w+)\]\]\n", body)
    return h["title"], h["short"], dict([("", bits[0].strip())] + [(bits[i], bits[i + 1].strip()) for i in range(1, len(bits), 2)])


def pages():
    """The same texts for the Help, so a person can read what the AI was told."""
    out = []
    for name in sorted(FIELDS):
        title, _, parts = read(name)
        out.append({"id": "know-" + name[:-3], "g": "More", "name": "What the AI knows: " + title, "what": "The AI gets this text when your message is about it. You don't have to do anything.",
                    "say": WORDS[name], "how": [x for p in parts.values() for x in p.split("\n") if x.strip()], "ui": {}})
    return out


def note(chat, said):
    """The text for this message, or "". A message that is stepped through again gets the same text."""
    low = (said or "").lower()[:6000]; out = []; had = chat.setdefault("_know", {}); n = len([m for m in chat.get("messages", []) if m.get("role") == "user"]); upto = chat.get("summary_upto", 0); at = len(chat.get("messages", []))
    for name, fits in FIELDS.items():
        if not fits(low) or name == "big-build.md" and (chat.get("manage") or {}).get("state") in ("run", "final"):          # there KryoSuite leads the plan itself
            continue
        title, short, parts = read(name); engines = sorted(e for e, x in ENGINES.items() if re.search(x, low) and e in parts); was = had.get(name)
        if was and was["n"] != n and was["at"] > upto and set(engines) <= set(was["engines"]):
            out.append("%s: %s" % (title, short[:SHORT])); continue
        out.append(("KNOW-HOW, %s (checked, use it before your own memory):\n%s" % (title, "\n\n".join([parts[""]] + [parts[e] for e in engines])))[:MOST]); had[name] = {"n": n, "at": at, "engines": engines}
    if not had:
        chat.pop("_know", None)
    return "\n\n".join(out)[:ALL]
