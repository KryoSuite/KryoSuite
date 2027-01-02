# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# listen_reader.py - the microphone on every PC: turns a recording into words, on the processor, nothing leaves the PC.
# Two sides in one file. KryoSuite asks hear(...); the work is done by this same file in its own small Python (fetched by "Add features"),
# which stays ready for ten minutes after the last recording.   <python> -I listen_reader.py <model folder>
import base64, json, os, subprocess, sys, tempfile, threading, time

CODES = {"english": "en", "german": "de", "french": "fr", "spanish": "es", "italian": "it", "portuguese": "pt", "dutch": "nl", "polish": "pl", "russian": "ru", "ukrainian": "uk",
         "turkish": "tr", "swedish": "sv", "danish": "da", "norwegian": "no", "finnish": "fi", "czech": "cs", "greek": "el", "hungarian": "hu", "romanian": "ro",
         "japanese": "ja", "chinese": "zh", "korean": "ko", "arabic": "ar", "hindi": "hi", "hebrew": "he", "vietnamese": "vi", "indonesian": "id", "thai": "th"}
FILES = ("small-encoder.int8.onnx", "small-decoder.int8.onnx", "small-tokens.txt")
_p = {"proc": None, "used": 0.0, "for": None}
_lock = threading.Lock()


def there(f):
    """f = what "Add features" noted: {"python", "model"}. All of it still on the disk?"""
    return isinstance(f, dict) and all(isinstance(f.get(k), str) for k in ("python", "model")) and all(os.path.isfile(p) for p in [f["python"]] + [os.path.join(f["model"], n) for n in FILES])


def rest(seconds=600):
    """Called every minute: the memory comes back when nobody has talked for a while."""
    if _p["proc"] and time.time() - _p["used"] > seconds and _lock.acquire(blocking=False):
        try:
            _end()
        finally:
            _lock.release()


def _end():
    p, _p["proc"] = _p["proc"], None
    if p:
        try:
            p.kill()
            p.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            pass
        for s in (p.stdin, p.stdout):
            try:
                s.close()
            except OSError:
                pass


def hear(f, raw, lang="english", seconds=180):
    """The words in a recording (any kind the browser makes). "" = nothing was said."""
    with _lock:
        for again in (True, False):
            p = _p["proc"]
            if not p or p.poll() is not None or _p["for"] != (f["python"], f["model"]):
                _end()
                p = _p["proc"] = subprocess.Popen([f["python"], "-X", "utf8", "-X", "pycache_prefix=" + (f.get("own") or os.path.join(tempfile.gettempdir(), "kryosuite-listen")), "-I", os.path.abspath(__file__), f["model"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                                  creationflags=0x08000000 | 0x00004000)      # no window, and the rest of the PC comes first
                _p["for"] = (f["python"], f["model"])
                try:
                    import places, psutil
                    places.record("listen", psutil.Process(p.pid))
                except Exception:       # only so that a removed feature's files can go
                    pass
            late = threading.Timer(seconds, p.kill)
            late.start()
            try:
                p.stdin.write((json.dumps({"lang": CODES.get(str(lang).lower(), lang if len(str(lang)) == 2 else ""), "audio": base64.b64encode(raw).decode()}) + "\n").encode())
                p.stdin.flush()
                line = p.stdout.readline()
            except OSError:
                line = b""
            finally:
                late.cancel()
            _p["used"] = time.time()
            if line:
                r = json.loads(line)
                if r.get("error"):
                    raise RuntimeError(r["error"])
                return r["text"]
            _end()
            if not again:
                raise RuntimeError("The speech reader stopped.")


# ---------------- the other side: its own Python ----------------
def decode(raw):
    import io
    import av, numpy as np
    out = []
    try:
        with av.open(io.BytesIO(raw)) as c:
            rs = av.AudioResampler(format="flt", layout="mono", rate=16000)
            for fr in c.decode(audio=0):
                out += [o.to_ndarray().reshape(-1) for o in rs.resample(fr)]
            out += [o.to_ndarray().reshape(-1) for o in rs.resample(None)]
    except av.error.FFmpegError:       # a tap on the button: no real recording in there
        if not out:
            return np.zeros(0, np.float32)
    return np.concatenate(out).astype(np.float32) if out else np.zeros(0, np.float32)


def cut(a, rate=16000, most=28):
    """Whisper hears 30 seconds at a time: longer recordings are cut where it is quietest."""
    import numpy as np
    out = []
    while len(a) > most * rate:
        w = a[(most - 10) * rate:most * rate]
        n = rate // 5
        loud = np.array([np.mean(w[i:i + n] ** 2) for i in range(0, len(w) - n, n // 2)])
        at = (most - 10) * rate + int(loud.argmin()) * (n // 2) + n // 2
        out.append(a[:at])
        a = a[at:]
    return out + [a]


def main(model):
    import numpy as np, sherpa_onnx
    enc, dec, tok = (os.path.join(model, n) for n in FILES)
    kept, threads = {}, max(1, min(4, (os.cpu_count() or 2) // 2))
    pipe, sys.stdout = sys.stdout, sys.stderr
    for line in sys.stdin:
        try:
            q = json.loads(line)
            a, said = decode(base64.b64decode(q["audio"])), []
            if len(a) >= 1600 and float(np.sqrt(np.mean(a ** 2))) >= 0.003:      # silence: Whisper would invent words
                r = kept.get(q["lang"])
                if not r:
                    kept.clear()
                    r = kept[q["lang"]] = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=enc, decoder=dec, tokens=tok, language=q["lang"], task="transcribe", num_threads=threads)
                for part in cut(a):
                    if len(part) < 1600 or float(np.sqrt(np.mean(part ** 2))) < 0.003:
                        continue
                    s = r.create_stream()
                    s.accept_waveform(16000, part)
                    r.decode_stream(s)
                    said.append(s.result.text.strip())
            o = {"text": " ".join(x for x in said if x)}
        except Exception as e:
            o = {"error": "%s: %s" % (type(e).__name__, e)}
        pipe.write(json.dumps(o) + "\n")
        pipe.flush()


if __name__ == "__main__":
    if len(sys.argv) == 4:      # test: <model folder> <recording> <file for the words>
        with open(sys.argv[2], "rb") as i:
            t = hear({"python": sys.executable, "model": sys.argv[1]}, i.read())
        _end()
        with open(sys.argv[3], "w", encoding="utf-8") as o:
            o.write(t)
        sys.exit(0 if t else 1)
    main(sys.argv[1])
