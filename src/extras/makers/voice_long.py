# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# voice_long.py - long texts for the voice maker: cut where a person would breathe, stop, go on later, a small copy of the sound.
# Everything unfinished lies in the voice maker's own work folder on this PC, one folder each: job.json (words and settings), sound.wav (what is done), ref.txt (the recording of a copied voice).
import base64, json, os, re, shutil, struct, time

ONE, MOST = 400, 300           # letters: up to ONE in one go; above that in pieces of at most MOST
END = re.compile("[.!?…]+[\"'”’»«“)\\]]*(?=\\s)|[。！？]+[」』”’）]*|\\n+")
SHORT = set("mr mrs ms dr prof st vs etc approx no nos vol fig ca bzw nr str usw evtl ggf inkl exkl tel abs bd hr fr geb gest sog vgl jh dipl ing jan feb mar mär apr jun jul aug sep sept okt oct nov dez dec mon tue wed thu fri sat sun".split())


def _real_end(text, m):
    """A dot after a short word, a single letter or a number is no end: Dr. Smith, z. B., 24. Dezember."""
    if m.group()[0] != "." or m.group().startswith(".."):
        return True
    w = re.search(r"(\w+)$", text[max(0, m.start() - 20):m.start()])
    if not w:
        return True
    w = w.group(1)
    if w.isdigit() and len(w) <= 2 or len(w) == 1 and w.isalpha() or "." in text[max(0, m.start() - len(w) - 1):m.start()]:
        return False
    return w.lower() not in SHORT


