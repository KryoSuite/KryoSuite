# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# first_report.py - the first-run report: plain text in the data folder. No names, no folders, no chats. Nothing is ever sent anywhere.
import os as _o, sys as _s; _s.path += [x for x in (_o.path.join(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))), *p) for p in (("app", "home"), ("home",))) if _o.path.isfile(_o.path.join(x, "sizes.py")) and x not in _s.path]      # LAST: the setup's own files win
import sizes  # one way of counting GB
import json, os, re, time
import conf


class Report:
    def __init__(self, data):
        self.txt, self.raw = os.path.join(data, "first-run-report.txt"), os.path.join(data, "first-run-report.json")
        self.d, self.held = {"begun": time.strftime("%Y-%m-%d %H:%M"), "pc": [], "rows": []}, False
        self.earlier(None)

    def earlier(self, wait):
        """What was written before comes first. While another program holds the file, nothing is written over it."""
        try:
            d = json.loads(conf.read(self.raw, wait))
            self.d = {"begun": d["begun"], "pc": self.d["pc"] or d["pc"], "rows": d["rows"] + self.d["rows"]}
            self.held = False
        except conf.Busy:
            self.held = True
        except (OSError, ValueError, KeyError, TypeError):
            self.held = False

    def clean(self, s):
        """No folder and no user name gets into the report."""
        s = str(s)
        for k in ("USERPROFILE", "USERNAME", "COMPUTERNAME", "USERDOMAIN"):
            v = os.environ.get(k)
            if v and len(v) > 2:
                s = re.sub(re.escape(v), "(hidden)", s, flags=re.I)
        return re.sub(r"(?i)\b[a-z]:[\\/][^\"|<>\r\n]*|\\\\[^\"|<>\r\n]+", "(folder)", s)      # an apostrophe can be part of a name: rather a word too many is taken out

    def pc(self, p, disk, root):
        import rules
        self.d["pc"] = ["Windows: %s" % p["windows"], "Processor: %s, %d cores, %d threads, %s" % (p["cpu"], p["cpu_cores"], p["cpu_threads"], ", ".join(p["cpu_has"]) or "features not known"), "Memory: %d MB, free now %d MB, kept free for Windows %d MB" % (p["ram_mb"], p["ram_free_mb"], rules.windows_mb(p["ram_mb"]))] + \
            ["Graphics card: %s, %d MB, free now %d MB%s" % (c["name"], c["mb"], c["free_mb"], ", has the screen" if c["display"] else "") for c in p["cards"]] + ([] if p["cards"] else ["Graphics card: no NVIDIA card" + (" (%s)" % ", ".join(p["other_cards"]) if p["other_cards"] else "")]) + \
            ["Card driver: %s" % (p["driver"] or "none"), "Microsoft Visual C++ files: %s" % ("there" if p["vc"] else "MISSING"), "Disk speed where KryoSuite is: %s" % (sizes.pace(disk * 1e6) + ", measured" if disk else "not measured")] + \
            ["Drive %s %s free of %s%s" % (d["path"][:2], sizes.said(d["free_gb"] * sizes.GB), sizes.said(d["total_gb"] * sizes.GB), ", USB" if d["usb"] else "") for d in p["drives"]] + ["KryoSuite's own folder: %d characters long, %s" % (len(root), "with spaces or special letters" if re.search(r"[^\x21-\x7e]", root) else "plain letters only")]
        self.save()

    def add(self, what, ok, seconds=None, note="", tail=""):
        self.d["rows"].append({"at": time.strftime("%Y-%m-%d %H:%M:%S"), "what": self.clean(what), "ok": ok, "s": seconds, "note": self.clean(note or ""), "tail": self.clean(tail or "")[-1200:]})
        self.save()

    def text(self):
        try:
            with open(os.path.join(conf.ROOT, "setup", "files.txt"), encoding="utf-8") as f:
                version = f.readline().replace("# version", "").strip()[:20]
        except OSError:
            version = "not known"
        out = ["KryoSuite first-run report", "KryoSuite version " + version, "Begun %s. This file stays on this PC. It has no names, no folders and no chats." % self.d["begun"], "", "THIS PC"] + ["  " + self.clean(x) for x in self.d["pc"]] + ["", "STEPS"]
        for r in self.d["rows"]:
            out.append("  %s  %-6s %s%s" % (r["at"], {True: "passed", False: "FAILED", None: "-"}[r["ok"]], r["what"], " (%.1f s)" % r["s"] if r["s"] is not None else ""))
            if r["note"]:
                out.append("            " + r["note"])
            out += ["            | " + x for x in r["tail"].splitlines()[-8:]]
        return "\n".join(out) + "\n"

    def save(self):
        if self.held:
            self.earlier(0)
        if self.held:
            return
        try:
            conf.write(self.raw, json.dumps(self.d, ensure_ascii=False))
            conf.write(self.txt, self.text().replace("\n", "\r\n"))
        except OSError:
            pass                      # a full drive must not stop the setup
