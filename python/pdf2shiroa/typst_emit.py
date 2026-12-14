"""Emit Shiroa Typst content from Pandoc JSON AST."""

from __future__ import annotations

import re
from pathlib import Path

def slugify(name: str) -> str:
    s = name.strip().lower().replace("_", "-")
    s = re.sub(r"[^a-z0-9-]+", "-", s)
    return re.sub(r"-+", "-", s).strip("-") or "section"

_TYPST_TEXT_ESCAPE_RE = re.compile(r"([\\#$*_`@<>[\]/()])")

_GREEK_AND_SYMBOLS: list[tuple[str, str]] = [
    (r"\Longleftrightarrow", " <==> "),
    (r"\Longrightarrow", " ==> "),
    (r"\Leftrightarrow", " <=> "),
    (r"\leftrightarrow", " <-> "),
    (r"\Rightarrow", " => "),
    (r"\leftarrow", " <- "),
    (r"\rightarrow", " -> "),
    (r"\mapsto", " |-> "),
    (r"\implies", " ==> "),
    (r"\iff", " <==> "),
    (r"\subseteq", " subset.eq "),
    (r"\supseteq", " supset.eq "),
    (r"\subset", " subset "),
    (r"\supset", " supset "),
    (r"\notin", " in.not "),
    (r"\setminus", " \\ "),
    (r"\emptyset", " emptyset "),
    (r"\infty", " infinity "),
    (r"\forall", " forall "),
    (r"\exists", " exists "),
    (r"\models", " models "),
    (r"\vdash", " tack.r "),
    (r"\dashv", " tack.l "),
    (r"\bot", " bot "),
    (r"\top", " top "),
    (r"\times", " times "),
    (r"\cdot", " dot "),
    (r"\cdots", " dots.c "),
    (r"\ldots", " dots.h "),
    (r"\dots", " dots "),
    (r"\equiv", " equiv "),
    (r"\approx", " approx "),
    (r"\neq", " != "),
    (r"\ne", " != "),
    (r"\leq", " <= "),
    (r"\geq", " >= "),
    (r"\le", " <= "),
    (r"\ge", " >= "),
    (r"\neg", " not "),
    (r"\lnot", " not "),
    (r"\not", " not "),
    (r"\land", " and "),
    (r"\lor", " or "),
    (r"\wedge", " and "),
    (r"\vee", " or "),
    (r"\cup", " union "),
    (r"\cap", " inter "),
    (r"\bigcup", " union.big "),
    (r"\bigcap", " inter.big "),
    (r"\sum", " sum "),
    (r"\prod", " product "),
    (r"\int", " integral "),
    (r"\partial", " diff "),
    (r"\nabla", " nabla "),
    (r"\ast", " ast "),
    (r"\circ", " circle.tiny "),
    (r"\pm", " plus.minus "),
    (r"\mp", " minus.plus "),
    (r"\to", " -> "),
    (r"\in", " in "),
    (r"\mid", " | "),
    (r"\langle", " chevron.l "),
    (r"\rangle", " chevron.r "),
    (r"\varepsilon", " epsilon "),
    (r"\varphi", " phi.alt "),
    (r"\vartheta", " theta.alt "),
    (r"\varrho", " rho.alt "),
    (r"\varsigma", " sigma.alt "),
    (r"\varpi", " pi.alt "),
    (r"\{", " \\{ "),
    (r"\}", " \\} "),
    (r"\|", " parallel "),
]

_GREEK_NAMES = [
    "alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta",
    "theta", "iota", "kappa", "lambda", "mu", "nu", "xi",
    "pi", "rho", "sigma", "tau", "upsilon",
    "phi", "chi", "psi", "omega",
    "Gamma", "Delta", "Theta", "Lambda", "Xi", "Pi", "Sigma", "Upsilon", "Phi", "Psi", "Omega",
]


def _replace_brace_cmd(text: str, cmd: str, fmt) -> str:
    """Replace `\\cmd{arg}` (handling nested braces) using `fmt(arg)`."""
    needle = f"\\{cmd}{{"
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        idx = text.find(needle, i)
        if idx == -1:
            out.append(text[i:])
            break
        out.append(text[i:idx])
        j = idx + len(needle)
        depth = 1
        while j < n and depth > 0:
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
            j += 1
        arg = text[idx + len(needle) : j - 1]
        out.append(fmt(arg))
        i = j
    return "".join(out)


