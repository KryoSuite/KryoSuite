# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""filetext.py (0.2.19): the words of a file, for everyfile.py. Text, Word, PowerPoint, Excel, OpenOffice, RTF and PDF, with nothing but Python itself.
read(path) -> text. pages(path) -> the pictures in a scanned PDF. A file that can't be read raises Cant with a plain reason.
A file is only ever read; nothing in it is started, opened with a program or loaded from the net. Sizes and time are limited, so a strange file can't hold up the others."""
import base64, io, os, re, time, zipfile, zlib
import xml.etree.ElementTree as ET

BIG = 60 * 2 ** 20           # bytes of one file, and of what comes out of a packed one
MOST = 2_000_000             # letters
SECS = 40
WORD, SLIDES, SHEET, OPEN = (".docx", ".docm", ".dotx"), (".pptx", ".pptm", ".ppsx"), (".xlsx", ".xlsm"), (".odt", ".ods", ".odp")
OLD = (".doc", ".xls", ".ppt")
TEXT = set(""".txt .md .markdown .csv .tsv .json .jsonl .xml .html .htm .css .js .ts .jsx .tsx .py .java .c .cpp .h .hpp .cs .go .rs .rb .php .sh .bat .cmd .ps1 .sql .yaml .yml .toml .ini .cfg .conf .log .srt .vtt .sub .ass
 .lrc .tex .bib .eml .ics .vcf .rst .adoc .po .properties .lua .pl .r .swift .kt .scad .gcode""".split())
READS = TEXT | set(WORD + SLIDES + SHEET + OPEN) | {".pdf", ".rtf"}


class Cant(Exception):
    pass


