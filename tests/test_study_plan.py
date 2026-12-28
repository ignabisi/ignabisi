"""Tests for the module and the contract shared by both repositories."""

import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
TOOLS = next(d for d in (ROOT / "scripts", ROOT / "tools") if (d / "study_plan.py").exists())
sys.path[:0] = [str(TOOLS), str(ROOT / "tests")]

import contract  # noqa: E402
import study_plan  # noqa: E402

SIBLING = next(
    (p for name in ("aws-ml-engineer", "ignabisi")
     if (p := ROOT.parent / name) != ROOT and (p / "AGENTS.md").exists()), None,
)  # fmt: skip
SHARED = ("study_plan.py", "check_repo.py")
SHARED_TESTS = ("contract.json", "contract.py", "test_study_plan.py", "test_check_repo.py")


class ContractTests(unittest.TestCase):
    def test_vectors(self):
        for name, text, expected in contract.cases():
            with self.subTest(name):
                if expected is None:
                    with self.assertRaises(study_plan.ProgressError):
                        study_plan.parse(text.encode())
                    continue
                data = study_plan.parse(text.encode())
                self.assertEqual(study_plan.percent(study_plan.overall_progress(data)), expected["total"])
                areas = [study_plan.percent(study_plan.domain_progress(d)) for d in data["domains"]]
                self.assertEqual(areas, expected["areas"])

    def test_errors_never_quote_the_document(self):
        for path in ("schema_version", "last_updated", "certification/name", "domains/0/short_name",
                     "domains/0/weight", "domains/0/tasks/0/id", "domains/0/tasks/0/skills/0/id",
                     "domains/0/tasks/0/skills/0/completed", "domains/0/labs/0/id",
                     "domains/0/labs/0/skills", "domains/0/SENTINEL"):  # fmt: skip
            text = contract.text_of({"name": path, "set": {path: "SENTINEL<>"}})
            with self.subTest(path), self.assertRaises(study_plan.ProgressError) as caught:
                study_plan.parse(text.encode())
            self.assertNotIn("SENTINEL", str(caught.exception))

    def test_size_encoding_and_nesting(self):
        for raw in (b" " * (study_plan.MAX_BYTES + 1), b"\xff\xfe", b"[" * 200_000):
            with self.subTest(raw[:2]), self.assertRaises(study_plan.ProgressError):
                study_plan.parse(raw)

    @unittest.skipUnless(SIBLING, "the other repository is not next to this one")
    def test_shared_files_are_identical_in_both_repositories(self):
        other = next(d for d in (SIBLING / "scripts", SIBLING / "tools") if d.exists())
        pairs = [(TOOLS / name, other / name) for name in SHARED]
        pairs += [(ROOT / "tests" / name, SIBLING / "tests" / name) for name in SHARED_TESTS]
        for mine, theirs in pairs:
            with self.subTest(mine.name):
                self.assertTrue(
                    mine.read_text(encoding="utf-8") == theirs.read_text(encoding="utf-8"),
                    f"{mine.name} differs between the repositories",
                )


class WriteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.files = [self.root / name for name in ("a.md", "b.md")]
        for path in self.files:
            path.write_bytes(b"old")
        self.changes = {path: (b"old", b"new") for path in self.files}

    def contents(self):
        self.assertEqual(list(self.root.glob("*.tmp")) + list(self.root.glob(".*.tmp")), [])
        return [path.read_bytes() for path in self.files]

    def test_writes_every_file(self):
        study_plan.write_files(self.changes)
        self.assertEqual(self.contents(), [b"new", b"new"])

    def test_full_disk_changes_nothing(self):
        for failure in ([OSError(28, "No space left")], [None, OSError(28, "No space left")]):
            with self.subTest(len(failure)), mock.patch("os.fsync", side_effect=failure):
                with self.assertRaisesRegex(study_plan.ProgressError, "nothing was changed"):
                    study_plan.write_files(self.changes)
            self.assertEqual(self.contents(), [b"old", b"old"])

    def test_interruption_keeps_the_previous_files(self):
        with mock.patch("os.fsync", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            study_plan.write_files(self.changes)
        self.assertEqual(self.contents(), [b"old", b"old"])

    def test_failure_between_files_is_reported(self):
        real = os.replace
        with mock.patch("os.replace", side_effect=[None, OSError(5, "I/O error")]) as replace:
            replace.side_effect = lambda s, t: real(s, t) if replace.call_count == 1 else self.fail_io()
            with self.assertRaisesRegex(study_plan.ProgressError, "1 of 2 files were updated"):
                study_plan.write_files(self.changes)
        self.assertEqual(self.contents(), [b"new", b"old"])

    @staticmethod
    def fail_io():
        raise OSError(5, "I/O error")

    def test_external_changes_are_not_overwritten(self):
        self.files[1].write_bytes(b"edited elsewhere")
        with self.assertRaisesRegex(study_plan.ProgressError, "b.md was changed by another program"):
            study_plan.write_files(self.changes)
        self.assertEqual(self.contents(), [b"old", b"edited elsewhere"])

    def test_lock_excludes_others_and_is_released(self):
        messages = []

        def compete():
            try:
                with study_plan.exclusive(self.root, timeout=0.2):
                    messages.append("acquired")
            except study_plan.ProgressError as exc:
                messages.append(str(exc))

        with study_plan.exclusive(self.root):
            thread = threading.Thread(target=compete)
            thread.start()
            thread.join()
        compete()
        self.assertEqual(messages, ["another update is running; try again", "acquired"])

    def test_lock_is_released_when_a_process_dies(self):
        code = (
            "import os, sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import study_plan\n"
            "with study_plan.exclusive(Path(sys.argv[2])): os._exit(3)"
        )
        result = subprocess.run([sys.executable, "-c", code, str(TOOLS), str(self.root)], timeout=30)
        self.assertEqual(result.returncode, 3)
        with study_plan.exclusive(self.root, timeout=5):
            pass


if __name__ == "__main__":
    unittest.main()
