# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# showme.py (0.2.17) - "show me a Nintendo Wii" finds real photos, "paint a Nintendo Wii" paints. The server decides, so every model can do it.
# What leaves this PC: the name of the thing, in words the person wrote, to KryoSuite's own search. Nothing in a private chat before the person says yes.
# A photo from the web is opened and saved again as a new JPEG: nothing of the file that came in is kept, no page and no script is ever loaded.
import filing, base64, http.client, io, os, re, sys, threading, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
import answers, create_api, lookup, places, watched

K = None
MOST, FEW = 6, 3            # photos shown, photos looked at before painting
BIG = 8 * 1024 * 1024       # bytes of one picture
WAIT = 12.0                 # seconds for all pictures together
UA = {"User-Agent": "KryoSuite/1.0", "Accept": "image/jpeg,image/png,image/webp"}


def start(k):
    global K
    K = k


# ---------------------------------------------------------------- what is asked for
_HI = r"^\W*(?:(?:hey|hi|ok|okay|so|and|then|now|please|kryo|can you|could you|will you|would you|can i|could i|may i|i want to|i'd like to|i would like to|let me)\W+)*"
_PIC = r"(?:(?:real|actual|good|nice|some|a few|few|couple|more|\d+) )*(?:pictures?|photos?|photographs?|pics?|images?)"
WITH_PIC = re.compile(_HI + r"(?:show|find|get|see|search|look up|look for|bring|give|pull up)(?: for)?(?: me| us)? (?:a |an |the |some |any )?" + _PIC + r" (?:of|with|from) (?P<x>.+)$", re.I | re.S)
LOOKS = re.compile(_HI + r"(?:(?:show me|tell me|do you know|see) )?(?:what (?:do|does|did) (?P<a>.+?) look like|what (?P<b>.+?) looks? like|how (?:do|does|did) (?P<c>.+?) look)\W*$", re.I | re.S)
BARE = re.compile(_HI + r"(?:show me|show us|see) (?P<x>.+)$", re.I | re.S)
MAKES = re.compile(r"\b(?:make|made|draw|drawn|drawing|paint|painted|painting|create|generate|design|render|sketch|imagine|build|write|edit|change|turn|edited|animate|3d|video|song|code|program|app|page|website)\b", re.I)
AND = re.compile(r"\b(?:and|then) (?:make|draw|paint|edit|change|turn|write|build|create)\b", re.I)
NOT_A_THING = re.compile(r"^\W*(?:how|what|where|when|why|who|which|whether|if|that|this|these|those|it|them|him|her|more|another|one|again|everything|all|something|anything)\b", re.I)
WISH = re.compile(_HI + r"(?:make|draw|paint|create|generate|design|render|sketch|give)\b", re.I)
INSTEAD = re.compile(r"^\W*(?:(?:no|yes|ok|okay|sure|but|please|just|then)\W+)*(?:paint|draw|make) (?:me )?(?:one|it)(?: (?:instead|then|please))*\W*$", re.I)
# The WHOLE message has to be a yes: "ok thanks" and "sure, but paint it" are none, and then nothing leaves this PC.
_Y = r"(?:ja|jo|jawohl|gerne|klar|sí|si|sim|oui|da|tak|evet|да|はい|是|yes|yep|yeah|yup|sure|of course|ok|okay|go ahead|do it|do that|look it up|look them up|search|search for it|find it|find them|you may)"
_P = r"(?:please|bitte|mach das|por favor|s'il te plaît|s'il vous plaît|пожалуйста)"
YES = re.compile(r"^\W*(?:(?:%s\W+)?%s(?:\W+(?:%s|%s))*|(?:yes|ja)\W+(?:thanks|thank you|danke))\W*$" % (_P, _Y, _Y, _P), re.I)


