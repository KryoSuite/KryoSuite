# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# more.py - "Add features": the tested list (features_offers.json) and the person's own chat models (by search, link or file).
# One engine for every feature: look what is here already, download only after a click, check, unpack, try, switch on. If something fails, only that feature stays off.
# Used by the setup page and by KryoSuite itself; both work on data\features.json, one at a time. python more.py --check <file> looks a list over.
import difflib
import ctypes, copy, hashlib, json, os, re, struct, subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)
import conf, find, firstjob, get, gguf, kit, pc, rules, trial, winners
import os as _o, sys as _s; _s.path += [x for x in (_o.path.join(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))), *p) for p in (("app", "home"), ("home",))) if _o.path.isfile(_o.path.join(x, "sizes.py")) and x not in _s.path]      # LAST: the setup's own files win
import sizes  # one way of counting GB
import labels  # what the pieces of a model name mean, one text everywhere
import families

HUB = "https://huggingface.co"
HOSTS = ("huggingface.co", "github.com", "raw.githubusercontent.com", "files.pythonhosted.org", "download.pytorch.org", "www.python.org", "stable.repo.amd.com")
TOOLS = ("pictures", "video", "music", "sound", "voice", "3d", "parts", "search", "opencode", "split", "songreader", "ffmpeg", "materials")
NOTE = "kryosuite-part.json"             # in every folder of ours: which files KryoSuite put there {place: [size, time]}. Nothing else is ever removed
MARK = "KryoSuite put these files here"
LONG = 240                               # characters of a whole path; beyond that many programs don't find a file
NAMES = {"models": "KryoSuite models", "features": "KryoSuite features"}
BAD_PATH = re.compile(r'(^|[\\/])\.\.([\\/]|$)|^[\\/]|[:*?"<>|\x00-\x1f]|[. ]([\\/]|$)|(^|[\\/])(con|prn|aux|nul|com\d|lpt\d)(\.|[\\/]|$)', re.I)
QUANT = re.compile(r"(?<![A-Za-z0-9])((?:UD-)?(?:IQ\d_[A-Z0-9_]+|Q\d_K(?:_[A-Z]+)?|Q\d_\d|TQ\d_\d|MXFP4|BF16|F16|F32))(?![A-Za-z0-9])", re.I)
FREE = re.compile(r"uncensored|abliterat|heretic|unfiltered|derestricted", re.I)


class Taken(Exception):
    """The other window (setup or KryoSuite) is adding something right now."""


# Radeon cards by the kind of chip AMD's own part is made for. A card that isn't here isn't refused anywhere: it only gets another way.
RADEON = ((r"RX 68[05]0M|RX 6800S|RX 6700(?! ?S)|RX 6750", "gfx1031"), (r"RX 6[89]\d0|Pro W6[89]00", "gfx1030"), (r"RX 66[05]0|RX 6700S|Pro W6600", "gfx1032"), (r"RX 7900|Pro W7[89]00", "gfx1100"),
          (r"RX 7700S|RX 7400|RX 76[05]0|Pro W7[56]00", "gfx1102"), (r"RX 7[78]00|Pro W7700", "gfx1101"), (r"RX 9070|AI Pro R9700", "gfx1201"), (r"RX 9060", "gfx1200"))


def radeon(name):
    """The kind of chip behind a Radeon card's name, "" = not one of these."""
    n = " ".join(re.sub(r"\((R|TM|C)\)", " ", str(name), flags=re.I).split())
    return next((k for x, k in RADEON if re.search(r"\b(?:%s)" % x, n, re.I)), "")


def gb(b):
    return sizes.said(b)


def took(s):
    n, word = (round(s / 60), "minute") if s < 75 * 60 else (max(1, round(s / 3600)), "hour")
    return "less than a minute" if s < 60 else "about %d %s%s" % (n, word, "" if n == 1 else "s")


def full(e):
    return getattr(e, "winerror", 0) in (39, 112) or getattr(e, "errno", 0) == 28


def slashes(p):
    return p.replace("\\", "/")


def inside(p, folder):
    a, b = (os.path.normcase(os.path.abspath(x)).rstrip(os.sep) + os.sep for x in (p, folder))
    return a.startswith(b)


def below(f):
    """The place of a plain file inside its part."""
    return os.path.normpath(os.path.join(f.get("into") or "", f["file"]))


# ---------------- the list
def check(d):
    """What is wrong with a list of features -> [plain sentences]. The same rules for everybody who delivers one."""
    bad = []
    parts, feats = d.get("parts") or {}, d.get("features") or []
    for i, p in parts.items():
        say = lambda t: bad.append("part %s: %s" % (i, t))
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,60}", i):
            say("the id may only have a-z, 0-9, - and .")
        if not p.get("license"):
            say("no licence")
        if p.get("ship"):
            if BAD_PATH.search(p["ship"]):
                say("ship leads outside")
            continue
        if not p.get("source"):
            say("no page of the maker")
        if not p.get("files"):
            say("no files")
        for f in p.get("files", []):
            n = f.get("file", "?")
            u = urllib.parse.urlparse(f.get("url", ""))
            if not n or BAD_PATH.search(n) or "/" in n or "\\" in n:
                say("strange file name %s" % n)
            if f.get("into") and BAD_PATH.search(f["into"]):
                say("%s: into leads outside" % n)
            if not isinstance(f.get("bytes"), int) or f["bytes"] < 1:
                say("%s: no size" % n)
            if not re.fullmatch(r"[0-9a-f]{64}", str(f.get("sha256", ""))):
                say("%s: no sha256" % n)
            if u.scheme != "https" or u.hostname not in HOSTS:
                say("%s: address not allowed: %s" % (n, u.hostname))
            if u.hostname == "huggingface.co" and not re.search(r"/resolve/[0-9a-f]{40}/", u.path):
                say("%s: needs resolve/<40-letter commit>/" % n)
            if u.hostname == "github.com" and not re.search(r"/releases/download/(?!latest)[^/]+/", u.path):
                say("%s: needs releases/download/<tag>/" % n)
            if u.hostname == "raw.githubusercontent.com" and not re.search(r"/[0-9a-f]{40}/", u.path):
                say("%s: needs a 40-letter commit" % n)
            if f.get("unpack") not in (None, "zip", "wheel"):
                say("%s: can't unpack %s" % (n, f["unpack"]))
            if f.get("unpack") and not p.get("unpacked_bytes"):
                say("unpacked_bytes is missing")
            if re.search(r"\.(pt|pth|ckpt|bin|pkl|pickle|7z|rar|msi)$", n, re.I):
                say("%s: this kind of file isn't allowed" % n)
    seen = set()
    for f in feats:
        i = f.get("id", "?")
        say = lambda t: bad.append("feature %s: %s" % (i, t))
        if i in seen or not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,60}", i):
            say("id is double or has strange letters")
        seen.add(i)
        for k in ("name", "what", "ways", "group"):
            if not f.get(k):
                say("%s is missing" % k)
        for w in f.get("ways") or []:
            known = set(w.get("parts", []))
            for x in known - set(parts):
                say("unknown part %s" % x)
            for x in re.findall(r"\{part:([^}/]+)\}", json.dumps([w.get("write"), w.get("test"), w.get("switch")])):
                if x not in known:
                    say("uses part %s without naming it in parts" % x)
            if w.get("helper") and w["helper"] not in parts:
                say("unknown helper %s" % w["helper"])
            t = w.get("test") or {}
            if t.get("kind") not in ("chat", "program", "files", "engine"):
                say("no test")
            if t.get("kind") == "program" and not (t.get("run") and t.get("seconds")):
                say("the test needs run and seconds")
            for x in (w.get("switch") or {}).get("tools", {}):
                if x not in TOOLS:
                    say("unknown tool %s" % x)
            if t.get("kind") != "chat" and "needs" not in w:
                say("needs is missing (may be {})")
            for x in w.get("write") or []:
                if not x.get("to", "").startswith("{work}/"):
                    say("write only goes into {work}")
    return bad


# ---------------- one at a time, for both windows
class Turn:
    def __init__(self, p):
        self.p, self.f = p, None

    def __enter__(self):
        import msvcrt
        os.makedirs(os.path.dirname(self.p), exist_ok=True)
        self.f = open(self.p, "a+b")
        try:
            self.f.seek(0)
            msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            self.f.close()
            raise Taken()
        return self

    def __exit__(self, *a):
        self.f.close()                  # Windows lets go of it, also when the program ends in the middle


def end_inside(folder):
    """Ends programs that were started from a folder KryoSuite made itself; only then can their files go."""
    try:
        import psutil
    except ImportError:
        return
    mine, r = [], os.path.realpath(folder)
    for p in psutil.process_iter(["exe"]):
        if p.info["exe"] and inside(p.info["exe"], r):
            try:
                p.kill()
                mine.append(p)
            except psutil.Error:
                pass
    psutil.wait_procs(mine, 5)


# ---------------- unpacking
def _entries(z, f):
    """[(entry, place in the part)] - refuses everything that could land somewhere else."""
    out, strip = [], f.get("strip", 0)
    for i in z.infolist():
        n = i.filename.replace("\\", "/")
        if BAD_PATH.search(n.rstrip("/")) or (i.external_attr >> 16) & 0o170000 == 0o120000 or i.flag_bits & 1:
            raise get.Fail("The file that arrived has a strange inside. It wasn't used.")
        if i.is_dir():
            continue
        p = n.split("/")
        if f["unpack"] == "wheel" and p[0].endswith(".data"):
            if len(p) < 3 or p[1] not in ("purelib", "platlib"):
                continue                # programs and headers a wheel brings along: not needed
            p = p[2:]
        p = p[strip:]
        if p:
            out.append((i, os.path.normpath(os.path.join(f.get("into") or "", *p))))
    return out


def unpack(path, f, dest, most, stop=lambda: False):
    """One archive into dest. most = bytes it may have at the most. -> bytes written"""
    done, root = 0, os.path.abspath(dest)
    try:
        with zipfile.ZipFile(path) as z:
            rows = _entries(z, f)
            if sum(i.file_size for i, _ in rows) > most:
                raise get.Fail("The file that arrived is much bigger inside than it should be. It wasn't used.")
            for i, rel in rows:
                p = os.path.normpath(os.path.join(root, rel))
                m = re.match(r"(.*?\.dist-info\\licenses\\).+", rel)
                if m and len(rel) > 120:                       # some licence texts lie very deep: they stay, under a shorter name
                    p = os.path.normpath(os.path.join(root, m[1], hashlib.sha256(rel.encode()).hexdigest()[:10] + "-" + os.path.basename(rel)[-40:]))
                if not inside(p, root):
                    raise get.Fail("The file that arrived has a strange inside. It wasn't used.")
                if len(p.replace(".new" + os.sep, os.sep)) > LONG:
                    raise get.Fail("The folder has too long a name for this feature. Choose another drive.")
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with z.open(i) as r, open(p, "wb") as o:
                    while b := r.read(get.CHUNK):
                        if stop():
                            raise get.Stop
                        o.write(b)
                        done += len(b)
                        if done > most:
                            raise get.Fail("The file that arrived is much bigger inside than it should be. It wasn't used.")
    except (zipfile.BadZipFile, NotImplementedError, EOFError) as e:
        raise get.Fail("The file that arrived is damaged. Please try again.") from e
    return done


# ---------------- what KryoSuite put somewhere, and taking exactly that away again
def _files(folder):
    out = []
    for d, sub, fs in os.walk(folder):
        sub[:] = [s for s in sub if not get._link(os.path.join(d, s))]
        out += [os.path.relpath(os.path.join(d, f), folder) for f in fs]
    return out


def mark(folder, part, ready):
    rows = {}
    for r in _files(folder):
        if r != NOTE:
            s = os.stat(os.path.join(folder, r))
            rows[r] = [s.st_size, round(s.st_mtime, 2)]
    conf.write(os.path.join(folder, NOTE), json.dumps({"about": MARK, "part": part, "ready": ready, "files": rows}, ensure_ascii=False))


def note(folder):
    try:
        d = json.loads(conf.read(os.path.join(folder, NOTE), 0.5))
        return d if d.get("about") == MARK and isinstance(d.get("files"), dict) else None
    except (OSError, ValueError, AttributeError):
        return None


def take_away(folder):
    """Removes the files KryoSuite put there and that nobody changed since. -> [what stays, because it isn't ours]"""
    n = note(folder)
    if n is None or get._link(folder):
        return _files(folder) if os.path.isdir(folder) else []
    stay, ours = [], {os.path.normcase(k): v for k, v in n["files"].items()}
    for r in _files(folder):
        p, k = os.path.join(folder, r), ours.get(os.path.normcase(r))
        if r == NOTE:
            continue
        s = os.stat(p)
        cached = os.path.basename(os.path.dirname(p)) == "__pycache__" and r.endswith(".pyc")        # Python makes these beside our own files
        if cached or k and s.st_size == k[0] and abs(s.st_mtime - k[1]) < 2.1:
            conf.patient(lambda: (os.chmod(p, 0o600), os.remove(p)), p)          # a virus scanner or our own look at the list may have it open for a moment
        else:
            stay.append(r)
    if not stay:
        conf.patient(lambda: os.remove(os.path.join(folder, NOTE)), os.path.join(folder, NOTE))
    get._empty(folder)
    return stay


# ---------------- reading the beginning of a model that is still at its maker's
def _get(url, headers=None, wait=20):
    r = urllib.request.Request(url, headers={"User-Agent": "KryoSuite-Setup", **(headers or {})})
    try:
        return urllib.request.urlopen(r, timeout=wait)
    except urllib.error.URLError as e:
        import ssl
        if isinstance(getattr(e, "reason", None), ssl.SSLCertVerificationError):
            get._roots(url)
            return urllib.request.urlopen(r, timeout=wait)
        raise


def head(b, size):
    """gguf._one's answer from the beginning of a file that isn't here: b = its first bytes, size = how big it is. None = more of it is needed."""
    at = 0

    def num(t):
        nonlocal at
        v = struct.unpack_from(t, b, at)[0]
        at += struct.calcsize(t)
        return v

    def text():
        nonlocal at
        n = num("<Q")
        if at + n > len(b):
            raise IndexError
        at += n
        return b[at - n:at].decode("utf-8", "replace")

    def value(t):
        nonlocal at
        if t == 8:
            return text()
        if t != 9:
            return num(gguf.KIND[t])
        t, n = num("<I"), num("<Q")
        if t == 8:
            for _ in range(n):
                at += 8 + struct.unpack_from("<Q", b, at)[0]
            return None
        w = struct.calcsize(gguf.KIND[t])
        if at + n * w > len(b):
            raise IndexError
        v = None if n > 4096 else list(struct.unpack_from("<%d%s" % (n, gguf.KIND[t][1]), b, at))
        at += n * w
        return v
    if b[:4] != b"GGUF":
        raise gguf.Broken("not a model file")
    at = 4
    try:
        if num("<I") < 2:
            raise gguf.Broken("a very old kind of model file")
        tensors, many = num("<Q"), num("<Q")
        if tensors > 200000 or many > 20000:
            raise gguf.Broken("strange numbers in the file")
        facts, rows = {}, []
        for _ in range(many):
            k = text()
            v = value(num("<I"))
            if v is not None:
                facts[k] = v
        for _ in range(tensors):
            name = text()
            dims = [num("<Q") for _ in range(num("<I"))]
            rows.append([name, dims, num("<I"), num("<Q")])
    except (struct.error, IndexError):
        return None
    align = facts.get("general.alignment") or 32
    order = sorted(rows, key=lambda r: r[3])
    end = size - (at + align - 1) // align * align
    size_of = {id(r): (n[3] if n else end) - r[3] for r, n in zip(order, order[1:] + [None])}
    return facts, [(r[0], r[1], size_of[id(r)]) for r in rows]


def peek(url, size, most=64 << 20):
    """What a model says about itself, from its first few MB: gguf.read's answer without the model."""
    b, step = b"", 6 << 20
    try:
        while len(b) < min(size, most):
            end = min(size, len(b) + step) - 1
            with _get(url, {"Range": "bytes=%d-%d" % (len(b), end)}) as r:
                if r.status != 206 and not (not b and end == size - 1):
                    return None
                x = r.read(end - len(b) + 1)
            if not x:
                return None
            b += x
            h = head(b, size)
            if h:
                return {"path": url.rsplit("/", 1)[1], "files": [url], "bytes": size, "facts": h[0], "tensors": h[1]}
            step = 14 << 20
    except (OSError, KeyError, gguf.Broken):
        pass
    return None


def numbers(m, size=None):
    """The numbers rules.py plans with, from what a model file says about itself."""
    s = rules.shape(m)
    return {"bytes": size or m["bytes"], "per_token": s["per_token"], "windowed": s["windowed"], "window": s["window"], "train": s["train"], "layers": s["layers"], "width": s["width"], "expert_share": round(s["experts"] / m["bytes"], 3), "expert_active": s["active"], "table": s["table"], "words": s["words"], "helper": s["helper"], **{k: s[k] for k in ("state", "steady", "tied", "again") if s.get(k)}}


def peek_all(url, files):
    """peek() for a whole set of files, as if it were one."""
    ms = []
    for f in files:
        m = peek(url(f["path"]), f["bytes"])
        if not m:
            return None
        ms.append(m)
    facts = {}
    for m in ms:
        facts = {**m["facts"], **facts}
    return {"path": files[0]["file"], "files": [f["file"] for f in files], "bytes": sum(f["bytes"] for f in files), "facts": facts, "tensors": [t for m in ms for t in m["tensors"]]}


