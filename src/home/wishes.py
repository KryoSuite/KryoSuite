# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# wishes.py (0.2.24) - what a message wants made, and with what.
#  "again", "from zero", "not like that" = a NEW one from the wish it was about, never the old one enlarged or changed. The earlier one stays.
#  a wish for a picture, a film, a song, a sound, a voice or a 3D model goes to its maker, never into a drawing made of code; also when the switch "Studio" is off.
import re

import filing

K = None          # home_server
_V = r"(?:do|make|try|give|generate|create|render|paint|draw|run|film|shoot|mach(?:e)?|versuch(?:e)?|fais|haz)"
_ANEW = re.compile(r"(?i)^\W*(?:(?:no|nope|nah|hmm+|ugh|ok(?:ay)?|yes|well|please|can you|could you|so|and|now|hey)\b[\s,.!]*)*(?:"
                   r"again\b|once more|one more (?:time|try)|another (?:one|try|version|go)\b|redo\b|start (?:over|again|from)|(?:a )?(?:new|different|fresh) (?:one|version|try)\b|from (?:zero|scratch|the (?:start|beginning))|not like (?:that|this)|try (?:something|it) (?:else|different(?:ly)?)|"
                   r"nochmal|noch (?:mal|einmal|ein(?:s|en|e)?)|neu machen|von vorn|encore(?: une fois)?|otra vez|de nuevo|" + _V + r"\b(?:\s+(?:it|this|that|one|me|the|a|an|another|picture|image|photo|video|song|thing|es|das|le|lo)){0,4}\s+(?:again|once more|over(?: again)?|from (?:zero|scratch|the (?:start|beginning))|nochmal|neu|encore|otra vez|differently)\b|" + _V + r"\s+(?:me\s+)?(?:another|a new|a different|a fresh) (?:one|version|try|go)\b)")
_LATE = re.compile(r"(?i)\b(?:from (?:zero|scratch)|start over|(?:do|make|try) (?:it|this|that) (?:again|over)|try again|not like (?:that|this)[,.! ]+(?:again|new|make|do|try))\b")
_BIGGER = re.compile(r"(?i)\b(?:enlarge|upscale|(?:bigger|larger|sharper) again|blow (?:it|this|that) up|vergr\u00f6\u00dfer\w*|agrandi\w*)\b")
_SEE = re.compile(r"(?i)\b(?:show|open|play|see|read|say|send|tell|explain|look at|zeig)\b[^.!?]{0,30}\bagain\b|\bnever again\b|\bagain and again\b|\bagain\s*\?\s*$")
_DROP = re.compile(r"(?i)\b(?:but|and|in|at|please|dawg|buddy|bro|dude|lol|man|want|need|yes|no|not|again|once more|over|just|now|then|this time|\d+ ?k|uhd|(?:full )?hd|quality|resolution|version|one|it|this|that)\b|[^\w\s]")
_FILM = re.compile(r"(?i)\b(?:video|film|clip|movie|animat\w*|footage)\b")

_CODE = re.compile(r"(?i)\b(?:svg|html|css|canvas|javascript|python|code|script|ascii|web ?(?:page|site)|landing page|program|app|excel|spreadsheet|word document|diagram|flow ?chart|chart|graph|plot|table|mermaid|latex|slides?|presentation|matplotlib|three\.?js|shader|blender)\b")
_ASKS = re.compile(r"(?i)^\W*(?:how|what|why|when|where|who|which|is|are|does|do you|did|should|explain|tell me|describe|find|search|look for|look up|list|rename|move|delete|open|where's|what's)\b")
_WANT = r"(?i)\b(?:make|create|generate|draw|paint|render|design|give|show|want|need|get|whip up|do|let'?s (?:see|have)|can i (?:get|have|see)|i'?d like|mach|erstelle|zeichne|male|fais|dessine|haz|dibuja)\b[^.!?\n]{0,60}?\b"
KINDS = (("make_3d", re.compile(_WANT + r"(?:3[- ]?d (?:model|figure|object|print|version|thing)|3[- ]?d\b)"), "3D model"),
         ("make_video", re.compile(_WANT + r"(?:video|film|clip|movie|animation)\b"), "video"),
         ("make_song", re.compile(_WANT + r"(?:song|music|melody|beat|tune|soundtrack|lied)\b"), "song"),
         ("make_sound", re.compile(_WANT + r"(?:sound effects?|sound of|noise of)\b"), "sound"),
         ("speak", re.compile(r"(?i)\b(?:read (?:this|it|that|the text) (?:out|aloud)|say (?:this|it) out loud|voice ?over|narrat\w+)\b"), "voice"),
         ("make_image", re.compile(_WANT + r"(?:pictures?|pics?|images?|photos?|painting|portrait|illustration|wallpaper|artwork|poster|drawing|sketch|bild|image|dibujo|imagen)\b|(?i:^\W*(?:please\s+|can you\s+|could you\s+)*(?:draw|paint|sketch|zeichne|male|dessine|dibuja)\s+(?:me\s+)?(?:a|an|the|some|my|our|ein\w*|une?|una?)\b)".replace("(?i:", "(?:")), "picture"))
