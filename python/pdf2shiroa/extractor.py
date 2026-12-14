"""Run MinerU or Marker to extract PDF into Markdown + images."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def extract_pdf(
    pdf_path: Path,
    output_dir: Path,
    backend: str = "mineru",
    lang: str | None = None,
) -> Path:
    """
    Extract `pdf_path` into `output_dir` using `mineru` (pipeline mode) or `marker`.
    Returns the directory containing the extracted Markdown and `images/`.
    """
    pdf_path = pdf_path.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    if backend == "mineru":
        bin_path = shutil.which("mineru") or shutil.which("magic-pdf")
        if not bin_path:
            raise FileNotFoundError(
                "MinerU CLI (`mineru` or `magic-pdf`) not found in PATH. "
                "Install it on your GPU host via `pip install -U 'mineru[core]'` or `uv tool install 'mineru[core]'`."
            )
        if Path(bin_path).name == "mineru":
            out_md = output_dir / f"{pdf_path.stem}.md"
            cmd = [bin_path, "parse", str(pdf_path), "-p", "all", "-o", str(out_md), "--wait", "600"]
        else:
            cmd = [bin_path, "-p", str(pdf_path), "-o", str(output_dir), "-b", "pipeline"]
            if lang:
                cmd.extend(["-l", lang])
        subprocess.run(cmd, check=True)
        return output_dir

    if backend == "marker":
        bin_path = shutil.which("marker_single")
        if not bin_path:
            raise FileNotFoundError(
                "Marker CLI (`marker_single`) not found in PATH. "
                "Install it on your GPU host via `pip install marker-pdf`."
            )
        cmd = [bin_path, str(pdf_path), "--output_dir", str(output_dir)]
        subprocess.run(cmd, check=True)
        return output_dir

    raise ValueError(f"Unsupported extraction backend: {backend!r} (expected 'mineru' or 'marker')")
