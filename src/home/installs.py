# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""a normal install into the project's own environment doesn't wait for an OK. Only when the whole command is nothing else and every word of it is known here.
What isn't clearly that goes through the usual rules; nothing is refused here."""
import glob, hashlib, json, os, re
from xml.etree import ElementTree
import nogo, piles

SPEC = r"(?:(?:==|>=|<=|~=|!=|<|>)[\w.*]+,?)*"
PIP = re.compile(r"[A-Za-z0-9][\w.-]*(?:\[[\w,.-]+\])?" + SPEC)                          # requests, "pillow>=10", uvicorn[standard]
NPM = re.compile(r"(?:@[\w.-]+/)?[A-Za-z0-9][\w.-]*(?:@[\w.^~-]+)?")                     # react, @types/node, vite@5
VERSION = re.compile(r"(?:[\w.*^~<>=| -]|\|\|)*")                                         # in package.json: numbers only, never an address
FLAGS = {"pip": {"-u", "--upgrade", "-q", "--quiet", "--no-cache-dir", "--disable-pip-version-check", "--no-input", "--prefer-binary"},
         "npm": {"-d", "--save-dev", "--save", "-s", "--save-exact", "-e", "--no-audit", "--no-fund", "--legacy-peer-deps", "--silent", "--frozen-lockfile"},
         "dotnet": {"--prerelease"}}
OTHER_SOURCE = (".npmrc", ".yarnrc", ".yarnrc.yml", ".pnpmfile.cjs", "nuget.config", "directory.build.props", "directory.build.targets", "directory.build.rsp",
                "directory.packages.props", "directory.solution.props", "directory.solution.targets", "global.json", "msbuild.rsp")      # these can send an install to another place, or run something with it
HOOKS = ("preinstall", "install", "postinstall", "prepublish", "preprepare", "prepare", "postprepare", "dependencies", "pnpm:devPreinstall")      # what runs by itself with an install
STORES = ("https://registry.npmjs.org/", "https://registry.yarnpkg.com/")
DEPS = ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")
# Only what is on these lists is ordinary; anything else in such a file, and a person is asked
PACKAGE = {*DEPS, "name", "version", "description", "main", "module", "browser", "type", "types", "typings", "exports", "scripts", "keywords", "author", "contributors", "license", "repository", "bugs", "homepage",
           "private", "engines", "browserslist", "files", "sideEffects", "funding", "eslintConfig", "prettier", "jest", "babel", "peerDependenciesMeta",
           "bin", "directories", "imports", "publishConfig", "lint-staged", "husky", "commitlint", "stylelint", "nodemon", "ava", "mocha", "nyc", "c8", "tsup", "packageManager", "workspaces", "overrides", "resolutions", "pnpm"}
LOCKED = {*DEPS, "name", "version", "resolved", "integrity", "dev", "optional", "devOptional", "peer", "license", "engines", "peerDependenciesMeta", "bin", "funding", "os", "cpu", "libc", "hasInstallScript",
          "deprecated", "requires", "inBundle", "bundled", "extraneous"}
SDK = {"Microsoft.NET.Sdk" + x for x in ("", ".Web", ".Worker", ".Razor", ".WindowsDesktop")}
PROJECT = {"OutputType", "TargetFramework", "TargetFrameworks", "Nullable", "ImplicitUsings", "UseWPF", "UseWindowsForms", "RootNamespace", "AssemblyName", "LangVersion", "Version", "AssemblyVersion", "FileVersion",
           "ApplicationIcon", "ApplicationManifest", "Authors", "Company", "Product", "Description", "Copyright", "PlatformTarget", "RuntimeIdentifier", "SelfContained", "PublishSingleFile", "InvariantGlobalization",
           "StartupObject", "AllowUnsafeBlocks", "WarningLevel", "TreatWarningsAsErrors", "NoWarn", "Optimize", "DebugType", "IsPackable"}
ITEMS = {"PackageReference", "Compile", "None", "Content", "Resource", "EmbeddedResource", "Page", "ApplicationDefinition", "Folder", "FrameworkReference", "Using", "PrivateAssets", "IncludeAssets", "CopyToOutputDirectory"}


