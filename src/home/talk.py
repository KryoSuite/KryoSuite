# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# talk.py ( to) - what KryoSuite puts beside a person's message, and when it keeps quiet.
# A remark about a model ("how come you did so badly", "that one beats you") is talk: the model answers the words themselves. Only a real question which model to use gets the list.
import json, os, re

_ONE = r"(?:models?|ais?|llms?|chat ?bots?|qwen\S*|glimmer\S*|gemma\S*|mistral\S*|nemotron\S*|llama\S*|deepseek\S*|phi\S*|granite\S*)"
WISH = re.compile(r"\b(?:which|what)(?:'s|s)? (?:\w+[ -]){0,4}?%(o)s\b|\b(?:which|what) (?:one|is|are|would be|do you (?:recommend|suggest))\b.{0,40}\b(?:better|best|faster|fastest|smarter|smartest|good|newest|latest|stronger)\b|"
                  r"\b(?:should|can|could|may|would|do|must) (?:i|we) (?:\w+ ){0,2}?(?:use|run|switch|pick|choose|try|take|get|need|change|load|add|install)\b|\b(?:recommend|suggest)\b|\b(?:is|are) there\b.{0,50}\b(?:%(o)s|better|newer|faster|smarter|uncensored)\b|"
                  r"^\W*(?:(?:hey|hi|ok|okay|so|and|but|please)\W+)*(?:is|are|does|do|will|can|could|has|have|did|any)\b.{0,80}\b(?:better|faster|smarter|stronger|newer|newest|latest|best|uncensored|censored|out|released|run|fit|good)\b|"
                  r"^\W*(?:what's |whats |what is )?(?:the )?(?:newest|latest)\b|\b(?:find|look for|search for|get|show|list|compare|give|tell|name|download|add|want|need|looking for)\b.{0,50}\b%(o)s\b|\bwhat(?:'s| is| are)? (?:about|the difference)\b|\b(?:vs\.?|versus)\b" % {"o": _ONE}, re.I)
REMARK = re.compile(r"\bhow come\b|\bwhy (?:do|did|does|are|is|were|was|would|can't|cant|don't|dont|didn't|didnt|won't|wont|the hell|the fuck) (?:you|u|he|she|it|they|%s)\b|\b(?:supposed|meant) to\b|\b(?:my|the) point\b|\bbone to pick\b|\bdo (?:you|u) even\b|"
                    r"\b(?:you|u|he|she|it|they|%s) (?:just |only |really |even |totally |never |always |clearly )*(?:gave|made|did|didn't|didnt|don't|dont|beats?|beat|wrote|goofed|failed|lost|won|finished|started|ignored?|messed|screwed|broke|forgot|got|keeps?|kept|missed|proved|proves|said|told|claim\w*|lied?)\b|"
                    r"\b(?:you|u)(?:'re| are|r)? (?:just |only |so |too |really |very |kinda |pretty |being )*(?:letting|losing|ignoring|slow|dumb|stupid|useless|bad|wrong|terrible|lazy|the (?:better|best|worse|worst)\b.{0,20}\bfor the job)\b|\b(?:we|i) (?:were|was|used|had|have been|don't use|dont use|stopped|started) \b" % (_ONE, _ONE), re.I)
_ORDER = re.compile(r"^\W*(?:(?:hey|hi|ok|okay|so|and|but|please|can you|could you)\W+)*(?:tell|show|explain|describe|open|help|list|teach|give)\b", re.I)
_ASK = re.compile(r"\?|^\W*(?:(?:hey|hi|ok|okay|so|and|but|please)\W+)*(?:who|what|whats|what's|when|where|which|why|how|is|are|was|were|did|do|does|has|have|will|can|could|any)\b", re.I)
SHORT = 14


def _parts(t):
    return [x for x in re.split(r"(?<=[.?!;])\s+|\n+", (t or "").replace("\u2019", "'")) if x.strip()]


