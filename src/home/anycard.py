# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# anycard.py - the graphics cards of every maker, read from Windows itself: no maker's library, nothing started, nothing loaded onto a card.
#   which cards, their names and memory: Windows' own device list and what the driver wrote down there      in use and busy: Windows' own counters (what Task Manager shows)
#   which of them the engine uses, and under which name (Vulkan0 ...): the engine's own list, handed over by modes.py (engine())
# NVIDIA cards stay with gpu_info.cards(), as before. rows() = the others, in the same form as home_server.gpus(). Built-in graphics without memory of their own are not a card.
import ctypes as C, json, os, re, threading, time

LEAST = 2048            # MB of its own: less can't hold a model
MAKERS = {0x10DE: "nvidia", 0x1002: "amd", 0x1022: "amd", 0x8086: "intel"}
_L = threading.RLock()
_seen = {"t": -99.0, "cards": [], "nv": []}
_now = {"t": -99.0, "used": {}, "util": {}}
_q = {"dll": None, "q": None, "mem": None, "eng": None, "made": 0.0, "n": 0}
_eng = {"file": None, "exe": None, "list": None, "pairs": {}, "for": None}


# ---------------------------------------------------------------- which cards are in this PC
def _pci():
    """[{maker, name, mb, at: (bus, device, function)}] - every graphics card on the bus right now, as its driver wrote it down. Only reads."""
    import winreg as W
    cm, n, out = C.WinDLL("cfgmgr32"), C.c_ulong(), []
    want, how = C.c_wchar_p("{4d36e968-e325-11ce-bfc1-08002be10318}"), 0x300          # graphics adapters, only those that are there
    if cm.CM_Get_Device_ID_List_SizeW(C.byref(n), want, how) or not n.value:
        return []
    b = C.create_unicode_buffer(n.value)
    if cm.CM_Get_Device_ID_ListW(want, b, n.value, how):
        return []

    def read(k, name):
        try:
            return W.QueryValueEx(k, name)[0]
        except OSError:
            return None
    for i in b[:].split("\0"):
        m = re.match(r"PCI\\VEN_([0-9A-F]{4})&DEV_([0-9A-F]{4})", i, re.I)
        if not m:
            continue            # screens that only exist in software
        try:
            with W.OpenKey(W.HKEY_LOCAL_MACHINE, "SYSTEM\\CurrentControlSet\\Enum\\" + i) as k:
                at, drv = re.search(r"\((\d+),(\d+),(\d+)\)\s*$", str(read(k, "LocationInformation") or "")), read(k, "Driver")
            with W.OpenKey(W.HKEY_LOCAL_MACHINE, "SYSTEM\\CurrentControlSet\\Control\\Class\\" + str(drv)) as k:
                name, mb = read(k, "DriverDesc"), next((v for v in (read(k, "HardwareInformation.qwMemorySize"), read(k, "HardwareInformation.MemorySize")) if v), 0)
        except OSError:
            continue
        mb = (int.from_bytes(mb, "little") if isinstance(mb, bytes) else int(mb)) >> 20
        out.append({"maker": MAKERS.get(int(m[1], 16), ""), "name": str(name or "graphics card"), "mb": mb, "at": tuple(map(int, at.groups())) if at else ("?", len(out))})
    return out


class _Luid(C.Structure):
    _fields_ = [("low", C.c_ulong), ("high", C.c_long)]


class _Ad(C.Structure):
    _fields_ = [("h", C.c_uint), ("luid", _Luid), ("sources", C.c_ulong), ("move", C.c_int)]


class _All(C.Structure):
    _fields_ = [("n", C.c_ulong), ("list", C.POINTER(_Ad))]


class _Ask(C.Structure):
    _fields_ = [("h", C.c_uint), ("what", C.c_int), ("to", C.c_void_p), ("size", C.c_uint)]


def _windows():
    """[{luid, at, mb}] - the same cards under the number that Windows' counters use, with the memory Windows can give out on them (None = not told)."""
    g, out = C.WinDLL("gdi32"), []
    a = _All(0, None)
    if g.D3DKMTEnumAdapters2(C.byref(a)) or not a.n:
        return []
    a.n += 4
    a.list = C.cast((_Ad * a.n)(), C.POINTER(_Ad))
    if g.D3DKMTEnumAdapters2(C.byref(a)):
        return []
    for x in a.list[:a.n]:
        where, size = (C.c_uint * 3)(), (C.c_ulonglong * 3)()
        ask = lambda what, to: not g.D3DKMTQueryAdapterInfo(C.byref(_Ask(x.h, what, C.cast(to, C.c_void_p), C.sizeof(to))))
        at = tuple(where) if ask(6, where) else None         # 6 = where on the bus, 3 = how much memory
        out.append({"luid": "%08x" % x.luid.low, "at": at, "mb": size[0] >> 20 if ask(3, size) else None})
        h = C.c_uint(x.h)
        g.D3DKMTCloseAdapter(C.byref(h))
    return out


