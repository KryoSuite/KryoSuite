# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# realthing.py (0.2.21) - a 3D model of a thing that really exists ("a 2002 Classic car as a die-cast car") starts from real photos of it, not from what a painter imagines.
# Wish -> name of the thing -> real photos (only that name leaves this PC) -> one clean picture made from the best photo -> checked against the photos -> 3D -> checked again.
# Measured on eight cars: words alone gave a purple two-door car; the same maker with a clean picture made from a photo gave the right car, twice out of two.
import base64, hashlib, io, json, os, re, urllib.request
import answers, create_api, places, showme
K = None
WANT = 4                     # photos that show the whole thing
VEHICLE = re.compile(r"(?i)\b(car|truck|pick-?up|van|bus|suv|sedan|wagon|coupe|convertible|limousine|taxi|ambulance|jeep|tractor|train|tram|locomotive|auto|lkw|voiture|coche|vehicle)\b")


def start(k):
    global K
    K = k


def _ask(model, text, pics=(), room=300):
    try:
        return K.quick(model, [{"type": "text", "text": text}] + list(pics) if pics else text, room) or ""
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("real thing: %s" % type(e).__name__)
        return ""


def _line(name, t):
    m = re.search(r"(?mi)^\W*%s\W*[:|]\s*(.*)$" % name, t)
    return re.sub(r"\s+", " ", m[1]).strip(" *`\"'.") if m else ""


# ---------------------------------------------------------------- the wish, over several messages
STEP = """An app makes 3D models for a person. What they asked for first: "%s"
Their new message: "%s"
What is the new message? Answer with exactly one line, one of these:
NEW   (they want a different thing now)
CHANGE: <only the change, in their words>   (the same thing, but something about it should be different or added)
COMPLAINT: <only what is wrong with the result, in a few words, or nothing>   (they are not happy with how it came out)
AGAIN   (they only want another try)"""
_BAD = re.compile(r"(?i)\b(wrong|not right|isn'?t right|doesn'?t look|does not look|looks? (?:bad|awful|terrible|nothing like)|terrible|awful|ugly|broken|missing|not what i|that'?s not|this is not|this isn'?t|not even|why (?:is|are|does|did)|falsch|nicht richtig)\b")
_EMPTY = re.compile(r"(?i)^\W*(?:(?:hey|hi|hello|please|ok|okay|so|can|could|would|you|we|i|want|need|let'?s|to|how|about|make|made|create|build|whip|up|me|us|a|an|the|some|new|3[- ]?d|model|models|print|object|thing|something|for|now|again|one|please|get|have|with|of|in|bitte|mach|mir|ein|modell)\W*)+$")


def wish(chat, said, model):
    """-> the whole wish in the person's own words: the first one stays complete, a later change is added, a complaint is remembered but is never a description. "" = they never said of what."""
    w = chat.get("_wish3d") or {}
    if not w:
        first = (chat.get("_made_words") or {}).get("make_3d")          # a chat from the version before
        if first:
            w = {"first": first, "more": [], "wrong": ""}
    if w and w.get("last") == said:
        return _whole(w)
    if not w:
        w = {"first": said, "more": [], "wrong": ""}
    else:
        a = _ask(model, STEP % (_whole(w)[:1500], said[:800]), room=80)
        m = re.search(r"\b(NEW|CHANGE|COMPLAINT|AGAIN)\b\W*(.*)", a)
        what, more = (m[1], m[2].strip(" .*`\"'<>")) if m else ("COMPLAINT" if _BAD.search(said) else "NEW" if len(said.split()) > 25 else "CHANGE", said)
        if what == "NEW" and _EMPTY.match(said):
            what = "AGAIN"
        if what == "NEW":
            w = {"first": said, "more": [], "wrong": ""}
        elif what == "CHANGE":
            w = dict(w, more=(w["more"] + [more or said])[-6:], wrong="")
        elif what == "COMPLAINT":
            w = dict(w, wrong=(more or said)[:200])
    w["last"] = said; chat["_wish3d"] = w
    return "" if _EMPTY.match(w["first"]) and not w["more"] else _whole(w)


