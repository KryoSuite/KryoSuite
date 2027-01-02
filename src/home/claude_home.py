# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# claude_home.py - Claude Code on every PC but the first one: the person's OWN copy, only found, never fetched, changed or signed in.
# In KryoSuite it answers with the model on this PC: settings and sessions of its own in KryoSuite's data, no account, no way to the internet
# (home_server.claude_env). The folders blocked in Settings are kept shut by home_server.claude_rules and not_here, except with Full control.
import json, os, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import places


def find():
    """The person's own claude.exe in the places its maker's installers use, or None."""
    e = os.environ.get
    there = [os.path.join(e("USERPROFILE") or "", ".local", "bin", "claude.exe"), os.path.join(e("LOCALAPPDATA") or "", "Microsoft", "WinGet", "Links", "claude.exe"),
             os.path.join(e("APPDATA") or "", "npm", "node_modules", "@anthropic-ai", "claude-code", "bin", "claude.exe"), shutil.which("claude.exe") or ""]
    return next((p for p in there if os.path.isabs(p) and os.path.isfile(p)), None)


def tools(servers):
    """The tools file: KryoSuite's own tools, under the name the rules know ("studio")."""
    s = servers().get("kryosuite") or {}
    d = {"mcpServers": {"studio": {"type": "stdio", "command": s["command"], "args": list(s.get("args") or []), "env": dict(s.get("env") or {})}} if s else {}}
    p = os.path.join(places.get("data"), "claude-config", "kryosuite-tools.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    try:
        with open(p, encoding="utf-8") as f:
            if json.load(f) == d:
                return p
    except (OSError, ValueError):
        pass
    with open(p + ".new", "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
    os.replace(p + ".new", p)
    return p


def fit(cmd, first_tools, servers):
    """The command line of the first install, made right for this PC. Settings lying in a strange folder don't count: they could start programs."""
    if places.mine:
        return cmd
    cmd = [tools(servers) if x == first_tools else x for x in cmd]
    return [places.tool("claude") or cmd[0]] + cmd[1:] + ["--setting-sources", "user"]


if __name__ == "__main__":          # Add features' small test: claude_home.py --try <file>. Asks it for its version only
    import subprocess
    exe = find()
    if not exe:
        sys.exit("Claude Code isn't on this PC yet. Install it from its maker first (claude.com/claude-code), then add it here.")
    r = subprocess.run([exe, "--version"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60, creationflags=0x08000000,
                       env=dict(os.environ, CLAUDE_CONFIG_DIR=os.path.join(os.path.dirname(os.path.abspath(sys.argv[2])), "config"), CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_AUTOUPDATER="1", HTTPS_PROXY="http://127.0.0.1:9", HTTP_PROXY="http://127.0.0.1:9"))
    v = r.stdout.decode("utf-8", "replace").strip()
    if r.returncode or not v[:1].isdigit():
        sys.exit("Claude Code is on this PC, but it didn't start.")
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write("found: Claude Code " + v)
