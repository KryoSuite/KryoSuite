# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# rules.py - works out the engine settings for one model on this PC. Only from what pc.py measured and what the model file says about itself.
# No list of known PCs, cards, processors or models. Every number below is a general rule and says why it is there.
import re
import pc  # it makes the app's own files findable
import os as _o, sys as _s; _s.path += [x for x in (_o.path.join(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))), *p) for p in (("app", "home"), ("home",))) if _o.path.isfile(_o.path.join(x, "sizes.py")) and x not in _s.path]      # LAST: the setup's own files win
import sizes  # one way of counting GB

MIB = 1 << 20
SCREEN = 2048           # MB that stay free on a card with a screen on it: Windows, the browser and videos need them
OTHER = 512             # MB that stay free on every other card
AIR, AIR_FROM = 512, 12000     # MB more beside the screen, on cards from this size on: other programs move by 700 MB within minutes (measured)
LONG, PART, PART_FAST = 65536, 0.12, 0.8       # rather this long a chat with at most this part of a model of many parts in normal memory than a shorter one, while it keeps this share of its speed
WORK = 800              # MB of working room the engine takes on the first card (measured: 0.7 to 0.9 GB)
WORK_MORE = 400         # and on each further card
Q8 = 34 / 32            # bytes per number in the chat memory at q8_0
MEMORY = (131072, 65536, 32768, 16384, 8192)      # chat memory sizes, in tokens
LONGER = False          # 0.2.25 (P6): longer chats for models whose chat memory was counted too high (Qwen3.8 27B, Nano, renamed Qwen3.5). Off until one real load at full length with its speed is measured. What was counted too LOW is right in any case.
PLACES = 4              # answers at once, what the engine sets up by itself
SSD_OK = 250            # MB/s: a table may only stay on a disk that is at least this fast
SMALL = 1500            # MB: a card with less room than this is no help, the engine's working room alone takes half of it
TINY_CARD, TINY_FREE, TINY_WORK, TINY_LEAST = 4096, 256, 400, 1000      # cards up to 4 GB without a screen (measured on a made-up 2 GB card): 256 MB stay free, the engine works in steps of 512 and needs 200 to 330 MB of working room, and 1 GB of room already helps
OTHER_LEAST = 4096      # MB of its own that a card of another maker than NVIDIA needs, so that its engine is offered
OWN_PART = 0.75         # a card has its own memory when Windows counts at least this part of what the engine lists; built-in graphics borrow normal memory
CARD_USE, RAM_USE = 0.65, 0.8       # part of the measured memory speed that arrives when a model writes (seen: 0.6 to 0.7 on cards, 0.8 to 0.9 in normal memory)
BESIDE = 130            # MB read for each word part besides the model itself: its chat memory and working buffers. Nothing for a big model, an eighth for a small one (measured on two cards, 2 and 12 GB: 24.3 where 27.3 was guessed, 193 where 225 was)
LAYER = 0.00005         # seconds each layer takes besides the reading
ACTIVE = 1 / 8          # part of a mixture's experts read for each word part, when the file doesn't say it; most read less
BANDS = (30, 20, 10, 5)     # word parts a second: from 30 it feels quick, under 20 it is slow to follow. The speed is guessed, so only these steps count.
FULL = 20               # word parts a second that must be left when a chat is full
BACK = 0.35             # part of a card's memory speed that arrives when the chat so far is read again for each word part (measured: 125 of 360 GB/s, the same at 30, 63 and 128 thousand)
READER_WORK = 300       # MB of working room of the picture reader (measured: 281)
SHARED = 1500           # MB of working room on each card when a model with fixed states is shared between cards (seen: about 3 GB on two; the old count of the chat hid it)
THINK = 4096            # word parts of thinking after which a model that tends not to come to an end has to answer
MEASURED = {               # bytes of the model file: (GB of the card, how long a chat, MB the engine really took at most with it, the chat full and a picture read)
    5627045248: (10, 65536, 7530), 2707514688: (6, 24576, 3566)}          # Qwen3.5 9B and 4B: 37.7 and 69.1 word parts a second when full
CLOSE = 27             # word parts a second that count as nearly the first of these


def windows_mb(ram_mb):
    """Normal memory that stays free for Windows and the person's other programs, at least."""
    return int(max(4096, min(8192, ram_mb * 0.3)))


def reserve_mb(pc):
    """The same, with what is really in use on this PC now and 1 GB of air. At most half the memory: more than that is a big program that happens to be open."""
    least = windows_mb(pc["ram_mb"])
    return int(max(least, min(pc.get("ram_busy_mb", 0) + 1024, pc["ram_mb"] * 0.5)))


# ---------------- which cards the chosen engine can use, and under which names
def listed(text):
    """What "llama-server --list-devices" prints -> [{"device", "name", "mb", "free_mb"}]. Any kind of engine, no list of known ones. Without memory = not a card; RPC = another PC, never used."""
    rows = re.findall(r"(?m)^[ \t]+([A-Za-z]+\d+): (.+) \((\d+) MiB, (\d+) MiB free\)\s*$", text)
    return [{"device": d, "name": n.strip(), "mb": int(m), "free_mb": int(f)} for d, n, m, f in rows if int(m) and not d.upper().startswith("RPC")]


def _plain(name):
    """A card's name for comparing: the makers' marks and spaces don't count."""
    return re.sub(r"\((r|tm|c)\)|[^a-z0-9]|nvidia|graphics", "", name.lower())


