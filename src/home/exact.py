# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# exact.py - exact parts, written by the chat model that is already loaded: it gets the manual of the modelling language, the program runs
# locked in (stack\part3d, unchanged), and then the model SEES its own result from six sides and corrects it. The small part maker (Dust) stays as the way out.
# Child use: python exact.py <program.txt> <out folder>   -> part.glb, part.stl, part.py and result.json
import json, os, re, shutil, struct, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # the separate building process starts without this folder
import exact_recipes, places

def _p3():       # asked each time: it may be added or taken away while KryoSuite runs
    return places.at("stack", "part3d")


def _py3():
    return os.path.join(_p3(), "venv", "Scripts", "python.exe") if places.mine else ((places.get("features") or {}).get("exact-parts") or {}).get("python") or ""


HERE = os.path.dirname(os.path.abspath(__file__))
TRIES = 6
LIMIT = 150     # seconds for building and measuring one version
HOW = ("flange", "channel", "clearance", "prevent", "captur", "rail", "tolerance", " mm")      # how it is built is measured, never judged by eye
DEEP = 1       # after a wrong version the model gets time to think: without it, it wrote the same mistake again

SYSTEM = """You are an experienced mechanical designer. You write ONE Python program with the library sand3d that builds exact parts. All numbers are millimetres, Z is up.
Rules: `import sand3d as s3d` (only that; math is allowed). The first function in the file needs no arguments and RETURNS s3d.assembly('name', part1, part2, ...). Nothing at module level except imports and functions. No files, no print.
Work with real solids and real cuts: a slot is s3d.cut(block, tool) where the tool sticks out at least 1 mm past every face it has to open. Pieces that move or fit get 0.25 mm clearance on each side. Build a mating piece from the SAME numbers.
Something slides in only when its slot is open at the end it enters from. Something drops in only when the opening is free from above.
Model ONLY what gets made. Never model the device, tool, hand or object it is for. Draw every piece WHERE IT SITS WHEN EVERYTHING IS TOGETHER, so mating pieces share the same coordinates. They are laid flat for printing by themselves afterwards. The lowest piece stands on Z=0. Pieces never overlap: leave the clearance, also where one only rests on another (0.05 to 0.1 mm), or they melt into one solid. A thing that is one piece must be one solid: s3d.join it, with 0.5 mm overlap.
Primitives sit on Z=0 and are centred in X and Y. s3d.at sets the position (absolute). s3d.extrude(name, profile, h) goes up Z. To run a profile sideways use exactly one of these two (they are tested, never turn it another way):
along Y, centred: s3d.at(s3d.extrude(n, s3d.poly([(x, z), ...]), h=L), rx=90, y=L/2)          the first number of a point is X, the second is Z
along X, centred: s3d.at(s3d.extrude(n, s3d.poly([(y, z), ...]), h=L), rx=90, rz=90, x=-L/2)   the first number of a point is Y, the second is Z
So draw every joint as a cross-section in real X/Z numbers, with the slot profile = the key profile grown by the clearance, and run both along the way in.
Walls at least 2.4 mm. Prefer simple, strong shapes that print without supports. Unknown sizes: choose them generously and write them as arguments of the first function.

THE FIT IS MEASURED. For every pair of pieces that goes together, and for the user's own object (tool, phone, door, battery), write one comment line at the top of the program, exactly in this form:
# FIT: {"move": "drawer", "into": "case", "enters": [0, 1, 0], "travel": 60, "held": [[0, 0, 1], [1, 0, 0]]}
move: name of the piece that goes in, or the user's object where it sits when it is in: {"cylinder": [diameter, length], "at": [x, y, z, rx, ry, rz]} or {"box": [w, d, h], "at": [...]}. A stand-in is centred in X and Y and starts at Z=0, then it is turned (degrees), then shifted. It has the object's REAL size; the opening is bigger by the clearance.
into: name of the piece that stays. enters: the direction it moves in while going in. travel: how far, long enough that it starts completely outside. held: every direction in which it must stay put when it is in (what makes it a joint or a holder; for a holder always include [0, 0, -1]). Whatever is held needs walls, a cup, a lip or a groove on two opposite sides that reach at least 9 mm past where it rests, and its middle must be above the place it rests on. Claim only what is needed: something heavy that LIES in a cradle may slide along its own length, something that STANDS in a cup is held on all four sides. For a tool that stands or lies, prefer the simplest: standing upright in a cup.
Pieces are joined once each: for two equal supports make two solids with their own names.
If a piece has to be turned to print flat: # LAY: {"drawer": [180, 0, 0]}
The check moves the real solids: nothing may overlap in place or on the way in, and every held direction must be blocked within 4 mm. A sliding joint that locks has walls that lean inward (undercut), so it can't be lifted out. A piece's name is the first text given to the solid that s3d.cut or s3d.join started from. Every solid and every tool gets its own name, never the same one twice.
A thing that is one piece and holds nothing needs: # FIT: none, because ...
Start the program with the FIT lines and 5 to 10 short comment lines: which pieces, their sizes, where each cut goes and opens, how the user uses it. Then the code. Answer with the program only.

THE LIBRARY:
%s

EXAMPLE (a hook plate with two countersunk screw holes):
```python
# FIT: none, because it is only screwed to a wall
# One plate 30 x 70 x 5 with two screw holes, one arm standing up from it with a lip at the end.
import sand3d as s3d

def hook_plate(w=30, h=70, t=5, reach=25):
    plate = s3d.box('plate', w, h, t)
    for y in (-22, 22):
        shaft = s3d.at(s3d.cylinder('shaft', 4.5, t + 2), y=y, z=-1)
        head = s3d.at(s3d.cone('head', 4.5, 2.6, 9), y=y, z=t - 2.5)
        plate = s3d.cut(plate, shaft, head)
    arm = s3d.at(s3d.box('arm', 12, t, reach + 1), y=-8, z=t - 1)
    lip = s3d.at(s3d.box('lip', 12, 14, t), y=-3.5, z=t + reach - t)
    hook = s3d.join(plate, arm, lip)
    s3d.material(hook, 'plastic', color='#4477aa')
    return s3d.assembly('hook_plate', hook)
```"""
WANT = """Someone asked for this 3D-printed or wooden part:
%s

Write down what has to be true for it to work, before anyone designs it. Answer with one line of JSON only:
{"pieces": <how many separate solid pieces get made>, "fits": [{"what": "<short: what goes into or onto what>", "kind": "<locked, holder, lid or other>", "object": <null, or the user's own thing with its real size in mm: {"cylinder": [diameter, length]} or {"box": [width, depth, height]}, cylinder for everything round or roundish>}], "inside": <null, or for a box with a lid the user's own things that are kept in it: {"count": <how many>, "object": <the size of ONE of them, written as above>}>, "must": ["<short: something one can SEE on the finished piece or pieces>", ...]}
must: 2 to 5 things without which it would not be that thing, or could not do its job: the shape that makes it what it is, and every feature the request names. Things one can see from outside, no sizes, no materials, and nothing about HOW it is held or built (that is measured separately), only what the thing is. Decide nothing the request leaves open (whether a tool stands or lies, round or square). For a drawer: "the drawer is an open tray with a hollow inside and four walls", "the case is a hollow box that is open at the front". For a teapot: "a spout", "a handle", "a hollow inside". For a dovetail joint: "a tail that is wider at its end", "a matching slot".
fits: one entry for every pair of made pieces that goes together, and one for the user's own thing that it holds or hangs on. locked = a joint that slides in and can then only come out the way it went in (dovetail, T-slot, drawer rail). holder = it carries the user's thing. lid = a cover. other = anything else that fits.
Keep it to what the request itself says: the FEWEST pieces that do the job (one piece if one can do it), and no fits, rails, inserts or objects nobody asked for. A drawer and its case are 2 pieces with 1 locked fit; a box with a lid is 2 pieces with 1 lid fit (a lid that slides in is locked) and what is kept inside goes into inside, not into fits; a stand, hook, clip or holder is 1 piece with 1 holder fit for the user's thing. Several equal things (4 pens) are ONE fit with the size of one of them.
object is null when both pieces get made. For a tool or bottle use the widest diameter of the part that sits in it. Use the sizes in the request; if there are none, use the usual real size.
Every number must be filled in, never null: if nobody said it, use the usual real size (a phone 78 x 9 x 160, a mug 80 x 95, a room door 36 thick, take 200 mm of its width and height).
Something that only leans on it, pushes against it or stands next to it is NOT a fit (books beside a bookend, a door against a doorstop, a wall behind a shelf).
Things that are just dropped loosely into an open cup, pot, bowl, bin, dish or tray (a pen cup, a key tray, a fruit bowl) are NOT a fit either; the size of the cup or tray itself is what counts.
A thing that fits nothing has "fits": []."""
PROVEN = """

A DESIGN THAT WAS BUILT AND MEASURED OK (%s). It shows how to make things fit, nothing more. If it is the same kind of thing, keep its construction and change sizes, details and names. If something else is asked for, design THAT thing and use only the way of fitting:
```python
%s```"""
BEFORE = """

THE FINISHED PART THIS IS ABOUT (it was built and measured, %s mm). The last line of the request is the new wish. Change only what that wish says and keep everything else exactly as it is, sizes included ("a bit" means about a fifth). If the wish is really about another thing, forget this part:
```python
%s```"""
SEEN = """The picture shows one or more 3D-printed or wooden pieces from six sides. Pieces that belong together are shown pulled a little apart. Describe only what is really there: how many pieces, the shape of each, where it is hollow or solid, open or closed, every hole, slot, wall, lip, hook or rim, and where. At most 120 words."""
JUDGE = """Someone asked for: %s

Someone who did not know that described what was made:
%s

For each point, compare with the picture and that description. Write one line per point: the number, then YES, or NO and in a few words what is there instead. Judge only the point itself. Its form is free: YES when it is there in any form that does the job (a plain cup is a cradle, a plain foot is a base). NO when it is not there at all: a flat board is not a tray, a solid block is not hollow.
%s"""
MISSING = """It goes together as measured, but someone who looked at it from six sides says it is not yet what was asked for:
%s

Write the whole corrected program. Keep the fit that works."""
BROKEN = "This program did not work:\n%s\n\nWrite the whole corrected program."


