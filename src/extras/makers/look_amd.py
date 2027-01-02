# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# look_amd.py - asks AMD's own part which cards it can use: one line of JSON. Runs by itself, so a problem in there never takes a maker down. Nothing is loaded onto a card.
import json
out = {"cards": [], "trouble": "", "hip": ""}
try:
    import torch
    out["hip"] = str(torch.version.hip or "")
    for i in range(torch.cuda.device_count()):
        p = torch.cuda.get_device_properties(i)
        out["cards"].append({"index": i, "name": p.name, "total": p.total_memory >> 20, "family": str(getattr(p, "gcnArchName", "")).split(":")[0], "bus": getattr(p, "pci_bus_id", None)})
except Exception as e:
    out["trouble"] = "%s %s" % (type(e).__name__, getattr(e, "winerror", None) or "")
print("CARDS " + json.dumps(out), flush=True)
