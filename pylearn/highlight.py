"""用标准库 tokenize 生成代码高亮 HTML。

必须先 html.escape 再拼 span —— 学员代码里的 `<script>` 绝不能被当成标签。
禁止 Pygments / highlight.js / Prism。
"""

from __future__ import annotations

import html
import io
import token
import tokenize

#: token 类型 → CSS 类（One Dark 配色，见 app.css）
TOKEN_CLASS = {
    "NAME": "tok-name",
    "NUMBER": "tok-num",
    "STRING": "tok-str",
    "OP": "tok-op",
    "COMMENT": "tok-com",
}

KEYWORDS = {
    "False", "None", "True", "and", "as", "assert", "async", "await", "break",
    "class", "continue", "def", "del", "elif", "else", "except", "finally",
    "for", "from", "global", "if", "import", "in", "is", "lambda", "nonlocal",
    "not", "or", "pass", "raise", "return", "try", "while", "with", "yield",
    "match", "case", "type",
}

BUILTINS = {
    "abs", "all", "any", "bin", "bool", "callable", "chr", "dict", "dir", "divmod",
    "enumerate", "eval", "filter", "float", "format", "frozenset", "hasattr",
    "hash", "hex", "id", "input", "int", "isinstance", "issubclass", "iter",
    "len", "list", "map", "max", "min", "next", "object", "oct", "open", "ord",
    "pow", "print", "range", "repr", "reversed", "round", "set", "slice",
    "sorted", "str", "sum", "tuple", "type", "vars", "zip", "super", "property",
    "staticmethod", "classmethod", "Exception", "ValueError", "TypeError",
}


def highlight(code: str) -> str:
    """把 Python 代码转成带 <span> 的 HTML（已转义）。"""
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(code).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return html.escape(code)

    out: list[str] = []
    for tok in tokens:
        if tok.type in (tokenize.ENCODING, tokenize.ENDMARKER, tokenize.NL):
            if tok.type == tokenize.NL:
                out.append("\n")
            continue
        if tok.type == tokenize.NEWLINE:
            out.append("\n")
            continue
        if tok.type == tokenize.INDENT:
            continue
        if tok.type == tokenize.DEDENT:
            continue

        text = html.escape(tok.string)
        if tok.type == tokenize.COMMENT:
            out.append(f'<span class="tok-com">{text}</span>')
        elif tok.type == tokenize.STRING:
            out.append(f'<span class="tok-str">{text}</span>')
        elif tok.type == tokenize.NUMBER:
            out.append(f'<span class="tok-num">{text}</span>')
        elif tok.type == tokenize.OP:
            out.append(f'<span class="tok-op">{text}</span>')
        elif tok.type == tokenize.NAME:
            if tok.string in KEYWORDS:
                out.append(f'<span class="tok-kw">{text}</span>')
            elif tok.string in BUILTINS:
                out.append(f'<span class="tok-bi">{text}</span>')
            else:
                out.append(text)
        else:
            out.append(text)

    return "".join(out).rstrip("\n")


def line_numbers(count: int) -> list[int]:
    return list(range(1, count + 1))