def thing(t):
    """-> (what they want to see, does it say picture or look). ("", False) = something else"""
    t = answers._flat(t)
    if len(t) > 200 or "\n" in t:
        return "", False
    m, sure = WITH_PIC.search(t), True
    if not m:
        m = LOOKS.search(t)
    if not m:
        m, sure = BARE.search(t), False
    if not m:
        return "", False
    x = next(v for v in m.groupdict().values() if v)
    x = re.sub(r"(?:[\s,]+(?:please|thanks|thank you|for me|on the web|online|from the (?:web|internet)))+\W*$", "", x.strip(" .!?,\"'"), flags=re.I)
    x = re.sub(r"^(?:a|an|the|some|any|real|actual)\s+", "", x, flags=re.I).strip(" .!?,\"'")
    if not re.search(r"[^\W\d_]{2}", x) or len(x.split()) > 12 or (AND if sure else MAKES).search(x) or NOT_A_THING.search(x) or answers.FIRST.search(x) or answers._PRIVATE.search(x) or not sure and answers.OWN.search(x):
        return "", False
    return x, sure


ASK = """Someone wrote: "%s"
What is the thing in this message? Answer with one line only: KIND | NAME
KIND is one of these words:
SPECIFIC = it exists, and it is one particular product, building, place, vehicle, artwork, species or known person with its own look (Eiffel Tower, Nintendo Wii, axolotl)
COMMON = it exists, an everyday thing or scene (cat, sunset, wooden table)
INVENTED = it does not exist like that in the real world (a dragon, a cat in a space suit, a city on Mars)
UNSURE = you don't know it
OTHER = not something to look at: an explanation, a file, a setting, a recipe, a list
NAME is what it is usually called, spelled properly, at most six words."""


def kind(model, t, x):
    """-> (kind, name as it is usually written, using only the person's own words). An answer that makes no sense = UNSURE."""
    try:
        a = K.quick(model, ASK % t.replace('"', "'"), 60) or ""
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("show me, kind: %s" % type(e).__name__)
        a = ""
    m = re.search(r"\b(SPECIFIC|COMMON|INVENTED|UNSURE|OTHER)\b[^\w|]*(?:\|\s*(.*))?", a)
    name = re.sub(r"^(?:a|an|the)\s+", "", (m[2] or "").strip(" .*`\"'<>"), flags=re.I) if m else ""
    said = {w.lower() for w in re.findall(r"\w+", x)}
    fits = name and len(name) <= 60 and {w.lower() for w in re.findall(r"\w+", name)} <= said
    return (m[1] if m else ""), (name if fits else x)


# Words only decide in English. A short message in another language, or an odd one about pictures, is sorted by the model.
_ENGLISH = re.compile(r"\b(?:the|of|what|how|show|you|your|my|this|that|please|make|give|and|are|does|can|with|write|draw|paint|why|when|where|who|which|hello|hey|thanks|explain|tell|i)\b", re.I)
_PICS = re.compile(r"\b(?:pictures?|photos?|photographs?|pics?)\b", re.I)
_DENSE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\u0e00-\u0e7f]")         # written without spaces, or nearly


def unsorted(t):
    """Is it worth the short question? Never for a long text, one word, an address or a file."""
    if len(t) > 120 or "\n" in t or answers._PRIVATE.search(t) or not re.search(r"[^\W\d_]{2}", t):
        return False
    if _DENSE.search(t):
        return len(t) >= 4
    if not 2 <= len(t.split()) <= 14:
        return False
    return bool(_PICS.search(t)) and not MAKES.search(t) and not answers.FIRST.search(t) if _ENGLISH.search(t) else True


SORT = """Someone wrote, in any language: "%s"
Answer with one line only: WANT | KIND | NAME
WANT is one of these words:
SHOW = they want to see pictures of something, or ask what it looks like
MAKE = they want a picture drawn, painted or made
OTHER = anything else: a question, talk, a text, their own files, their own things
KIND is one of these words:
SPECIFIC = the thing exists, and it is one particular product, building, place, vehicle, artwork, species or known person
COMMON = it exists, an everyday thing or scene
INVENTED = it does not exist like that in the real world
UNSURE = you don't know it
NAME is the thing itself in the same language and the same words as in the message, without article, at most six words."""


