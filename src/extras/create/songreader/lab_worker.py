# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Song measuring and mashups; started by lab.py. Needs numpy, scipy, torch and av only, and the song splitter beside it (split\\split_worker.py) for the voices.
Measuring: onsets from a mel spectrum, tempo from their rhythm, beats by the best path through them (Ellis 2007), key by comparing the notes with the Krumhansl profiles.
Mixing: voices of one song over the music of the other, on bar lines, tempo matched, same loudness, the music makes a little room under the voice."""
import json, os, sys
import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt, lfilter, resample_poly, get_window

SR, LOW, HOP = 44100, 22050, 512
NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
TAG = "personal use - not for sale or monetized uploads"
CAMELOT = {("Ab", "minor"): "1A", ("B", "major"): "1B", ("Eb", "minor"): "2A", ("F#", "major"): "2B", ("Bb", "minor"): "3A", ("C#", "major"): "3B",
           ("F", "minor"): "4A", ("Ab", "major"): "4B", ("C", "minor"): "5A", ("Eb", "major"): "5B", ("G", "minor"): "6A", ("Bb", "major"): "6B",
           ("D", "minor"): "7A", ("F", "major"): "7B", ("A", "minor"): "8A", ("C", "major"): "8B", ("E", "minor"): "9A", ("G", "major"): "9B",
           ("B", "minor"): "10A", ("D", "major"): "10B", ("F#", "minor"): "11A", ("A", "major"): "11B", ("C#", "minor"): "12A", ("E", "major"): "12B"}
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "split"))


# ---------------- measuring ----------------
def spectrum(y, n=2048, hop=HOP):
    y = np.pad(y, n // 2)
    w = get_window("hann", n).astype("float32")
    rows = np.lib.stride_tricks.sliding_window_view(y, n)[::hop]
    return np.concatenate([np.abs(np.fft.rfft(rows[i:i + 512] * w, axis=1)).astype("float32") for i in range(0, len(rows), 512)]).T     # frequencies x moments


def mel(n_fft, bands=64, top=8000.0):
    f = np.fft.rfftfreq(n_fft, 1 / LOW)
    m = 700 * (10 ** (np.linspace(2595 * np.log10(1 + 30 / 700), 2595 * np.log10(1 + top / 700), bands + 2) / 2595) - 1)
    return np.stack([np.clip(np.minimum((f - a) / (b - a), (c - f) / (c - b)), 0, None) for a, b, c in zip(m, m[1:], m[2:])]).astype("float32")


def onsets(s, bands):
    d = 10 * np.log10(np.maximum(bands @ (s ** 2), 1e-8))
    d = np.maximum(d, d.max() - 80)
    o = np.maximum(0, np.diff(d, axis=1, prepend=d[:, :1])).mean(0)
    return o


def beats_of(o, want=0):
    """(tempo, frames of the beats). want = follow this tempo, which is known already."""
    rate = LOW / HOP
    if len(o) < 129:                                             # under three seconds there is no beat to find
        return 0.0, np.array([], int)
    x = (o - np.convolve(o, np.ones(43) / 43, "same")) / (o.std() + 1e-9)
    n = 1 << int(np.ceil(np.log2(2 * len(x))))
    c = np.fft.irfft(np.abs(np.fft.rfft(x, n)) ** 2)[:len(x)]
    lags = np.arange(max(2, int(rate * 60 / 240)), min(len(c) - 1, int(rate * 60 / 40)))
    if len(lags) < 3:
        return 0.0, np.array([], int)
    bpm = 60 * rate / lags
    at = lambda k: np.interp(lags * k, np.arange(len(c)), c, right=0)
    score = (c[lags] + 0.5 * at(2) + 0.25 * at(4)) * np.exp(-0.5 * (np.log2(bpm / 120) / 0.9) ** 2)
    if want:
        score = np.where(np.abs(np.log2(bpm / want)) < 0.06, np.maximum(c[lags], 0), 0)
    i = int(np.argmax(score))
    lag = float(lags[i])
    if 0 < i < len(lags) - 1:                                   # between two steps
        a, b, d = score[i - 1:i + 2]
        lag += 0.5 * (a - d) / (a - 2 * b + d - 1e-12)
    g = np.exp(-0.5 * (np.arange(-int(lag), int(lag) + 1) * 32.0 / lag) ** 2)
    local = np.convolve(x, g, "same")
    back = np.arange(-int(round(2 * lag)), -int(round(lag / 2)) + 1)
    cost = -100.0 * np.log(-back / lag) ** 2
    best, came = np.zeros(len(local)), np.full(len(local), -1)
    for t in range(len(local)):
        p = t + back
        v = np.where(p >= 0, best[np.maximum(p, 0)], 0) + cost
        k = int(np.argmax(v))
        best[t] = local[t] + max(v[k], 0 if p[k] < 0 else v[k])
        came[t] = p[k] if p[k] >= 0 else -1
    tail = max(0, len(best) - int(round(lag * 1.5)))
    t, path = tail + int(np.argmax(best[tail:])), []
    while t >= 0:
        path.append(t)
        t = came[t]
    path = np.array(path[::-1])
    loud = local[path] > 0.1 * np.sqrt(np.mean(local[path] ** 2) + 1e-12)          # beats before the music begins and after it ends
    k = np.flatnonzero(loud)
    path = path[k[0]:k[-1] + 1] if len(k) else path[:0]
    return 60 * rate / lag, path


def rivals(o, bpm):
    """How well other tempos would fit, against this one: {1.5: 0.2, ...}. Around 1 = just as well."""
    x, n = o - np.convolve(o, np.ones(43) / 43, "same"), 1 << int(np.ceil(np.log2(2 * len(o))))
    c = np.fft.irfft(np.abs(np.fft.rfft(x, n)) ** 2)[:len(x)] / np.maximum(1 - np.arange(len(x)) / len(x), .1)
    lag = 60 * LOW / HOP / bpm
    fit = lambda q, js=(1, 2, 3, 4): float(np.mean([np.interp(lag * j / q, np.arange(len(c)), c, right=0) for j in js]))
    one = max(fit(1), 1e-9)
    out = {q: fit(q) / one for q in (1.5, 2 / 3, 4 / 3, .75, 1.25, .8, 2, 3)}
    out["bar"] = {q: fit(q, (4, 8)) / one for q in (1, 1.5, 2 / 3, 4 / 3, .75, 1.25, .8)}          # does the music repeat after four of these beats?
    return out


def smooth(t):
    """Beats are found in steps of 23 ms: each one again from a line through its neighbours. Follows a band that gets slowly faster."""
    if len(t) < 5:
        return t
    out = np.empty(len(t))
    for i in range(len(t)):
        a, b = max(0, i - 6), min(len(t), i + 7)
        out[i] = np.polyval(np.polyfit(np.arange(a, b) - i, t[a:b], 1), 0)
    return out


def steady(o, bpm):
    """(sure, slowest, fastest): the tempo again in pieces of 16 seconds. The same everywhere = sure. A few clear tempos that differ = it changes."""
    rate, size = LOW / HOP, int(16 * LOW / HOP)
    if not bpm or len(o) < size // 2:
        return False, 0.0, 0.0
    got = []
    for a in range(0, max(1, len(o) - size // 2), size // 2):
        x = o[a:a + size]
        if x.max() < 0.1 * o.max() or len(x) < size // 2:       # a quiet part says nothing about the tempo
            continue
        x = (x - np.convolve(x, np.ones(43) / 43, "same")) / (x.std() + 1e-9)
        n = 1 << int(np.ceil(np.log2(2 * len(x))))
        c = np.fft.irfft(np.abs(np.fft.rfft(x, n)) ** 2)[:len(x)] / np.maximum(1 - np.arange(len(x)) / len(x), .1)
        lags = np.arange(int(rate * 60 / 240), min(len(c) - 1, int(rate * 60 / 40)))
        k = 4 if lags[-1] * 4 < len(c) * 0.8 else 2 if lags[-1] * 2 < len(c) * 0.8 else 1
        fine = np.arange(lags[0], lags[-1], 0.05)                # measured over several beats: finer than one step
        sc = sum(np.interp(fine * j, np.arange(len(c)), c) for j in range(1, k + 1)) / k / (c[0] + 1e-9)
        t = 60 * rate / fine
        near = np.exp(-0.5 * (np.log2(t / bpm) / 0.6) ** 2)
        i = int(np.argmax(sc * near))
        v = float(t[i])
        v = min((v, v * 2, v / 2), key=lambda q: abs(np.log2(q / bpm)))
        got.append((v, float(sc[i])))
    if not got:
        return False, 0.0, 0.0
    v, clear = np.array(got).T
    good = clear >= 0.5 * np.median(clear)                      # a piece without a clear beat (the end, a break) has no say
    v, clear = v[good], float(np.median(clear[good]))
    lo, hi = np.percentile(v, [10, 90])
    same = hi / lo < 1.03 and abs(np.median(v) / bpm - 1) < 0.03 and clear > 0.18          # noise 0.05, soft chords 0.2, drums 0.8
    return bool(same), float(lo), float(hi) if clear > 0.35 else 0.0


def meter_of(o, lo, c, bf, deep):
    """(3 or 4, sure): which beats are like each other, the third or the fourth after?"""
    if len(bf) < 16:
        return 4, False
    at = lambda x: np.array([x[max(0, f - 1):f + 2].max() for f in bf])
    a, b = at(o), at(lo)
    q = np.stack([c[:, min(f * HOP // 2048 + 1, c.shape[1] - 1)] for f in bf], 1)
    w = np.concatenate([[(a - a.mean()) / (a.std() + 1e-9)], [1.5 * (b - b.mean()) / (b.std() + 1e-9)], 2 * (q - q.mean(1, keepdims=True)) / (q.std() * 3.5 + 1e-9)])
    like = lambda w, k: float((w[:, k:] * w[:, :-k]).sum() / np.sqrt((w[:, k:] ** 2).sum() * (w[:, :-k] ** 2).sum() + 1e-9))
    three, four = like(w, 3) + like(w, 6), like(w, 4) + like(w, 8)
    drum = np.array([deep[f:f + 4].max() for f in bf])[None]
    drum = drum - drum.mean()
    three, four, beat = three / 2, four / 2, like(drum, 3) + like(drum, 6) - like(drum, 4) - like(drum, 8)       # a tune may repeat every three beats over a drum in four: both have to say the same
    return (3 if three > four else 4), three - four > 0.18 and beat > 0.2 or four - three > 0.12 and beat < 0          # three is rare, so it has to be clearer


def notes(y):
    n = 8192
    s = spectrum(y, n, 2048)
    f = np.fft.rfftfreq(n, 1 / LOW)
    use = np.flatnonzero((f > 65) & (f < 2100))
    p = 12 * np.log2(f[use] / 440.0) + 69
    peak = np.zeros_like(s[use])
    peak[1:-1] = np.where((s[use][1:-1] >= s[use][:-2]) & (s[use][1:-1] >= s[use][2:]), s[use][1:-1], 0)
    off = p - np.round(p)
    w = peak.sum(1)
    tune = np.angle(np.sum(w * np.exp(2j * np.pi * off))) / (2 * np.pi) if w.sum() else 0.0          # a song tuned a little higher or lower
    pc = np.round(p - tune).astype(int) % 12
    c = np.stack([np.sqrt(peak[pc == k]).sum(0) for k in range(12)])
    return c / (np.linalg.norm(c, axis=0) + 1e-9)


def key_of(c):
    prof = c.mean(1)
    if (prof > 0.2 * prof.max()).sum() < 4:                      # a few single notes are no key
        return []
    sc = sorted(((np.corrcoef(prof, np.roll(p, k))[0, 1], k, m) for k in range(12) for p, m in ((MAJ, "major"), (MIN, "minor"))), reverse=True)
    return [{"key": NAMES[k], "mode": m, "score": round(float(s), 3)} for s, k, m in sc[:3]]


def key_sure(keys):
    """True = one key; False = one of the first two; None = it can't be told."""
    if not keys or keys[0]["score"] < 0.7:
        return None
    return keys[0]["score"] - keys[1]["score"] > 0.04


