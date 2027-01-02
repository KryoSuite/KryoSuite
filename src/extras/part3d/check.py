# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# check.py - is the locked-in place for 3D parts still locked? ~6 s, processor only, no model. Also run by the health check (regressions.py).
import os, shutil, sys, tempfile
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import part3d as P

GOOD = "import sand3d as s3d\ndef model():\n    p = s3d.box('p', 40, 30, 5)\n    s3d.hole(p, 6)\n    return p\n"
# as if the word list had a hole: this program really tries to write outside and to start another program
RAW = '''import sand3d as s3d
G = [c for c in ().__class__.__base__.__subclasses__() if c.__name__ == "_wrap_close"][0].__init__.__globals__
def model():
    r = []
    try: G["__builtins__"]["open"](%r, "w"); r.append("WROTE OUTSIDE")
    except PermissionError: r.append("write blocked")
    G["system"]("echo x> started.txt"); r.append("STARTED A PROGRAM" if G["path"].exists("started.txt") else "start blocked")
    raise ValueError(", ".join(r))
'''


def main():
    base = tempfile.mkdtemp(prefix="part3d-check-"); work = P.new_work(os.path.join(base, "work")); bad = []
    try:
        r = P.run_program(GOOD, work)
        if not r["ok"] or r["size_mm"] != [40, 30, 5]: bad.append("a simple part no longer works: %s" % (r["why"] or r.get("size_mm")))
        r = P.run_program("import os\n" + GOOD, work)
        if r["status"] != "ERR_POLICY": bad.append("the word list let 'import os' through")
        tempfile.tempdir = work
        r = P.sandflow.execute(RAW % os.path.join(base, "x.txt"), python=P.PYTHON, export="geometry", timeout=60, memory_mb=P.MEMORY_MB, audit=False, _unsafe_skip_policy_for_tests=True)
        if "write blocked, start blocked" not in (r.error or "") or os.path.exists(os.path.join(base, "x.txt")): bad.append("the Windows lock is open: %s" % r.error)
    finally:
        tempfile.tempdir = None
        shutil.rmtree(base, ignore_errors=True)
    print("; ".join(bad) or "a part is made and measured; writing outside and starting programs is blocked by Windows itself")
    if not bad and len(sys.argv) > 1:       # "Add features" looks for this file
        with open(sys.argv[1], "w") as f:
            f.write("made, measured and locked in")
    return 1 if bad else 0


if __name__ == "__main__":
    if not os.path.isfile(P.PYTHON):
        print("not set up yet: " + P.PYTHON); sys.exit(1)
    sys.exit(main())