def print_note(p):
    """What someone who prints it must know, in one or two sentences."""
    p = p or {}; big, s = p.get("too_big") or [], ""
    if big:
        s += " IMPORTANT, say this plainly: %s bigger than a normal 3D printer can make in one piece (220 x 220 x 270 mm)." % ("it is" if len(big) == 1 and len(p.get("files") or []) < 2 else "some pieces are")
    if p.get("note"):
        s += " Tell them: " + str(p["note"])[:300]
    if p.get("supports"):
        s += " Tell them to switch on supports in the printing program: a part of it hangs in the air while it prints."
    if p.get("files"):
        s += " The pieces do not fit on one printer plate together, so there is also a file for each piece."
    return s


class NoAnswer(Exception):
    pass


def _manual():
    with open(os.path.join(HERE, "exact_manual.txt"), encoding="utf-8") as f:
        return f.read()


def beside(what):
    """Books against a bookend, a door against a stop: they only touch, there is nothing to fit."""
    return bool(re.search(r"\b(against|beside|next to|alongside)\b", what, re.I)) and not re.search(r"\b(in|into|inside|on|onto|over|around|through|slots?|cradles?|holds?|held|grips?|clips?|hangs?)\b", what, re.I)


_THINGS = r"(?:pens?|pencils?|markers?|crayons?|brush(?:es)?|toothbrush(?:es)?|utensils?|spoons?|cutlery|tools?|keys?|coins?|change|fruits?|candy|candies|sweets?|snacks?|screws?|nails?|odds and ends|stuff|things)"
_OPEN = r"(?:cup|pot|mug|jar|bin|tub|can|tray|bowl|dish|basket|bucket)"