CHANGES = {"enlarge_image": "make_image", "edit_image": "make_image", "edit_video": "make_video"}


#, "I said do it again" is a no to enlarging, and scolding is for KryoSuite, never for the maker. Only what lies behind them is cut: parts about what went wrong (told in the past) and about how to do it.
_NOT_BIGGER = re.compile(r"(?i)\b(?:didn'?t|did not|don'?t|do not|never|not|no|without|instead of)\b[^.!?,;\n]{0,30}?\b(?:up-?scal\w*|enlarg\w*)")
_SCOLD = re.compile(r"(?i)\b(?:didn'?t|did not|wasn'?t|was not|weren'?t|not what (?:i|we)|nice try|i (?:said|asked|told|meant)|you (?:failed|could (?:clearly )?see|messed)|phased|morph(?:ed|ing|s)?|glitch\w*|up-?scal\w*|enlarg\w*|re-?try|try again|redo|go back to the (?:original|first|old|last)|(?:do|make|try) (?:it|this|that) (?:again|over)|(?:it|that|this|he|she|they)(?:'s| is| was| looks?| looked) (?:bad|wrong|terrible|awful|ugly|horrible|not (?:good|right)))\b|^\W*(?:(?:no|nope|nah|okay|ok|ugh|again|once more)\b\W*)+$")
_SLANG = re.compile(r"(?i)[\s,]*\b(?:dawg|buddy|bro|dude|lol|(?:in |at )?\d+ ?k|from (?:0|zero|scratch))\b")
_NAMES = re.compile(r"(?i)\b(?:make|create|generate|give|show|draw|paint|render|film|want|need)\b(?: me| us)? (?:an?|the|some|my|our)\s+(?!new\b|different\b|fresh\b|bit\b|little (?:more|less|bit)\b)\w+|\b(?:picture|image|photo|video|clip|song|model) (?:of|about)\b")
_PARTS = re.compile(r"(?i)[.!?,;\n]+\s*(?:(?:and|but|so|then)\s+)*|\s+(?:but|and)\s+")


def clean(text):
    """The part of a second try that is about the thing itself. Nothing to cut: exactly as it was said."""
    t = str(text or ""); parts = [x.strip() for x in _PARTS.split(t) if x.strip()]; keep = [x for x in parts if not _SCOLD.search(x)]
    out = t if len(keep) == len(parts) else ", ".join(keep)
    return re.sub(r"\s{2,}", " ", _SLANG.sub("", out)).strip(" ,") if _SCOLD.search(t) or _SLANG.search(out) else out


def anew(text):
    """Does it want a new one instead of the old one changed?"""
    t = _NOT_BIGGER.sub(" ", str(text or "")[:600])
    return bool((_ANEW.search(t) or _LATE.search(t)) and not _BIGGER.search(t) and not _SEE.search(t))


def kind(text):
    """The maker this message needs, or None: ("make_image", "picture")"""
    t = str(text or "")[:1500]
    if _ASKS.match(t) or _CODE.search(t):
        return None
    return next(((tool, word) for tool, rx, word in KINDS if rx.search(t)), None)


