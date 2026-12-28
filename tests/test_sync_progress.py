import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import xml.etree.ElementTree as ET
from fractions import Fraction
from http.client import IncompleteRead
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]

import check_repo  # noqa: E402
import contract  # noqa: E402
import study_plan  # noqa: E402
import sync_progress as sync  # noqa: E402

DONE = "2026-01-02"
START, END = "<!-- progress:study:start -->", "<!-- progress:study:end -->"


def plan(*completed):
    """The contract's document with two items in the first domain and three in the second."""
    data = copy.deepcopy(contract.CONTRACT["base"])
    entries = [entry for domain in data["domains"] for entry in study_plan.items(domain)]
    for entry, done in zip(entries, completed, strict=True):
        entry["completed"] = DONE if done else None
    data["last_updated"] = DONE if any(completed) else None
    return data


class SyncTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.source = Path(temporary.name) / "progress.json"
        self.readme = Path(temporary.name) / "README.md"
        self.bar = self.readme.parent / sync.BAR
        self.bar.parent.mkdir()
        self.bar.write_bytes(b"old bar")
        self.readme.write_bytes(f"Antes ñ\n{START}\nold\n{END}\nAfter  \n".encode())

    def run_cli(self, *args, source=None):
        self.err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(self.err):
            return sync.main(["--source", source or str(self.source), "--readme", str(self.readme), *args])

    def sync(self, data, *args):
        self.source.write_text(json.dumps(data), encoding="utf-8")
        return self.run_cli(*args)

    def test_calculation(self):
        for marks, expected in (
            ((0, 0, 0, 0, 0), Fraction(0)),
            ((1, 0, 0, 0, 0), Fraction(375, 1000)),
            ((1, 1, 0, 1, 0), Fraction(75, 100) + Fraction(25, 300)),
            ((1, 1, 1, 1, 1), Fraction(1)),
        ):
            with self.subTest(marks):
                self.assertEqual(sync.summarize(json.dumps(plan(*marks)).encode()).total, expected)

    def test_only_the_block_changes_and_repeats_are_stable(self):
        self.assertEqual(self.sync(plan(1, 0, 0, 0, 0)), 0)
        first = self.readme.read_bytes()
        text = first.decode()
        self.assertTrue(text.startswith(f"Antes ñ\n{START}\n"))
        self.assertTrue(text.endswith(f"\n{END}\nAfter  \n"))
        self.assertIn("**Test Exam – Associate (TEST-01)**", text)
        self.assertIn("**Study progress · 37.5%**  \nUpdated 2 January 2026\n\n![Study progress: 37.5%](assets/progress.svg)\n", text)
        self.assertIn("| First domain | 75% | 50% |\n| Second domain | 25% | 0% |\n", text)
        self.assertEqual(self.sync(plan(1, 0, 0, 0, 0)), 0)
        self.assertEqual(self.readme.read_bytes(), first)

    def test_not_started(self):
        self.sync(plan(0, 0, 0, 0, 0))
        self.assertIn("**Study progress · 0%**  \nNot started yet\n", self.readme.read_bytes().decode())

    def test_dry_run(self):
        before = self.readme.read_bytes()
        self.assertEqual(self.sync(plan(1, 0, 0, 0, 0), "--dry-run"), 0)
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
            data = copy.deepcopy(plan(0, 0, 0, 0, 0))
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
        for raw in (b'{"schema_version": 1,', b"", b"\xff", b"<html>", b" " * (study_plan.MAX_BYTES + 1)):
            self.source.write_bytes(raw)
            self.assertEqual(self.run_cli(), 1)
        self.assertEqual(self.readme.read_bytes(), before)

    def test_network_failures_keep_readme(self):
        before = self.readme.read_bytes()
        failures = (
            urllib.error.HTTPError("https://x.org", 404, "Not Found", None, None),
            urllib.error.URLError("no network"),
            TimeoutError("timed out"),
            IncompleteRead(b"{"),
        )
        for failure in failures:
            with self.subTest(failure), mock.patch("urllib.request.urlopen", side_effect=failure):
                self.assertEqual(self.run_cli(source="https://x.org/progress.json"), 1)
                self.assertIn("was not changed", self.err.getvalue())
        self.assertEqual(self.readme.read_bytes(), before)

    def test_missing_markers(self):
        self.readme.write_bytes(b"No markers\n")
        self.assertEqual(self.sync(plan(0, 0, 0, 0, 0)), 1)
        self.assertEqual(self.readme.read_bytes(), b"No markers\n")

    def test_profile_readme_has_markers(self):
        study_plan.replace_block(sync.README.read_text(encoding="utf-8"), "study", "x", "README.md")

    def test_rejects_everything_the_study_plan_rejects(self):
        before = self.readme.read_bytes()
        for name, text, expected in contract.cases():
            with self.subTest(name):
                self.source.write_bytes(text.encode())
                self.assertEqual(self.run_cli(), 0 if expected else 1)
                if expected:
                    self.assertIn(f"**Study progress · {expected['total']}**", self.readme.read_text("utf-8"))
                    self.readme.write_bytes(before)
                self.assertEqual(self.readme.read_bytes(), before)

    def test_interrupted_write_keeps_readme(self):
        before = self.readme.read_bytes()
        for target in ("os.fsync", "os.replace"):
            with self.subTest(target), mock.patch(target, side_effect=OSError(28, "No space left")):
                self.assertEqual(self.sync(plan(1, 0, 0, 0, 0)), 1)
            self.assertIn("was not changed", self.err.getvalue())
            self.assertEqual(self.readme.read_bytes(), before)

    def test_concurrent_edit_is_not_overwritten(self):
        real = study_plan.write_files

        def edit_first(changes):
            self.readme.write_bytes(self.readme.read_bytes() + b"My edit\n")
            real(changes)

        with mock.patch.object(sync, "write_files", edit_first):
            self.assertEqual(self.sync(plan(1, 0, 0, 0, 0)), 1)
        self.assertIn("changed by another program", self.err.getvalue())
        text = self.readme.read_bytes()
        self.assertTrue(text.endswith(b"My edit\n") and b"old" in text)

    def bar_width(self):
        root = ET.fromstring(self.bar.read_text("utf-8"))
        widths = [float(e.get("width")) for e in root if e.get("fill") != "none" and e.tag.endswith("rect")]
        self.assertLessEqual(len(widths), 1)
        return widths[0] if widths else 0

    def test_bar_matches_the_readme(self):
        for marks, label, width in (
            ((0, 0, 0, 0, 0), "0%", 0),
            ((1, 0, 0, 0, 0), "37.5%", 333),
            ((1, 1, 1, 1, 1), "100%", sync.BAR_WIDTH),
            ((0, 0, 0, 0, 1), "8.3%", 74),
            ((0, 0, 0, 0, 0), "0%", 0),
        ):
            with self.subTest(label):
                self.assertEqual(self.sync(plan(*marks)), 0)
                bar = self.bar.read_text("utf-8")
                self.assertEqual(self.bar_width(), width)
                self.assertIn(f">Study progress: {label}</title>", bar)
                self.assertIn(f"![Study progress: {label}](assets/progress.svg)", self.readme.read_text("utf-8"))
                self.assertEqual(check_repo.check_svg(bar), [])

    def test_bar_is_unchanged_when_nothing_should_be_written(self):
        self.sync(plan(1, 0, 0, 0, 0))
        before = self.bar.read_bytes()
        self.assertEqual(self.sync(plan(1, 1, 0, 0, 0), "--dry-run"), 0)
        self.assertEqual(self.sync({}), 1)
        with mock.patch("os.fsync", side_effect=[None, OSError(28, "No space left")]):
            self.assertEqual(self.sync(plan(1, 1, 0, 0, 0)), 1)
        self.assertEqual(self.bar.read_bytes(), before)

    def test_a_partial_update_is_repaired_by_the_next_run(self):
        self.sync(plan(1, 0, 0, 0, 0))
        before, real, calls = self.readme.read_bytes(), os.replace, []

        def fail_on_second(source, target):
            calls.append(target)
            if len(calls) > 1:
                raise OSError(5, "I/O error")
            real(source, target)

        with mock.patch("os.replace", fail_on_second):
            self.assertEqual(self.sync(plan(1, 1, 0, 0, 0)), 1)
        self.assertEqual(self.readme.read_bytes(), before)
        self.assertEqual(self.sync(plan(1, 1, 0, 0, 0)), 0)
        self.assertIn("![Study progress: 75%]", self.readme.read_text("utf-8"))
        self.assertEqual(self.bar_width(), 666)

    def test_missing_bar_keeps_readme(self):
        before = self.readme.read_bytes()
        self.bar.unlink()
        self.assertEqual(self.sync(plan(1, 0, 0, 0, 0)), 1)
        self.assertEqual(self.readme.read_bytes(), before)

    def test_text_after_the_block_is_preserved(self):
        link = "[Study plan and labs](https://github.com/ignabisi/aws-ml-engineer)"
        self.readme.write_bytes(self.readme.read_bytes() + link.encode())
        self.assertEqual(self.sync(plan(1, 0, 0, 0, 0)), 0)
        self.assertTrue(self.readme.read_text("utf-8").endswith(link))


if __name__ == "__main__":
    unittest.main()
