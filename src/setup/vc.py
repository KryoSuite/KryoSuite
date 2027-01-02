# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# vc.py - Microsoft's Visual C++ files. Some Windows 10 PCs don't have them, so KryoSuite brings its own (they lie beside its Python) and puts them next to an engine it downloaded.
import os, re, shutil

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FROM = os.path.join(HERE, "runtime", "python")
NEED = ("msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll")


def ready():
    """Are they in this KryoSuite?"""
    return all(os.path.isfile(os.path.join(FROM, f)) for f in NEED)


def beside(exe):
    """Copies the ones that are missing next to this engine. Never replaces a file. False = it didn't work (the engine may still run when Windows has them)."""
    to = os.path.dirname(os.path.abspath(exe))
    try:
        for f in sorted(os.listdir(FROM)):
            if re.fullmatch(r"(msvcp140|vcruntime140|concrt140)\w*\.dll", f.lower()) and not os.path.exists(os.path.join(to, f)):
                shutil.copyfile(os.path.join(FROM, f), os.path.join(to, f + ".new"))
                os.replace(os.path.join(to, f + ".new"), os.path.join(to, f))
        return all(os.path.isfile(os.path.join(to, f)) for f in NEED)
    except OSError:
        return False