def _whole(w):
    return "\n".join([w["first"]] + w["more"])


READ = """Someone wants a 3D model. Their words: "%s"
Fill in these lines, nothing else:
SUBJECT: what the model shows, with every detail they gave (style, material, colours, parts, numbers), without greetings and without "make a 3D model of"
THING: the real existing thing it shows, named as you would search for photos of it, complete: year, maker, model and version (Sport, GT, mark II). Only words of theirs. Leave out style words such as toy, die cast, Lego, statue, and leave out colours and parts. If it is made up, or just any thing of its kind (a red dragon, a coffee cup, an old truck), write: NONE
KIND: one plain word for what it is (car, truck, van, guitar, building, console)
LOOK: what sort of model, only from their words: style and material (a shiny die-cast metal toy model). Nothing said: a clean, detailed model
PARTS: every colour and part they named, each written so that somebody who doesn't know the word can paint it (5 spoke rims: silver wheels with five thick straight spokes like a star). One colour for the whole thing, such as red: the whole body in one even red, no second colour. Two colours: both, and where. Nothing named: NONE
SIGNS: up to four things that anybody would check to see that it is really this one, each in a few words, with commas (four round headlights, four doors, long low body)
COUNT: one, or several when the model has to show more than one separate thing (two cars, a chess set, a person beside a car)"""


def read(said, model):
    t = _ask(model, READ % said[:1800].replace('"', "'"), room=350)
    r = {k: _line(k, t) for k in ("SUBJECT", "THING", "KIND", "LOOK", "PARTS", "SIGNS", "COUNT")}
    r["PARTS"] = "" if re.match(r"(?i)none\b", r["PARTS"]) else r["PARTS"]
    words = {x.lower() for x in re.findall(r"\w+", said)}
    if not re.match(r"(?i)none\b|made up", r["THING"]):          # "Volkswagen Type 2 T1" for a "Volkswagen T1": the model's additions go, the thing stays
        r["THING"] = re.sub(r"(?i)^(?:the|an?)\s+", "", re.split(r"[,;(\[]", r["THING"])[0].strip())          # "Nintendo GameCube, Nintendo, 2001"
        r["THING"] = " ".join(x for x in r["THING"].split() if {y.lower() for y in re.findall(r"\w+", x)} <= words and re.search(r"\w", x))
        r["THING"] = re.sub(r"(?i)(?:\s+(?:of|the|a|an|with|in|for|and|by|from))+$", "", r["THING"])
    th = {x.lower() for x in re.findall(r"\w+", r["THING"])}
    if not th or re.match(r"(?i)none\b|made up", r["THING"]) or not th <= words or len(r["THING"]) > 70 or len(th) < 2 and not re.search(r"\d", r["THING"]) and r["THING"].lower() == r["KIND"].lower():
        r["THING"] = ""          # only the person's own words go to the search
    return r


# ---------------------------------------------------------------- photos
def may_search(chat):
    """May the thing's name go to the web search here? The same rule as for painting a real thing."""
    try:
        return bool(places.tool("search")) and not showme._shut_in(chat) and showme._web(chat, answers.asked(chat)[0])
    except Exception:
        return False


