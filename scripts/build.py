# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Puts KryoSuite together from this folder.  python scripts/build.py [--folder | --check]
--check = puts everything together except the window program and checks it; writes no program. --folder = only the unpacked program in out/KryoSuite. Without it also the setup file, its checksum and the release notes in out/release."""
import glob, hashlib, io, json, os, re, shutil, subprocess, sys, zipfile
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import checks, fetch
ROOT, OUT = fetch.ROOT, os.environ.get("KRYO_OUT") or os.path.join(fetch.ROOT, "out"); j = os.path.join
VC_FILES = ("concrt140.dll", "msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "msvcp140_atomic_wait.dll", "msvcp140_codecvt_ids.dll", "vcruntime140.dll", "vcruntime140_1.dll", "vcruntime140_threads.dll")
FIRST = {"app", "runtime", "setup", "licenses", "guide"}      # folders that setups before 0.2.18 know; lines of others begin with "#+ "


def stop(t): sys.exit("STOPPED: " + t)
def read(p):
    if isinstance(p, bytes): return p
    with open(p, "rb") as f: return f.read()


def vc():
    """Microsoft's runtime files, from Build Tools for Visual Studio: the folder Microsoft allows to be passed on. Each must be signed by Microsoft."""
    found = [d for top in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", "")) if top for d in glob.glob(j(top, "Microsoft Visual Studio", "*", "*", "VC", "Redist", "MSVC", "*", "x64", "Microsoft.VC*.CRT")) if all(os.path.isfile(j(d, f)) for f in VC_FILES)]
    if not found: stop("Microsoft's C++ runtime files weren't found. Install \"Build Tools for Visual Studio\" with the C++ build tools (docs/build.md).")
    d = max(found, key=lambda x: [int(n) for n in re.search(r"MSVC[\\/]([\d.]+)", x)[1].split(".")])
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-ChildItem -LiteralPath $env:VCDIR -Filter *.dll | % { $s = Get-AuthenticodeSignature -LiteralPath $_.FullName; if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notlike '*O=Microsoft Corporation*') { $_.Name } }"], env={**{k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}, "VCDIR": d}, capture_output=True, text=True)
    if r.returncode or r.stdout.strip(): stop("not signed by Microsoft: " + (r.stdout + r.stderr).strip())
    print("Runtime files: " + os.path.basename(os.path.dirname(os.path.dirname(d)))); return {f: read(j(d, f)) for f in VC_FILES}


def compiler():
    """Microsoft's C# compiler and the .NET Framework 4.8 reference files, unpacked once into the cache."""
    out = []
    for i, want in (("compiler", "tasks/net472/"), ("net48", "build/.NETFramework/v4.8/")):
        z = zipfile.ZipFile(fetch.part(i)); to = j(fetch.CACHE, i + "-" + fetch.PARTS[i]["sha256"][:8]); out.append(to)
        for n in z.namelist():
            p = os.path.normpath(j(to, n[len(want):]))
            if n.startswith(want) and not n.endswith("/") and p.startswith(to) and not os.path.isfile(p):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "wb") as f: f.write(z.read(n))
    return j(out[0], "csc.exe"), out[1]


def csc(out, sources, refs, icon, manifest, platform, dlls=()):
    exe, ref = compiler()
    r = subprocess.run([exe, "/nologo", "/noconfig", "/nostdlib+", "/target:winexe", "/platform:" + platform, "/optimize+", "/deterministic+", "/debug-", "/pathmap:%s=/src,%s=/src" % (ROOT, OUT), "/langversion:latest", "/warn:0", "/codepage:65001", "/out:" + out, "/win32icon:" + icon, "/win32manifest:" + manifest]
                       + ["/r:" + j(ref, *x.split("/")) + ".dll" for x in refs] + ["/r:" + d for d in dlls] + sources, capture_output=True, text=True, errors="replace")
    if r.returncode: stop(r.stdout + r.stderr)