def cards(fresh=False):
    """[{maker, name, mb, at, luids}] - all cards with memory of their own, of any maker. Looked at once a minute."""
    with _L:
        if fresh or time.monotonic() - _seen["t"] > 60:
            _seen["t"] = time.monotonic()
            try:
                pci, was, out = _pci(), {c["at"]: c["luids"] for c in _seen["cards"]}, []
                if not pci and was:
                    raise OSError("no answer")
                try:
                    win = _windows()
                except Exception:
                    win = []
                for c in pci:
                    mine = [w for w in win if w["at"] and w["at"] == c["at"]]
                    own = max([w["mb"] for w in mine if w["mb"] is not None] or [c["mb"]])
                    mb = c["mb"] if own * 2 >= c["mb"] and c["mb"] else own          # built-in graphics often write down memory that is really the PC's
                    if mb >= LEAST:
                        out.append(dict(c, mb=mb, luids=[w["luid"] for w in mine] or was.get(c["at"], [])))
                own = [c for c in out if not _built_in(c["name"])]
                _seen["cards"] = sorted(own or out, key=lambda c: str(c["at"][0]).zfill(5) + str(c["at"][1:]))
                _seen["nv"] = sorted((c["at"] for c in pci if c["maker"] == "nvidia"), key=lambda a: str(a[0]).zfill(5) + str(a[1:]))
            except Exception:           # not known right now: what was known stays
                pass
        return _seen["cards"]


OWN_PART = 0.75


def _built_in(name):
    """AMD's built-in graphics can be given a part of the PC's memory as their own. Next to a real card they don't count; alone the engine's list decides (_others)."""
    n = " ".join(re.sub(r"\((R|TM|C)\)", " ", str(name), flags=re.I).split())
    return bool(re.search(r"Radeon", n, re.I) and re.search(r"\bGraphics$|\b\d{3}M$", n) and not re.search(r"\bRX \d{3,}|\bPro\b", n))


# ---------------------------------------------------------------- how full and how busy
class _Val(C.Structure):
    _fields_ = [("status", C.c_ulong), ("pad", C.c_ulong), ("v", C.c_double)]


class _Item(C.Structure):
    _fields_ = [("name", C.c_wchar_p), ("v", _Val)]


def _open():
    p, q, m, e = C.WinDLL("pdh"), C.c_void_p(), C.c_void_p(), C.c_void_p()
    if p.PdhOpenQueryW(None, None, C.byref(q)):
        raise OSError("counters")
    if p.PdhAddEnglishCounterW(q, "\\GPU Adapter Memory(*)\\Dedicated Usage", None, C.byref(m)):
        p.PdhCloseQuery(q)
        raise OSError("counters")
    if p.PdhAddEnglishCounterW(q, "\\GPU Engine(*)\\Utilization Percentage", None, C.byref(e)):
        e = None
    _q.update(dll=p, q=q, mem=m, eng=e, made=time.monotonic(), n=0)


def _close():
    if _q["q"] is not None:
        try:
            _q["dll"].PdhCloseQuery(_q["q"])
        finally:
            _q.update(q=None)


def _list(c):
    size, n = C.c_ulong(0), C.c_ulong(0)
    for _ in range(3):              # programs come and go while it is read
        buf = C.create_string_buffer(size.value or 1)
        r = _q["dll"].PdhGetFormattedCounterArrayW(c, 0x200, C.byref(size), C.byref(n), buf if size.value else None) & 0xFFFFFFFF        # 0x200 = with decimals
        if not r:
            return [(it.name, it.v.v) for it in C.cast(buf, C.POINTER(_Item))[:n.value] if it.v.status in (0, 1)] if size.value else []
        if r != 0x800007D2:         # anything but "more room please"
            break
    return []