def _sheet(paths, size=400):
    from PIL import Image, ImageDraw
    w = min(3, len(paths)); s = Image.new("RGB", (w * size, -(-len(paths) // w) * size), "white"); pen = ImageDraw.Draw(s)
    for i, p in enumerate(paths):
        with Image.open(p) as im:
            im = im.convert("RGB"); im.thumbnail((size - 10, size - 46))
        s.paste(im, (i % w * size + 5, i // w * size + 40)); pen.text((i % w * size + 8, i // w * size + 2), str(i + 1), fill="black", font_size=34)
    b = io.BytesIO(); s.save(b, "JPEG", quality=90)
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()}}


SIDES = """These %d pictures are numbered. They were found for: %s. One line for each, exactly like this:
<number>: <side>, <whole or cut>, <right or wrong>
<side> is one of: front corner (front and one side are seen), front, side, rear corner, rear, part (only a wheel, seat, engine or other detail), other
whole = the %s can be seen from one end to the other; cut = a big piece of it is outside the picture, so that you only see a half or less
wrong = clearly another thing, another model, a drawing, or changed a lot from how it was built. When you are not sure: right"""
BEST = """These numbered pictures all show: %s. A 3D model is made from one of them. Wanted is: %s
Which picture is nearest to what is wanted (its parts first, such as the kind of wheels, then its colour), shows the %s big, sharp and evenly lit, and from slightly above rather than from the ground? If it has wheels, take one where the front wheels point straight ahead, when there is such a picture. Rather one with nothing else beside it. Look closely at that part in every picture. Answer with the number of the picture only."""
RANK = {"front corner": 0, "side": 1, "front": 2, "rear corner": 3, "rear": 4}


def _sides(model, r, paths):
    out = {}
    for i in range(0, len(paths), 9):
        some = paths[i:i + 9]; t = _ask(model, SIDES % (len(some), r["THING"], r["KIND"] or "thing"), [_sheet(some)], 260)
        for n, side, whole, right in re.findall(r"(?mi)^\W*(\d+)\W+(front corner|rear corner|front|side|rear|part|other)\W+(whole|cut)\W+(right|wrong)", t):
            if 0 < int(n) <= len(some):
                out[some[int(n) - 1]] = (side.lower(), whole.lower() == "whole", right.lower() == "right")
    K.log("real photos: %d looked at, %d of the right thing (%s)" % (len(paths), sum(x[2] and x[0] in RANK for x in out.values()), ", ".join("%s%s%s" % (x[0], "" if x[1] else " cut", "" if x[2] else " wrong") for x in out.values())))
    return out


def photos(chat, r, model, stopped, stage):
    """-> [(path, side)] of the whole thing, the best one to start from first."""
    good = {p: (side, full, True) for p, side, full in (chat.get("_photos") or {}).get(r["THING"].lower(), []) if os.path.isfile(p)}          # looked at before in this chat
    given = [p for p in chat.get("_found_photos") or [] if os.path.isfile(p)][-12:]          # found in this chat before the model was asked for: they are used, too
    pool = [p for p in dict.fromkeys(given) if p not in good]
    if pool:
        good.update({p: s for p, s in _sides(model, r, pool).items() if s[2] and s[0] in RANK})
    known = set()
    if may_search(chat):
        for more in ("", " front three quarter exterior", " side profile exterior", " seen from behind exterior") if VEHICLE.search(r["KIND"]) else ("", " product photo", " side view", " back view"):
            if stopped() or len(good) >= WANT and any(s[1] and RANK[s[0]] < 2 for s in good.values()) and len({s[0] for s in good.values()}) > 1:
                break
            stage("looking for real photos")
            try:
                got = [x["path"] for x in showme.find(r["THING"] + more, 6, stopped, None, "sources")]
            except K.StoppedByUser:
                raise
            except Exception as e:
                K.log("real photos: %s" % type(e).__name__)
                break
            new = []
            for p in got:          # the same photo comes back for other words, too
                with open(p, "rb") as f:
                    h = hashlib.sha256(f.read()).hexdigest()
                if h not in known:
                    known.add(h); new.append(p)
            good.update({p: s for p, s in _sides(model, r, new).items() if s[2] and s[0] in RANK} if new else {})
    keep = sorted(good, key=lambda p: (not good[p][1], RANK[good[p][0]]))[:8]; near = [p for p in keep if good[p][:2] == good[keep[0]][:2]]; used = (chat.get("_photo_used") or {}).get(r["THING"].lower()) or []
    if r["wrong"] and any(p not in used for p in near):          # they weren't happy: start from another photo than last time
        near = [p for p in near if p not in used]; keep = near + [p for p in keep if p not in near]
    if len(near) > 1 and not stopped():          # several from the best side: the one that is nearest to the wish (colour, wheels) and shows it big and sharp
        m = re.search(r"\d+", _ask(model, BEST % (r["THING"], r["PARTS"] or r["SUBJECT"] or r["LOOK"], r["KIND"] or "thing") + (" The try before was wrong here, so look at this first: %s." % r["wrong"] if r["wrong"] else ""), [_sheet(near[:6], 640)], 20))
        if m and 0 < int(m[0]) <= len(near):
            keep.remove(near[int(m[0]) - 1]); keep.insert(0, near[int(m[0]) - 1])
    chat.setdefault("_photos", {})[r["THING"].lower()] = [[p, good[p][0], good[p][1]] for p in keep]
    return [(p, good[p][0]) for p in keep]


# ---------------------------------------------------------------- the clean picture
def can_edit():
    if not places.tool("pictures"):
        return False
    if places.mine:
        return True
    import kryo_tools
    return bool(kryo_tools.can("pictures", "edit"))


RIMS = re.compile(r"(?i)\b(black|white|gold\w*|bronze|copper|red|blue|green|yellow|orange|purple|pink|grey|gray|dark|colou?red|matte|painted|body.colou?red?)\b(?:(?!\b(?:with|and)\b)[\w\s-]){0,24}\b(rims?|wheels?|spokes?)\b|\b(rims?|wheels?|spokes?)\b[\w\s-]{0,12}\b(in|are|painted)\b")


def _rims(r, wrong=""):
    """Black rims in black tyres hide the spokes, and a new paint would run over them: bright metal, unless somebody named another colour."""
    said = re.sub(r"(?i)hot[\s-]?wheels", "", " ; ".join((r["PARTS"], r["LOOK"], wrong)))
    return "" if RIMS.search(said) else " The wheel rims are bright silver metal, every spoke is clearly visible, the tyres are black."


EXTRA = re.compile(r"(?i)\b(with|and|plus|including|on|next to|beside|mit|und)\b.{0,60}\b(controller|cable|cord|stand|base|box|accessor\w*|trailer|remote|case|charger|strap|amp|kabel|st[äa]nder)s?\b")          # asked for: it stays


def _clean(r, wrong=""):
    k = r["KIND"] or "thing"
    look = r["LOOK"] or "a clean, detailed model"
    look = look if re.match(r"(?i)(a|an|the|one)\b", look) else "a " + look
    return ("Turn this %s into %s of exactly the same %s: same body, same proportions%s. %s"
            "Three-quarter view from the front corner, slightly from above. The whole %s, centred, with space around it, on a plain light grey background, soft even light from all sides, "
            "no strong reflections, no shadow, no text, no people.%s%s%s"
            % (k, look, k, ", same " + r["SIGNS"] if r["SIGNS"] else "", "New on it and clearly seen: %s. " % r["PARTS"].rstrip(".") if r["PARTS"] else "", k,
               "" if EXTRA.search(r.get("words") or "") else " Only the %s itself: accessories, cables, stands and other things beside it are gone." % k,
               " All windows are solid black glass and nothing inside can be seen. The number plate is blank. All wheels point straight ahead, none is turned to the side." + _rims(r, wrong) if VEHICLE.search(k) else "", " Take care of this: %s." % wrong if wrong else ""))


def _picture(body, stop=lambda: False):
    create_api.wake()
    d = create_api.door_picture(dict({"shape": "square", "helper": "off", "uncensored_chat": False, "tag": "for3d_"}, **body), stop, 1800)
    return d["path"] if os.path.isfile(d.get("path") or "") else None


SAME = """Picture 1 is a real photo of: %s. %s made from it to build a 3D model. Asked for was: %s
One line for each of the pictures from 2 on, exactly like this:
<number>: good   or   <number>: bad, <what is wrong, at most twelve words>
bad = no longer the same %s (other body, other number of doors, lights or wheels), something asked for is missing, a part is missing, doubled or bent, something is cut off, or there are several of them. Small differences in light, view and paint are good. Another colour than the one asked for is bad."""


def clean(r, photo, model, stopped, stage, wrong="", n=2):
    """-> clean pictures made from the photo, the good ones first; [] = it didn't work"""
    out = []
    for i in range(n):
        if stopped():
            break
        stage("making a clean picture of it, %d of %d" % (i + 1, n))
        try:
            p = _picture({"prompt": _clean(r, wrong), "image_path": photo}, stopped)
            if p:
                out.append(p)
        except (OSError, ValueError, KeyError, RuntimeError) as e:
            K.log("clean picture: %s" % type(e).__name__)
            break
    if not out or stopped():
        return out
    stage("comparing it with the photo")
    t = _ask(model, SAME % (r["THING"], "Picture 2 was" if len(out) == 1 else "The others were", (r["SUBJECT"] or r["LOOK"]) + (". " + r["PARTS"] if r["PARTS"] else ""), r["KIND"] or "thing"), [_sheet([photo] + out, 560)], 160)
    said = {int(a): (b.lower(), c.strip()) for a, b, c in re.findall(r"(?mi)^\W*(\d+)\W+(good|bad)\b[ ,:;-]*(.*)$", t)}
    r["faults"] = [said[i + 2][1] for i in range(len(out)) if said.get(i + 2, ("good", ""))[0] == "bad"]
    return sorted(out, key=lambda p: said.get(out.index(p) + 2, ("good", ""))[0] == "bad")


METAL = re.compile(r"(?i)\b(die[- ]?cast|hot ?wheels|matchbox|metal|metallic|chrome|steel|iron|gold|golden|silver|brass|bronze|copper|alumini?um|metall|druckguss)\b")


def finishing(r):
    """What the 3D maker has to know: one thing only, so a second one beside it goes; real metal, so its shine stays."""
    return {"alone": r["COUNT"].lower().startswith("one"), "metal": bool(METAL.search(r["words"]))}


def begin(chat, said, model, stopped, row, emit):
    """Before make_3d. -> {"words": the whole wish, "pictures": [what it is built from, best first], "real": name or "", ...}; {"say": ...} = something to tell instead"""
    stage = lambda t: row is not None and row.update(stage=t, eta_s=None)
    whole = wish(chat, said, model)
    if not whole:
        return {"say": "Not made yet: they haven't said what the 3D model should show. Ask one short question: what should it be a model of? Nothing else."}
    w = chat.get("_wish3d") or {}
    stage("reading the wish"); r = dict(read(whole, model), words=whole, wrong=w.get("wrong", ""), pictures=[], photos=[], real="")
    plain = r["SUBJECT"] if len(r["SUBJECT"].split()) > 1 else whole
    r["paint"] = "%s.\nClean studio picture, the whole thing seen from the front corner, slightly from above. Plain light grey background, soft even light, nothing else in the picture, no text." % plain.rstrip(".")
    if not r["THING"] or not showme.sees(model) or stopped():
        K.log("3D wish: %s" % ("no real thing named" if not r["THING"] else "the model can't see pictures"))
        return r
    r["photos"] = photos(chat, r, model, stopped, stage)
    if not r["photos"] or stopped():
        K.log("3D wish: no photo to build from%s" % ("" if may_search(chat) else ", searching isn't allowed or not set up here"))
        return r
    r["real"] = r["THING"]; best = r["photos"][0][0]
    chat.setdefault("_photo_used", {}).setdefault(r["THING"].lower(), []).append(best)
    emit("notice", "I found %d real photo%s of %s and build from %s." % (len(r["photos"]), "" if len(r["photos"]) == 1 else "s", r["THING"], "them" if len(r["photos"]) > 1 else "it")); emit("early", {"path": best})
    r["pictures"] = clean(r, best, model, stopped, stage, r["wrong"]) if can_edit() else []
    if len(r.get("faults") or []) == len(r["pictures"]) and r["pictures"] and not stopped():        # both are wrong: once more, with the fault named
        r["pictures"] = clean(r, best, model, stopped, stage, r["faults"][0], 1) + r["pictures"]
    r["pictures"] = r["pictures"] or [best]
    return r


# ---------------------------------------------------------------- is it the right thing?
TRUE = """The first picture shows real photos of: %s. The second shows a finished 3D model from six sides (the side names can be turned). Asked for was: %s
Does the model show this very %s? Look for: the shape of the body, how many doors, lights and wheels, wheels that match each other and what was asked for, parts that are missing, bent, doubled or floating, a second one beside it.%s
Colour, scale, tiny details, writing and what is under it don't matter. It may look like a toy if that was asked for. The six pictures are small: never count wheel spokes or other fine lines in them. Front wheels that are steered to one side, and a wheel on the far side that only shows below the body, are fine: that is not a loose wheel. A wheel that is torn, melted or has a piece missing is a fault.
One short sentence about what you see. Then the last line, one of these three:
RIGHT
PART: <it is this very %s, but this one part is clearly bent, missing, doubled or not as asked for, at most twelve words>
WRONG: <it is another one, or badly broken: why, at most twelve words>"""


ONLY = "only: "


def true(r, model, pic):
    """-> "" when it is the right thing, else the fault; "only: ..." = the right thing, one part is off. None = nobody could say."""
    t = _ask(model, TRUE % (r["real"], r["SUBJECT"] or r["words"][:400], r["KIND"] or "thing", " People know it by: %s." % r["SIGNS"] if r["SIGNS"] else "", r["KIND"] or "thing"),
             [_sheet([p for p, _ in r["photos"][:6]]), {"type": "image_url", "image_url": {"url": pic}}], 220)
    m = re.findall(r"(?m)\b(RIGHT|WRONG|PART(?=\s*:))\b\W*(.*)", t)
    return None if not m else "" if m[-1][0] == "RIGHT" else ONLY * (m[-1][0] == "PART") + (m[-1][1].strip(" .*`\"'<>") or "it doesn't look like the real one")[:120]


def again(r, fault, model, stopped, row):
    """The picture for the second try, with the fault named. The next best photo when there is one from a good side."""
    stage = lambda t: row is not None and row.update(stage=t, eta_s=None)
    if not can_edit():
        return r["pictures"][1] if len(r["pictures"]) > 1 else None
    fault = fault.removeprefix(ONLY)
    near = [p for p, s in r["photos"][1:] if RANK[s] < 2]
    got = clean(r, near[0] if near else r["photos"][0][0], model, stopped, stage, fault, 1)
    return got[0] if got and not r.get("faults") else r["pictures"][1] if len(r["pictures"]) > 1 else got[0] if got else None


def note(r, fault, tries):
    out = "\nIt was built from real photos of the %s (%d of them), not from imagination." % (r["real"], len(r["photos"])) if r["real"] else ""
    if fault and fault.startswith(ONLY):
        out += "\nIt is the right %s, but one part is still off: %s. Say that in one plain sentence, and that they can write what to change." % (r["KIND"] or "thing", fault[len(ONLY):])
    elif fault:
        out += "\nIMPORTANT: compared with the photos this is still not right: %s. Say that plainly first." % fault
    if tries > 1:
        out += "\nIt took two tries. The person now sees the BETTER one. The WEAKER one is kept in the Gallery under 3D. Say this in half a sentence, and never call the one in the Gallery better."
    return out