def loose(words):
    """A pen cup, a tray for keys: things are dropped in, nothing has to fit. Not when the request says how many or how thick (a holder for 4 pens of 11 mm)."""
    return bool(re.search(r"\b%s[ -]%s\b|\b%s (?:for|with) (?:my |the |some |all |our |a few )*%s\b" % (_THINGS, _OPEN, _OPEN, _THINGS), words, re.I)) and not re.search(r"\b(?:\d+|two|three|four|five|six|eight|ten) (?:\w+ ){0,2}%s\b|\bthick\b|\bdiameter\b|\blid\b|\bclips?\b|\bhangs?\b" % _THINGS, words, re.I)


def sized(words):
    """The user gave the size inside: that is the room it needs. (for "a pencil box 200 x 60 x 25 mm inside" the plan made up five pencils of its own on top, and no ready design had both.)"""
    size = r"\d+(?:\.\d+)?\s*(?:mm|cm|inch(?:es)?|in\b|\"|x|by)"; ins = r"\b(?:inside|interior|internal(?:ly)?|inner)\b(?! (?:a|an|the|my|our)\b)"
    return bool(re.search(size + r"[^.;]{0,25}" + ins + "|" + ins + r"[^.;\d]{0,25}" + size, words, re.I)) and not re.search(r"\b(?:for|holds?|fits?|of) (?:my |the |up to )*(?:\d+|two|three|four|five|six|eight|ten) (?!mm|cm|x\b|by\b|inch)[a-z]|\b(?:for|keeps?|holds?|stores?) (?:my |the |a |an |this |some )+[^.;,]{0,40}\d[^.;,]{0,25}\binside\b", words, re.I)