def read(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in OLD:
        raise Cant("an old Office format; save it as %sx first" % ext)
    size = os.path.getsize(path)
    if not size:
        raise Cant("the file is empty")
    if size > (BIG * 4 if ext == ".pdf" else BIG):
        raise Cant("too big to read")
    try:
        t = (_docx if ext in WORD else _pptx if ext in SLIDES else _xlsx if ext in SHEET else _odf if ext in OPEN else _pdf if ext == ".pdf" else _rtf if ext == ".rtf" else _plain)(path)
    except Cant:
        raise
    except (zipfile.BadZipFile, ET.ParseError, KeyError, ValueError, IndexError, TypeError, RecursionError, zlib.error, EOFError, NotImplementedError, RuntimeError):
        raise Cant("the file is damaged or has a password") from None
    t = t.replace("\0", "").replace("\r\n", "\n").replace("\r", "\n")
    if not t.strip():
        raise Cant("there are no words in it")
    if len(t) > MOST:
        raise Cant("too long to read")
    return t


# ---------------------------------------------------------------- plain text
def _plain(path):
    with open(path, "rb") as f:
        b = f.read()
    for mark, enc in ((b"\xef\xbb\xbf", "utf-8-sig"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16")):
        if b.startswith(mark):
            return b.decode(enc, "replace")
    if b[:4000].count(0) > len(b[:4000]) // 50:
        if b[1:400:2].count(0) > 0.8 * len(b[1:400:2]):
            return b.decode("utf-16-le", "replace")
        raise Cant("this isn't a text file")
    if sum(b[:4000].count(x) for x in range(32) if x not in (9, 10, 12, 13, 27)) > len(b[:4000]) // 50:
        raise Cant("this isn't a text file")
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp1252", "replace")


def _rtf(path):
    with open(path, "rb") as f:
        t = f.read().decode("latin-1")
    if not t.startswith("{\\rtf"):
        raise Cant("the file is damaged or has a password")
    out, stack, skip, uc, eat = [], [], False, 1, 0
    for m in re.finditer(r"\\([a-z]+)(-?\d+)? ?|\\'([0-9a-f]{2})|\\([^a-z])|([{}])|([^\\{}\r\n]+)", t, re.I):
        w, n, hx, sym, br, tx = m.groups()
        if br == "{":
            stack.append((skip, uc))
        elif br == "}":
            skip, uc = stack.pop() if stack else (False, 1)
        elif sym == "*" or w in ("fonttbl", "colortbl", "stylesheet", "info", "pict", "object", "themedata", "header", "footer", "listtable"):
            skip = True
        elif skip:
            continue
        elif w == "uc":
            uc = int(n or 1)
        elif w == "u" and n:
            out.append(chr(int(n) % 65536)); eat = uc
        elif w in ("par", "line", "row"):
            out.append("\n")
        elif w in ("tab", "cell"):
            out.append("\t")
        elif hx or tx or sym:
            x = bytes([int(hx, 16)]).decode("cp1252", "replace") if hx else tx or {"~": " "}.get(sym, sym if sym in "\\{}" else "")
            k = min(eat, len(x)); eat -= k; out.append(x[k:])
    return "".join(out).encode("utf-16", "surrogatepass").decode("utf-16", "replace")


# ---------------------------------------------------------------- packed XML: Word, PowerPoint, Excel, OpenOffice
def _part(z, name):
    i = z.getinfo(name)
    if i.file_size > BIG:
        raise Cant("too big to read")
    with z.open(i) as f:
        b = f.read(BIG + 1)
    if len(b) > BIG:
        raise Cant("too big to read")
    if b"<!DOCTYPE" in b or b"<!ENTITY" in b:         # Office never writes these
        raise Cant("the file is damaged or has a password")
    return ET.fromstring(b)


_tag = lambda e: e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""


def _inline(e, stop=()):
    """The words below one element, in their order."""
    out = []
    def go(x):
        t = _tag(x)
        if t == "t":
            out.append(x.text or "")
        elif t == "tab":
            out.append("\t")
        elif t in ("br", "cr"):
            out.append("\n")
        elif t in ("txbxContent", "Fallback") or t in stop:         # a text box stands there twice, for old programs
            return
        for c in x:
            go(c)
    go(e)
    return "".join(out)


def _docx(path):
    with zipfile.ZipFile(path) as z:
        body = _part(z, "word/document.xml")
    out = []
    def boxes(e):
        for c in e:
            if _tag(c) == "txbxContent":
                go(c)
            elif _tag(c) != "Fallback":
                boxes(c)
    def go(e):
        for c in e:
            t = _tag(c)
            if t == "p":
                out.append(_inline(c)); boxes(c)
            elif t == "tr":
                out.append("\t".join(" ".join(_inline(p) for p in cell.iter() if _tag(p) == "p").strip() for cell in c if _tag(cell) == "tc"))
            else:
                go(c)
    go(body)
    return "\n".join(out)


_num = lambda n: [int(x) for x in re.findall(r"\d+", n)] or [0]


def _pptx(path):
    out = []
    with zipfile.ZipFile(path) as z:
        for n in sorted((n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)), key=_num):
            out.append("\n".join(x for x in (_inline(p) for p in _part(z, n).iter() if _tag(p) == "p") if x.strip()))
    return "\n\n".join(out)


def _xlsx(path):
    out, size = [], 0
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        shared = [_inline(e, ("rPh",)) for e in _part(z, "xl/sharedStrings.xml") if _tag(e) == "si"] if "xl/sharedStrings.xml" in names else []
        for n in sorted((n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)), key=_num):
            for row in _part(z, n).iter():
                if _tag(row) != "row":
                    continue
                cells = []
                for c in row:
                    v = next((x.text or "" for x in c if _tag(x) == "v"), "")
                    cells.append(shared[int(v)] if c.get("t") == "s" and v else _inline(c) if c.get("t") == "inlineStr" else v)
                if any(cells):
                    out.append("\t".join(cells)); size += len(out[-1])
                if size > MOST:
                    raise Cant("too long to read")
            out.append("")
    return "\n".join(out)


def _odf(path):
    out = []
    with zipfile.ZipFile(path) as z:
        def words(e):
            t = e.text or ""
            for c in e:
                k = _tag(c)
                t += ("\t" if k == "tab" else "\n" if k == "line-break" else " " * min(50, int(next((v for a, v in c.attrib.items() if a.endswith("}c")), 1))) if k == "s" else "" if k in ("annotation", "note") else words(c)) + (c.tail or "")
            return t
        for e in _part(z, "content.xml").iter():
            if _tag(e) in ("p", "h"):
                out.append(words(e))
    return "\n".join(out)


def docx(text):
    """A simple Word file with these paragraphs, as bytes."""
    esc = lambda s: re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    ps = "".join("<w:p><w:r>%s</w:r></w:p>" % "<w:tab/>".join('<w:t xml:space="preserve">%s</w:t>' % esc(x) for x in line.split("\t")) for line in text.split("\n"))
    head, b = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n', io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", head + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels", head + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml", head + '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>' + ps + "<w:sectPr/></w:body></w:document>")
    return b.getvalue()


# ---------------------------------------------------------------- PDF
class Name(str):
    pass


class Ref(tuple):
    pass


class Op(str):
    pass


_WS, _END = b"\0\t\n\f\r ", b"()<>[]{}/%"
_TOK = re.compile(rb"[^\0\t\n\f\r ()<>\[\]{}/%]+")
_ESC = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}


