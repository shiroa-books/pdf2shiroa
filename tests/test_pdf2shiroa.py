"""Unit tests for pdf2shiroa."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from pdf2shiroa.converter import convert_extracted_md
from pdf2shiroa.splitter import split_markdown_into_chapters


class TestPdf2Shiroa(unittest.TestCase):
    def test_split_drops_toc_and_ignores_code_comments(self) -> None:
        md = (
            "# Contents\n\n1. Intro .... 1\n2. Basics .... 5\n\n"
            "# 1. Introduction\n\nText.\n\n```python\n# not a heading\n```\n\n"
            "# 2. Basics\n\n## 2.1. Sub\n\nMath: $a \\le b$.\n"
        )
        chapters = split_markdown_into_chapters(md)
        self.assertEqual(len(chapters), 2)
        self.assertEqual(chapters[0].title, "1. Introduction")
        self.assertIn("# not a heading", chapters[0].markdown)
        self.assertEqual(chapters[1].title, "2. Basics")

    def test_end_to_end_extracted_md_to_shiroa(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ext = root / "mineru_out" / "auto"
            (ext / "images").mkdir(parents=True)
            (ext / "images" / "fig1.png").write_bytes(b"png")
            (ext / "book.md").write_text(
                "# 目录\n\n第一章 .... 1\n\n"
                "# 1. 逻辑基础\n\n图见 ![图1](images/fig1.png)。\n\n"
                "## 1.1. 命题\n\n公式 $\\forall x \\in \\mathbb{N}, x \\ge 0$。\n\n"
                "```lean\n#check Nat\n```\n",
                encoding="utf-8",
            )

            out_dir = root / "shiroa_out"
            convert_extracted_md(
                root / "mineru_out",
                out_dir,
                title="Logical Verification (Zh)",
                authors=["Jasmin Blanchette"],
                repository="https://example.com/love-zh",
            )

            book_txt = (out_dir / "book.typ").read_text(encoding="utf-8")
            self.assertIn('title: "Logical Verification (Zh)"', book_txt)
            self.assertNotIn("目录", book_txt)
            self.assertIn('[1\\. 逻辑基础]', book_txt)
            self.assertTrue((out_dir / "images" / "fig1.png").exists())

            chap_file = next((out_dir / "chapters").glob("*.typ"))
            chap_txt = chap_file.read_text(encoding="utf-8")
            self.assertIn('#image("/images/fig1.png"', chap_txt)
            self.assertIn("= 1.1. 命题", chap_txt)
            self.assertIn("```lean\n#check Nat\n```", chap_txt)


if __name__ == "__main__":
    unittest.main()
