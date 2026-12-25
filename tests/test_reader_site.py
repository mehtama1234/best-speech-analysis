import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from house_style_site import render_markdown  # noqa: E402
from build_reader_site import SKIP_FILES, SKIP_PREFIXES  # noqa: E402


class MarkdownRendererTests(unittest.TestCase):
    def test_blocks_and_inline(self):
        src = "\n".join([
            "# Title", "", "Intro with **bold**, *em*, `code` and [a link](other.md#part).", "",
            "## Part", "", "- one", "  - nested", "- two", "", "1. first", "2. second", "",
            "| A | B |", "|---|---|", "| [x | y](z.md) | 2 |", "", "```", "<b>raw</b>", "```", "", "> quoted", "",
            "<script>bad()</script>",
        ])
        html, toc = render_markdown(src, link=lambda h: "L:" + h)
        self.assertIn('<h1 id="title" class="rs-h1">Title</h1>', html)
        self.assertIn("<strong>bold</strong>", html)
        self.assertIn("<em>em</em>", html)
        self.assertIn("<code>code</code>", html)
        self.assertIn('href="L:other.md#part"', html)
        self.assertIn("<ul><li>one\n<ul><li>nested</li></ul></li><li>two</li></ul>", html)
        self.assertIn("<ol><li>first</li><li>second</li></ol>", html)
        self.assertIn('<td data-label="A"><a href="L:z.md">x | y</a></td>', html)
        self.assertIn("&lt;b&gt;raw&lt;/b&gt;", html)
        self.assertIn("<blockquote>", html)
        self.assertNotIn("<script>", html)
        self.assertEqual(toc, [(2, "part", "Part")])


class ReaderSiteCoverageTests(unittest.TestCase):
    def test_every_tracked_markdown_file_has_a_page(self):
        report = json.loads((ROOT / "research/reader-site-coverage.json").read_text())
        tracked = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
        tracked = sorted(p for p in tracked if not p.startswith(SKIP_PREFIXES) and p not in SKIP_FILES)
        self.assertEqual(sorted(r["md"] for r in report["pages"]), tracked)
        for row in report["pages"]:
            page = ROOT / row["page"]
            self.assertTrue(page.is_file(), row["page"])
        self.assertTrue((ROOT / "writeups/index.html").is_file())
        self.assertTrue((ROOT / "writeups/read/index.html").is_file())

    def test_key_pages_use_the_house_kit_and_one_h1(self):
        for rel in ("writeups/index.html", "writeups/read/start-here.html", "writeups/stakeholder-tutorial.html",
                    "writeups/presentation-pattern-atlas.html", "writeups/read/index.html"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("kit/tokens.css", text, rel)
            self.assertIn("site/bridge.css", text, rel)
            self.assertNotIn("house-kit/tokens.css", text, rel)
            self.assertEqual(text.count("<h1"), 1, rel)
            self.assertIn('class="hk-figure', text, rel)
            self.assertIn("Your next step", text, rel)

    def test_no_illustrative_drawing_shows_numbers(self):
        out = subprocess.run([sys.executable, str(ROOT / "writeups/kit/check_labels.py"), str(ROOT / "writeups")], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout)

    def test_figure_with_numbers_must_name_its_source(self):
        from house_style_site import pipeline_figure
        with self.assertRaises(ValueError):
            pipeline_figure([("A", "3 items"), ("B", "x")], 0, None, title="t", caption="c")
        with self.assertRaises(ValueError):
            pipeline_figure([("A", "3 items"), ("B", "x")], 0, None, title="t", caption="c", label="Measured")
        fig = pipeline_figure([("A", "3 items"), ("B", "x")], 0, None, title="t", caption="c", label="Measured", source="a file")
        self.assertIn("Source: a file", fig)

    def test_bridge_is_built_from_the_current_kit(self):
        out = subprocess.run([sys.executable, str(ROOT / "scripts/build_kit_bridge.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout)


if __name__ == "__main__":
    unittest.main()
