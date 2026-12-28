import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = next(d for d in (ROOT / "scripts", ROOT / "tools") if (d / "check_repo.py").exists())
sys.path.insert(0, str(TOOLS))

import check_repo  # noqa: E402

SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><title>t</title>{}</svg>'


class RepositoryTests(unittest.TestCase):
    def test_this_repository_is_clean(self):
        self.assertEqual(check_repo.check(ROOT, check_repo.tracked_files(ROOT)), [])


class MarkdownTests(unittest.TestCase):
    def check(self, text):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name).resolve()
            (root / "other.md").write_text("# A title\n", encoding="utf-8")
            path = root / "page.md"
            path.write_text(text, encoding="utf-8")
            return check_repo.check(root, [path])

    def test_valid_links(self):
        self.assertEqual(self.check("# T\n[a](other.md#a-title) [b](#t) [c](https://x.org)"), [])
        self.assertEqual(self.check("`[a](missing.md)`"), [])

    def test_problems(self):
        for text in (
            "[a](missing.md)", "[a](../outside.md)", "[a](other.md#nope)", "[a](http://x.org)",
            "[a](C:/x.md)", "[a](/x.md)", '<img src="missing.svg">', "```\nopen", "# A\n### C",
            "<!-- progress:x:start -->",
        ):  # fmt: skip
            with self.subTest(text):
                self.assertTrue(self.check(text))


class SvgTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(check_repo.check_svg(SVG.format("<g/>")), [])

    def test_problems(self):
        for body in (
            "<script/>", "<foreignObject/>", '<rect onclick="x"/>', '<use href="https://x.org"/>',
            "<style>@import 'x'</style>", "<style>a{fill:url(https://x.org)}</style>",
            "<style>a{animation:x 1s}</style>", "<g>",
        ):  # fmt: skip
            with self.subTest(body):
                self.assertTrue(check_repo.check_svg(SVG.format(body)))


class SecurityTests(unittest.TestCase):
    # Values are assembled at run time so that the scanner does not flag this file.
    def test_secrets_and_emails(self):
        for text in (
            "AKIA" + "A" * 16, "ghp_" + "a" * 36, "-----BEGIN " + "PRIVATE KEY-----",
            "password = " + '"correcthorse"', "someone" + "@mail.net",
        ):  # fmt: skip
            with self.subTest(text[:6]):
                self.assertTrue(check_repo.check_private(text))
        self.assertEqual(check_repo.check_private("1+x@users.noreply.github.com"), [])

    def test_workflows(self):
        sha = "a" * 40
        good = f"permissions:\n  contents: read\nsteps:\n  - uses: a/b@{sha}\n"
        self.assertEqual(check_repo.check_workflow(good), [])
        self.assertEqual(check_repo.check_workflow(good + "git add -- a.md\ngit commit -m x"), [])
        for bad in (
            good.replace(sha, "v1"), good.replace("permissions", "x"), good + "# write-all",
            good + "git commit -am x", good + "git commit --all", good + "git add -A", good + "git add .",
        ):  # fmt: skip
            with self.subTest(bad[-20:]):
                self.assertTrue(check_repo.check_workflow(bad))


if __name__ == "__main__":
    unittest.main()
