# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""pc_look.py (0.2.25, P3) - looks once at the PC itself: is something holding it back that the person can put right? A graphics card on half its lanes, memory slower than it was made for, one memory stick alone,
unexpected stops and what Windows wrote about them, an old BIOS. It only reads and says it, in plain words. It never changes a setting, and what is only a guess is called one.
data/pc-look.json: the notes and what was hidden. No serial numbers, no names of the person or the PC."""
import ctypes as C, json, os, re, subprocess, threading, time

K = None
LOCK = threading.Lock()
AGAIN, DAYS = 30 * 86400, 30
SPEEDS = {2133, 2400, 2666, 2800, 2933, 3000, 3200, 3466, 3600, 3733, 3800, 4000, 4133, 4266, 4400, 4600, 4800, 5200, 5600, 6000, 6200, 6400, 6600, 6800, 7000, 7200, 7600, 7800, 8000, 8200, 8400}
CARD = {0x10E, 0x113, 0x116, 0x117, 0x119, 0x141, 0x142}                   # Windows' stop codes that name the graphics card or its driver
HARD = {0x124: "a fault of the hardware", 0x101: "a processor that didn't answer", 0x1A: "a fault in the memory", 0x9C: "a fault of the hardware"}
ASK = r"""$ErrorActionPreference='SilentlyContinue'; $s=(Get-Date).AddDays(-%d)
$o=@{}; $o.ram=@(Get-CimInstance Win32_PhysicalMemory | %% { @{gb=[math]::Round($_.Capacity/1GB); now=[int]$_.ConfiguredClockSpeed; part=[string]$_.PartNumber; bank=[string]$_.BankLabel+' '+[string]$_.DeviceLocator} })
$b=Get-CimInstance Win32_BIOS; $o.bios=$b.ReleaseDate.ToString('yyyy-MM-dd'); $m=Get-CimInstance Win32_BaseBoard; $o.board=[string]$m.Manufacturer+' '+[string]$m.Product
$o.stops=@(Get-WinEvent -FilterHashtable @{LogName='System';StartTime=$s;ProviderName='Microsoft-Windows-Kernel-Power';Id=41} | %% { @{t=$_.TimeCreated.ToString('yyyy-MM-dd HH:mm'); code=[int64]$_.Properties[0].Value} })
$o.hard=@(Get-WinEvent -FilterHashtable @{LogName='System';StartTime=$s;ProviderName='Microsoft-Windows-WHEA-Logger';Level=1,2}).Count
$o.reset=@(Get-WinEvent -FilterHashtable @{LogName='System';StartTime=$s;ProviderName='nvlddmkm';Id=153}).Count
$o | ConvertTo-Json -Depth 4 -Compress""" % DAYS


def start(k):
    global K
    K = k


def _file():
    return os.path.join(K.DATA, "pc-look.json")


def links():
    """[{name, now, most}]: how many lanes each NVIDIA card uses, and could use. The speed of a lane isn't told: a resting card slows it down by itself."""
    out = []
    try:
        import gpu_info
        rows, d = gpu_info.cards() or [], gpu_info._nv["dll"]
        for r in rows:
            h, a, b = C.c_void_p(), C.c_uint(), C.c_uint()
            if not (d.nvmlDeviceGetHandleByIndex_v2(int(r["index"]), C.byref(h)) or d.nvmlDeviceGetCurrPcieLinkWidth(h, C.byref(a)) or d.nvmlDeviceGetMaxPcieLinkWidth(h, C.byref(b))):
                out.append({"name": r["name"], "now": a.value, "most": b.value})
    except Exception:
        pass
    return out


def read():
    """What is there. Read only, no administrator needed."""
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ASK], capture_output=True, timeout=60, creationflags=0x08000000, stdin=subprocess.DEVNULL)
    d = json.loads(r.stdout.decode("utf-8", "replace") or "{}")
    d["links"] = links()
    return d


# ---- network ports: Windows has about 16,000 for all programs together; when they are used up, nothing on the PC reaches anything for some minutes
ROOM, NEAR = 16384, 0.6


def _table(udp):
    """[(state, local port, other port, program number)] from Windows itself. Numbers only, no addresses."""
    f = C.windll.iphlpapi.GetExtendedUdpTable if udp else C.windll.iphlpapi.GetExtendedTcpTable
    out = []
    for fam, size, at in ((2, 12, (4, 8)), (23, 28, (20, 24))) if udp else ((2, 24, (0, 8, 16, 20)), (23, 56, (48, 20, 44, 52))):
        n = C.c_ulong(0); f(None, C.byref(n), False, fam, 1 if udp else 5, 0)
        for _ in range(3):
            n.value += 40000; b = C.create_string_buffer(n.value)
            if not f(b, C.byref(n), False, fam, 1 if udp else 5, 0):
                break
        else:
            continue
        raw = b.raw; one = lambda o: int.from_bytes(raw[o:o + 4], "little"); port = lambda o: int.from_bytes(raw[o:o + 2], "big")
        for k in range(one(0)):
            o = 4 + k * size
            out.append((0, port(o + at[0]), 0, one(o + at[1])) if udp else (one(o + at[0]), port(o + at[1]), port(o + at[2]), one(o + at[3])))
    return out