def split(text, most=MOST):
    """Pieces that make exactly the text again when they are put together. Every piece has something to say."""
    sentences, at = [], 0
    for m in END.finditer(text):
        if _real_end(text, m):
            e = m.end()
            while e < len(text) and text[e].isspace():
                e += 1
            if e > at:
                sentences.append(text[at:e])
                at = e
    sentences.append(text[at:])
    fine = []
    for s in sentences:
        while len(s) > most:                       # a sentence without end: at a comma, else at a space, else right there
            w = s[:most]
            i = max(w.rfind(x) + len(x) for x in (", ", "; ", ": ", " – ", "，", "、") if x in w) if any(x in w[most // 3:] for x in (", ", "; ", ": ", " – ", "，", "、")) else w.rfind(" ") + 1
            i = i if i > 0 else most
            fine.append(s[:i])
            s = s[i:]
        fine.append(s)
    out, says = [], lambda s: any(c.isalnum() for c in s)
    for s in fine:
        if out and (len(out[-1]) + len(s) <= most and ("\n\n" not in out[-1] or len(out) == 1 and len(out[0]) < 80) or not says(s) or not says(out[-1])):
            out[-1] += s
        else:
            out.append(s)
    return [s for s in out if s]


def pause(piece):
    """Seconds of silence after a piece: a paragraph breathes longer than a sentence, a comma hardly."""
    s = piece.rstrip()
    return 0.7 if "\n" in piece[len(s):] else 0.3 if s[-1:] in ".!?…。！？\"”»)" else 0.08


def patient(do, *a, seconds=8):
    """A virus scanner or a backup holds a file for a moment: try again for some seconds."""
    end = time.time() + seconds
    while True:
        try:
            return do(*a)
        except PermissionError:
            if time.time() > end:
                raise
            time.sleep(0.1)


# ---------------- did it speak?
def steady(audio, rate, most=8.0):
    """Seconds of sound near the beginning that doesn't move: a murmur, a hum or a hiss. Words go up and down with every syllable (9 dB and more within 0.6 s), a murmur hardly does. A pause is silent and a held "Aaaah" is as loud as the words: neither counts."""
    import numpy as np
    n, w = int(rate * 0.04), 15
    a = np.asarray(audio, dtype="float32")
    a = a[:len(a) // n * n].reshape(-1, n)
    if len(a) <= w:
        return 0.0
    db = 10 * np.log10((a ** 2).mean(1) + 1e-9)
    db = np.convolve(db, np.ones(2) / 2, "valid")
    top = np.percentile(db, 95)
    x = np.arange(w) - (w - 1) / 2
    best = run = 0
    for i in range(len(db) - w + 1):
        y = db[i:i + w] - db[i:i + w].mean()
        between = max(-50.0, top - 30) < db[i:i + w].mean() < top - 5
        run = run + 1 if between and np.ptp(y - x * (x @ y) / (x @ x)) < most else 0        # a slow fade is no movement
        if run and (i - run + 1) * 0.04 <= 1.0:    # only what begins in the first second
            best = max(best, run)
    return round((best + w - 1) * 0.04, 2) if best else 0.0


def judge(audio, rate, words, how=None):
    """-> (the sound without silence before the words, seconds of murmur before them, "" or why this take is no good)"""
    import numpy as np
    a = np.asarray(audio, dtype="float32")
    n = int(rate * 0.04)
    if len(a) < n or float(np.abs(a).max()) < 0.003:
        return a, 0.0, "silent"
    loud = np.flatnonzero((a[:len(a) // n * n].reshape(-1, n) ** 2).mean(1) > 1e-5)
    if len(loud) and loud[0] * n > rate:           # more than a second of nothing: just cut
        a = a[loud[0] * n - rate // 5:]
    lead, slow = steady(a, rate), 1.6 if how else 1.0                            # "sighing", "very slowly": allowed to take its time
    needs = 2.5 + sum(0.6 if c.isdigit() else 0.5 if ord(c) > 0x2E80 else 0.25 for c in words)
    if len(a) > 3 * rate:                          # nothing moves in the whole take: a hum without any words
        db = 10 * np.log10((a[:len(a) // n * n].reshape(-1, n) ** 2).mean(1) + 1e-9)
        if np.percentile(db, 90) - np.percentile(db, 20) < 4:
            return a, round(len(a) / rate, 2), "murmur"
    return a, lead, "murmur" if lead > 1.2 * slow else "far too long" if len(a) / rate > needs * slow else ""


# ---------------- the sound file grows piece by piece
def begin(path, rate):
    with patient(open, path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 36) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", 0))


def append(path, pcm, size):
    """Adds sound behind the first `size` bytes; what a cut left behind them goes. -> the new size. The file can be played after every piece."""
    with patient(open, path, "r+b") as f:
        f.truncate(size)
        f.seek(size)
        f.write(pcm)
        size += len(pcm)
        f.seek(4)
        f.write(struct.pack("<I", min(size - 8, 0xFFFFFFFF)))
        f.seek(40)
        f.write(struct.pack("<I", min(size - 44, 0xFFFFFFFF)))
        f.flush()
        os.fsync(f.fileno())
    return size


# ---------------- unfinished ones
class Shelf:
    def __init__(self, folder):
        self.folder = folder

    def at(self, i, *more):
        if not re.fullmatch(r"\d{8}-\d{6}-\d{1,10}", str(i or "")):
            raise ValueError("This one isn't there any more.")
        return os.path.join(self.folder, i, *more)

    def new(self, job, ref):
        i = "%s-%d" % (time.strftime("%Y%m%d-%H%M%S"), job["seed"] % 10 ** 10)
        os.makedirs(self.at(i))
        if ref:
            with open(self.at(i, "ref.txt"), "w", encoding="ascii") as f:
                f.write(ref)
        self.save(i, job)
        return i

    def save(self, i, job):
        p = self.at(i, "job.json")
        with patient(lambda: open(p + ".new", "w", encoding="utf-8")) as f:
            json.dump(job, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        patient(os.replace, p + ".new", p)

    def load(self, i):
        try:
            with open(self.at(i, "job.json"), encoding="utf-8") as f:
                job = json.load(f)
        except (OSError, ValueError):
            raise ValueError("This one isn't there any more.")
        ref = None
        if os.path.isfile(self.at(i, "ref.txt")):
            with open(self.at(i, "ref.txt"), encoding="ascii") as f:
                ref = f.read()
        return job, ref

    def list(self):
        out = []
        for i in sorted(os.listdir(self.folder), reverse=True) if os.path.isdir(self.folder) else []:
            try:
                j, _ = self.load(i)
                out.append({"id": i, "begins": " ".join(j["text"].split())[:60], "done": j["done"], "total": len(j["pieces"]), "seconds": round(max(0, j["size"] - 44) / 2 / (j["rate"] or 24000))})
            except (ValueError, KeyError):
                pass
        return out

    def drop(self, i):
        """Takes away one unfinished text, on the person's click or when it is finished: only the three files made here."""
        for n in ("job.json", "job.json.new", "sound.wav", "ref.txt", "first.wav"):
            try:
                os.remove(self.at(i, n))
            except FileNotFoundError:
                pass
        try:
            os.rmdir(self.at(i))
        except OSError:
            pass


def free_name(dest):
    """Never over another file."""
    stem, n = dest[:-4], 1
    while os.path.exists(dest):
        n += 1
        dest = "%s-%d.wav" % (stem, n)
    return dest


def whole(dest, data):
    """Under its name there is only ever the whole sound, also when the drive fills up in the middle."""
    try:
        with open(dest + ".new", "wb") as f:
            f.write(data)
        patient(os.replace, dest + ".new", dest)
    except OSError:
        if os.path.isfile(dest + ".new"):
            os.remove(dest + ".new")
        raise


def finish(src, dest):
    """Moves the finished sound to the person's voices, also to another drive; under its name there is only ever the whole sound."""
    try:
        patient(os.rename, src, dest)
    except OSError as e:
        if getattr(e, "winerror", 0) != 17:        # 17: another drive
            raise
        try:
            shutil.copyfile(src, dest + ".new")
            patient(os.rename, dest + ".new", dest)
        except OSError:
            if os.path.isfile(dest + ".new"):
                os.remove(dest + ".new")
            raise


def small(wav):
    """An MP3 beside the sound file, a small part of its size, written in blocks. -> its path"""
    import soundfile as sf
    mp3 = wav[:-4] + ".mp3"
    if not os.path.isfile(mp3):
        try:
            with sf.SoundFile(wav) as r, sf.SoundFile(mp3 + ".new", "w", r.samplerate, r.channels, format="MP3") as w:
                for block in r.blocks(blocksize=r.samplerate * 10, dtype="float32"):
                    w.write(block)
            patient(os.replace, mp3 + ".new", mp3)
        except Exception:
            if os.path.isfile(mp3 + ".new"):       # half a file helps nobody
                os.remove(mp3 + ".new")
            raise
    return mp3


def as_recording(wav):
    return "data:audio/wav;base64," + base64.b64encode(wav).decode()
