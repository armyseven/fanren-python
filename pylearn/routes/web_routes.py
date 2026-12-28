"""外部教程站点的页面路由（菜鸟教程 / 鸟哥私房菜）。

页面分三层：
- `/web`            两个站点的入口卡片
- `/web/<site>`     站点目录（教程列表）
- `/web/<site>/<path>`  正文（代理渲染）

正文页**不用 base.html** —— 它是一个独立文档，直接返回完整的 HTML。
原因：原站页面带自己的 CSS 结构，塞进 App 的三栏布局里会被挤压；
而且独立文档能保证 `overflow-x: hidden` 生效（手机不许横向滚动）。
"""

from __future__ import annotations

from pylearn import config
from pylearn.engine import webproxy
from pylearn.templating import render

THEME_KEYS = {"dark", "light", "celadon", "indigo", "graphite"}


def _base(handler=None, **extra) -> dict:
    from pylearn.routes.pages import _base as pages_base

    # handler 要透传下去：pages._base 靠它读 Cookie 里的主题，
    # 否则教程页首帧会退回 dark、再被 CSS 覆盖（闪烁）。
    return pages_base(handler, **extra)


def _theme_attr(handler) -> str:
    """从 Cookie 读当前主题，给独立教程页的 <html> 打 data-theme。

    教程正文页不用 base.html，无法继承 app.js 的主题切换；主 App 换主题时
    同步写 pylearn.theme Cookie，这里只读白名单值，不注入脚本。
    """
    cookie = handler.headers.get("Cookie") or ""
    for part in cookie.split(";"):
        key, _, value = part.strip().partition("=")
        if key == "pylearn.theme" and value in THEME_KEYS:
            return f' data-theme="{value}"'
    return ""


def _apply_theme(html: str, attr: str) -> str:
    return html.replace('<html lang="zh-CN">', f'<html lang="zh-CN"{attr}>', 1)


def index(handler) -> None:
    """两个站点的入口页。"""
    handler.send_html(render("web_index.html", **_base(handler, active="web", sites=[
        {"key": "runoob", "name": "菜鸟教程", "desc": "150+ 篇技术教程，覆盖 Python / 前端 / 后端 / 数据库 / 运维",
         "icon": "M4 5.5A2.5 2.5 0 0 1 6.5 3H19v15H6.5A2.5 2.5 0 0 0 4 20.5z"},
        {"key": "vbird", "name": "鸟哥私房菜", "desc": "Linux 基础、服务器架设、环工应用，79 篇长文",
         "icon": "M4 7h16M4 12h16M4 17h10"},
    ])))


def site_index(handler, site: str) -> None:
    """站点目录页。"""
    result = webproxy.index_page(site)
    if not result["ok"]:
        handler.send_html(_error_page(site, result.get("error", "抓取失败")), 502)
        return
    html = _apply_theme(result["html"], _theme_attr(handler))
    handler._send(200, html.encode("utf-8"),
                  "text/html; charset=utf-8", {"Cache-Control": "no-store"})


def page(handler, site: str, path: str) -> None:
    """正文页或静态资源。`path` 是站内路径（可含 query）。

    ⚠️ 必须先判断**是不是资源**。图片 / 字体 / CSS 请求如果走正文管线，
    会被当 HTML 解析并返回一个几千字节的网页 —— 浏览器显示「图片加载失败」
    或者「图片位置显示的是网页」。这个坑在真机上很难发现，因为布局看起来正常。
    """
    # path 里可能带 query（`/web/runoob/xxx.html?a=1` 被路由拆开了）
    query = handler.query
    real_path = path
    if query:
        from urllib.parse import urlencode

        flat = {k: v[0] for k, v in query.items() if v}
        if flat:
            real_path = f"{path}?{urlencode(flat)}"

    asset = webproxy.fetch_asset(site, real_path)
    if asset is not None:
        data, ctype = asset
        handler._send(200, data, ctype,
                      {"Cache-Control": "public, max-age=86400"})
        return

    result = webproxy.fetch_page(site, real_path)
    if not result["ok"]:
        handler.send_html(_error_page(site, result.get("error", "抓取失败")), 502)
        return
    html = _apply_theme(result["html"], _theme_attr(handler))
    handler._send(200, html.encode("utf-8"),
                  "text/html; charset=utf-8", {"Cache-Control": "no-store"})


def _error_page(site: str, message: str) -> str:
    """抓取失败时的提示页。

    不暴露内部异常细节（没有栈、没有 IP），但要说清「是网络问题不是 App 坏了」，
    并给出「已缓存的内容仍可看」这个出路。
    """
    from markupsafe import escape

    name = {"runoob": "菜鸟教程", "vbird": "鸟哥私房菜"}.get(site, site)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{escape(name)} · 无法访问</title>
<style>
:root {{ --bg:#0F1115; --card:#1B1F27; --border:#262B35; --text:#E6E8EC;
        --dim:#8B93A1; --accent:#6C8CFF; --warn:#D29922; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; padding:48px 24px; background:var(--bg); color:var(--text);
  font-family:-apple-system,"PingFang SC","Noto Sans CJK SC",sans-serif;
  font-size:16px; line-height:1.7; }}
.box {{ background:var(--card); border:1px solid var(--border);
        border-radius:12px; padding:24px; max-width:520px; margin:0 auto; }}
h1 {{ font-size:19px; margin:0 0 12px; font-weight:600; }}
p {{ margin:10px 0; color:var(--dim); }}
code {{ background:var(--bg); border:1px solid var(--border); border-radius:4px;
        padding:2px 6px; font-size:14px; color:var(--warn);
        word-break:break-all; display:inline-block; }}
a {{ display:block; margin-top:20px; padding:12px; text-align:center;
     background:rgba(108,140,255,.14); border:1px solid rgba(108,140,255,.3);
     border-radius:8px; color:var(--accent); text-decoration:none;
     font-size:15px; }}
</style>
</head>
<body>
<div class="box">
  <h1>{escape(name)} 暂时无法访问</h1>
  <p>需要联网才能加载这个站点的内容。请检查网络后重试。</p>
  <p><code>{escape(message)[:200]}</code></p>
  <p>已经看过的页面仍然可以打开（本地有缓存）。</p>
  <a href="/web/{escape(site)}">返回目录</a>
</div>
</body>
</html>"""
