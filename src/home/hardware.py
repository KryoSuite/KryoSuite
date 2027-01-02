# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# hardware.py - the ONE place for card names, card numbers and "which card" decisions.
# Read from the graphics driver (through home_server.gpus / gpu_info) plus models.ini. Nothing about one particular PC is written here.
#   main card = the card models.ini gives to every model ([*] device), else the biggest   side card = the smallest of the others
# Pure reading: starts nothing, loads nothing. Card numbers are nvidia-smi / PCI numbers.
import sizes  # one way of counting GB
import ctypes, re, time
import anycard, gpu_info, places

source = gpu_info.cards          # home_server points this at its own gpus()
ini = lambda: {}                 # home_server points this at ini_sections()
_seen = {"t": 0.0, "rows": []}
GAME_MODEL = places.get("game", {}).get("model") or "game"
SIDE_NAMES = (GAME_MODEL + "-", "desk-", "qwen-game")   # only used when models.ini can't be read


def rows():
    """[{index, name, total}] by card number. Kept once seen: a driver restart must not make names disappear."""
    if time.time() - _seen["t"] > (60 if _seen["rows"] else 10):
        _seen["t"] = time.time()
        try:
            new = [{"index": int(g["index"]), "name": str(g["name"]), "total": int(g["total"])} for g in source() or []]
        except Exception:
            new = []
        if new:
            _seen["rows"] = sorted(new, key=lambda r: r["index"])
    return _seen["rows"]


def forget():
    _seen.update(t=0.0, rows=[])


def no_nvidia():
    """True only when this PC has no NVIDIA driver at all (not for a short hiccup)."""
    return not rows() and bool(gpu_info._nv["bad"])


def foreign(name):
    """A card of another maker than NVIDIA? Pictures, songs and videos can't be made on those yet, chat models can run there."""
    return anycard.foreign(name)


def _devs():
    """{'Vulkan0': card number}: what the engine calls the cards. {} for an engine that uses NVIDIA's own numbers."""
    rs = rows()
    return anycard.names([r for r in rs if not foreign(r["name"])]) if rs else {}


def device(i):
    """What the engine calls this card."""
    r = next((r for r in rows() if r["index"] == i), None)
    d = next((d for d, n in _devs().items() if n == i), None)
    if r and foreign(r["name"]):
        return d or "Vulkan%d" % [x["index"] for x in rows() if foreign(x["name"])].index(i)
    return d if d and not any(x.upper().startswith("CUDA") for x in anycard.pairs()) else "CUDA%d" % i


def maker():
    """Number of the card pictures and videos are made on: the main card, or the biggest NVIDIA one when the main card is another maker's."""
    m, own = main(), [r for r in rows() if not foreign(r["name"])]
    return m if not own or m in [r["index"] for r in own] else max(own, key=lambda r: (r["total"], -r["index"]))["index"]


def sig():
    return tuple((r["index"], r["name"], r["total"]) for r in rows())


# ---------------- names ----------------
def said(name):
    """A driver's name for a sentence. NVIDIA's come back as they are; their places shorten them themselves."""
    return anycard.plain(name) if foreign(name) else str(name)


def _strip(name):
    if foreign(name):
        return anycard.plain(name)
    return re.sub(r"\s+", " ", re.sub(r"(?i)\b(NVIDIA|GeForce|SUPER|Laptop GPU)\b", "", str(name))).strip() or "graphics card"


def numbered(pairs):
    """[(name, x)] with '#1', '#2' added where two cards have the same name."""
    names, n, out = [p[0] for p in pairs], {}, []
    for p in pairs:
        n[p[0]] = n.get(p[0], 0) + 1
        out.append((("%s #%d" % (p[0], n[p[0]])) if names.count(p[0]) > 1 else p[0],) + tuple(p[1:]))
    return out


def long_names():
    """{card number: 'RTX <name>'}"""
    return {i: n for n, i in numbered([(_strip(r["name"]), r["index"]) for r in rows()])}


def short_names():
    """{card number: '<name>'}"""
    return {i: re.sub(r"^(RTX|GTX|Radeon(?= RX | Pro )) ", "", n) for i, n in long_names().items()}


def index(dev):
    """'CUDA1', '1' or 1 -> 1; 'Vulkan0' -> the card the engine means by it; None for CPU and what isn't there."""
    m = re.fullmatch(r"(?:CUDA)?(\d+)", str(dev).strip(), re.I)
    if m:
        return int(m.group(1))
    m = re.fullmatch(r"([A-Za-z]+)(\d+)", str(dev).strip())
    if not m or m[1].upper() in ("CPU", "RPC"):
        return None
    d = {k.lower(): i for k, i in _devs().items()}
    if d:
        return d.get(m[0].lower())
    rs = rows()             # the engine hasn't been asked yet: the order in the PC is the best guess
    return rs[int(m[2])]["index"] if rs and all(foreign(r["name"]) for r in rs) and int(m[2]) < len(rs) else None


