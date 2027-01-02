# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# nv_ai_switch.py - status / on / undo for "CUDA - Sysmem Fallback Policy = Prefer No Sysmem Fallback",
# for this KryoSuite's own llama-server.exe ONLY (its path comes with the call). Games and every other program are never touched. Prints one JSON line.
#   status  read-only      on  backup, set, check, and take it back if the check fails      undo  driver default again
#   open    opens the NVIDIA Control Panel (for the by-hand way)
# Found the driver hides this setting. The id in nv_sysmem.py (0x10ECDB82) is really "Antialiasing - Behavior Flags".
# The only setting in the profile the NVIDIA Control Panel made for llama-server.exe is 0x10ECECC9 = 1. The driver will not read
# it back by id (error -160), so the state is read from the driver's own settings export instead.
import json, os, struct, subprocess, sys, tempfile, time

SETTING, ON = 0x10ECECC9, 1
EXE = (sys.argv[2] if len(sys.argv) > 2 else "").replace("\\", "/").lower()
PROFILE = "KryoSuite AI engine (llama-server)"
BACKUPS = sys.argv[3] if len(sys.argv) > 3 else ""
REC = b"\xa4\x00\x10\x00"
BY_HAND = ("NVIDIA Control Panel > Manage 3D settings > Program settings > Add " + EXE.replace("/", "\\") + " > "
           "CUDA - Sysmem Fallback Policy > Prefer No Sysmem Fallback > Apply")


def value_in_export(data):
    """The setting's value for llama-server.exe in an exported profile file, or None. Layout: 16-byte records, then the profile name."""
    i = data.find(REC + struct.pack("<I", SETTING))
    while i >= 0:
        j = i
        while data[j:j + 4] == REC:
            j += 16
        end = j
        while end + 1 < len(data) and data[end:end + 2] != b"\0\0":
            end += 2
        if "llama-server" in data[j:end].decode("utf-16-le", "replace").lower():
            return struct.unpack_from("<I", data, i + 12)[0]
        i = data.find(REC + struct.pack("<I", SETTING), i + 4)
    return None


class Driver:
    """The few driver calls needed, on top of the definitions in nv_sysmem.py."""
    def __init__(self):
        g = {"__name__": "nv"}
        argv, sys.argv = sys.argv, ["nv", "noop"]
        try:
            exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "nv_sysmem.py"), encoding="utf-8").read().split("mode = (sys.argv")[0], g)
        finally:
            sys.argv = argv
        self.g, self.s, self.ref = g, g["sess"], g["byref"]
        self.info_fn = g["fn"](0x61CD6FD6, g["c_void_p"], g["c_void_p"], g["POINTER"](g["NVDRS_PROFILE"]))

    def export(self, path):
        self.g["check"](self.g["SaveToFile"](self.s, self.ref(self.g["ustr"](path))), "export")

    def find(self):
        return self.g["app_profile"](self.s, EXE)[0]

    def info(self, h):
        p = self.g["NVDRS_PROFILE"](); p.version = self.g["ver"](self.g["NVDRS_PROFILE"], 1)
        self.g["check"](self.info_fn(self.s, h, self.ref(p)), "GetProfileInfo")
        return self.g["pystr"](p.profileName), p.numOfApps, p.numOfSettings

    def create(self):
        g = self.g
        p = g["NVDRS_PROFILE"](); p.version = g["ver"](g["NVDRS_PROFILE"], 1); p.profileName = g["ustr"](PROFILE)
        h = g["c_void_p"](); g["check"](g["CreateProfile"](self.s, self.ref(p), self.ref(h)), "CreateProfile")
        a = g["NVDRS_APPLICATION_V1"](); a.version = g["ver"](g["NVDRS_APPLICATION_V1"], 1); a.appName = g["ustr"](EXE); a.userFriendlyName = g["ustr"]("AI engine")
        g["check"](g["CreateApp"](self.s, h, self.ref(a)), "CreateApplication")
        return h

    def set_on(self, h):
        g = self.g
        s = g["NVDRS_SETTING"](); s.version = g["ver"](g["NVDRS_SETTING"], 1); s.settingId = SETTING; s.settingType = 0; s.current.u32 = ON
        return g["SetSetting"](self.s, h, self.ref(s))

    def drop_setting(self, h):
        return self.g["DeleteProfileSetting"](self.s, h, SETTING)

    def drop_profile(self, h):
        self.g["check"](self.g["DeleteProfile"](self.s, h), "DeleteProfile")

    def save(self):
        self.g["check"](self.g["SaveSettings"](self.s), "SaveSettings")

    def close(self):
        self.g["DestroySession"](self.s)


def read(d):
    fd, tmp = tempfile.mkstemp(suffix=".nip"); os.close(fd)
    try:
        d.export(tmp)
        return value_in_export(open(tmp, "rb").read())
    finally:
        os.remove(tmp)


def status(d):
    v, h = read(d), d.find()
    return {"active": v == ON, "text": "On for the AI engine only." if v == ON else "The AI engine has its own NVIDIA settings, but this one is not on." if h else "Off: the AI engine uses NVIDIA's normal setting."}


def remove(d, h):
    name, apps, settings = d.info(h)
    if settings <= 1 and apps == 1 and "llama-server" in name.lower():
        d.drop_profile(h)  # it holds nothing else
        return 0
    return d.drop_setting(h)  # other choices in there stay


def turn_on(d, backups=BACKUPS):
    if read(d) == ON:
        return dict(status(d), ok=True, changed=False)
    bk = os.path.join(backups, "nvidia-profiles-before-on-%s.nip" % time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(backups, exist_ok=True)
    d.export(bk)
    h = d.find(); mine = not h
    if mine:
        h = d.create()
    if d.set_on(h) != 0:  # not saved, so nothing on the PC has changed
        return {"ok": False, "active": False, "changed": False, "by_hand": BY_HAND, "text": "NVIDIA's driver only lets its own Control Panel change this one. Nothing was changed."}
    d.save()
    if read(d) != ON:  # saved but not what we wanted: put it back
        d.drop_profile(h) if mine else d.drop_setting(h)
        d.save()
        return {"ok": False, "active": False, "changed": False, "by_hand": BY_HAND, "text": "The change did not hold, so it was taken back."}
    return dict(status(d), ok=True, changed=True, backup=bk)


def undo(d):
    h = d.find()
    if not h or read(d) is None:
        return dict(status(d), ok=True, changed=False)
    if remove(d, h) != 0:
        return dict(status(d), ok=False, changed=False, by_hand=BY_HAND.replace("Prefer No Sysmem Fallback", "Driver Default"), text="NVIDIA's driver only lets its own Control Panel change this one. Nothing was changed.")
    d.save()
    st = status(d)
    return dict(st, ok=not st["active"], changed=not st["active"])


if __name__ == "__main__":
    act = (sys.argv[1:] or ["status"])[0]
    if act != "open" and not EXE.endswith("/llama-server.exe"):
        sys.exit("which engine?")
    if act == "open":
        app = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-StartApps | Where-Object Name -eq 'NVIDIA Control Panel' | Select-Object -First 1).AppID"], capture_output=True, text=True, creationflags=0x08000000).stdout.strip()
        if app:
            subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + app])
        print(json.dumps({"ok": bool(app), "text": "" if app else "The NVIDIA Control Panel was not found on this PC."}))
    else:
        drv = Driver()
        try:
            print(json.dumps({"status": status, "on": turn_on, "undo": undo}[act](drv)))
        finally:
            drv.close()
