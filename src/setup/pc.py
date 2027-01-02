# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# pc.py - measures what is in this PC. Only reads; starts nothing, changes nothing. No list of known PCs, cards or processors: only what is measured counts.
import ctypes as C, os, string, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)
if (_home := os.path.join(os.path.dirname(HERE), "app", "home")) not in sys.path: sys.path.append(_home)      # LAST: the setup's own files always win over the app's
import os as _o, sys as _s; _s.path += [x for x in (_o.path.join(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))), *p) for p in (("app", "home"), ("home",))) if _o.path.isfile(_o.path.join(x, "sizes.py")) and x not in _s.path]      # LAST: the setup's own files win
import sizes  # one way of counting GB
K = C.WinDLL("kernel32", use_last_error=True)
K.CreateFileW.restype = K.VirtualAlloc.restype = C.c_void_p
K.VirtualAlloc.argtypes = [C.c_void_p, C.c_size_t, C.c_ulong, C.c_ulong]
K.VirtualFree.argtypes = [C.c_void_p, C.c_size_t, C.c_ulong]
K.ReadFile.argtypes = [C.c_void_p, C.c_void_p, C.c_ulong, C.c_void_p, C.c_void_p]
K.CloseHandle.argtypes = [C.c_void_p]


class _Ram(C.Structure):
    _fields_ = [("size", C.c_ulong), ("load", C.c_ulong)] + [(n, C.c_ulonglong) for n in ("total", "free", "ptotal", "pfree", "vtotal", "vfree", "xfree")]


def _nvidia():
    """(cards, driver). Cards are numbered as the PCI bus has them, so the engine must be started with CUDA_DEVICE_ORDER=PCI_BUS_ID."""
    try:
        import gpu_info
        rows = gpu_info.cards() or []
    except Exception:
        return [], None
    out, driver = [], None
    for r in rows:
        out.append({"index": int(r["index"]), "name": r["name"], "mb": int(r["total"]), "free_mb": int(r["total"]) - int(r["used"]), "display": False, "speed": None})
    try:
        d = gpu_info._nv["dll"]
        s = C.create_string_buffer(80)
        if not d.nvmlSystemGetDriverVersion(s, 80):
            driver = s.value.decode()
        for c in out:
            h, on = C.c_void_p(), C.c_uint()
            if not d.nvmlDeviceGetHandleByIndex_v2(c["index"], C.byref(h)) and not d.nvmlDeviceGetDisplayActive(h, C.byref(on)):
                c["display"] = bool(on.value)
            bus, mhz = C.c_uint(), C.c_uint()       # how fast its memory is: width of the path x clock, two transfers per clock
            if h and not d.nvmlDeviceGetMemoryBusWidth(h, C.byref(bus)) and not d.nvmlDeviceGetMaxClockInfo(h, 2, C.byref(mhz)):
                c["speed"] = bus.value * mhz.value * 2 // 8 or None
    except Exception:                       # an old driver doesn't know every question
        pass
    return out, driver


def _screens():
    """{name: has a screen} of the graphics adapters Windows knows."""
    class D(C.Structure):
        _fields_ = [("cb", C.c_ulong), ("name", C.c_wchar * 32), ("text", C.c_wchar * 128), ("flags", C.c_ulong), ("id", C.c_wchar * 128), ("key", C.c_wchar * 128)]
    out, i = {}, 0
    try:
        while True:
            d = D(); d.cb = C.sizeof(D)
            if not C.windll.user32.EnumDisplayDevicesW(None, i, C.byref(d), 0):
                return out
            if d.text:
                out[d.text] = out.get(d.text, False) or bool(d.flags & 1)
            i += 1
    except Exception:
        return out


def _adapters(screens):
    """[{"name", "mb", "display"}] - every graphics card of any maker with its own memory, as its driver wrote it down in Windows. Only reads the registry.
    A card that is no longer there is left out, because Windows doesn't list it any more. Built-in graphics have little or no memory of their own."""
    import winreg
    out, top = [], r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    for i in range(64):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, "%s\\%04d" % (top, i)) as k:
                name, mb = winreg.QueryValueEx(k, "DriverDesc")[0], 0
                for v in ("HardwareInformation.qwMemorySize", "HardwareInformation.MemorySize"):
                    try:
                        n = winreg.QueryValueEx(k, v)[0]
                        mb = (int.from_bytes(n, "little") if isinstance(n, bytes) else int(n)) >> 20
                        break
                    except (OSError, ValueError, TypeError):
                        pass
                if name in screens:
                    out.append({"name": name, "mb": mb, "display": screens[name]})
        except (OSError, TypeError):
            pass
    return out


_ram_speed = None