def _said(chat):
    out = []
    for m in chat.get("messages") or []:
        if m.get("role") == "user" and not m.get("auto") and m.get("source") != "companion":
            c = m.get("said") if m.get("mid") else m.get("content")
            c = " ".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else c
            if (c or "").strip():
                out.append(c.strip())
    return out


def words(chat, tool, mine):
    """What the maker is told. A message that names its own thing goes through unchanged. "Again" and "in blue this time" go together with the wish they are about, in the person's own words."""
    new = anew(mine)
    if not mine or filing.own_thing(mine) and not new:
        return mine
    before = _said(chat)
    before = before[:-1] if before and before[-1] in mine else before
    old = [x for x in (clean(t) if anew(t) else t for t in before) if x and not anew(x)]; thing = next((t for t in reversed(old) if filing.own_thing(t)), "")
    if tool == "make_video":
        film = next((t for t in reversed(old) if _FILM.search(t)), "")
        base = "\n".join(dict.fromkeys(x for x in (thing, film) if x)) if film else thing
    else:
        base = thing
    if not base:
        return mine
    rest = clean(_ANEW.sub(" ", mine) if new else mine); own = filing.own_thing(rest) if new and _NAMES.search(rest) else ""
    if own:                                                         # a second try that names its thing once more: the same thing = the first wish, another = only that
        return base if own == filing.own_thing(base) else rest
    more = [x for x in re.findall(r"[^\W\d_]{3,}", _DROP.sub(" ", _LATE.sub(" ", rest)))]
    return base + ("\n" + re.sub(r"^(?i:\W*(?:but|and)\b)?\W*", "", rest).strip() if more else "")


def step(chat, name, args, have):
    """A step that isn't what was asked for: one sentence to the model instead. "" = go on. At most twice in an answer, then it has its way."""
    short, mine = name.split("__")[-1], K.last_user_text(chat); n = chat.setdefault("_steered", {}); key = str(len(_said(chat)))
    names = {t["function"]["name"].split("__")[-1] for t in have or []}
    if n.get("at") != key:
        n.clear(); n.update(at=key, n=0)
    say = ""
    if short in CHANGES and CHANGES[short] in names and anew(mine) and not (short == "edit_video" and str(args.get("operation")) in ("join", "add_audio")):
        say = ("Not done: the user wants a NEW one from the beginning, not the old one %s. Call %s now; KryoSuite gives it the whole wish. The earlier one stays where it is." % ("made bigger" if short == "enlarge_image" else "changed", CHANGES[short]))
    elif short in ("write_file", "run_command", "blender_python") and not n.get("made"):
        want = kind(mine)
        if want and want[0] in names:
            say = "Not done: the user wants a real %s, and this PC has a maker for that. Call %s with the user's own words. Don't draw or build it with code." % (want[1], want[0])
    if short in names and short == (kind(mine) or ("",))[0]:
        n["made"] = True
    if say and n["n"] < 2:
        n["n"] += 1
        return say
    return ""


def outside(b):
    """The tools of OpenCode and Claude Code ask here before a maker starts. They don't say which chat asks: only when exactly one is at work, and it is one of those. {"words": what the maker gets, "no": a sentence instead of the step}"""
    tool, sent = str(b.get("tool") or ""), str(b.get("words") or ""); now = [c for c in list(K.state["live"].values()) if isinstance(c, dict)]
    if len(now) != 1 or K.harness_of(now[0]) == "direct":
        return {"words": sent, "no": ""}
    chat = now[0]
    if tool in CHANGES:
        return {"words": sent, "no": step(chat, tool, {}, [{"function": {"name": n}} for n in ("make_image", "make_video")])}
    if tool not in ("make_image", "make_video") or K.settings().get("picture_words", "exact") == "model" or b.get("start") and not anew(sent) or filing.own_thing(sent) and not anew(sent):
        return {"words": sent, "no": ""}           # it names its thing itself, or the start picture does
    return {"words": words(chat, tool, sent), "no": ""}
