# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# basic_check.py - Settings > Health & Fix it on another PC: a few quick checks of what KryoSuite itself needs. Same shape as selfcheck.json.
# Looks only at this install. What the person doesn't have is not checked, so it can't show up as broken.
import sizes  # one way of counting GB
import json, os, shutil, time
import places


def run(K, why="button"):
    rows = []

    def test(group, name, f, fix=""):
        try:
            r = f()
            ok, info = r if isinstance(r, tuple) else (bool(r), "")
        except Exception as e:
            ok, info = False, type(e).__name__
        rows.append({"group": group, "name": name, "ok": bool(ok), "info": info, "fix": "" if ok else fix})

    def can_write(d):
        p = os.path.join(d, "check.tmp")
        with open(p, "w") as f:
            f.write("ok")
        os.remove(p)
        return True

    def engine():
        K.engines.port_open(K.ENGINE)
        return bool(json.loads(K.http("GET", K.ENGINE + "/models", timeout=5)).get("data"))
    here = [k for k in K.ini_sections() if k != "*"]
    test("Running", "The app answers", lambda: True)
    if places.get("engine_exe"):
        test("Running", "The AI engine is on this PC", lambda: os.path.isfile(places.get("engine_exe")), "Open the setup and choose the engine again.")
    test("Running", "The AI engine answers", engine, "Press Fix it: it starts the engine.")
    test("Models", "There is at least one model", lambda: (bool(here), "%d in the list" % len(here)), "Open the setup and choose a model.")
    for k in here:
        test("Models", "Model files are here: " + K.names.label(k, True), lambda k=k: K.shelf.here(k), "Its file was moved or deleted. Put it back, or choose another model.")
    test("Files", "Chats can be saved", lambda: can_write(K.CHATS), "KryoSuite can't write in its data folder. Is the disk full or read-only?")
    test("Files", "Logs can be written", lambda: can_write(places.get("logs")), "KryoSuite can't write in its logs folder.")
    test("Files", "Settings can be read", lambda: isinstance(K.settings(), dict), "The settings file is damaged.")
    free = shutil.disk_usage(K.HOME).free
    test("Room", "Room on the disk", lambda: (free > 5e9, "%s free" % sizes.said(free)), "Only %s is free. Make some room." % sizes.said(free))
    out = {"when": time.strftime("%Y-%m-%d %H:%M"), "why": why, "passed": sum(r["ok"] for r in rows), "total": len(rows), "results": rows}
    K.jsave(os.path.join(K.DATA, "selfcheck.json"), out)
    return out
