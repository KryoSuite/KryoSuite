# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""the model picks its own words for a web search, so the name of somebody the person knows could go out with them.
  clean(chat, query)  ->  (query without such names, True when something was left out)
Whose name is private is read from how the person wrote it: "my son Leo", "Karen is my boss", "a letter to Karen Miller", "my name is ...". A name the person asks to look up stays in."""
import re, urllib.parse

K = None
_N = r"[^\W\d_a-z][\w'\u2019-]+(?: (?:de |van |von |da |del |la )?[^\W\d_a-z][\w'\u2019-]+){0,2}"          # one to three words with a capital letter
_WHO = (r"(?:ex-?|step-?|grand|great-?|best |older |younger |little |big |late )*(?:wife|husband|spouse|partner|fianc\u00e9e?|girlfriend|boyfriend|son|daughter|child|kid|baby|bab(?:y|ies)|mother|father|mom|mum|dad|parents?|brother|sister|sibling|twins?|uncle|aunt|cousin|nephew|niece|"
        r"grandma|grandpa|granny|friend|buddy|mate|roommate|neighbou?r|boss|manager|supervisor|coworker|co-worker|colleague|employee|client|customer|patient|student|teacher|doctor|therapist|lawyer|landlord|tenant|coach|pastor|crush|date|in-law|dog|cat|"
        r"frau|mann|sohn|tochter|mutter|vater|bruder|schwester|freund(?:in)?|nachbar(?:in)?|chef(?:in)?|kolleg(?:e|in)|esposa|esposo|marido|mujer|hijo|hija|madre|padre|hermano|hermana|amigo|amiga|jefe|jefa|vecino|vecina|femme|mari|fils|fille|m\u00e8re|p\u00e8re|fr\u00e8re|s\u0153ur|amie?|patronne?|voisine?)")
_MY = r"(?:my|our|his|her|their|meine?[mnr]?|unsere?[mnr]?|mis?|nuestr[oa]|mon|ma|mes|notre)"
_FORMS = [re.compile(x) for x in (
    r"\b(?i:%s (?:\w+ )?%s)(?:'s name is| is (?:named|called)|,? named|,? called|,|:| hei\u00dft| se llama| s'appelle)? (?P<n>%s)" % (_MY, _WHO, _N),
    r"\b(?P<n>%s),? (?i:(?:is|was|who is|who's|ist|es|est) (?:%s) (?:\w+ )?%s)\b" % (_N, _MY, _WHO),
    r"\b(?i:my name is|my name's|call me|ich hei\u00dfe|mein name ist|me llamo|je m'appelle) (?P<n>%s)" % _N,
    r"\b(?i:(?:e-?mail|letter|message|text|note|card|invitation|invite|reply|answer|speech|toast|poem|gift|present|brief|carta|lettre)s? (?:to|for|an|f\u00fcr|para|\u00e0|pour)) (?P<n>%s)" % _N)]
_LOW = re.compile(r"\b(?:%s (?:\w+ )?%s) (?:(?:is |,)?(?:named|called)|hei\u00dft|se llama|s'appelle) (?P<n>[^\W\d_][\w'\u2019-]+)" % (_MY, _WHO), re.I)          # "my son called leo"
_ASKED = re.compile(r"\b(?:look(?:ing)? (?:\w+ )?up|search|google|find (?:out|me|info\w*|anything)|who (?:is|was|are)|what (?:do you|can you) (?:know|find)|wer ist|suche?|busca|qui\u00e9n es|cherche|qui est)\b", re.I)
_NOT = set("the a an i it this that these those you we they he she english german french spanish christmas easter monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december windows google amazon microsoft apple".split())
_ALWAYS = re.compile(r"\S+@\S+\.\w+|\b[A-Za-z]:[\\/]Users[\\/][^\\/\s]+\S*")


def start(k):
    global K
    K = k


def _texts(chat):
    for m in chat.get("messages") or []:
        if m.get("role") == "user" and not m.get("auto"):
            c = m.get("said") or m.get("content") or ""
            yield " ".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else str(c)


def names(chat):
    """The words of private names in this chat, small letters."""
    out, now = set(), K.last_user_text(chat) if K else ""
    asked = " ".join(s for s in re.split(r"(?<=[.!?])\s|\n", now) if _ASKED.search(s)).lower()
    for t in _texts(chat):
        t = t[:20000]
        for r in _FORMS + [_LOW]:
            for m in r.finditer(t):
                for w in re.findall(r"[^\W\d_][\w'\u2019-]+", re.sub(r"['\u2019]s\b", "", m["n"])):
                    w = w.lower()
                    if w not in _NOT and len(w) > 1 and not re.search(r"\b%s\b" % re.escape(w), asked):
                        out.add(w)
    return out


NONE = "Not done: only a private name was left to search for. Names of people the user knows don't go into a web search. Answer from what the user told you, or ask the user."


def step(chat, name, args, emit):
    """Before a step that sends words out: '' = go on (args may be shorter now), else what the model reads instead."""
    short = name.split("__")[-1]
    if short == "read_page":          # a search page can be read by its address, too
        q = urllib.parse.unquote_plus(str(args.get("url") or "").partition("?")[2])
        return NONE if q and clean(chat, q)[1] else ""
    key = {"web_search": "query", "find_photos": "thing"}.get(short)
    if not key or not isinstance(args.get(key), str):
        return ""
    args[key], left = clean(chat, args[key])
    if left and not chat.get("_names_said"):
        chat["_names_said"] = True
        emit("notice", "Private names and addresses are left out of web searches.")
    return NONE if left and not re.search(r"\w{2}", args[key]) else ""


def others(query):
    """For a search that comes from OpenCode or Claude Code: their tools don't say which chat asks, so the names of all their chats that are at work count."""
    now = [c for c in list(K.state["live"].values()) if isinstance(c, dict) and K.harness_of(c) != "direct"]; left = False
    for c in now:
        query, x = clean(c, query); left = left or x
    if left:
        for c in now:
            if not c.get("_names_said"):
                c["_names_said"] = True; K.publish("notice", {"text": "Private names and addresses are left out of web searches."}, c["id"])
    return {"query": query, "no": NONE if left and not re.search(r"\w{2}", query) else ""}


def clean(chat, query):
    q = str(query or ""); new = _ALWAYS.sub(" ", q)
    own = names(chat)
    if own:
        new = re.sub(r"[^\W\d_][\w'\u2019-]*", lambda m: "" if re.sub(r"['\u2019]s?$", "", m[0]).lower() in own else m[0], new)
    if new == q:
        return q, False
    return re.sub(r"\s+", " ", re.sub(r"[\"'\u2019(\[]\s*[\"'\u2019)\]]", " ", new)).strip(" ,;:-"), True