def label(dev):
    """Plain name for a device from models.ini. A card this PC doesn't have says so."""
    i = index(dev)
    if i is None:
        m = re.fullmatch(r"(?:Vulkan|SYCL|ROCm|HIP)(\d+)", str(dev).strip(), re.I)
        if str(dev).strip().lower() == "none" and (no_nvidia() or any(foreign(r["name"]) for r in rows())):
            return "processor"
        return "graphics card %d (not in this PC)" % (int(m[1]) + 1) if m and any(foreign(r["name"]) for r in rows()) else str(dev)
    return short_names().get(i) or "graphics card %d (not in this PC)" % (i + 1)


def labels(devs, sep=" + "):
    return sep.join(label(d) for d in devs)


# ---------------- which card ----------------
def default_device():
    """What a model without its own 'device' line uses. No [*] line = the engine uses every card."""
    s = ini() or {}
    d = s.get("*", {}).get("device")
    if d:
        return d
    if no_nvidia():
        return "none"           # what the setup writes, too: a card that isn't there would stop the model from loading
    return ",".join(device(r["index"]) for r in rows()) or "CUDA0" if s else "CUDA0"


def main():
    """Card number of the main card, or None."""
    cards = rows(); have = [r["index"] for r in cards]          # asked once: in the first second the list can be emptied in between
    i = index(((ini() or {}).get("*", {}).get("device") or "").split(",")[0])
    if i in have:
        return i
    return max(cards, key=lambda r: (r["total"], -r["index"]))["index"] if have else None


def side():
    """Card number of the helper card, or None on a PC with one card or none."""
    rest = [r for r in rows() if r["index"] != main()]
    return min(rest, key=lambda r: (r["total"], r["index"]))["index"] if rest else None


def missing():
    """"RTX B" or "RTX B and RTX C": the cards that have dropped out, in plain words. "" = none."""
    n = [_strip(x["name"]) if x["name"] else "graphics card number %d" % (x["index"] + 1) for x in gpu_info.lost()]
    return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " and " + n[-1] if n else ""


def missing_text():
    """What happened, what still works, what to do. "" = nothing is missing."""
    n, k = missing(), len(gpu_info.lost())
    if not n:
        return ""
    rest = [r for r in rows() if r["index"] not in [x["index"] for x in gpu_info.lost()]]
    on = "KryoSuite goes on with the %s." % " and the ".join(_strip(r["name"]) for r in rest) if rest else "KryoSuite goes on without a graphics card, which is much slower."
    return ("The %s %s stopped answering, so KryoSuite can't use %s right now. %s Save your work and restart the PC when it suits you; %s often back after that. "
            "If it happens again, switch the PC off and check that the card and its power plug sit firmly.") % (n, "has" if k == 1 else "have", "it" if k == 1 else "them", on, "it is" if k == 1 else "they are")


def stuck():
    """The models of models.ini that were set up for a card that isn't there now, by their names in it. [] while nothing is missing."""
    gone = [x["index"] for x in gpu_info.lost()]
    if not gone:
        return []
    here, all_ = [r["index"] for r in rows() if r["index"] not in gone], (ini() or {}).get("*", {}).get("device") or ""
    out = []
    for name, x in (ini() or {}).items():
        n = [int(d) for d in re.findall(r"(?i)cuda(\d+)", x.get("device") or all_)]
        if name != "*" and any(d not in here or d >= len(here) for d in n):      # the engine counts only the cards that answer
            out.append(name)
    return out


def main_name():
    """Full driver name of the card pictures and videos are made on, or None."""
    return next((r["name"] for r in rows() if r["index"] == maker()), None)


def _total(i):
    return next((r["total"] for r in rows() if r["index"] == i), 0)


def pace(name=None):
    """How fast a card is (gpu_info.power): the one with this driver name, else the main card. 0 = not known."""
    i = next((r["index"] for r in rows() if r["name"] == name), main())
    return gpu_info.power().get(i, 0) if i is not None else 0


def cap(need_mb):
    """A 'free this much on the main card' request, never more than the main card can ever give."""
    t = _total(maker())
    return min(need_mb, int(t * 0.88)) if t else need_mb


def too_small(need_mb, main_only=False):
    """True when no card pictures and videos can be made on could ever hold need_mb (so waiting is pointless)."""
    if no_nvidia() or rows() and all(foreign(r["name"]) for r in rows()):
        return True
    t = [r["total"] for r in rows() if not foreign(r["name"]) and (not main_only or r["index"] == maker())]
    return bool(t) and max(t) < need_mb


def is_game(m):
    """The game companion's model: never unloaded or reloaded by a helper."""
    return str(m.get("id", "")).startswith(GAME_MODEL) or str(m.get("mode") or m.get("group") or "").lower().startswith("game")


def off_main(m, cards, card=None):
    """May this loaded model stay when the main card is needed? cards = its devices from models.ini / engines.json. card = another number than the one pictures are made on."""
    if is_game(m):
        return True
    if not ini():
        return str(m.get("id", "")).startswith(SIDE_NAMES)
    here = [i for i in map(index, cards) if i in [r["index"] for r in rows()]]   # a card this PC doesn't have can't hold it: count it as the main card
    return bool(here) and (maker() if card is None else card) not in here