def want(words, ask):
    """The requirement, from the user's words alone. None = could not be written down (then the FIT lines of the program are measured as they are)."""
    for _ in range(3):
        m = re.search(r"\{.*\}", ask([{"role": "user", "content": WANT % words}], False) or "", re.S)
        try:
            d = json.loads(m.group(0)); d["pieces"] = max(1, min(20, int(d["pieces"]))); assert isinstance(d["fits"], list)
            d["must"] = [str(x)[:200] for x in d.get("must") or []]; own = words.lower()
            d["must"] = [x for x in d["must"] if not any(w in x.lower() and w not in own for w in HOW)][:5]
            if d["pieces"] == 1:
                d["fits"] = [f for f in d["fits"] if f.get("object")]        # one piece can't fit to itself
            d["fits"] = [f for f in d["fits"] if not (f.get("object") and (beside(str(f.get("what"))) or d["pieces"] == 1 and loose(words)))]
            if sized(words):
                d.pop("inside", None)
                d["fits"] = [f for f in d["fits"] if not (f.get("object") and f.get("kind") == "inside")]
            for f in d["fits"]:
                o = f.get("object"); v = o and (o.get("cylinder") or o.get("box"))
                if v and o.get("cylinder") and v[0] and None in v:        # "a 25 mm pipe" has no length: [25, null] made the whole answer useless, three times in a row
                    v[:] = [x or max(200, 4 * float(v[0])) for x in v]
                assert o is None or len(v) == (2 if o.get("cylinder") else 3) and all(float(x) > 0 for x in v)
                if f.get("kind") == "lid" and re.search(r"slid", str(f.get("what")) + (words if re.search(r"\blid\b[^.;]{0,30}\bslid|\bslid\w*[ -](?:\w+ )?lid\b", words, re.I) else ""), re.I):
                    f["kind"] = "locked"        # it can only leave the way it came
            return room(d)
        except (AttributeError, ValueError, KeyError, TypeError, AssertionError):
            continue
    return None


