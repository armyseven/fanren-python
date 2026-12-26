"""模板环境。

autoescape 默认开启 —— 学员输入绝不允许用 |safe 直出。
"""

from __future__ import annotations

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from pylearn import config
from pylearn.highlight import highlight

#: 全局唯一的 Jinja2 环境。用 assert 而不是 Optional 返回，避免使用方每次判空。
_env: Environment | None = None


def _highlight(code: str) -> Markup:
    """高亮并标记为安全 HTML。

    highlight() 内部已经做过 html.escape（见 pylearn/highlight.py），所以这里
    必须用 Markup 包一层，否则 Jinja 的 autoescape 会把 <span class="tok-kw">
    再转义成 &lt;span&gt;，页面上直接显示成标签源码。
    """
    return Markup(highlight(code))


def _search_highlight(text, query: str) -> Markup:
    """把文本里命中查询词的部分包上 `<mark class="search-hl">`。

    顺序很关键：**先转义，再插标签**。反过来的话，文本里的 `<` 会被当成
    标签的一部分，拼出来的 HTML 既不安全也显示错乱。

    空查询直接返回转义后的原文，不产生任何标签。
    """
    import html as h
    import re as _re

    raw = "" if text is None else str(text)
    if not query:
        return Markup(h.escape(raw))

    # 按字符转义后，查询词里的特殊字符也要转义才能匹配上
    escaped = h.escape(raw)
    needle = h.escape(query)
    if not needle:
        return Markup(escaped)
    # 大小写不敏感地找；用 finditer 避免 re.sub 的替换串转义问题
    pattern = _re.compile(_re.escape(needle), _re.IGNORECASE)
    out: list[str] = []
    pos = 0
    for m in pattern.finditer(escaped):
        out.append(escaped[pos:m.start()])
        out.append('<mark class="search-hl">' + escaped[m.start():m.end()] + "</mark>")
        pos = m.end()
    out.append(escaped[pos:])
    return Markup("".join(out))



def env() -> Environment:
    global _env
    if _env is None:
        env_obj = Environment(
            loader=FileSystemLoader(str(config.templates_dir())),
            autoescape=select_autoescape(["html", "xml"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        env_obj.filters["code"] = _highlight
        env_obj.filters["highlight"] = _search_highlight
        _env = env_obj
    return _env


def render(template: str, **ctx) -> str:
    return env().get_template(template).render(**ctx)
