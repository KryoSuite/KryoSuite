# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# gguf.py - what a model file says about itself. Reads only its beginning (names, numbers, sizes), never the model, never loads anything.
import mmap, os, re, struct

KIND = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}
BLOCK = {0: (1, 4), 1: (1, 2), 2: (32, 18), 3: (32, 20), 6: (32, 22), 7: (32, 24), 8: (32, 34), 10: (256, 84), 11: (256, 110), 12: (256, 144), 13: (256, 176), 14: (256, 210), 16: (256, 66), 17: (256, 74),
         18: (256, 98), 20: (32, 18), 21: (256, 110), 22: (256, 82), 23: (256, 136), 24: (1, 1), 25: (1, 2), 26: (1, 4), 27: (1, 8), 28: (1, 8), 29: (256, 56), 30: (1, 2), 39: (32, 17)}   # as in shelf.py


class Broken(ValueError):
    """The file is damaged, or its download is not finished."""


def parts(path):
    """All pieces of a model that comes in several files."""
    m = re.search(r"-(\d{5})-of-(\d{5})(\.gguf)$", path, re.I)
    return [path] if not m else ["%s-%05d-of-%s%s" % (path[:m.start()], i, m.group(2), m.group(3)) for i in range(1, int(m.group(2)) + 1)]


def _one(path):
    size, facts, rows = os.path.getsize(path), {}, []
    if size < 24:
        raise Broken("too short")
    with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as b:
        at = 0

        def num(fmt):
            nonlocal at
            v = struct.unpack_from(fmt, b, at)[0]
            at += struct.calcsize(fmt)
            return v

        def text(limit=1 << 24):
            nonlocal at
            n = num("<Q")
            if n > limit or at + n > size:
                raise Broken("too short")
            at += n
            return b[at - n:at].decode("utf-8", "replace")

        def value(t):
            nonlocal at
            if t == 8:
                return text()
            if t != 9:
                return num(KIND[t])
            t, n = num("<I"), num("<Q")
            if t == 8:
                for _ in range(n):
                    at += 8 + struct.unpack_from("<Q", b, at)[0]
                return None
            w = struct.calcsize(KIND[t])
            if n > 4096:
                at += n * w
                return None
            v = list(struct.unpack_from("<%d%s" % (n, KIND[t][1]), b, at))
            at += n * w
            return v

        try:
            if b[:4] != b"GGUF":
                raise Broken("not a model file")
            at = 4
            if num("<I") < 2:
                raise Broken("a very old kind of model file")
            tensors, many = num("<Q"), num("<Q")
            if tensors > 200000 or many > 20000:
                raise Broken("strange numbers in the file")
            for _ in range(many):
                k = text(1 << 16)
                v = value(num("<I"))
                if v is not None:
                    facts[k] = v
            for _ in range(tensors):
                name = text(1 << 16)
                dims = [num("<Q") for _ in range(num("<I"))]
                rows.append([name, dims, num("<I"), num("<Q")])
        except (struct.error, KeyError, IndexError, MemoryError, OverflowError) as e:
            raise Broken("too short or damaged") from e
        align = facts.get("general.alignment") or 32
        start = (at + align - 1) // align * align
        order = sorted(rows, key=lambda r: r[3])
        for r, nxt in zip(order, order[1:] + [None]):
            n = 1
            for d in r[1]:
                n *= d
            block, w = BLOCK.get(r[2], (0, 0))
            exact = n // block * w if block and n % block == 0 else None
            r.append((nxt[3] - r[3]) if nxt else exact if exact is not None else max(1, size - start - r[3]))
        if order and start + order[-1][3] + order[-1][4] > size:
            raise Broken("the end of the file is missing")
        if order and size > 1 << 20 and not any(b[size - 65536:size]):       # some programs reserve the full size first
            raise Broken("the end of the file is still empty")
    return facts, [(r[0], r[1], r[4]) for r in rows]


def read(path):
    """-> {"path", "files", "bytes", "facts", "tensors": [(name, shape, bytes)]}. Broken when a piece is missing or damaged."""
    files = parts(path)
    if not all(os.path.isfile(p) for p in files):
        raise Broken("a piece of the model is missing: it has %d files" % len(files))
    facts, tensors = {}, []
    for p in files:
        f, t = _one(p)
        facts = {**f, **facts}
        tensors += t
    return {"path": path, "files": files, "bytes": sum(os.path.getsize(p) for p in files), "facts": facts, "tensors": tensors}


METHOD = r"(?:UD-)?(?:IQ\d_[A-Z]+|Q\d_K(?:_[A-Z]+)?|Q\d_\d|MXFP4|NVFP4|BF16|F16)"


def name_of(m):
    """A readable name from the file's own facts (as in shelf.py)."""
    g, stem = m["facts"], re.sub(r"-\d{5}-of-\d{5}$", "", re.sub(r"\.gguf$", "", os.path.basename(m["path"]), flags=re.I))
    said = str(g.get("general.name") or "").strip()
    file = re.sub(r"[-_. ]*" + METHOD + r"(?![A-Za-z0-9])", "", stem, flags=re.I)
    vague = not re.search(r"\d", re.sub(METHOD + r"(?![A-Za-z0-9])", "", said, flags=re.I)) and re.search(r"\d", file) and not re.match(r"sha256-", file)          # "Ours": the file's name says more, unless it is Ollama's checksum
    base = re.sub(r"[-_]+", " ", file if vague else said or file or stem)
    size = str(g.get("general.size_label") or "").strip()
    free = bool(re.search(r"uncensored|abliterated|heretic", said + " " + stem, re.I))
    q = re.search(METHOD + r"(?![A-Za-z0-9])", stem, re.I)
    base = re.sub(r"\b(uncensored|abliterated|heretic|gguf|it|instruct|%s)\b" % METHOD, " ", base, flags=re.I)
    base = re.sub(r"\s+", " ", base).strip(" -_.") or stem
    if re.fullmatch(r"\d+(\.\d+)?[BM]", size) and not re.search(r"\b\d+(\.\d+)?[BM]\b", base):
        base += " " + size
    return base + (" (uncensored)" if free else "") + (" (%s)" % q[0].upper() if q else "")


# names of files that only speed another model up. A whole model with MTP inside isn't one: only "MTP head" is
DRAFTER = re.compile(r"(?i)^(?:mtp|d-?flash\d*|d-?spark|draft(?:er)?|eagle\d*)[-_.]|[-_.](?:d-?flash\d*|d-?spark|drafter|draft|eagle\d*|mtp-head)(?=[-_.])")
IS_DRAFTER = "This is a drafter: a small second model that guesses the next words, so that the model it was made for writes faster. It can't answer by itself, so KryoSuite doesn't add it as a chat model."


def role(m):
    """chat | pictures (the picture reader of a model) | helper (speeds another model up) | other"""
    g, arch, f = m["facts"], str(m["facts"].get("general.architecture", "")).lower(), os.path.basename(m["path"])
    kind = str(g.get("general.type", "model")).lower()
    if arch == "clip" or kind == "mmproj" or re.search("mmproj", f, re.I):
        return "pictures"
    if kind not in ("model", "") or not m["tensors"]:
        return "other"
    if DRAFTER.search(f) or "dflash" in arch or "draft" in arch:
        return "helper"
    if g.get(arch + ".pooling_type") or "bert" in arch or re.search(r"embedding|rerank", f, re.I) or not g.get(arch + ".block_count") or g.get("tokenizer.chat_template") is None:
        return "other"
    return "chat"