class Lex:
    def __init__(self, b, i=0):
        self.b, self.i = b, i

    def ws(self):
        b, n = self.b, len(self.b)
        while self.i < n:
            if b[self.i] in _WS:
                self.i += 1
            elif b[self.i] == 37:
                while self.i < n and b[self.i] not in b"\r\n":
                    self.i += 1
            else:
                return True
        return False

    def next(self, deep=0):
        """One thing: dict, list, bytes, number, Name, Op. None = the end."""
        if deep > 60:
            raise ValueError
        if not self.ws():
            return None
        b, i = self.b, self.i; c = b[i]
        if c == 47:
            m = _TOK.match(b, i + 1); t = m.group() if m else b""; self.i = i + 1 + len(t)
            return Name(re.sub(rb"#([0-9a-fA-F]{2})", lambda m: bytes([int(m[1], 16)]), t).decode("latin-1"))
        if c == 40:
            return self.text()
        if b[i:i + 2] == b"<<":
            self.i, d = i + 2, {}
            while True:
                k = self.next(deep + 1)
                if k is None or k == ">>" and isinstance(k, Op):
                    return d
                v = self.obj(deep + 1)
                if isinstance(v, Op) and v == ">>":
                    return d
                if isinstance(k, Name):
                    d[str(k)] = v
        if c == 60:
            e = b.find(b">", i); e = len(b) if e < 0 else e; self.i = e + 1
            h = re.sub(rb"[^0-9a-fA-F]", b"", b[i + 1:e]); return bytes.fromhex((h + b"0" * (len(h) % 2)).decode())
        if c == 91:
            self.i, l = i + 1, []
            while True:
                v = self.obj(deep + 1)
                if v is None or isinstance(v, Op) and v == "]":
                    return l
                l.append(v)
        if b[i:i + 2] == b">>":
            self.i = i + 2; return Op(">>")
        if c in _END:
            self.i = i + 1; return Op(chr(c))
        t = _TOK.match(b, i).group(); self.i = i + len(t)
        if re.fullmatch(rb"[+-]?\d+", t):
            return int(t)
        if re.fullmatch(rb"[+-]?\d*\.\d*", t) and t.strip(b"+-") != b".":
            return float(t)
        return {b"true": True, b"false": False}.get(t, Op(t.decode("latin-1")))

    def obj(self, deep=0):
        v = self.next(deep)
        if type(v) is int and v >= 0:             # "12 0 R"
            m = re.compile(rb"[\0\t\n\f\r ]+(\d+)[\0\t\n\f\r ]+R(?![A-Za-z0-9])").match(self.b, self.i)
            if m:
                self.i = m.end(); return Ref((v, int(m[1])))
        return v

    def text(self):
        b, i, n, deep, out = self.b, self.i + 1, len(self.b), 1, bytearray()
        while i < n:
            c = b[i:i + 1]
            if c == b"\\":
                e = b[i + 1:i + 2]; m = re.compile(rb"[0-7]{1,3}").match(b, i + 1)
                if m:
                    out.append(int(m.group(), 8) & 255); i = m.end(); continue
                if e in b"\r\n" and e:
                    i += 3 if b[i + 1:i + 3] == b"\r\n" else 2; continue
                out += _ESC.get(e, e); i += 2; continue
            deep += (c == b"(") - (c == b")")
            if not deep:
                break
            out += c; i += 1
        self.i = i + 1
        return bytes(out)


