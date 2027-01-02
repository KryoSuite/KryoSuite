# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Downloads the outside parts named in parts.json into .cache, from their official addresses. Every file must have the written checksum.
python scripts/fetch.py [part ...]"""
import hashlib, json, os, sys, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); CACHE = os.environ.get("KRYO_CACHE") or os.path.join(ROOT, ".cache")
PARTS = json.load(open(os.path.join(ROOT, "scripts", "parts.json"), encoding="utf-8"))


def digest(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def part(i):
    """-> the path of the checked file; stops when it is another one."""
    d = PARTS[i]; p = os.path.join(CACHE, d["url"].rsplit("/", 1)[1])
    if not os.path.isfile(p):
        os.makedirs(CACHE, exist_ok=True); print("Downloading %s (%.0f MB)" % (d["name"], d["bytes"] / 1e6), flush=True)
        with urllib.request.urlopen(urllib.request.Request(d["url"], headers={"User-Agent": "KryoSuite-build"}), timeout=60) as r, open(p + ".part", "wb") as f:
            while b := r.read(1 << 20):
                f.write(b)
        os.replace(p + ".part", p)
    if digest(p) != d["sha256"]:
        sys.exit("STOPPED: %s has another checksum than parts.json says. Nothing was used. File: %s" % (d["name"], p))
    return p


if __name__ == "__main__":
    for i in sys.argv[1:] or PARTS:
        print("ok  " + os.path.basename(part(i)))