def _in(p, root):
    if nogo.far(p, [root]):
        return False
    p, r = os.path.normcase(os.path.realpath(p)), os.path.normcase(os.path.realpath(root))
    return (p + os.sep).startswith(r.rstrip(os.sep) + os.sep)


def _text(p):
    with open(p, encoding="utf-8-sig") as f:
        t = f.read(30_000_001)
    if len(t) > 30_000_000:
        raise ValueError("too long to look through")
    return t


def _venv(p, root):
    """p lies in the Scripts folder of an environment that belongs to this project."""
    home = os.path.dirname(os.path.dirname(p))
    return _in(p, root) and os.path.isfile(p) and os.path.isfile(os.path.join(home, "pyvenv.cfg")) and _in(os.path.join(home, "Lib", "site-packages"), root) and not os.path.exists(os.path.join(home, "pip.ini"))


def _wanted(p, root):
    """A requirements file of the project that holds nothing but names and versions."""
    lines = [re.sub(r"(^|\s)#.*", "", x).strip() for x in _text(p).splitlines()] if _in(p, root) else ["?"]
    return all(PIP.fullmatch(re.sub(r"\s*([=<>~!,]+)\s*", r"\1", x)) for x in lines if x)


class Odd(Exception):
    """Why a person should look first."""


def _odd_package(d):
    """What isn't ordinary in a package.json, or "". Its own scripts are looked at in own()."""
    extra = set(d) - PACKAGE
    if extra:
        return "package.json has a field that needs a look (%s)" % ", ".join(sorted(extra)[:3])
    odd = [k for g in DEPS for k, v in (d.get(g) or {}).items() if not isinstance(v, str) or not VERSION.fullmatch(re.sub(r"^workspace:", "", v))]
    if odd:
        return "package.json gets %s from somewhere else than the usual store" % odd[0]
    more = d.get("pnpm") or {}
    if set(more) - {"overrides"} or not all(_plain(x) for x in (d.get("overrides"), d.get("resolutions"), more.get("overrides"))):
        return "package.json replaces a package with something else than another version of it"
    return "" if re.fullmatch(r"((npm|pnpm|yarn)@\d[\w.+-]*)?", str(d.get("packageManager") or "")) else "package.json brings its own installer"


def _plain(v):
    """overrides: only versions; "$name" = the version named above."""
    return v is None or isinstance(v, str) and bool(VERSION.fullmatch(v) or re.fullmatch(r"\$(@[\w.-]+/)?[\w.-]+", v)) or isinstance(v, dict) and all(_plain(x) for x in v.values())


def _globs(at):
    """The parts a project names, as they are written there."""
    p, q, out = os.path.join(at, "package.json"), os.path.join(at, "pnpm-workspace.yaml"), []
    if os.path.isfile(p):
        w = json.loads(_text(p)).get("workspaces") or []
        out += w if isinstance(w, list) else w["packages"] if set(w) == {"packages"} else [None]
    if os.path.lexists(q):
        lines = [x for x in _text(q).splitlines() if x.strip() and not x.strip().startswith("#")]
        if [x.strip() for x in lines[:1]] != ["packages:"] or not all(re.fullmatch(r"\s*- [\"']?[^\"'#:]+[\"']?\s*", x) for x in lines[1:]):
            raise Odd("pnpm-workspace.yaml does more than name folders")
        out += [x.strip()[2:].strip().strip("\"'") for x in lines[1:]]
    return out


def _bases(who, at, root):
    """The projects an install in this folder works on, found the way the installers do: the nearest package.json from here up, and the bigger project it is a part of. pnpm: also a bigger one it isn't named in."""
    ups = _above(at); here = next((n for n, x in enumerate(ups) if os.path.isfile(os.path.join(x, "package.json")) or os.path.isdir(os.path.join(x, "node_modules"))), 0)
    if not _in(ups[here], root):
        raise Odd("the project it belongs to lies outside this folder")
    for up in ups[here + 1:]:
        if _globs(up):
            part = os.path.normcase(ups[here]) in [os.path.normcase(os.path.realpath(x)) for x in _members(up, up)]
            if (part or who == "pnpm") and not _in(up, root):
                raise Odd("it belongs to a bigger project outside this folder")
            if part:
                return [up]
            if who == "pnpm":
                return [ups[here], up]
    return [ups[here]]