def _own_words(name, t):
    """Is every word of the name one the person wrote? Another ending is fine: "roter Panda" for "einen roten Panda"."""
    if _DENSE.search(name):
        return name.replace(" ", "") in t.replace(" ", "")
    said = [w.lower() for w in re.findall(r"\w+", t)]
    near = lambda a, b: a == b or len(os.path.commonprefix([a, b])) >= max(3, max(len(a), len(b)) - 3)
    got = re.findall(r"\w+", name.lower())
    return bool(got) and all(any(near(w, s) for s in said) for w in got)


def sort(model, t):
    """-> (SHOW, MAKE or OTHER; kind; name). Anything that makes no sense = OTHER: then all goes on as before."""
    try:
        a = K.quick(model, SORT % t.replace('"', "'"), 70) or ""
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("show me, sort: %s" % type(e).__name__)
        a = ""
    m = re.search(r"\b(SHOW|MAKE)\b[^\w|]*\|\W*(SPECIFIC|COMMON|INVENTED|UNSURE)\b[^\w|]*\|\s*(.+)", a)
    name = m[3].strip(" .*`\"'<>") if m else ""
    return (m[1], m[2], name) if m and len(name) <= 60 and len(name.split()) <= 6 and _own_words(name, t) and not answers._PRIVATE.search(name) else ("OTHER", "", "")


def big(t):
    return t[:1].upper() + t[1:]


def title(t):
    """A short clean name for the card: "make me a picture of a red fox in the snow, please" -> "Red fox in the snow"."""
    t = filing._LOOSE.sub("", answers._flat(str(t).split("\n")[0])).strip()
    t = re.sub(_HI, "", t, flags=re.I)
    t = re.sub(r"^(?:make|draw|paint|create|generate|design|render|sketch|give|show)(?: me| us)?\b\s*", "", t, flags=re.I)
    t = re.sub(r"^(?:(?:a|an|the|some)\s+)?(?:[\w-]+\s+){0,2}?(?:picture|photo|image|painting|drawing|pic|sketch)s? (?:of|with|showing)\s+", "", t, flags=re.I)
    t = re.sub(r"^(?:a|an|the|some)\s+", "", t, flags=re.I)
    t = re.sub(r"[\s,]+(?:please|thanks|thank you)\W*$", "", re.split(r"[.!?;:](?:\s|$)", t)[0], flags=re.I).strip(" ,.!?\"'")
    if len(t) > 40:
        t = re.sub(r"(?:[\s,]+(?:a|an|the|of|in|on|at|with|and|or|to|by|from|for|its|his|her))+$", "", t[:41].rsplit(" ", 1)[0], flags=re.I).strip(" ,")
    return big(t) or "Your picture"


# ---------------------------------------------------------------- photos from the web
def _shut(s):
    try:
        s.shutdown(2)
    except (OSError, ValueError):
        pass


class _Peer:
    """The address that really answers must be a public one, not only the one that was looked up before. And it has WAIT seconds for everything: a slow one is cut off."""
    def endheaders(self, *a, **k):
        super().endheaders(*a, **k)
        t = threading.Timer(WAIT, _shut, (self.sock,)); t.daemon = True; t.start()

    def connect(self):
        super().connect()
        if not urllib.request.getproxies() and not lookup.ipaddress.ip_address(self.sock.getpeername()[0].split("%")[0]).is_global:
            self.close()
            raise OSError("not a public address")


class _Http(_Peer, http.client.HTTPConnection):
    pass


class _Https(_Peer, http.client.HTTPSConnection):
    pass


class _H(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_Http, req)


class _S(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_Https, req, context=self._context)


def fetch(url, end):
    """One picture as bytes, or None."""
    if not lookup._public(url):
        return None
    with urllib.request.build_opener(lookup._Stay, _H, _S).open(urllib.request.Request(url, headers=UA), timeout=6) as r:
        if int(r.headers.get("Content-Length") or 0) > BIG:
            return None
        out = b""
        while len(out) <= BIG and time.monotonic() < end:
            b = r.read1(65536)         # what is there now, so the clock is looked at again
            if not b:
                return out
            out += b
    return None


