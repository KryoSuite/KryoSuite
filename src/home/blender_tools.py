# SPDX-License-Identifier: GPL-3.0-or-later
# blender_tools.py - Blender for chats, for every PC. Tools: blender_scene, blender_python (KryoSuite asks the person before each run), blender_render.
#   blender_tools.py <python.exe of the modelling tools>      the tool server (stdio), with KryoSuite's own Python
#   <that python.exe> -I -B blender_tools.py --work <scene>   one step in KryoSuite's own scene: the job comes in on stdin, the answer is the last line
# It works in a scene of its own (one for each job) that is kept from step to step. The scene a person has open in Blender (Blender Lab's MCP add-on,
# 127.0.0.1:9876) is only touched when that was asked for (open=true), and a copy of it is saved first. The own scene is made with Blender's own library bpy (GPL-3.0, from the Blender Foundation). Blender's internet switch stays off, scripts inside .blend files don't start.
import json, os, re, subprocess, sys, time

MARK = "\x02KRYO"
LOOK = ("import bpy\nsc = bpy.context.scene\nresult = {'scene': sc.name, 'frame': sc.frame_current, 'engine': sc.render.engine, 'objects': [{'name': o.name, 'type': o.type, "
        "'loc': [round(v, 3) for v in o.location], 'dims': [round(v, 3) for v in o.dimensions]} for o in sc.objects][:200]}")
SHOW = """import bpy
sc = bpy.context.scene
r = sc.render
kept = (r.resolution_percentage, r.filepath, r.image_settings.file_format)
r.resolution_percentage, r.filepath, r.image_settings.file_format = %d, %r, 'PNG'
try:
    if r.engine == 'CYCLES':
        sc.cycles.samples = %d
    if not sc.camera:
        raise RuntimeError('The scene has no camera yet. Add one first.')
    bpy.ops.render.render(write_still=True)
finally:
    r.resolution_percentage, r.filepath, r.image_settings.file_format = kept
result = {'saved': %r}"""


COPY = """import bpy
bpy.ops.wm.save_as_mainfile(filepath=%r, copy=True)
result = {'names': [o.name for o in bpy.data.objects]}"""
NAMES = "import bpy\nresult = {'names': [o.name for o in bpy.data.objects]}"
AWAY = re.compile(r"\bwm\s*\.\s*(read_factory_settings|read_homefile|read_history|open_mainfile|revert_mainfile|recover_\w+|quit_blender)\b")          # throws the open scene away
KEPT = 10          # copies of open scenes that stay


def work(scene):
    """Runs under the modelling tools' Python (3.11)."""
    import contextlib, traceback
    job = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    import bpy

    def careful():
        p = bpy.context.preferences
        p.filepaths.use_scripts_auto_execute = False
        p.system.use_online_access = False
        p.filepaths.save_version = 0
    bpy.ops.wm.read_factory_settings()
    careful()
    if os.path.isfile(scene):
        bpy.ops.wm.open_mainfile(filepath=scene, use_scripts=False)
    else:
        bpy.context.scene.render.engine = "CYCLES"          # works on every PC, with or without a card
        bpy.context.scene.cycles.samples = 32
    out, g = {"status": "ok"}, {"__name__": "__kryo__", "bpy": bpy}
    try:
        with contextlib.redirect_stdout(sys.stderr):
            exec(compile(job["code"], "<step>", "exec"), g)
        out["result"] = g.get("result")
        if job.get("keep"):
            new = scene + ".new.blend"
            careful()
            bpy.ops.wm.save_as_mainfile(filepath=new, copy=True)
            os.replace(new, scene)
    except BaseException as e:
        out = {"status": "error", "message": "".join(traceback.format_exception_only(type(e), e)).strip(), "where": traceback.format_exc()[-1500:]}
    sys.stdout.write("\n" + MARK + json.dumps(out, ensure_ascii=False, default=str) + "\n")
    sys.stdout.flush()
    os._exit(0)


