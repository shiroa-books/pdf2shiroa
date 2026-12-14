# pdf2shiroa

Convert **PDF** books into **Shiroa** Typst books (`book.typ` + `templates/` + `chapters/*.typ`), using **MinerU** (or **Marker**) for GPU-accelerated layout, math formula, and code extraction.

## Workflow

### 1. Extract PDF to Markdown (on host with GPU)

```bash
# Using MinerU (recommended for math-heavy / CJK PDFs on GTX 1080 8GB)
mineru -p <input.pdf> -o <extracted-dir> -b pipeline
```

Or via `pdf2shiroa extract`:

```bash
PYTHONPATH=convertor/pdf2shiroa/python python3 -m pdf2shiroa.cli extract <input.pdf> -o <extracted-dir> --backend mineru
```

### 2. Convert extracted Markdown to Shiroa Book

```bash
PYTHONPATH=convertor/pdf2shiroa/python python3 -m pdf2shiroa.cli convert <extracted-dir-or-md> -o <output-dir> --title "Book Title" --repo <url>
```