def ram_speed():
    """MB a second of the normal memory, or None: four threads copy a few blocks for a moment (256 MB, under half a second). The best round counts, so other work on the PC disturbs little."""
    global _ram_speed
    if _ram_speed is None:
        size, n, bufs = 32 << 20, 4, []
        try:
            bufs = [K.VirtualAlloc(None, 2 * size, 0x3000, 4) for _ in range(n)]
            if all(bufs):
                import concurrent.futures as F
                copy, best = lambda b: C.memmove(b + size, b, size), 0
                for b in bufs:
                    C.memset(b, 1, 2 * size)
                with F.ThreadPoolExecutor(n) as pool:
                    end = time.perf_counter() + 0.4
                    while time.perf_counter() < end:
                        t = time.perf_counter()
                        list(pool.map(copy, bufs))
                        best = max(best, 2 * n * size / 1e6 / (time.perf_counter() - t))      # each block is read once and written once
                _ram_speed = round(best) or None
        except Exception:
            pass
        finally:
            for b in bufs:
                if b:
                    K.VirtualFree(b, 0, 0x8000)
    return _ram_speed


def _engines():
    """(MB of normal memory that model engines hold right now, does one besides the small guide run). They make room before a model loads, so it doesn't count as used."""
    n, runs = 0, False
    try:
        import psutil
        for p in psutil.process_iter(["name", "memory_info", "exe"]):
            if (p.info["name"] or "").lower() == "llama-server.exe" and p.info["memory_info"]:
                n += p.info["memory_info"].rss >> 20
                runs = runs or "guide" not in (p.info["exe"] or "").lower().split(os.sep)
    except Exception:
        pass
    return n, runs


def _held():
    """{number of the card: MB of it that model engines hold right now}, or None when Windows doesn't tell. The small guide isn't one of them, and neither are picture jobs or other programs."""
    try:
        import anycard, gpu_info, psutil
        pids = {p.pid for p in psutil.process_iter(["name", "exe"]) if (p.info["name"] or "").lower() == "llama-server.exe" and "guide" not in (p.info["exe"] or "").lower().split(os.sep)}
        rows, known = gpu_info.process_memory(1), {tuple(c["at"]): c["luids"] for c in anycard.cards()}
        order = [tuple(a) for a in anycard._seen["nv"]]
        if rows is None or not order or any(not known.get(a) for a in order):
            return None
        return {i: sum(r["mb"] for r in rows if r["pid"] in pids and r["kind"].startswith("dedicated") and r["luid"] in known[a]) for i, a in enumerate(order)}
    except Exception:
        return None


def without_ours(p, engine_cards, held=None):
    """The same PC as if no chat model of ours were loaded: it leaves before the next one comes, so what it holds is free, and only what OTHER programs use counts (0.2.27, seen on a small laptop: the suggested size must not depend on what is loaded).
    Windows doesn't tell who holds what = as before: what is in use isn't counted at all while a model of ours runs."""
    if not p.get("engine_runs") or not p.get("cards"):
        return p
    held = _held() if held is None else held
    if held is None:
        return p
    back = lambda c, i: dict(c, free_mb=min(c["mb"], (c.get("free_mb") or 0) + held.get(i, 0)))
    at, e = {c["device"]: c["index"] for c in engine_cards(p)}, p.get("engine")
    new = dict(p, engine_runs=False, cards=[back(c, c["index"]) for c in p["cards"]])
    if e and e.get("devices"):
        new["engine"] = dict(e, devices=[back(d, at.get(d["device"], -1)) for d in e["devices"]])
    return new


def drives():
    out = []
    mask = K.GetLogicalDrives()
    for i, l in enumerate(string.ascii_uppercase):
        p = l + ":\\"
        kind = K.GetDriveTypeW(p) if mask >> i & 1 else 0
        if kind in (2, 3):
            free, total = C.c_ulonglong(), C.c_ulonglong()
            if K.GetDiskFreeSpaceExW(p, C.byref(free), C.byref(total), None):
                out.append({"path": p, "free_gb": sizes.gb(free.value), "total_gb": sizes.gb(total.value), "usb": kind == 2})
    return out


def free_bytes(path):
    """Free room where this folder is, or will be."""
    path = os.path.abspath(path)
    while not os.path.isdir(path) and os.path.dirname(path) != path:
        path = os.path.dirname(path)
    n = C.c_ulonglong()
    return n.value if K.GetDiskFreeSpaceExW(path, C.byref(n), None, None) else 0


def disk_speed(path, seconds=1.5, most=512 << 20):
    """MB a second when this file is read past Windows' own memory, or None. Reads only, at most half a GB or 1.5 seconds."""
    chunk, at = 8 << 20, 0
    h = K.CreateFileW(path, 0x80000000, 7, None, 3, 0x28000000, None)       # read, shared; straight from the disk, in one go
    if h in (None, C.c_void_p(-1).value):
        return None
    buf = K.VirtualAlloc(None, chunk, 0x3000, 4)
    try:
        t = time.perf_counter()
        n = C.c_ulong(chunk)
        while buf and at < most and n.value == chunk and time.perf_counter() - t < seconds:
            if not K.ReadFile(h, buf, chunk, C.byref(n), None):
                break
            at += n.value
        s = time.perf_counter() - t
        return round(at / 1e6 / s) if at >= 2 * chunk and s > 0 else None
    finally:
        if buf:
            K.VirtualFree(buf, 0, 0x8000)
        K.CloseHandle(h)