def server(py):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import socket
    import kryo_tools as k
    import places
    folder = places.at("images", "blender")

    def scene_of(a):
        """each job its own scene; without a name the common one, as before"""
        n = re.sub(r"[^\w \-]+", " ", str(a.get("scene") or "")).strip()[:60].strip()
        return os.path.join(folder, (n or "KryoSuite scene") + ".blend")

    def port():
        return int((places.get("ports") or {}).get("blender") or 9876)

    def opened():
        """The person's own Blender, and nothing else that happens to use this port."""
        try:
            return any(p.name().lower() == "blender.exe" for p in places.listeners(port()))
        except Exception:
            return False

    def live(code, wait):
        with socket.create_connection(("127.0.0.1", port()), timeout=5) as s:
            s.settimeout(wait)
            s.sendall((json.dumps({"type": "execute", "code": code, "strict_json": False}) + "\0").encode())
            b = b""
            while b"\0" not in b:
                c = s.recv(65536)
                if not c:
                    break
                b += c
        return json.loads(b.split(b"\0")[0] or b"{}")

    def own(code, wait, keep, scene):
        if not os.path.isfile(py):
            raise RuntimeError("Blender's files are gone. Add them again in Add features.")
        os.makedirs(folder, exist_ok=True)
        env = {x: v for x, v in os.environ.items() if not x.upper().startswith(("BLENDER_", "PYTHON"))}
        env.update({"BLENDER_USER_RESOURCES": os.path.join(places.get("data"), "features", "blender"), "PATH": os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")})   # Microsoft's C++ files lie next to KryoSuite's Python
        p = subprocess.Popen([py, "-I", "-B", "-X", "utf8", os.path.abspath(__file__), "--work", scene], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=folder, creationflags=k.NOWIN)
        try:
            o, e = p.communicate(json.dumps({"code": code, "keep": keep}).encode(), timeout=wait)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            raise RuntimeError("This step took longer than %d seconds and was stopped. The scene is as it was before." % wait)
        for line in reversed(o.decode("utf-8", "replace").split("\n")):
            if line.startswith(MARK):
                return json.loads(line[len(MARK):])
        raise RuntimeError("Blender ended early: " + e.decode("utf-8", "replace")[-800:])

    def names(r):
        x = r.get("result")
        return x["names"] if isinstance(x, dict) and "names" in x else None

    def run(code, wait, keep, a):
        there = opened()
        if not a.get("open"):
            scene = scene_of(a); r = own(code, wait, keep, scene)
            return {"in": "KryoSuite's own scene, kept in " + scene, **({"also": "The person has Blender open. That scene was not touched. Use open=true only when they ask for something in it."} if there else {}), **r}
        if not there:
            return {"status": "error", "message": "No Blender with its AI add-on is open on this PC, so nothing was changed. Without open=true KryoSuite's own scene is used."}
        where = {"in": "the person's open Blender"}
        if not keep:
            return {**where, **live(code, wait)}
        m = AWAY.search(code)
        if m:
            return {**where, "status": "error", "message": "%s would throw away the scene the person has open, so it wasn't run. Work on in it, or leave open=true out: in KryoSuite's own scene it is fine." % m[1]}
        os.makedirs(folder, exist_ok=True)
        copy = os.path.join(folder, "Your scene before %s.blend" % time.strftime("%Y-%m-%d %H.%M.%S")); n = 1
        while os.path.exists(copy):          # an older copy must never pass for this one
            n += 1; copy = re.sub(r"(?: -\d+)?\.blend$", " -%d.blend" % n, copy)
        r = live(COPY % copy, 300)
        if r.get("status") != "ok" or not os.path.isfile(copy):
            return {**where, "status": "error", "message": "The scene couldn't be copied first, so nothing was changed. " + str(r.get("message") or "")[:300]}
        old = sorted(f for f in os.listdir(folder) if re.fullmatch(r"Your scene before [\d. -]+\.blend", f))
        for f in old[:-KEPT]:
            try:
                os.remove(os.path.join(folder, f))          # our own older copies
            except OSError:
                pass
        had, r = names(r), live(code, wait)
        try:
            now = names(live(NAMES, 60))
        except (OSError, ValueError):
            now = None
        lost = [x for x in had or [] if now is not None and x not in now]
        return {**where, "copy_from_before": copy, **({"gone": "%d of %d things the person had in the scene are gone. If they didn't ask for that, say so and name the copy." % (len(lost), len(had))} if lost else {}), **r}

    def look(a):
        return [k.text(run(LOOK, 300, False, a))]

    def python(a):
        return [k.text(run(str(a.get("code") or ""), max(10, min(int(a.get("timeout") or 600), 3600)), True, a))]

    def render(a):
        path = k.new_file(folder, "render.png")
        r = run(SHOW % (max(5, min(int(a.get("percent") or 50), 100)), path, max(1, min(int(a.get("samples") or 32), 4096)), path), 3600, False, a)
        if r.get("status") != "ok" or not os.path.isfile(path):
            return [k.text(r)]
        return [k.text("Render saved: " + path), k.preview(path)]
    num = {"type": "integer"}
    which = {"scene": {"type": "string", "description": "short name of this job; the same name = the same scene"}, "open": {"type": "boolean", "description": "only when the person asks for the scene they have open in Blender"}}
    tools = [("blender_scene", None, "Describe the Blender scene of this job (objects, positions, sizes).", {"type": "object", "properties": which}, look),
             ("blender_python", None, "Run Python (bpy, bmesh) in the Blender scene; changes are kept for the next step. Set result = {...} to return data. The person approves each run.",
              {"type": "object", "properties": {"code": {"type": "string"}, "timeout": num, **which}, "required": ["code"]}, python),
             ("blender_render", None, "Render the view of the scene's camera to a PNG and show it (percent = size in %, samples).", {"type": "object", "properties": {"percent": num, "samples": num, **which}}, render)]
    k.offered = lambda: {t[0]: t for t in tools}
    k.main()


def try_it(folder, out):
    """Add features' small test: one step that is kept, then a tiny picture of it, on the processor."""
    os.makedirs(folder, exist_ok=True)
    scene, png = os.path.join(folder, "try.blend"), os.path.join(folder, "try.png")
    if os.path.exists(scene):
        os.remove(scene)            # our own, from an earlier try
    for code, keep in (("bpy.data.objects['Cube'].scale = (1, 2, 1)", True), (SHOW % (5, png, 1, png), False)):
        p = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", os.path.abspath(__file__), "--work", scene], input=json.dumps({"code": code, "keep": keep}).encode(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=0x08000000)
        if MARK + '{"status": "ok"' not in p.stdout.decode("utf-8", "replace"):
            sys.exit(p.stdout.decode("utf-8", "replace")[-900:])
    if os.path.getsize(png) > 500:
        with open(out, "w") as f:
            f.write("a scene was changed, kept and rendered")


if __name__ == "__main__":
    if sys.argv[1] == "--try":
        try_it(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "--work":
        work(sys.argv[2])
    else:
        server(sys.argv[1])
