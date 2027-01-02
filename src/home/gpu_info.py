# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# gpu_info.py - card numbers and per-program card memory, read inside this process (no nvidia-smi or PowerShell started).
# cards() = same rows as home_server.gpus(). process_memory() = same rows as gpumem_probe's PowerShell. None = can't, use the old way.
import ctypes as C, os, re, threading, time
_L = threading.Lock()
GONE = (15, 16)      # NVML: "GPU is lost" and "needs a restart"
_nv = {"dll": None, "bad": False, "worked": False, "names": {}, "lost": {}, "t": 0.0}      # lost = {card number: name or ""}: the driver counts them, but they don't answer any more


class _Mem(C.Structure):
    _fields_ = [("version", C.c_uint), ("total", C.c_ulonglong), ("reserved", C.c_ulonglong), ("free", C.c_ulonglong), ("used", C.c_ulonglong)]


class _Util(C.Structure):
    _fields_ = [("gpu", C.c_uint), ("memory", C.c_uint)]


def windows_names():
    """The NVIDIA cards Windows knows, by name. A card that has dropped out is still among them until the PC is restarted."""
    class D(C.Structure):
        _fields_ = [("cb", C.c_ulong), ("name", C.c_wchar * 32), ("text", C.c_wchar * 128), ("flags", C.c_ulong), ("id", C.c_wchar * 128), ("key", C.c_wchar * 128)]
    seen, i = {}, 0
    try:
        while i < 64:
            d = D(); d.cb = C.sizeof(D)
            if not C.windll.user32.EnumDisplayDevicesW(None, i, C.byref(d), 0):
                break
            if "nvidia" in d.text.lower():
                seen[d.key.rsplit("\\", 1)[0].lower() or i] = d.text      # one card has a row for each of its outputs, all under one key
            i += 1
    except Exception:
        pass
    return list(seen.values())


def lost():
    """[{"index", "name"}] of the cards that have dropped out; the name is "" when nothing knows it any more. Asks nothing itself: what the last cards() found."""
    return [{"index": i, "name": n} for i, n in sorted(_nv["lost"].items())]


def _missing(gone, here):
    """{number: name} for the cards that don't answer: as they were called before, else what Windows knows beside the ones that answer."""
    rest = windows_names() if any(i not in _nv["names"] for i in gone) else []
    for n in here:
        if n in rest:
            rest.remove(n)
    return {i: _nv["names"].get(i) or (rest[0] if len(set(rest)) == 1 else "") for i in gone}


def cards():
    with _L:
        if _nv["bad"]:
            return None
        try:
            d = _nv["dll"]
            if d is None:
                d = C.WinDLL(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvml.dll"))
                if d.nvmlInit_v2():
                    raise OSError("nvml init")
                _nv["dll"] = d
            n = C.c_uint()
            if d.nvmlDeviceGetCount_v2(C.byref(n)):
                raise OSError("count")
            out, gone = [], {}
            for i in range(n.value):
                h, name, m, u = C.c_void_p(), C.create_string_buffer(96), _Mem(), _Util()
                m.version = C.sizeof(_Mem) | (2 << 24)
                if e := d.nvmlDeviceGetHandleByIndex_v2(i, C.byref(h)) or d.nvmlDeviceGetName(h, name, 96) or d.nvmlDeviceGetMemoryInfo_v2(h, C.byref(m)):
                    gone[i] = e; continue      # this one doesn't answer; the others count all the same
                f, v = getattr(d, "nvmlDeviceGetPcieReplayCounter", None), C.c_uint()
                if f and (e := f(h, C.byref(v))) in GONE:
                    gone[i] = e; continue      # a lost card can still give its old name, memory and load; this question goes to the card itself
                util = str(u.gpu) if not d.nvmlDeviceGetUtilizationRates(h, C.byref(u)) else "0"
                out.append({"index": str(i), "name": name.value.decode(), "used": str(m.used >> 20), "total": str(m.total >> 20), "free": str(m.free >> 20), "util": str(u.gpu) if util != "0" else "0"})
            _nv["names"].update({int(g["index"]): g["name"] for g in out})
            sure = {i for i, e in gone.items() if e in GONE}
            if gone and not sure:      # the driver may only be restarting: called missing when it lasts
                _nv["since"] = _nv.get("since") or time.monotonic()
                if time.monotonic() - _nv["since"] < 30:
                    if out: _nv["dll"] = None; return out
                    raise OSError("no card answers")
            else:
                _nv["since"] = 0
            _nv["lost"] = _missing(gone, [g["name"] for g in out]) if gone else {}
            if gone and time.monotonic() - _nv["t"] > 60:
                _nv["dll"], _nv["t"] = None, time.monotonic()      # asked anew now and then, so a card that is back is seen
            _nv["worked"] = True
            return out
        except Exception:
            if _nv["dll"] is None and not _nv["worked"]:
                _nv["bad"] = True  # no NVIDIA driver here: don't try again
            _nv["dll"] = None  # driver restarted or updated: start fresh next time
            return None


def power():
    """{card number: calculating units x top speed, in millions}: how fast each card is, as the driver itself tells it. {} = not known."""
    out = {}
    for g in cards() or []:
        with _L:
            try:
                d, h, n, mhz = _nv["dll"], C.c_void_p(), C.c_uint(), C.c_uint()
                if not (d.nvmlDeviceGetHandleByIndex_v2(int(g["index"]), C.byref(h)) or d.nvmlDeviceGetNumGpuCores(h, C.byref(n)) or d.nvmlDeviceGetMaxClockInfo(h, 0, C.byref(mhz))):
                    out[int(g["index"])] = n.value * mhz.value / 1e6
            except Exception:   # an old driver without this question
                pass
    return out


class _Val(C.Structure):
    _fields_ = [("status", C.c_ulong), ("pad", C.c_ulong), ("large", C.c_longlong)]


class _Item(C.Structure):
    _fields_ = [("name", C.c_wchar_p), ("v", _Val)]


def process_memory(min_mb=30):
    """[{pid, luid, kind: 'dedicated usage'|'shared usage', mb}] or None."""
    try:
        p = C.WinDLL("pdh"); q = C.c_void_p()
        if p.PdhOpenQueryW(None, None, C.byref(q)):
            return None
        try:
            cs = []
            for kind in ("Shared Usage", "Dedicated Usage"):
                c = C.c_void_p()
                if p.PdhAddEnglishCounterW(q, "\\GPU Process Memory(*)\\" + kind, None, C.byref(c)):
                    return None
                cs.append((kind.lower(), c))
            if p.PdhCollectQueryData(q):
                return None
            out = []
            for kind, c in cs:
                size, n = C.c_ulong(0), C.c_ulong(0)
                p.PdhGetFormattedCounterArrayW(c, 0x400, C.byref(size), C.byref(n), None)  # 0x400 = PDH_FMT_LARGE
                buf = C.create_string_buffer(size.value or 1)
                if p.PdhGetFormattedCounterArrayW(c, 0x400, C.byref(size), C.byref(n), buf):
                    continue
                for it in C.cast(buf, C.POINTER(_Item))[:n.value]:
                    m = re.match(r"pid_(\d+)_.*luid_0x[0-9a-f]+_0x([0-9a-f]+)", it.name or "", re.I)
                    if m and it.v.status in (0, 1) and it.v.large > min_mb * 2**20:
                        out.append({"pid": int(m.group(1)), "luid": m.group(2).lower(), "kind": kind, "mb": round(it.v.large / 2**20)})
            return out
        finally:
            p.PdhCloseQuery(q)
    except Exception:
        return None