def _cpu():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            return " ".join(winreg.QueryValueEx(k, "ProcessorNameString")[0].split())
    except Exception:
        return "processor"


def _cores(threads):
    try:
        import psutil
        return psutil.cpu_count(logical=False) or threads
    except Exception:
        return max(1, threads // 2)


def look(sim=None):
    """{"cards": [{"index", "name", "mb", "free_mb", "display", "speed"}] (NVIDIA), "adapters": [{"name", "mb", "display"}] (all makers), "ram_mb", "ram_free_mb", "ram_busy_mb" (used now by everything but model engines), "engine_runs", "ram_speed",
    "cpu", "cpu_threads", "cpu_cores", "cpu_has", "drives", "driver", "other_cards", "windows", "vc"}. Speeds are MB a second or None. sim = {...} replaces the measuring (tests)."""
    if sim is not None:
        cards = [{"index": i, "name": "card %d" % (i + 1), "free_mb": c["mb"], "display": i == 0, "speed": None, **c} for i, c in enumerate(sim.get("cards", []))]
        free = sim.get("ram_free_mb", sim["ram_mb"] // 2)
        return {"driver": None, "other_cards": [], "adapters": [], "ram_speed": None, "ram_busy_mb": sim["ram_mb"] - free if "ram_free_mb" in sim else 0, "drives": [], "cpu": "processor", "windows": "Windows 10", "vc": True, "cpu_has": [], "cpu_cores": max(1, sim["cpu_threads"] // 2), "ram_free_mb": free, **sim, "cards": cards}
    r = _Ram(); r.size = C.sizeof(r)
    K.GlobalMemoryStatusEx(C.byref(r))
    (engines, runs), (cards, driver) = _engines(), _nvidia()
    real = {n: on for n, on in _screens().items() if not any(w in n.lower() for w in ("basic", "remote", "virtual", "mirage"))}
    if cards and not any(c["display"] for c in cards) and not any(on for n, on in real.items() if n not in [c["name"] for c in cards]):
        cards[0]["display"] = True          # not known: treat the first one as the one with the screen. (In many notebooks the built-in graphics have it.)
    threads = os.cpu_count() or 4
    build = sys.getwindowsversion().build
    sys32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
    return {"cards": cards, "ram_mb": r.total >> 20, "ram_free_mb": r.free >> 20, "ram_busy_mb": max(0, ((r.total - r.free) >> 20) - engines), "engine_runs": runs, "ram_speed": ram_speed(), "adapters": _adapters(real), "cpu": _cpu(), "cpu_threads": threads, "cpu_cores": _cores(threads), "drives": drives(), "driver": driver,
            "cpu_has": [n for n, i in (("AVX", 39), ("AVX2", 40), ("AVX-512", 41)) if K.IsProcessorFeaturePresent(i)],
            "other_cards": [] if cards else list(real),
            "windows": "Windows %s (build %d)" % ("11" if build >= 22000 else "10", build),
            "vc": __import__("vc").ready() or all(os.path.exists(os.path.join(sys32, f)) for f in ("msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll"))}


def other_card(p):
    """Is there a card of another maker than NVIDIA with enough memory of its own for models, and no NVIDIA one?"""
    import rules
    return not p["cards"] and any(a["mb"] >= rules.OTHER_LEAST and "nvidia" not in a["name"].lower() for a in p.get("adapters", []))


def words(p):
    """The PC in plain sentences. When an engine was tried (rules.use_engine), the cards it can really use count."""
    import rules
    gb = sizes.whole
    tried, can = p.get("engine") is not None, rules.engine_cards(p)
    n = ["%s with %s of its own memory" % (c["name"], gb(c["mb"])) for c in (can or p["cards"])]
    others = p["other_cards"]
    card = " and ".join(n)
    if n and tried and not can:
        card += ". The chosen engine can't use %s, so models run on the processor" % ("it" if len(n) == 1 else "them")
    elif not n and others:
        card = "%s. %s, so models run on the processor" % (" and ".join(others), "The chosen engine can't use %s for models" % ("it" if len(others) == 1 else "them") if tried else "Its driver doesn't answer; the one from nvidia.com solves that. Until then the card can't be used" if any("nvidia" in s.lower() for s in others) else "That is too little memory of its own for models")
        if rules.shared(p):
            card = "%s. %s" % (" and ".join(others), "These graphics are built in. Until the engine is here, everything is planned for the processor" if other_card(p) and not tried else "Built-in graphics have too little memory of their own for models, so models run on the processor")
        elif rules.coming(p):
            card += ". An engine of the kind \"Vulkan\" can use a card like this. If the one here is of that kind, a newer driver for the card often solves it"
    return {"card": card or "No graphics card found that can run models. They run on the processor",
            "ram": gb(p["ram_mb"]), "cpu": p["cpu"], "room": ", ".join("%s %s free" % (d["path"][:2], sizes.said(d["free_gb"] * sizes.GB)) for d in p["drives"])}


if __name__ == "__main__":
    import json
    print(json.dumps(look(), indent=1))
