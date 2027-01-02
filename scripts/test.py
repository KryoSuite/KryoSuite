# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""python scripts/test.py [--release]: all tests that need no model, no graphics card and no internet. --release also asks whether changelog, readme, notices and version are ready."""
import os, sys, unittest
sys.dont_write_bytecode = True; ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [os.path.join(ROOT, "scripts"), os.path.join(ROOT, "tests")]
import checks
r = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.discover(os.path.join(ROOT, "tests"))); bad = []
if "--release" in sys.argv:
    bad = checks.release(ROOT); print("\n".join("NOT READY: " + b for b in bad) or "Ready for a release.")
sys.exit(0 if r.wasSuccessful() and r.testsRun and not bad else 1)