def clean(raw):
    """Really a picture? -> a new RGB picture, at most 1280 across. Anything else, also SVG and web pages = None."""
    from PIL import Image
    try:
        with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as im:
            w, h = im.size
            if min(w, h) < 200 or w * h > 25_000_000 or max(w, h) > 5 * min(w, h):
                return None
            im.draft("RGB", (1600, 1600))
            im = im.convert("RGBA") if im.mode in ("P", "LA", "PA", "RGBA") else im.convert("RGB")
            if im.mode == "RGBA":
                back = Image.new("RGB", im.size, "white"); back.paste(im, mask=im.getchannel("A")); im = back
            im.thumbnail((1280, 1280)); im.info = {}         # no comment and nothing else that was written into it
            return im
    except Exception:
        return None


def _mark(im):
    """The same photo on two pages gives nearly the same mark, also with another border around it."""
    from PIL import Image, ImageChops
    g = im.convert("L")
    box = ImageChops.difference(g, Image.new("L", g.size, g.getpixel((0, 0)))).point(lambda v: 255 if v > 24 else 0).getbbox()
    g = g.crop(box) if box and min(box[2] - box[0], box[3] - box[1]) > 60 else g
    p = list(g.resize((9, 8)).getdata())
    return sum(1 << i for i, v in enumerate(p[r * 9 + c] > p[r * 9 + c + 1] for r in range(8) for c in range(8)) if v)


# painted or sold pictures: only when there is nothing better
_LATER = re.compile(r"(?:^|\.)(?:freepik|shutterstock|alamy|dreamstime|istockphoto|gettyimages|123rf|depositphotos|vecteezy|pngtree|deviantart|artstation|pinterest|redbubble|etsy|craiyon|lexica|civitai|stablediffusionweb|adobe|pngwing|clipart\w*)\.", re.I)
_DRAWN = re.compile(r"\b(?:ai[- ]generated|clip ?art|vector|cartoon|drawing|illustration|coloring|colouring|wallpaper|logo|icon|render|3d model|papercraft|lego|tattoo|sticker|meme|plush\w*|puffer|toys?|figurine|screenshot|homepage|main page|wikipedia (?:article|page)|costume|poster)\b", re.I)


def _order(rows, q):
    """The best first: every word of the name in the title, a page about it, no drawing."""
    want = {answers._stem(w.lower()) for w in re.findall(r"\w+", q) if w.lower() not in answers._SMALL}
    out, seen = [], set()
    for i, x in enumerate(rows):
        src = x.get("img_src") or ""
        src = "https:" + src if src.startswith("//") else src
        if not src.startswith("http") or src in seen or re.search(r"\.(?:svg|gif)(?:$|\?)", src, re.I):
            continue
        seen.add(src)
        t = "%s %s" % (x.get("title") or "", urllib.parse.unquote(x.get("url") or ""))
        have = {answers._stem(w.lower()) for w in re.findall(r"[^\W_]+", t)}
        host = urllib.parse.urlparse(x.get("url") or src).hostname or ""
        hit = len(want & have) / max(1, len(want))
        out.append((-(hit * 3 + ("wikipedia.org" in host) * 0.5 - bool(_LATER.search(host)) * 2 - bool(_DRAWN.search(t) and not _DRAWN.search(q)) * 2) + i * 0.03, hit, src, x, host))
    out.sort(key=lambda r: r[0])
    good = [r for r in out if r[1] >= 0.5]
    return good or out


def online():
    """Is there a network at all? Asked of Windows, nothing is sent."""
    try:
        import ctypes
        return bool(ctypes.windll.wininet.InternetGetConnectedState(ctypes.byref(ctypes.c_ulong()), 0))
    except Exception:
        return True


class Cant(Exception):
    """The reason in plain words."""


PICK = """These %d pictures are numbered. Which ones are photos that clearly show this thing itself: %s?
Leave out drawings, toys and models of it, other things, and pictures where it is hardly visible. The same photo twice: only one of them.
Answer with one line only: the numbers, the best one first, with commas. None of them = 0"""