def maker():
    """Who makes KryoSuite: src/home/maker.json is the only place with the name."""
    m = json.loads(read(j(ROOT, "src", "home", "maker.json")))
    if not re.fullmatch(r"[\w .&-]{1,60}", m["name"]): stop("maker.json: that name can't be used")
    return m["name"], str(m["since"])


def window():
    """KryoSuite.exe 3.0, built from src/window with Microsoft's build tools (a normal Visual Studio project). Here the finished file, exactly the one that was tested. No other files beside it."""
    exe, want = os.environ.get("KRYO_WINDOW"), os.environ.get("KRYO_WINDOW_SHA")
    if not exe or not want: stop("the window program is missing. Build src/window first and set KRYO_WINDOW and KRYO_WINDOW_SHA (docs/build.md). Without it, only --check works.")
    if not os.path.isfile(exe): stop("KRYO_WINDOW names a file that isn't there: " + exe)
    b = read(exe)
    if hashlib.sha256(b).hexdigest() != want.lower(): stop("the window program isn't the tested one")
    return {"KryoSuite.exe": b}


def everything(version, own_window=True):
    """The whole program. -> {place in KryoSuite's folder: bytes or path}"""
    f = {}
    for a, b in (("src/home", "app/home"), ("src/engine", "app/engine"), ("src/setup", "setup"), ("src/extras", "extras"), ("licenses", "licenses")):
        for d, ds, fs in os.walk(j(ROOT, *a.split("/"))):
            ds[:] = [x for x in ds if x != "__pycache__"]
            for x in fs:
                p = j(d, x); f[b + "/" + os.path.relpath(p, j(ROOT, *a.split("/"))).replace("\\", "/")] = p
    f["licenses/KryoSuite-LICENSE.txt"] = j(ROOT, "LICENSE"); f["licenses/THIRD_PARTY_NOTICES.md"] = j(ROOT, "THIRD_PARTY_NOTICES.md")
    for i, to in (("python", "runtime/python/"), ("psutil", "runtime/python/Lib/site-packages/"), ("pillow", "runtime/python/Lib/site-packages/"), ("pynacl", "runtime/python/Lib/site-packages/"), ("cffi", "runtime/python/Lib/site-packages/")):
        with zipfile.ZipFile(fetch.part(i)) as z:
            f.update({to + n.filename: z.read(n) for n in z.infolist() if not n.is_dir() and not re.search(r"(^|/)tests?/|\.dist-info/", n.filename) and not (i == "cffi" and n.filename.startswith("cffi/"))})
    f["runtime/python/python313._pth"] = b"python313.zip\r\n.\r\nLib\\site-packages\r\n"; run = vc(); f.update({"runtime/python/" + k: v for k, v in run.items()})
    with zipfile.ZipFile(fetch.part("llama")) as z:
        inside = {os.path.basename(n.filename): n for n in z.infolist() if not n.is_dir()}
        for n in open(j(ROOT, "scripts", "engine-files.txt")).read().split():
            if n not in inside: stop("the engine's archive has no " + n)
            f["guide/engine/" + n] = z.read(inside[n])
    f.update({"guide/engine/" + k: v for k, v in run.items()}); g = fetch.part("guide"); f["guide/model/" + os.path.basename(g)] = g
    if own_window: f.update({"app/home/window/" + k: v for k, v in window().items()})
    news = checks.section(read(j(ROOT, "CHANGELOG.md")).decode("utf-8"), version) or checks.section(read(j(ROOT, "CHANGELOG.md")).decode("utf-8"), "Unreleased")
    f["app/home/whats-new.txt"] = ("What's new in %s\n" % version + "\n".join(l for l in news.split("\n") if l.startswith("- ")) + "\n").encode("utf-8")
    bad = checks.package(f)
    if bad: stop("; ".join(bad[:20]))
    return f