def room(d):
    """Things kept in a box with a lid: the room they need together, lying side by side, becomes one block that must really fit in."""
    own = [f for f in d["fits"] if f.get("object")]; lids = [f for f in d["fits"] if not f.get("object")]
    x = d.pop("inside", None)
    if d["pieces"] != 2 or len(lids) != 1 or lids[0].get("kind") not in ("lid", "locked") or "drawer" in str(lids[0].get("what")).lower():
        return d
    if own and not (isinstance(x, dict) and x.get("object")):
        x = {"count": 1, "object": own[0]["object"]}
    d["fits"] = lids
    try:
        n = max(1, min(500, int(x["count"]))); o = x["object"]
        w, l, h = (float(o["cylinder"][0]), float(o["cylinder"][1]), float(o["cylinder"][0])) if o.get("cylinder") else map(float, o["box"])
        assert min(w, l, h) > 0
    except (TypeError, KeyError, ValueError, AssertionError, AttributeError):
        return d
    best = None
    for layers in range(1, 13):
        for rows in range(1, 13):           # the most compact way to put them
            cols = -(-n // (layers * rows)); b = (max(24.5, cols * w), max(38.5, rows * l), max(8, layers * h))
            if (layers == 1 or h * layers <= max(b[:2])) and layers * rows <= n and (best is None or b[0] * b[1] + (b[0] + b[1]) * b[2] < best[0]):
                best = (b[0] * b[1] + (b[0] + b[1]) * b[2], b)
    if best:
        d["fits"] = lids + [{"what": "room for %d of them, lying next to each other" % n, "kind": "inside", "object": {"box": [round(v, 1) for v in best[1]]}}]
    return d


_SIZE = r"\b(?:thickness|width|height|length|depth|diameter|sizes?|dimensions?|overall|total|outer|inner|reduced|increased|exactly|about|around|to|of|for|each|every|both|two|one|pieces?|boards?|blocks?|parts?|mm|cm|inch(?:es)?|thick|wide|long|high|tall|deep|the|an?|is|are|be|x|by|and|in|at|with|smaller|larger|bigger|thinner|thicker|longer|shorter)\b"


def only_size(more):
    """Is this extra wish nothing but a measurement? Then a design that is measured and fits is never thrown away for it."""
    return bool(re.search(r"\d", more)) and not re.sub(_SIZE + r"|[\W\d_]+", " ", more, flags=re.I).strip()


MEASURED = r"\b(?:slid(?:es?|ing)|lift(?:s|ed)?|pull(?:s|ed)?|fall(?:s|ing)?|falls? out|come(?:s)? (?:out|off|apart)|held|holds? (?:it|them)|locks?|locked|stay(?:s)? (?:in|on|put)|fits?|snug|tight(?:ly)?|loose|clearance|removable)\b"


def by_measure(point, need):
    """Does this point say how it fits, moves or how big it is? That was measured with the real solids; a picture can't show it, and guessing from one sent proven parts back."""
    if re.search(r"\d\s*(?:mm|cm|inch|in\b)|\d\s*[x\u00d7]\s*\d", point, re.I):
        return True
    return bool((need or {}).get("fits")) and bool(re.search(MEASURED, point, re.I))


def openings(stl, pieces):
    """How many openings go right through the solid (counted from its surface), or None when that can't be told."""
    try:
        with open(stl, "rb") as f:
            b = f.read()
        n = struct.unpack_from("<I", b, 80)[0]
        if len(b) != 84 + 50 * n or not 0 < n < 200000:
            return None
        ids, edges = {}, {}
        for i in range(n):
            t = [ids.setdefault(tuple(round(v, 4) for v in struct.unpack_from("<3f", b, 84 + 50 * i + 12 + 12 * k)), len(ids)) for k in range(3)]
            for k in range(3):
                e = (min(t[k], t[k - 1]), max(t[k], t[k - 1]))
                edges[e] = edges.get(e, 0) + 1
        g = 2 * pieces - (len(ids) - len(edges) + n)
        return g // 2 if g >= 0 and g % 2 == 0 and all(v == 2 for v in edges.values()) else None
    except (OSError, struct.error):
        return None


def hollow(stl):
    """(how deep, how thick the floor is) of the deepest space that is open from above and has walls all round, or None. A picture from outside can't show it: a good cup was once called "solid in the lower half"."""
    try:
        import numpy as np
        with open(stl, "rb") as f:
            b = f.read()
        n = struct.unpack_from("<I", b, 80)[0]
        if len(b) != 84 + 50 * n or not 0 < n < 200000:
            return None
        v = np.frombuffer(b, np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]), n, 84)["v"].reshape(-1, 3, 3).astype(float)
    except (ImportError, OSError, struct.error, ValueError):
        return None

    def hits(p, ax):
        """Where the line through p along axis ax meets the solid."""
        i, j = [k for k in range(3) if k != ax]
        a, e, g = v[:, 0], v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]
        det = e[:, i] * g[:, j] - e[:, j] * g[:, i]
        ok = abs(det) > 1e-9
        a, e, g, det = a[ok], e[ok], g[ok], det[ok]
        x, y = p[i] - a[:, i], p[j] - a[:, j]
        s, t = (x * g[:, j] - y * g[:, i]) / det, (y * e[:, i] - x * e[:, j]) / det
        ok = (s >= 0) & (t >= 0) & (s + t <= 1)
        return np.sort((a[:, ax] + s * e[:, ax] + t * g[:, ax])[ok])
    lo, hi = v.min((0, 1)), v.max((0, 1))
    best = None
    for fx in np.linspace(0.08, 0.92, 13) + 0.0013:
        for fy in np.linspace(0.08, 0.92, 13) + 0.0017:
            p = lo + (hi - lo) * [fx, fy, 0]
            z = hits(p, 2)
            if not len(z) or hi[2] - z[-1] < max(4, 0.15 * (hi[2] - lo[2])):
                continue
            mid = [p[0], p[1], z[-1] + 0.5 * (hi[2] - z[-1])]
            if all((h < mid[k]).any() and (h > mid[k]).any() for k in (0, 1) for h in [hits(mid, k)]) and (best is None or hi[2] - z[-1] > best[0]):
                under = z[z < z[-1] - 0.05]
                best = (round(float(hi[2] - z[-1]), 1), round(float(z[-1] - (under[-1] if len(under) else lo[2])), 1))
    return best