def _members(at, root):
    """Every folder that is installed together: the project itself, then its parts."""
    out = [at]
    for g in _globs(at):
        if not isinstance(g, str) or re.search(r"[{}()\[\]\\:]|^!?/|(^!?|/)\.\.(/|$)", g):
            raise Odd("it names parts outside the project, or in a way I can't follow (%s)" % g)
        g = re.sub(r"^(\./)+|/+$", "", g.lstrip("!"))
        if "**" in g:
            found = []
            for d, dirs, _ in os.walk(os.path.join(at, re.split(r"[*?\[]", g)[0].rpartition("/")[0])):
                dirs[:] = [x for x in dirs if x not in ("node_modules", ".git")]
                found.append(d)
                if len(found) > 5000:
                    raise Odd("it has too many folders to look through")
        else:
            found = [os.path.join(at, x) for x in glob.glob(g, root_dir=at, include_hidden=True)]
        for d in found:
            if not _in(d, root):
                raise Odd("a part of it lies outside the project (%s)" % os.path.basename(d))
            if os.path.isfile(os.path.join(d, "package.json")) and os.path.normpath(d) not in [os.path.normpath(x) for x in out]:
                out.append(d)
    return out


def _odd_lock(d, parts):
    """package-lock.json, npm-shrinkwrap.json: every piece has only known fields and comes from the usual store, or is a part of this project (parts)."""
    if set(d) - {"name", "version", "lockfileVersion", "requires", "packages", "dependencies"}:
        return True
    for k, v in (d.get("packages") or {}).items():
        if v.get("link"):
            if set(v) - {"link", "resolved"} or os.path.normpath(str(v.get("resolved"))) not in parts:
                return True
        elif not k or os.path.normpath(k) in parts:
            if set(v) - LOCKED - {"workspaces"} or "resolved" in v or not _numbers(v):
                return True
        elif set(v) - LOCKED or "node_modules/" not in "/" + k or "resolved" not in v and not v.get("inBundle") or not str(v.get("resolved") or STORES[0]).startswith(STORES) or not _numbers(v):
            return True

    def old(ds):
        return any(set(v) - LOCKED or not (VERSION.fullmatch(str(v.get("version"))) or str(v.get("version")).startswith("file:") and os.path.normpath(v["version"][5:]) in parts)
                   or not str(v.get("resolved") or STORES[0]).startswith(STORES) or old(v.get("dependencies") or {}) for v in ds.values())
    return old(d.get("dependencies") or {})


def _numbers(v):
    return VERSION.fullmatch(str(v.get("version") or "")) and all(isinstance(x, str) and VERSION.fullmatch(x) for g in DEPS for x in (v.get(g) or {}).values())


Q = r"[\"']?"
YARN = re.compile(r"#.*|\s*|(?:%s(?:@[\w.-]+/)?[\w.-]+@[\w.*^~<>=| -]*%s(?:, |:$))+|  version \"[\w.+-]+\"|  resolved \"https://registry\.(?:yarnpkg\.com|npmjs\.org)/[^\"\s]+\"|  integrity [\w+/= -]+|  (?:optionalD|d)ependencies:|    %s(?:@[\w.-]+/)?[\w.-]+%s \"?[\w.*^~<>=| -]*\"?" % (Q, Q, Q, Q))
PNPM = [(r"resolution:.*", r"resolution: \{integrity: [\w+/=-]+\}"), (r"version:.*", r"version: %s\d[\w.+-]*(?:\([^:]*\))*%s" % (Q, Q)), (r"specifier:.*", r"specifier: %s(?:workspace:)?[\w.*^~<>=| -]+%s" % (Q, Q)), (r"(?:tarball|directory|repo|commit|path|patch|type|integrity)\b.*:.*", r"(?:%s[\w./@-]+@.*)" % Q)]
PNPM_TOP = {"lockfileVersion", "settings", "overrides", "importers", "packages", "snapshots", *DEPS}