def _replace_outside_quotes(text: str, old: str, new: str) -> str:
    """Replace `old` with `new` only outside quotes and at parenthesis depth 0."""
    out: list[str] = []
    in_quote = False
    depth = 0
    i = 0
    n = len(text)
    olen = len(old)
    while i < n:
        ch = text[i]
        if ch == '"':
            in_quote = not in_quote
            out.append(ch)
            i += 1
            continue
        if not in_quote:
            if ch in "([":
                depth += 1
            elif ch in ")]" and depth > 0:
                depth -= 1
            if depth == 0 and text.startswith(old, i):
                out.append(new)
                i += olen
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _replace_frac(text: str) -> str:
    """Replace `\\frac{a}{b}` (with nested braces) with `frac(a, b)`."""
    needle = "\\frac{"
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        idx = text.find(needle, i)
        if idx == -1:
            out.append(text[i:])
            break
        out.append(text[i:idx])
        j = idx + len(needle)
        depth = 1
        while j < n and depth > 0:
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
            j += 1
        num = text[idx + len(needle) : j - 1]
        while j < n and text[j].isspace():
            j += 1
        if j < n and text[j] == "{":
            j += 1
            k = j
            depth = 1
            while k < n and depth > 0:
                if text[k] == "{":
                    depth += 1
                elif text[k] == "}":
                    depth -= 1
                k += 1
            den = text[j : k - 1]
            num_t = _replace_outside_quotes(latex_to_typst_math(num, _top=False), ",", '","')
            den_t = _replace_outside_quotes(latex_to_typst_math(den, _top=False), ",", '","')
            out.append(f"frac({num_t}, {den_t})")
            i = k
        else:
            out.append(f"frac({latex_to_typst_math(num)}, ?)")
            i = j
    return "".join(out)


_TYPST_MATH_IDENTS = {
    "frac", "sqrt", "cases", "bold", "italic", "cal", "frak", "bb", "upright", "sans", "mono", "op",
    "overline", "underline", "overbrace", "underbrace", "hat", "tilde", "arrow", "NN", "ZZ", "QQ", "RR", "CC",
    "forall", "exists", "models", "tack", "times", "dot", "dots", "equiv",
    "approx", "not", "and", "or", "union", "inter", "big", "sum", "product",
    "integral", "nabla", "ast", "circle", "tiny", "plus", "minus",
    "in", "mid", "chevron", "parallel", "emptyset", "infinity", "bot", "top",
    "subset", "supset", "eq", "quad", "wide", "alt", "sin", "cos", "tan",
    "log", "ln", "exp", "lim", "sup", "inf", "max", "min", "det", "dim",
    "ker", "gcd", "mod", "deg", "iff", "implies",
    *{g for g in _GREEK_NAMES},
}


def _split_unknown_math_idents(text: str) -> str:
    """Split unknown multi-letter identifiers like `PQ` into `P Q` and quote CJK runs outside quotes."""
    parts = text.split('"')
    for idx in range(0, len(parts), 2):
        seg = re.sub(
            r"(?<![A-Za-z0-9])([A-Za-z][A-Za-z0-9]+)(?![A-Za-z0-9])",
            lambda m: m.group(1) if m.group(1) in _TYPST_MATH_IDENTS else " ".join(m.group(1)),
            parts[idx],
        )
        seg = re.sub(r"([\u4e00-\u9fff]+)", r' "\1" ', seg)
        parts[idx] = seg
    return '"'.join(parts)


def _balance_parens(s: str) -> str:
    """Ensure parentheses `(` and `)` outside string literals are balanced."""
    depth = 0
    in_quote = False
    out: list[str] = []
    for ch in s:
        if ch == '"':
            in_quote = not in_quote
            out.append(ch)
        elif not in_quote and ch == "(":
            depth += 1
            out.append(ch)
        elif not in_quote and ch == ")":
            if depth > 0:
                depth -= 1
                out.append(ch)
        else:
            out.append(ch)
    if depth > 0:
        out.append(")" * depth)
    return "".join(out)