def _pick(model, name, ims):
    """The places of the pictures that really show it, best first. No usable answer = all, as the search had them."""
    from PIL import Image, ImageDraw
    w = 3 if len(ims) < 10 else 4
    sheet = Image.new("RGB", (w * 340, -(-len(ims) // w) * 300), "white"); pen = ImageDraw.Draw(sheet)
    for i, im in enumerate(ims):
        im = im.copy(); im.thumbnail((330, 260)); x, y = i % w * 340, i // w * 300
        sheet.paste(im, (x + 5, y + 36)); pen.text((x + 8, y + 2), str(i + 1), fill="black", font_size=30)
    b = io.BytesIO(); sheet.save(b, "JPEG", quality=88)
    try:
        a = K.quick(model, [{"type": "text", "text": PICK % (len(ims), name)}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()}}], 60) or ""
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("pick photos: %s" % type(e).__name__)
        a = ""
    line = a.strip().splitlines()[-1] if a.strip() else ""
    got = list(dict.fromkeys(int(x) - 1 for x in re.findall(r"\d+", line) if 0 < int(x) <= len(ims)))
    return got or list(range(len(ims)))


def find(q, most=MOST, stopped=lambda: False, model=None, to=None):
    """-> [{"path", "title", "url", "site"}], at most two from one site. model = one that can see: it leaves out what doesn't show the thing. Cant = why there was no search."""
    if not places.tool("search"):
        raise Cant("Web search isn't on this PC yet. You can add it in Settings, Add features.")
    if not online():
        raise Cant("There is no internet connection right now, so I can't look for real photos.")
    box = {}

    def ask():
        try:
            box["rows"] = lookup.search(q, 60, "images")
        except Exception as e:
            box["bad"] = type(e).__name__
    th = threading.Thread(target=ask, daemon=True); th.start()
    end = time.monotonic() + 75         # the search helper may have to start first
    while th.is_alive() and time.monotonic() < end and not stopped():
        th.join(0.2)
    if stopped():
        raise K.StoppedByUser()
    if "rows" not in box:
        K.log("show me, search: %s" % box.get("bad", "late"))
        raise Cant("The web search isn't answering right now, so I couldn't look for real photos.")
    rows = _order(box["rows"], q)[:18]
    end = time.monotonic() + WAIT

    def one(r):
        for u in (r[2], r[3].get("thumbnail_src")):
            if not str(u or "").startswith("http") or time.monotonic() > end:
                continue
            try:
                im = clean(fetch(u, end) or b"")
            except Exception:
                im = None
            if im:
                return im
        return None
    got, ex = {}, ThreadPoolExecutor(6)
    jobs = {ex.submit(one, r): i for i, r in enumerate(rows)}

    room = most + 3 if model else most

    def best():
        """In the order of the search, no photo twice, at most two of one site (amazon.com and amazon.co.uk are one)."""
        out, marks, hosts = [], [], {}
        for i in sorted(got):
            im, host, m = got[i], re.sub(r"\.(?:com?\.)?\w+$", "", rows[i][4]).split(".")[-1], _mark(got[i])
            if any(bin(m ^ x).count("1") < 12 for x in marks) or hosts.get(host, 0) >= 2:
                continue
            marks.append(m); hosts[host] = hosts.get(host, 0) + 1; out.append((im, rows[i]))
        return out[:room]
    try:
        for f in as_completed(jobs, timeout=WAIT + 2):
            if f.result():
                got[jobs[f]] = f.result()
            if stopped() or len(best()) >= room and all(j.done() for j, i in jobs.items() if i < room):
                break
    except TimeoutError:
        pass
    ex.shutdown(wait=False, cancel_futures=True)
    if stopped():
        raise K.StoppedByUser()
    found = best()
    if model and len(found) > 1:
        found = [found[i] for i in _pick(model, q, [f[0] for f in found])]
    out = []
    for n, (im, r) in enumerate(found[:most], 1):
        if to:                 # only to build from: not one of the person's pictures
            d = os.path.join(filing.MADE, to, time.strftime("%Y-%m-%d")); os.makedirs(d, exist_ok=True); p = os.path.join(d, "%s-%s.jpg" % (filing.thing(q), os.urandom(4).hex()))
        else:
            p = filing.place("Pictures", filing.sight(q), ".jpg")
        im.save(p, "JPEG", quality=90)
        page = str(r[3].get("url") or "")
        out.append({"path": p, "title": answers._flat(str(r[3].get("title") or ""))[:120], "url": page if re.match(r"https?://", page) else "", "site": re.sub(r"^www\.", "", r[4])[:60]})
    return out


# ---------------------------------------------------------------- "show me"
def _say(chat, emit, text, photos=(), offers=()):
    m = {"role": "assistant", "content": text, "complete": True}
    if photos:
        m["photos"] = list(photos)
    if offers:
        m["offers"] = [{"label": a, "say": b} for a, b in offers]
    chat["messages"].append(m)
    getattr(emit, "drop", lambda: None)()
    go = getattr(emit, "go", None)
    go(text) if go else emit("delta", text)
    if photos or offers:
        emit("photos", {"photos": m.get("photos", []), "offers": m.get("offers", [])})
    return True


def _paint(name):
    """The button's words are a whole wish of their own: they go to the painter as they stand."""
    return ("Paint one instead", "Paint a picture of %s" % name) if places.tool("pictures") else None


def _shut_in(chat):
    """Nothing goes out of this chat by itself. With Full control the same rule counts as for the app's own web search; without it a private chat always asks."""
    return bool(chat.get("private")) and (K.offline_only(chat) or not K.nolimits.on(chat))


def _web(chat, m):
    """Would the app's own web search be there now? Not in a chat without web tools, and not when nobody sits there. Full control alone doesn't mean that nobody is there."""
    if (m or {}).get("source") not in (None, "kryosuite") or chat.get("test") or not K.nolimits.on(chat) and answers._alone(chat, m or {}):
        return False
    groups = [g for g in K.groups_of(chat) if g not in ("files", "desk")]
    return "studio" in groups and (not places.tool("search") or bool(answers._tool(K.registry.openai_tools(groups))))       # no search on this PC yet: that is said, with where to add it


def first(chat, emit, key):
    """Before the model is asked. True = the answer is given."""
    m, t = answers.asked(chat)
    old = chat.pop("_showme", None)
    if not t or not K.settings().get("show_real", True) or not _web(chat, m):
        return False
    stopped = lambda: key in K.state["stops"]
    if old and INSTEAD.search(t):
        chat["_showme"] = {"name": old["name"], "paint": True}        # paint() puts the name in
        return False
    if old and old.get("ask") and YES.search(t):
        return _show(chat, emit, old["name"], old["kind"], stopped)
    x, sure = thing(t)
    if not x:
        if not unsorted(t) or MAKES.search(t):
            return False
        want, k, name = sort(K.answer_model(chat), t)
        if want != "SHOW":
            return False
        x, sure = name, True
    else:
        k, name = kind(K.answer_model(chat), t, x)
    if stopped():
        return False
    if k in ("INVENTED", "OTHER") or not k and not sure or k == "UNSURE" and not sure and len(x.split()) > 6:
        return False
    if _shut_in(chat) and K.nolimits.on(chat):         # Full control asks nothing: it does what the web search does in a private chat
        chat["_showme"] = {"name": name}
        return _say(chat, emit, "This chat is private, so I didn't look on the web for **%s**. For real photos, untick Private in this chat and ask again." % name, (), [o for o in [_paint(name)] if o])
    if _shut_in(chat):
        offers = [("Yes, look it up", "Yes, look it up"), _paint(name)]
        chat["_showme"] = {"name": name, "kind": k, "ask": True}
        return _say(chat, emit, "This chat is private, so I ask first: may I look on the web for real photos of **%s**? Only these words go out." % name, (), [o for o in offers if o])
    return _show(chat, emit, name, k, stopped)


def _show(chat, emit, name, k, stopped):
    cid = "photos_%d" % (time.time() * 1000)
    emit("tool_start", {"id": cid, "tool": "find_photos", "args": {"search": name}})
    why, got = "", []
    try:
        got = find(name, stopped=stopped, model=next((m for m in [K.answer_model(chat)] if sees(m)), None))
    except Cant as e:
        why = str(e)
    except K.StoppedByUser:
        emit("tool_end", {"id": cid, "tool": "find_photos", "text": "Not done: the user pressed Stop.", "images": [], "paths": []})
        return True
    emit("tool_end", {"id": cid, "tool": "find_photos", "text": "%d found" % len(got) if got else why or "none found", "images": [], "paths": []})
    paint = _paint(name)
    chat["_showme"] = {"name": name}
    if not got:
        return _say(chat, emit, why or "I looked for real photos of **%s**, but found none that I could open." % name, (), [paint] if paint else ())
    n = "Here is a real photo" if len(got) == 1 else "Here are %d real photos" % len(got)
    return _say(chat, emit, "**%s**\n\n%s from the web. The page each one comes from is written below it." % (big(name), n), got, [paint] if paint and k in ("", "UNSURE") else ())


# ---------------------------------------------------------------- "paint": a look before, a look after
def sees(model):
    try:
        return any(m["id"] == model and m.get("vision") for m in K.models())
    except Exception:
        return False


def _part(path, most=896):
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert("RGB"); im.thumbnail((most, most)); b = io.BytesIO(); im.save(b, "JPEG", quality=90)
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()}}