# ---------------- sentences ----------------
def big():
    """For 'the %s is full': its short name, or 'graphics card' when there is no known name."""
    return short_names().get(main()) or "graphics card"


def small():
    return short_names().get(side()) or big()


def small_long():
    return long_names().get(side()) or "graphics card"


def cards_text():
    """All names, biggest first."""
    name = lambda n: anycard.plain(n) if foreign(n) else re.sub(r"^(RTX|GTX) ", "", re.sub(r"(?i)\b(NVIDIA|GeForce|Laptop GPU)\b", "", n).strip()).replace("SUPER", "Super").strip()
    return " + ".join(n[0] for n in numbered([(name(c["name"]),) for c in sorted(rows(), key=lambda c: (-c["total"], c["index"]))])) or "graphics card"


def all_cards():
    n = len(rows())
    return "this PC's processor" if no_nvidia() else "the graphics card" if n < 2 else "both graphics cards" if n == 2 else "all %d graphics cards" % n


def words(t):
    """Fill card names into a text: {big} {small} {small_long} {cards} {all_cards}, and [[text for two or more cards||text for one card or none]]."""
    if isinstance(t, list):
        return [words(x) for x in t]
    if isinstance(t, dict):
        return {k: words(v) for k, v in t.items()}
    if not isinstance(t, str) or ("{" not in t and "[[" not in t):
        return t
    t = re.sub(r"\[\[(.*?)\|\|(.*?)\]\]", lambda m: m.group(1 if side() is not None else 2), t)
    for k, f in (("{big}", big), ("{small}", small), ("{small_long}", small_long), ("{cards}", cards_text), ("{all_cards}", all_cards)):
        t = t.replace(k, f()) if k in t else t
    return t


def desk_tip():
    if not places.mine:
        return "The AI makes more room for your other programs. Answers can be slower"
    s = long_names().get(side())
    return "The AI runs on the %s only, so your PC stays smooth" % s if s else "Meant for a PC with a second graphics card"


def desk_menu():
    s = short_names().get(side())
    return "Priority: Shared (AI on the %s only)" % s if s else "Priority: Shared (needs a second graphics card)"


def reader_tip():
    if side() is None:
        return "Use both graphics cards (needs a second one)"
    return "Use both graphics cards: reader on the %s, painter on the %s (set by the speed race)" % (long_names()[side()], short_names()[main()])


def device_list():
    return ", ".join("%s = %s" % (device(i), n) for i, n in short_names().items()) or "CUDA0 = the first card"


def ram_gb():
    try:
        kb = ctypes.c_ulonglong()
        if ctypes.WinDLL("kernel32").GetPhysicallyInstalledSystemMemory(ctypes.byref(kb)):
            return round(kb.value / 2 ** 20)
    except Exception:
        pass
    return 0


class _Memory(ctypes.Structure):
    _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "free", "page_total", "page_free", "virtual_total", "virtual_free", "more")]


def ram_now():
    """normal memory right now, in MiB like the cards: {"used", "total"}. None = Windows didn't say."""
    try:
        m = _Memory(size=ctypes.sizeof(_Memory))
        if ctypes.WinDLL("kernel32").GlobalMemoryStatusEx(ctypes.byref(m)) and m.total:
            return {"used": (m.total - m.free) >> 20, "total": m.total >> 20}
    except Exception:
        pass
    return None


def card_gb():
    return sum(round(r["total"] / 1024) for r in rows())


def pc_text(names=long_names, small_first=True):
    """'RTX A 12 GB + RTX B 16 GB + 64 GB RAM'"""
    n = names()
    cs = sorted(rows(), key=lambda r: (r["total"], r["index"]), reverse=not small_first)
    parts = ["%s %s" % (n[r["index"]], sizes.whole(r["total"])) for r in cs] or ["processor (the engine here can't use the %s)" % " and the ".join(anycard.unused()) if anycard.unused() else "processor (no %s)" % ("graphics card that AI models can use" if gpu_info._nv["bad"] else "NVIDIA graphics card")]
    return " + ".join(parts + (["%d GB RAM" % ram_gb()] if ram_gb() else []))


def pc_said():
    """For the model, which added it all up ("92 GB of RAM"): what is what, one after the other."""
    n = long_names(); cs = sorted(rows(), key=lambda r: (-r["total"], r["index"]))
    return ("Normal memory (RAM): %d GB. " % ram_gb() if ram_gb() else "") + ("Memory on the graphics card%s, which is not RAM and is never added to it: %s." % ("s" if len(cs) > 1 else "", ", ".join("%s %s" % (n[r["index"]], sizes.whole(r["total"])) for r in cs)) if cs else pc_text())


def info():
    """For the pages and the tray: everything they show about the cards."""
    d = {k: str(i) for k, i in _devs().items()}
    return {**({"devices": d} if d else {}), "names": {str(i): n for i, n in short_names().items()}, "main": None if main() is None else str(main()),
            "desk_tip": desk_tip(), "desk_menu": desk_menu(), "reader_tip": reader_tip()}