def scaled(n, size):
    """The numbers of the same model in another size. A look-up table stays as it is."""
    k = max(0.01, (size - n["table"]) / max(1, n["bytes"] - n["table"]))
    return {**n, "bytes": size, "words": int(n["words"] * k), "helper": int(n["helper"] * k), "expert_share": round(n["expert_share"] * n["bytes"] * k / size, 3)}


def shape_of(n):
    """The same as rules.shape(), for a file that is not here yet. A look-up table that is rarely read and the word list don't need the card."""
    return rules.from_numbers(n)          # one sum in one place


def bits(quant):
    """4 for Q4_K_M, IQ4_XS and so on, 16 for F16; 0 = the name doesn't say."""
    m = re.search(r"(?i)(?:^|[^A-Z0-9])I?(?:Q|F|BF|FP)(\d+)", quant or "")
    return int(m[1]) if m else 0


TINY, QUICK = 3e9, 12          # weights; word parts a second that still feel quick with a small model on a weak PC


def advise(sets):
    """The size of a linked model that is marked first -> (choice, one plain sentence why), or (None, ""). Every choice has its "plan" and "numbers".
    models under about 4B lose a lot of their wit below 4 bits. So for them 3 bits and less are only marked when 4 bits don't run well here or write less than 5 word parts a second; and under 20 a second the plain 4-bit size is quicker than a 5- or 6-bit one that is hardly better. Bigger models: as before."""
    runs = [c for c in sets if c["plan"]["fit"] != "no"]
    if not runs:
        return None, ""
    rank, pace = lambda c: rules.rank(c["plan"], shape_of(c["numbers"])), lambda c: rules._v(c["plan"])
    usual, known = max(runs, key=rank), [c for c in sets if bits(c["quant"])]
    small = bool(known) and min(c["bytes"] * 8 / (bits(c["quant"]) + .85) for c in known) < 4e9          # roughly the number of weights
    said = lambda c: " It should write about %d tokens per second here." % round(pace(c)) if pace(c) else ""
    card = lambda c: c["plan"]["fit"] == "card"
    plain = ("It runs on the graphics card, and a part of it lies in normal memory." if usual["plan"].get("aside") else "It fits completely on the graphics card.") if card(usual) else "It is the best size that still writes quickly enough here." if (pace(usual) or 99) >= rules.BANDS[2] else "No size of this model is quick on this PC. This one is the best choice."
    if not small:
        return usual, plain + said(usual)
    tiny = min(c["bytes"] * 8 / (bits(c["quant"]) + .85) for c in known) < TINY          # the smaller the model, the more every bit counts: the largest size up to 8 bits that still writes quickly
    fine = [c for c in runs if tiny and (4 < bits(c["quant"]) <= 8 or re.search(r"(?i)(?:^|[^I])q4_k_m", c["quant"])) and (c["plan"]["good"] or c["plan"]["fit"] == "shared") and pace(c) is not None and pace(c) >= QUICK]
    fine = [c for c in fine if card(c)] or fine          # completely on the card is worth more than a bigger size that is not
    if fine:
        best = max(fine, key=lambda c: c["bytes"])
        return best, "Small models lose more when they are shrunk. This is the largest size that still writes quickly here." + said(best)
    full = [c for c in runs if bits(c["quant"]) >= 4 and c["plan"]["good"] and (pace(c) is None or pace(c) >= rules.BANDS[-1])]
    if small and not full and all(pace(c) is not None and pace(c) < rules.BANDS[-1] for c in runs):
        quick = max(runs, key=pace)
        return quick, "Every size of this model is slow on this PC. This is the quickest one." + said(quick)
    if not full:
        return usual, ("Bigger sizes don't run well on this PC." if bits(usual["quant"]) < 4 else plain) + said(usual)
    best = max(full, key=rank)
    if not card(best) and pace(best) is not None and pace(best) < rules.BANDS[1]:
        four = [c for c in full if bits(c["quant"]) == 4]
        best = next((c for c in four if re.search(r"(?i)q4_k_m", c["quant"])), None) or (max(four, key=lambda c: c["bytes"]) if four else best)
        return best, "Small models get clearly worse below 4-bit, and bigger sizes are slower here." + said(best)
    even = next((c for c in full if re.search(r"(?i)(?:^|[^I])q4_k_m", c["quant"])), None)
    if even and bits(best["quant"]) == 4 and not card(best) and pace(even) and pace(best) and pace(even) >= .85 * pace(best):       # hardly slower, and the better one of the 4-bit kinds
        best = even
    return best, plain + said(best)


def halves(siblings):
    """Models in pieces of which some aren't in this repository -> [(name of a piece that is there, its number, how many there are, its sha256)]"""
    sets = {}
    for s in siblings:
        m = re.search(r"-(\d{5})-of-(\d{5})\.gguf$", s.get("rfilename", ""), re.I)
        if m:
            sets.setdefault((s["rfilename"][:m.start()], int(m[2])), []).append((s["rfilename"].rsplit("/", 1)[-1], int(m[1]), int(m[2]), (s.get("lfs") or {}).get("sha256")))
    return [sorted(v, key=lambda x: x[1])[0] for (_, many), v in sets.items() if len(v) < many]


def guess(size, name="", ctx=131072):
    """Numbers for a model nobody could look into: only from its size. The try after the download uses the file's own."""
    mix = bool(re.search(r"\bA\d+(\.\d+)?B\b|\d+x\d+B|MoE", name, re.I))
    g = size / 2 ** 30
    return {"bytes": size, "per_token": min(180000, 20000 + 10000 * g), "windowed": 0, "window": 0, "train": ctx or 131072, "layers": int(min(90, 24 + 1.5 * g)), "width": 4096, "expert_share": 0.88 if mix else 0, "expert_active": 0.125 if mix else None}


# ---------------- the site with the models. Only the words typed into the search and the name of the picked model go there
def hub(path, **q):
    try:
        with _get(HUB + "/api/" + path + ("?" + urllib.parse.urlencode(q, doseq=True) if q else "")) as r:
            return json.loads(r.read(20 << 20))
    except urllib.error.HTTPError as e:
        raise get.Fail("Nothing is there under that name." if e.code in (401, 404) else "Hugging Face gets too many questions from this connection right now. Wait a few minutes, then try again." if e.code == 429 else "Hugging Face doesn't answer properly right now. Try again in a moment.") from e
    except (OSError, ValueError) as e:
        raise get.Fail("Hugging Face can't be reached. Is this PC online?") from e


def licence(d):
    c = (d.get("cardData") or {})
    x = c.get("license_name") or c.get("license") or next((t[8:] for t in d.get("tags", []) if t.startswith("license:")), "")
    return ", ".join(x) if isinstance(x, list) else str(x)


# Licences that let anybody use, change and pass on the files, also for work. Everything else gets a note before the download.
OPEN = re.compile(r"apache|mit\b|bsd|isc\b|a?gpl|lgpl|mpl|psf|unlicense|cc0|cc-by-(?:sa-)?\d|cc-by(?:-sa)?$|zlib|wtfpl|artistic|afl|epl|eupl|osl|ms-pl|ncsa|odc-by|bsl-1|postgresql|public|kryosuite", re.I)
NOT_WORK = re.compile(r"non-?commercial|\bnc\b|\bresearch\b", re.I)
PAGES = {"cc-by-nc-4.0": "https://creativecommons.org/licenses/by-nc/4.0/", "cc-by-nc-sa-4.0": "https://creativecommons.org/licenses/by-nc-sa/4.0/", "cc-by-nc-nd-4.0": "https://creativecommons.org/licenses/by-nc-nd/4.0/"}


def special(text, strict):
    """What a person should know about this licence, in plain words; "" when it needs no note. strict = nobody looked at it before (a model the person found), so an unknown name counts too."""
    t = str(text or "").strip()
    if not t or re.match(r"(not stated|unknown|none|other)\b", t, re.I):
        return "The page doesn't name a clear license. So nobody has said what you may do with this model: ask the maker if it matters to you."
    if NOT_WORK.search(t):
        by = "You have to name the maker when you share it. " if re.search(r"\bcc-by", t, re.I) else ""
        return "Not for making money: it is only for non-commercial use. %sThe license itself has the exact rules." % by
    if not strict or all(OPEN.match(x.strip()) for x in t.split(", ")):
        return ""
    if re.match(r"lfm\s?1|lfm open", t, re.I):          # read on section 5, a company with 10 million US dollars a year or more isn't covered
        return "You may use it, also for work. Only companies with sales of 10 million US dollars a year or more need the maker's permission."
    if re.search(r"rail", t, re.I):
        return "You may use it, also for work, but the license has a list of uses that aren't allowed."
    return "This is the maker's own license, with its own rules. KryoSuite can't sum them up for you: please read it before you use the model."


def hits(rows):
    return [{"id": r["id"], "name": r["id"].split("/")[1], "by": r["id"].split("/")[0], "license": licence(r), "uncensored": bool(FREE.search(r["id"])), "downloads": r.get("downloads", 0), **_kin(r)} for r in rows if isinstance(r, dict) and "/" in r.get("id", "")]


def _kin(r):
    """family and maker of a search result, the model it was packed from, and plain words for the parts of its name"""
    tags, name = [str(t) for t in r.get("tags") or []], r["id"].split("/")[1]
    base = [t[11:] for t in tags if t.startswith("base_model:") and t.count(":") == 1]
    k = families.of(base, "", name)
    return {"fam": {"key": k[0], "title": k[1], "say": k[2]}, "root": families.root(tags) or r["id"], "i1": bool(re.search(r"(?i)[-_.]i1[-_.]", name + "-")), "words": labels.words(name)}


# A size as people type it or as it stands in a file's name: IQ2_S, iq2s, q4km, Q4_K_M, ud-q3_k_xl, q8
SIZE = re.compile(r"(?<![A-Za-z0-9])(?:UD[-_ ]?)?(I?Q\d(?:[-_ ]?(?:NL|XXS|XS|XL|K|S|M|L|\d)(?![A-Za-z0-9]*B(?![A-Za-z0-9]))){0,3}|TQ\d_\d|MXFP4|BF16|F16|F32)(?![A-Za-z0-9])", re.I)
plain_size = lambda t: re.sub(r"[^A-Z0-9]", "", t.upper())


def sizes_in(names):
    return {plain_size(m[1]) for n in names for m in SIZE.finditer(n.rsplit("/", 1)[-1])}


def has_size(want, got):
    """The asked size among these: exactly, or for a short "q4" every kind of it."""
    return want in got or bool(re.fullmatch(r"I?Q\d", want)) and any(g.startswith(want) for g in got)


def asked(text):
    """What somebody typed -> (words for the name, size or "")"""
    t = " ".join(str(text).split())[:120]; m = SIZE.search(t)
    rest = re.sub(r"(?i)(?<![A-Za-z0-9])gguf(?![A-Za-z0-9])", " ", SIZE.sub(" ", t))
    return [w for w in re.split(r"[\s_/\-,;]+", rest) if w], plain_size(m[1]) if m else ""


def listing(words, most=30):
    return [r for r in hub("models", search=words, filter="gguf", sort="downloads", direction="-1", limit=str(most), full="true") if isinstance(r, dict) and "/" in r.get("id", "")]


def near(words, r):
    """How well a page's name fits the typed words; a slip of the pen counts nearly as much."""
    parts = re.split(r"[-_./\s]+", r["id"].lower())
    return sum(max((1 if w == p else .9 if w in p else x if (x := difflib.SequenceMatcher(None, w, p).ratio()) > .75 else 0) for p in parts) for w in map(str.lower, words))


def pages(text):
    """-> (pages, one plain line or ""). The size is looked for in the files, the other words in the name. Nothing with all words: the closest ones, and that is said."""
    words, size = asked(text)
    if not words and not size:
        raise get.Fail("Type a name first, for example qwen.")
    said, rows = "", []

    def add(new):
        have = {r["id"] for r in rows}; rows.extend(r for r in new if r["id"] not in have)
    if words:
        add(listing(" ".join(words), 100 if size else 30))
        less = [w for w in words if not re.fullmatch(r"(?i)uncensored|abliterated|unfiltered", w)]
        if less and len(less) < len(words):              # makers use different words for it
            add(r for r in listing(" ".join(less), 100) if FREE.search(r["id"]))
    if size:                                             # some pages have the size in their own name
        m = SIZE.search(text)
        for s in dict.fromkeys((re.sub(r"[-\s]+", "_", m[1]), re.sub(r"^(I?Q\d)_?(.+)$", r"\1_\2", size), size)):
            add(listing(" ".join(words + [s])))
    if not rows and words:
        for few in ([words[:i] + words[i + 1:] for i in range(len(words))] if 1 < len(words) < 7 else []):
            add(listing(" ".join(few), 100))
        if not rows and len(words) > 1:
            for w in sorted(words, key=len, reverse=True)[:3]:
                add(listing(w, 100))
        rows.sort(key=lambda r: (-round(near(words, r), 1), -(r.get("downloads") or 0)))
        said = "Nothing has all of these words. Closest:" if rows else ""
    names = lambda r: [str(s.get("rfilename", "")) for s in r.get("siblings") or []]
    if size and rows:
        fit = [r for r in rows if has_size(size, sizes_in(names(r)))]
        if fit:
            rows = fit
        else:
            said = "Nothing here has the size you asked for. Closest:"
    out = hits(rows[:60])
    for r, h in zip(rows, out):
        n = names(r); c = choices([{"rfilename": x, "size": 1, "lfs": {"sha256": "-"}} for x in n])[0] if n else None
        h["cannot"] = "" if c is None or any(not x["odd"] for x in c) else "Made for another program. KryoSuite can't run it." if not any(x.lower().endswith(".gguf") for x in n) else "Only a part of a model."
        h["sign"] = bool(r.get("gated")); h["asked"] = size if size and has_size(size, sizes_in(n)) else ""
    out.sort(key=lambda h: bool(h["cannot"]))
    return out[:40], said


def search(words):
    return pages(words)[0]


def own_id(repo, key):
    return "own-" + hashlib.sha256((repo + "/" + key).encode()).hexdigest()[:10]


def link(text):
    """(repository, file or None) from what somebody pasted."""
    t = text.strip().strip("<>\"'")
    m = re.fullmatch(r"(?:https?://)?(?:www\.)?(?:huggingface\.co|hf\.co)/([\w.-]+/[\w.-]+)(?:/(?:blob|resolve|tree)/[^/?#]+(?:/([^?#]+))?)?/?(?:[?#].*)?", t) or re.fullmatch(r"([\w.-]+/[\w.-]+)()", t)
    if not m or ".." in t:
        raise get.Fail("KryoSuite can fetch from huggingface.co. For another site, download the file with your browser and choose \"A file on this PC\".")
    f = urllib.parse.unquote(m[2] or "")
    return m[1], f if f.lower().endswith(".gguf") else None


# Files that belong to a model but aren't one: changes to lay over it, the word table on its own, a model whose table was taken out
PART = re.compile(r"(?:^|[-_./])(?:lora|adapters?|no[-_]ple|ple|ngram)(?=[-_./]|$)", re.I)
TABLE = re.compile(r"(?:^|[-_./])(?:ple|ngram)(?=[-_./])", re.I)


def choices(siblings):
    """Sorts the files of a repository -> ([{"key", "files", "bytes"}] whole models, [picture readers]). Split sets only when every piece is there."""
    sets, readers = {}, []
    for s in siblings:
        n, size, sha = s.get("rfilename", ""), s.get("size") or 0, (s.get("lfs") or {}).get("sha256")
        base = n.rsplit("/", 1)[-1]
        if not base.lower().endswith(".gguf") or not sha or not size or BAD_PATH.search(n):
            continue
        row = {"path": n, "file": base, "bytes": size, "sha256": sha}
        if re.search("mmproj", base, re.I):
            readers.append(row)
            continue
        if re.search(r"imatrix|embedding|rerank", base, re.I) or gguf.DRAFTER.search(base):
            continue
        m = re.search(r"-(\d{5})-of-(\d{5})\.gguf$", n, re.I)
        sets.setdefault((n[:m.start()], int(m[2])) if m else (n[:-5], 1), {})[int(m[1]) if m else 1] = row
    out = []
    for (stem, many), rows in sets.items():
        if set(rows) == set(range(1, many + 1)):
            fs = [rows[k] for k in sorted(rows)]
            q = QUANT.search(stem.rsplit("/", 1)[-1])
            out.append({"key": fs[0]["path"], "quant": q[1].upper() if q else "", "files": fs, "bytes": sum(f["bytes"] for f in fs), "odd": bool(PART.search(fs[0]["path"]))})
    tables = [c for c in out if c["odd"] and len(c["files"]) == 1 and TABLE.search(c["key"]) and not re.search(r"no[-_]ple", c["key"], re.I)]
    for (stem, many), rows in sets.items():              # the last piece is the word table, and it lies beside the others under its own name: one model for each
        if many > 1 and set(rows) == set(range(1, many)) and not PART.search(stem):
            q = QUANT.search(stem.rsplit("/", 1)[-1])
            for t in tables:
                last = {**t["files"][0], "file": "%s-%05d-of-%05d.gguf" % (stem.rsplit("/", 1)[-1], many, many)}; fs = [rows[k] for k in sorted(rows)] + [last]
                out.append({"key": fs[0]["path"] + "+" + last["path"], "quant": q[1].upper() if q else "", "files": fs, "bytes": sum(f["bytes"] for f in fs), "odd": False, "table": t["quant"]})
    if any(not c["odd"] for c in out):
        out = [c for c in out if not c["odd"]]
    order = ("F16", "BF16", "Q8_0", "F32")
    readers.sort(key=lambda r: next((i for i, k in enumerate(order) if re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % k, r["file"], re.I)), 2))
    return sorted(out, key=lambda c: c["bytes"]), readers