def _inflate(b):
    d, out = zlib.decompressobj(), b""
    try:
        out = d.decompress(b, BIG)
    except zlib.error:                      # cut off at the end: what is there counts
        d, parts = zlib.decompressobj(), []
        try:
            n = 0
            for i in range(0, len(b), 512):
                parts.append(d.decompress(b[i:i + 512], BIG)); n += len(parts[-1])
                if n > BIG:
                    break
        except zlib.error:
            pass
        out = b"".join(parts)
    return out


class Pdf:
    def __init__(self, b):
        self.b, self.at, self.objs, self.inside, self.busy, self.end, self.held = b, {}, {}, {}, set(), time.time() + SECS, 0
        if b"%PDF" not in b[:2048]:
            raise Cant("the file is damaged or has a password")
        self.root, locked, i, find = None, False, 0, re.compile(rb"(?<!\d)(\d{1,9})[\0\t\n\f\r ]+(\d{1,5})[\0\t\n\f\r ]+obj\b|\btrailer\b")
        while True:
            m = find.search(b, i)
            if not m:
                break
            self.tick()
            if m[1] is None:
                d, i = self.dict_at(m.end()), m.end()
            else:
                self.at[int(m[1])] = m.end(); self.inside.pop(int(m[1]), None)
                d, i = self.dict_at(m.end()), m.end()
                s = self.stream_at(d, self._i) if d else None
                if s:
                    i = s[1]
                    if d.get("Type") == "ObjStm":
                        self.packed(d, b[s[0]:s[1]])
            if d:
                locked = locked or "Encrypt" in d
                if isinstance(d.get("Root"), Ref):
                    self.root = d["Root"]
                elif d.get("Type") == "Catalog" and not self.root and m[1]:
                    self.root = Ref((int(m[1]), 0))
        if locked:
            raise Cant("the PDF is locked with a password")

    def tick(self):
        if time.time() > self.end:
            raise Cant("it couldn't be read: it takes too long")

    def dict_at(self, i):
        x = Lex(self.b, i)
        if not x.ws() or self.b[x.i:x.i + 2] != b"<<":
            return None
        d = x.next(); self._i = x.i
        return d

    def stream_at(self, d, i):
        m = re.compile(rb"[\0\t\n\f\r ]*stream(\r\n|\n|\r)?").match(self.b, i)
        if not m:
            return None
        s, n = m.end(), d.get("Length")
        if type(n) is int and re.compile(rb"[\0\t\n\f\r ]*endstream").match(self.b, s + n):
            return s, s + n
        e = self.b.find(b"endstream", s)
        return s, e if e >= 0 else len(self.b)

    def packed(self, d, raw):
        try:
            b = self.plain(d, raw); self.held += len(b)       # these stay in memory
            if self.held > BIG * 4:
                raise Cant("it couldn't be read: it needs too much memory")
            x, nums = Lex(b), []
            for _ in range(2 * min(int(d["N"]), len(b) // 4 + 1)):
                nums.append(x.next())
                if not len(nums) % 4096:
                    self.tick()
            for k, off in zip(nums[::2], nums[1::2]):
                self.inside[k] = (b, int(d["First"]) + off); self.at.pop(k, None); self.objs.pop(k, None)
        except (KeyError, TypeError, ValueError):
            pass

    def get(self, v):
        for _ in range(20):
            if not isinstance(v, Ref):
                return v
            n = v[0]
            if n not in self.objs:
                self.objs[n] = Lex(*self.inside[n]).obj() if n in self.inside else Lex(self.b, self.at[n]).obj() if n in self.at else None
            v = self.objs[n]
        return None

    def raw(self, ref):
        """(dict, bytes) of a stream, still packed."""
        if not isinstance(ref, Ref) or ref[0] not in self.at:
            return None, b""
        x = Lex(self.b, self.at[ref[0]]); d = x.next()
        s = self.stream_at(d, x.i) if isinstance(d, dict) else None
        if s and isinstance(d.get("Length"), Ref):
            n = self.get(d["Length"])
            if type(n) is int and re.compile(rb"[\0\t\n\f\r ]*endstream").match(self.b, s[0] + n):
                s = s[0], s[0] + n
        return (d, self.b[s[0]:s[1]]) if s else (None, b"")

    def filters(self, d):
        f = self.get(d.get("Filter")); f = f if isinstance(f, list) else [f] if f else []
        return [{"Fl": "FlateDecode", "AHx": "ASCIIHexDecode", "A85": "ASCII85Decode", "DCT": "DCTDecode"}.get(str(self.get(x)), str(self.get(x))) for x in f]

    def plain(self, d, b, until=""):
        for f in self.filters(d):
            self.tick()
            if f == until:
                return b
            if f == "FlateDecode":
                b = _inflate(b)
            elif f == "ASCIIHexDecode":
                h = re.sub(rb"[^0-9a-fA-F]", b"", b.split(b">")[0]); b = bytes.fromhex((h + b"0" * (len(h) % 2)).decode())
            elif f == "ASCII85Decode":
                b = base64.a85decode(re.sub(rb"\s", b"", b.split(b"~>")[0]).removeprefix(b"<~"))
            else:
                raise ValueError("filter")
        return b

    def data(self, ref):
        d, b = self.raw(ref)
        try:
            return self.plain(d, b) if d else b""
        except ValueError:
            return b""

    def pages(self):
        out, seen = [], set()
        def go(ref, res, deep):
            d = self.get(ref)
            if not isinstance(d, dict) or deep > 40 or isinstance(ref, Ref) and ref[0] in seen or len(out) > 3000:
                return
            if isinstance(ref, Ref):
                seen.add(ref[0])
            res = self.get(d.get("Resources")) or res
            kids = self.get(d.get("Kids"))
            if isinstance(kids, list):
                for k in kids:
                    go(k, res, deep + 1)
            else:
                out.append((d, res or {}))
        root = self.get(self.root)
        if isinstance(root, dict):
            go(root.get("Pages"), {}, 0)
        if not out:
            out = [(d, self.get(d.get("Resources")) or {}) for d in (self.get(Ref((n, 0))) for n in sorted(set(self.at) | set(self.inside))) if isinstance(d, dict) and d.get("Type") == "Page"]
        return out


_GLYPH = {"space": " ", "period": ".", "comma": ",", "hyphen": "-", "colon": ":", "semicolon": ";", "exclam": "!", "question": "?", "parenleft": "(", "parenright": ")", "quoteright": "\u2019", "quoteleft": "\u2018", "quotesingle": "'",
          "quotedbl": '"', "quotedblleft": "\u201c", "quotedblright": "\u201d", "endash": "\u2013", "emdash": "\u2014", "slash": "/", "bullet": "\u2022", "fi": "fi", "fl": "fl", "ff": "ff", "ffi": "ffi", "ffl": "ffl", "germandbls": "\u00df", "percent": "%",
          "ampersand": "&", "at": "@", "plus": "+", "equal": "=", "numbersign": "#", "dollar": "$", "Euro": "\u20ac", "asterisk": "*", "bracketleft": "[", "bracketright": "]", "underscore": "_", "ellipsis": "\u2026", "degree": "\u00b0",
          "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "dotlessi": "\u0131", "ae": "\u00e6", "oe": "\u0153", "oslash": "\u00f8", "nbspace": " ", "AE": "\u00c6", "OE": "\u0152", "Oslash": "\u00d8"}
_MARKS = {"acute": "\u0301", "grave": "\u0300", "circumflex": "\u0302", "dieresis": "\u0308", "tilde": "\u0303", "ring": "\u030a", "cedilla": "\u0327", "caron": "\u030c"}


def _glyph(n):
    import unicodedata
    n = str(n).split(".")[0] or ""
    if n in _GLYPH or len(n) == 1:
        return _GLYPH.get(n, n)
    m = re.fullmatch(r"(?:uni|u)([0-9A-Fa-f]{4,6})", n)
    if m:
        return chr(int(m[1][:4] if n.startswith("uni") else m[1], 16) % 0x110000)
    m = re.fullmatch(r"([A-Za-z])(%s)" % "|".join(_MARKS), n)
    return unicodedata.normalize("NFC", m[1] + _MARKS[m[2]]) if m else ""


class Font:
    def __init__(self, pdf, d):
        self.two = d.get("Subtype") == "Type0"; self.map, self.wide, self.usual = {}, {}, 1000 if self.two else 500
        num = lambda v: v if isinstance(v, (int, float)) else 0
        if self.two:
            kid = pdf.get((pdf.get(d.get("DescendantFonts")) or [None])[0]) or {}
            self.usual = num(pdf.get(kid.get("DW", 1000))); w = pdf.get(kid.get("W")) or []; i = 0
            while i < len(w):
                pdf.tick(); a, b = pdf.get(w[i]), pdf.get(w[i + 1]) if i + 1 < len(w) else None
                if isinstance(b, list):
                    for k, x in enumerate(b):
                        self.wide[a + k] = num(pdf.get(x))
                    i += 2
                elif i + 2 < len(w):
                    for k in range(max(a, 0), min(b, 65535) + 1):
                        self.wide[k] = num(pdf.get(w[i + 2]))
                    i += 3
                else:
                    break
        else:
            enc = pdf.get(d.get("Encoding")); base = enc if isinstance(enc, Name) else pdf.get(enc.get("BaseEncoding")) if isinstance(enc, dict) else None
            for k in range(32, 256):
                self.map[k] = bytes([k]).decode("mac-roman" if base == "MacRomanEncoding" else "cp1252", "ignore")
            k = 0
            for x in (pdf.get(enc.get("Differences")) or [] if isinstance(enc, dict) else []):
                x = pdf.get(x)
                if type(x) is int:
                    k = x
                else:
                    self.map[k] = _glyph(x) or self.map.get(k, ""); k += 1
            f = pdf.get(d.get("FirstChar")) or 0
            for k, x in enumerate(pdf.get(d.get("Widths")) or []):
                self.wide[f + k] = num(pdf.get(x))
            if d.get("Subtype") == "Type3":          # its widths are in a measure of its own
                m = pdf.get(d.get("FontMatrix")) or [.001]; self.wide = {k: v * abs(num(pdf.get(m[0]))) * 1000 for k, v in self.wide.items()}
        if isinstance(d.get("ToUnicode"), Ref):
            self.cmap(pdf.data(d["ToUnicode"]), pdf.tick)
        elif self.two:
            self.map = None

    def cmap(self, b, tick):
        say = lambda x: x.decode("utf-16-be", "ignore") if len(x) > 1 else x.decode("latin-1")
        for part in re.findall(rb"beginbfchar(.*?)endbfchar", b, re.S):
            x = Lex(part)
            while True:
                tick(); a, c = x.next(), x.next()
                if not isinstance(a, bytes) or c is None:
                    break
                if isinstance(c, bytes):
                    self.map[int.from_bytes(a, "big")] = say(c)
        for part in re.findall(rb"beginbfrange(.*?)endbfrange", b, re.S):
            x = Lex(part)
            while True:
                tick(); a, e, c = x.next(), x.next(), x.next()
                if not (isinstance(a, bytes) and isinstance(e, bytes)) or c is None:
                    break
                a, e = int.from_bytes(a, "big"), int.from_bytes(e, "big")
                for k in range(a, min(e, 65535) + 1):
                    if isinstance(c, list):
                        if k - a < len(c) and isinstance(c[k - a], bytes):
                            self.map[k] = say(c[k - a])
                    elif isinstance(c, bytes) and len(c) > 1:
                        self.map[k] = say(c[:-2] + ((int.from_bytes(c[-2:], "big") + k - a) & 65535).to_bytes(2, "big"))
                    elif isinstance(c, bytes):
                        self.map[k] = chr((c or b"\0")[0] + k - a)

    def show(self, b):
        """(words, width in thousandths, how many letters, how many spaces)"""
        codes = [b[i] * 256 + b[i + 1] for i in range(0, len(b) - 1, 2)] if self.two else list(b)
        return "".join((self.map or {}).get(k, "\ufffd") for k in codes), sum(self.wide.get(k, self.usual) for k in codes), len(codes), 0 if self.two else b.count(32)


def _mul(a, b):
    return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3], a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5])


