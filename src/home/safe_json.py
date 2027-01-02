# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# safe_json.py - reads the app's own data files. A damaged file never stops the app and is never written over:
# a copy of it stays next to it as <name>.damaged. What could still be read is written back; the app goes on without the rest and says so once (NOTES).
import glob, json, os, re, shutil, threading, time

NOTES = []      # names of damaged files, for the log and the window
_seen = {}
_tried = {}
SWAP = threading.Lock()         # held for the moment a file takes the old one's place
guard = lambda path: None       # the lock somebody holds while saving this file, if it has one


def sig(path):
    try:
        st = os.stat(path)
        return st.st_mtime_ns, st.st_size
    except OSError:
        return None


def heal(path, d, was):
    """Write the readable part back, after its damaged copy is safe. was = sig() from before it was read: a file that changed since then, or that is being saved, is left alone."""
    if not was or _tried.get(path, (0, 0))[0] == was and time.time() - _tried[path][1] < 60:
        return False
    lock = guard(path)
    if lock and not lock.acquire(blocking=False):
        return False            # next time
    tmp = "%s.%d-%d.heal.tmp" % (path, os.getpid(), threading.get_ident())
    try:
        _tried[path] = (was, time.time())
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(d, indent=1, ensure_ascii=False))
            f.flush()
            os.fsync(f.fileno())
        with SWAP:
            if sig(path) == was:
                os.replace(tmp, path)
                _tried.pop(path, None)
                return True
    except (OSError, ValueError):
        pass
    finally:
        if lock:
            lock.release()
        try:
            os.remove(tmp)
        except OSError:
            pass
    return False


def keep(path):
    """Put a copy of a damaged file aside, once for every damage. True = nothing can get lost now."""
    try:
        st = os.stat(path)
        if _seen.get(path) == (st.st_mtime_ns, st.st_size):
            return True
        # an empty one gets its copy too: that is how the next start knows it was said
        copy = path + ".damaged"
        there = [os.stat(x) for x in glob.glob(glob.escape(copy) + "*")]
        if not any(x.st_size == st.st_size and abs(x.st_mtime - st.st_mtime) < 2 for x in there):
            shutil.copy2(path, copy + time.strftime("-%Y%m%d-%H%M%S") if there else copy)
            NOTES.append(os.path.basename(path))        # with a copy from an earlier start it was said then
        _seen[path] = (st.st_mtime_ns, st.st_size)
        del NOTES[:-20]
        return True
    except OSError:
        return False


class InUse(PermissionError):
    """Another program holds a file of KryoSuite, so it could not be read."""
    def __str__(self):
        what = "KryoSuite's file \u201c%s\u201d" % self.args[0] if self.args[0] else "this chat's file"
        return "Another program is using %s right now, so nothing was changed. Please try again in a moment." % what


_away = threading.local()       # the files this thread wanted to read last and could not


def _held(path, yes):
    s = _away.__dict__.setdefault("files", set())
    (s.add if yes else s.discard)(os.path.normcase(os.path.abspath(path)))


def sure(path, once=False):
    """Call it before a file is written over. What this thread read could be "nothing" only because another program held the file: then InUse, and the file stays as it is.
    once = for lists that are read only at the start: they go on as soon as a copy of the old file is safe."""
    if os.path.normcase(os.path.abspath(path)) in _away.__dict__.get("files", ()):
        if not (once and keep(path)):
            raise InUse(os.path.basename(path))
        _held(path, False)


def forget(path):
    _held(path, False)


def held(path):
    return os.path.normcase(os.path.abspath(path)) in _away.__dict__.get("files", ())


def read(path, default, good=None):
    """What is in the file, or default when there is none or it is damaged. good(d) = has it the form this file must have?"""
    was = safe = None
    _held(path, False)
    for n in range(10):
        try:
            was = sig(path)
            with open(path, "rb") as f:
                raw = f.read()
            break
        except PermissionError:         # it is being saved this very moment
            time.sleep(0.02 * (n + 1))
        except FileNotFoundError:
            return default
        except OSError:
            _held(path, os.path.exists(path))
            return default
    else:
        _held(path, True)
        return default
    text = raw.decode("utf-8-sig", "replace")
    try:
        if "\ufffd" in text:
            raw.decode("utf-8-sig")
        d = json.loads(text)
    except ValueError:
        safe = keep(path)
        try:                            # whole, with leftovers of an older copy behind its end
            d, end = json.JSONDecoder().raw_decode(text)
        except ValueError:
            return default
        if not isinstance(d, (dict, list)) or not d:
            return default
    if isinstance(default, dict) and not (isinstance(d, dict) and all(type(d.get(k)) is type(v) for k, v in default.items())) or good and not good(d):
        keep(path)
        return default
    if safe:
        heal(path, d, was)
    return d


def rescue(path):
    """Everything that is whole in a file that was cut off or damaged. -> (what could be read, True = the file itself is whole)"""
    try:
        with open(path, "rb") as f:
            text = f.read().decode("utf-8-sig", "replace")
    except OSError:
        return {}, False
    try:
        d = json.loads(text)
        return (d if isinstance(d, dict) else {}), True
    except ValueError:
        pass
    one, skip, out, i = json.JSONDecoder().raw_decode, re.compile(r"[\s,]*").match, {}, text.find("{") + 1

    def value(i):
        v, i = one(text, i)
        if not re.compile(r"\s*[,:\]}]").match(text, i):
            raise ValueError("cut off")         # half a number looks like a whole one
        return v, i
    try:
        while i:
            i = skip(text, i).end()
            if text[i] == "}":
                break
            key, i = value(i)
            i = skip(text, i).end()
            if not isinstance(key, str) or text[i] != ":":
                break
            i = skip(text, i + 1).end()
            if text[i] != "[":
                out[key], i = value(i)
                continue
            out[key], i = [], skip(text, i + 1).end()
            while text[i] != "]":
                v, i = value(i)
                out[key].append(v)
                i = skip(text, i).end()
            i += 1
    except (ValueError, IndexError, RecursionError):
        pass
    return out, False


def rows(d):
    """Every entry is a record of its own."""
    return isinstance(d, dict) and all(isinstance(v, dict) for v in d.values())