BEFORE = """These are real photos of: %s
Describe how it looks, for a painter who has never seen it: its shape, proportions, colours, material and the parts that make it recognisable. Only what all photos have in common and what you can see. No background, no people, no guesses. At most 45 words, one paragraph, no introduction."""
AFTER = """Someone asked for this picture: "%s"
The %spicture was just painted.%s Look at it closely before you answer. Is it what was asked for?
Only clear mistakes count that anybody would notice: another thing than asked for, a main part missing, doubled or in the wrong place, a named colour or number that is wrong. Style and taste are never mistakes.
Answer with one line only: RIGHT   or   WRONG: <what is wrong, at most twelve words>"""


def look(model, words, path, photos, name):
    """-> "" right, "what is wrong", None = no usable answer: then nothing is claimed"""
    try:
        parts = [{"type": "text", "text": AFTER % (words[:600].replace('"', "'"), "first " if photos else "", " The others are real photos of %s, to compare with." % name if photos else "")}, _part(path)] + [_part(p["path"], 512) for p in photos[:2]]
        a = K.quick(model, parts, 200) or ""
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("look at the picture: %s" % type(e).__name__)
        return None
    m = re.findall(r"\b(RIGHT|WRONG)\b\W*(.*)", a)
    if not m:
        return None
    return "" if m[-1][0] == "RIGHT" else (re.sub(r"\s+", " ", m[-1][1]).strip(" .*`\"'<>")[:120] or "it isn't what you asked for")