def _odd_pnpm(t, parts):
    top = here = ""
    for x in t.splitlines():
        s = x.strip()
        if s and x[0] not in " #":
            top = s.partition(":")[0]
            if top not in PNPM_TOP:
                return True
        if top == "importers" and re.match(r"  \S", x):
            here = os.path.normpath(re.sub(r":(\s*\{\})?$", "", s).strip("\"'"))
            if here not in parts:
                return True
        link = re.fullmatch(r"version: %slink:([^\"']+)%s" % (Q, Q), s)
        if link and top == "importers" and os.path.normpath(os.path.join(here, link[1])) in parts:
            continue
        if top == "overrides" and x[:1] == " " and not re.fullmatch(r"%s[@\w./>^~<=*-]+%s: %s[\w.*^~<>=| -]+%s" % (Q, Q, Q, Q), s):
            return True
        if not s.startswith("deprecated:") and "://" in s or any(re.fullmatch(a, s) and not re.fullmatch(b, s) for a, b in PNPM):
            return True
        if top in ("packages", "snapshots") and re.match(r"  \S", x) and not re.fullmatch(r"%s/?(?:@[\w.-]+/)?[\w.-]+@\d[\w.+-]*(?:\([^:]*\))*%s:(?: \{\})?" % (Q, Q), s):
            return True
    return False


def _odd_npm(at, root):
    parts = _members(at, root); names = {os.path.normpath(os.path.relpath(x, at)) for x in parts}
    for x in parts:
        d = json.loads(_text(os.path.join(x, "package.json"))); hit = next((f for f in os.listdir(x) if f.lower() in OTHER_SOURCE or f.lower() == "binding.gyp"), None)
        why = _odd_package(d) or "a part of it has parts of its own" * bool(x != at and d.get("workspaces")) or hit and "the file %s changes what an install does" % hit
        if why or not _in(os.path.join(x, "node_modules"), root):
            return why or "node_modules leads out of the project"
        for f, bad in (("package-lock.json", lambda t: _odd_lock(json.loads(t), names)), ("npm-shrinkwrap.json", lambda t: _odd_lock(json.loads(t), names)), ("pnpm-lock.yaml", lambda t: _odd_pnpm(t, names)),
                       ("yarn.lock", lambda t: not all(YARN.fullmatch(y) for y in t.splitlines())), ("bun.lock", lambda t: True), ("bun.lockb", lambda t: True)):
            p = os.path.join(x, f)
            if os.path.lexists(p) and (not _in(p, root) or bad(_text(p))):
                return f + " names another place than the usual store, or has something in it I don't know"
    return ""