def _counters():
    """({luid: bytes in use}, {luid: percent busy}). Busy = the busiest part of the card, as in Task Manager; it needs two looks, so the first one says 0."""
    if _q["q"] is None or time.monotonic() - _q["made"] > 3600:
        _close()
        _open()
    if _q["dll"].PdhCollectQueryData(_q["q"]):
        _close()
        raise OSError("counters")
    _q["n"] += 1
    used, part = {}, {}
    for name, v in _list(_q["mem"]):
        m = re.search(r"luid_0x[0-9a-f]+_0x([0-9a-f]+)", name or "", re.I)
        if m:
            used[m[1].lower()] = used.get(m[1].lower(), 0) + v
    for name, v in _list(_q["eng"]) if _q["eng"] is not None and _q["n"] > 1 else ():
        m = re.search(r"luid_0x[0-9a-f]+_0x([0-9a-f]+)_(phys_\d+_eng_\d+)", name or "", re.I)
        if m:
            k = (m[1].lower(), m[2])
            part[k] = part.get(k, 0) + v
    busy = {}
    for (luid, _), v in part.items():
        busy[luid] = max(busy.get(luid, 0), min(100.0, v))
    return used, busy


def _numbers():
    if time.monotonic() - _now["t"] > 0.9:
        _now["t"] = time.monotonic()
        try:
            _now["used"], _now["util"] = _counters()
        except Exception:           # the driver starts anew: the last numbers stay, cards() looks again soon
            _seen["t"] = min(_seen["t"], time.monotonic() - 55)
    return _now["used"], _now["util"]


def measured():
    """Every card with its numbers: cards() + used and total in MB, util in percent. Also NVIDIA's, for the comparison test and for a PC whose NVIDIA library doesn't answer."""
    with _L:
        cs, (used, util) = cards(), _numbers()
        if any(c["luids"] and not any(x in used for x in c["luids"]) for c in cs) and used and time.monotonic() - _seen["t"] > 5:
            cs = cards(True)        # the driver was started anew: Windows gave the card another number
        return [dict(c, total=c["mb"], used=min(c["mb"], round(max([used.get(x, 0) for x in c["luids"]] or [0]) / 2 ** 20)), util=round(max([util.get(x, 0) for x in c["luids"]] or [0]))) for c in cs]


# ---------------------------------------------------------------- what the engine calls them
def plain(name):
    """The name as people say it, without the maker's signs."""
    n = re.sub(r"\((R|TM|C)\)", " ", str(name), flags=re.I)
    n = re.sub(r"(?i)\b(NVIDIA|GeForce|AMD|ATI|Intel|Corporation)\b", " ", n)
    if re.search(r"\bArc\b.*\d|\bRadeon (RX|Pro)\b", n, re.I):
        n = re.sub(r"(?i)\b(Graphics|GPU)\b", " ", n)
    return " ".join(n.split()) or "graphics card"


def _file():
    import places
    return os.path.join(places.get("data"), "engine-cards.json")


def _stat(exe):
    try:
        s = os.stat(exe)
        return [os.path.normcase(os.path.abspath(exe)), s.st_mtime_ns, s.st_size]
    except (OSError, TypeError):
        return None