def _only(t, wanted):
    """Is the picture all that was asked for? Then the app can say the last sentence itself."""
    return wanted == 1 and len(t.split()) <= 25 and bool(WISH.search(t)) and not re.search(r"\b(?:and|then|also) (?:then )?(?:write|tell|explain|give|make|say|describe|send|put|save|use|add)\b|\?", t, re.I)


def paint(chat, name, args, make, model, emit, key, wanted=1, row=None):
    """Around make_image: make(args) -> (text, images, paths). Every other tool goes straight through."""
    short = name.split("__")[-1]
    if short in watched.TOOLS and K.settings().get("look_after") and sees(model):          # 0.2.24 (D16)
        return watched.after(sys.modules[__name__], K, chat, short, args, make, model, emit, lambda: key in K.state["stops"], lambda t: row is not None and row.update(stage=t))
    if short != "make_image":
        return make(args)
    said, old = K.last_user_text(chat), chat.get("_showme") or {}
    if old.get("paint"):                    # "paint one instead": the painter has to be told what
        said = "Paint a picture of %s" % old["name"]
        args = dict(args, prompt=said, original_text=said)
    chat.pop("_showme", None)
    s, eyes, stopped = K.settings(), sees(model), lambda: key in K.state["stops"]
    care = s.get("look_first", True)
    words, photos, real, call = str(args.get("prompt") or said), [], "", title(said if WISH.search(said) else args.get("prompt") or said)
    out = bool(places.tool("search")) and not _shut_in(chat) and _web(chat, answers.asked(chat)[0])        # may the name go to the search?
    stage = lambda t: row is not None and row.update(stage=t)
    other = not _ENGLISH.search(said) and not WISH.search(said) and unsorted(answers._flat(said))       # another language: the model says what it is, and has the last word in that language
    if care and eyes and (other or _only(said, 1) and out):
        k, real_name = sort(model, said)[1:] if other else kind(model, said, said)
        if other and real_name:
            call = big(real_name)
        if k == "SPECIFIC" and out and len(real_name.split()) <= 6 and not answers.FIRST.search(real_name) and not answers._PRIVATE.search(real_name) and real_name != said:
            call = big(real_name)
            stage("looking at real photos first")
            try:
                photos = find(real_name, FEW, stopped, model)
                if photos:
                    real = re.sub(r"\s+", " ", K.quick(model, [{"type": "text", "text": BEFORE % real_name}] + [_part(p["path"], 640) for p in photos], 220) or "").strip()
            except K.StoppedByUser:
                return "Not done: the user pressed Stop.", [], []
            except Exception as e:          # no photos is no reason not to paint
                K.log("look at real photos: %s" % type(e).__name__)
            if photos and real:
                emit("notice", "I looked at %d real photo%s of %s before painting." % (len(photos), "" if len(photos) == 1 else "s", call))
                args = dict(args, prompt=words + "\n\nHow the real one looks: " + real[:500])
    text, imgs, paths = make(args)
    pic = lambda ps: next((p for p in ps if p.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) and os.path.isfile(p)), "")
    if str(text).startswith(("Error", "Not done")) or not pic(paths):
        return text, imgs, paths
    chat.setdefault("_titles", {})[pic(paths).lower()] = call
    alone = _only(said, wanted)
    if not eyes:
        if alone:
            chat["_end"] = {"text": "Your picture is ready: **%s**. The model in use can't look at pictures, so I haven't checked it." % call}
        return text + "\n[KryoSuite: you can't see this picture. Say only that it is ready. Don't describe it and don't say that it is right.]", imgs, paths
    if not care:
        return text + "\n[KryoSuite: this picture is painted, it is not a photo and not the real thing.]", imgs, paths
    bad = again = None
    try:
        stage("looking at it")
        bad = look(model, words, pic(paths), photos, call)
        if bad and not stopped():
            emit("notice", "The first try wasn't right (%s). I'm painting it once more." % bad)
            t2, i2, p2 = make(args)
            if pic(p2) and not str(t2).startswith(("Error", "Not done")):
                stage("looking at it")
                chat["_titles"][pic(p2).lower()] = call
                text, imgs, paths, again = t2, i2, p2, True
                bad = look(model, words, pic(p2), photos, call)
    except K.StoppedByUser:
        return text, imgs, paths
    if bad:
        if alone:
            chat["_end"] = {"text": "I painted **%s**, but it isn't quite right yet: %s.%s Tell me what to change, or ask me to show you real photos." % (call, bad.rstrip("."), " I tried twice." if again else "")}
        return text + "\n[KryoSuite looked at this picture and it is NOT right: %s. Say so honestly, and don't call it finished or correct.]" % bad, imgs, paths
    if bad is None:
        return text + "\n[KryoSuite couldn't check this picture. Say that it is ready, and claim nothing about how true it is.]", imgs, paths
    if photos and alone:
        chat["_end"] = {"text": "**%s** is painted. I compared it with %d real photo%s and see no clear mistakes. Small details can still differ from the real one." % (call, len(photos), "" if len(photos) == 1 else "s")}
    return text + "\n[KryoSuite looked at this picture: it shows what was asked for. It is painted: never call it a photo or the real thing.]", imgs, paths


def title_of(chat, paths):
    t = chat.get("_titles") or {}
    return next((t[str(p).lower()] for p in paths if str(p).lower() in t), "")
