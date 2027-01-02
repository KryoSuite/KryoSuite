# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Is a game open? (F4, row 24) Until 0.2.23 only Windows' sign for an old kind of full screen counted (3). Most games today fill the screen as an ordinary window, which Windows calls "busy" (2):
 a big game was running and the old question said no. Only looks; which game it is, is told to nobody and written nowhere."""
import ctypes, re, time, winreg
from ctypes import wintypes as w

GAMES = re.compile(r"(?i)\\(?:steamapps\\common|StarCitizen|Epic Games|Riot Games|GOG Galaxy\\Games|GOG Games|Battle\.net\\Games|XboxGames|EA Games|Rockstar Games|Ubisoft Game Launcher\\games)\\")
NOT = re.compile(r"(?i)launcher|helper|service|overlay|wallpaper|redist|crash|anticheat|_eac|easyanti|battleye|\\Epic Games\\Launcher\\|\\Riot Client\\")
# full screen, but no game: browsers, players, slides, KryoSuite itself, Windows' own
OTHERS = re.compile(r"(?i)\\(?:msedge|msedgewebview2|chrome|brave|firefox|opera\w*|vivaldi|vlc|mpv|mpc-\w+|wmplayer|Microsoft\.Media\.Player|Video\.UI|Netflix|Spotify|POWERPNT|soffice\w*|AcroRd32|Acrobat|obs64|mstsc|parsecd|explorer|LockApp|ShellExperienceHost|SearchHost|ApplicationFrameHost|KryoSuite|python\w*|blender|resolve|photoshop)\.exe$|\\KryoSuite\\")
_seen = [0.0, False]; EVERY = 10
K32, U32 = ctypes.WinDLL("kernel32"), ctypes.WinDLL("user32"); K32.OpenProcess.restype = w.HANDLE; K32.CloseHandle.argtypes = [w.HANDLE]; U32.GetForegroundWindow.restype = w.HWND
K32.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]; U32.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]


def path(pid):
    h = K32.OpenProcess(0x1000, False, pid)
    if not h: return ""
    try:
        b = ctypes.create_unicode_buffer(1024); n = w.DWORD(1024); return b.value if K32.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n)) else ""
    finally: K32.CloseHandle(h)


def paths():
    a = (w.DWORD * 8192)(); n = w.DWORD(); return [path(p) for p in a[:n.value // 4] if p] if K32.K32EnumProcesses(a, ctypes.sizeof(a), ctypes.byref(n)) else []


def screen():
    s = ctypes.c_int(0); return s.value if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(s)) == 0 else 0


def front():
    p = w.DWORD(); U32.GetWindowThreadProcessId(U32.GetForegroundWindow(), ctypes.byref(p)); return path(p.value) if p.value else ""


def steam():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k: return winreg.QueryValueEx(k, "RunningAppID")[0] != 0
    except OSError: return False


def is_game(p):
    return bool(GAMES.search(p or "")) and not NOT.search(p)


def judge(state, before, all_, steam_):
    """state = Windows' word about the screen, before = the program in front, all_ = every program that runs."""
    return state == 3 or steam_ or any(map(is_game, all_)) or (state == 2 and bool(before) and not OTHERS.search(before))


def game():
    """Yes also while it is paused or minimised: it still holds the graphics card."""
    if time.time() - _seen[0] > EVERY or time.time() < _seen[0]:
        try: _seen[:] = time.time(), judge(screen(), front(), paths(), steam())
        except Exception: _seen[:] = time.time(), False
    return _seen[1]
