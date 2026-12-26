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
        _env = env_obj
    return _env


def render(template: str, **ctx) -> str:
    return env().get_template(template).render(**ctx)