def chooses(t):
    """Does the person ask which model to use, or whether there is a better or newer one? A complaint, a story or a verdict about models is no such question."""
    ps = _parts(t)
    if any(WISH.search(p) and not REMARK.search(p) for p in ps):
        return True
    return not any(REMARK.search(p) for p in ps) and len((t or "").split()) <= SHORT and any(_ASK.search(p) for p in ps)


# "model" alone may be a car or a 3D print: it takes a sign that an AI is meant
_AI = re.compile(r"\b(?:cod(?:e|ing)|program\w*|writing|stor(?:y|ies)|chat\w*|questions|translat\w*|on (?:this|my) (?:pc|computer)|for (?:this|my) (?:pc|computer|card|gpu)|can i run|(?:i|we) (?:can|could) run|run here|vram|local|gguf|than (?:you|u)|you have|instead of (?:you|u))\b", re.I)
_THING = re.compile(r"\b(?:3-?d|print\w*|stl|mesh|cars?|trucks?|bikes?|phones?|guns?|lego|trains?|printers?|tv|laptops?|cards? model|fashion|blender|cad)\b", re.I)


def which(t):
    """Which AI model for coding, for stories, for this PC ... , said without a name."""
    return any(re.search(r"\bmodels?\b", p, re.I) and _AI.search(p) and not _THING.search(p) and WISH.search(p) and not REMARK.search(p) for p in _parts(t))


def asks(t):
    """Is there a question or a "show me" in it, not only a remark?"""
    return any((_ASK.search(p) or _ORDER.search(p)) and not REMARK.search(p) for p in _parts(t))


# ---------------------------------------------------------------- learned skills: one everyday word is no match
EVERYDAY = set("job jobs model models app apps program programs project projects file files folder folders thing things work works working worked chat chats pc computer kryosuite kryo ai test tests time times day way "
               "good better best bad new old now today still really actually right wrong same different big small fast slow run runs running start started stop done finish finished give gave try tried look see know think "
               "say said tell told point point's version variant real because then than them his her him there their over out back off down much many more most less even also ever never always nothing something anything everything "
               "bro dude man guy lol shit fuck damn ok okay thanks please sorry only every each other".split())


def enough(words, triggers):
    """-> how well a learned skill fits these words; 0 = not at all. Two telling words, or the only one the skill has."""
    a = {w for w in triggers if w not in EVERYDAY}
    n = len(a & (words - EVERYDAY))
    return n if n >= min(2, len(a) or 9) else 0


FIRST = "Answer the question itself in the first sentence, in two to four short sentences."
HEAD = "[KryoSuite put this here for this message; the user didn't write it and doesn't see it. Use what fits, leave out the rest without a word.]\n"


BRIEF = re.compile(r"(?i)^\W*(?:what|which|who|whose|when|where|why|how|do|does|did|is|are|am|can|could|will|would|should|has|have|hi|hello|hey)\b|\?\s*$")
WIDE = re.compile(r"(?i)\b(?:explain|describe|detail\w*|step by step|steps|write|story|stories|list|all|every|compare|plan|long|essay|make|create|build|draw|find out|look up|search)\b")


def brief(said):
    """A short question that wants a short answer. Not for anything that may be long or is a job: with the sentence about two to four sentences half of the long texts came out short."""
    return isinstance(said, str) and 0 < len(said.split()) <= 16 and bool(BRIEF.search(said)) and not WIDE.search(said)


def beside(notes, small=False):
    """small = a small model and a brief question."""
    """Text that only belongs to the newest message stands behind it, never at the front of the chat: so the engine can keep everything before."""
    notes = [n for n in notes if n]
    if not small and len(notes) == 1 and notes[0][:1] == "(" and notes[0][-1:] == ")":          # one short fact in brackets (names.told), a longer question: as it is
        return notes[0]
    # a small model took the heading for an order to look things up. Told to answer first, it doesn't (LFM3: tool instead of an answer 16 of 60 before, 0 of 60 with it; right answers 40 and 60; MiniCPM5 43 and 53; Ling 3.0 tiny 44 and 58)
    return (HEAD[:-2] + " " + FIRST + "]\n" if small else HEAD) + "\n\n".join(notes) if notes else ""