# ---------------- the person picks a file with Windows' own window
def ask_file():
    V, U, W = ctypes.c_void_p, ctypes.c_uint32, ctypes.c_wchar_p

    class O(ctypes.Structure):
        _fields_ = [("size", U), ("owner", V), ("inst", V), ("filter", W), ("cf", V), ("cfn", U), ("fi", U), ("file", V), ("nfile", U), ("ft", V), ("nft", U), ("dir", W), ("title", W), ("flags", U), ("o1", ctypes.c_uint16), ("o2", ctypes.c_uint16), ("ext", W), ("d1", V), ("d2", V), ("d3", V), ("d4", V), ("d5", U), ("d6", U)]
    b = ctypes.create_unicode_buffer(32768)
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = V
    o = O(size=ctypes.sizeof(O), owner=u.GetForegroundWindow(), filter="Models (*.gguf)\0*.gguf\0", fi=1, file=ctypes.cast(b, V), nfile=32768, title="Choose a model file", flags=0x81808)       # must exist, don't change the folder
    return b.value if ctypes.windll.comdlg32.GetOpenFileNameW(ctypes.byref(o)) else ""


class Shown(get.Fail):
    """There is a page, but nothing on it that KryoSuite can add: the reason, and the page to show with it."""
    def __init__(self, why, page):
        super().__init__(why); self.page = page


def unsure(m):
    """Not clearly a chat model, yet it has what a model that writes needs: the person decides."""
    g = m["facts"]; a = str(g.get("general.architecture", "")).lower()
    return gguf.role(m) == "other" and str(g.get("general.type", "model")).lower() in ("model", "") and len(m["tensors"]) > 2 and bool(g.get(a + ".block_count")) and any(k.startswith("tokenizer.ggml") for k in g)


UNSURE = "KryoSuite isn't sure that this is a chat model. You can add it anyway: it is tried after the download, and you are told what came of it."


def light(plan, size, here):
    """What one size means on this PC -> (green | yellow | red, one plain line). It informs, it never blocks."""
    if plan["fit"] == "no":
        if plan.get("table_on_disk"):
            return "red", plan["why"]
        return "red", "Too big: it needs about %s of memory, and this PC can give it about %s. The rest stays free for Windows and your programs." % (gb(plan["need_mb"] * 2 ** 20), gb(max(0, plan.get("have_mb") or 0) * 2 ** 20))
    quick = " It should write about %d tokens per second." % max(1, round(plan["speed"])) if plan.get("speed") else ""
    if "tight" in plan["why"] or "very little memory" in plan["why"] or plan.get("close_first"):
        return "yellow", "Fits, but memory gets tight: it needs %s of normal memory, so close big programs first.%s" % (gb(plan["ram_mb"] * 2 ** 20), quick)
    if not plan["good"]:
        return "yellow", ("Works, but slowly: most of it has to run from normal memory." if plan["fit"] != "card" else "Works, but not at its best here.") + quick
    return "green", ("Fits on the graphics card." if plan["fit"] == "card" else "Fits.") + quick


class Host:
    """What differs between the setup page and KryoSuite itself. Places are asked for each time: the person may move things."""
    def __init__(self, root, data, models_ini, engine_exe, model_dirs, set_engine=None, free=None, reload=None, busy=None, drive=None, tool=None, home=None, changed=None, usual=None, use=None, ways=None, way_job=None, done=None):
        nothing = lambda *a: None
        self.done = done or nothing          # something is ready, also when nobody looks at the page: done(name, is it a chat model)
        self.root, self.data, self.models_ini, self.engine_exe, self.model_dirs = root, data, models_ini, engine_exe, model_dirs
        self.set_engine, self.free, self.reload, self.busy = set_engine or nothing, free or nothing, reload or nothing, busy or nothing
        self.drive, self.tool, self.home, self.changed = drive or nothing, tool or nothing, home or nothing, changed or nothing
        self.usual, self.use = usual or (lambda: {}), use or nothing          # which model and which way of working new chats get: {"model", "harness"}
        self.ways, self.way_job = ways or (lambda: {"direct": kit.OWN}), way_job or (lambda h, model, stop: "")          # which ways of working are there; way_job does a short real job with one -> "" or what went wrong


