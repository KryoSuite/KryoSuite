# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""The source as it lies here: complete, readable, and nothing in it that doesn't belong."""
import ast, json, os, re, subprocess, sys, unittest
import checks
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def files(top, *ends):
    for d, ds, fs in os.walk(os.path.join(ROOT, top)):
        for f in fs:
            if f.endswith(ends): yield os.path.join(d, f)


def text(p):
    with open(p, encoding="utf-8-sig") as f: return f.read()


class Source(unittest.TestCase):
    def test_python_can_be_read(self):
        n = 0
        for p in [*files("src", ".py"), *files("scripts", ".py")]:
            with self.subTest(os.path.relpath(p, ROOT)): ast.parse(text(p)); n += 1
        self.assertGreater(n, 100)

    def test_json_can_be_read(self):
        for p in [*files("src", ".json"), *files("scripts", ".json")]:
            with self.subTest(os.path.relpath(p, ROOT)): json.loads(text(p))

    def test_everything_that_is_offered_is_packed(self):
        f = {"runtime/python/python.exe": b""}      # comes from python.org when the program is put together
        for a, b in (("src/home", "app/home"), ("src/setup", "setup"), ("src/extras", "extras")):
            for p in files(a, ""): f[b + "/" + os.path.relpath(p, os.path.join(ROOT, a)).replace("\\", "/")] = p
        self.assertEqual(checks.package(f), [])

    def test_no_script_is_started_past_windows_rule(self):
        self.assertEqual([p for p in files("src", ".py", ".cs", ".vbs", ".ps1") if re.search(r"ExecutionPolicy\W+(Bypass|Unrestricted)", text(p), re.I)], [])

    def test_nothing_private_and_nothing_big(self):
        self.assertEqual(checks.clean(ROOT), [])

    def test_outside_parts_have_address_and_checksum(self):
        for i, p in json.loads(text(os.path.join(ROOT, "scripts", "parts.json"))).items():
            with self.subTest(i): self.assertRegex(p["url"], "^https://"); self.assertRegex(p["sha256"], "^[0-9a-f]{64}$"); self.assertGreater(p["bytes"], 1000)

    def test_every_add_on_script_has_an_owner(self):
        rows = [l.split("|")[0].strip() for l in text(os.path.join(ROOT, "installer", "extras-owner.txt")).split("\n") if "|" in l and l[0] != "#"]
        have = ["extras/" + os.path.relpath(p, os.path.join(ROOT, "src", "extras")).replace("\\", "/") for p in files("src/extras", "")]
        self.assertEqual(sorted(set(have) - set(rows)), [])

    def test_the_window_program_is_asked_for_in_plain_words(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("KRYO_WINDOW")}
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import build; build.window()", os.path.join(ROOT, "scripts")], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1); self.assertIn("STOPPED: the window program is missing", r.stderr); self.assertNotIn("Traceback", r.stderr)

    def test_programs_say_what_they_are(self):
        self.assertIn('AssemblyProduct("KryoSuite")', text(os.path.join(ROOT, "installer/Setup.cs"))); rc = text(os.path.join(ROOT, "src/window/kryosuite.rc"))
        for n in ("CompanyName", "FileDescription", "FileVersion", "LegalCopyright", "OriginalFilename", "ProductName", "ProductVersion"): self.assertRegex(rc, 'VALUE "%s", "[^"]+"' % n)

    def test_first_setup_answers_the_window(self):
        """KryoSuite.exe asks its server for a check value. Without an answer from the first setup it said "A part of KryoSuite isn't responding"."""
        own, wiz, cs = (text(os.path.join(ROOT, "src", *p)) for p in (("setup", "own_window.py"), ("setup", "wizard.py"), ("window", "server.cpp")))
        self.assertIn("/api/hello?n=", cs); self.assertIn('"key": HELLO', own); self.assertIn("own_window.hello(", wiz)

    def test_links_in_the_papers_lead_somewhere(self):
        for p in [*(os.path.join(ROOT, f) for f in os.listdir(ROOT) if f.endswith(".md")), *files("docs", ".md")]:
            for a in re.findall(r"\]\((?!https?:|#|mailto:)([^)#]+)", text(p)):
                with self.subTest(os.path.basename(p) + " > " + a): self.assertTrue(os.path.exists(os.path.join(os.path.dirname(p), a)))
