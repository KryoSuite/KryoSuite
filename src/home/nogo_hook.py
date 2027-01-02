# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Claude Code asks here before every step of a chat (home_server.claude_rules): exit 0 = go on, or a card first when it leads to KryoSuite's own chats and keys; 2 = this leads into a blocked folder. Anything unclear is a no."""
import json, os, re, sys


def _start(tool, a, r):
    """Where a search begins. Glob goes no higher than the fixed start of its pattern: src/**/*.py -> src."""
    import nogo
    top = nogo.real(a.get("path") or ".", r)
    if tool == "Glob":
        fixed = re.match(r"[^*?\[{]*", str(a.get("pattern") or "")).group()
        fixed = fixed[:max(fixed.rfind("/"), fixed.rfind("\\")) + 1]
        top = nogo.real(fixed, top) if fixed else top
    return top


def why(me, q):
    import nogo
    a, no = q.get("tool_input") or {}, me["folders"]
    roots = list(dict.fromkeys(r for r in (q.get("cwd"), me.get("root")) if r))
    b = nogo.blocked(a, no, roots)
    if b:
        return "This path is blocked in Settings (%s)." % b
    do = ""
    if q.get("tool_name") in ("Grep", "Glob", "LS"):       # they look into every folder below
        tops = [_start(q["tool_name"], a, r) for r in roots]
        b, top = next(((b, top) for top in tops for b in no if nogo.hit(b, [top])), (None, None))
        do = nogo.instead(top, no) if b else ""
    elif a.get("command"):
        s = nogo.in_scripts(a["command"], no, roots)
        if s and s[0]:
            return "This script goes into a blocked folder (%s)." % s[1]
        if s:
            return nogo.script_says(s[1], roots[0], no)
        b = nogo.over(a, no, roots)
        do = nogo.instead(roots[0], no) if b else ""
    return "A blocked folder lies in there (%s). %s" % (b, do) if b else ""


def card(me, q):
    """'' or why the person is asked first. free = what this very chat laid aside itself."""
    import nogo
    a = q.get("tool_input") or {}
    if me.get("own") and (nogo.far_in(a, [me.get("root")]) or q.get("tool_name") == "Glob" and nogo.far(a.get("pattern") or "", [me.get("root")])):
        return nogo.FAR
    if not me.get("own") or q.get("tool_name") == "Read" and nogo.hit(str(a.get("file_path") or ""), me.get("free") or [], q.get("cwd")):
        return ""
    return "KryoSuite's own chats and keys lie there, so it needs a yes." if why(dict(me, folders=me["own"]), q) else ""


if __name__ == "__main__":
    ask = ""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        me, q = json.loads(sys.argv[1]), json.loads(sys.stdin.buffer.read().decode("utf-8"))
        no = ""
        if me.get("now") and str(q.get("tool_name")).lower().endswith(("webfetch", "websearch", "web_search")):          # made private in the middle
            with open(me["now"], encoding="utf-8") as f:
                no = "Not done: this chat is private, so nothing is looked up online. Carry on with what you know." if json.load(f).get("offline") else ""
        if me.get("only"):          # Full control: nothing else is looked at
            sys.stderr.buffer.write(no.encode("utf-8")); sys.stderr.flush(); os._exit(2 if no else 0)
        no = no or why(me, q)
        if not no and q.get("permission_mode") == "plan" and q.get("tool_name") not in ("Read", "Glob", "Grep", "LS", "WebFetch", "WebSearch", "TodoWrite", "AskUserQuestion", "ExitPlanMode", "Task", "Agent", "mcp__studio__web_search", "mcp__studio__view_image", "mcp__studio__list_voices", "mcp__studio__ai_status"):
            import reads          # Plan. Claude Code's own plan file is the one thing written; of the commands only those that read
            t = q.get("tool_input") or {}
            if not (q.get("tool_name") in ("Bash", "PowerShell") and reads.command(str(t.get("command") or ""))) and not re.search(r"(?i)[\\/]plans[\\/][^\\/]+\.md$", str(t.get("file_path") or "")):
                no = "Not done: this chat works by the method Plan and the user hasn't said yes to a plan yet. Reading is free. Show the plan and end there."
        if not no:
            try:          # a longer file isn't replaced by half of it without a second look
                import whole; no = whole.claude(q)
            except Exception:
                pass
        ask = "" if no else card(me, q)
    except Exception as e:
        no = "This step couldn't be checked (%s)." % type(e).__name__
    if no:
        sys.stderr.buffer.write(no.encode("utf-8"))
    elif ask:
        sys.stdout.write(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": ask}}))
    sys.stdout.flush(); sys.stderr.flush(); os._exit(2 if no else 0)
