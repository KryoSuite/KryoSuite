# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""who is asking KryoSuite at this address? Some things only a person may do (say yes, switch 'no limits' on), and a program that a chat started has the same address as the window.
  caller.refuse(handler)   '' = the window or a browser the person opened, else a plain sentence for the answer 403
  caller.who(handler)      window, browser, program (something else of the person), chat, chat browser, unknown
Every command and every Claude Code / OpenCode a chat starts carries MARK (nolimits.env), and so does what that starts. Switching something OFF never asks here."""
import os

MARK = "KRYO_JOB"
BROWSERS = {"msedge", "chrome", "firefox", "brave", "opera", "vivaldi", "chromium", "arc", "librewolf", "waterfox", "zen", "iexplore"}
WINDOW = "kryosuite"
OWN = "KryoSuite's own window (click the snowflake next to the clock)"
ONLY_YOU = "KryoSuite couldn't see that it was you here. Please do it in " + OWN + "."
OTHER_BROWSER = "This browser was opened by a chat, so KryoSuite can't tell that it is you. Please do it in " + OWN + "."
UNSURE = "KryoSuite couldn't tell which program asked. Try again, or do it in " + OWN + "."


def _name(p):
    return p.name().lower().rsplit(".", 1)[0]


def _default_browser():
    """The program Windows opens web pages with. Only read."""
    import winreg
    got = set()
    for kind in ("http", "https"):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\%s\UserChoice" % kind) as k:
                name = winreg.QueryValueEx(k, "ProgId")[0]
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, name + r"\shell\open\command") as k:
                cmd = winreg.QueryValueEx(k, "")[0].strip()
            got.add(_same(cmd[1:].split('"')[0] if cmd.startswith('"') else cmd.split(" ")[0]))
        except (OSError, IndexError, TypeError, AttributeError):
            pass
    return got


def _same(path):
    return os.path.normcase(os.path.realpath(os.path.expandvars(path)))


def _browser(p):
    """One of the known ones, or the one the person has chosen in Windows."""
    if _name(p) in BROWSERS:
        return True
    try:
        return _same(p.exe()) in _default_browser()
    except Exception:
        return False


def _marked(line):
    """True / False, None = Windows doesn't let us look at any of them."""
    seen = False
    for x in line[:6]:
        try:
            if MARK in x.environ():
                return True
            seen = True
        except Exception:
            pass
    return False if seen else None


def _our_window(line):
    """The window's own web part and the window itself, from KryoSuite's folder."""
    for x in line:
        n = _name(x)
        if n == WINDOW:
            try:
                return os.path.normcase(os.path.realpath(x.exe())) == os.path.normcase(os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "window", "KryoSuite.exe")))
            except Exception:
                return False
        if n != "msedgewebview2":
            return False
    return False


def who(handler):
    try:
        import psutil
        import this_pc
        pid = this_pc.owner(handler.client_address[1], handler.connection.getsockname()[1])
        if not pid:
            return "unknown"
        me = os.getpid()
        if pid == me:
            return "program"
        p = psutil.Process(pid)
        line = [p] + list(p.parents()); names = [_name(x) for x in line]; browser = _browser(p)
    except Exception:
        return "unknown"
    if _our_window(line):
        return "window"
    is_window = WINDOW in names and all(n == "msedgewebview2" for n in names[:names.index(WINDOW)])
    at = next((i for i, x in enumerate(line) if x.pid == me), None)
    if at is not None and browser:          # below KryoSuite: the browser window or a page it opened for the person, unless a chat's step or a tool opened it
        chat = _marked(line[:at])
    elif at is not None:
        chat = names[at - 1] != WINDOW
    else:
        chat = _marked(line)
    if chat is None:
        return "unknown"
    if chat:
        return "chat browser" if browser else "chat"
    return "window" if is_window else "browser" if browser else "program"


def refuse(handler, key=True):
    """key=False: for the setup's page, which can't show it."""
    w = who(handler)
    if w == "browser" and key:          # (P15): beside other pages and extensions, so only the page KryoSuite opened itself counts
        import ourtab
        return "" if ourtab.kind(handler) else ourtab.NOT_OURS
    return "" if w in ("window", "browser") else OTHER_BROWSER if w == "chat browser" else UNSURE if w == "unknown" else ONLY_YOU