def match(pc, devices):
    """The engine's devices put together with the cards that were measured: by name, then by memory, then by what is free on them. Each measured card at most once for each kind of engine part (CUDA, Vulkan ...).
    -> [cards], as in pc["cards"] with "device" and "kind". Only cards with memory of their own; all of one kind, so the same card is never counted twice."""
    known = [dict(c, own=c["mb"]) for c in pc["cards"]]
    names = [c["name"] for c in known]
    known += [{"index": 100 + i, "name": a["name"], "mb": a["mb"], "free_mb": a["mb"], "display": a["display"], "speed": None, "own": a["mb"]} for i, a in enumerate(pc.get("adapters", [])) if a["name"] not in names]
    kinds = {}
    for d in devices:
        kinds.setdefault(re.match(r"[A-Za-z]+", d["device"])[0], []).append(d)
    best = []
    for kind, ds in kinds.items():
        pairs, left, rest = [], list(known), []
        near = lambda d, c: abs(d["mb"] - c["mb"]) <= 0.1 * max(d["mb"], c["mb"])
        order = kind == "CUDA"            # these are numbered as the driver does (CUDA_DEVICE_ORDER=PCI_BUS_ID), so of equal cards the first is the first
        for d in ds:
            same = [c for c in left if _plain(c["name"]) == _plain(d["name"])]
            if not same:
                rest.append(d)
                continue
            like = [c for c in same if near(d, c)] or same
            c = min(like, key=lambda c: 0 if order else abs(c["free_mb"] - d["free_mb"]))
            # equal cards that nothing tells apart: any of them may be the one with the screen
            twins = [] if order else [x for x in known if _plain(x["name"]) == _plain(c["name"]) and near(x, c) and abs(x["free_mb"] - c["free_mb"]) < 500]
            left.remove(c)
            pairs.append((d, c, c["display"] or any(x["display"] for x in twins)))
        for d in rest:                    # another spelling of the name: the memory decides
            like = [c for c in left if near(d, c)]
            if like or order and any(c["index"] < 100 for c in left):
                c = min(like or [c for c in left if c["index"] < 100], key=lambda c: abs(c["mb"] - d["mb"]))
                left.remove(c)
                pairs.append((d, c, c["display"]))
        got = [{"index": c["index"], "name": c["name"], "mb": min(d["mb"], c["mb"]), "free_mb": min(d["free_mb"], c["free_mb"]) if c["index"] < 100 else d["free_mb"], "display": on, "speed": c.get("speed"), "device": d["device"], "kind": kind} for d, c, on in pairs if c["own"] >= OWN_PART * d["mb"]]
        best.append((sum(c["mb"] for c in got), kind != "Vulkan", got))
    most = max((b[0] for b in best), default=0)         # the kind that reaches the most memory; when about equal, the maker's own before the general one
    return max((b for b in best if b[0] >= 0.9 * most), key=lambda b: (b[1], b[0]))[2] if most else []


def built_in(name):
    """Graphics inside the processor, by their name. They can be given a part of the PC's memory as their own; whether that is enough for models only the engine can tell."""
    n = " ".join(re.sub(r"\((r|tm|c)\)", " ", str(name).lower()).split())
    if "radeon" in n:
        return bool(re.search(r"\bgraphics$|\b\d{3}m$", n) and not re.search(r"\brx \d{3,}|\bpro\b", n))
    return bool(re.search(r"\bintel\b", n) and not re.search(r"\barc (pro )?[ab]\d{2,}", n))


def coming(pc):
    """The cards of other makers that the engine offered for them (Vulkan) will use, written as it lists them. [] with an NVIDIA card: then another engine is offered."""
    big = [a for a in pc.get("adapters", []) if a["mb"] >= OTHER_LEAST and "nvidia" not in a["name"].lower() and not built_in(a["name"])]
    return [] if pc["cards"] else [{"device": "Vulkan%d" % i, "name": a["name"], "mb": a["mb"], "free_mb": a["mb"]} for i, a in enumerate(big)]


def shared(pc):
    """Are the only graphics here those inside the processor?"""
    a = pc.get("adapters") or []
    return bool(a) and not pc["cards"] and all(built_in(x["name"]) for x in a)


def engine_cards(pc, engine=None):
    """The cards models may use: those the engine sees. No engine tried yet = the measured ones, for the engine that will be offered."""
    e = engine or pc.get("engine")
    if e and e.get("devices") is not None:
        return match(pc, e["devices"])
    if not pc["cards"]:
        return [] if e else match(pc, coming(pc))         # an engine that is here but gave no list: its names for the cards aren't guessed
    return [dict(c, device="CUDA%d" % c["index"], kind="CUDA") for c in pc["cards"]]


def use_engine(pc, engine):
    """Notes in pc which engine is used (what trial.about gave, with "path"). From then on every plan is made for it. -> True when that changes the plans or the engine is another one."""
    if not engine or not engine.get("ok") or engine.get("devices") is None:
        return False
    new = {"path": engine.get("path"), "build": engine.get("build"), "devices": engine["devices"]}
    tell = lambda e: e and (e["path"], e["build"], [(d["device"], d["name"], d["mb"]) for d in e["devices"]])
    changed = tell(pc.get("engine")) != tell(new)
    pc["engine"] = new
    return changed


def suits(lines, pc):
    """Do stored settings of a model name only cards that this engine has?"""
    e = pc.get("engine")
    names = [x.strip() for x in lines.get("device", "none").split(",")]
    return not e or names == ["none"] or set(names) <= {d["device"] for d in e["devices"]}


