# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# start.py - starts one of the makers with KryoSuite's own Python: python start.py <maker.json> <script.py> [...]
# The packages lie in the parts' "site" folders. Nothing is written into a part, nothing is asked from the internet.
import ctypes, json, os, sys

cfg_file, script = os.path.abspath(sys.argv[1]), sys.argv[2]
with open(cfg_file, encoding="utf-8-sig") as f:
    cfg = json.load(f)
os.environ.update(KRYO_MAKER=cfg_file, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1", GRADIO_ANALYTICS_ENABLED="False",
                  HF_HOME=os.path.join(cfg["work"], "cache"), NUMBA_CACHE_DIR=os.path.join(cfg["work"], "cache", "numba"), CUDA_DEVICE_ORDER="PCI_BUS_ID", NO_ALBUMENTATIONS_UPDATE="1")
for d in (cfg.get("vc") or "", os.path.join(cfg["torch"], "python")):      # Microsoft's runtime files that came with KryoSuite, for a PC without them
    for n in ("vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll"):
        if d and os.path.isfile(os.path.join(d, n)):
            try:
                ctypes.WinDLL(os.path.join(d, n))
            except OSError:
                pass
own = os.path.dirname(os.path.abspath(__file__))
if cfg.get("maker") == "amd":      # AMD's part keeps ready-made pieces for the card: in our folder, not in the person's profile
    c = os.path.join(cfg["work"], "cache")
    os.environ.update(MIOPEN_USER_DB_PATH=os.path.join(c, "miopen"), MIOPEN_CUSTOM_CACHE_DIR=os.path.join(c, "miopen"), AMD_COMGR_CACHE_DIR=os.path.join(c, "comgr"))
    os.makedirs(os.path.join(c, "miopen"), exist_ok=True)
    sys.path.insert(0, os.path.join(own, "amd"))
sys.path[:0] = [os.path.normpath(p) for p in list(cfg.get("site") or []) + [os.path.join(cfg[k], "site") for k in ("engine", "torch") if cfg.get(k)]]      # "site": packages only one maker needs; they count first
if script == "comfy":
    here = os.path.join(cfg["engine"], "comfy")
    script = os.path.join(here, "main.py")
    os.chdir(here)
else:
    here = os.path.dirname(os.path.abspath(__file__))
    script = os.path.join(here, script)
sys.path.insert(0, here)
if os.environ.get("KRYO_APP"):      # goes when KryoSuite goes, however that ends: "its number:when it began". The engine goes with its maker
    import threading
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    try:
        num, born = map(int, os.environ["KRYO_APP"].split(":"))
        ah, t4 = k32.OpenProcess(0x00101000, False, num), [ctypes.c_uint64() for _ in range(4)]
        if ah and k32.GetProcessTimes(ctypes.c_void_p(ah), *map(ctypes.byref, t4)):
            gone = abs(t4[0].value / 10000 - 11644473600000 - born) > 1500      # another program has its number now
        else:
            gone = not ah and ctypes.get_last_error() == 87                    # nobody has that number
    except ValueError:
        ah = gone = None
    if gone:
        sys.exit(0)

    def app_gone():
        k32.WaitForSingleObject(ctypes.c_void_p(ah), 0xFFFFFFFF)
        os._exit(0)
    if ah:
        threading.Thread(target=app_gone, daemon=True).start()
if "--with" in sys.argv:            # goes away together with the program that started it
    i = sys.argv.index("--with")
    pid = int(sys.argv[i + 1])
    del sys.argv[i:i + 2]
    import threading
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x00100000, False, pid)

    def watch():
        k.WaitForSingleObject(ctypes.c_void_p(h), 0xFFFFFFFF)
        os._exit(0)
    threading.Thread(target=watch, daemon=True).start()
sys.argv = [script] + sys.argv[3:]
import runpy
runpy.run_path(script, run_name="__main__")
