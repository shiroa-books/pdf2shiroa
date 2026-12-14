"""Split extracted PDF Markdown into chapters without requiring embedded PDF bookmarks."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_H1_RE = re.compile(r"^#\s+(.+?)\s*$")
_CHAPTER_LABEL_RE = re.compile(r"^#{1,2}\s+(?:Chapter\s+(\d+)|第\s*(\d+)\s*章)\s*$", re.IGNORECASE)
_ANY_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_SEC_NUM_RE = re.compile(r"^(\d+)\.1(?:\.|\s)")
_FRONT_TITLES = {"preface", "前言", "序", "序言"}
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


def _normalize_chapter_headings(md_text: str) -> str:
    """
    Normalize `## Chapter N` + `## Title` pairs (common in LaTeX PDFs) into `# N. Title`,
    and strip `## Contents` / `## 目录` TOC blocks.
    """
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)
    in_fence = False
    skip_toc = False

    while i < n:
        line = lines[i]
        stripped = line.lstrip()
        if _FENCE_RE.match(stripped):
            in_fence = not in_fence
            if not skip_toc:
                out.append(line)
            i += 1
            continue

        if not in_fence:
            m_h = _ANY_HEADING_RE.match(line)
            if m_h:
                h_title = m_h.group(2).strip()
                if skip_toc:
                    skip_toc = False
                if _is_toc_section(h_title):
                    skip_toc = True
                    i += 1
                    continue

            m_ch = _CHAPTER_LABEL_RE.match(line)
            if m_ch:
                num = m_ch.group(1) or m_ch.group(2)
                j = i + 1
                while j < n and not lines[j].strip():
                    j += 1
                if j < n:
                    m_next = _ANY_HEADING_RE.match(lines[j])
                    if m_next:
                        next_title = m_next.group(2).strip()
                        if not re.match(r"^\d+\.", next_title):
                            out.append(f"# {num}. {next_title}")
                        else:
                            out.append(f"# {next_title}")
                        i = j + 1
                        continue

        if not skip_toc:
            out.append(line)
        i += 1

    # Second pass: promote `## Title` -> `# N. Title` when followed by `## N.1 ...` (and `## 前言` -> `# 前言`)
    heading_indices: list[tuple[int, int, str]] = []
    in_fence = False
    for idx, line in enumerate(out):
        if _FENCE_RE.match(line.lstrip()):
            in_fence = not in_fence
            continue
        if not in_fence:
            m_h = _ANY_HEADING_RE.match(line)
            if m_h:
                heading_indices.append((idx, len(m_h.group(1)), m_h.group(2).strip()))

    seen_chaps: set[str] = set()
    for pos, (line_idx, lvl, title) in enumerate(heading_indices):
        if lvl in (1, 2) and title.lower() in _FRONT_TITLES:
            out[line_idx] = f"# {title}"
        elif lvl in (1, 2) and pos + 1 < len(heading_indices):
            _, next_lvl, next_title = heading_indices[pos + 1]
            m_sec = _SEC_NUM_RE.match(next_title)
            if next_lvl == 2 and m_sec and m_sec.group(1) not in seen_chaps:
                cnum = m_sec.group(1)
                seen_chaps.add(cnum)
                if not re.match(rf"^{cnum}(?:\.|\s)", title):
                    out[line_idx] = f"# {cnum}. {title}"
                else:
                    out[line_idx] = f"# {title}"

    return "\n".join(out)


def split_markdown_into_chapters(
    md_text: str,
    fallback_title: str = "Introduction",
    drop_toc: bool = True,
) -> list[PdfChapter]:
    """
    Split a full-book Markdown string (e.g. from MinerU or Marker) at top-level `# ` headings.
    Respects code fences so `#` comments inside code blocks are never treated as headings.
    """
    if drop_toc:
        md_text = _normalize_chapter_headings(md_text)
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