def ports(tcp=None, udp=None, name=None):
    """{"tcp": [how many are in use, program, its share], "udp": ...}. A closed connection has no owner any more: it counts for the program on this PC it went to."""
    name, out = name or _name, {}
    for kind, rows in (("tcp", tcp if tcp is not None else _table(False)), ("udp", udp if udp is not None else _table(True))):
        door = {l: pid for st, l, o, pid in rows if st == 2}; by, used = {}, set()          # 2 = waits for callers
        for st, l, o, pid in rows:
            if st == 2 or l < 65536 - ROOM or l in door or l in used:
                continue
            used.add(l); who = pid or door.get(o) or 0; by[who] = by.get(who, 0) + 1
        top = max(by, key=by.get) if by else 0
        out[kind] = [len(used), (name(top) if top else "") or "", by.get(top, 0)]
    return out


def _name(pid):
    h = C.windll.kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return ""
    try:
        b, n = C.create_unicode_buffer(600), C.c_ulong(600)
        return os.path.splitext(os.path.basename(b.value))[0] if C.windll.kernel32.QueryFullProcessImageNameW(h, 0, b, C.byref(n)) else ""
    finally:
        C.windll.kernel32.CloseHandle(h)


def port_watch(now=None):
    """Every few minutes, quick. Only when they run low is it written down who has them."""
    try:
        for kind, (n, who, share) in (now or ports()).items():
            if n < ROOM * NEAR:
                continue
            with LOCK:
                d = K.jload(_file(), {}); old = d.get("ports") or {}
                if n > old.get("n", 0) or time.time() - old.get("t", 0) > DAYS * 86400:
                    d["ports"] = {"t": time.time(), "n": n, "who": who if share > n / 3 else "", "share": share, "kind": kind}; K.jsave(_file(), d)
                    K.log("network ports: %d of %d in use (%s), most by %s (%d)" % (n, ROOM, kind, who or "?", share))
    except Exception as e:
        K.log("network ports: " + type(e).__name__)


def _low(p, now):
    if not p or now - p.get("t", 0) > DAYS * 86400:
        return []
    who = p.get("who") or ""
    return [{"id": "ports-%s" % (re.sub(r"\W+", "", who) or "x"), "text": "Windows nearly ran out of network ports: %d of about %d were in use%s. When they are used up, programs, pages and models can't be reached for some minutes." % (p["n"], ROOM, ", most of them by %s" % who if who else ""),
             "do": "Close %s and open it again; if it comes back, look for a newer version of it." % who if who else "A restart of the PC clears it."}]


def rated(part):
    """What a memory stick was made for, from its own part number ("CMK64GX5M4B6600C32" -> 6600), or None."""
    return next((int(x) for x in re.findall(r"(?<!\d)(\d{4})(?!\d)", str(part)) if int(x) in SPEEDS), None)


