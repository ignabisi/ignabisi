import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import sync_progress as sync  # noqa: E402

DONE = "2026-01-02"


def plan(*completed):
    """Two domains, 75% and 25%, with two items each."""
    marks = [DONE if done else None for done in completed]
    return {
        "schema_version": 1,
        "certification": {"name": "Some Exam – Associate", "exam_code": "MLA-C02"},
        "last_updated": DONE if any(completed) else None,
        "domains": [
            {
                "short_name": f"Area {i}",
                "weight": weight,
                "tasks": [{"skills": [{"completed": marks[i]}]}],
                "labs": [{"completed": marks[i + 1]}],
            }
            for weight, i in ((75, 0), (25, 2))
        ],
    }


class SyncTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.source = Path(temporary.name) / "progress.json"
        self.readme = Path(temporary.name) / "README.md"
        self.readme.write_bytes(f"Antes ñ\n{sync.START}\nold\n{sync.END}\nAfter  \n".encode())

    def run_cli(self, *args, source=None):
        self.err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(self.err):
            return sync.main(["--source", source or str(self.source), "--readme", str(self.readme), *args])

    def sync(self, data, *args):
        self.source.write_text(json.dumps(data), encoding="utf-8")
        return self.run_cli(*args)

    def test_calculation(self):
        for marks, expected in (
            ((0, 0, 0, 0), Fraction(0)),
            ((1, 0, 0, 0), Fraction(375, 1000)),
            ((1, 1, 0, 1), Fraction(875, 1000)),
            ((1, 1, 1, 1), Fraction(1)),
        ):
            with self.subTest(marks):
                self.assertEqual(sync.summarize(json.dumps(plan(*marks)).encode()).total, expected)

    def test_only_the_block_changes_and_repeats_are_stable(self):
        self.assertEqual(self.sync(plan(1, 0, 0, 0)), 0)
        first = self.readme.read_bytes()
        text = first.decode()
        self.assertTrue(text.startswith(f"Antes ñ\n{sync.START}\n"))
        self.assertTrue(text.endswith(f"\n{sync.END}\nAfter  \n"))
        self.assertIn("**Some Exam – Associate (MLA-C02)**", text)
        self.assertIn("**Study progress · 37.5%**  \nUpdated 2 January 2026\n", text)
        self.assertIn("| Area 0 | 75% | 50% |\n| Area 2 | 25% | 0% |\n", text)
        self.assertEqual(self.sync(plan(1, 0, 0, 0)), 0)
        self.assertEqual(self.readme.read_bytes(), first)

    def test_not_started(self):
        self.sync(plan(0, 0, 0, 0))
        self.assertIn("**Study progress · 0%**  \nNot started yet\n", self.readme.read_bytes().decode())

    def test_dry_run(self):
        before = self.readme.read_bytes()
        self.assertEqual(self.sync(plan(1, 0, 0, 0), "--dry-run"), 0)
        self.assertEqual(self.readme.read_bytes(), before)

    def test_invalid_data_keeps_readme(self):
        before = self.readme.read_bytes()
        cases = [[], None, {}]
        for path, value in (
            (("schema_version",), 2),
            (("last_updated",), "yesterday"),
            (("certification", "exam_code"), "[x](https://x.org)"),
            (("certification", "name"), "a\n# b"),
            (("domains", 0, "short_name"), "a | b"),
            (("domains", 0, "short_name"), "<b>a</b>"),
            (("domains",), []),
            (("domains", 0, "weight"), 70),
            (("domains", 0, "weight"), "75"),
            (("domains", 0, "tasks", 0, "skills", 0, "completed"), True),
        ):
            data = copy.deepcopy(plan(0, 0, 0, 0))
            target = data
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            cases.append(data)
        for data in cases:
            with self.subTest(data):
                self.assertEqual(self.sync(data), 1)
                self.assertEqual(self.readme.read_bytes(), before)

    def test_corrupt_or_missing_source_keeps_readme(self):
        before = self.readme.read_bytes()
        self.assertEqual(self.run_cli(), 1)
        for raw in (b'{"schema_version": 1,', b"", b"\xff", b"<html>", b" " * (sync.MAX_BYTES + 1)):
            self.source.write_bytes(raw)
            self.assertEqual(self.run_cli(), 1)
        self.assertEqual(self.readme.read_bytes(), before)

    def test_network_failures_keep_readme(self):
        before = self.readme.read_bytes()
        failures = (
            urllib.error.HTTPError("https://x.org", 404, "Not Found", None, None),
            urllib.error.URLError("no network"),
            TimeoutError("timed out"),
        )
        for failure in failures:
            with self.subTest(failure), mock.patch("urllib.request.urlopen", side_effect=failure):
                self.assertEqual(self.run_cli(source="https://x.org/progress.json"), 1)
                self.assertIn("was not changed", self.err.getvalue())
        self.assertEqual(self.readme.read_bytes(), before)

    def test_missing_markers(self):
        self.readme.write_bytes(b"No markers\n")
        self.assertEqual(self.sync(plan(0, 0, 0, 0)), 1)
        self.assertEqual(self.readme.read_bytes(), b"No markers\n")

    def test_profile_readme_has_markers(self):
        sync.replace_block(sync.README.read_text(encoding="utf-8"), "x")


if __name__ == "__main__":
    unittest.main()