def _own(who, at, root):
    """The project's own scripts that run by themselves with an install: {package.json: their text, each file they start: what is in it, None = not found}."""
    out = {}
    for x in [y for b in _bases(who, at, root) for y in _members(b, root)]:
        p = os.path.join(x, "package.json"); every = json.loads(_text(p)).get("scripts") or {}; todo, run = [k for k in HOOKS if k in every], {}
        while todo:
            k = todo.pop()
            if k in run:
                continue
            run[k] = str(every[k])
            for m in re.finditer(r"(?i)\b(?:npm|pnpm|yarn)(?:\.cmd)?\s+(?:(?:run|run-script)\s+)?([\w:.-]+)|\b(?:run-[sp]|npm-run-all)\s+([^&|;]+)", run[k]):
                if m[2] and re.search(r"[*{]", m[2]):
                    out[p + " (" + k + ")"] = None              # names many scripts at once: nobody can say here which
                todo += [y for w in (m[1] or m[2]).split() for y in ("pre" + w, w, "post" + w) if y in every]
            for part, where in piles.parts(run[k], x):
                files = re.findall(r"(?i)[^\s\"'=]+\.(?:[cm]?[jt]s|py|ps1|bat|cmd|vbs|sh)\b", part) + re.findall(r"(?i)(?:^|\s)(?:node|python|tsx|ts-node|sh|bash)(?:\.exe)?\s+([\w./\\][^\s\"'=]*)(?=\s|$)", part)
                for f in dict.fromkeys(files):
                    f = os.path.normpath(os.path.join(where or x, f))
                    if nogo.far(f, [root]):
                        out[f] = None
                        continue
                    f = next((y for y in (f, f + ".js", os.path.join(f, "index.js")) if where and os.path.isfile(y)), f)
                    try:
                        with open(f, "rb") as h:
                            out[f] = h.read()
                    except OSError:
                        out[f] = None
        if run:
            out[p] = json.dumps(run, indent=1, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return out


def _installs(command, root):
    """Every install into a project in this command: (npm, dotnet ..., the folder it works in, "" = nobody can say)."""
    for part, at in piles.parts(command, root):
        m = re.match(r"(?i)(?:&\s*)?[\"']?(npm|pnpm|yarn|dotnet)(?:\.cmd|\.exe)?[\"']?(?:\s+(.*))?$", part)
        w = (m[2] or "").split() if m else []
        if m and (w[:1] in (["restore"], ["add"]) if m[1].lower() == "dotnet" else m[1].lower() == "yarn" and not w or any(x in ("install", "i", "add", "ci") for x in w[:3])):
            yield m[1].lower(), at


def own(command, root):
    """What the installs in this command start of the project's own. It is shown on the card, and is part of the mark of the step."""
    out = {}
    for who, at in _installs(command, root):
        if who != "dotnet" and at and _in(at, root):
            try:
                out.update(_own(who, at, root))
            except (OSError, ValueError, TypeError, AttributeError, KeyError, RecursionError, Odd):
                pass                         # odd() says why
    return out


def sign(command, root):
    """One short word for exactly these scripts. "" = there are none, or one can't be found, so nobody can know them again."""
    got = own(command, root)
    return hashlib.sha1(json.dumps([[p, hashlib.sha1(b).hexdigest()] for p, b in sorted(got.items())]).encode("utf-8")).hexdigest() if got and None not in got.values() else ""


def _odd_dotnet(at, root):
    names = os.listdir(at); mine = [x for x in names if x.lower().endswith((".csproj", ".fsproj", ".vbproj"))]
    if len(mine) != 1 or any(x.lower().endswith((".rsp", "proj.user")) for x in names):
        return "" if not mine else "this folder has settings of its own for building"
    t = _text(os.path.join(at, mine[0])); obj = os.path.join(at, "obj")
    if "<!" in re.sub(r"(?s)<!--.*?-->", "", t) or not _in(obj, root) or os.path.isdir(obj) and any(re.search(r"(?i)proj\..*\.(props|targets)$", x) and not re.search(r"(?i)\.nuget\.g\.(props|targets)$", x) for x in os.listdir(obj)):
        return "the project file does more than name packages"
    top = ElementTree.fromstring(t); ok = top.tag == "Project" and top.get("Sdk") in SDK and set(top.attrib) == {"Sdk"} and "$(" not in t and "@(" not in t
    for g in top:
        ok = ok and not g.attrib and (g.tag == "PropertyGroup" and all(x.tag in PROJECT and not x.attrib and not len(x) for x in g) or g.tag == "ItemGroup" and all(x.tag in ITEMS and set(x.attrib) <= {"Include", "Update", "Remove", "Version", "PrivateAssets", "IncludeAssets", "CopyToOutputDirectory"} for y in g for x in y.iter()))
    return "" if ok else "the project file does more than name packages"


def _above(at):
    """This folder and all above it, up to the drive."""
    out = [os.path.realpath(at)]
    while os.path.dirname(out[-1]) != out[-1]:
        out.append(os.path.dirname(out[-1]))
    return out


def _odd(who, at, root):
    try:
        if not _in(at, root):
            return "it works outside the project folder"
        for up in _above(at):
            if os.path.normcase(up) != os.path.normcase(os.path.realpath(os.path.expanduser("~"))):      # what lies there are the person's own settings
                hit = next((x for x in os.listdir(up) if x.lower() in OTHER_SOURCE), None) if _in(up, root) else next((x for x in OTHER_SOURCE if os.path.exists(os.path.join(up, x))), None)
                if hit:
                    return "the file %s changes what an install does" % hit
        return _odd_dotnet(at, root) if who == "dotnet" else next(filter(None, (_odd_npm(x, root) for x in _bases(who, at, root))), "")
    except FileNotFoundError:
        return ""                            # nothing there to install: the program says so itself
    except Odd as e:
        return str(e)
    except (OSError, ValueError, TypeError, AttributeError, KeyError, ElementTree.ParseError, RecursionError):
        return "I can't read the project's files well enough to be sure"


def odd(command, root, seen=()):
    """An install into a project whose files send it somewhere else or start something with it: why a person should look first, or "". Also when it is only a part of the command.
    seen = the project's own scripts a person has already said yes to in this chat: the same content isn't asked about again."""
    for who, at in _installs(command, root):
        why = _odd(who, at, root) if at else "it isn't clear in which folder it works"
        if why:
            return why
    return "the project starts scripts of its own with it. After a yes the same scripts aren't asked about again in this chat" if own(command, root) and sign(command, root) not in seen else ""


def into_project(command, root, seen=()):
    """True = this command only installs named packages from the usual stores into this project's own folder."""
    try:
        return _look(str(command or "").strip(), root) and not odd(command, root, seen)
    except (OSError, ValueError, AttributeError):
        return False


def _look(cmd, root):
    at, active = root, False
    for _ in range(2):                    # "cd app;" and "activate;" may stand in front
        m = re.match(r"(?i)(?:cd|set-location)\s+(\"[^\"]+\"|'[^']+'|[^\s;\"']+)\s*;\s*", cmd)
        if m:
            at = os.path.join(at, m[1].strip("\"'")); cmd = cmd[m.end():]
        m = re.match(r"(?i)(?:[.&]\s+)?([^\s;\"']+[\\/]Scripts[\\/]Activate(?:\.ps1)?)\s*;\s*", cmd)
        if m:
            p = os.path.join(at, m[1]); active = _venv(p if p.lower().endswith(".ps1") else p + ".ps1", root); cmd = cmd[m.end():]
            if not active:
                return False
    if cmd.startswith("& "):
        cmd = cmd[2:].lstrip()
    if not _in(at, root) or not os.path.isdir(at) or re.search(r"[;|&`$(){}%\n\r]", cmd):
        return False
    raw = re.findall(r"\"[^\"]*\"|'[^']*'|\S+", cmd)
    if any(re.search(r"[<>\"']", w) for w in raw if w[0] not in "\"'"):
        return False
    ws = [w.strip("\"'") for w in raw]
    who = re.sub(r"(?i)\.(exe|cmd)$", "", os.path.basename((ws or [""])[0])).lower()
    if who in ("python", "pip", "pip3"):
        if os.path.dirname(ws[0]):
            p = os.path.join(at, ws[0]); active = _venv(p if p.lower().endswith(".exe") else p + ".exe", root)
        ws = ws[3:] if who == "python" and ws[1:3] == ["-m", "pip"] else ws[1:] if who != "python" else []
        return active and ws[:1] == ["install"] and _args(ws[1:], "pip", PIP, at, root)
    if os.path.dirname(ws[0]) if ws else True:
        return False
    if who in ("npm", "pnpm", "yarn"):
        if ws[1:2] not in (["install"], ["i"], ["add"], ["ci"]) or not os.path.isfile(os.path.join(at, "package.json")):
            return False
        return _args(ws[2:], "npm", NPM, at, root, True)
    if who == "dotnet":
        mine = [x.lower() for x in os.listdir(at) if x.lower().endswith((".csproj", ".fsproj", ".vbproj"))]
        ws = [x for x in ws[1:] if x.lower() not in mine]
        if len(mine) != 1:
            return False
        return ws == ["restore"] or ws[:2] == ["add", "package"] and _args(re.sub(r"(?:^| )(?:--version|-v) [\w.*-]+(?= |$)", "", " ".join(ws[2:])).split(), "dotnet", NPM, at, root)
    return False


def _args(ws, kind, name, at, root, none=False):
    named, i = 0, 0
    while i < len(ws):
        w = ws[i]
        if kind == "pip" and w in ("-r", "--requirement") and i + 1 < len(ws):
            i += 1
            if not _wanted(os.path.join(at, ws[i]), root):
                return False
            named += 1
        elif w.startswith("-"):
            if w.lower() not in FLAGS[kind] or w == "-S" and kind == "pip":
                return False
        elif not name.fullmatch(w) or os.path.exists(os.path.join(at, w)) and kind != "dotnet":
            return False                  # a name that is also a folder here would be installed from that folder
        else:
            named += 1
        i += 1
    return bool(named) or none