def _day(t):
    d = time.strptime(t[:10], "%Y-%m-%d")
    return "%d %s" % (d.tm_mday, ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")[d.tm_mon - 1])


def notes(d, now=None):
    """-> [{"id", "text", "do"}], the weightiest first. Nothing found = []."""
    now, out = now or time.time(), []
    stops = [x for x in d.get("stops") or [] if x.get("code")]; bare = len(d.get("stops") or []) - len(stops); card = [x for x in stops if x["code"] in CARD]; hard = [HARD[x["code"]] for x in stops if x["code"] in HARD]
    if stops:
        n = len(stops); why = "Windows named the graphics card or its driver" if card else "Windows named %s" % hard[0] if hard else "Windows gave the code 0x%X" % stops[0]["code"]
        out.append({"id": "stops-" + stops[0]["t"][:10], "text": "This PC stopped by itself %s. %s." % ("on " + _day(stops[0]["t"]) if n == 1 else "%d times in the last %d days, last on %s" % (n, DAYS, _day(stops[0]["t"])), why),
                    "do": "Install the newest graphics driver, and check that the card and its power plug sit firmly." if card else "If you raised the speed of the processor or the memory in the BIOS, set it back once and see whether it stays away." if hard else "If it happens again, write down what was running."})
    elif bare >= 3:
        out.append({"id": "off-%d" % bare, "text": "This PC went off %d times in the last %d days without Windows being shut down, and nothing says why." % (bare, DAYS), "do": "If you didn't hold the power button: check the power cable and the power supply."})
    if (d.get("hard") or 0) and not hard:
        out.append({"id": "hard", "text": "Windows noted %d fault%s of the hardware in the last %d days." % (d["hard"], "" if d["hard"] == 1 else "s", DAYS), "do": "If you raised the speed of the processor or the memory in the BIOS, set it back once and see whether it stays away."})
    if (d.get("reset") or 0) >= 5 and not card:
        out.append({"id": "resets", "text": "The driver of the graphics card reported a fault %d times in the last %d days." % (d["reset"], DAYS), "do": "Install the newest graphics driver, and check that the card and its power plug sit firmly."})
    for x in d.get("links") or []:
        if x["most"] >= 8 and 0 < x["now"] <= x["most"] / 2:
            out.append({"id": "lanes-%s-%d" % (re.sub(r"\W+", "", x["name"]), x["now"]), "text": "The %s is connected with %d of its %d lanes. Models load slower that way, and a model that is spread over two cards or the memory answers slower." % (x["name"].replace("NVIDIA GeForce ", ""), x["now"], x["most"]),
                        "do": "That is normal in a small slot. In the big slot next to the processor it means the card doesn't sit right: switch the PC off, take it out and push it in again."})
    ram = [x for x in d.get("ram") or [] if x.get("gb")]; made = [rated(x.get("part")) for x in ram]; runs = [x["now"] for x in ram if x.get("now")]
    if ram and all(made) and runs and min(runs) < 0.8 * min(made):
        out.append({"id": "memory-%d" % min(runs), "text": "The memory runs at %d, but it is made for %d. That slows down every model that doesn't fit on the graphics card completely." % (min(runs), min(made)),
                    "do": "The setting is in the BIOS and is called XMP or EXPO. " + ("With %d sticks the full speed often doesn't hold; one step below it is fine too." % len(ram) if len(ram) > 2 else "It is off after a BIOS update.")})
    if len(ram) == 1 and ram[0]["gb"] >= 8:
        out.append({"id": "one-stick", "text": "There is one memory stick in this PC. Two of the same kind work about twice as fast together.", "do": "Only worth it when you use models that don't fit on the graphics card."})
    try:
        old = (now - time.mktime(time.strptime(d.get("bios") or "", "%Y-%m-%d"))) / 86400 / 365.25
    except (ValueError, OverflowError):
        old = 0
    if old > 4 or old > 2 and out:          # an old BIOS alone is no fault
        out.append({"id": "bios-" + d["bios"], "text": "The BIOS of the mainboard%s is from %s." % (" (%s)" % " ".join(d["board"].split()) if (d.get("board") or "").strip() else "", d["bios"][:4]),
                    "do": "A newer one often cures %s. The maker's page has it. Do it only with the exact file for your board, and don't switch off meanwhile." % ("such stops" if stops or bare >= 3 else "memory and card trouble")})
    return out


def look():
    with LOCK:
        try:
            got = notes(read())
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            K.log("look at the PC: " + type(e).__name__); return None
        d = K.jload(_file(), {}); d.update(when=time.time(), notes=got); K.jsave(_file(), d)
        K.log("look at the PC: %d notes" % len(got))
        return got


def view():
    d = K.jload(_file(), {}); hide = d.get("hide") or []; all_ = (d.get("notes") or []) + _low(d.get("ports"), time.time()); n = [x for x in all_ if x["id"] not in hide]
    return {"when": d.get("when"), "notes": n, "hidden": len(all_) - len(n), "new": bool([x for x in n if x["id"] not in (d.get("told") or [])])}


def handle(b):
    a = b.get("do")
    if a == "look":
        if look() is None:
            return dict(view(), error="Windows didn't answer. Try again in a moment.")
    elif a in ("hide", "told", "all"):
        with LOCK:
            d = K.jload(_file(), {}); ids = [x["id"] for x in (d.get("notes") or []) + _low(d.get("ports"), time.time())]
            if a == "all":
                d["hide"] = []
            else:
                k = "hide" if a == "hide" else "told"; d[k] = sorted(set(d.get(k) or []) | ({str(b.get("id"))} & set(ids) if a == "hide" else set(ids)))
            K.jsave(_file(), d)
    return view()


def words():
    """For the chat's own look at this PC. "" = nothing to say."""
    return " ".join(x["text"] + " " + x["do"] for x in view()["notes"])


def later():
    """Once a month and once after each start of the PC (it may have stopped by itself): when everything is up and nobody is waiting for an answer."""
    def run():
        time.sleep(180)
        for _ in range(200):
            if not K.state.get("live") and not K.reply_streaming():
                break
            time.sleep(30)
        d = K.jload(_file(), {})
        if time.time() - (d.get("when") or 0) > AGAIN or (d.get("when") or 0) < time.time() - C.windll.kernel32.GetTickCount64() / 1000:
            look()
        while True:
            port_watch(); time.sleep(300)
    threading.Thread(target=run, daemon=True).start()
C.windll.kernel32.GetTickCount64.restype = C.c_ulonglong
C.windll.kernel32.OpenProcess.restype = C.c_void_p
C.windll.kernel32.CloseHandle.argtypes = [C.c_void_p]
C.windll.kernel32.QueryFullProcessImageNameW.argtypes = [C.c_void_p, C.c_ulong, C.c_wchar_p, C.c_void_p]