# ---------------------------------------------------------------- looking through earlier chats
MISSES, MOST = 2, 4
_seen = {}
ENOUGH = ("Not searched: %s in this answer already. Don't search again. Tell the user in one short sentence that you didn't find it in the earlier chats, use what they have told you, and ask one question only if you can't go on without the answer.")


def fresh(key):
    _seen.pop(key, None)


def recall(key, run):
    """In front of every search through earlier chats. After two without a hit, or four in all, it isn't run any more."""
    if len(_seen) > 200:
        _seen.clear()
    s = _seen.setdefault(key, [0, 0])
    if s[1] >= MISSES or s[0] >= MOST:
        return ENOUGH % ("two searches found nothing" if s[1] >= MISSES else "%d searches ran" % s[0])
    r = run(); s[0] += 1
    text = r if isinstance(r, str) else "".join(str(c.get("text") or "") for c in (r or {}).get("content") or [] if isinstance(c, dict))
    if text.startswith("No matching past chats"):
        s[1] += 1
        if s[1] >= MISSES:
            more = " " + ENOUGH % "two searches found nothing"
            r = r + more if isinstance(r, str) else {**r, "content": [{"type": "text", "text": text + more}]}
    return r


# ---------------------------------------------------------------- looking through folders after a mere remark
LOOKS = 2
_LOOK = ("list_dir", "read_file", "search_files")
_QUIET = _LOOK + ("recall_chats", "project_board", "web_search", "ai_status")
_looks = {}
_FILE = re.compile(r"\b(?:files?|folders?|director(?:y|ies)|drive|desktop|downloads?|documents?|notes?|logs?|codes?|scripts?|repo|project|csv|pdf|look|check|find|search|open|read (?:the|my|this|it|through)\b(?! (?:whole |last |entire )?(?:messages?|response|reply|words|text))|fix|continue|go on|keep going|try again|do it)\b|[a-z]:[\\/]|\.\w{2,4}\b(?!\s*\d)", re.I)
NO_MORE = ("Not opened: two looks into folders are enough here. The user made a remark, asked for no file, and you don't know where such a file would be. Don't look further. Answer what the user said from what they have told you; "
           "say in one short sentence what you don't know, and ask one question only if you can't go on without the answer.")


def look(chat, tool):
    """In front of every look into a folder or file. '' = go on. Only a remark in a chat without any work in it is limited: a wish, a question, a file, an attachment, a project or anything done here before = no limit."""
    ms = (chat or {}).get("messages") or []
    said = [m for m in ms if m.get("role") == "user"]
    if tool not in _LOOK or not said or chat.get("project") or any(m.get("attachments") or m.get("images") for m in said):
        return ""
    if any(str((c.get("function") or {}).get("name") or "").split("__")[-1] not in _QUIET for m in ms for c in m.get("tool_calls") or []):
        return ""
    t = said[-1].get("content")
    if not isinstance(t, str) or _FILE.search(re.sub(r"(?i)\b(?:be|gguf|gsq|quant) files?\b|\bmodel file\b", " ", t)) or asks(t) or not any(REMARK.search(p) for p in _parts(t)):
        return ""
    if len(_looks) > 200:
        _looks.clear()
    k = (chat.get("id"), len(said)); _looks[k] = _looks.get(k, 0) + 1
    return NO_MORE if _looks[k] > LOOKS else ""


# ---------------------------------------------------------------- a word of advice for one kind of model
_notes = {"mt": None, "d": {}}


def note(arch):
    """model_notes.json beside this file: {kind of model as its own file names it: text}. Nothing there = nothing said."""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model_notes.json")
    try:
        mt = os.path.getmtime(p)
        if mt != _notes["mt"]:
            with open(p, encoding="utf-8") as f:
                _notes.update(mt=mt, d=json.load(f))
    except (OSError, ValueError):
        pass
    return str(_notes["d"].get(arch or "") or "")
