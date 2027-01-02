# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""dropin.py (0.2.20): drop anything into the chat. The server's part: a file comes in piece by piece, so a big one fills no memory; then it says what it is.
What counts:
- Only copies: what the page sends lands under uploads. The person's own file is never opened from here, so it can't be changed.
- What a file is, is decided by what is in it; its name only helps. A picture called .txt is a picture.
- Looking never fails with an error: what isn't known gets a plain sentence.
- Only files under uploads are looked at, so no page can have other files read. Strange files are read in a process of their own (everyfile._apart).
- A packed file is only unpacked on a click, into a new folder, with limits, and no name in it can lead out of that folder.
- Nothing leaves the PC."""
import sizes  # one way of counting GB
import base64, io, os, re, shutil, struct, time, urllib.parse, zipfile
import everyfile, filetext

K = None
PIECE = 1 << 20
MOST = 200 * 2 ** 30                # bytes of one file; the free room on the drive is what really counts
SPARE = 2 * 2 ** 30                 # stays free on the drive
WORDS = 60000                       # letters that go along with the message
HEAR = 300 * 2 ** 20                # bytes of a sound or film that is written down
MANY, UNPACKED = 5000, 20 * 2 ** 30
CODE = set("py js ts jsx tsx css json xml yaml yml toml ini c h cpp hpp cs java kt go rs rb php sh ps1 bat sql lua swift r gd scad".split())
SAY = {"program": "This is a program. KryoSuite doesn't start it. You can still ask about it.",
       "old": "This is an old Office file. Save it in Word, Excel or PowerPoint in the new form (.docx, .xlsx, .pptx), then its words can be read.",
       "packed": "This packed file can't be opened here, only .zip can. Unpack it in Windows and drop the folder.",
       "empty": "This file is empty.",
       "other": "This kind of file isn't known here. It is attached, so you can still ask about it."}


class Plain(Exception):
    """A sentence for the person."""


def start(k):
    global K
    K = k


def _root():
    return os.path.join(K.HOME, "uploads")


def _inside(p):
    """The real path when it is a thing under uploads, else a plain sentence."""
    r, base = os.path.realpath(str(p or "")), os.path.realpath(_root())
    if not p or os.path.normcase(r) == os.path.normcase(base) or not os.path.normcase(r).startswith(os.path.normcase(base) + os.sep) or not os.path.exists(r):
        raise Plain("That file isn't here any more. Drop it again.")
    return r


# ---------------------------------------------------------------- a file comes in
def _place(name, sid, rel):
    """Where it goes. One of many files keeps its place inside the folder."""
    if not rel:
        d = os.path.join(_root(), time.strftime("%Y-%m-%d")); os.makedirs(d, exist_ok=True)
        stem, ext = os.path.splitext(os.path.basename(name.replace("\\", "/")))
        ext = "." + everyfile._clean(ext, 12).strip(".") if everyfile._clean(ext, 12).strip(".") else ""
        return "", d, os.path.join(d, everyfile._free(d, time.strftime("%H%M%S_") + (everyfile._clean(stem, 80) or "file"), ext))
    r = everyfile.take({"set": sid, "name": name, "path": rel, "data": ""})         # makes the folder and the free name, the same way as before
    return r["set"], r["folder"], r["file"]


def receive(h, qs):
    """The body is the file itself. Written in pieces to a half file, then named right; a broken one leaves nothing behind."""
    one = lambda k: (qs.get(k) or [""])[0]
    try:
        n = int(h.headers.get("Content-Length") or -1)
    except ValueError:
        n = -1
    if not 0 <= n <= MOST:
        h.close_connection = True
        raise Plain("This file is too big to take in. Write where it is instead, for example D:\\Films.")
    os.makedirs(_root(), exist_ok=True)
    if n > max(0, shutil.disk_usage(_root()).free - SPARE):
        h.close_connection = True
        raise Plain("There isn't enough room on the drive for a copy of this file. Write where it is instead, for example D:\\Films.")
    sid, folder, p = _place(one("name") or "file", one("set"), one("path"))
    left, half = n, p + ".part"
    try:
        with open(half, "wb") as o:
            while left > 0:
                b = h.rfile.read(min(PIECE, left))
                if not b:
                    break
                o.write(b); left -= len(b)
        if not left:
            os.replace(half, p)
    except OSError:
        left = left or 1
        raise Plain("The file couldn't be saved. Is the drive full?") from None
    finally:
        if left:
            h.close_connection = True
            for x in (half, p):
                if os.path.isfile(x):
                    os.remove(x)
    if left:
        raise Plain("The file didn't arrive completely. Drop it again.")
    if getattr(K, "moveit", None):
        K.moveit.aside.given(one("chat"), one("private") == "1", p)
    return {"set": sid, "folder": folder if one("path") else "", "path": p, "size": n}


# ---------------------------------------------------------------- what is it?
def kind(p):
    """(kind, sentence or ''). By the first bytes, then by the name."""
    ext = os.path.splitext(p)[1].lower().strip("."); size = os.path.getsize(p)
    with open(p, "rb") as f:
        a = f.read(65536)
    if not size:
        return "other", SAY["empty"]
    for sign, k in ((b"\x89PNG", "picture"), (b"\xff\xd8\xff", "picture"), (b"GIF8", "picture"), (b"II*\0", "picture"), (b"MM\0*", "picture"), (b"%PDF", "pdf"), (b"ID3", "sound"), (b"fLaC", "sound"), (b"glTF", "model3d"), (b"\x1aE\xdf\xa3", "video")):
        if a.startswith(sign):
            return k, ""
    if a[:4] == b"RIFF":
        return {b"WEBP": "picture", b"WAVE": "sound", b"AVI ": "video"}.get(a[8:12], "other"), "" if a[8:12] in (b"WEBP", b"WAVE", b"AVI ") else SAY["other"]
    if a[4:8] == b"ftyp":
        return ("picture" if a[8:12] in (b"heic", b"heix", b"mif1", b"avif") else "sound" if a[8:11] == b"M4A" or ext == "m4a" else "video"), ""
    if a[:4] == b"OggS":
        return ("video" if b"theora" in a[:200] else "sound"), ""
    if a[:2] == b"BM" and ext in ("bmp", "dib"):
        return "picture", ""
    if a[:4] in (b"PK\3\4", b"PK\5\6"):
        try:
            with zipfile.ZipFile(p) as z:
                names = z.namelist()[:4000]; m = z.read("mimetype")[:80] if "mimetype" in names and z.getinfo("mimetype").file_size < 200 else b""
        except Exception:
            return "other", "This file is damaged and can't be opened."
        for first, k in (("word/", "word"), ("xl/", "table"), ("ppt/", "slides"), ("3D/", "model3d")):
            if any(x.startswith(first) for x in names) and "[Content_Types].xml" in names:
                return k, ""
        for word, k in ((b"opendocument.text", "word"), (b"opendocument.spreadsheet", "table"), (b"opendocument.presentation", "slides")):
            if word in m:
                return k, ""
        return "zip", ""
    if a[:4] == b"7z\xbc\xaf" or a[:4] == b"Rar!" or a[:2] == b"\x1f\x8b" or a[257:262] == b"ustar":
        return "other", SAY["packed"]
    if a[:4] == b"\xd0\xcf\x11\xe0":
        return "other", SAY["old"]
    if a[:2] == b"MZ":
        return "other", SAY["program"]
    if ext == "mp3" or ext == "aac" and a[:1] == b"\xff":
        return "sound", ""
    if a[:3] == b"\x30\x26\xb2":
        return ("sound" if ext == "wma" else "video"), ""
    if ext in ("stl", "obj", "ply", "step", "stp", "gltf", "fbx"):
        return "model3d", ""
    if a[:5] == b"{\\rtf":
        return "word", ""
    if _text(a, size) is not None:
        return ("page" if ext in ("html", "htm") else "picture" if ext == "svg" else "table" if ext in ("csv", "tsv") else "code" if ext in CODE else "text"), ""
    return "other", SAY["other"]


def _text(a, size):
    """The letters, or None when these aren't letters."""
    if a[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return a[:len(a) // 2 * 2].decode("utf-16", "replace")
    if b"\0" in a:
        return None
    for cut in range(4):          # the piece may end in the middle of a letter
        try:
            return (a[:len(a) - cut] if cut else a).decode("utf-8-sig")
        except UnicodeDecodeError:
            if size <= len(a):
                break
    t = a.decode("cp1252", "replace")
    return t if sum(c < " " and c not in "\t\r\n\f\x1b" or c == "\ufffd" for c in t) * 200 < len(t) else None


def _measure(p):
    """Size and number of faces of an STL or OBJ, '' when it can't be said."""
    ext, lo, hi, n = os.path.splitext(p)[1].lower(), [1e30] * 3, [-1e30] * 3, 0
    if os.path.getsize(p) > 80 * 2 ** 20:
        return ""

    def point(v):
        for i in range(3):
            lo[i] = min(lo[i], v[i]); hi[i] = max(hi[i], v[i])
    try:
        with open(p, "rb") as f:
            a = f.read()
        if ext == ".stl" and len(a) >= 84 and len(a) == 84 + 50 * struct.unpack_from("<I", a, 80)[0]:
            n = struct.unpack_from("<I", a, 80)[0]
            for v in struct.iter_unpack("<12fH", memoryview(a)[84:]):
                point(v[3:6]); point(v[6:9]); point(v[9:12])
        elif ext in (".stl", ".obj"):
            for m in re.finditer(rb"^\s*(vertex|v|f|facet)\s+(\S+)\s+(\S+)\s+(\S+)", a, re.M):
                if m[1] in (b"vertex", b"v"):
                    point([float(m[i]) for i in (2, 3, 4)])
                else:
                    n += 1
    except (OSError, ValueError, struct.error, MemoryError):
        return ""
    if not n or hi[0] < lo[0] or max(map(abs, lo + hi)) > 1e9:
        return ""
    return "%s x %s x %s (usually millimetres), %s faces" % (*("%g" % round(b - a, 2) for a, b in zip(lo, hi)), format(n, ","))


def _inside_zip(p):
    with zipfile.ZipFile(p) as z:
        l = [i for i in z.infolist() if not i.is_dir()]
    rows = ["%s (%s)" % (i.filename, _size(i.file_size)) for i in l[:300]]
    return "Packed file with %s, unpacked %s:\n%s%s" % (_count(len(l)), _size(sum(i.file_size for i in l)), "\n".join(rows), "\n... and %d more" % (len(l) - 300) if len(l) > 300 else ""), len(l)


_size = sizes.said
_count = lambda n: "1 file" if n == 1 else "%s files" % format(n, ",")


def look(p):
    """What the page shows and what goes along with the message. {"kind", "note", "text", "pictures", "count"}"""
    p = _inside(p)
    if os.path.isdir(p):
        rows, n, total = [], 0, 0
        for d, ds, fs in os.walk(p):
            ds.sort()
            for f in sorted(fs):
                n += 1; s = os.path.getsize(os.path.join(d, f)); total += s
                if len(rows) < 300:
                    rows.append("%s (%s)" % (os.path.relpath(os.path.join(d, f), p), _size(s)))
        return {"kind": "folder", "note": "", "count": n, "text": "In it, %s, %s:\n%s%s" % (_count(n), _size(total), "\n".join(rows), "\n... and %d more" % (n - len(rows)) if n > len(rows) else "")}
    k, note = kind(p); r = {"kind": k, "note": note, "text": ""}
    try:
        if k in ("pdf", "word", "table", "slides"):
            q = p
            if os.path.splitext(p)[1].lower() not in filetext.READS:            # named wrongly: read by what it is
                r["note"] = "Its name doesn't say what it is, so give it the right ending if you want it read."
            else:
                try:
                    t = everyfile._apart("read", q)["text"]
                    r["text"] = t[:WORDS]
                    if len(t) > WORDS:
                        r["note"] = "It is long: the first part goes along, the AI finds the rest in the file."
                except filetext.Cant as e:
                    if str(e) != filetext.SCAN:
                        raise
                    s = everyfile._apart("pages", q); r["pictures"] = [everyfile._image(io.BytesIO(base64.b64decode(b)))["image_url"]["url"] for b in s["pages"]]
                    r["note"] = "These are scanned pages, so they go along as pictures" + ("." if len(r["pictures"]) == s["n"] else ", the first %d of %d." % (len(r["pictures"]), s["n"]))
        elif k in ("text", "code", "page"):
            with open(p, "rb") as f:
                a = f.read(WORDS * 4 + 4)
            r["text"] = (_text(a, os.path.getsize(p)) or "").replace("\r\n", "\n")[:WORDS]
            if os.path.getsize(p) > len(a) or len(r["text"]) == WORDS:
                r["note"] = "It is long: the first part goes along, the AI finds the rest in the file."
        elif k == "zip":
            r["text"], r["count"] = _inside_zip(p)
        elif k == "model3d":
            r["text"] = _measure(p); r["note"] = r["text"]
        elif k == "picture" and os.path.splitext(p)[1].lower() != ".svg":
            r["pictures"] = [everyfile._image(p)["image_url"]["url"]]
    except (everyfile.Skip, filetext.Cant) as e:
        r["note"] = "Its words can't be read: %s. You can still ask about it." % str(e).rstrip(".")
    except Exception as e:
        K.log("dropin: %s can't be read (%s)" % (k, type(e).__name__))
        r["note"] = {"picture": "This picture can't be opened."}.get(k, "It can't be read. You can still ask about it.")
    return r


# ---------------------------------------------------------------- two things done here, without a model of the chat
def unpack(p):
    """A .zip into a new folder beside its copy. Never over anything, never out of the folder."""
    p = _inside(p)
    if kind(p)[0] != "zip":
        raise Plain("This isn't a .zip file.")
    try:
        with zipfile.ZipFile(p) as z:
            l = [i for i in z.infolist() if not i.is_dir()]
            if not l:
                raise Plain("There are no files in it.")
            if len(l) > MANY or sum(i.file_size for i in l) > min(UNPACKED, max(0, shutil.disk_usage(p).free - SPARE)):
                raise Plain("There is too much in it to unpack it here. Unpack it in Windows and drop the folder.")
            if any(i.flag_bits & 1 for i in l):
                raise Plain("This file has a password. Unpack it in Windows and drop the folder.")
            base = os.path.dirname(p); d = os.path.join(base, everyfile._free(base, os.path.splitext(os.path.basename(p))[0], "")); os.makedirs(d)
            for i in l:
                parts = [everyfile._clean(x, 60) for x in re.split(r"[\\/]+", i.filename) if x.strip(". ")]; parts = [x for x in parts if x] or ["file"]
                at = os.path.join(d, *parts[:-1][:12]); os.makedirs(at, exist_ok=True); stem, ext = os.path.splitext(parts[-1]); left = i.file_size
                with z.open(i) as src, open(os.path.join(at, everyfile._free(at, stem or "file", ext)), "xb") as o:
                    while True:
                        b = src.read(PIECE)
                        if not b:
                            break
                        left -= len(b)
                        if left < 0:            # bigger than it said
                            raise Plain("This packed file isn't what it says it is, so it was not unpacked further.")
                        o.write(b)
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, EOFError, OSError):
        raise Plain("It couldn't be unpacked completely. Unpack it in Windows and drop the folder.") from None
    return {"path": d, "folder": True, "count": len(l), "name": os.path.basename(d)}


def hear(p):
    """What is said in a sound or a film, as text."""
    p = _inside(p); no = K.needs("/api/listen")
    if no:
        raise Plain(no)
    if os.path.getsize(p) > HEAR:
        raise Plain("This is too long to write down in one go. Cut it into pieces first.")
    with open(p, "rb") as f:
        raw = f.read()
    try:
        t = K.listen_transcribe(raw, "")
    except Exception as e:
        K.log("dropin: hearing failed (%s)" % type(e).__name__)
        raise Plain("The words in it couldn't be written down.") from None
    if not (t or "").strip():
        raise Plain("Nobody says anything in it, or it can't be understood.")
    return {"text": t.strip()}


def handle(h, u):
    """Every POST below /api/dropin. The first one brings its own body, the others are JSON."""
    try:
        if u.path == "/api/dropin/file":
            return h.send(200, receive(h, urllib.parse.parse_qs(u.query)))
        b = h.body(); f = {"look": look, "unpack": unpack, "hear": hear}.get(u.path.rpartition("/")[2])
        if not f:
            return h.send(404, {"error": "There is nothing at this address."})
        return h.send(200, f(b.get("path")))
    except Plain as e:
        return h.send(400, {"error": str(e)})
