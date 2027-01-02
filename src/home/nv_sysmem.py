# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# nv_sysmem.py - per-program NVIDIA "CUDA - Sysmem Fallback Policy" through NVIDIA's own driver API (nvapi64.dll, ships with the driver).
# Owner approved: Prefer No Sysmem Fallback for llama-server.exe ONLY, gaming must be unaffected.
#   python nv_sysmem.py probe            read-only: checks the API, the setting's name, current values
#   python nv_sysmem.py apply            backup driver profiles first, then set llama-server.exe -> Prefer No Sysmem Fallback
#   python nv_sysmem.py undo             remove that one setting again (profile created by this script is deleted)
import ctypes, os, sys, time
from ctypes import c_uint32, c_int, c_void_p, byref, POINTER, Structure, sizeof

SETTING_ID = 0x10ECDB82          # CUDA - Sysmem Fallback Policy (name is checked against the driver before any change)
VALUE_NO_FALLBACK = 1            # 0 = driver default, 1 = prefer no sysmem fallback, 2 = prefer sysmem fallback
APP = "llama-server.exe"
PROFILE = "KryoSuite AI engine (llama-server)"
UNI = 2048
NvU16Str = ctypes.c_uint16 * UNI


class NVDRS_BINARY(Structure):
    _fields_ = [("valueLength", c_uint32), ("valueData", ctypes.c_uint8 * 4096)]


class VALUE(ctypes.Union):
    _fields_ = [("u32", c_uint32), ("bin", NVDRS_BINARY), ("wsz", NvU16Str)]


class NVDRS_SETTING(Structure):
    _fields_ = [("version", c_uint32), ("settingName", NvU16Str), ("settingId", c_uint32), ("settingType", c_int), ("settingLocation", c_int),
                ("isCurrentPredefined", c_uint32), ("isPredefinedValid", c_uint32), ("predefined", VALUE), ("current", VALUE)]


class NVDRS_APPLICATION_V1(Structure):
    _fields_ = [("version", c_uint32), ("isPredefined", c_uint32), ("appName", NvU16Str), ("userFriendlyName", NvU16Str), ("launcher", NvU16Str)]


class NVDRS_PROFILE(Structure):
    _fields_ = [("version", c_uint32), ("profileName", NvU16Str), ("gpuSupport", c_uint32), ("isPredefined", c_uint32), ("numOfApps", c_uint32), ("numOfSettings", c_uint32)]


def ver(st, n):
    return sizeof(st) | (n << 16)


def ustr(s):
    a = NvU16Str()
    for i, ch in enumerate(s[:UNI - 1]):
        a[i] = ord(ch)
    return a


def pystr(a):
    out = []
    for v in a:
        if v == 0:
            break
        out.append(chr(v))
    return "".join(out)


nv = ctypes.WinDLL(r"C:\Windows\System32\nvapi64.dll")
QI = nv.nvapi_QueryInterface
QI.restype = c_void_p
QI.argtypes = [c_uint32]


def fn(iid, *args):
    p = QI(iid)
    if not p:
        raise SystemExit("nvapi function 0x%08X not available in this driver" % iid)
    return ctypes.CFUNCTYPE(c_int, *args)(p)


Initialize = fn(0x0150E828)
CreateSession = fn(0x0694D52E, POINTER(c_void_p))
DestroySession = fn(0xDAD9CFF8, c_void_p)
LoadSettings = fn(0x375DBD6B, c_void_p)
SaveSettings = fn(0xFCBC7E14, c_void_p)
SaveToFile = fn(0x2BE25DF8, c_void_p, POINTER(NvU16Str))
NameFromId = fn(0xD61CBE6E, c_uint32, POINTER(NvU16Str))
FindApp = fn(0xEEE566B2, c_void_p, POINTER(NvU16Str), POINTER(c_void_p), POINTER(NVDRS_APPLICATION_V1))
FindProfile = fn(0x7E4A9A0B, c_void_p, POINTER(NvU16Str), POINTER(c_void_p))
CreateProfile = fn(0xCC176068, c_void_p, POINTER(NVDRS_PROFILE), POINTER(c_void_p))
DeleteProfile = fn(0x17093206, c_void_p, c_void_p)
CreateApp = fn(0x4347A9DE, c_void_p, c_void_p, POINTER(NVDRS_APPLICATION_V1))
GetSetting = fn(0x73BF8338, c_void_p, c_void_p, c_uint32, POINTER(NVDRS_SETTING))
SetSetting = fn(0x577DD202, c_void_p, c_void_p, POINTER(NVDRS_SETTING))
DeleteProfileSetting = fn(0xE4A26362, c_void_p, c_void_p, c_uint32)
GetBaseProfile = fn(0xDA8466A0, c_void_p, POINTER(c_void_p))
EnumSettings = fn(0xAE3039DA, c_void_p, c_void_p, c_uint32, POINTER(c_uint32), POINTER(NVDRS_SETTING))
NOT_FOUND = (-160, -163)  # NVAPI_SETTING_NOT_FOUND, NVAPI_PROFILE_NOT_FOUND / EXECUTABLE_NOT_FOUND vary by call


def check(rc, what):
    if rc != 0:
        raise SystemExit("%s failed: nvapi error %d" % (what, rc))


def read(sess, prof, label):
    s = NVDRS_SETTING(); s.version = ver(NVDRS_SETTING, 1)
    rc = GetSetting(sess, prof, SETTING_ID, byref(s))
    if rc != 0:
        return "%s: not set here (driver default) [rc %d]" % (label, rc)
    loc = {0: "this profile", 1: "inherited", 2: "global", 3: "default"}.get(s.settingLocation, s.settingLocation)
    return "%s: value %d (%s)" % (label, s.current.u32, loc)


def app_profile(sess, exe):
    h = c_void_p(); app = NVDRS_APPLICATION_V1(); app.version = ver(NVDRS_APPLICATION_V1, 1)
    rc = FindApp(sess, byref(ustr(exe)), byref(h), byref(app))
    return (h if rc == 0 else None), rc


check(Initialize(), "NvAPI_Initialize")
sess = c_void_p()
check(CreateSession(byref(sess)), "CreateSession")
check(LoadSettings(sess), "LoadSettings")
name = NvU16Str()
rc = NameFromId(SETTING_ID, byref(name))
sname = pystr(name) if rc == 0 else "(unknown, rc %d)" % rc
mode = (sys.argv[1:] or ['noop'])[0]      # only the definitions are used here