def _clean_math_str_arg(a: str) -> str:
    return a.replace('"', "").replace(r"\_", "_").replace("\\", "").replace("~", " ")


def _wrap_1arg(fn: str, a: str) -> str:
    inner = _replace_outside_quotes(latex_to_typst_math(a, _top=False), ",", '","')
    inner = _replace_outside_quotes(inner, ";", '";"').strip()
    if not inner:
        return ""
    return f"{fn}({inner})"


def latex_to_typst_math(s: str, _top: bool = True) -> str:
    """Convert common LaTeX math expressions to Typst math syntax."""
    text = s.strip()
    if not text:
        return ""

    # Guard against degenerate OCR repetition loops (e.g. \mathtt{1} repeated 100x)
    if len(text) > 1200:
        text = text[:400] + " \\dots "

    # Collapse spaces between LaTeX commands and opening brace (e.g. `\mathsf {x}` -> `\mathsf{x}`)
    text = re.sub(r"\\([A-Za-z]+)\s+\{", r"\\\1{", text)
    text = re.sub(r"\}\s+\{", "}{", text)

    # Handle environments like aligned, align*, cases, array (including \left\{ \begin{array}...\right.)
    text = re.sub(
        r"\\left\s*\\\{\s*\\begin\{(?:array|aligned)\}(?:\{[^}]*\})?(.*?)\\end\{(?:array|aligned)\}\s*\\right\s*\.",
        lambda m: "cases(" + re.sub(r"\\\\", ", ", m.group(1)).strip() + ")",
        text,
        flags=re.DOTALL,
    )
    text = re.sub(r"\\begin\{cases\}(.*?)\\end\{cases\}", lambda m: "cases(" + re.sub(r"\\\\", ", ", m.group(1)).strip() + ")", text, flags=re.DOTALL)
    text = re.sub(r"\\begin\{array\}\{[^}]*\}", "", text)
    text = re.sub(r"\\begin\{(?:aligned|align\*?|gather\*?|array)\}", "", text)
    text = re.sub(r"\\end\{(?:aligned|align\*?|gather\*?|array)\}", "", text)
    text = re.sub(r"\\\\", "\ue002", text)
    text = text.replace("&amp;", " & ").replace("&gt;", " > ").replace("&lt;", " < ")
    text = text.replace("&", " & ")

    # Protect literal \{ \} (and \left\{ \right\}) before converting LaTeX grouping { } to Typst ( )
    if _top:
        text = text.replace('"', "")
    text = text.replace("\ufffd", "")
    text = text.replace(r"\_", ' "_" ')
    text = text.replace(r"\left\{", "\ue000").replace(r"\right\}", "\ue001")
    text = re.sub(r"\\(?:left|right)\s*\.", "", text)
    text = text.replace(r"\{", "\ue000").replace(r"\}", "\ue001")
    text = text.replace("~", " ")
    text = text.replace(r"\$", "")
    text = text.replace(r"\(", "(").replace(r"\)", ")")

    text = _replace_frac(text)
    text = _replace_brace_cmd(text, "text", lambda a: f'"{_clean_math_str_arg(a)}"')
    text = _replace_brace_cmd(text, "textsf", lambda a: _wrap_1arg("sans", a))
    text = _replace_brace_cmd(text, "texttt", lambda a: _wrap_1arg("mono", a))
    text = _replace_brace_cmd(text, "textbf", lambda a: _wrap_1arg("bold", a))
    text = _replace_brace_cmd(text, "textit", lambda a: _wrap_1arg("italic", a))
    text = _replace_brace_cmd(text, "mathrm", lambda a: _wrap_1arg("upright", a))
    text = _replace_brace_cmd(text, "mathsf", lambda a: _wrap_1arg("sans", a))
    text = _replace_brace_cmd(text, "mathtt", lambda a: _wrap_1arg("mono", a))
    text = _replace_brace_cmd(text, "operatorname", lambda a: f'op("{_clean_math_str_arg(a)}")')
    text = _replace_brace_cmd(text, "underline", lambda a: _wrap_1arg("underline", a))
    text = _replace_brace_cmd(text, "mathbf", lambda a: _wrap_1arg("bold", a))
    text = _replace_brace_cmd(text, "boldsymbol", lambda a: _wrap_1arg("bold", a))
    text = _replace_brace_cmd(text, "mathit", lambda a: latex_to_typst_math(a))
    text = _replace_brace_cmd(text, "mathcal", lambda a: f"cal({a})")
    text = re.sub(r"\\mathcal\s+([A-Za-z])", r"cal(\1)", text)
    text = _replace_brace_cmd(text, "mathfrak", lambda a: f"frak({a})")
    text = re.sub(r"\\mathfrak\s+([A-Za-z])", r"frak(\1)", text)
    text = _replace_brace_cmd(text, "mathbbm", lambda a: f"bb({a})")
    text = re.sub(r"\\mathbbm\s+([A-Za-z0-9])", r"bb(\1)", text)
    text = _replace_brace_cmd(text, "mathnormal", lambda a: latex_to_typst_math(a))
    text = _replace_brace_cmd(text, "mathbb", lambda a: {"N": "NN", "Z": "ZZ", "Q": "QQ", "R": "RR", "C": "CC"}.get(a.strip(), f"bb({a})"))
    text = re.sub(r"\\mathbb\s+([A-Za-z])", lambda m: {"N": "NN", "Z": "ZZ", "Q": "QQ", "R": "RR", "C": "CC"}.get(m.group(1), f"bb({m.group(1)})"), text)
    text = _replace_brace_cmd(text, "Bbb", lambda a: {"N": "NN", "Z": "ZZ", "Q": "QQ", "R": "RR", "C": "CC"}.get(a.strip(), f"bb({a})"))
    text = re.sub(r"\\Bbb\s+([A-Za-z])", lambda m: {"N": "NN", "Z": "ZZ", "Q": "QQ", "R": "RR", "C": "CC"}.get(m.group(1), f"bb({m.group(1)})"), text)
    text = re.sub(r"\\(?:[Bb]igg?)[lrm]?(?![A-Za-z])", "", text)
    text = re.sub(r"\\(?:sf|tt|bf|it|rm)(?![A-Za-z])", "", text)
    text = _replace_brace_cmd(text, "sqrt", lambda a: f"sqrt({latex_to_typst_math(a)})")
    text = _replace_brace_cmd(text, "overline", lambda a: _wrap_1arg("overline", a))
    text = _replace_brace_cmd(text, "bar", lambda a: _wrap_1arg("overline", a))
    text = _replace_brace_cmd(text, "hat", lambda a: _wrap_1arg("hat", a))
    text = _replace_brace_cmd(text, "tilde", lambda a: _wrap_1arg("tilde", a))
    text = _replace_brace_cmd(text, "vec", lambda a: _wrap_1arg("arrow", a))

    text = text.replace(r"\left(", "(").replace(r"\right)", ")")
    text = text.replace(r"\(", "(").replace(r"\)", ")")
    text = text.replace(r"\left[", "[").replace(r"\right]", "]")
    text = text.replace(r"\left\{", "\ue000").replace(r"\right\}", "\ue001")
    text = text.replace(r"\left|", "|").replace(r"\right|", "|")
    text = text.replace(r"\,", " ").replace(r"\;", " ").replace(r"\:", " ").replace(r"\!", "").replace(r"\ ", " ")
    text = text.replace(r"\quad", " quad ").replace(r"\qquad", " wide ")

    for cmd, rep in _GREEK_AND_SYMBOLS:
        if cmd[1:].isalpha():
            text = re.sub(rf"{re.escape(cmd)}(?![A-Za-z])", lambda _m, r=rep: r, text)
        else:
            text = text.replace(cmd, rep)

    for g in _GREEK_NAMES:
        text = re.sub(rf"\\{g}\b", f" {g} ", text)

    # Common standard functions
    for fn in ("sin", "cos", "tan", "log", "ln", "exp", "lim", "sup", "inf", "max", "min", "det", "dim", "ker", "gcd"):
        text = re.sub(rf"\\{fn}\b", f" {fn} ", text)

    text = re.sub(r"\\prime(?![A-Za-z])", "'", text)
    # Fallback: strip backslash from any remaining unknown LaTeX command so Typst won't choke on `\cmd`
    text = re.sub(r"\\([A-Za-z]+)", r" \1 ", text)

    # Convert remaining LaTeX grouping `{` / `}` to Typst `( )`, then restore literal `\{ \}`
    text = text.replace("{", "(").replace("}", ")")
    text = text.replace("\ue000", r" \{ ").replace("\ue001", r" \} ").replace("\ue002", " \\ ")

    # Collapse spaces cleanly and never end with a bare backslash (which would escape closing `$`)
    text = text.replace(r"\(", "(").replace(r"\)", ")")
    text = _split_unknown_math_idents(text)
    text = _balance_parens(text)
    # Prevent bare `_` without base/script from causing `unexpected underscore`
    parts = text.split('"')
    for idx in range(0, len(parts), 2):
        parts[idx] = re.sub(r"(?<![A-Za-z0-9)\]}])_(?!\s*\()|_(?=[\s)\]}]|$)(?!\s*\()", ' "_" ', parts[idx])
        parts[idx] = re.sub(r"/\s*/", '"//"', parts[idx])
    text = '"'.join(parts)
    # Prevent `::` from breaking Typst math (e.g. `x::xs`)
    parts = text.split('"')
    for idx in range(0, len(parts), 2):
        parts[idx] = parts[idx].replace("::", ' "::" ')
    text = '"'.join(parts)
    text = _replace_outside_quotes(text, ";", '";"')
    text = re.sub(r"[ \t]+", " ", text).strip()
    if text.startswith(("^", "_")):
        text = '""' + text
    text = text.rstrip("\\").strip()
    return text