def cache_mb(ram_mb):
    """Normal memory for earlier chats that wait. The engine's own standard is 8 GB, too much for a small PC."""
    return int(max(0, min(8192, (ram_mb - windows_mb(ram_mb)) // 8 // 256 * 256)))


def shape(m):
    """The numbers that matter, added up from a model file (gguf.read)."""
    g = m["facts"]
    arch = str(g.get("general.architecture", ""))
    get = lambda k, d=None: g.get("%s.%s" % (arch, k), d)
    layers, extra = int(get("block_count", 0) or 0), int(get("nextn_predict_layers", 0) or 0)
    first_extra = layers - extra
    all_, used = int(get("expert_count", 0) or 0), int(get("expert_used_count", 0) or 0)
    s = {"active": used / all_ if all_ and used else None, "bytes": m["bytes"], "layers": layers, "train": int(get("context_length", 0) or 0) or 8192, "width": int(get("embedding_length", 0) or 0), "table": 0, "words": 0, "experts": 0, "helper": 0, "rest": 0,
         "sampling": {k.rsplit(".", 1)[1]: v for k, v in g.items() if k.startswith("general.sampling.") and isinstance(v, (int, float)) and not isinstance(v, bool)}}
    out_there, kd, vd, odd = False, {}, {}, set()
    for name, dims, size in m["tensors"]:
        b = re.match(r"blk\.(\d+)\.(.+)", name)
        i = int(b.group(1)) if b else -1
        if name.startswith("output."):
            out_there = True
        # a look-up table: only a few rows are read for each word, so it may stay on the disk. Known by its name, or by having millions of rows.
        if "_exps" not in name and size > 256 * MIB and (re.search(r"per_layer_token_embd|ngram", name) or (len(dims) > 1 and max(dims[1:]) >= 1000000)):
            s["table"] += size
        elif "nextn" in name or (extra and i >= first_extra):
            s["helper"] += size
        elif name == "token_embd.weight":
            s["words"] += size
        elif "_exps" in name:
            s["experts"] += size
        else:
            s["rest"] += size
        if b and i < first_extra and len(dims) > 1:
            if b.group(2) == "attn_k.weight":
                kd[i] = dims[1]
            elif b.group(2) == "attn_v.weight":
                vd[i] = dims[1]
            elif re.match(r"attn_(qkv|kv_|k_[ab]|v_[ab])", b.group(2)):
                odd.add(i)
    if not out_there:                    # the word list is used for the answer as well: that copy lies on the card
        s["rest"] += s["words"]
        s["tied"] = 1
    # chat memory: what each layer keeps for each token
    per = lambda x, i, d=0: (x[i] if isinstance(x, list) and i < len(x) else x if not isinstance(x, list) else d) or d
    heads, kv = get("attention.head_count", 1), get("attention.head_count_kv")
    window, pattern, shared = int(get("attention.sliding_window", 0) or 0), get("attention.sliding_window_pattern"), int(get("attention.shared_kv_layers", 0) or 0)
    s["per_token"] = s["windowed"] = 0.0
    # a layer with ssm_ parts and without attn_k/attn_v keeps nothing for each word, only a state of fixed size. Only for families that were measured: the others keep the full number, rather too much than too little.
    k = {x: int(get("ssm." + x, 0) or 0) for x in ("conv_kernel", "state_size", "group_count", "inner_size")}
    look = int(get("attention.indexer.head_count", 0) or 0) * int(get("attention.indexer.key_length", 0) or 0)       # what it keeps besides, to find the few words it reads again
    named = arch == "qwen35" and re.search(r"qwen.?3[._ ]?5(?!\d)", "%s %s" % (g.get("general.basename", ""), g.get("general.name", "")), re.I) or arch == "qwen4exp" and look          # measured before 0.2.25
    known = named or LONGER and (arch == "qwen35" or arch == "nemochonk" and look)          # 0.2.25 (P6): every qwen35 file, whatever its name; the engine itself works out the same sizes (llama-fit-params)
    still = {int(b.group(1)) for b in (re.match(r"blk\.(\d+)\.ssm_", t[0]) for t in m["tensors"]) if b} - (set() if arch == "nemochonk" else set(kd) | set(vd)) if known and all(k.values()) else set()
    full = {i: kd.get(i, vd.get(i, 0)) + vd.get(i, kd.get(i, 0)) for i in still if i in kd or i in vd}          # what was counted for them before 0.2.25
    for i in still:
        kd.pop(i, None); vd.pop(i, None)
    s["state"] = len(still) * 4 * ((k["conv_kernel"] - 1) * (k["inner_size"] + 2 * k["group_count"] * k["state_size"]) + k["state_size"] * k["inner_size"])      # bytes for one chat, as the engine makes them
    if arch == "nemochonk" and still:          # its two halves keep a state each: fitted to what the engine works out for the 95B, the only one there is
        s["state"] = len(still) * 4 * ((k["conv_kernel"] - 1) * (3 * k["inner_size"] + 4 * k["group_count"] * k["state_size"]) + 2 * k["state_size"] * k["inner_size"])
    keys = [t[1][1] for t in m["tensors"] if re.match(r"blk\.\d+\.indexer\.attn_k\.weight", t[0]) and len(t[1]) > 1] if arch == "nemochonk" else []
    look = keys[0] if keys else look
    general = lambda i: per(kv, i, per(heads, i, 1)) * (int(get("attention.key_length", 0) or s["width"] // max(1, per(heads, i, 1))) + int(get("attention.value_length", 0) or s["width"] // max(1, per(heads, i, 1))))
    twice = was = 0          # was = as KryoSuite counted before 0.2.19
    s["steady"] = int(bool(still and look))         # it reads only a few words again, so a long chat hardly slows it down
    if still and look:
        extra_at = {int(b.group(1)) for b in (re.match(r"blk\.(\d+)\.attn_k\.weight", t[0]) for t in m["tensors"]) if b and int(b.group(1)) >= first_extra}
        s["per_token"] += (len(kd) * look + len(extra_at) * (look + int(per(kv, 0, 1)) * (int(get("attention.key_length", 0) or 0) + int(get("attention.value_length", 0) or 0)))) * Q8       # the speed helper's layer keeps the same
    for i in range(max(0, first_extra - shared)):
        if i in kd or i in vd:
            n = kd.get(i, vd.get(i, 0)) + vd.get(i, kd.get(i, 0))
        elif i not in still and (i in odd or not (kd or vd or odd)):       # one joined block, or nothing known: from the general numbers
            h = per(heads, i, 1)
            n = per(kv, i, h) * (int(get("attention.key_length", 0) or s["width"] // max(1, h)) + int(get("attention.value_length", 0) or s["width"] // max(1, h)))
        else:
            n = 0                        # a layer without word-by-word memory
        small = window and (bool(pattern[i]) if isinstance(pattern, list) and i < len(pattern) else bool(pattern) and isinstance(pattern, int) and (i + 1) % pattern != 0)
        s["windowed" if small else "per_token"] += n * Q8
        was += 0 if small else (full[i] if i in full else general(i) if i in still and i in odd else n) * Q8
        if arch == "qwen35" and not still and i in odd and i not in kd:
            twice += n * Q8                  # counted for the memory to be safe, but not read again for each word part
    if arch == "bailingmoe3" and isinstance(kv, list) and not all(kv):          # 0.2.27: Ling 3 keeps words only in every fourth layer, and there one short row for each; the others keep a state of fixed size. The engine's own sizes: 57 MB at 16K and 19 MB for each chat
        s["was"] = was = s["per_token"] = sum(1 for n in kv if n) * int(get("attention.key_length", 0) or 0) * Q8
        side, head = int(per(heads, 0, 1)), int(get("kda.head_dim", 0) or 0)
        s["state"] = sum(1 for n in kv if not n) * 4 * side * head * (head + 3 * (k["conv_kernel"] - 1))
    if twice:
        s["again"] = s["per_token"] - twice
    rounds = max(1, int(get("num_loops", 1) or 1))          # 0.2.25 (P6): a model that goes through its layers more than once keeps the chat once for every round
    s["was"] = was if still else (s["per_token"] if rounds > 1 else was)
    s["per_token"] *= rounds; s["windowed"] *= rounds
    s["window"] = window
    return s


def _memory(s, ctx):
    """MB of chat memory for ctx tokens."""
    return (s["per_token"] * ctx + s["windowed"] * min(ctx, s["window"] * PLACES + 512) + s.get("state", 0) * PLACES) / MIB


def as_before(s):
    """The same model as KryoSuite counted it before 0.2.19, or None when nothing changed. Only to recognise settings it made itself."""
    return dict(s, per_token=s["was"], state=0, steady=0, again=0, old=True) if s.get("was") and (s["was"] > s["per_token"] or s["was"] * 2 <= s["per_token"]) else None


def full_speed(s, ctx, first, cards):
    """Word parts a second when a chat of this length is full. first = the speed at its start; None = not known."""
    if not first or not cards or not all(c.get("speed") for c in cards):
        return None
    again = 0 if s.get("steady") else (s.get("again") or s["per_token"]) * ctx + s["windowed"] * min(ctx, s["window"])
    return round(1 / (1 / first + sum(again / len(cards) / (c["speed"] * 1e6 * BACK) for c in cards)), 1)


def _gb(mb):
    return sizes.said_mb(mb)


def speed(s, over, cards, keep, ram_speed):
    """Word parts a second, guessed: what has to be read for each one, divided by how fast that memory is. over = MB that don't fit on the cards. None = not known."""
    total, experts, active = (s["rest"] + s["experts"]) / MIB, s["experts"] / MIB, s.get("active") or ACTIVE
    if not cards:
        over = total
    out = min(over, experts)              # the experts go to normal memory first
    slow = out * active + max(0, over - out)
    fast = total - experts - max(0, over - out) + (experts - out) * active
    t = s["layers"] * LAYER
    if over > 0:
        if not ram_speed:
            return None
        t += slow * MIB / 1e6 / (ram_speed * RAM_USE)
    if cards and all(c.get("speed") for c in cards):
        room = sum(c["mb"] - keep(c) for c in cards)
        t += sum((fast + BESIDE) * (c["mb"] - keep(c)) / room / (c["speed"] * CARD_USE) for c in cards) * MIB / 1e6
    elif cards and not over:
        return None                       # with a part in normal memory that part decides, also when the card isn't known
    return round(1 / t, 1) if t > 0 else None


def leave_mb(c, engine_runs=False):
    """MB of this card that belong to everything else, for good: the larger of an everyday evening (desktop, browser, a chat program with a stream: 2 GB, a sixth of a small card) and what is in use right now, plus 0.5 GB of air for Windows.
    engine_runs = a model of ours is loaded, so what is in use says nothing about the others."""
    used = 0 if engine_runs else max(0, c["mb"] - c["free_mb"])
    if c["mb"] <= 4096 and not c.get("display"):        # a small card without a screen: what sits there is a driver's few MB. Counted on top of the half GB they put a whole 2 GB card out of use (0.2.27: 48 MB were enough)
        return used + TINY_FREE
    return max(min(SCREEN, c["mb"] // 6) if c.get("display") else 0, used) + OTHER


def tiny(c):
    """A small card on which nothing is drawn."""
    return c["mb"] <= TINY_CARD and not c.get("display")


def roomy(pc):
    """The same PC, planned with room for the person's other programs."""
    return dict(pc, leave=True)


SHARE_TABLE, SHARE_PARTS = 0.15, 0.33     # of the planned speed really there on the processor alone, for a model of many parts with and without a table (32 GB PC: 2.8 of 18.6, 5.7 of 17.3)
NO_CARD = "better"     # what comes first without a card: "better" = the better one of the small models, "quicker" = the quickest one, the better one is then offered as smarter
SLOWLY = "slow: for short questions, not for long work"


def say_words(p):
    """Words a second as a sentence may promise them, or None. The plan is too hopeful for some models, so only the share that was measured is said."""
    return max(1, round(p["speed"] * p.get("said", 0.75))) if p.get("speed") and p["fit"] != "processor" and not p.get("half_known") else None


def _v(p):
    """The speed to compare models with."""
    return p["pace"] if p.get("pace") is not None else p.get("speed")


EYES, EYES_MB = {"qwen3vl_merger": 1024}, 8000      # kinds of picture readers that see too little by themselves, and the least card this was measured for


def eyes(reader):
    """The least number of parts this picture reader should cut a picture into, or None. By its own header, never by its name."""
    try:
        import gguf
        return EYES.get(gguf.read(reader)["facts"].get("clip.projector_type"))
    except Exception:        # not there yet, or not readable: as before
        return None


def plan(pc, s, pictures=0, disk=None, path=None, reader=None, draft=0, draft_path=None):
    """pc = pc.look(), s = shape(...), pictures = bytes of the picture reader, disk = measured MB/s of the drive the model is on.
    -> {"fit": card|shared|processor|no, "good": bool, "why": plain words, "ctx", "ram_mb", "speed": guessed or None, "pictures": bool, "close_first": bool, "table_on_disk", "lines": {...}}"""
    keep = (lambda c: leave_mb(c, pc.get("engine_runs")) + (AIR if c.get("display") and c["mb"] >= AIR_FROM and pc.get("air", True) else 0)) if pc.get("leave") else (lambda c: SCREEN if c.get("display") else OTHER)
    found = engine_cards(pc)
    cards = sorted([c for c in found if c["mb"] - keep(c) >= (TINY_LEAST if pc.get("leave") and tiny(c) else SMALL)], key=lambda c: (-(c["mb"] - keep(c)), c["index"]))
    usable = pc["ram_mb"] - reserve_mb(pc)
    body, table, words, pic = (s["rest"] + s["experts"]) / MIB, s["table"] / MIB, s["words"] / MIB, pictures / MIB
    lens = pic + (0 if s.get("old") else READER_WORK) if pic else 0               # the picture reader on a card: with its working room
    helper = s["helper"] / MIB + (max(400, 2 * PLACES * s.get("state", 0) / MIB) if s["helper"] else 0)          # it keeps the fixed states of two word parts more
    apart = bool(draft) and not helper                   # a speed helper in a file of its own (dflash)
    if apart:
        helper = draft / MIB + 600
    sizes = [c for c in MEMORY if c <= s["train"]] or [s["train"]]
    little = bool(pc.get("leave") and cards and all(tiny(c) for c in cards))
    need = lambda ctx, n: body + _memory(s, ctx) + (max((TINY_WORK if little else WORK) + WORK_MORE * (n - 1), SHARED * n if n > 1 and s.get("state") and not s.get("old") else 0) if n else 500)       # without a card less working room is enough
    spare = lambda c: TINY_FREE if pc.get("leave") and tiny(c) else max(OTHER, keep(c) - (0 if pc.get("engine_runs") else c["mb"] - c["free_mb"])) if pc.get("leave") else keep(c) - min(c["mb"] - c["free_mb"], keep(c) // 2) if c.get("display") else keep(c)     # the engine leaves this much on top of what is in use already
    def holds(c):
        """What the engine will really put on this card. With more in use than half of what stays free it stops earlier, and a part would land in normal memory: far slower. A lot in use (a game) is asked to be closed instead."""
        used = 0 if pc.get("engine_runs") else min(c["mb"] - c["free_mb"], keep(c) + 1024) if c.get("display") else 0
        return c["mb"] - max(keep(c), used + spare(c) if used else 0)
    room = lambda cs: sum(c["mb"] - keep(c) for c in cs)
    use, ctx, pic_on, help_on, fit = [], 0, bool(pictures), bool(helper), None

    def on_cards(extra, least):
        for c in sizes:
            if c < least:
                break
            for one in sorted(cards, key=lambda c: -(c.get("speed") or 0)):       # one card is faster than two, and the faster one comes first
                if need(c, 1) + extra <= room([one]):
                    return [one], c
            for n in range(2, len(cards) + 1):        # else as few as possible
                if need(c, n) + extra <= room(cards[:n]):
                    return cards[:n], c
        return None

    for p, h, least in ((lens, helper, 32768), (lens, 0, 32768), (0, 0, 32768), (0, 0, min(sizes[0], 8192))):
        hit = on_cards(p + h, min(max(least, pc.get("talk", 0)), sizes[0])) if cards else None
        if hit:
            (use, ctx), pic_on, help_on, fit = hit, bool(p), bool(h), "card"
            ctx = next((c for c in sizes if min(32768, ctx) <= c <= ctx and need(c, len(use)) + p + h <= sum(holds(c) for c in use)), ctx)      # rather a shorter chat than a slow one; nothing else changes
            first = speed(s, 0, use, keep, pc.get("ram_speed"))
            ctx = next((c for c in sizes if c <= ctx and (s.get("old") or c <= max(32768, pc.get("talk", 0)) or (full_speed(s, c, first, use) or FULL) >= FULL)), ctx)         # and only as long as it stays quick when it is full
            break
    ram = words + (700 if cards else 300)              # the engine itself; with a card its driver takes a part
    part = 0
    if fit == "card" and ctx < LONG <= s["train"] and s["experts"] and pc.get("leave") and pc.get("air", True) and not s.get("old") and first:
        out = need(LONG, len(use)) + (lens if pic_on else 0) + (helper if help_on else 0) - min(room(use), sum(holds(c) for c in use))
        then = speed(s, max(0, out), use, keep, pc.get("ram_speed"))
        if 0 < out <= PART * body and out <= s["experts"] / MIB and then and then >= max(PART_FAST * first, FLOOR) and ram + out <= usable * 0.7 and not ram + table <= usable * 0.8 < ram + out + table:          # a table stays where it was
            part, ctx, fit = out, LONG, "shared"
            ram += out
    over, reads = part, bool(pictures) and (pic_on or ram + pic <= usable * 0.9)       # reads = there is room for the picture reader, on the card or beside it
    if fit is None:
        pic_on = help_on = False
        use = cards
        some = [c for c in sizes if c <= max(65536 if s["experts"] else 16384, pc.get("talk", 0))] or [min(sizes)]
        tries = [(usable * 0.9, pic, c) for c in some] * bool(pictures) + [(usable * 0.9, 0, c) for c in some] + [(usable, 0, c) for c in some]
        for most, beside, c in tries:         # rather a shorter chat, or none about pictures, than a PC without air
            over = max(0, need(c, len(cards)) - room(cards))
            if ram + over + beside <= most:
                reads = bool(beside)
                ctx, ram, fit = c, ram + over, "shared" if cards else "processor"
                break
    if fit is None:
        least = need(min(sizes), len(cards)) + ram
        return {"fit": "no", "good": False, "ctx": 0, "ram_mb": 0, "speed": None, "pictures": False, "close_first": False, "table_on_disk": False, "lines": {}, "need_mb": round(least), "have_mb": round(room(cards) + usable),
                "why": "Too big for this PC. It needs about %s of memory." % _gb(least)}
    gb, longest, took = MEASURED.get(s["bytes"], (0, 0, 0))          # counted, a chat comes out shorter than what was really seen to fit: only for exactly this model and card
    if longest > ctx and pc.get("leave") and not s.get("old") and not draft and len(use) == 1 and use[0].get("kind") == "CUDA" and use[0].get("speed") and abs(use[0]["mb"] - gb * 1024) <= 64:
        if took <= min(room(use), holds(use[0])) and full_speed(s, longest, speed(s, 0, use, keep, None), use) >= FULL:
            ctx = longest
    on_disk = bool(table) and ram + table > usable * 0.8        # keep some air for other programs
    if on_disk and disk is not None and disk < SSD_OK:
        return {"fit": "no", "good": False, "ctx": 0, "ram_mb": 0, "speed": None, "pictures": False, "close_first": False, "table_on_disk": True, "lines": {}, "need_mb": round(need(ctx, len(cards)) + table),
                "why": "A part of %s doesn't fit into normal memory, and the disk is too slow to read it from there (%s)." % (_gb(table), sizes.pace(disk * 1e6))}
    if table and not on_disk:
        ram += table
    if reads and not pic_on:
        ram += pic
    heavy = fit == "shared" and ram > pc["ram_mb"] / 3        # on a PC with a card: what it needs, without the room for earlier chats
    cache = int(max(0, min(cache_mb(pc["ram_mb"]), usable * 0.9 - ram)) // 256 * 256)       # earlier chats only get what is left
    ram += cache
    share = 1 - over / max(1, body) if cards else 0
    tight, fast = ram > usable * 0.9, speed(s, over, use, keep, pc.get("ram_speed"))
    now = pc["ram_mb"] - pc.get("ram_busy_mb", 0)
    close = ram > now - 512 or any(c["mb"] - c["free_mb"] > keep(c) + 1024 for c in use) and not pc.get("engine_runs")
    good = fit == "card" or not tight and (fit == "shared" and (s["experts"] > 0 or share >= 0.8) or body - s["experts"] / MIB * 0.9 <= 3500)
    aside = round(table) if table >= 1024 else 0          # a part that never goes onto the card: then "completely" would be wrong
    why = {"card": ("Runs on your graphics card%s.%s" % ("s, shared between them" if len(use) > 1 else "", "" if on_disk else " %s more go into normal memory." % _gb(table))) if aside else "Fits completely on your graphics card%s." % ("s, shared between them" if len(use) > 1 else ""),
           "shared": "Fits on your graphics card. A small part is in normal memory, so that one chat can be long.%.0s" if part else ("Runs well on this PC, but needs %s of its normal memory." if s["experts"] and good else "Doesn't fit completely on the graphics card. It also needs %s of normal memory, which makes it slower.") % _gb(ram),
           "processor": "Runs on the processor, from normal memory (%s). %s" % (_gb(ram), "Expect it to be slower than with a graphics card." if good else "It will be slow.")}[fit]
    if tight:
        why += " That leaves very little memory for your other programs."
    elif heavy:
        why += " Memory will be tight while it runs, so close big programs first."
    if on_disk:
        why += " A part of %s that is rarely needed stays on the disk." % _gb(table)
    said = (0.4 if fit == "card" else 0.25) if s["experts"] and s["table"] else 0.75
    late = (SHARE_TABLE if s["table"] else SHARE_PARTS) if fit == "processor" and s["experts"] else 1
    pace = round(fast * late, 1) if fast else fast
    half_known = bool(use) and over > 0 and not all(c.get("speed") for c in use)       # a card of another maker: only the part in normal memory could be worked out. Good for comparing, never a promise
    if fit == "processor":
        why += " It is good for short questions, not for long work."
    elif fast and not half_known:
        why += " It should write about %d words a second." % say_words({"speed": fast, "fit": fit, "said": said})
    if close:
        why += " Right now other programs use a lot of memory: close some before you start it."
    why += " One chat can hold %s." % pages(ctx)
    if pictures and not pic_on:
        why += " Looking at pictures takes longer, that part runs on the processor." if reads else " It can't look at pictures here: there isn't enough memory for that part."
    cores = pc["cpu_cores"]
    x = {}
    if path:
        x["model"] = path
    if reader and reads:
        x["mmproj"] = reader
        if not pic_on:
            x["mmproj-offload"] = "false"
        # of the models with many parts only the kind with the big word table was measured (Qwen4: 47 of 48 numbers and codes read instead of 37, the other 42 pictures no worse)
        elif (not s["experts"] or s["table"]) and use and min(c["mb"] for c in use) >= EYES_MB and eyes(reader):
            x["image-min-tokens"] = str(eyes(reader))
    else:
        x["mmproj-auto"] = "false"
    if not use and (pc.get("engine") or {"devices": pc["cards"]})["devices"]:
        x["device"] = "none"                # it sees graphics that are no help here (built-in, or too small)
    if use:
        x["device"] = ",".join(c["device"] for c in use)
        if len(use) > 1:
            x["split-mode"] = "layer"
        more = (helper if help_on else 0) + (pic if pic_on and (len(use) > 1 or s.get("old")) else 0)          # the engine's own measuring does not count the helper. The room for the picture reader it adds itself, but how it shares a model between two cards isn't covered by that: the card with the screen keeps the room
        x["fit-target"] = ",".join(str(int(spare(c) + (more if k == 0 else 0))) for k, c in enumerate(use))
    x.update({"ctx-size": str(ctx), "flash-attn": "on", "cache-type-k": "q8_0", "cache-type-v": "q8_0", "jinja": "true", "threads": str(max(1, min(8, cores - 1 if cores <= 8 else 8))), "cache-ram": str(cache)})
    if table:
        x["lazy-mode"] = "auto"
    x["load-mode"] = "mmap" if on_disk or fit == "processor" else "none"
    if len(use) == 1 and (fit == "card" or little):
        x["ubatch-size"] = "512"
    elif use:
        x["ubatch-size"] = "1024"
    if help_on and apart:
        x.update({"spec-type": "draft-dflash2", "spec-draft-sampling": "probabilistic", "spec-draft-n-max": "6", "spec-draft-ngl": "99", "device-draft": use[0]["device"]})
        if draft_path:
            x["model-draft"] = draft_path
    elif help_on:
        x.update({"spec-type": "draft-mtp", "spec-draft-n-max": "2"})
    for a, b in (("temp", "temp"), ("top_p", "top-p"), ("top_k", "top-k"), ("min_p", "min-p"), ("penalty_repeat", "repeat-penalty"), ("penalty_present", "presence-penalty")):       # what the model's maker wrote into the file
        if a in s["sampling"]:
            x[b] = "%g" % s["sampling"][a]
    if s.get("state") and not s.get("steady"):
        x.update({"reasoning-budget": str(THINK), "reasoning-budget-message": "That is enough thinking. Now the answer."})
    x["sleep-idle-seconds"] = "900"         # an unused model leaves the card after 15 minutes
    return {"fit": fit, "aside": aside, "part": round(part), "good": good, "why": why, "ctx": ctx, "ram_mb": round(ram), "heavy": heavy, "speed": fast, "pace": pace, "late": late, "said": said, "half_known": half_known, "pictures": reads, "close_first": bool(close), "table_on_disk": on_disk, "cards": [c["index"] for c in use], "helper": help_on, "lines": x, "need_mb": round(need(ctx, len(use)))}



def pages(ctx):
    n = int(ctx * 0.75 // 400)
    return "about %d pages" % (n // 10 * 10 if n >= 10 else max(1, n))


def from_numbers(n):
    """The same as shape(), for a file that is not here yet (the numbers in offers.json)."""
    e = int(n["bytes"] * n.get("expert_share", 0))
    if LONGER and n.get("later"):          # what the engine itself works out, not yet tried at full length
        n = {**n, **n["later"]}
    return {"active": n.get("expert_active"), "bytes": n["bytes"], "layers": n["layers"], "train": n["train"], "width": n["width"], "table": n.get("table", 0), "words": n.get("words", 0), "experts": e, "helper": n.get("helper", 0), "rest": max(0, n["bytes"] - e - n.get("table", 0) - (0 if n.get("tied") else n.get("words", 0)) - n.get("helper", 0)), "sampling": {}, "per_token": n["per_token"], "windowed": n["windowed"], "window": n["window"], "state": n.get("state", 0), "steady": n.get("steady", 0), "again": n.get("again", 0)}


def settings(pc, model, reader=None, disk=None):
    """pc.look() + a model file (path, or what gguf.read gave) -> {switch: value} for its part of models.ini. Empty when it doesn't fit."""
    import gguf
    m = gguf.read(model) if isinstance(model, str) else model
    import os
    return plan(pc, shape(m), os.path.getsize(reader) if reader else 0, disk, m["path"], reader)["lines"]


def known(lines, switches):
    """Only the lines this engine understands (an older one may not know all). switches = names from its own help, empty = not known."""
    if not switches:
        return dict(lines)
    out = {k: v for k, v in lines.items() if k in switches}
    if "load-mode" not in switches and lines.get("load-mode") == "none" and "no-mmap" in switches:
        out["no-mmap"] = "true"
    return out


def careful(lines):
    """The second try, when the first one didn't work: less chat memory, more room on the cards, nothing special."""
    x = {k: v for k, v in lines.items() if not k.startswith("spec-") and k not in ("model-draft", "device-draft", "cache-type-k", "cache-type-v", "flash-attn", "ubatch-size", "load-mode", "reasoning-budget", "reasoning-budget-message")}
    x["ctx-size"] = str(max(4096, int(lines["ctx-size"]) // 4))
    if "fit-target" in x:
        x["fit-target"] = ",".join(str(int(v) + 1024) for v in x["fit-target"].split(","))
    return x


def order(rows, plan):
    """rows, best first by rank. One that takes more than a third of the normal memory beside a card goes right behind the first good one that sits on the card completely and writes about as quickly as one reads."""
    first = next((r for r in rows if plan(r)["good"] and plan(r)["fit"] == "card" and (plan(r)["speed"] is None or plan(r)["speed"] >= CLOSE)), None)
    if first is None:
        return list(rows)
    k = next(i for i, r in enumerate(rows) if r is first)
    ahead = [r for r in rows[:k] if plan(r).get("heavy")]
    return [r for r in rows[:k] if not plan(r).get("heavy")] + [first] + ahead + list(rows[k + 1:])


WEAK = 0.65             # a faster one is only worth offering when it is at least this good beside the best
GOAL, FLOOR = 36, 25    # word parts a second we aim for (40, and the calculation may be a tenth off), and the least of a good suggestion
TALK_GOOD = 65536       # between two sizes of one model: the larger one, as soon as a chat holds this much with it. More is no reason for the smaller size
TALK, TALK_LEAST = 32768, 16384     # a chat holds this much, on a small card at least the second
SAME = 0.95             # results this close are the same for a person ...
QUICKER = 1.25          # ... then the faster one wins, if one notices it at all
COMFY = 75              # word parts a second from where nobody waits any more: beside such a model no faster, weaker one is offered


def fits(p, least=TALK_LEAST):
    """Completely on the card, with a useful length of chat."""
    return (p["fit"] == "card" or bool(p.get("part"))) and p["ctx"] >= least          # part = nearly all of it, on purpose


def family(of, file):
    """Is this file a plain build of that model ("Qwen4 35B"), and an uncensored one, going by its name? -> (bool, bool). For files that aren't on our list.
    Any word we don't know (a story-teller, a mix, "not") makes it another model: nobody measured that one."""
    name, m = re.sub(r"[^a-z0-9]+", "-", re.sub(r"\.gguf\b", " ", file.lower())), re.sub(r"[^a-z0-9]", "", of.lower())
    rest = re.sub("-?".join(m), "-", name) if m else name
    usual = r"a?\d+b|i?q\d[a-z0-9]*|b?f\d+|k|x*[sml]|xl|nl|\d|\d{5}|of|ud|it|instruct|chat|gsq|rco|mtp|qat|i1|imatrix|uncensored|abliterated|heretic|huihui|unsloth|bartowski|mradermacher|ggml|org"
    return bool(m) and rest != name and all(re.fullmatch(usual, w) for w in rest.split("-") if w), bool(re.search(r"uncensored|abliterat|heretic", file, re.I))


def from_our_list(rows, name, body=None):
    """What our list says about a model file it may not contain: rows as for best(), name = file name and title -> {"of", "free", "score"}.
    The score is that of the nearest size of the same model that isn't larger; None = nobody measured it."""
    ofs = sorted({r["of"] for r in rows}, key=len, reverse=True)
    of = next((x for x in ofs if family(x, name)[0]), None)
    sizes = [(r["body"], r["score"]) for r in rows if of and r["of"] == of and r.get("score") and r.get("body")]
    below = [s for b, s in sizes if body and b <= body * 1.02]
    return {"of": of, "free": family("", name)[1], "score": max(below) if below else None}


def lacks(r, top, card):
    """Why a model that is on this PC isn't the best one for it, or None = it is, and nothing has to be fetched. top = what we would recommend, card = that one fits completely on the card."""
    p, v = r["plan"], lambda x: _v(x["plan"])
    if r["of"] and not r["free"]:
        return "refuses"
    if not (fits(p) if card else p["good"]):
        return "fit"
    if not r["free"] or not r["of"] or not r["score"]:
        return "unknown"
    if v(r) and top and v(r) < (FLOOR if card else 0.8 * min(v(top) or 0, FLOOR)) and v(r) < (v(top) or FLOOR):
        return "slow"
    return "weaker" if top and r["score"] < SAME * (top.get("score") or 0) else None


def weigh(s):
    """What best() wants to know about a model's size, from shape() or from_numbers()."""
    return {"body": s["rest"] + s["experts"], "reads": s["rest"] + s["experts"] * (s.get("active") or ACTIVE)}


def best(rows):
    """What a person gets who doesn't want to think about it. rows = [{"of", "plan" (of a roomy() PC), "score" (0 to 100, None = not known), "body" (its size without tables), "reads" (bytes read for each word part)}], only what may be suggested.
    -> {"best", "faster", "smarter": rows or None, "way": "card" | "slow" | "beside" | "processor" | None}. The strongest that sits on the card completely and writes quickly; of two about equally strong ones the clearly faster."""
    v, body = (lambda r: _v(r["plan"]) or (2e11 / r["reads"] * r["plan"].get("late", 1) if r.get("reads") else 0)), (lambda r: r.get("body") or 0)       # a card whose speed isn't known (AMD, Intel): which model is quicker is known all the same, from what it reads. Only to compare, never shown
    score = lambda r: max(x.get("score") or 0 for x in rows if x is r or x["of"] == r["of"] and body(x) < body(r))       # a larger size of the same model is never weaker: where a test says so, that is chance
    order_ = lambda r: (score(r), body(r), not r["plan"].get("table_on_disk"), -r.get("table", 0) if r["plan"].get("table_on_disk") else r.get("table", 0), v(r))       # of equal ones the table that fits into memory

    def strongest(rs):
        top = max(rs, key=order_)
        near = [r for r in rs if score(r) >= SAME * score(top) and v(r) >= QUICKER * v(top)]
        return max(near, key=order_) if near else top
    out, pool = {"best": None, "faster": None, "smarter": None, "way": None}, []
    for way, least, speed in (("card", TALK, GOAL), ("card", TALK, FLOOR), ("card", TALK_LEAST, FLOOR), ("slow", TALK_LEAST, 0)):
        pool = [r for r in rows if fits(r["plan"], least) and (v(r) >= speed or r["plan"]["speed"] is None)]
        if pool:
            good = {r["of"] for r in pool if r["plan"]["ctx"] >= TALK_GOOD}
            pool = [r for r in pool if r["of"] not in good or r["plan"]["ctx"] >= TALK_GOOD]
            break
    if not pool:                              # nothing sits on a card: of what runs well the quicker ones, and the page says that it isn't the best way
        run = [r for r in rows if r["plan"]["good"] and r["plan"]["fit"] in ("shared", "processor")] or [r for r in rows if r["plan"]["fit"] in ("shared", "processor")]
        if not run:
            return out
        run = [r for r in run if r["plan"].get("late", 1) == 1] or run          # without a card a model of many parts is far slower than planned: never the first one, as long as there is another
        light = run
        run = [r for r in run if score(r) >= WEAK * max(map(score, run))]          # a very weak one is never the quick way out
        if NO_CARD == "quicker" and all(r["plan"]["fit"] == "processor" for r in run):
            run = [r for r in light if v(r) == max(map(v, light))]
        quick = max(v(r) for r in run)
        pool = [r for r in run if v(r) >= min(FLOOR, 0.8 * quick)]
        way = "processor" if pool[0]["plan"]["fit"] == "processor" else "beside"
    b = out["best"] = strongest(pool)
    out["way"] = way
    same_way = [r for r in rows if r["of"] != b["of"] and (fits(r["plan"]) if way in ("card", "slow") else r["plan"]["good"])]
    more = [r for r in same_way if v(b) and not (b["plan"]["speed"] or 0) >= COMFY and v(r) >= QUICKER * v(b) and WEAK * score(b) <= score(r) < score(b)]
    out["faster"] = strongest(more) if more else None
    more = [r for r in same_way if score(r) > score(b) and v(r) < v(b)]
    if NO_CARD == "quicker" and way == "processor":
        more = [r for r in more if r["plan"].get("late", 1) == 1] or more
    out["smarter"] = strongest(more) if more else None
    return out


def suggest(rows, plan, first):
    """order(), and what our list wants suggested first comes first wherever it runs well. Where the memory gets tight with it, it stands right behind the best one that is lighter."""
    rows = order(rows, plan)
    k = next((i for i, r in enumerate(rows) if first(r) and plan(r)["good"] and plan(r)["fit"] != "processor"), None)          # without a card the big one is too slow to come first
    if k:
        rows.insert(1 if plan(rows[k]).get("heavy") else 0, rows.pop(k))
    return rows


def rank(p, s):
    """Best first: what works well, then what is quick enough (30 word parts a second, else 20, 10, 5), then the bigger, better one, then the quicker one. Speed not known = what fits on the card counts as quick."""
    v, card = _v(p), p["fit"] == "card" or bool(p.get("part"))
    quick = len(BANDS) if v is None else sum(v >= b for b in BANDS)
    return (p["good"], quick, 2 if card or v and v >= BANDS[0] else 1 if p["fit"] != "no" else 0, min(p["ctx"], 32768), not (s["table"] and p.get("heavy")), s["bytes"] - s["table"] - s["helper"], not p.get("table_on_disk"), -s["table"] if p.get("table_on_disk") else s["table"], v or 0)       # with a look-up table: the size that leaves the memory free; then the big table where it fits into memory, else the small one