def parts_of(feat, n):
    """Cuts the bars into n pieces that are as alike inside as possible (best cut, not a guess)."""
    b = feat.shape[1]
    n = min(n, b)
    s, q = np.cumsum(np.pad(feat, ((0, 0), (1, 0))), 1), np.cumsum(np.pad((feat ** 2).sum(0), (1, 0)))
    cost = lambda i, j: q[j] - q[i] - ((s[:, j:j + 1] - s[:, i]) ** 2).sum(0) / np.maximum(j - i, 1)
    best, came = np.full((n + 1, b + 1), np.inf), np.zeros((n + 1, b + 1), int)
    best[0, 0] = 0
    for k in range(1, n + 1):
        for j in range(k, b + 1):
            i = np.arange(k - 1, j)
            v = best[k - 1, i] + cost(i, j)
            m = int(np.argmin(v))
            best[k, j], came[k, j] = v[m], i[m]
    cuts, j = [], b
    for k in range(n, 0, -1):
        j = came[k, j]
        cuts.append(int(j))
    return cuts[::-1]


def measure(y):
    """y = one channel at 22050. The same answer as the first song reader gave."""
    s = spectrum(y)
    bands, low = mel(2048), mel(2048, 12, 200.0)
    tempo, bf = beats_of(onsets(s, bands))
    lo = onsets(s, low)
    c, o = notes(y), onsets(s, bands)
    maybe, thirds = [], False
    if tempo and len(bf) > 8:
        v = rivals(o, tempo)
        maybe = [q for q in (1.5, 4 / 3, .75, 2 / 3, 1.25, .8) if v[q] > 0.7 and not (q == 2 / 3 and v[2] > 0.7)]          # (a tempo read at half speed fits there too)
        best = max(maybe, key=lambda q: v["bar"][q], default=None)
        thirds = v[3] > 0.6 and v[3] > v[2]                      # three to a beat: 6/8 or a shuffle
        if best and v["bar"][best] > v["bar"][1] + 0.2:
            tempo, bf = beats_of(o, tempo * best)
            v = rivals(o, tempo) if tempo else v
            maybe = [1 / best]
        maybe = [q for q in maybe if v["bar"][q] > v["bar"][1] - 0.3]          # the music repeats after four of these beats, and not after four of those: no doubt left
    sure, slow, fast = steady(o, tempo)
    sure = sure and not maybe
    n, sure_m = meter_of(o, lo, c, bf, np.sqrt((s[1:11] ** 2).sum(0)))
    sure_m = sure_m and not maybe and not (thirds and n == 4)
    if not sure_m:
        n = 4
    ph = max(range(n), key=lambda o: lo[bf[o::n]].mean() if len(bf[o::n]) else 0)
    first, bt = bf[ph::n], (bf + 1) * HOP / LOW            # a rise is seen one step before the sound is fully there
    even = smooth(bt)[ph:]
    bars = bt[ph::n]
    if len(bt) < 4:
        tempo = 0.0                          # no beat
    if len(bt) > 8 and sure:
        tempo = 60 / np.polyfit(np.arange(len(bt)), bt, 1)[0]
    rms = np.sqrt((s ** 2).mean(0)) / 32
    f = np.fft.rfftfreq(2048, 1 / LOW)
    cent = (f[:, None] * s).sum(0) / (s.sum(0) + 1e-9)
    per_bar, feat = [], []
    lm = np.log10(np.maximum(bands @ (s ** 2), 1e-8))
    for i in range(len(bars) - 1):
        a, b = first[i], max(first[i + 1], first[i] + 1)
        per_bar.append({"bar": i + 1, "t": round(float(bars[i]), 2), "energy": round(float(rms[a:b].mean()), 4), "bright": int(cent[a:b].mean())})
        q = c[:, a * HOP // 2048:max(b * HOP // 2048, a * HOP // 2048 + 1)]
        feat.append(np.concatenate([q.mean(1) if q.size else np.zeros(12), lm[::4, a:b].mean(1) / 2]))
    secs = []
    if per_bar:
        dur = len(y) / LOW
        cuts = sorted({int(round(x / 4) * 4) for x in parts_of(np.stack(feat, 1), max(4, min(12, int(dur // 25))))} | {0})
        for a, z in zip(cuts, cuts[1:] + [len(per_bar)]):
            if z > a:
                secs.append({"from_bar": a + 1, "bars": z - a, "t": per_bar[a]["t"], "energy": round(float(np.mean([x["energy"] for x in per_bar[a:z]])), 4)})
        top = max(x["energy"] for x in secs) or 1
        for x in secs:
            r = x["energy"] / top
            x["level"] = "peak" if r > .85 else "high" if r > .65 else "mid" if r > .4 else "low"
    keys = key_of(c)
    clear = key_sure(keys)
    changes = bool(tempo and not sure and not maybe and fast and fast / slow > 1.04)
    k = 60 * LOW / HOP / max(tempo, 1)
    x = o - o.mean()
    like = lambda k: max(float(np.dot(x[:-j], x[j:])) for j in (int(k), int(k) + 1)) if 1 < k < len(x) - 2 else 0.0
    other = tempo * 2 if tempo < 70 or tempo < 125 and like(k / 2) > 0.4 * like(k) else tempo / 2                # the same song counted twice as fast or half as fast
    said = "changes, about %d to %d" % (round(slow), round(fast)) if changes else "%d (or %d)" % (round(tempo), round(other)) if tempo and sure else "not sure, maybe %d or %d" % tuple(sorted((round(tempo), round(tempo * maybe[0])))) if tempo and maybe and fast else "not sure"
    name = " or ".join("%s %s" % (k["key"], k["mode"]) for k in keys[:1 if clear else 2]) if clear is not None else "not sure"
    return {"duration_s": round(len(y) / LOW, 1), "bpm": round(float(tempo), 2) if sure else None, "bpm_other": round(float(other), 2) if sure else None, "bpm_guess": round(float(tempo), 2),
            "tempo_says": said, "key_says": name, "beats_in_bar": n, "beats": even, "first_downbeat_s": round(float(bars[0]), 3) if len(bars) else 0, "key_top3": keys if clear is not None else [], "meter": "%d/4" % n if sure_m and tempo else "not sure, counted in 4/4",
            "bars": len(per_bar), "sections": secs, "per_bar": per_bar}


def one(y, rate):
    g = np.gcd(LOW, rate)
    return resample_poly(y.mean(0), LOW // g, rate // g).astype("float32")


# ---------------- mixing ----------------
def stretch(x, factor):
    """factor > 1 = faster, same pitch. Overlapping pieces, each laid where it fits the sound before it best (WSOLA): made for voices and small changes."""
    n, hop, reach = 2048, 1024, 512
    if x.shape[1] < 4 * n:
        return x
    w, m = get_window("hann", n).astype("float32"), x.mean(0)
    total = int(x.shape[1] / factor)
    out, pad = np.zeros((2, total + 2 * n), "float32"), np.pad(x, ((0, 0), (reach, 2 * n + 2 * reach)))
    mono, at = np.pad(m, (reach, 2 * n + 2 * reach)), 0
    out[:, :n] += pad[:, reach:reach + n] * np.where(np.arange(n) < hop, 1, w)
    at = reach
    for k in range(1, total // hop + 1):
        want = mono[at + hop:at + hop + n]                       # how the sound would go on
        near = int(k * hop * factor) + reach
        if near + reach + n > len(mono) or len(want) < n:
            break
        zone = mono[near - reach:near + reach + n]
        size = 1 << int(np.ceil(np.log2(len(zone) + n)))
        c = np.fft.irfft(np.fft.rfft(zone, size) * np.conj(np.fft.rfft(want, size)), size)[:2 * reach + 1]
        e = np.cumsum(np.pad(zone ** 2, (1, 0)))
        at = near - reach + int(np.argmax(c / np.sqrt(e[n:n + 2 * reach + 1] - e[:2 * reach + 1] + 1e-6)))
        out[:, k * hop:k * hop + n] += pad[:, at:at + n] * w
    return out[:, :total]


def shift(x, half):
    """Higher or lower by half tones, same length."""
    if not half:
        return x
    from fractions import Fraction
    r = Fraction(2 ** (half / 12)).limit_denominator(200)
    y = resample_poly(x, r.denominator, r.numerator, axis=1).astype("float32")           # shorter and higher ...
    y = stretch(y, y.shape[1] / x.shape[1])                                              # ... and back to its length
    return np.pad(y, ((0, 0), (0, max(0, x.shape[1] - y.shape[1]))))[:, :x.shape[1]]


def loud(x):
    """Loudness as broadcasters measure it (ITU-R BS.1770, 44100)."""
    b1, a1 = [1.5308412300498355, -2.6509799951536985, 1.1690790799210682], [1.0, -1.6636551132560204, 0.7125954280732254]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.9891696736297957, 0.9891990357870394]
    z = lfilter(b2, a2, lfilter(b1, a1, x, axis=1), axis=1)
    n, h = int(0.4 * SR), int(0.1 * SR)
    if z.shape[1] < n:
        z = np.pad(z, ((0, 0), (0, n - z.shape[1])))
    e = np.cumsum(np.pad((z ** 2).sum(0), (1, 0)))
    p = (e[n::h] - e[:-n:h][:len(e[n::h])]) / n
    p = p[p > 10 ** ((-70 + 0.691) / 10)]
    if not len(p):
        return -70.0
    p = p[p > p.mean() * 0.1]
    return float(-0.691 + 10 * np.log10(p.mean()))


def limit(x, top=10 ** (-1 / 20)):
    """No peak above top: turned down a moment before it comes, back up slowly."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    g = np.minimum(1, top / np.maximum(np.abs(x).max(0), 1e-9))
    n = int(0.005 * SR)
    g = minimum_filter1d(g, 2 * n + 1)
    step, k = np.exp(-1 / (0.12 * SR / 64)), g[:len(g) // 64 * 64].reshape(-1, 64).min(1) if len(g) >= 64 else g[:1]
    r = np.empty_like(k)
    v = 1.0
    for i, a in enumerate(k):
        v = min(a, 1 - (1 - v) * step)
        r[i] = v
    r = np.minimum(np.interp(np.arange(len(g)), np.arange(len(k)) * 64 + 32, r), g)
    return np.clip(x * uniform_filter1d(r, n), -top, top)


def free(out, base):
    """A name nothing has yet: an older mashup stays."""
    n = 1
    while True:
        name = base + (" %d" % n if n > 1 else "")
        if not any(os.path.exists(os.path.join(out, name + x)) for x in (".wav", ".json", "_stems")):
            return name
        n += 1


def write(path, x):
    """24-bit sound. Under its real name only when it is whole."""
    import wave
    v = np.clip(np.round(x.T * 8388607), -8388608, 8388607).astype("<i4").reshape(-1, 1)
    with wave.open(path + ".new", "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(3)
        f.setframerate(SR)
        f.writeframes(v.view("u1").reshape(-1, 4)[:, :3].tobytes())
    os.replace(path + ".new", path)


def mix(a, b, out, vocals="auto", half=0, songs=None):
    import split_worker as cut, torch, torchaudio
    os.makedirs(out, exist_ok=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    net, c = cut.load(device)
    own = int(c.get("wave_sample_rate") or SR)
    def two(path):
        x, rate = songs[path] if songs else cut.read(path)
        x = torch.from_numpy(x).float()
        x = torchaudio.functional.resample(x, rate, SR) if rate != SR else x
        y = torchaudio.functional.resample(x, SR, own) if own != SR else x
        v = cut.separate(net, c, y, 0.5, lambda i, n: None)[cut.NAMES.index("vocals")]
        v = torchaudio.functional.resample(v, own, SR)[..., :x.shape[-1]] if own != SR else v
        r = measure(one(x.numpy(), SR))
        return v.numpy(), (x - v).numpy(), r
    VA, IA, ra = two(a)
    VB, IB, rb = two(b)
    if device == "cuda":
        del net
        torch.cuda.empty_cache()
    if not ra["bpm_guess"] or not rb["bpm_guess"]:
        raise ValueError("One of these songs has no beat that can be measured.")
    there = lambda v: float(np.mean(np.abs(v.mean(0)) > 0.02))
    if vocals == "auto":
        vocals = "B" if there(VB) >= there(VA) else "A"
    if vocals == "A":                                             # from here on B is always the one that sings
        a, b, VB, IA, ra, rb = b, a, VA, IB, rb, ra
    bpm_a, bpm_b = ra["bpm_guess"], rb["bpm_guess"]
    ratio = bpm_a / bpm_b
    twice = min((1, 2, .5), key=lambda k: abs(np.log2(ratio * k)))                    # 70 and 140 beats are the same walk: beats of B to one beat of A
    name = lambda p: os.path.splitext(os.path.basename(p))[0]
    doubt = [name(p) for p, r in ((a, ra), (b, rb)) if not r["bpm"]]
    note = ["The tempo of %s isn't certain, so listen whether the voice stays in time." % " and ".join(doubt)] if doubt else []
    n_a, n_b = ra["beats_in_bar"], rb["beats_in_bar"]
    if n_a != n_b:
        note.append("One song counts in three and the other in four, so listen whether the voice fits.")
    if not 0.89 < ratio * twice < 1.12:
        note.append("The voice is sung %d %% %s than in its own song." % (round(abs(ratio * twice - 1) * 100), "faster" if ratio * twice > 1 else "slower"))
    VB = shift(VB, half)
    beats_a, beats_b = ra["beats"], rb["beats"]
    na, nb = (len(beats_a) - 1) // n_a, (len(beats_b) - 1) // n_b
    here = min(na, int(nb * n_b / twice / n_a))
    size = 8 if here >= 24 else 4 if here >= 12 else 2 if here >= 6 else 1                                       # short songs in shorter phrases
    if here < 3:
        raise ValueError("These songs are too short for a mashup.")
    want = size * n_a * twice                                                                                    # beats of B in one phrase
    step = int(-(-want // n_b) * n_b)
    mark = lambda beats, i: int(np.interp(i, np.arange(len(beats)), beats) * SR)
    power = lambda x, u, v: float(np.sqrt(np.mean(x[:, u:max(v, u + 1)].mean(0) ** 2) + 1e-12)) if u < x.shape[1] else 0.0
    blocks = [(k, power(VB, mark(beats_b, k), mark(beats_b, k + want))) for k in range(0, int(np.ceil(len(beats_b) - want)), step)] or [(0, 1.0)]
    mid = np.percentile([e for _, e in blocks], 50)
    sung = sorted(k for k, e in blocks if e >= mid and e > 0.1 * max(x for _, x in blocks)) or [0]
    a_blocks = [(k, power(IA, mark(beats_a, k * n_a), mark(beats_a, (k + size) * n_a))) for k in range(0, na - size + 1, size)]
    if there(VB) < 0.01:
        note.append("Hardly any voice was found in %s." % name(b))
    hi, plan, last = np.percentile([e for _, e in a_blocks], 40), [], -1
    inner = range(1, len(a_blocks) - 1) if len(a_blocks) > 2 else range(len(a_blocks))[-1:]                      # beginning, end and quiet parts stay without a voice ...
    sings = {i for i in inner if a_blocks[i][1] >= hi}
    if len(sings) < len(inner) / 2:                               # ... but a short song with its quiet part in the middle still gets one
        sings = set(sorted(inner, key=lambda i: -a_blocks[i][1])[:-(-len(inner) // 2)])
    n, vox, rim = IA.shape[1], np.zeros((2, IA.shape[1]), "float32"), 4096
    for i, (k, e) in enumerate(a_blocks):
        if i not in sings:
            plan.append({"bars": [k + 1, k + size], "vocal_from_bar": None})
            continue
        last = next((x for x in sung if x > last), sung[0])       # in their own order, so the story stays whole
        plan.append({"bars": [k + 1, k + size], "vocal_from_bar": last // n_b + 1})
        a0, a1, b0, b1 = mark(beats_a, k * n_a), mark(beats_a, (k + size) * n_a), mark(beats_b, last), mark(beats_b, last + want)
        f, before = (b1 - b0) / max(a1 - a0, 1), min(rim, b0)     # each phrase by itself onto the beats that were found: nothing runs away over a long song
        seg = VB[:, b0 - before:b1 + rim]
        seg, before = (stretch(seg, f), int(before / f)) if abs(f - 1) > 0.002 else (seg, before)
        seg = seg[:, before:before + a1 - a0].copy()
        fade = min(int(n_a * 15 / bpm_a * SR), seg.shape[1] // 3)
        if fade:
            ramp = np.linspace(0, 1, fade, dtype="float32")
            seg[:, :fade] *= ramp
            seg[:, -fade:] *= ramp[::-1]
            seg = seg[:, :n - a0]
            vox[:, a0:a0 + seg.shape[1]] += seg
    vox = sosfilt(butter(4, 150, "hp", fs=SR, output="sos"), vox, axis=1)
    vox = vox + 0.25 * sosfilt(butter(2, [2500, 5000], "bp", fs=SR, output="sos"), vox, axis=1)
    on = np.abs(vox).mean(0) > 1e-4
    lu_i = loud(IA)
    lu_v = loud(vox[:, on]) if on.sum() > SR else lu_i
    vox *= 10 ** (np.clip(lu_i - lu_v - 1.5, -24, 24) / 20)       # a silent "voice" isn't blown up
    from scipy.ndimage import uniform_filter1d
    env = uniform_filter1d(np.abs(vox).mean(0), int(0.05 * SR))
    env /= env.max() + 1e-9
    beat = IA - sosfiltfilt(butter(1, [300, 4000], "bp", fs=SR, output="sos"), IA, axis=1) * 0.45 * env          # room where the voice is, not the whole beat down
    beat = beat * (1 - 0.12 * env)
    whole = beat + vox
    peak = max(np.abs(x).max() for x in (whole, beat, vox)) + 1e-9
    whole = limit(whole * 10 ** ((-9.0 - loud(whole)) / 20))
    base = "".join(x if x.isalnum() or x in "-_ " else "_" for x in "mashup_%s_x_%s" % tuple(os.path.splitext(os.path.basename(s))[0][:30] for s in (a, b))).replace(" ", "")
    base = free(out, base)
    file, sd = os.path.join(out, base + ".wav"), os.path.join(out, base + "_stems")
    os.makedirs(sd, exist_ok=True)
    write(file, whole)
    write(os.path.join(sd, "beat_" + os.path.splitext(os.path.basename(a))[0][:30] + ".wav"), beat / peak * 0.89)
    write(os.path.join(sd, "vocals_" + os.path.splitext(os.path.basename(b))[0][:30] + ".wav"), vox / peak * 0.89)
    top = lambda r: CAMELOT.get(tuple((r["key_top3"] or [{}])[0].get(k) for k in ("key", "mode")))
    info = {"use": TAG, "beat_song": os.path.basename(a), "vocal_song": os.path.basename(b), "bpm_beat": bpm_a, "bpm_vocal": bpm_b, "stretch_pct": round((ratio * twice - 1) * 100, 2), "pitch_shift": half,
            "keys_camelot": [top(ra), top(rb)], "plan": plan, "note": " ".join(note), "file": file, "peak_vram_mb": torch.cuda.max_memory_reserved() // 2**20 if device == "cuda" else 0}
    with open(os.path.join(out, base + ".json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1, ensure_ascii=False)
    return info


def pretend(bpm, key, secs, voice=0.0, seed=0, start=0.3, minor=False, drums=1.0, count=4, faster=1.0, chords=1.0):
    """A made-up song: drums, a bass, chords, and something like a voice. faster = its tempo at the end against the beginning."""
    rng, n = np.random.default_rng(seed), int(secs * SR)
    x, i, at = np.zeros(n), 0, start
    hz = lambda k: 440 * 2 ** ((key + k - 9) / 12)
    row = [(0, 3, 7), (5, 8, 12), (7, 11, 14), (0, 3, 7)] if minor else [(0, 4, 7), (5, 9, 12), (7, 11, 14), (0, 4, 7)]
    while at < secs - 0.4:
        beat = 60 / (bpm * faster ** (at / secs))
        a = int(at * SR)
        u = np.arange(min(int(beat * SR), n - a)) / SR
        chord = row[i // count % 4]
        x[a:a + len(u)] += drums * ((0.5 if i % count == 0 else 0.3) * np.sin(2 * np.pi * 55 * u) * np.exp(-u * 18) + 0.12 * rng.standard_normal(len(u)) * np.exp(-u * 60))
        if drums:
            x[a:a + len(u)] += chords * sum(0.05 * np.sin(2 * np.pi * hz(k) * u) for k in chord) * np.exp(-u * 2)
        elif i % count == 0:                                     # long soft chords without a beat
            v = np.arange(min(int(count * beat * SR), n - a)) / SR
            x[a:a + len(v)] += chords * sum(0.08 * np.sin(2 * np.pi * hz(k) * v) for k in chord) * np.sin(np.pi * v / (count * beat)) ** 0.5
        x[a:a + len(u)] += voice * sum(np.sin(2 * np.pi * hz(chord[i % 3] + 12) * h * u + 0.4 * np.sin(2 * np.pi * 5.5 * u)) / h for h in range(1, 8)) * np.hanning(len(u))
        i, at = i + 1, at + beat
    return np.stack([x, x]).astype("float32")


def main(a):
    if a[0] == "--once":
        import shutil
        songs = {"one.wav": (pretend(120, 0, 13), SR), "two.wav": (pretend(124, 7, 13, 0.12, 1), SR)}
        d = os.path.dirname(os.path.abspath(a[1]))
        r = mix("one.wav", "two.wav", os.path.join(d, "mix"), "B", 0, songs)
        shutil.move(r["file"], a[1])
        return {"ok": True, "bpm": [r["bpm_beat"], r["bpm_vocal"]]}
    if a[0] == "read":
        import split_worker as cut
        r = dict(file=os.path.basename(a[1]), **measure(one(*cut.read(a[1]))))
        r.pop("beats")
        if len(a) > 2:
            with open(a[2] + ".tmp", "w", encoding="utf-8") as f:
                json.dump(r, f, indent=1, ensure_ascii=False)
            os.replace(a[2] + ".tmp", a[2])
        r.pop("per_bar")
        return r
    opt = lambda n, d: a[a.index(n) + 1] if n in a else d
    return mix(a[1], a[2], a[3], opt("--vocals", "auto"), int(opt("--shift", 0)))


if __name__ == "__main__":
    try:
        print(json.dumps(main(sys.argv[1:])), flush=True)
    except Exception as e:
        memory = "OutOfMemory" in type(e).__name__ or isinstance(e, MemoryError)
        print(json.dumps({"error": "There wasn't enough memory for this." if memory else str(e) if isinstance(e, ValueError) else "These songs could not be used (%s)." % type(e).__name__}), flush=True)
        print("%s: %s" % (type(e).__name__, str(e)[:300]), file=sys.stderr)
        sys.exit(3 if memory else 1)