_ONE = (1, 0, 0, 1, 0, 0)


def _page(pdf, stream, res, ctm, out, fonts, deep=0):
    """Goes through what a page draws and writes down its words; a jump down is a new line, a gap is a space."""
    font, size, tc, tw, th, tl, tm, lm, stack, args, x = None, 1, 0, 0, 1, 0, _ONE, _ONE, [], [], Lex(stream)
    own = pdf.get(res.get("Font")) or {}; shapes = pdf.get(res.get("XObject")) or {}
    def show(b):
        nonlocal tm
        if font is None or not isinstance(b, bytes):
            return
        t, w, n, sp = font.show(b); m = _mul(tm, ctm); adv = (w / 1000 * size + tc * n + tw * sp) * th
        e = _mul((1, 0, 0, 1, adv, 0), m); h = abs(size) * ((m[2] ** 2 + m[3] ** 2) ** .5 or 1); last = out["at"]
        ln = (m[0] ** 2 + m[1] ** 2) ** .5 or 1; ux, uy = m[0] / ln, m[1] / ln        # which way the line runs
        if last and out["t"]:
            dx, dy = m[4] - last[0], m[5] - last[1]; along, off = dx * ux + dy * uy, abs(dy * ux - dx * uy)
            if off > .5 * h or along < -3 * h:
                out["t"].append("\n\n" if off > 2.2 * max(h, last[2]) else "\n")
            elif along > .15 * h and not out["t"][-1].endswith((" ", "\n")) and not t.startswith(" "):
                out["t"].append("\t" if along > 3 * h else " ")
        out["t"].append(t); out["at"] = (e[4], e[5], h); tm = _mul((1, 0, 0, 1, adv, 0), tm)
    while True:
        v = x.next()
        if v is None:
            return
        if not isinstance(v, Op):
            args.append(v)
            if len(args) > 2000:
                del args[:1000]
            continue
        a, args = args, []; pdf.tick()
        try:
            if v == "Tj":
                show(a[-1])
            elif v == "TJ":
                for y in a[-1]:
                    if isinstance(y, bytes):
                        show(y)
                    elif isinstance(y, (int, float)):
                        tm = _mul((1, 0, 0, 1, -y / 1000 * size * th, 0), tm)
            elif v in ("'", '"'):
                if v == '"':
                    tw, tc = a[-3], a[-2]
                lm = tm = _mul((1, 0, 0, 1, 0, -tl), lm); show(a[-1])
            elif v == "BT":
                tm = lm = _ONE
            elif v == "Tf":
                n, size = str(a[-2]), a[-1]
                r = own.get(n); k = r if isinstance(r, Ref) else (id(own), n)
                if k not in fonts:
                    d = pdf.get(r); fonts[k] = Font(pdf, d) if isinstance(d, dict) else None
                font = fonts[k]
            elif v in ("Td", "TD"):
                tl = -a[-1] if v == "TD" else tl
                lm = tm = _mul((1, 0, 0, 1, a[-2], a[-1]), lm)
            elif v == "T*":
                lm = tm = _mul((1, 0, 0, 1, 0, -tl), lm)
            elif v == "Tm":
                lm = tm = tuple(a[-6:])
                if len(tm) < 6 or not all(isinstance(q, (int, float)) for q in tm):
                    lm = tm = _ONE
            elif v == "Tc":
                tc = a[-1]
            elif v == "Tw":
                tw = a[-1]
            elif v == "Tz":
                th = a[-1] / 100
            elif v == "TL":
                tl = a[-1]
            elif v == "q":
                stack.append((ctm, font, size, tc, tw, th, tl)) if len(stack) < 500 else None
            elif v == "Q" and stack:
                ctm, font, size, tc, tw, th, tl = stack.pop()
            elif v == "cm" and len(a) >= 6:
                ctm = _mul(tuple(a[-6:]), ctm)
            elif v == "Do" and deep < 8:
                r = shapes.get(str(a[-1])); d, raw = pdf.raw(r)
                if d and d.get("Subtype") == "Form":
                    m = pdf.get(d.get("Matrix")) or _ONE
                    _page(pdf, pdf.data(r), pdf.get(d.get("Resources")) or res, _mul(tuple(m), ctm), out, fonts, deep + 1)
            elif v == "BI":                      # a small picture in the middle of the page
                m = re.compile(rb"\sEI(?=[\s]|$)").search(x.b, x.i); x.i = m.end() if m else len(x.b)
        except (IndexError, TypeError, KeyError, AttributeError):
            continue