def escape_typst_text(s: str) -> str:
    """Escape special Typst markup characters in plain text."""
    return _TYPST_TEXT_ESCAPE_RE.sub(r"\\\1", s)


def _escape_typst_str(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def _inline_code(code: str) -> str:
    """Render inline code safely using backticks (Typst requires 3+ backticks if code contains backticks)."""
    if "`" not in code:
        return f"`{code}`"
    max_run = max(len(m.group(0)) for m in re.finditer(r"`+", code))
    fence = "`" * max(3, max_run + 1)
    return f"{fence} {code} {fence}"


class TypstEmitter:
    """Convert a Pandoc JSON AST into Shiroa-compatible Typst markup."""

    def __init__(
        self,
        labels: dict[str, tuple[str, str]],
        default_lang: str = "lean",
        strip_first_heading: bool = True,
        source_dir: Path | None = None,
    ) -> None:
        self.labels = labels
        self.default_lang = default_lang
        self.strip_first_heading = strip_first_heading
        self.source_dir = source_dir
        self._stripped_first = False

    def emit_doc(self, doc: dict) -> str:
        blocks = doc.get("blocks", [])
        rendered = self._emit_blocks(blocks)
        return rendered.strip() + "\n" if rendered.strip() else ""

    def _emit_blocks(self, blocks: list[dict], indent: str = "") -> str:
        parts: list[str] = []
        for b in blocks:
            chunk = self._emit_block(b, indent=indent)
            if chunk is not None and chunk != "":
                parts.append(chunk)
        return "\n\n".join(parts)

    def _emit_block(self, block: dict, indent: str = "") -> str:
        t = block.get("t", "")
        c = block.get("c")

        if t == "Para":
            return indent + self._emit_inlines(c)
        if t == "Plain":
            return indent + self._emit_inlines(c)
        if t == "Header":
            level, attr, inlines = c
            title_txt = self._emit_inlines(inlines).strip()
            if self.strip_first_heading and not self._stripped_first:
                self._stripped_first = True
                return ""
            adj_level = max(1, level - 1) if self.strip_first_heading else level
            prefix = "=" * adj_level
            ident = attr[0] if attr and attr[0] else ""
            lbl = f" <{slugify(ident)}>" if ident else ""
            return f"{indent}{prefix} {title_txt}{lbl}"
        if t == "CodeBlock":
            attr, code = c
            classes = attr[1] if len(attr) > 1 else []
            lang = ""
            for cls in classes:
                if cls in ("lean", "lean4"):
                    lang = "lean"
                    break
                if cls not in ("sourceCode", "default", "text"):
                    lang = cls
                    break
            if not lang:
                if any(kw in code for kw in ("example ", "theorem ", "def ", "#check", "⊢", "by\n")):
                    lang = self.default_lang if self.default_lang != "text" else "lean"
                else:
                    lang = "text"
            max_ticks = max((len(m.group(0)) for m in re.finditer(r"`+", code)), default=2)
            fence = "`" * max(3, max_ticks + 1)
            lines = [f"{indent}{fence}{lang}"]
            for line in code.splitlines():
                lines.append(f"{indent}{line}" if line else "")
            lines.append(f"{indent}{fence}")
            return "\n".join(lines)
        if t == "BulletList":
            items = []
            for item_blocks in c:
                body = self._emit_list_item(item_blocks, indent + "  ")
                items.append(f"{indent}- {body}")
            return "\n".join(items)
        if t == "OrderedList":
            _list_attr, list_items = c
            items = []
            for item_blocks in list_items:
                body = self._emit_list_item(item_blocks, indent + "  ")
                items.append(f"{indent}+ {body}")
            return "\n".join(items)
        if t == "BlockQuote":
            inner = self._emit_blocks(c)
            if not inner:
                return ""
            return f"{indent}#quote(block: true)[\n{inner}\n{indent}]"
        if t == "Div":
            attr, inner_blocks = c
            classes = attr[1] if len(attr) > 1 else []
            if "index" in classes:
                return ""
            inner = self._emit_blocks(inner_blocks)
            if not inner:
                return ""
            admonitions = {"note", "tip", "warning", "caution", "important", "attention", "hint", "danger", "admonition"}
            matched = [cls for cls in classes if cls in admonitions]
            if matched:
                kind = matched[0]
                return f'{indent}#callout(kind: "{kind}")[\n{inner}\n{indent}]'
            return inner
        if t == "HorizontalRule":
            return f"{indent}#line(length: 100%, stroke: 0.5pt + luma(200))"
        if t == "LineBlock":
            lines = [indent + self._emit_inlines(line) for line in c]
            return " \\\n".join(lines)
        if t == "DefinitionList":
            items = []
            for term_inlines, defs_blocks in c:
                term = self._emit_inlines(term_inlines)
                def_parts = [self._emit_blocks(db, indent=indent + "  ") for db in defs_blocks]
                def_txt = "\n\n".join(p for p in def_parts if p)
                items.append(f"{indent}/ {term}: {def_txt.lstrip()}")
            return "\n".join(items)
        if t == "Table":
            return self._emit_table(c, indent)
        if t == "RawBlock":
            return ""
        return ""

    def _emit_list_item(self, item_blocks: list[dict], cont_indent: str) -> str:
        if not item_blocks:
            return ""
        first = self._emit_block(item_blocks[0], indent="")
        if len(item_blocks) == 1:
            return first
        rest = self._emit_blocks(item_blocks[1:], indent=cont_indent)
        return f"{first}\n\n{rest}" if rest else first

    def _emit_table(self, table_c: list, indent: str) -> str:
        # Pandoc 3 Table: [attr, caption, colspecs, head, bodies, foot]
        if len(table_c) < 5:
            return ""
        colspecs = table_c[2]
        ncols = max(1, len(colspecs))
        head_rows = table_c[3][1] if len(table_c[3]) > 1 else []
        body_rows: list = []
        for tb in table_c[4]:
            if len(tb) >= 4:
                body_rows.extend(tb[3])

        cells: list[str] = []
        for row in head_rows + body_rows:
            row_cells = row[1] if len(row) > 1 else []
            for cell in row_cells:
                cell_blocks = cell[4] if len(cell) > 4 else []
                txt = self._emit_blocks(cell_blocks).replace("\n\n", " ").strip()
                cells.append(f"[{txt}]")
        if not cells:
            return ""
        return f"{indent}#table(\n{indent}  columns: {ncols},\n{indent}  {', '.join(cells)}\n{indent})"

    def _emit_inlines(self, inlines: list[dict]) -> str:
        return "".join(self._emit_inline(inl) for inl in inlines)

    def _emit_inline(self, inl: dict) -> str:
        t = inl.get("t", "")
        c = inl.get("c")

        if t == "Str":
            return escape_typst_text(c)
        if t == "Space":
            return " "
        if t == "SoftBreak":
            return " "
        if t == "LineBreak":
            return " \\\n"
        if t == "Emph":
            return f"#[#emph[{self._emit_inlines(c)}]]"
        if t == "Strong":
            return f"#[#strong[{self._emit_inlines(c)}]]"
        if t == "Strikeout":
            return f"#[#strike[{self._emit_inlines(c)}]]"
        if t == "Superscript":
            return f"#[#super[{self._emit_inlines(c)}]]"
        if t == "Subscript":
            return f"#[#sub[{self._emit_inlines(c)}]]"
        if t == "SmallCaps":
            return self._emit_inlines(c)
        if t == "Quoted":
            qtype, inner = c
            q = '"' if qtype.get("t") == "DoubleQuote" else "'"
            return f"{q}{self._emit_inlines(inner)}{q}"
        if t == "Code":
            attr, code = c
            classes = attr[1] if len(attr) > 1 else []
            kvs = dict(attr[2]) if len(attr) > 2 else {}
            role = kvs.get("role", "")
            if "interpreted-text" in classes and role in ("ref", "numref", "doc"):
                return self._resolve_sphinx_ref(code)
            return _inline_code(code)
        if t == "Math":
            mtype, math_str = c
            typ_math = latex_to_typst_math(math_str)
            if mtype.get("t") == "DisplayMath":
                return f"\n$ {typ_math} $\n"
            return f"${typ_math}$"
        if t == "Span":
            attr, inner = c
            kvs = dict(attr[2]) if len(attr) > 2 else {}
            role = kvs.get("role", "")
            raw_text = self._plain_text(inner)
            if role in ("ref", "numref", "doc"):
                return self._resolve_sphinx_ref(raw_text)
            return self._emit_inlines(inner)
        if t == "Link":
            _attr, inner, target = c
            url, _title = target
            label = self._emit_inlines(inner)
            if url.startswith("http://") or url.startswith("https://") or url.startswith("mailto:"):
                return f'#link("{_escape_typst_str(url)}")[{label}]'
            return label
        if t == "Image":
            _attr, alt_inlines, target = c
            src, _title = target
            src = self._resolve_image_src(src)
            alt = _escape_typst_str(self._plain_text(alt_inlines))
            return f'#image("{_escape_typst_str(src)}", alt: "{alt}")'
        if t == "Note":
            inner = self._emit_blocks(c).strip()
            return f"#footnote[{inner}]"
        if t == "RawInline":
            return ""
        return ""

    def _resolve_image_src(self, src: str) -> str:
        if not src.endswith(".*"):
            return src
        stem = src[:-2]
        rel_stem = stem.lstrip("/")
        if self.source_dir is not None:
            for ext in (".svg", ".png", ".jpg", ".jpeg", ".webp", ".pdf"):
                if (self.source_dir / f"{rel_stem}{ext}").is_file():
                    return f"{stem}{ext}"
        return f"{stem}.png"

    def _plain_text(self, inlines: list[dict]) -> str:
        out: list[str] = []
        for inl in inlines:
            t = inl.get("t", "")
            c = inl.get("c")
            if t == "Str":
                out.append(c)
            elif t in ("Space", "SoftBreak", "LineBreak"):
                out.append(" ")
            elif t == "Code":
                out.append(c[1])
            elif t in ("Emph", "Strong", "Span", "Quoted"):
                inner = c[1] if t in ("Span", "Quoted") else c
                out.append(self._plain_text(inner))
        return "".join(out)

    def _resolve_sphinx_ref(self, raw: str) -> str:
        m_alias = re.match(r"^(.+?)\s*<([^>]+)>$", raw.strip())
        if m_alias:
            label_text = m_alias.group(1).strip()
            target_key = m_alias.group(2).strip()
        else:
            target_key = raw.strip()
            label_text = target_key.replace("_", " ").replace("-", " ")

        if target_key in self.labels:
            typ_rel, _anchor = self.labels[target_key]
            return f'#cross-link("/{typ_rel}")[{escape_typst_text(label_text)}]'
        return escape_typst_text(label_text)