def facts(r, d):
    h = hollow(os.path.join(d, "part.stl")) if r["pieces"] == 1 else None; s = (r.get("fit") or {}).get("snap")
    return _facts(r, d) + (", " + s if s else "") + (", hollow and open from above: the space inside is %g mm deep and its floor is %g mm thick" % h if h else "")


def _facts(r, d):
    n = openings(os.path.join(d, "part.stl"), r["pieces"])
    return "%s, %s mm%s" % ("one single solid piece" if r["pieces"] == 1 else "%d separate solid pieces" % r["pieces"], " x ".join("%g" % v for v in r["size_mm"]),
                            "" if n is None else ", no opening goes right through it" if n == 0 else ", %d opening%s right through it" % (n, " goes" if n == 1 else "s go"))


def judge(words, must, pic, ask, known=""):
    """Someone who never saw the design looks at the result: first only what is there, then point by point. -> (what is missing, as text, "" = all there; what was seen; False = some points got no answer)"""
    img = {"type": "image_url", "image_url": {"url": pic}}
    desc = ask([{"role": "user", "content": [{"type": "text", "text": SEEN + ("\nMeasured, so certainly true: " + known + "." if known else "")}, img]}], False)
    ans = ask([{"role": "user", "content": [{"type": "text", "text": JUDGE % (words, (desc or "") + ("\n(Measured, so certainly true, whatever the description says: " + known + ".)" if known else ""), "\n".join("%d. %s" % (i + 1, x) for i, x in enumerate(must)))}, img]}], False) or ""
    bad, open_ = [], 0
    for i, x in enumerate(must):
        m = re.search(r"(?mi)^\D{0,12}%d\b.*?\b(YES|NO)\b(.*)$" % (i + 1), ans)
        if not m:
            open_ += 1
        elif m.group(1).upper() == "NO":
            bad.append("- missing or wrong: %s. Seen instead: %s" % (x, m.group(2).strip(" .:,-*") or "nothing like it"))
    return "\n".join(bad), desc or "", not open_


def only_program(text):
    """Just the program, whatever marks or sentences are around it."""
    m = re.search(r"```(?:python|py)?[ \t]*\n(.*?)(?:```|\Z)", text, re.S)
    t = (m.group(1) if m else text).replace("```", "").strip() + "\n"
    for name, line in (("math", "import math"), ("s3d", "import sand3d as s3d")):      # used but never brought in: a slip that needs no second try
        if re.search(r"(?m)^[^#\n]*\b%s\." % name, t) and not re.search(r"(?m)^\s*(?:import|from)\b.*\b%s\b" % name, t):
            at = re.match(r"(?:[ \t]*(?:#.*)?\n)*", t).end(); t = t[:at] + line + "\n" + t[at:]
    return t


def slip(why):
    """A typing mistake the program itself points at. The first one is put right without a long think."""
    return bool(re.match(r"\s*(?:Program refused before execution:\s*)?(?:syntax error|NameError|AttributeError|TypeError|IndentationError|KeyError|IndexError|ValueError: [^\n]{1,80} has no (?:edge|face)s? named)", str(why or "")))


def run(program, out, need=None, stopped=lambda: False):
    r = _run(program, out, need, stopped)
    if "not a closed solid" in str(r.get("why")) and not stopped():        # two edges met to the last digit (pens of 15.7 mm, 15 mm deep). The same part with 0.003 mm more room
        other = re.sub(r"(?m)^(def .*\bc=)(\d*\.\d+)(?=[,)])", lambda m: m.group(1) + "%g" % (float(m.group(2)) + 0.003), program, count=1)
        r2 = _run(other, out, need, stopped) if other != program else {}
        r = r2 if r2.get("ok") else r
    return _run(program, out, need, stopped) if "DLL load failed" in str(r.get("why")) else r        # Windows sometimes refuses to load a library for a moment: nothing to do with the design