SCAN = "there are no words in it that can be read"


def _pdf(path):
    with open(path, "rb") as f:
        pdf = Pdf(f.read())
    out, fonts = [], {}
    for d, res in pdf.pages():
        c = d.get("Contents"); c = c if isinstance(c, Ref) and not isinstance(pdf.get(c), list) else pdf.get(c)
        b = b"\n".join(pdf.data(r) for r in (c if isinstance(c, list) else [c]) if isinstance(r, Ref))
        got = {"t": [], "at": None}; _page(pdf, b, res, _ONE, got, fonts); out.append("".join(got["t"]).strip())
        if sum(map(len, out)) > MOST:
            raise Cant("too long to read")
    t = "\n\n".join(out)
    seen = re.sub(r"\s", "", t)
    if not out:
        raise Cant("the file is damaged or has a password")
    if len(seen) < 12 * len(out) and len(seen) < 200:
        raise Cant(SCAN)
    if seen.count("\ufffd") > len(seen) * .2:
        raise Cant("its letters can't be read out")
    return re.sub(r"[ \t]+\n", "\n", t)


def pages(path, most=6):
    """The biggest picture of each page of a scanned PDF, as JPEG bytes: the pages themselves. Only JPEG scans, the usual kind."""
    with open(path, "rb") as f:
        pdf = Pdf(f.read())
    all_, out = pdf.pages(), []
    for d, res in all_[:most]:
        best = None
        for r in (pdf.get(res.get("XObject")) or {}).values():
            x, raw = pdf.raw(r)
            if x and x.get("Subtype") == "Image" and pdf.filters(x)[-1:] == ["DCTDecode"] and len(raw) > len(best or b""):
                best = pdf.plain(x, raw, "DCTDecode")
        if best:
            out.append(best)
    return out, len(all_)


def _main():
    """filetext.py read|pages <file>: the reader in a process of its own (everyfile._apart). One line of JSON."""
    import json, sys, threading
    t = threading.Timer(SECS * 2, os._exit, (3,)); t.daemon = True; t.start()         # also when KryoSuite itself is gone
    try:
        if sys.argv[1] == "pages":
            b, n = pages(sys.argv[2], 4); r = {"pages": [base64.b64encode(x).decode() for x in b], "n": n}
        else:
            r = {"text": read(sys.argv[2])}
    except Cant as e:
        r = {"cant": str(e)}
    except MemoryError:
        r = {"cant": "it couldn't be read: it needs too much memory"}
    sys.stdout.write(json.dumps(r)); sys.stdout.flush()


if __name__ == "__main__":
    _main()
