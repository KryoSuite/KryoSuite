# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""The checks themselves: a check that finds nothing must prove that it can find something."""
import os, tempfile, unittest
import checks

LOG = "# Changelog\n\n## [Unreleased]\n\n## [1.2.3] - 2026-01-02\n\n### Added\n\n- A button.\n\n### Fixed\n\n- A fault.\n\n## [1.2.2] - 2026-01-01\n\n- old\n"


class Checks(unittest.TestCase):
    def look(self, name, data):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, name), "wb") as f: f.write(data)
            return checks.clean(d)

    def test_clean_finds_each_kind(self):
        b = "\\"
        for what, t in (("folder of one PC", "x = 'D:" + b + "AI" + b + "x'"), ("user folder", "C:" + b + "Users" + b + "somebody" + b + "x"), ("mail", "write to some.body" + "@" + "example-mail.com"), ("key", "gh" + "p_" + "a1B2" * 8)):
            with self.subTest(what):
                got = self.look("a.py", t.encode()); self.assertEqual(len(got), 1, got); self.assertIn(what, got[0]); self.assertNotIn(t, got[0])

    def test_clean_refuses_programs_and_settings(self):
        for n in ("a.exe", "model.gguf", "owner.json"): self.assertEqual(len(self.look(n, b"x")), 1)

    def test_clean_lets_ordinary_text_through(self):
        self.assertEqual(self.look("a.md", b"C:\\Users\\name\\x, 127.0.0.1, @playwright/test"), [])

    def test_section(self):
        self.assertIn("A button.", checks.section(LOG, "1.2.3")); self.assertNotIn("old", checks.section(LOG, "1.2.3")); self.assertIsNone(checks.section(LOG, "9.9.9"))

    def test_notes_always_have_the_same_parts(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "CHANGELOG.md"), "w") as f: f.write(LOG)
            t = checks.notes(d, "1.2.3", "ab" * 32, "x.exe")
        at = [t.index("## " + h) for h in ("Highlights", "Fixed", "Known issues", "Install", "Checksums")]; self.assertEqual(at, sorted(at)); self.assertIn("ab" * 32 + "  x.exe", t); self.assertIn("not signed", t)

    def test_offer_of_something_missing_is_found(self):
        f = {"setup/features_offers.json": b'{"parts": {"a": {"ship": "extras/gone"}}, "features": [{"id": "f", "ways": [{"parts": ["b"]}]}]}', "app/home/json.py": b""}
        got = " ".join(checks.package(f)); self.assertIn("extras/gone", got); self.assertIn("part b", got); self.assertIn("json.py has the name", got)