def engine(exe, devices):
    """modes.py asked the engine which cards it sees: [{device, name, mb, free_mb}]. Kept, so it is known at once the next time."""
    with _L:
        now = {c["at"]: c["mb"] - c["used"] for c in measured()}
        _known()
        d = {"exe": _stat(exe), "list": [{k: x.get(k) for k in ("device", "name", "mb", "free_mb")} for x in devices], "free": [[list(k or ()), v] for k, v in now.items()]}
        if _eng["list"] is not None and (d["exe"], [x["device"] + x["name"] for x in d["list"]]) == (_eng["exe"], [x["device"] + x["name"] for x in _eng["list"]]):
            return
        _eng.update(d, **{"for": None})
    try:
        with open(_file() + ".new", "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(_file() + ".new", _file())
    except OSError:
        pass


def _known():
    """The engine's list, or None when this engine hasn't been asked yet."""
    import places
    s = _stat(places.get("engine_exe"))
    if s is None:
        return None
    if _eng["exe"] != s:
        try:
            with open(_file(), encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        ok = isinstance(d, dict) and d.get("exe") == s and isinstance(d.get("list"), list)
        _eng.update({"exe": s, "list": d["list"] if ok else None, "free": d.get("free") or [] if ok else [], "for": None})
    return _eng["list"]


def pairs():
    """{the engine's name for it: place on the bus} for all cards, NVIDIA's too. {} = nothing known."""
    with _L:
        if not (known := _known()):
            return {}
        cs = cards()
        sign = [(c["at"], c["name"]) for c in cs]
        if _eng["for"] == sign:
            return _eng["pairs"]
        key = lambda n: re.sub(r"[^a-z0-9]", "", plain(n).lower())
        free, out = {tuple(k): v for k, v in _eng["free"]}, {}
        for kind in dict.fromkeys(re.match(r"[A-Za-z]+", d["device"])[0] for d in known):
            left = list(cs)
            for by_name in (True, False):
                for d in known:
                    if d["device"] in out or not d["device"].startswith(kind) or not d["device"][len(kind):].isdigit():
                        continue
                    near = [c for c in left if abs(c["mb"] - (d["mb"] or 0)) <= 0.1 * c["mb"]]
                    fit = [c for c in near or (left if by_name else []) if not by_name or key(c["name"]) == key(d["name"])]
                    if fit:          # equal cards: what was free on them at that moment tells them apart, else their order
                        gap = [abs(free.get(c["at"], c["mb"]) - (d["free_mb"] or 0)) for c in fit]
                        c = fit[0] if kind == "CUDA" or max(gap) - min(gap) < 300 else fit[gap.index(min(gap))]
                        left.remove(c)
                        out[d["device"]] = c["at"]
        _eng.update(pairs=out, **{"for": sign})
        return out


def _others():
    """The cards that aren't NVIDIA's and that models can use, in the engine's order: [(card, engine's name or None)]."""
    if all(c["maker"] == "nvidia" for c in cards()):
        return []
    cs, known, p = [c for c in measured() if c["maker"] != "nvidia"], _known(), pairs()
    names = {at: d for d, at in reversed(list(p.items()))}
    if known is not None:           # it said what it sees: a card it can't use holds no model
        listed = {d["device"]: d["mb"] or 0 for d in known}         # built-in graphics borrow normal memory, so the engine lists far more than is theirs: no card for models (as in the setup, rules.OWN_PART)
        cs = [c for c in cs if c["at"] in names and c["mb"] >= OWN_PART * listed[names[c["at"]]]]
    else:
        cs = [c for c in cs if not _built_in(c["name"])]
    order = list(p.values())
    return sorted(((c, names.get(c["at"])) for c in cs), key=lambda x: order.index(x[0]["at"]) if x[1] else 99)


def foreign(name):
    """Is this a card of another maker than NVIDIA?"""
    return bool(re.search(r"\b(AMD|ATI|Radeon|FirePro|Instinct|Intel|Arc)\b", re.sub(r"\((R|TM|C)\)", " ", str(name), flags=re.I), re.I))


def rows(after=None):
    """The same rows as home_server.gpus(), without NVIDIA's. after = NVIDIA's rows: then the others only count when the engine really uses them, and their numbers go on behind."""
    try:
        with _L:
            if after and (all(c["maker"] == "nvidia" for c in cards()) or not _known()):
                return []
            first = max([int(r["index"]) for r in after or []] or [-1]) + 1
            return [{"index": str(first + i), "name": c["name"], "used": str(c["used"]), "total": str(c["total"]), "util": str(c["util"])} for i, (c, _) in enumerate(_others())]
    except Exception:
        return []


def names(nvidia=()):
    """{the engine's name: card number} for every kind but CUDA (those are the driver's own numbers). nvidia = NVIDIA's rows, in the driver's order = the order on the bus."""
    try:
        with _L:
            p, nv = pairs(), (cards(), _seen["nv"])[1]
            at = dict(zip(nv, [int(r["index"]) for r in nvidia]))
            first = max(at.values(), default=-1) + 1
            at.update({c["at"]: first + i for i, (c, _) in enumerate(_others())})
            return {d: at[x] for d, x in p.items() if x in at and not d.upper().startswith("CUDA")}
    except Exception:
        return {}


def luids(nvidia=()):
    """{Windows' number for the counters: card number}, for the list of programs. Only the cards in rows()."""
    try:
        with _L:
            first = max([int(r["index"]) for r in nvidia] or [-1]) + 1
            return {x: first + i for i, (c, _) in enumerate(_others()) for x in c["luids"]}
    except Exception:
        return {}


def unused():
    """Plain names of cards with memory of their own that the engine here can't use, [] = none or not known."""
    try:
        with _L:
            known, p = _known(), pairs()
            return [] if known is None else [plain(c["name"]) for c in cards() if c["maker"] != "nvidia" and c["at"] not in p.values() and not _built_in(c["name"])]
    except Exception:
        return []
