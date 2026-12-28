import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
SVG = (ROOT / "assets" / "routing.svg").read_text(encoding="utf-8")


class ProfileTests(unittest.TestCase):
    def test_section_order(self):
        self.assertEqual(
            re.findall(r"^#{1,2} (.+)$", README, re.M),
            [
                "Ignacio Bisi",
                "Intelligence is probabilistic. Reliability is engineered.",
                "Engineering Philosophy",
                "Architecture",
                "Research & Experiments",
                "AWS Certification Journey",
                "Technology Stack",
                "Beyond Engineering",
            ],
        )

    def test_progress_block_belongs_to_the_certification_section(self):
        section = README.split("## AWS Certification Journey")[1].split("\n## ")[0]
        start, end = "<!-- progress:study:start -->", "<!-- progress:study:end -->"
        self.assertLess(section.index(start), section.index(end))
        self.assertIn("not whether I’m ready for the exam", section.split(end)[1])

    def test_progress_bar_matches_the_text(self):
        text = re.search(r"\*\*Study progress · ([\d.]+%)\*\*", README)[1]
        bar = (ROOT / "assets" / "progress.svg").read_text(encoding="utf-8")
        self.assertIn(f"![Study progress: {text}](assets/progress.svg)", README)
        self.assertIn(f">Study progress: {text}</title>", bar)

    def test_architecture_is_presented_as_a_concept(self):
        self.assertIn("This is a research concept, not a finished system.", README)
        self.assertIn(">RESEARCH CONCEPT ", SVG)

    def test_experiments_are_presented_as_planned(self):
        section = README.split("## Research & Experiments")[1].split("\n## ")[0]
        self.assertIn("Both experiments are planned, so there are no results yet.", section)
        self.assertEqual(section.count("\n### "), 2)

    def test_linkedin(self):
        self.assertIn("[LinkedIn](https://www.linkedin.com/in/ignacio-bisi/)", README)

    def test_diagram_is_readable_on_a_phone(self):
        width = int(re.search(r'viewBox="0 0 (\d+) ', SVG)[1])
        size = int(re.search(r"\.compact text\{font-size:(\d+)px", SVG)[1])
        self.assertGreaterEqual(size * 274 / width, 12)  # 274 px: image width on a 320 px screen.
        self.assertRegex(SVG, r"@media\(max-width:640px\)\{\.wide\{display:none\}\.compact\{display:inline\}\}")

    def test_both_diagram_layouts_have_the_same_nodes(self):
        wide, compact = SVG.split('<g class="wide"')[1].split('<g class="compact">')
        for node in (
            "Request", "Input validation", "Model router", "CUDA Worker", "Metal Worker", "Output validation",
            "Independent verification", "Response", "Retry", "Alternative model", "Abstain or human review",
        ):  # fmt: skip
            self.assertRegex(wide, rf">{node}\s*</text>")
            self.assertRegex(compact, rf">{node}\s*</text>")


if __name__ == "__main__":
    unittest.main()