def table(f, version):
    mark = re.search(r'Mark = "(# [^"]+)"', read(j(ROOT, "installer", "Setup.cs")).decode("utf-8-sig"))[1]; rows = ["# version " + version, mark]
    for k in sorted(f):
        h = hashlib.sha256(f[k]).hexdigest() if isinstance(f[k], bytes) else fetch.digest(f[k]); rows.append("%s%s %d %s" % ("" if k.split("/")[0] in FIRST else "#+ ", h, len(f[k]) if isinstance(f[k], bytes) else os.path.getsize(f[k]), k))
    return ("\n".join(rows) + "\n").encode("utf-8")


def folder(f):
    to = j(OUT, "KryoSuite")
    if os.path.exists(to): shutil.rmtree(to)
    for k, v in f.items():
        p = j(to, *k.split("/")); os.makedirs(os.path.dirname(p), exist_ok=True)
        if isinstance(v, bytes):
            with open(p, "wb") as o: o.write(v)
        else: shutil.copyfile(v, p)
    print("%d files in %s" % (len(f), to))


def setup(f, version):
    """One file: the small setup program, a mark, then a zip with everything."""
    work, rel = j(OUT, "work", "setup"), j(OUT, "release"); [os.makedirs(x, exist_ok=True) for x in (work, rel)]; core = io.BytesIO(); stub, pay = j(work, "stub.exe"), j(work, "payload.zip")
    def stamp(n, how=zipfile.ZIP_DEFLATED): i = zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)); i.compress_type = how; return i
    with zipfile.ZipFile(core, "w") as z:
        for k in sorted(f):
            if not k.startswith("guide/"): z.writestr(stamp(k), read(f[k]), compresslevel=9)
    with zipfile.ZipFile(pay, "w") as z:
        z.writestr(stamp("core.zip", zipfile.ZIP_STORED), core.getvalue())
        for k in sorted(f):
            if k.startswith("guide/"):
                with (io.BytesIO(f[k]) if isinstance(f[k], bytes) else open(f[k], "rb")) as a, z.open(stamp(k, zipfile.ZIP_STORED if k.endswith(".gguf") else zipfile.ZIP_DEFLATED), "w") as b: shutil.copyfileobj(a, b, 1 << 22)
    with open(j(work, "Built.cs"), "w", encoding="utf-8") as o: o.write('static class Built { public const string Version = "%s", Label = "%s", Maker = "%s", Since = "%s"; }\n' % ((version, version) + maker()))
    csc(stub, [j(ROOT, "installer", "Setup.cs"), j(work, "Built.cs")], ("mscorlib", "System", "System.Core", "System.Drawing", "System.Windows.Forms", "System.Management", "System.IO.Compression", "System.Web.Extensions"), j(ROOT, "src", "home", "web", "kryosuite.ico"), j(ROOT, "installer", "app.manifest"), "anycpu")
    name = "KryoSuite-Setup-%s-x64.exe" % version; out = j(rel, name)
    with open(out + ".part", "wb") as o:
        o.write(read(stub)); o.write(b"KRYOPAY1" + os.path.getsize(pay).to_bytes(8, "little"))
        with open(pay, "rb") as a: shutil.copyfileobj(a, o, 1 << 22)
    os.replace(out + ".part", out); h = fetch.digest(out)
    with open(j(rel, "SHA256SUMS.txt"), "w", newline="\n") as o: o.write("%s  %s\n" % (h, name))
    with open(j(rel, "notes.md"), "w", encoding="utf-8", newline="\n") as o: o.write(checks.notes(ROOT, version, h, name))
    print("%s: %.1f MB\nsha256 %s\nNot signed. Not tested by this script." % (out, os.path.getsize(out) / 1e6, h))


if __name__ == "__main__":
    v = read(j(ROOT, "VERSION")).decode().strip(); look = "--check" in sys.argv; f = everything(v, not look); f["setup/files.txt"] = table(f, v)
    if look: print("KryoSuite %s: %d files fit together, WITHOUT the window program (KryoSuite.exe). No setup was made." % (v, len(f)))
    else: folder(f) if "--folder" in sys.argv else setup(f, v)