class More:
    def __init__(self, host, offers=None, sim=None, roots=None, port=8381, look=True):
        self.h, self.sim, self.roots, self.port = host, sim, roots, port
        try:
            with open(offers or os.path.join(HERE, "features_offers.json"), encoding="utf-8") as f:
                self.list = json.load(f)
        except (OSError, ValueError):
            self.list = {"parts": {}, "features": []}
        self.motors, self.motor_parts = {}, {}           # the setup's own engines, so a kit can bring one along. They aren't on the page: nobody has to pick one
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(offers)) if offers else HERE, "offers.json"), encoding="utf-8") as f:
                for x in json.load(f)["offers"]:
                    if x.get("kind") == "engine":
                        i = "engine-" + x["needs"]
                        self.motor_parts[i] = {"name": x["name"], "source": x["source"], "license": x["license"], "unpacked_bytes": 4 * sum(y["bytes"] for y in x["files"]), "files": [{**y, "unpack": "zip", "into": ""} for y in x["files"]]}
                        self.motors[i] = {"id": i, "group": "KryoSuite itself", "name": x["name"], "what": "Runs the chat models.", "gives": [], "ways": [{"details": "", "needs": {}, "parts": [i], "test": {"kind": "engine"}}]}
        except (OSError, ValueError, KeyError, TypeError):
            pass
        self.big = {}                                    # which big files belong to a folder
        self.lock, self.pc, self.engine = threading.RLock(), None, None
        self.queue, self.job, self.halt, self.speed, self.line = [], None, threading.Event(), None, False
        self.near, self.picks, self.gone, self.looking = {}, {}, None, False
        self.fams = {}          # model file -> its family
        self._st = (None, {})
        self.kits = kit.Kits(os.path.join(host.data() or "", "kits.json"), self.kit_now, self.kit_put, lambda s: self.log("kit", s))
        self.kit_again, self.kit_asked = False, ""
        if look:
            self.kit_cut()
            self.look()

    def kit_cut(self):
        """The PC went off in the middle of a kit: as before, right when KryoSuite looks again. Another window that is at it now is left alone."""
        try:
            if any(k["state"] == "trying" for k in self.kits.read()["kits"]):
                with Turn(os.path.join(self.h.data(), "run", "features.lock")):
                    self.kits.recover()
        except (Taken, OSError, RuntimeError) as e:
            self.log("kit", "%s: %s" % (type(e).__name__, e))

    # ---------------- what is remembered
    def file(self):
        return os.path.join(self.h.data(), "features.json")

    def state(self):
        p = self.file()
        with self.lock:
            try:
                t = os.stat(p)
                if self._st[0] != (t.st_mtime_ns, t.st_size):
                    d = json.loads(conf.read(p))
                    self._st = ((t.st_mtime_ns, t.st_size), d if isinstance(d, dict) else {})
            except FileNotFoundError:
                self._st = (None, {})
            except ValueError:                              # damaged: kept beside it, begun anew. What was added stays on the disk
                os.replace(p, p + ".damaged-" + time.strftime("%Y%m%d-%H%M%S"))
                self._st = (None, {})
            d = copy.deepcopy(self._st[1])
        for k in ("on", "wish", "mine", "where", "agreed"):
            if not isinstance(d.get(k), dict):
                d[k] = {}
        if not isinstance(d.get("look_in"), list):
            d["look_in"] = []
        return d

    def change(self, do):
        """Read, change, write, with nobody in between."""
        end = time.time() + 5
        while True:
            try:
                with self.lock, Turn(os.path.join(self.h.data(), "run", "features-note.lock")):
                    d = self.state()
                    r = do(d)
                    conf.write(self.file(), json.dumps(d, indent=1, ensure_ascii=False))
                    return r
            except Taken:
                if time.time() > end:
                    raise conf.Busy(self.file())
                time.sleep(0.05)

    @staticmethod
    def last(d):
        """Bytes a second of the last big download, at most 30 days old, or None."""
        x = d.get("line")
        ok = isinstance(x, dict) and all(type(x.get(k)) in (int, float) for k in ("speed", "at"))
        return x["speed"] if ok and x["speed"] > 1000 and 0 <= time.time() - x["at"] < 30 * 86400 else None

    def remember(self, speed):
        """The speed of the last big download, for the times named beforehand. Only a help: when it can't be written, nothing is lost."""
        try:
            self.change(lambda d: d.update(line={"speed": int(speed), "at": int(time.time())}))
        except (OSError, ValueError, conf.Busy):
            pass

    def feature(self, i, d=None):
        return next((f for f in self.list["features"] if f["id"] == i and f.get("ready", True)), None) or self.motors.get(i) or ((d or self.state())["mine"].get(i) or {}).get("feature")

    def part(self, p, d=None):
        x = self.list["parts"].get(p) or self.motor_parts.get(p)
        if x is None:
            x = next((m["parts"][p] for m in (d or self.state())["mine"].values() if p in m.get("parts", {})), None)
        return x

    # ---------------- where things go
    def keep(self, p):
        """A place inside KryoSuite's folder is remembered without that folder, so moving KryoSuite doesn't lose it."""
        r = self.h.root().rstrip("\\/")
        return "@" + p[len(r):] if inside(p, r) else p

    def real(self, p):
        return self.h.root().rstrip("\\/") + p[1:] if p.startswith("@") else p

    def base(self, part, drive):
        k = "models" if part.get("models") else "features"
        return os.path.join(drive, NAMES[k]) if drive else os.path.join(self.h.root(), k)

    def key(self, i, part):
        """The folder's name: another version of a part gets another folder."""
        s = json.dumps([[f["file"], f["sha256"], f.get("into", ""), f.get("strip", 0)] for f in part.get("files", [])])
        return "%s-%s" % (i[:48], hashlib.sha256(s.encode()).hexdigest()[:6])

    def folder(self, i, part, d):
        """Where this part lies, or will lie: begun ones go on where they are."""
        if part.get("ship"):
            return os.path.join(self.h.root(), *part["ship"].split("/"))
        if part.get("path"):
            return part["path"]
        k = self.key(i, part)
        had = d["where"].get(k)
        return self.real(had) if had else os.path.join(self.base(part, d.get("drive", self.h.drive()) or ""), k)

    def must(self, part):
        return [below(f) for f in part.get("files", []) if not f.get("unpack")] + [os.path.normpath(m) for m in part.get("must_have", [])]

    def ready(self, i, part, d):
        """The part's folder when it is complete, else None."""
        p = self.folder(i, part, d)
        if part.get("ship"):
            return p if os.path.isdir(p) else None
        if part.get("path"):
            return p if all(os.path.isfile(os.path.join(p, f["file"])) for f in part["files"]) else None
        n = note(p) if os.path.isdir(p) else None
        return p if n and n.get("ready") and all(os.path.isfile(os.path.join(p, r)) for r in self.must(part)) and not self.holes(p) else None

    def holes(self, folder):
        """0.2.25 (D14): the big files (models, 20 MB and more) that KryoSuite put there and that are gone or cut short now. Small ones may be changed by a program, so they don't count."""
        f = os.path.join(folder, NOTE)
        try:
            k = (folder, os.path.getmtime(f))
        except OSError:
            return []
        if k not in self.big:
            n = note(folder); self.big[k] = [(r, x[0]) for r, x in ((n or {}).get("files") or {}).items() if x[0] >= 20 << 20]
        def there(r, size):
            try:
                return os.path.getsize(os.path.join(folder, r)) == size
            except OSError:
                return False
        return [r for r, size in self.big[k] if not there(r, size)]

    def short(self, folder):
        """Big files of ours that are smaller now than they were."""
        n = (note(folder) or {}).get("files") or {}
        return [q for r in self.holes(folder) for q in [os.path.join(folder, r)] if os.path.isfile(q) and os.path.getsize(q) < n[r][0]]

    def lost(self, on, d):
        """The names of what is gone of a feature that is switched on. [] = all there."""
        out = []
        for p, q in on["parts"].items():
            q, part = self.real(q), self.part(p, d) or {}
            if not os.path.exists(q):
                out.append(part.get("name") or p)
            elif not part.get("ship"):
                must = [os.path.normpath(f["file"]) for f in part["same_as"]] if part.get("same_as") and note(q) is None else self.must(part)
                out += [os.path.basename(r) for r in dict.fromkeys([r for r in must if not os.path.exists(os.path.join(q, r))] + self.holes(q))]
        return out

    def loaded(self, folder, f):
        """Bytes of a download that lie there already."""
        p = os.path.join(folder + ".load", below(f))
        if not f.get("unpack") and note(folder) is not None and self.same(os.path.join(folder, below(f)), f["bytes"]):          # another file of this part is gone, this one is fine
            return f["bytes"]
        return next((min(f["bytes"], os.path.getsize(q)) for q in (p, p + get.PART) if os.path.isfile(q)), 0)

    @staticmethod
    def same(p, size):
        try:
            return os.path.getsize(p) == size
        except OSError:
            return False

    # ---------------- what is here already
    def look(self):
        """In the background: this PC, and files that needn't be downloaded. Reads names and sizes only."""
        with self.lock:
            if self.looking:
                return
            self.looking = True
        threading.Thread(target=self._look, daemon=True).start()

    def _look(self):
        try:
            p = pc.look(self.sim)
            exe = self.h.engine_exe()
            if exe and os.path.isfile(exe):
                e = trial.about(exe)
                if e["ok"]:
                    self.engine = {**e, "path": exe}
                    rules.use_engine(p, self.engine)
            self.pc = p = pc.without_ours(p, rules.engine_cards)
            d = self.state()
            want, parts, near = {}, dict(self.list["parts"]), {}
            for m in d["mine"].values():
                parts.update(m.get("parts", {}))
            for part in parts.values():
                for f in [f for f in part.get("files", []) if not f.get("unpack")] + (part.get("same_as") or []):
                    want.setdefault(os.path.basename(f["file"]).lower(), set()).add(f["bytes"])
            roots = self.roots if self.roots is not None else [x["path"] for x in p["drives"]]
            groups = [[(x, 6) for x in d["look_in"]], [(x, 3) for x in self.h.model_dirs()] + (find.places(os.environ) if self.roots is None else []) + [(r, 3) for r in roots]]
            for g in groups:
                end = time.time() + 25
                for folder, deep in g:
                    for at, fs in find.walk(folder, deep, lambda: time.time() > end):
                        for f in fs:
                            q = os.path.join(at, f)
                            try:
                                if f.lower() in want and os.path.getsize(q) in want[f.lower()] and not get._link(q) and q not in near.setdefault(f.lower(), []):
                                    near[f.lower()].append(q)
                            except OSError:
                                pass
                self.near = {k: list(v) for k, v in near.items()}          # after each group: an early Add goes on as soon as its files are seen
        except Exception as e:                  # the page still works, it only knows less
            self.gone = "%s: %s" % (type(e).__name__, e)
            self.log("look", self.gone)
        finally:
            self.looking = False

    def found(self, part):
        """The folder where all files of this part lie already (names and sizes; the content is checked before use), or None."""
        rows = [(f, below(f)) for f in part.get("files", [])]
        if part.get("same_as"):
            rows = [(f, os.path.normpath(f["file"])) for f in part["same_as"]]
        elif not rows or any(f.get("unpack") for f, _ in rows):
            return None
        for q in self.near.get(os.path.basename(rows[0][1]).lower(), []):
            root = q[:-len(rows[0][1])].rstrip("\\/")
            if os.path.normcase(q) != os.path.normcase(os.path.join(root, rows[0][1])):
                continue
            try:
                if all(os.path.getsize(os.path.join(root, r)) == f["bytes"] for f, r in rows) and note(root) is None:
                    return root
            except OSError:
                pass
        return None

    # ---------------- does it suit this PC
    def meets(self, need):
        """Measured, never a list of known cards: maker, memory of the best one, memory of the PC."""
        g = 0
        if need.get("card"):
            rows = [("nvidia " + c["name"], c["mb"]) for c in self.pc["cards"]] + [(a["name"], a["mb"]) for a in self.pc.get("adapters", []) if a["mb"] >= 2048]
            kind = {"nvidia": r"nvidia|geforce|rtx|gtx|quadro", "amd": r"amd|radeon", "intel": r"intel|arc"}.get(need["card"], "")
            fit = [mb for n, mb in rows if re.search(kind, n, re.I) and (not need.get("family") or radeon(n) in need["family"])]
            if not fit:
                return False
            g = round(max(fit) / 1024)
        return g >= need.get("card_gb", 0) and self.pc["ram_mb"] / 1024 >= need.get("ram_gb", 0) * 0.9

    def plan_of(self, w, d=None):
        """A chat model is planned like in the setup, from its own numbers and this PC."""
        part = self.part(w["parts"][0], d)
        pic = [f["bytes"] for f in part["files"] if "mmproj" in f["file"].lower()]
        n = w.get("numbers") or guess(sum(f["bytes"] for f in part["files"]) - sum(pic), part.get("name", ""))
        return rules.plan(rules.roomy(self.pc), shape_of(n), sum(pic))       # with room for the person's other programs, as in the setup

    def with_helper(self, here, s, size, h=None, *more):
        """The plan with a speed helper beside the model, or None when it doesn't fit on the card or the chat would get shorter than without it. more = what rules.plan() takes after the shape."""
        for at in (here, dict(here, air=False)):       # the reserve for a restless screen is nice to have: it never costs the helper
            a, b = rules.plan(at, s, *more), rules.plan(at, s, *more, draft=size, draft_path=h)
            if b["fit"] == "card" and b["lines"].get("spec-type") == "draft-dflash2" and b["ctx"] >= a["ctx"]:
                return b
        return None

    def parts_for(self, w, d):
        """The parts of a way, with its speed helper only where that fits on the card beside the model on an ordinary day, and on the drive. Else without, and nobody is bothered with it."""
        h = self.part(w["helper"], d) if w.get("helper") else None
        if not h or self.pc is None:
            return w["parts"]
        usual = {**self.pc, "engine_runs": True}         # what is loaded right now doesn't count
        n, part = w.get("numbers") or guess(1 << 32), self.part(w["parts"][0], d)
        if not self.with_helper(rules.roomy(usual), shape_of(n), h["files"][0]["bytes"], None, sum(f["bytes"] for f in part["files"] if "mmproj" in f["file"].lower())):
            return w["parts"]
        left = 0
        for p in w["parts"] + [w["helper"]]:
            x = self.part(p, d)
            if not (x.get("path") or self.ready(p, x, d) or self.found(x)):
                left += sum(f["bytes"] - self.loaded(self.folder(p, x, d), f) for f in x["files"])
        return w["parts"] + [w["helper"]] if left + get.SPARE <= pc.free_bytes(self.folder(w["helper"], h, d)) else w["parts"]

    def place(self, r, d, fit=None):
        """Where a chat model stands in the list, for other pages that show it: the same order as here. The first value is only whether it is one of ours that doesn't refuse."""
        x = getattr(self, "_order", (None, None, None))
        if x[0] is not self.pc or x[1] is not d:
            self._order = self.pc, d, self.chats([{"id": f["id"], "uncensored": bool(f.get("uncensored"))} for f in self.list["features"] if f.get("ready", True) and (not f.get("old") or f["id"] in d["on"] or f["id"] in d["wish"])], d)          # an older build isn't on the page either
        o = self._order[2]
        return r["id"] not in o, o.index(r["id"]) if r["id"] in o else len(o)

    def sizes(self, f, d=None):
        """The sizes of one chat model as rules.best() wants them."""
        out = []
        for k, w in enumerate(f["ways"]):
            s = shape_of(w.get("numbers") or guess(1 << 32))
            out.append({"of": f.get("of") or f["name"], "score": w.get("score"), **rules.weigh(s), "table": s["table"], "plan": self.plan_of(w, d), "way": k, "id": f["id"]})
        return out

    def way(self, f, d=None):
        """(number of the way that suits this PC, "well" | "slower" | "big" | "", a sentence)"""
        ways = f["ways"]
        if self.pc is None:
            return 0, "", "Looking at this PC first."
        if ways[0].get("test", {}).get("kind") == "chat":
            plans = [self.plan_of(w, d) for w in ways]
            can = [k for k, p in enumerate(plans) if p["fit"] != "no"]
            if can:                                      # the size the setup's own rules put first for this PC
                b = rules.best(self.sizes(f, d))["best"]          # the same rule as "Best for your PC" in the setup
                k = b["way"] if b else max(can, key=lambda k: rules.rank(plans[k], shape_of(ways[k].get("numbers") or guess(1 << 32))))
                return k, "well" if plans[k]["good"] else "slower", plans[k]["why"]
            return len(ways) - 1, "big", "Made for a PC with more memory: it wants about %s of free memory. You can still add it and see." % rules._gb(plans[-1].get("need_mb", 0))
        carded = any((w.get("needs") or {}).get("card") for w in ways)
        slow = next((k for k, w in enumerate(ways) if w.get("least") is not None and self.meets(w["least"])), None)
        for k, w in enumerate(ways):
            if slow is not None and any((ways[slow].get(x) or {}).get("card") for x in ("needs", "least")) and not (w.get("needs") or {}).get("card"):
                break                                    # a small card is still quicker than the processor
            if self.meets(w.get("needs") or {}):
                idle = [a["name"] for a in self.pc.get("adapters", []) if a["mb"] >= 2048 and "nvidia" not in a["name"].lower()]
                if idle and (w.get("on") == "processor" or carded and not (w.get("needs") or {}).get("card")):
                    return k, "slower", "Works on this PC, but takes longer: the %s isn't used for this yet, so the processor does it." % re.sub(r"\((R|TM|C)\)", "", idle[0], flags=re.I)
                if carded and not (w.get("needs") or {}).get("card"):
                    return k, "slower", "Works on this PC, but takes longer: the processor does it."
                return k, "well", "Works well on this PC."
        if slow is not None:
            return slow, "slower", "Works on this PC, but takes longer."
        x = ways[-1].get("least") or ways[-1].get("needs") or {}
        one = "an NVIDIA graphics card" if x.get("card") == "nvidia" and not self.pc["cards"] else "a graphics card"
        want = [one + " with %d GB" % x["card_gb"] if x.get("card_gb") else one] * bool(x.get("card")) + ["%d GB of memory" % x["ram_gb"]] * bool(x.get("ram_gb"))
        return len(ways) - 1, "big", "Made for a PC with %s. You can still add it and see." % " and ".join(want)

    def which(self, f, x, d, suits=None):
        """The number of the way that x, a note under "on" or "wish", stands for; None = not known, then the one that suits this PC counts. The list of ways changes with updates, so the parts say it, not the number.
        A download begun before parts were noted is known by what it has begun. suits = way()'s number when it is known already."""
        ways = f["ways"]
        if not x or "way" not in x and not x.get("parts"):
            return None
        if len(ways) == 1:
            return 0
        had = set(x.get("parts") or x.get("with") or [])
        if had:
            fit = [k for k, w in enumerate(ways) if had - {w.get("helper")} == set(w["parts"])] or [k for k, w in enumerate(ways) if set(w["parts"]) <= had]       # the second: a speed helper that has another name by now
            if not fit:                                  # another part has a new name: its first part, the engine or the model, says it when only one way has that
                fit = [k for k, w in enumerate(ways) if w["parts"][0] in had]
                fit = fit if len(fit) == 1 else []
        else:
            others = {p for n in ("on", "wish") for i, z in d[n].items() if i != f["id"] for p in z.get("parts") or z.get("with") or []}       # begun or used by another feature: says nothing about this one
            begun = {p for w in ways for p in w["parts"] if p not in others and (y := self.part(p, d)) and not y.get("ship") and not y.get("path") and self.key(p, y) in d["where"]}
            fit = [k for k, w in enumerate(ways) if begun and begun <= set(w["parts"])]
        if len(fit) > 1:                                 # the same parts, used in another way
            k = suits if suits is not None else self.way(f, d)[0] if self.pc else None
            return k if k in fit else x["way"] if x.get("way") in fit else fit[-1]
        return fit[0] if fit else None

    def want(self, f, k):
        """What is noted for a feature that is being added."""
        return {"way": k, "with": list(f["ways"][k]["parts"])}

    # ---------------- the page
    def cost(self, w, d):
        """(bytes to fetch, room needed) without what is here already"""
        load = room = 0
        for i in self.parts_for(w, d):
            part = self.part(i, d)
            if part.get("ship") or part.get("path") or self.ready(i, part, d) or self.found(part):
                continue
            at = self.folder(i, part, d)
            left = sum(f["bytes"] - self.loaded(at, f) for f in part["files"])
            load += left
            room += left + part.get("unpacked_bytes", 0)
        return load, room

    def running(self):
        """Is the other window adding something right now?"""
        with self.lock:
            if self.job is not None:                     # it is us
                return False
        try:
            with Turn(os.path.join(self.h.data(), "run", "features.lock")):
                return False
        except Taken:
            return self.job is None

    def models(self):
        """The models in the list, by file name: {file name: (name in the list, path)}"""
        try:
            return {os.path.basename(v["model"]).lower(): (k, v["model"]) for k, v in conf.ini(self.h.models_ini(), 0.5).items() if v.get("model")}
        except OSError:
            return {}

    def here(self, f, w, d, have):
        """Does the person have this already, without us?"""
        kind = (w.get("test") or {}).get("kind")
        if kind == "chat":                               # in any of its sizes: nobody needs the same model twice
            xs = [have.get(self.part(x["parts"][0], d)["files"][0]["file"].lower()) for x in f["ways"]]
            if not f.get("of") or self.pc is None:
                return any(x and os.path.isfile(x[1]) for x in xs)
            x = xs[f["ways"].index(w)] if w in f["ways"] else None
            if x and os.path.isfile(x[1]):
                return True                              # the very size that suits this PC
            top = next((r for r in self.sizes(f, d) if f["ways"][r["way"]] is w), None)
            return any(r["of"] == f["of"] and (not f.get("uncensored") or r["free"]) and rules.lacks({**r, "free": True}, top, rules.fits(top["plan"])) is None for r in self.mine_here(d, have)) if top else False       # another size or build of it that is as good here
        if kind == "engine":
            return bool(self.engine and (self.engine.get("build") or 0) >= w.get("build", 0))
        t = (w.get("switch") or {}).get("tools") or {}
        return bool(t) and all(self.h.tool(k) for k in t)

    def mine_here(self, d, have=None):
        """The chat models in the person's list, as rules.lacks() wants them."""
        if self.pc is None:
            return []
        have, ours, rows = self.models() if have is None else have, {}, []
        for f in self.list["features"]:
            if f.get("of"):
                for r in self.sizes(f, d):
                    rows.append(r)
                    ours[self.part(f["ways"][r["way"]]["parts"][0], d)["files"][0]["file"].lower()] = f, r
        out = []
        for k, (n, p) in have.items():
            if not os.path.isfile(p):
                continue
            if k in ours:
                f, r = ours[k]
                out.append({**r, "free": bool(f.get("uncensored")), "file": k, "name": f["name"], "path": p})
                continue
            try:                                         # not from our list: its own first lines tell
                key = p, os.path.getmtime(p), os.path.getsize(p)
                heads = self.__dict__.setdefault("_heads", {})
                if key not in heads:
                    m = gguf.read(p)
                    heads[key] = (numbers(m), gguf.name_of(m)) if gguf.role(m) == "chat" else None
                if heads[key]:
                    s = shape_of(heads[key][0])
                    x = rules.weigh(s)
                    out.append({**x, **rules.from_our_list(rows, os.path.basename(p) + " " + heads[key][1], x["body"]), "table": 0, "plan": rules.plan(rules.roomy(self.pc), s, 0), "file": k, "name": heads[key][1], "path": p})
            except (gguf.Broken, OSError, KeyError, ValueError, TypeError):
                continue                                 # one we can't read says nothing about what suits
        return out

    def untried(self, f, w, d):
        """The plain sentence for a way that nobody has tried on such a card yet, else "". Chat models are worked out from their own numbers and carry their "not tested" already; one that was added here has passed its test here."""
        if self.pc is None or f["id"] in d["mine"] or f["id"] in d["on"] or (w.get("test") or {}).get("kind") == "chat":
            return ""
        near = any(a["mb"] >= 2048 for a in self.pc.get("adapters", []))
        if w.get("tried") is True and w.get("tried_gb") and not self.pc["cards"] and not (w.get("needs") or {}).get("card"):       # a style has no needs of its own: it ran on an NVIDIA card, not on this one
            return "Not tried on a %s like yours yet. KryoSuite tests it right after adding and tells you." % ("card" if near else "PC")
        if w.get("tried") is True:
            has = max([c["mb"] for c in self.pc["cards"]] or [0])
            return "Measured on a %s card, not tried on %s yet. KryoSuite tests it right after adding and tells you." % (sizes.whole(w["tried_gb"] * 1024), sizes.whole(has)) if has and round(has / 1024) < w.get("tried_gb", 0) else ""
        if w.get("tried"):
            return w["tried"][:1].upper() + w["tried"][1:] + "."
        card = w.get("on") != "processor" and (w.get("needs") or {}).get("card") and (self.pc["cards"] or near)
        return "Not tried on a %s like yours yet. KryoSuite tests it right after adding and tells you." % ("card" if card else "PC")

    def ran(self, f, w, d):
        """One calm sentence about a chat model of our list: where this very file ran, or that it hasn't yet."""
        if (w.get("test") or {}).get("kind") != "chat" or f["id"] in d["mine"]:
            return ""
        card = lambda t: t if self.pc and (self.pc["cards"] or any(a["mb"] >= 2048 for a in self.pc.get("adapters", []))) else t.split(", about")[0]       # the speed of a card says nothing on a PC without one
        if w.get("ran"):
            return "Ran on %s." % card(w["ran"])
        k = f["ways"].index(w)
        near = min((abs(j - k), x["ran"]) for j, x in enumerate(f["ways"]) if x.get("ran"))[1] if any(x.get("ran") for x in f["ways"]) else ""
        return ("Another size of this model ran on %s. This one isn't tried here yet. " % card(near) if near else "Not tried here yet. ") + "KryoSuite tests it right after adding."

    def elsewhere(self, w):
        """A chat model that ran, but on NVIDIA cards with more memory than this PC has."""
        need = sum(int(x) for x in re.findall(r"(\d+) GB", w.get("ran") or ""))
        return bool(need and self.pc) and sum(round(c["mb"] / 1024) for c in self.pc["cards"]) < need

    def family(self, f, on, w, d):
        """{key, title, say}. The file itself is asked first when it is here, then the name."""
        k = None
        try:
            p = self.part(w["parts"][0], d) or {}
            q = p.get("path") or on and os.path.join(self.real(on["parts"][w["parts"][0]]), below(p["files"][0]))
            if q and q not in self.fams and os.path.isfile(q):
                self.fams[q] = families.file(gguf.read(q)["facts"])
            k = self.fams.get(q)
        except (KeyError, IndexError, OSError, ValueError, TypeError, gguf.Broken):
            pass
        if not k or k[0] == "other":
            k = families.of([], "", f["name"])
        return {"key": k[0], "title": k[1], "say": k[2]}

    def source_of(self, w, d):
        m = re.fullmatch(re.escape(HUB) + r"/([\w.-]+/[\w.-]+)/?", str((self.part(w["parts"][0], d) or {}).get("source") or ""))
        return m[1] if m else ""

    def other_sizes(self, i):
        """every size of a model that stands on the page, from its own source, without a link or a search. Offline: the list from the last time."""
        d = self.state(); f = self.feature(i, d)
        if not f:
            raise get.Fail("That isn't on the list any more.")
        k = self.which(f, d["on"].get(i) or d["wish"].get(i), d); w = f["ways"][self.way(f, d)[0] if k is None and self.pc else k or 0]
        repo = self.source_of(w, d)
        if not repo:
            raise get.Fail("This file came from this PC, so KryoSuite doesn't know where its other sizes are. Search for its name further down.")
        keep = os.path.join(self.h.data(), "sizes-" + hashlib.sha256(repo.encode()).hexdigest()[:12] + ".json")
        try:
            out = self.pick(repo)
            if not out.get("sizes"):
                raise get.Fail("No sizes are listed on its page any more.")
            conf.write(keep, json.dumps({"at": int(time.time()), "list": out, "pick": self.picks[repo]}, ensure_ascii=False))
        except get.Fail as why:
            try:
                x = json.loads(conf.read(keep)); out = {**x["list"], "old": x["at"]}; self.picks.setdefault(repo, x["pick"])
            except (OSError, ValueError, KeyError):
                raise why from None
        have = self.models(); files = {y["file"].lower() for y in (self.part(w["parts"][0], d) or {}).get("files", [])}
        for s in out["sizes"]:
            first = s.get("file", "").lower()
            was = self.own_state(repo, s["key"]); s["again"] = was["again"] if was else "here" if first and first in have and os.path.isfile(have[first][1]) else ""
            s["this"] = first in files and bool(d["on"].get(i) or s["again"])
        return out

    def later(self):
        """"Pictures, videos and songs": what this list really offers, for places that point to it. "" = none of it."""
        xs = [n for k, n in (("pictures", "pictures"), ("video", "videos"), ("music", "songs"), ("sound", "sounds"), ("voice", "voices"), ("3d", "3D models")) if any(k in f.get("gives", []) for f in self.list["features"] if f.get("ready", True))]
        t = ", ".join(xs[:-1]) + " and " + xs[-1] if len(xs) > 1 else "".join(xs)
        return t[:1].upper() + t[1:]

    def row(self, f, d, other, have, now):
        i, on, wish = f["id"], d["on"].get(f["id"]), d["wish"].get(f["id"])
        k, runs, why = self.way(f, d)
        if on or wish:
            had = self.which(f, on or wish, d, k)
            k = k if had is None else had
        w = f["ways"][k]
        new = self.untried(f, w, d)
        if new:
            why = why + " " + new if runs == "big" else new + (" It takes" + why.split("but takes", 1)[1] if "but takes" in why else "")
        why = re.sub("It should write about [0-9]+ words a second", lambda k: k[0] + " (worked out, not measured)", why)
        load, room = self.cost(w, d)
        r = {"id": i, "name": f["name"], "what": f["what"], "group": f["group"], "gives": f.get("gives") or [], "bytes": 0 if on else load, "narrow": bool(f.get("narrow")), "tested": i not in d["mine"] and w.get("tried") is True and not new and not self.elsewhere(w), "tag": w["tried"] if isinstance(w.get("tried"), str) else "ran on another card" if self.elsewhere(w) else "not tried here yet" if self.ran(f, w, d) and not w.get("ran") else "", "ran": self.ran(f, w, d), "size": gb(load) if load else "", "room": gb(room) if room else "", "runs": runs, "new": bool(new), "why": why, "details": w.get("details", ""), "state": "off", "say": "", "uncensored": bool(f.get("uncensored")),
             "parts": [{"name": self.part(p, d).get("name", p), "license": self.part(p, d).get("license", ""), "source": self.part(p, d).get("source", "")} for p in self.parts_for(w, d)]}
        if self.pc and (w.get("test") or {}).get("kind") == "chat":          # for the comparison: worked out, as in the setup
            try:
                r["words"] = rules.say_words(self.plan_of(w, d)) or 0
            except (KeyError, TypeError, ValueError):
                r["words"] = 0
        if on and on.get("model"):
            r["model"] = on["model"]          # its name in the model list: "Use it now"
        if (w.get("test") or {}).get("kind") == "chat":
            r["fam"] = self.family(f, on, w, d)
            r["repo"] = self.source_of(w, d)          # its page is known, so its other sizes can be shown without a link
        job, waits = now
        if job and job["id"] == i:
            r.update(state="loading", say=job["text"], done=job["done"], total=job["total"], pause=job["kind"] == "add")
        elif i in waits:
            r.update(state="waiting", say="Waiting for its turn.")
        elif on and wish and wish.get("why"):
            r.update(state="failed", say=wish["why"])
        elif on:
            lost = self.lost(on, d)
            r.update(state="failed", gone=lost[:5], say="%s gone from this PC (%s). Try again to get %s back%s." % ("A file is" if len(lost) == 1 else "Some of its files are", ", ".join(lost[:3]) + (" ..." if len(lost) > 3 else ""), "it" if len(lost) == 1 else "them", ": " + gb(load) if load else "")) if lost else r.update(state="on", say=on.get("said", ""))
        elif wish and other:
            r.update(state="other", say="Being added in KryoSuite's other window.")
        elif wish:
            r.update(state="failed" if wish.get("why") else "paused", say=wish.get("why") or ("Paused. %s still to come." % gb(load) if load else "Not finished yet."))
        elif self.here(f, w, d, have):
            r.update(state="here", say="On this PC already.")
        elif not load and self.pc and not all(self.part(p, d).get("ship") for p in w["parts"]):
            r["say"] = "Its files are on this PC already, nothing to download."
        if r["state"] in ("off", "paused", "failed") and room:
            free = pc.free_bytes(self.folder(w["parts"][0], self.part(w["parts"][0], d), d))
            if room + get.SPARE > free:
                r["short"] = gb(room + get.SPARE - free)
        if load and self.speed and self.line:
            r["time"] = took(load / self.speed)
        elif load and self.last(d):
            r["time"] = took(load / self.last(d)) + ", going by your last download"
        elif load:                                       # the line isn't known yet: from a quick one to a slow one
            a, z = took(load / 11e6), took(load / 2.8e6)
            r["time"] = (a if a == z else "%s to %s" % (a, z.replace("about ", ""))) + ", depending on your internet"
        return r

    def chats(self, rows, d):
        """The uncensored chat models of our list, best for this PC first: the same rules that choose in the setup. The originals, which may refuse, come at the very end of the list."""
        if self.pc is None:
            return []
        out = []
        for r in rows:
            f, x = self.feature(r["id"], d), d["on"].get(r["id"]) or d["wish"].get(r["id"])
            k = self.which(f, x, d)
            w = f["ways"][self.way(f, d)[0] if k is None else k]
            if r["uncensored"] and r["id"] not in d["mine"] and (w.get("test") or {}).get("kind") == "chat":
                s, p = shape_of(w.get("numbers") or guess(1 << 32)), self.plan_of(w, d)
                out.append((rules.rank(p, s), r["id"], p, f.get("first"), f.get("narrow")))
        out.sort(key=lambda x: x[0], reverse=True)
        wide = rules.suggest([x for x in out if not x[4]], lambda x: x[2], lambda x: x[3])
        runs = [x for x in wide if x[2]["good"]]
        b = rules.best([r for x in wide if self.feature(x[1], d).get("of") for r in self.sizes(self.feature(x[1], d), d)])["best"]       # first the one the setup recommends, too
        first = b and b["id"]
        if b:                                            # one that is here and as good stays the first, as in the setup
            on = [r for r in self.mine_here(d) if rules.lacks(r, b, rules.fits(b["plan"])) is None and firstjob.everyday(os.path.join(self.h.data(), "model_facts.json"), r["path"])]
            mine = rules.best(on)["best"] if on else None
            first = next((x[1] for x in runs if mine and self.feature(x[1], d).get("of") == mine["of"]), first)
        runs.sort(key=lambda x: x[1] != first)
        return [x[1] for x in runs + [x for x in out if x[4]] + [x for x in wide if not x[2]["good"]]]       # one for programs only is never the first

    def say_mine(self, rows, chats, d, have):
        """The person has a model, but another one is recommended: one honest sentence why, there. Theirs stays and can be used."""
        r = next((r for r in rows if chats and r["id"] == chats[0]), None)
        if not r or r["state"] != "off" or r["say"]:
            return
        f = self.feature(r["id"], d)
        top = next((x for x in self.sizes(f, d) if x["way"] == self.way(f, d)[0]), None)
        why = [(x, rules.lacks(x, top, rules.fits(top["plan"])) or (None if firstjob.everyday(os.path.join(self.h.data(), "model_facts.json"), x["path"]) else "tools")) for x in self.mine_here(d, have)] if top and f.get("of") else []
        if why:
            x, w = max(why, key=lambda y: (y[0]["of"] == f["of"], y[0]["free"], y[0]["score"] or 0))
            say = {"refuses": "is the original version, which can refuse some topics", "fit": "doesn\u2019t fit completely on this PC", "slow": "writes slower here", "weaker": "gives weaker answers", "tools": "couldn\u2019t use tools in its first try", "unknown": "isn\u2019t known to KryoSuite" + ("" if x["free"] else ", so it may refuse some topics")}.get(w)
            if say:
                r["say"] = "You have %s already. It %s. You can keep using it." % (x["name"], say)

    def view(self):
        with self.lock:                                  # before the notes are read: a job writes them first and ends after that
            now = dict(self.job) if self.job else None, [q[1] for q in self.queue]
        d, have = self.state(), self.models()
        other = bool(d["wish"]) and self.running()
        rows = [self.row(f, d, other, have, now) for f in [f for f in self.list["features"] if f.get("ready", True)] + [m["feature"] for m in d["mine"].values()]]
        rows = [r for r in rows if r["state"] != "here" or self.feature(r["id"], d)["ways"][0].get("test", {}).get("kind") != "engine"]
        order = lambda r: 2 + (r["runs"] == "slower") / 2 if r["new"] and r["runs"] != "big" else {"well": 0, "": 0, "slower": 1, "big": 3}[r["runs"]]       # what nobody tried stands behind what was tried
        rows = [r for r in rows if not self.feature(r["id"], d).get("old") or r["id"] in d["on"] or r["id"] in d["wish"] or r["state"] != "off" or r["say"]]       # an older build: only for somebody who has it
        chats = self.chats(rows, d)
        place = lambda r: (False, 0, chats.index(r["id"])) if r["id"] in chats else (r["id"] not in d["mine"] and not r["uncensored"] and any(w.get("test", {}).get("kind") == "chat" for w in self.feature(r["id"], d)["ways"]), order(r), len(chats))
        self.say_mine(rows, chats, d, have)
        rows.sort(key=lambda r: (r["state"] not in ("loading", "waiting", "paused", "failed"), *place(r)))
        drives = self.pc["drives"] if self.pc else []
        return {"kit": {"offer": self.kit_offer(), "job": now[0] if now[0] and now[0]["kind"] == "kit" else None, "said": d.get("kit_said") or ""}, "rows": rows, "looking": self.pc is None and not self.gone, "place": d.get("drive", self.h.drive()) or "", "engine": bool(self.engine and self.engine["ok"]),
                "places": [{"where": "", "text": "KryoSuite's own folder (%s free)" % gb(pc.free_bytes(self.h.root()))}] + [{"where": x["path"], "text": "Drive %s (%s free)" % (x["path"][:2], sizes.said(x["free_gb"] * sizes.GB))} for x in drives if not x["usb"]]}

    # ---------------- the buttons
    def act(self, b):
        """One wish from the page -> {"ok", "error"?, ...}. Everything slow goes to the worker."""
        try:
            return {"ok": True, **(self._act(str(b.get("do")), b) or {})}
        except get.Fail as e:
            return {"ok": False, "error": str(e)}
        except OSError as e:
            return {"ok": False, "error": "The drive is full. Make some room and try again." if full(e) else str(e) if isinstance(e, conf.Busy) else "That couldn't be saved. Please try again."}

    def _act(self, a, b):
        i = str(b.get("id") or "")
        if a == "add":
            d = self.state()
            f = self.feature(i, d)
            if not f:
                raise get.Fail("That isn't on the list any more.")
            if d["on"].get(i) and not d["wish"].get(i) and not self.lost(d["on"][i], d):
                return
            k = self.which(f, d["wish"].get(i) or d["on"].get(i), d)
            k = self.way(f, d)[0] if k is None and self.pc else k
            asks = self.terms(f["ways"] if k is None else [f["ways"][k]], d, i in d["mine"])
            if asks and b.get("agree") is not True:
                return self.asked(asks)
            if asks:
                self.agree(asks)
            self.change(lambda d: d["wish"].__setitem__(i, {} if k is None else self.want(f, k)))         # clicked while KryoSuite still looks at this PC: add() picks the way when that is done
            self.start("add", i)
        elif a == "kit":
            self.looked()
            asked = str(b.get("harness") or "")
            how = self.kit_how(asked)
            if not how["fits"]:
                raise get.Fail(how["say"])
            self.kit_again, self.kit_asked = b.get("again") is True, asked
            d = self.state()
            one = next(iter(self.kit_list(d, asked)), None)
            asks = self.kit_terms(one, d) if one else []
            if asks and b.get("agree") is not True:
                return self.asked(asks)
            if asks:
                self.agree(asks)
            self.start("kit", "kit")
        elif a == "kit_back":
            if self.running():
                raise get.Fail("Something is being added right now. Try again when it is done.")
            if not self.kits.undo():
                raise get.Fail("There is nothing to take back.")
        elif a == "pause":
            with self.lock:
                self.queue = [q for q in self.queue if q not in (("add", i), ("kit", i))]
                if self.job and self.job["id"] == i and self.job["kind"] in ("add", "kit"):
                    self.halt.set()
        elif a == "remove":
            if not self.feature(i):
                raise get.Fail("That isn't on the list any more.")
            with self.lock:
                self.queue = [q for q in self.queue if q[1] != i]
                if self.job and self.job["id"] == i:
                    self.halt.set()
            self.start("remove", i)
        elif a == "where":
            w = str(b.get("where") or "")
            if w and w.upper() not in [x["path"].upper() for x in (self.pc or {}).get("drives", [])]:
                raise get.Fail("That drive isn't there.")
            self.change(lambda d: d.update(drive=w))
        elif a == "look_in":
            p = os.path.abspath(str(b.get("path") or "").strip().strip('"'))
            if not b.get("path") or not os.path.isdir(p):
                raise get.Fail("That folder isn't there.")
            self.change(lambda d: p in d["look_in"] or d["look_in"].append(p))
            self.look()
        elif a == "parts":                               # 0.2.25: everything KryoSuite put here, for storage.py
            return {"parts": self.parts_here()}
        elif a == "again":                               # one that was cleaned up comes back as it was
            self.again(i, b.get("rec") or {})
            return self._act("add", {"id": i, "agree": b.get("agree")})
        elif a == "search":
            r, said = pages(b.get("words", ""))
            return {"found": self.known(r), "said": said}
        elif a == "sizes":
            return {"sizes": self.other_sizes(i)}
        elif a == "view":
            return {**self.view(), "loads": self.loads()}
        elif a == "loads":
            return {"loads": self.loads()}
        elif a == "loads_seen":
            self.change(lambda d: [x.update(seen=True) for x in d.get("loads") or [] if isinstance(x, dict)] and None)
            return {"loads": self.loads()}
        elif a == "cancel":                              # a download is given up. Something that worked before keeps its files and goes on working
            d = self.state()
            if i != "kit" and not d["on"].get(i):
                return self._act("remove", {"id": i})
            self._act("pause", {"id": i})
            self.change(lambda d: d["wish"].pop(i, None) and None)
        elif a == "has":
            return self.has(str(b.get("kind") or ""))
        elif a == "pick":
            try:
                r = self.pick(*link(str(b.get("link") or "")))
            except Shown as e:                           # looking is always possible
                return {"pick": {**e.page, "cannot": str(e)}}
            size = plain_size(str(b.get("size") or ""))
            if size and r.get("sizes"):                  # the one that was searched for is chosen
                z = [z for z in r["sizes"] if has_size(size, sizes_in([z["quant"]]))]
                r["want"] = next((x["key"] for x in z if x["key"] == r["best"]), z[0]["key"] if z else "")
            if r.get("others"):
                self.known(r["others"])
            for z in r.get("sizes") or []:
                z["again"] = (self.own_state(r["repo"], z["key"]) or {}).get("again", "")
            return {"pick": r}
        elif a == "own":
            was = self.own_state(str(b.get("repo")), str(b.get("key")))          # the same one a second time never starts twice, and it is said
            if was:
                return was
            r = self.own(str(b.get("repo")), str(b.get("key")), b.get("agree") is True)
            return r if isinstance(r, dict) else {"id": r}
        elif a == "file":
            p = str(b.get("path") or "").strip().strip('"') or ask_file()
            return {"id": self.local(p)} if p else {}
        else:
            raise get.Fail("That isn't known here.")

    # ---------------- special licences: one note before the download, never twice for the same model
    def terms(self, ways, d, strict):
        """The notes that are still to be read before these parts are downloaded. Files that are here already need none."""
        out = {}
        for p in dict.fromkeys(p for w in ways for p in self.parts_for(w, d)):
            x = self.part(p, d) or {}
            plain = special(x.get("license"), strict)
            if not plain or x.get("ship") or x.get("path") or self.ready(p, x, d) or self.found(x):
                continue
            name, source = str(x.get("license") or "").strip(), x.get("source") or ""
            key = source + "|" + name
            if key in d["agreed"]:
                continue
            own = re.search(r"https://[^\s,)]+", name)
            short = re.sub(r"\s*\(.*", "", name) if own else name
            m = re.match(r"https://(?:huggingface\.co|github\.com)/([^/]+)/([^/]+)", source)
            r = out.setdefault(key, {"key": key, "name": m[2] if m else x.get("name", p), "maker": m[1] if m else "", "license": "" if special("", True) == plain else short, "link": own[0] if own else PAGES.get(name.lower(), source), "plain": plain, "source": source, "bytes": 0})
            r["bytes"] += sum(f["bytes"] - self.loaded(self.folder(p, x, d), f) for f in x.get("files", []))
        return [{**{k: v for k, v in r.items() if k != "bytes"}, "size": gb(r["bytes"])} for r in out.values()]

    @staticmethod
    def asked(asks):
        return {"ok": False, "terms": asks, "error": "Before this download there is a license to know about: %s. Open Add features to read it and go on." % ", ".join(sorted({t["license"] or "no clear license" for t in asks}))}

    def agree(self, asks):
        self.change(lambda d: d["agreed"].update({t["key"]: int(time.time()) for t in asks}))

    def has(self, kind):
        """Asked for in a chat ("pictures", "voice", "search" ...): is it here, and if not, what can be added for it?"""
        d = self.state(); hurt = [i for i, on in d["on"].items() if kind in (self.feature(i, d) or {}).get("gives", []) and self.lost(on, d)]          # there, but a file of it is gone: it would only stop in the middle
        if self.h.tool(kind) and not hurt:
            return {"here": True}
        end = time.monotonic() + 5                       # what suits this PC is said before the download, so its look is waited for
        while self.pc is None and self.looking and time.monotonic() < end:
            time.sleep(0.1)
        rows = [r for r in self.view()["rows"] if kind in self.feature(r["id"]).get("gives", []) and (not hurt or r["id"] in hurt)]
        if any(r["state"] in ("on", "here") for r in rows):
            return {"here": True}
        rows.sort(key=lambda r: 2 + (r["runs"] == "slower") / 2 if r["new"] and r["runs"] != "big" else {"well": 0, "": 0, "slower": 1, "big": 3}[r["runs"]])
        r = rows[0] if rows else None
        if not r:
            return {"here": False, "offer": None}
        d, f = self.state(), self.feature(r["id"])
        k = self.which(f, d["wish"].get(r["id"]) or d["on"].get(r["id"]), d)
        k = self.way(f, d)[0] if k is None and self.pc else k
        return {"here": False, "offer": {**{k: r.get(k) for k in ("id", "name", "size", "time", "short", "runs", "new", "why", "state", "say")}, "private": any(NOT_WORK.search(p["license"]) for p in r["parts"]), "terms": self.terms(f["ways"] if k is None else [f["ways"][k]], d, False)}}

    # ---------------- the person's own chat models
    def pick(self, repo, one=None):
        """The page of a model. One with nothing to add is shown as well (Shown); only a page that can't be read is an error."""
        self.looked()
        d = hub("models/" + repo, blobs="true")
        try:
            return self.pick_(repo, one, d)
        except Shown:
            raise
        except get.Offline:
            raise
        except get.Fail as e:
            fs = [{"file": str(s.get("rfilename", "")), "size": gb(s["size"]) if s.get("size") else ""} for s in sorted(d.get("siblings") or [], key=lambda s: -(s.get("size") or 0)) if not re.search(r"(^|/)\.git|(?i:readme|license|\.(?:md|png|jpe?g|gif|webp|txt)$)", str(s.get("rfilename", "")))]
            raise Shown(str(e), {"repo": repo, "name": repo.split("/")[1], "license": licence(d) or "not stated", "source": "%s/%s" % (HUB, repo), "uncensored": bool(FREE.search(repo)), "files": fs[:40], "more": max(0, len(fs) - 40)}) from e

    def pick_(self, repo, one, d):
        """Everything worth knowing before the download: sizes that suit this PC, measured from the file's own numbers."""
        sets, readers = choices(d.get("siblings") or [])
        half = halves(d.get("siblings") or [])
        if not sets and half:                            # said plainly, and whole from our own list when it is there
            known = {f.get("sha256"): p for p, x in self.list["parts"].items() for f in x.get("files", [])}
            ours = next((f["name"] for x in half if x[3] in known for f in self.list["features"] if not f.get("old") and any(known[x[3]] in w["parts"] for w in f["ways"])), None)
            raise get.Fail("This page only has a part of the model (part %d of %d). The rest lies somewhere else. %s" % (half[0][1], half[0][2], "KryoSuite's own list has all of it: %s." % ours if ours else "Search for the name and look for a page that has every part."))
        if (one and gguf.DRAFTER.search(one.rsplit("/", 1)[-1])) or not sets and any(s.get("rfilename", "").lower().endswith(".gguf") and gguf.DRAFTER.search(s["rfilename"].rsplit("/", 1)[-1]) for s in d.get("siblings") or []):
            raise get.Fail(gguf.IS_DRAFTER)
        if not sets:
            rows = hits(hub("models", filter=["gguf", "base_model:quantized:" + repo], sort="downloads", direction="-1", limit="20"))
            if rows:
                return {"repo": repo, "others": rows}
            raise get.Fail("This one is made for another program: there is no model file KryoSuite can use on that page. It needs files that end in .gguf. Search for the name and look for one with GGUF in it.")
        if d.get("gated"):
            raise get.Fail("The maker only gives this model to people who sign in. KryoSuite uses no accounts: download it with your browser, then choose \"A file on this PC\".")
        name, commit, base = repo.split("/")[1], d["sha"], None
        has = lambda c: one in [f["path"] for f in c["files"]]
        for _ in range(5):                               # a page can have more than models: a file that isn't one is left out, and the next one is asked
            mid = next((c for c in sets if one and has(c)), None) or min(sets, key=lambda c: (not c["quant"], "/" in c["key"], len(c["files"]) > 1, abs(c["bytes"] - 6 * 2 ** 30)))
            m = peek_all(lambda p: "%s/%s/resolve/%s/%s" % (HUB, repo, commit, urllib.parse.quote(p)), mid["files"]) if len(mid["files"]) < 5 else None
            what = gguf.role({**m, "path": mid["files"][0]["file"]}) if m else "chat"
            doubt = what == "other" and unsure({**m, "path": mid["files"][0]["file"]})
            if what == "chat" or doubt:
                break
            sets = [c for c in sets if c is not mid]
            if not sets or one and has(mid):
                break
        if what == "helper":
            raise get.Fail(gguf.IS_DRAFTER)
        if what != "chat" and not doubt:
            t = str(m["facts"].get("general.type", "")).lower()
            raise get.Fail("This page only has a small change for a model, not the model itself. Search for the name and look for a page that has all of it." if t == "adapter" else "This page only has a part of a model (its word table). Search for the name and look for a page that has all of it." if len(m["tensors"]) < 3 else "This one isn't a chat model, so it can't answer." + (" %s: you can add these under Add features." % self.later() if self.later() else ""))
        if m:
            base = numbers(m)
            sets = [c for c in sets if c is mid or c["quant"] or c["bytes"] > m["bytes"] * .08]
        rd = readers[0] if readers else None
        for c in sets:
            c["numbers"] = scaled(base, c["bytes"]) if base else guess(c["bytes"], name, (d.get("gguf") or {}).get("context_length"))
            c["plan"] = rules.plan(rules.roomy(self.pc), shape_of(c["numbers"]), rd["bytes"] if rd else 0)
        top = lambda c: c["key"].count("/") and any(x["quant"] == c["quant"] and "/" not in x["key"] for x in sets)          # the same size once more in a folder, mostly an older one
        plain = [c for c in sets if not re.search(r"F16|F32", c["quant"]) and not top(c)] or sets
        runs = [c for c in plain if c["plan"]["fit"] != "no"]
        mine, why = next((c for c in sets if one and has(c)), None), ""
        best, why = (mine, "You chose this file yourself.") if mine else advise(runs)
        best = best or plain[0]
        self.picks[repo] = {"commit": commit, "sets": sets, "reader": rd, "license": licence(d) or "not stated", "name": name}
        free = pc.free_bytes(self.base({"models": True}, self.state().get("drive", self.h.drive()) or ""))
        extra = rd["bytes"] if rd else 0
        kind = lambda p: "well" if p["good"] else "slower" if p["fit"] != "no" else "big"
        return {"repo": repo, "name": name, "license": self.picks[repo]["license"], "source": "%s/%s" % (HUB, repo), "uncensored": bool(FREE.search(repo)), "pictures": bool(rd), "unsure": UNSURE if doubt else "", "measured": bool(base), "best": best["key"], "best_why": why,
                "sizes": [{"key": c["key"], "quant": c["quant"] + (", table " + c["table"] if c.get("table") else ", in the folder " + c["key"].rsplit("/", 1)[0] if "/" in c["key"] and sum(x["quant"] == c["quant"] for x in sets) > 1 else ""), "size": gb(c["bytes"] + extra), "bytes": c["bytes"] + extra, "file": c["files"][0]["file"], **self.needs(c["plan"], c["bytes"] + extra), "room": c["bytes"] + extra + get.SPARE <= free, **dict(zip(("fit", "fit_why"), light(c["plan"], c["bytes"] + extra, self.pc))), "runs": kind(c["plan"]), "why": c["plan"]["why"] if c["plan"]["fit"] != "no" else "Made for a PC with more memory. You can still add it and see."} for c in sets]}

    def needs(self, p, size):
        """what this size takes here, in MB, and how quick it will be. Worked out, not measured."""
        if p["fit"] == "no":
            return {"card_mb": 0, "ram_mb": 0, "pace": 0}
        room = sum(max(0, c["mb"] - rules.leave_mb(c, self.pc.get("engine_runs"))) for c in rules.engine_cards(self.pc)) if p["fit"] != "processor" else 0
        whole = size / 2 ** 20 + 500
        return {"card_mb": round(min(room, whole)), "ram_mb": round(p["ram_mb"]), "pace": round(p["speed"] or 0, 1)}

    def own_state(self, repo, key):
        """{"id", "again": here or coming} when this very file is on this PC or on its way, else None."""
        return self._state_of(own_id(repo, key), self.state())

    def known(self, rows):
        """a search shows at once what is on this PC already or on its way, with its size."""
        d = self.state()
        for r in rows:
            r["mine"] = []
            for i, f in d["mine"].items():
                if any(str(p.get("source") or "") == "%s/%s" % (HUB, r["id"]) for p in (f.get("parts") or {}).values()):
                    was = self._state_of(i, d)
                    if was:
                        q = re.search(r"\(([^()]+)\)$", str((f.get("feature") or f).get("name") or "")); r["mine"].append({"again": was["again"], "size": q.group(1) if q else ""})
        return rows

    def _state_of(self, i, d):
        with self.lock:
            coming = ("add", i) in self.queue or bool(self.job and (self.job["kind"], self.job["id"]) == ("add", i) and not self.halt.is_set())
        on = d["on"].get(i)
        return {"id": i, "again": "coming"} if coming else {"id": i, "again": "here"} if on and not d["wish"].get(i) and not self.lost(on, d) else None

    def own(self, repo, key, agree=False):
        k = self.picks.get(repo)
        c = k and next((c for c in k["sets"] if c["key"] == key), None)
        if not c:
            raise get.Fail("Please choose the model once more.")
        fs = [{"file": f["file"], "url": "%s/%s/resolve/%s/%s" % (HUB, repo, k["commit"], urllib.parse.quote(f["path"])), "bytes": f["bytes"], "sha256": f["sha256"]} for f in c["files"] + [k["reader"]] * bool(k["reader"])]
        name = re.sub(r"[-_ ]*GGUF$", "", k["name"], flags=re.I)
        if not agree:                                    # asked before the model is put on the list: Cancel leaves nothing behind
            d = self.state()
            d["mine"]["?"] = {"parts": {"?": {"name": name, "source": "%s/%s" % (HUB, repo), "license": k["license"], "models": True, "files": fs}}}
            asks = self.terms([{"parts": ["?"]}], d, True)
            if asks:
                return self.asked(asks)
        return self.mine(own_id(repo, key), name + (" (%s)" % c["quant"] if c["quant"] else ""),
                         {"name": name, "source": "%s/%s" % (HUB, repo), "license": k["license"], "models": True, "files": fs}, c["numbers"], bool(FREE.search(repo)), re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "model", agree)

    def local(self, p):
        """A file on this PC: used where it is, never copied, never removed."""
        p = os.path.abspath(p)
        if not p.lower().endswith(".gguf") or not os.path.isfile(p):
            raise get.Fail("KryoSuite needs a chat model file that ends in .gguf.")
        first = gguf.parts(p)[0]
        try:
            m = gguf.read(first)
        except gguf.Broken as e:
            raise get.Fail("This file can't be used: %s." % e) from e
        if gguf.role(m) == "helper":
            raise get.Fail(gguf.IS_DRAFTER)
        if gguf.role(m) != "chat" and not unsure(m):     # unsure: it is tried, and the person is told
            raise get.Fail("This one isn't a chat model, so it can't answer.")
        d, readers = os.path.dirname(first), []
        for f in os.listdir(d):
            if f.lower().endswith(".gguf") and "mmproj" in f.lower():
                try:
                    readers.append(gguf.read(os.path.join(d, f)))
                except (gguf.Broken, OSError):
                    pass
        r = find.reader_for(m, readers)
        fs = [{"file": os.path.basename(x), "bytes": os.path.getsize(x), "sha256": ""} for x in m["files"] + ([r["path"]] if r else [])]
        return self.mine("own-" + hashlib.sha256(os.path.normcase(first).encode()).hexdigest()[:10], gguf.name_of(m),
                         {"name": gguf.name_of(m), "source": "", "license": str(m["facts"].get("general.license") or "not stated in the file"), "models": True, "files": fs, "path": d}, numbers(m), bool(FREE.search(first)), "file")

    def mine(self, i, name, part, nums, free, slug, agree=False):
        p = "%s-%s" % (slug[:40], i[4:])
        f = {"id": i, "group": "Your own models", "name": name, "what": "A model you chose yourself. Not tested with KryoSuite.", "uncensored": free, "ways": [{"details": part.get("path", ""), "numbers": nums, "parts": [p], "test": {"kind": "chat"}}]}
        self.change(lambda d: d["mine"].setdefault(i, {"feature": f, "parts": {p: part}}))
        self._act("add", {"id": i, "agree": agree})
        return i

    # ---------------- the whole kit by itself: engine, model, way of working and settings, tried together
    def kit_now(self):
        """How it is, before a kit changes anything."""
        u = self.h.usual() or {}
        return {"engine": self.h.engine_exe() or "", "model": u.get("model") or "", "harness": u.get("harness") or "", "ini": conf.ini(self.h.models_ini()), "on": self.state()["on"], "wish": self.state()["wish"]}

    def kit_put(self, was):
        """Brings that back. Only models that lie in KryoSuite's own places leave the list: what the person entered meanwhile stays. Downloaded files stay, too."""
        self.h.free()
        if "ini" in was:
            p, d = self.h.models_ini(), self.state()
            ours = [self.real(x) for x in d["where"].values()] + [self.real(x) for k, on in d["on"].items() if on != was.get("on", {}).get(k) for x in on["parts"].values()]
            for name, lines in conf.ini(p).items():
                if lines != was["ini"].get(name) and any(inside(lines.get("model") or "?", x) for x in ours):
                    conf.put_model(p, name, was["ini"].get(name))
        if "on" in was:
            self.change(lambda d: d.update(on=was["on"], wish=was.get("wish") or {}))
        if was.get("engine") and os.path.normcase(was["engine"]) != os.path.normcase(self.h.engine_exe() or ""):
            self.h.set_engine(was["engine"])
            self.engine = None
        self.h.reload()
        self.h.use({k: was[k] for k in ("model", "harness") if k in was})
        self.h.changed()

    def kit_how(self, asked="", ctx=0):
        """The way of working for a kit, by what each can do and what it did here before."""
        proven = {}
        for k in self.kits.read()["kits"]:
            if k["state"] == "good" or k["state"] == "bad" and k.get("step") == "way of working" and k.get("final"):
                proven[k["kit"].get("harness")] = k["state"]
        return kit.ways(self.h.ways(), asked, proven, ctx)

    def kit_list(self, d=None, asked=""):
        """The kits for this PC, best first: reliable and quick before big. Each is a whole: what is missing of it comes along."""
        d = d or self.state()
        rows = [self.row(f, d, False, {}, (None, [])) for f in self.list["features"] if f.get("ready", True) and not f.get("old")]
        chats = self.chats(rows, d)
        runs = [i for i in chats if next(r for r in rows if r["id"] == i)["runs"] in ("well", "slower") and not self.feature(i, d).get("narrow")]
        how = self.kit_how(asked)["fits"]
        return [{"engine": self.kit_engine(d), "model": i, "harness": how[0]["id"]} for i in runs] if how else []

    def kit_engine(self, d):
        """The engine is taken as it is when there is one; otherwise the first one of the list that is for this PC."""
        if self.h.engine_exe() and os.path.isfile(self.h.engine_exe()):
            return "here"
        kinds = ["nvidia"] if self.pc["cards"] else ["vulkan", "processor"] if pc.other_card(self.pc) else ["processor"]
        return next(("engine-" + k for k in kinds if "engine-" + k in self.motors), "")

    def kit_ways(self, i, d):
        f = self.feature(i, d)
        k = self.which(f, d["wish"].get(i) or d["on"].get(i), d)
        return f["ways"][self.way(f, d)[0] if k is None else k]

    def kit_terms(self, one, d):
        return self.terms([self.kit_ways(x, d) for x in (one["engine"], one["model"]) if x and x != "here"], d, False)

    def kit_offer(self):
        """One suggestion in one line: what, how big, how long, licence. None = nothing suits, or this PC isn't known yet."""
        if self.pc is None:
            return None
        d = self.state()
        one = next(iter(self.kit_list(d)), None)
        if not one:
            return None
        ids = [x for x in (one["model"], one["engine"]) if x and x != "here"]
        rows = [self.row(self.feature(x, d), d, False, self.models(), (None, [])) for x in ids]
        last = next((k for k in reversed(self.kits.read()["kits"]) if k["state"] in ("good", "bad", "stopped")), None)
        how = self.kit_how()
        way = {"id": one["harness"], "name": how["fits"][0]["label"], "say": how["say"], "all": [{"id": x["id"], "name": x["label"], "why": x["why"]} for x in how["fits"] + how["out"]]}
        return {"way": way, "name": rows[0]["name"], "with": [r["name"] for r in rows[1:]], "size": " + ".join(r["size"] for r in rows if r.get("size")), "time": rows[0].get("time") or "", "runs": rows[0]["runs"], "short": next((r["short"] for r in rows if r.get("short")), ""),
                "licenses": sorted({p["license"] for r in rows for p in r.get("parts") or [] if p.get("license")}), "here": all(x in d["on"] for x in ids), "last": last and {"state": last["state"], "why": last["why"], "said": last["facts"].get("said") or "", "name": (self.feature(last["kit"]["model"], d) or {}).get("name") or last["kit"]["model"] or "", "back": last["id"] == self.kits.read()["use"], "undo": bool(last.get("before"))}}

    def kit_steps(self, one):
        """The steps of one kit. Every one of them may fail: then all is as before."""
        def engine():
            if one["engine"] and one["engine"] != "here":
                self.add(one["engine"])
            if not self.h.engine_exe() or not os.path.isfile(self.h.engine_exe()):
                raise get.Fail("There is no engine for this PC on the list.")
            return {"build": (self.engine or {}).get("build")}

        def model():
            on = self.state()["on"].get(one["model"])
            if not on or self.lost(on, self.state()):
                self.add(one["model"])
            return {"said": self.state()["on"][one["model"]].get("said") or "", "name": self.state()["on"][one["model"]].get("model") or ""}

        def job():
            """The first job was done while it was tried: talking alone isn't enough for the everyday model."""
            on = self.state()["on"][one["model"]]
            m = conf.ini(self.h.models_ini()).get(on.get("model") or "", {}).get("model")
            if not m or not firstjob.everyday(os.path.join(self.h.data(), "model_facts.json"), m):
                raise get.Fail("It answers, but it couldn\u2019t use tools in its first job, so it isn\u2019t made the everyday model.")
            return {}

        def way():
            """KryoSuite's own was tried with the model's first job. Another one does a short real job itself: that the model works alone says nothing about both together."""
            h, name = self.h.ways().get(one["harness"]), self.state()["on"][one["model"]]["model"]
            if not h:
                raise kit.Give("That way of working isn't on this PC any more.")
            try:
                ctx = int(conf.ini(self.h.models_ini()).get(name, {}).get("ctx-size") or 0)
            except ValueError:
                ctx = 0
            why = kit.room(h, ctx)
            if why:
                raise get.Fail("%s doesn't fit with this model: %s." % (h["label"], why))
            if h.get("job") is False:
                return {}
            self.tell("Trying %s with a short job" % h["label"])
            why = self.h.way_job(one["harness"], name, self.halt.is_set)
            if self.halt.is_set():
                raise kit.Stop("Stopped. Everything is as it was before.")
            if why:
                raise kit.Give("%s: %s" % (h["label"], why))
            return {"way": h["label"]}

        def use():
            self.h.use({"model": self.state()["on"][one["model"]]["model"], "harness": one["harness"]})
            return {}
        return [("engine", engine), ("model", model), ("first job", job), ("way of working", way), ("use", use)]

    def kit(self):
        """The worker's part of the one button."""
        self.looked()
        self.change(lambda d: d.pop("kit_said", None))
        d = self.state()
        ks = [x for x in self.kit_list(d, self.kit_asked) if not self.kit_terms(x, d)]          # a licence nobody has read is never taken along silently
        if not ks:
            raise get.Fail("None of the models on the list runs on this PC.")
        r, failed = self.kits.first_good(ks, self.kit_steps, self.halt.is_set, self.tell, again=self.kit_again)
        if self.halt.is_set():
            raise get.Stop
        if not r:
            raise get.Fail("None of them worked here, so everything is as it was before. " + (failed[-1]["why"] if failed else ""))

    # ---------------- the worker: one thing after the other
    def start(self, kind, i):
        with self.lock:
            if (kind, i) in self.queue or self.job and (self.job["kind"], self.job["id"]) == (kind, i) and not self.halt.is_set():
                return
            self.queue.append((kind, i))
            if self.job is None:
                self.job = {"kind": "", "id": "", "text": "", "done": 0, "total": 0}
                threading.Thread(target=self.work, daemon=True).start()

    def tell(self, text=None, done=0, total=0, pace=0):
        with self.lock:
            if self.job:
                self.job.update(text=self.job["text"] if text is None else text, done=done or 0, total=total or 0, pace=pace or 0)

    # ---------------- every download in one list. Add features, the button at the top, the Jobs tab and the model list all draw this one; nobody keeps a second book
    def loads(self, d=None):
        """[{id, name, state: running|waiting|paused|failed|done, done, total, pace, left, text, at, model, seen}], running first, finished ones newest first."""
        with self.lock:                                  # the job first, as in view(): it writes its notes and ends after that
            job, waits = dict(self.job) if self.job else None, [q for q in self.queue if q[0] in ("add", "kit")]
        d, out, used = d or self.state(), [], set()
        name = lambda i: "Everything for this PC" if i == "kit" else (self.feature(i, d) or {}).get("name") or i
        if job and job["kind"] in ("add", "kit") and job["id"]:
            left = (job["total"] - job["done"]) / job["pace"] if job.get("pace") and job["total"] else None
            whole = self.to_come(job["id"], d)[1] if job["kind"] == "add" and job["total"] else 0
            if whole > job["total"]:          # gone on after a pause: the bar starts where it stood, not at nothing
                job.update(done=whole - job["total"] + job["done"], total=whole)
            out.append({"id": job["id"], "name": name(job["id"]), "state": "running", "done": job["done"], "total": job["total"], "pace": job.get("pace") or 0, "left": left and round(left), "text": job["text"], "pausing": self.halt.is_set(), "kit": job["kind"] == "kit"})
            used.add(job["id"])
        for kind, i in waits:
            if i not in used:
                used.add(i); out.append({"id": i, "name": name(i), "state": "waiting", "total": self.to_come(i, d)[0], "done": 0, "text": "Starts when %s is done." % out[0]["name"] if out else "Waiting for its turn.", "kit": kind == "kit"})
        for i, x in d["wish"].items():
            if i not in used and self.feature(i, d):
                left, whole = self.to_come(i, d)
                used.add(i); out.append({"id": i, "name": name(i), "state": "failed" if x.get("why") else "paused", "total": whole, "done": max(0, whole - left), "text": x.get("why") or "Paused. What has arrived is kept."})
        for r in reversed(d.get("loads") or []):
            if isinstance(r, dict) and r.get("id") not in used:
                out.append({**r, "state": "done", "here": r.get("id") in d["on"]})
        for r in out:          # a chat model stands in the model list while it is still on its way
            f = self.feature(r["id"], d) or {}
            r["gives"] = f.get("gives") or []
            r["chat"] = any((w.get("test") or {}).get("kind") == "chat" for w in f.get("ways") or [])
        return out

    def to_come(self, i, d):
        """(bytes still to come, all bytes) of one wish"""
        try:
            f = self.feature(i, d); k = self.which(f, d["wish"].get(i), d); w = f["ways"][self.way(f, d)[0] if k is None else k]
            whole = sum(x["bytes"] for p in self.parts_for(w, d) for part in [self.part(p, d)] if not (part.get("ship") or part.get("path")) for x in part.get("files", []))
            return min(whole, self.cost(w, d)[0]), whole
        except (KeyError, TypeError, ValueError, AttributeError, OSError):
            return 0, 0

    def came(self, i):
        """Finished: kept in the list until the person has seen it, and after that as a record (the last 40)."""
        d = self.state()
        size = self.to_come(i, {**d, "wish": {**d["wish"], i: d["on"].get(i) or {}}})[1]

        def do(d):
            r = {"id": i, "name": (self.feature(i, d) or {}).get("name") or i, "bytes": size, "at": int(time.time()), "model": (d["on"].get(i) or {}).get("model") or "", "seen": False}
            d["loads"] = ([x for x in d.get("loads") or [] if isinstance(x, dict) and x.get("id") != i] + [r])[-40:]
        self.change(do)

    def work(self):
        awake = ctypes.windll.kernel32.SetThreadExecutionState
        awake(0x80000001)                                # the PC doesn't fall asleep meanwhile; ends with this thread
        while True:
            with self.lock:
                if not self.queue:
                    self.job = None
                    break
                kind, i = self.queue.pop(0)
                self.halt.clear()
                self.job = {"kind": kind, "id": i, "text": "Getting ready", "done": 0, "total": 0}
            why = None
            try:
                turn = Turn(os.path.join(self.h.data(), "run", "features.lock"))
                for n in range(30):                      # a page that only looks holds it for a blink
                    try:
                        turn.__enter__()
                        break
                    except Taken:
                        if n == 29:
                            raise
                        time.sleep(0.1)
                try:
                    self.kit() if kind == "kit" else (self.add if kind == "add" else self.remove)(i)
                    if kind == "add" and i in self.state()["on"]:
                        try:
                            self.came(i)
                        except (OSError, ValueError, conf.Busy) as e:          # the list is only a help: what was added stays added
                            self.log(i, "not noted in the list of downloads: %s" % type(e).__name__)
                        self.h.done((self.feature(i) or {}).get("name") or "It", bool(self.state()["on"][i].get("model")))
                finally:
                    turn.__exit__(None, None, None)
            except get.Stop:
                pass                                     # paused: what has arrived stays
            except Taken:
                why = "KryoSuite's other window is adding something right now. Try again when it is done."
            except get.Fail as e:
                why = str(e)
                self.log(i, why); self.problem("download stopped", "download", e, why)
            except Exception as e:
                self.problem("feature stays off", "install", e)
                why = "The drive is full. Make some room and try again: it goes on where it stopped." if full(e) else str(e) if isinstance(e, conf.Busy) else "Something went wrong with this feature. Everything else works as before."
                self.log(i, "%s: %s" % (type(e).__name__, e))
            if why:
                def remember(d, kind=kind, i=i, why=why):
                    if kind == "kit":
                        d["kit_said"] = why
                    elif kind == "add":
                        d["wish"][i] = {**(d["wish"].get(i) or {}), "why": why}
                    elif i in d["on"]:
                        d["on"][i]["said"] = why
                try:
                    self.change(remember)
                except OSError:
                    pass
        awake(0x80000000)

    def problem(self, code, step, e, said=""):
        """Into the one list of problems (home\\problems.py). In the first setup that list isn't there yet: its own window has the Report button."""
        p = sys.modules.get("problems")
        if p:
            p.note(code, "add", step, exc=e, said=said)

    def log(self, i, text):
        """For helpers: stays on this PC."""
        try:
            p = os.path.join(self.h.data(), "logs", "features.txt")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "a", encoding="utf-8") as f:
                f.write("%s  %s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), i, text))
        except OSError:
            pass

    def stop(self):
        if self.halt.is_set():
            raise get.Stop

    def places(self, i, at, out=None):
        """(fills {part:x}, {work} ... into a text, this feature's own folder)"""
        work = os.path.join(self.h.data(), "features", i)

        def put(t):
            t = re.sub(r"\{part:([^}]+)\}", lambda m: slashes(at[m[1]]), t)
            for k, v in (("{work}", work), ("{out}", out), ("{app}", self.h.home()), ("{root}", self.h.root())):
                t = t.replace(k, slashes(v or ""))
            return t
        return put, work

    def looked(self):
        """Waits until this PC is known."""
        if self.pc is None and not self.looking:         # the look went wrong: once more
            self.look()
        while self.pc is None and self.looking:
            self.stop()
            time.sleep(0.1)
        if self.pc is None:
            raise get.Fail("KryoSuite couldn't look at this PC. Please try again.")

    def seen(self, w, d):
        """Waits for the search on this PC while a file of this feature may still turn up: nothing is fetched that is here already."""
        end = time.monotonic() + 60                      # a drive that doesn't answer holds nobody up for longer
        lost = lambda x: not x.get("same_as") and any(f.get("unpack") or f.get("convert") for f in x.get("files", []))       # packed files are never found, so nobody waits for them
        while self.looking and time.monotonic() < end and any(not (x.get("ship") or x.get("path") or lost(x) or self.ready(p, x, d) or self.found(x)) for p, x in ((p, self.part(p, d)) for p in w["parts"])):
            self.tell("Looking for files that are on this PC already")
            self.stop()
            time.sleep(0.1)

    def add(self, i):
        if self.pc is None:
            self.tell("One moment, then it starts")
            self.looked()
        d = self.state()
        f = self.feature(i, d)
        k = self.which(f, d["wish"].get(i), d)
        k = self.way(f, d)[0] if k is None else k
        w, note = f["ways"][k], self.want(f, k)
        if {**(d["wish"].get(i) or {}), **note} != d["wish"].get(i):
            self.change(lambda d: d["wish"].__setitem__(i, {**(d["wish"].get(i) or {}), **note}))
            d = self.state()
        ps = self.parts_for(w, d)
        self.seen({**w, "parts": ps}, d)
        load, _ = self.cost(w, d)
        room = {}                                        # drive by drive: parts begun earlier may lie on another one
        for p in ps:
            part = self.part(p, d)
            if part.get("ship") or part.get("path") or self.ready(p, part, d) or self.found(part):
                continue
            q = self.folder(p, part, d)
            x = room.setdefault(os.path.splitdrive(q)[0].upper(), [pc.free_bytes(q), get.SPARE])
            x[1] += sum(y["bytes"] - self.loaded(q, y) for y in part["files"]) + part.get("unpacked_bytes", 0)
        for k, (has, need) in room.items():
            if need > has:
                raise get.Fail("Drive %s is too full: %s more are needed. Make some room and try again, or choose another drive." % (k.strip(":"), gb(need - has)))
        at, own, before, t0 = {}, {}, 0, [None]
        for p in ps:
            try:
                at[p], own[p], before = self.bring(p, self.part(p, d), before, load, t0)
            except (get.Fail, OSError) as e:
                if p != w.get("helper"):
                    raise
                self.stop()
                self.log(i, "the speed helper stays out: %s" % e)      # the model works without it, too
        self.stop()
        said, extra = self.switch(i, w, self.state(), at)
        sw = w.get("switch") or {}
        put, _ = self.places(i, at)

        def do(d):
            d["on"][i] = {"way": f["ways"].index(w), "parts": {p: self.keep(q) for p, q in at.items()}, "own": [p for p in at if own[p]], "tools": {k: self.keep(os.path.normpath(put(v))) for k, v in sw.get("tools", {}).items()},
                          "set": {k: self.keep(os.path.normpath(put(v))) if isinstance(v, str) and "{" in v else v for k, v in sw.get("set", {}).items()}, "said": said, "since": time.strftime("%Y-%m-%d"), **extra}
            d["wish"].pop(i, None)
        self.change(do)
        self.h.changed()

    def bring(self, i, part, before, total, t0):
        """One part onto this PC -> (its folder, ours?, bytes fetched so far)"""
        d = self.state()
        have = self.ready(i, part, d)
        if have:
            return have, not part.get("ship") and not part.get("path"), before
        if part.get("ship"):
            raise get.Fail("A part of KryoSuite is missing. Double-click the setup file again and choose Repair.")
        if part.get("path"):
            raise get.Fail("The file isn't there any more: %s" % part["path"])
        near = self.found(part)
        if near:                                         # here already: only used when it is exactly the published file
            rows = [(f, os.path.normpath(f["file"])) for f in part["same_as"]] if part.get("same_as") else [(f, below(f)) for f in part["files"]]
            self.tell("Checking what is on this PC already")
            if all(get._sum(os.path.join(near, r), self.halt.is_set).hexdigest() == f["sha256"] for f, r in rows) and all(os.path.exists(os.path.join(near, m)) for m in part.get("must_have", [])):
                return near, False, before
            for v in self.near.values():                 # something else with the same name and size: left alone
                v[:] = [q for q in v if not inside(q, near)]
            return self.bring(i, part, before, total + sum(f["bytes"] for f in part["files"]), t0)
        dest, k = self.folder(i, part, d), self.key(i, part)
        if len(dest) + 1 + part.get("longest", 0) > LONG:
            raise get.Fail("The folder has too long a name for this feature. Choose another drive.")
        q = pc.free_bytes(dest)
        if sum(f["bytes"] - self.loaded(dest, f) for f in part["files"]) + part.get("unpacked_bytes", 0) + get.SPARE > q:
            raise get.Fail("Drive %s is too full. Make some room and try again, or choose another drive." % os.path.splitdrive(dest)[0].strip(":"))
        if any(get._link(p) for p in (dest, dest + ".new", dest + ".load")):
            raise get.Fail("A folder KryoSuite needs is a link to another place, so it wasn't touched. Remove the link and try again.")
        if os.path.isdir(dest) and note(dest) is None and _files(dest):
            raise get.Fail("There is already something else in %s. It wasn't touched. Move it away and try again." % dest)
        self.change(lambda d: d["where"].__setitem__(k, self.keep(dest)))         # from now on it stays there, whichever drive is chosen later
        load, new, got, self.pace = dest + ".load", dest + ".new", [], get.Pace()
        os.makedirs(load, exist_ok=True)
        if note(dest) is not None:                       # only what is gone is fetched: the good ones go along, when they are still what was published
            for f in part["files"]:
                a, b = os.path.join(dest, below(f)), os.path.join(load, below(f))
                if not f.get("unpack") and self.same(a, f["bytes"]) and not os.path.exists(b) and get._sum(a, self.halt.is_set).hexdigest() == f["sha256"]:
                    os.makedirs(os.path.dirname(b), exist_ok=True); get.move(a, b)
        for f in part["files"]:
            start = self.loaded(dest, f)

            def tell(done, before=before, start=start):
                now = time.time()
                t0[0] = t0[0] or now
                came, s = before + max(0, done - start), now - t0[0]
                self.pace.add(came, now)
                fast = self.pace.speed() or self.speed
                if s > 4 and came > 0 and (total > 100 << 20 or self.speed is None or came / s > self.speed):      # many tiny files say nothing about the line
                    self.speed = came / s
                self.tell("Downloading: %s of %s%s" % (gb(min(came, total)), gb(total), ", %s, %s to go" % (get.pace(fast), took(max(0, total - came) / fast)) if fast and s > 4 else ""), came, total, fast if s > 4 else 0)
            tell(start)
            got.append((f, get.fetch(f, os.path.dirname(os.path.join(load, below(f))), tell, self.halt.is_set, word=lambda t: self.tell(t))))
            before += f["bytes"] - start
            self.line = self.line or before > 100 << 20        # a big download has been seen: now times can be named beforehand
        if self.line and self.speed:
            self.remember(self.speed)
        self.stop()
        self.tell("Putting everything in its place")
        if os.path.isdir(new):                           # a try that was cut off
            self.clear(new)
            if os.path.isdir(new):
                raise get.Fail("There is already something else in %s. It wasn't touched. Move it away and try again." % new)
        os.makedirs(new)
        conf.write(os.path.join(new, NOTE), json.dumps({"about": MARK, "part": i, "ready": False, "files": {}, "coming": self.coming(got)}, ensure_ascii=False))
        room, back = part.get("unpacked_bytes", 0) * 1.05 + (1 << 20), []
        try:
            for f, p in got:
                if f.get("unpack"):
                    room -= unpack(p, f, new, room, self.halt.is_set)
            for f, p in got:
                if not f.get("unpack"):
                    q = os.path.join(new, below(f))
                    os.makedirs(os.path.dirname(q), exist_ok=True)
                    get.move(p, q)
                    back.append((q, p))
            if not all(os.path.exists(os.path.join(new, m)) for m in self.must(part)):
                raise get.Fail("Something is missing in the file that arrived. Please try again.")
            mark(new, i, True)
            if os.path.isdir(dest):
                big = self.short(dest)
                for q in big:                            # a model of ours that was cut short: the whole one has just arrived
                    os.chmod(q, 0o600); os.remove(q)
                was = note(dest) is not None
                take_away(dest)
                if os.path.isdir(dest) and was:          # something in it was changed since: it is kept beside it, nothing is lost
                    k = aside = "%s.before-%s" % (dest, time.strftime("%Y%m%d")); n = 2
                    while os.path.exists(aside):
                        aside, n = "%s-%d" % (k, n), n + 1
                    os.rename(dest, aside)
                    self.log(i, "changed files were kept in " + aside)
                if os.path.isdir(dest):
                    raise get.Fail("There is already something else in %s. It wasn't touched. Move it away and try again." % dest)
            get.move(new, dest)
        except BaseException:
            for q, p in back:                            # plain files go back, so nothing has to be fetched twice
                if os.path.isfile(q) and not os.path.exists(p):
                    get.move(q, p)
            if os.path.isdir(new):
                self.clear(new)
            raise
        for f, p in got:
            if os.path.isfile(p):
                os.remove(p)
        get._empty(load)
        return dest, True, before

    def coming(self, got):
        """The places that will be filled, noted before anything is written: after a cut only these are ours."""
        out = []
        for f, p in got:
            if f.get("unpack"):
                try:
                    with zipfile.ZipFile(p) as z:
                        out += [r for _, r in _entries(z, f)]
                except (zipfile.BadZipFile, NotImplementedError, EOFError):
                    pass                                 # unpack says it
            else:
                out.append(below(f))
        return out

    def clear(self, new):
        """A half filled folder of ours: its note says it isn't finished, and it has a name nobody else uses."""
        n = note(new)
        if n is None or get._link(new):
            return
        if n.get("ready"):
            take_away(new)
        else:
            ours = {os.path.normcase(r) for r in n.get("coming") or []} | {os.path.normcase(NOTE)}
            rows = _files(new)
            stay = [r for r in rows if os.path.normcase(r) not in ours]
            for r in rows:
                if os.path.normcase(r) in ours and not (stay and r == NOTE):
                    os.remove(os.path.join(new, r))
            get._empty(new)

    # ---------------- trying it, switching it on
    def switch(self, i, w, d, at):
        """-> (sentence, what has to be remembered to take it back). Fail = it stays off."""
        t = w.get("test") or {}
        put, work = self.places(i, at)
        for x in w.get("write") or []:
            p = os.path.normpath(put(x["to"]))
            if not inside(p, work):
                raise get.Fail("This feature wants to write somewhere else, so it stays off.")
            conf.write(p, put(x["text"]))
        if t["kind"] == "chat":
            return self.chat(i, w, d, at[w["parts"][0]], at.get(w.get("helper")))
        if t["kind"] == "engine":
            return self.new_engine(at)
        if t["kind"] == "files":
            return "Ready.", {}
        self.wait_for_chat()
        self.h.free()
        self.tell("Trying it once")
        os.makedirs(work, exist_ok=True)
        for again in (0, 1):
            bad = self.try_once(i, t, at, work, again); p = sys.modules.get("problems")
            if not bad:
                if p and again:
                    p.solved("first try failed", "web search" if i == "web-search" else "add")
                return "Ready.", {}
            if p:
                p.note("first try failed", "web search" if i == "web-search" else "add", "try", said="%s: %s" % (i, bad))
            if again or bad in ("memory", "full", "blocked"):
                break
            self.stop()
            self.tell("The first try didn't work. Cleaning up and trying once more")
            self.fresh(work)
            time.sleep(2)
        if bad == "file":                                # the next "Try again" fetches what was unpacked anew, and checks the rest
            for p, q in at.items():
                n = note(q)
                if n and n.get("ready"):
                    conf.write(os.path.join(q, NOTE), json.dumps({**n, "ready": False}, ensure_ascii=False))
        raise get.Fail(trial.NOT[bad])

    def fresh(self, work):
        """Prepared program files of the try. They are made anew; what the person has in this folder is not touched."""
        q = os.path.join(work, "py")
        if os.path.isdir(q) and not get._link(q):
            for d, _, fs in os.walk(q):
                for f in fs:
                    if f.endswith(".pyc"):
                        try:
                            os.remove(os.path.join(d, f))
                        except OSError:
                            pass

    def try_once(self, i, t, at, work, again):
        """-> "" when it works, else the kind of trouble, a word of trial.NOT"""
        with tempfile.TemporaryDirectory(prefix="kryosuite-", ignore_cleanup_errors=True) as out:
            put, _ = self.places(i, at, out)
            run = [put(x) for x in t["run"]]
            run[0] = os.path.normpath(run[0])
            own = os.path.join(out, "tmp"); os.makedirs(own)          # its own place for passing files: a damaged or held one from an earlier run is not met again
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
            env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1", "PYTHONNOUSERSITE": "1", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1", "CUDA_DEVICE_ORDER": "PCI_BUS_ID",
                        "HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9", "NO_PROXY": "127.0.0.1,localhost", "TEMP": own, "TMP": own}, **{k: put(v) for k, v in (t.get("env") or {}).items()})
            log = os.path.join(out, "kryosuite-test.log")

            def tail():
                with open(log, encoding="utf-8", errors="replace") as x:
                    return x.read()[-1500:]
            job, p = trial._job(), None
            try:
                with open(log, "wb") as o:
                    try:
                        p = subprocess.Popen(run, cwd=os.path.normpath(put(t["cwd"])) if t.get("cwd") else out, stdout=o, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, creationflags=0x08000000)
                    except OSError as e:
                        self.log(i, "test: %s" % e)
                        return "blocked" if getattr(e, "winerror", 0) in (5, 225, 1260, 4551) else "file" if getattr(e, "winerror", 0) in (2, 3, 193, 216) else "start"
                    trial.K.AssignProcessToJobObject(job, ctypes.c_void_p(int(p._handle)))
                t0, seen, late = time.time(), 0.0, False; end = t0 + t["seconds"] * (1 + again)
                while p.poll() is None:
                    self.stop()
                    if time.time() > end:
                        now = trial.worked(job)          # a slow PC is no failure: as long as it gets on, it gets more time
                        if now - seen > 0.5 and time.time() - t0 < 20 * t["seconds"]:
                            seen, end = now, time.time() + 60
                            if not late:
                                late = True; self.tell("Trying it once. This PC needs a little longer for it")
                            continue
                        self.log(i, "test: too slow\n" + tail())
                        return "slow"
                    time.sleep(0.1)
                made = os.path.normpath(put(t["makes"])) if t.get("makes") else None
                if p.returncode or made and (not os.path.isfile(made) or os.path.getsize(made) < t.get("makes_bytes", 1)):
                    self.log(i, "test: code %s\n%s" % (p.returncode, tail()))
                    return trial.why_not(tail())
            finally:
                trial.K.CloseHandle(job)                 # ends the test and everything it started
                if p:
                    try:
                        p.wait(10)
                    except subprocess.TimeoutExpired:
                        pass
        return ""

    def wait_for_chat(self):
        """An answer that is being written is never cut off."""
        while self.h.busy():
            self.stop()
            self.tell("Waiting until your answer is finished")
            time.sleep(1)

    def chat(self, i, w, d, folder, beside=None):
        exe = self.h.engine_exe()
        if not exe or not os.path.isfile(exe):
            raise get.Fail("The model is here. KryoSuite still needs its engine: open \"Models and setup\" for that, then try again.")
        part = self.part(w["parts"][0], d)
        path = os.path.join(folder, below(part["files"][0]))
        try:
            m = gguf.read(path)
        except gguf.Broken as e:
            raise get.Fail("This file can't be used: %s." % e) from e
        rd = next((os.path.join(folder, below(f)) for f in part["files"] if "mmproj" in f["file"].lower()), None)
        if not self.engine or self.engine["path"] != exe or not self.engine["switches"]:
            e = trial.about(exe, lambda t: self.tell(t), self.halt.is_set)
            self.stop()
            if not e["ok"]:
                raise get.Fail(e["why"])
            self.engine = {**e, "path": exe}
        self.wait_for_chat()
        self.h.free()
        here = pc.look(self.sim)
        rules.use_engine(here, self.engine)
        here = pc.without_ours(here, rules.engine_cards)
        s, disk = rules.shape(m), None if self.sim else pc.disk_speed(m["files"][-1])
        fast = beside and os.path.join(beside, below(self.part(w["helper"], d)["files"][0]))
        more = os.path.getsize(rd) if rd else 0, disk, path, rd
        usual = rules.plan(rules.roomy(here), s, *more)
        fast = self.with_helper(rules.roomy(here), s, os.path.getsize(fast), fast, *more) if fast else None
        plan = fast or usual
        if plan["fit"] == "no" and "disk" not in plan["why"]:          # wanted all the same: the smallest settings, and the try decides
            plan = rules.plan({**here, "ram_mb": here["ram_mb"] * 4, "ram_busy_mb": 0}, s, 0, disk, path, None)
            if plan["lines"]:
                plan["lines"].update({"ctx-size": str(min(4096, s["train"])), "cache-ram": "0", "load-mode": "mmap"})
        if not plan["lines"]:
            raise get.Fail(plan["why"])
        r = winners.first(plan, path, lambda x: trial.run(exe, x, lambda t, s: self.tell(t), self.halt.is_set, self.port, self.engine["switches"]), lambda t: self.log(i, t))
        if fast and r["kind"] != "stopped" and not (r["ok"] and not r["second"] and r["lines"].get("model-draft")):       # not with the helper, here and now: the usual settings without it, not the small ones
            self.log(i, "without the speed helper: stage %s: %s" % (r["stage"], r["why"] or "; ".join(r.get("failed") or []) or "the engine doesn't know it"))
            r = trial.run(exe, usual["lines"], lambda t, s: self.tell(t), self.halt.is_set, self.port, self.engine["switches"])
        if r["kind"] == "stopped":
            raise get.Stop
        if not r["ok"]:
            self.log(i, "model: stage %s: %s\n%s" % (r["stage"], r["why"], r.get("tail", "")))
            raise get.Fail(r["why"])
        ini = self.h.models_ini()
        have = conf.ini(ini)
        name = next((k for k, v in have.items() if os.path.normcase(v.get("model", "")) == os.path.normcase(path)), None)
        ours = name is None or name == (d["on"].get(i) or {}).get("model")
        name = name or conf.model_id(gguf.name_of(m), have)
        conf.put_model(ini, name, r["lines"])
        self.h.reload()
        firstjob.keep(os.path.join(self.h.data(), "model_facts.json"), path, r, self.engine.get("build"))
        tried = firstjob.words(r.get("can"))
        return "It works. You find it in the list of models.%s%s" % (" It writes about %d words a second." % max(1, round(r["speed"] * 0.75)) if r["speed"] else "", " " + tried if tried else ""), {"model": name if ours else None}

    def new_engine(self, at):
        exe = next((os.path.join(p, r) for p in at.values() for r in _files(p) if os.path.basename(r).lower() == find.SERVER), None)
        if not exe:
            raise get.Fail("Something is missing in the file that arrived. Please try again.")
        try:
            __import__("vc").beside(exe)
        except (ImportError, OSError):
            pass
        for p in at.values():
            n = note(p)
            if n:
                mark(p, n["part"], True)
        e = trial.about(exe, lambda t: self.tell(t), self.halt.is_set)
        self.stop()
        if not e["ok"]:
            raise get.Fail(e["why"])
        if self.pc["cards"] and not rules.engine_cards(self.pc, e):
            raise get.Fail("It works, but it doesn't see your graphics card, so the one you have stays in use.")
        was = self.h.engine_exe()
        self.wait_for_chat()
        self.h.set_engine(exe)
        self.engine = {**e, "path": exe}
        return "Ready.", {"engine_was": was or ""}

    # ---------------- taking it away again
    def parts_here(self):
        """One row for each feature on this PC. bytes = what goes when it is removed: only files of ours that nothing else needs."""
        with self.lock:
            busy = {q[1] for q in self.queue} | ({self.job["id"]} if self.job else set())
        d, out = self.state(), []
        who = {}
        for i, on in d["on"].items():
            for p in on["parts"]:
                who.setdefault(p, []).append(i)
        for i in dict.fromkeys([*d["on"], *d["wish"]]):
            f, on, wish = self.feature(i, d), d["on"].get(i), d["wish"].get(i)
            if not f:
                continue
            own, shared, files, came, foreign = 0, [], [], 0, False
            for p in (on or {}).get("parts", {}):
                part = self.part(p, d)
                if not part or part.get("ship"):
                    continue
                at = self.real(on["parts"][p])
                files += [os.path.basename(below(x)) for x in part.get("files", [])]
                n = note(at) if self.key(p, part) in d["where"] and not part.get("path") else None
                if n is None:                            # found in place, or the person's own file: it never goes
                    foreign = True
                    continue
                try:
                    came = max(came, os.path.getmtime(os.path.join(at, NOTE)))
                except OSError:
                    pass
                others = [x for x in who[p] if x != i] + [k for k, w in d["wish"].items() if k != i and p in (w.get("with") or [])]
                if others:
                    shared += [x for x in others if x not in shared]
                else:
                    own += sum(v[0] for v in n["files"].values())
            k = self.which(f, on or wish, d)
            out.append({"id": i, "name": f["name"], "what": f["what"], "group": f["group"], "uncensored": bool(f.get("uncensored")), "old": bool(f.get("old")), "of": f.get("of") or "", "narrow": bool(f.get("narrow")),
                        "chat": any((w.get("test") or {}).get("kind") == "chat" for w in f["ways"]), "state": "busy" if i in busy else "failed" if (wish or {}).get("why") else "waiting" if wish else "on", "model": (on or {}).get("model") or "",
                        "bytes": own, "shared": [(self.feature(x, d) or {}).get("name", x) for x in shared], "files": files, "came": came, "foreign": foreign,
                        "rec": {"way": k, "mine": d["mine"].get(i)}})
        return out

    def again(self, i, rec):
        """The note of a feature that was removed goes back, so "add" finds the same one in the same size."""
        def do(d):
            m = rec.get("mine")
            if m and i not in d["mine"] and isinstance(m, dict) and (m.get("feature") or {}).get("id") == i:
                d["mine"][i] = m
            f, k = self.feature(i, d), rec.get("way")
            if f and i not in d["wish"] and i not in d["on"] and isinstance(k, int) and 0 <= k < len(f["ways"]):
                d["wish"][i] = self.want(f, k)
        self.change(do)

    def remove(self, i):
        d = self.state()
        f, on = self.feature(i, d), d["on"].get(i)
        self.tell("Removing")

        def whole(f, x, d):
            """The parts a note stands for. A helper that was only begun goes, too. When it isn't known which way it was: those of every way, and what isn't there is passed over."""
            k = self.which(f, x, d)
            return [p for w in (f["ways"] if k is None else [f["ways"][k]]) for p in w["parts"] + ([w["helper"]] if w.get("helper") else [])]
        parts = {p: self.part(p, d) for p in dict.fromkeys(list((on or {}).get("parts", {})) + [p for x in (on, d["wish"].get(i)) if x is not None for p in whole(f, x, d)])}
        folders = [self.real(p) for p in (on or {}).get("parts", {}).values()]
        if on and on.get("model"):
            if any(inside(conf.ini(self.h.models_ini()).get(on["model"], {}).get("model") or "?", p) for p in folders):
                self.wait_for_chat()
                self.h.free()
                conf.put_model(self.h.models_ini(), on["model"], None)
                self.h.reload()
        if i in self.motors and not (on or {}).get("engine_was") and any(inside(self.h.engine_exe() or "?", p) for p in folders):
            raise get.Fail("This engine runs your chat models, so it stays.")
        if on and on.get("engine_was") and any(inside(self.h.engine_exe() or "?", p) for p in folders):
            if not os.path.isfile(on["engine_was"]):
                raise get.Fail("The engine from before isn't there any more, so this one stays.")
            self.wait_for_chat()
            self.h.set_engine(on["engine_was"])
            self.engine = None

        def off(d):                                      # switched off first: whatever happens to the files, nothing points to them any more
            for k in ("on", "wish", "mine"):
                d[k].pop(i, None)
        self.change(off)
        self.h.changed()
        left = self.state()
        used = {p for x in left["on"].values() for p in x["parts"]} | {p for k, x in left["wish"].items() if self.feature(k, left) for p in whole(self.feature(k, left), x, left)}
        stay = []
        for p, part in parts.items():
            if p in used or not part or part.get("ship") or part.get("path"):
                continue
            k = self.key(p, part)
            if k not in left["where"]:                   # found in place: never ours
                continue
            q = self.real(left["where"][k])
            for x in part["files"]:                      # what was still loading, by its exact name
                for y in (os.path.join(q + ".load", below(x)), os.path.join(q + ".load", below(x) + get.PART)):
                    if os.path.isfile(y):
                        os.remove(y)
            if os.path.isdir(q + ".load"):
                get._empty(q + ".load")
            if os.path.isdir(q + ".new"):
                self.clear(q + ".new")
            if os.path.isdir(q) and note(q) is not None:
                end_inside(q)
            if os.path.isdir(q):
                stay += [os.path.join(q, r) for r in take_away(q)]
            self.change(lambda d: d["where"].pop(k, None))
        if stay:
            self.log(i, "left, because KryoSuite didn't put them there: " + "; ".join(stay[:20]))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--check":
        with open(sys.argv[2], encoding="utf-8") as f:
            wrong = check(json.load(f))
        print("\n".join(wrong) or "Everything is in order.")
        sys.exit(bool(wrong))
    print("python more.py --check <file>")
