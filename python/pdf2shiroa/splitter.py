"""Split extracted PDF Markdown into chapters without requiring embedded PDF bookmarks."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_H1_RE = re.compile(r"^#\s+(.+?)\s*$")
_FENCE_RE = re.compile(r"^(`{3,}|~{3,})")
_TOC_TITLES = {"contents", "table of contents", "目录", "目 录"}


@dataclass(frozen=True)
class PdfChapter:
    slug: str
    title: str
    markdown: str
    is_frontmatter: bool = False


def _slugify(idx: int, title: str) -> str:
    ascii_part = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if ascii_part:
        return f"{idx:02d}-{ascii_part[:48].rstrip('-')}"
    return f"{idx:02d}-chapter"


def _is_toc_section(title: str) -> bool:
    return title.strip().lower() in _TOC_TITLES


def split_markdown_into_chapters(
    md_text: str,
    fallback_title: str = "Introduction",
    drop_toc: bool = True,
) -> list[PdfChapter]:
    """
    Split a full-book Markdown string (e.g. from MinerU or Marker) at top-level `# ` headings.
    Respects code fences so `#` comments inside code blocks are never treated as headings.
    """
    lines = md_text.splitlines()
    raw_sections: list[tuple[str, list[str], bool]] = []
    cur_title: str | None = None
    cur_lines: list[str] = []
    front_lines: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line in lines:
        stripped = line.lstrip()
        m_fence = _FENCE_RE.match(stripped)
        if m_fence:
            marker = m_fence.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len and stripped[len(marker):].strip() == "":
                in_fence = False
            if cur_title is None:
                front_lines.append(line)
            else:
                cur_lines.append(line)
            continue

        if not in_fence:
            m_h1 = _H1_RE.match(line)
            if m_h1:
                if cur_title is not None:
                    raw_sections.append((cur_title, cur_lines, False))
                elif any(l.strip() for l in front_lines):
                    raw_sections.append((fallback_title, front_lines, True))
                    front_lines = []
                cur_title = m_h1.group(1).strip()
                cur_lines = [line]
                continue

        if cur_title is None:
            front_lines.append(line)
        else:
            cur_lines.append(line)

    if cur_title is not None:
        raw_sections.append((cur_title, cur_lines, False))
    elif any(l.strip() for l in front_lines):
        raw_sections.append((fallback_title, front_lines, True))

    chapters: list[PdfChapter] = []
    chap_idx = 0
    for title, sec_lines, is_front in raw_sections:
        if drop_toc and _is_toc_section(title):
            continue
        chap_idx += 1
        chapters.append(
            PdfChapter(
                slug=_slugify(chap_idx, title),
                title=title,
                markdown="\n".join(sec_lines).strip() + "\n",
                is_frontmatter=is_front,
            )
        )
    return chapters


def find_extracted_markdown(input_path: Path) -> tuple[Path, Path]:
    """
    Locate `(md_file, assets_root)` from either a direct `.md` file
    or an extracted MinerU/Marker output directory.
    """
    input_path = input_path.resolve()
    if input_path.is_file():
        return input_path, input_path.parent

    if not input_path.is_dir():
        raise FileNotFoundError(f"Input path not found: {input_path}")

    md_candidates = sorted(input_path.rglob("*.md"), key=lambda p: p.stat().st_size, reverse=True)
    if not md_candidates:
        raise FileNotFoundError(f"No .md file found under {input_path}")
    md_file = md_candidates[0]
    return md_file, md_file.parent
