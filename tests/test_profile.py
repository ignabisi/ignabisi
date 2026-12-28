import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
SVG = (ROOT / "assets" / "routing.svg").read_text(encoding="utf-8")


class ProfileTests(unittest.TestCase):
    def test_linkedin(self):
        self.assertIn("[LinkedIn](https://www.linkedin.com/in/ignacio-bisi/)", README)

    def test_diagram_is_readable_on_a_phone(self):
        width = int(re.search(r'viewBox="0 0 (\d+) ', SVG)[1])
        size = int(re.search(r"\.compact text\{font-size:(\d+)px", SVG)[1])
        self.assertGreaterEqual(size * 274 / width, 12)  # 274 px: image width on a 320 px screen.
        self.assertRegex(SVG, r"@media\(max-width:640px\)\{\.wide\{display:none\}\.compact\{display:inline\}\}")

    def test_both_diagram_layouts_have_the_same_nodes(self):
        wide, compact = SVG.split('<g class="wide">')[1].split('<g class="compact">')
        for node in ("Request", "Router", "CUDA", "Metal"):
            self.assertRegex(wide, rf">{node}\s*</text>")
            self.assertRegex(compact, rf">{node}\s*</text>")


if __name__ == "__main__":
    unittest.main()
