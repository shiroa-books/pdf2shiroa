"""CLI entrypoint for pdf2shiroa."""

from __future__ import annotations

import argparse
from pathlib import Path

from pdf2shiroa.converter import convert_extracted_md
from pdf2shiroa.extractor import extract_pdf


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pdf2shiroa",
        description="Convert PDF books (via MinerU / Marker) into Shiroa Typst books.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ext = sub.add_parser("extract", help="Extract a PDF into Markdown + images using MinerU or Marker")
    p_ext.add_argument("pdf_path", type=Path, help="Path to input PDF")
    p_ext.add_argument("-o", "--output", type=Path, required=True, help="Output extraction directory")
    p_ext.add_argument("--backend", choices=["mineru", "marker"], default="mineru")
    p_ext.add_argument("--lang", type=str, default=None, help="Optional language hint for MinerU (e.g. en, ch)")
    p_ext.add_argument(
        "--tier",
        choices=["flash", "basic", "standard", "advanced"],
        default="standard",
        help="MinerU parse tier (default: standard)",
    )

    p_conv = sub.add_parser("convert", help="Convert extracted Markdown directory/file into a Shiroa book")
    p_conv.add_argument("input_path", type=Path, help="Extracted MinerU/Marker directory or .md file")
    p_conv.add_argument("-o", "--output", type=Path, required=True, help="Output Shiroa book directory")
    p_conv.add_argument("--title", type=str, default=None, help="Book title")
    p_conv.add_argument("--author", action="append", default=[], help="Book author (repeatable)")
    p_conv.add_argument("--repo", type=str, default=None, help="Upstream repository URL")

    p_build = sub.add_parser("build", help="Run extract + convert end-to-end")
    p_build.add_argument("pdf_path", type=Path, help="Path to input PDF")
    p_build.add_argument("-o", "--output", type=Path, required=True, help="Output Shiroa book directory")
    p_build.add_argument("--work-dir", type=Path, default=None, help="Intermediate extraction directory")
    p_build.add_argument("--backend", choices=["mineru", "marker"], default="mineru")
    p_build.add_argument("--lang", type=str, default=None)
    p_build.add_argument(
        "--tier",
        choices=["flash", "basic", "standard", "advanced"],
        default="standard",
        help="MinerU parse tier (default: standard)",
    )
    p_build.add_argument("--title", type=str, default=None)
    p_build.add_argument("--author", action="append", default=[])
    p_build.add_argument("--repo", type=str, default=None)

    args = parser.parse_args(argv)
    if args.command == "extract":
        extract_pdf(args.pdf_path, args.output, backend=args.backend, lang=args.lang, tier=args.tier)
        return 0
    if args.command == "convert":
        convert_extracted_md(
            args.input_path,
            args.output,
            title=args.title,
            authors=args.author,
            repository=args.repo,
        )
        return 0
    if args.command == "build":
        work_dir = args.work_dir or (args.output.parent / f".{args.output.name}-extracted")
        extract_pdf(args.pdf_path, work_dir, backend=args.backend, lang=args.lang, tier=args.tier)
        convert_extracted_md(
            work_dir,
            args.output,
            title=args.title,
            authors=args.author,
            repository=args.repo,
        )
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
