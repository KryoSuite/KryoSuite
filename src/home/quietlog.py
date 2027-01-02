# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""quietlog.py: the engine writes an answer it couldn't read, word for word, into its own log. Chat text doesn't belong in a log: it is taken out again within a second. The reason, the time and the size stay.
Only the text of such entries is painted over, in place: the engine keeps the file open, so its length must not change. Entries from before this program's start stay as they are."""
import os, re, threading, time
LINE = re.compile(rb"^(?:\[\d+\] )?\d+\.\d\d\.\d{3}\.\d{3} [A-Z] ")
ENTRY = re.compile(rb"^(?:\[\d+\] )?\d+\.\d\d\.\d{3}\.\d{3} [A-Z] [^\r\n]{0,60}?unparsed [\w. -]{1,40} output: ", re.M)
NAMES = ("llama-server.out.log", "llama-server.log")
_mx, FROM = threading.Lock(), {}


def begin(folder):
    """From here on: what the log already holds is left alone."""
    for n in NAMES:
        p = os.path.join(folder, n)
        FROM[p] = os.path.getsize(p) if os.path.isfile(p) else 0


def clean(folder):
    """-> how many entries were painted over"""
    done = 0
    with _mx:
        for n in NAMES:
            p = os.path.join(folder, n)
            try:
                size = os.path.getsize(p); at = FROM.get(p, 0); at = 0 if at > size else at          # a new file after a new start of the engine
                with open(p, "r+b") as f:
                    f.seek(at); b = f.read()
                    for m in ENTRY.finditer(b):
                        z = m.end()
                        while True:                       # up to the engine's next own line
                            e = b.find(b"\n", z); z = len(b) if e < 0 else e + 1
                            if e < 0 or z >= len(b) or LINE.match(b[z:z + 60]):
                                break
                        text = b[m.end():z].rstrip(b"\r\n")
                        note = (b"[taken out: %d letters]" % len(text))[:len(text)].ljust(len(text))
                        if text != note:
                            f.seek(at + m.end()); f.write(note); done += 1
                    f.flush()
                    last = list(ENTRY.finditer(b)); FROM[p] = at + (last[-1].start() if last else b.rfind(b"\n") + 1)
            except OSError:
                pass
    return done


def soon(folder, say=None):
    """After an answer the engine couldn't read. It writes with a delay, so it is looked at three times; nobody waits for it."""
    def run():
        for s in (.3, 1, 4):
            time.sleep(s); n = clean(folder)
            if n and say:
                say("the engine's log: text of %d unread answer(s) taken out" % n)
    threading.Thread(target=run, daemon=True).start()