def _run(program, out, need, stopped):
    """The program in its own locked-in process, on the processor. -> result dict"""
    os.makedirs(out, exist_ok=True); program = only_program(program)
    src = os.path.join(out, "_program.txt")
    with open(src, "w", encoding="utf-8") as f:
        f.write(program)
    py = os.path.join(os.path.dirname(sys.executable), "python.exe")
    err = open(os.path.join(out, "_errors.txt"), "w+", encoding="utf-8", errors="replace")
    p = subprocess.Popen([py, "-X", "utf8", os.path.abspath(__file__), src, out] + ([json.dumps(need)] if need else []), stdout=subprocess.DEVNULL, stderr=err, creationflags=0x08000000)
    t0, why = time.time(), ""
    try:
        while p.poll() is None:
            why = "stopped" if stopped() else "it took longer than %d seconds: use fewer or simpler shapes" % LIMIT if time.time() - t0 > LIMIT else ""
            if why:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=0x08000000)
                p.wait(20)
                break
            time.sleep(0.1)
        err.seek(0); said = err.read()[-600:]
    finally:
        err.close()
        for _ in range(30):                # a stopped program lets go of its files a moment later
            shutil.rmtree(os.path.join(out, "_tmp"), ignore_errors=True)
            if not os.path.isdir(os.path.join(out, "_tmp")):
                break
            time.sleep(0.1)
    if why:
        return {"ok": False, "why": why}
    try:
        with open(os.path.join(out, "result.json"), encoding="utf-8") as f:
            r = json.load(f)
    except (OSError, ValueError):
        return {"ok": False, "why": said or "it stopped without a message"}
    if not r.get("ok") and "closed" in str(r.get("why")):
        r["why"] += "\nIf these are two pieces that only rest on each other, leave 0.1 mm between them; if it is one piece, let its parts overlap by 0.5 mm."
    return r


def make(words, folder, ask, look, tell, stopped, before=None):
    """ask(messages, deep) -> text, deep = think first; look(glb) -> picture or None; tell(stage, glb or None); stopped() -> bool.
    -> {"dir", "size_mm", "pieces", "tries", "fits", "seen_ok", "missing"} or None (never measured right). Every version has its own folder, so a worse one never replaces a better one."""
    tell("Working out what has to fit", None)
    need = want(words, ask)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "_want.json"), "w", encoding="utf-8") as f:
        json.dump(need, f, ensure_ascii=False)
    must = (need or {}).get("must") or []
    todo = "" if not need else "\n\nThis will be measured: %d separate piece(s)%s" % (need["pieces"], "".join("; a FIT line for: %s (%s)%s" % (f.get("what"), f.get("kind"), ", the object is %s" % json.dumps(f["object"]) if f.get("object") else "") for f in need["fits"]))
    if must:
        todo += "\nAnd it must clearly have: " + "; ".join(must)
    if before:          # (program, "80 x 80 x 90") of the part the user wants changed
        todo += BEFORE % (before[1], before[0][:6000])
    named = any(re.search(x, words, re.I) for x in exact_recipes.FREE.values())          # a thing that fits to nothing, but there is a proven design for it
    near = "" if before else "".join(PROVEN % x for x in exact_recipes.pick(need, words)) if not need or need["fits"] or named else ""
    start = [{"role": "system", "content": SYSTEM % _manual()}, {"role": "user", "content": words + todo + near}]
    msgs, best, wrong, asked, slips = start, None, 0, ask, 0

    def ask(m, deep):
        """No answer at all is trouble with the engine, never a bad design."""
        for go in (deep, False):       # thinking can use up the whole answer: then once more without it
            x = asked(m, go)
            if x or stopped():
                return x or ""
        raise NoAnswer("the AI engine did not answer")
    first = exact_recipes.ready(need, words, ask) if need and (need["fits"] or named) and not before else None        # a proven design with these sizes comes first: it fits, and it is there in a minute
    if stopped():
        return None
    t0 = time.time()
    for n in range(1, TRIES + 1):
        if best and (n - best["tries"] > (2 if first else 3) or time.time() - t0 > (150 if first else 300)):      # a proven design is in hand: two more tries for the extra wish, not minutes
            break           # it fits, and three more tries did not make it look better
        tell("Designing it" if n == 1 else "Making it better", None)
        text = first[0] if first and n == 1 else ask(msgs, wrong >= DEEP and slips != 1)
        if stopped():
            return None
        tell("Building and measuring it", None)
        d = os.path.join(folder, "v%d" % n)
        r = run(text, d, need, stopped)
        if stopped():
            return None
        if r.get("ok") and not r["fit"]["ok"]:      # built, but measured: it does not go together. Never handed over as finished.
            r = {"ok": False, "why": "It was built, but the measured fit is wrong:\n" + r["fit"]["why"]}
        slips = slips + 1 if not r.get("ok") and slip(r.get("why")) else 0      # one slip: quickly again. Twice in a row: think
        if not r.get("ok"):
            wrong += 1
            msgs = start + [{"role": "assistant", "content": text}, {"role": "user", "content": BROKEN % str(r.get("why"))[:1500]}]
            continue
        tell("Looking at it from all sides", os.path.join(d, "view.glb"))
        pic = look(os.path.join(d, "view.glb"))
        known = facts(r, d)
        eye = [x for x in must if not by_measure(x, need)]
        bad, saw, sure = judge(words, eye or must[:1], pic, ask, known) if pic and must else ("", "", False)
        if must and not eye and sure:
            bad = ""        # everything asked for was measured
        if pic and must and not sure and not bad and not stopped():
            bad, saw, sure = judge(words, eye or must[:1], pic, ask, known)
            bad = bad if eye else ""
        there = must if sure and not bad else []
        if first and n == 1:            # the right kind of thing, proven: only a real extra wish or a picture that mostly disagrees sends it back
            bad = "- the request also asks for: " + first[1] if first[1] and not only_size(first[1]) else bad if len(bad.splitlines()) * 2 > max(2, len(eye)) else ""
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "_looked.json"), "w", encoding="utf-8") as f:
            json.dump({"missing": bad, "saw": saw, "ready": bool(first and n == 1)}, f, ensure_ascii=False)
        if stopped():
            return None
        now = {"dir": d, "size_mm": r["size_mm"], "pieces": r["pieces"], "tries": n, "fits": r["fit"]["fits"], "print": r["fit"].get("print"), "seen_ok": bool(sure and not bad), "missing": bad, "saw": saw, "need": need, "facts": known, "there": there, "size_wish": first[1] if first and n == 1 and only_size(first[1]) else ""}
        if not bad:
            return now
        if best is None or len(bad.splitlines()) <= len(best["missing"].splitlines()):
            best = now
        wrong += 1
        msgs = start + [{"role": "assistant", "content": text}, {"role": "user", "content": [{"type": "text", "text": MISSING % bad}, {"type": "image_url", "image_url": {"url": pic}}]}]
    return best      # fits, but something is still missing: "missing" says what, and the user is told


