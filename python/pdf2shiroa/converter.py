"""Convert extracted PDF Markdown into a Shiroa Typst book directory."""

from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
from pathlib import Path

from pdf2shiroa.splitter import find_extracted_markdown, split_markdown_into_chapters
from pdf2shiroa.typst_emit import TypstEmitter


def find_pandoc() -> str:
    sys_pandoc = shutil.which("pandoc")
    if sys_pandoc:
        return sys_pandoc
    candidates = [
        Path.home() / ".local" / "opt" / "quarto" / "bin" / "tools" / "x86_64" / "pandoc",
        Path.home() / ".local" / "opt" / "quarto" / "bin" / "tools" / "pandoc",
        Path("/opt/quarto/bin/tools/x86_64/pandoc"),
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    raise FileNotFoundError("pandoc executable not found in PATH or Quarto installation.")


def md_to_pandoc_json(md_text: str, pandoc_bin: str) -> dict:
    res = subprocess.run(
        [pandoc_bin, "-f", "markdown-smart", "-t", "json"],
        input=md_text,
        text=True,
        capture_output=True,
        check=True,
    )
    return json.loads(res.stdout)


def _typst_str(s: str) -> str:
    escaped = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{escaped}"'


def _typst_summary_label(title: str) -> str:
    return re.sub(r"^(\d+)\.\s+", r"\1\\. ", title)


def _copy_templates(output_dir: Path) -> None:
    src_templates = Path(__file__).resolve().parents[2] / "templates"
    if src_templates.is_dir():
        shutil.copytree(src_templates, output_dir / "templates", dirs_exist_ok=True)


def _copy_images(assets_root: Path, output_dir: Path) -> None:
    for folder_name in ("images", "figures", "assets"):
        src = assets_root / folder_name
        if src.is_dir():
            shutil.copytree(src, output_dir / folder_name, dirs_exist_ok=True)
    # Marker sometimes places images directly beside the .md file
    for img in assets_root.iterdir():
        if img.is_file() and img.suffix.lower() in (".png", ".jpg", ".jpeg", ".svg", ".webp"):
            dest = output_dir / "images" / img.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(img, dest)


def _materialize_base64_images(md_text: str, output_dir: Path) -> str:
    """Decode inline `data:image/...;base64,...` URIs into files under `output_dir/images/`."""
    img_dir = output_dir / "images"
    counter = 0

    def _repl(m: re.Match[str]) -> str:
        nonlocal counter
        ext = m.group(1).lower()
        if ext == "jpeg":
            ext = "jpg"
        b64 = re.sub(r"\s+", "", m.group(2))
        counter += 1
        img_dir.mkdir(parents=True, exist_ok=True)
        fname = f"inline-{counter:03d}.{ext}"
        try:
            (img_dir / fname).write_bytes(base64.b64decode(b64))
            return f"(/images/{fname})"
        except Exception:
            return "(#)"

    return re.sub(r"\(data:image/([a-zA-Z0-9+.-]+);base64,([^)]+)\)", _repl, md_text)


def _rewrite_image_paths(typ_body: str) -> str:
    # Ensure relative `images/...` or bare `img.png` resolves from Shiroa root `/images/...`
    typ_body = re.sub(r'#image\("(?:\./)?(images|figures|assets)/', r'#image("/\1/', typ_body)
    return typ_body


def _render_book_typ(
    title: str,
    authors: list[str],
    summary_lines: list[str],
    repository: str | None = None,
) -> str:
    authors_tuple = ", ".join(_typst_str(a) for a in authors)
    authors_val = f"({authors_tuple},)" if len(authors) == 1 else f"({authors_tuple})"

    lines = [
        '#import "@preview/shiroa:0.4.0": *',
        "",
        "#show: book",
        "",
        "#book-meta(",
        f"  title: {_typst_str(title)},",
    ]
    if authors:
        lines.append(f"  authors: {authors_val},")
    if repository:
        lines.append(f"  repository: {_typst_str(repository)},")
    lines.append("  summary: [")
    lines.extend(f"    {line}" for line in summary_lines)
    lines.extend([
        "  ],",
        ")",
        "",
        "// re-export page template and helpers",
        '#import "/templates/page.typ": project',
        '#import "/templates/helpers.typ": lean-output, example-file, callout',
        "#let book-page = project",
        "#let cross-link = cross-link",
        "",
    ])
    return "\n".join(lines)


def _write_page(out_file: Path, title: str, body: str) -> None:
    out_file.parent.mkdir(parents=True, exist_ok=True)
    header = (
        '#import "/book.typ": book-page, cross-link, lean-output, example-file, callout\n'
        f"#show: book-page.with(title: {_typst_str(title)}, is-chapter: true)\n\n"
    )
    out_file.write_text(header + body.lstrip(), encoding="utf-8")


def convert_extracted_md(
    input_path: Path,
    output_dir: Path,
    title: str | None = None,
    authors: list[str] | None = None,
    repository: str | None = None,
) -> None:
    """Convert an extracted MinerU/Marker Markdown file or directory into a Shiroa book."""
    md_file, assets_root = find_extracted_markdown(input_path)
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    pandoc_bin = find_pandoc()
    md_text = md_file.read_text(encoding="utf-8")
    md_text = _materialize_base64_images(md_text, output_dir)
    chapters = split_markdown_into_chapters(md_text)
    if not chapters:
        raise ValueError(f"No content found in {md_file}")

    book_title = title or md_file.stem.replace("_", " ").replace("-", " ").title()
    book_authors = authors or []

    _copy_templates(output_dir)
    _copy_images(assets_root, output_dir)

    summary_lines: list[str] = []
    for chap in chapters:
        doc = md_to_pandoc_json(chap.markdown, pandoc_bin)
        body = TypstEmitter(
            labels={},
            default_lang="lean",
            strip_first_heading=not chap.is_frontmatter,
            source_dir=assets_root,
        ).emit_doc(doc)
        body = _rewrite_image_paths(body)
        typ_rel = f"chapters/{chap.slug}.typ"
        _write_page(output_dir / typ_rel, chap.title, body)
        summary_lines.append(f'- #chapter("{typ_rel}")[{_typst_summary_label(chap.title)}]')

    book_typ = _render_book_typ(book_title, book_authors, summary_lines, repository=repository)
    (output_dir / "book.typ").write_text(book_typ, encoding="utf-8")