def _fit(glb, src, text, out, need=None):
    if not need and not re.search(r"(?m)^\s*#\s*FIT:\s*(\{|none\b)", text):
        return {"ok": False, "fits": 0, "why": "There is no FIT line. Add one for every pair that goes together and for the user's object."}
    q = subprocess.run([_py3(), "-I", "-B", "-X", "utf8", os.path.join(HERE, "fit.py"), glb, src, out] + ([need] if need else []), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, creationflags=0x08000000)
    try:
        return json.loads(q.stdout)
    except ValueError:
        return {"ok": False, "fits": 0, "why": "the fit could not be measured: " + (q.stderr or "")[-300:]}


def _child(src, out, need=None):
    if not places.mine:
        sys.dont_write_bytecode = True
        os.environ.update(KRYO_PARTS_PYTHON=_py3(), KRYO_VC=os.path.dirname(sys.executable))
    sys.path.insert(0, _p3())
    import part3d
    import execute as sandflow
    with open(src, encoding="utf-8") as f:
        text = f.read()
    work = os.path.join(out, "_tmp", "_work"); os.makedirs(os.path.dirname(work), exist_ok=True)
    part3d.new_work(work)
    try:
        r = part3d.run_program(text, work)
        if r["ok"]:
            for name, data in (("part.glb", r["glb"]), ("part.stl", r["stl"]), ("part.py", sandflow.clean_program(text).encode("utf-8"))):
                with open(os.path.join(out, name), "wb") as f:
                    f.write(data)
        with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as f:
            json.dump(dict({k: r.get(k) for k in ("ok", "why", "status", "size_mm", "pieces")}, fit=_fit(os.path.join(out, "part.glb"), src, text, out, need) if r["ok"] else None), f)
    finally:
        shutil.rmtree(os.path.dirname(work), ignore_errors=True)


if __name__ == "__main__":
    _child(*sys.argv[1:4])
