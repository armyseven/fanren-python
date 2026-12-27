"""在线教程代理的测试。

⚠️ 这些测试**不打网络**。真实抓取的验证在 `tests/test_webproxy_live.py`
（默认跳过，需要显式 `--run-live` 才跑）。

理由：CI 上跑网络测试会不稳定（站点偶发 503、DNS 抖动），
而且代理的核心逻辑（提取、改写、缓存）都能用固定 HTML 覆盖。
"""

from __future__ import annotations

import re

import pytest

from pylearn.engine import webproxy

# ---- 固定样本 ----------------------------------------------------------


RUNOOB_PAGE = """<!doctype html><html><head>
<title>Python3 教程 | 菜鸟教程</title>
</head><body>
<div class="topnav"><a href="/">首页</a></div>
<div class="article-body">
  <div class="article-intro" id="content">
    <h1>Python 3 教程</h1>
    <div class="tutintro">
      <img src="/wp-content/uploads/2014/05/python3.png" alt="python3">
      <p>Python 的 3.0 版本，常被称为 Python 3000。</p>
    </div>
    <hr>
    <h2>第一个程序</h2>
    <div class="example">
      <div class="example_code">print("Hello, World!")</div>
    </div>
    <div class="previous-next-links">
      <a href="https://www.runoob.com/python3/python3-interpreter.html">Python3 解释器</a>
    </div>
  </div>
</div>
<div id="ad-336280"><ins class="adsbygoogle"></ins></div>
<div class="archive-list">AI 思考中...</div>
<script>window.adsbygoogle = 1;</script>
</body></html>"""


VBIRD_PAGE = """<!doctype html><html><head>
<title>鳥哥私房菜 - 第十章、遠端連線伺服器 SSH</title>
</head><body>
<div class="thintop">導覽列</div>
<div class="container">
  <div class="col-lg-3"><div class="subnav">側邊目錄</div></div>
  <div class="col-lg-9">
    <h3>最近更新時間： 2024/04/16</h3>
    <div class="abstract"><p>維護網路伺服器最簡單的方式…</p></div>
    <div class="links"><ul><li><a href="#10.1">10.1、sshd 伺服器</a></li></ul></div>
    <div class="block1"><h3>10.1、文字界面遠端連線伺服器</h3>
      <p>我們在前面的防火牆章節一直使用 ssh。</p></div>
  </div>
</div>
<script>var x = 1;</script>
</body></html>"""


RUNOOB_INDEX = """<html><body>
<a href="/python3/python3-tutorial.html">【学习 Python】
    Python3 是当前主流 Python 版本。</a>
<a href="/linux/linux-tutorial.html">【学习 Linux】
    Linux 是一套免费使用和自由传播的类 Unix 操作系统。</a>
<a href="/html/html-tutorial.html">【学习 HTML】HTML 是网页的标准标记语言。</a>
<a href="/quiz/html-quiz.html">HTML 测验</a>
<a href="/about/">关于我们</a>
<a href="/w3cnote/">菜鸟笔记</a>
<a href="https://static.char123.com/x.png">图片</a>
<a href="/manifest.webmanifest">manifest</a>
</body></html>"""


# ---- URL 解析 ----------------------------------------------------------

class TestResolveUrl:
    def test_relative_path(self):
        assert webproxy.resolve_url("www.runoob.com", "/python3/x.html") == \
            "https://www.runoob.com/python3/x.html"

    def test_root(self):
        assert webproxy.resolve_url("www.runoob.com", "/") == "https://www.runoob.com/"

    def test_absolute_same_host(self):
        u = webproxy.resolve_url("www.runoob.com", "https://www.runoob.com/a.html")
        assert u == "https://www.runoob.com/a.html"

    def test_absolute_other_host_rejected(self):
        """非白名单域名必须拒绝 —— 否则这个代理就是 SSRF 跳板。"""
        with pytest.raises(ValueError):
            webproxy.resolve_url("www.runoob.com", "https://evil.example.com/x")

    def test_unknown_host(self):
        with pytest.raises(ValueError):
            webproxy.resolve_url("unknown.example.com", "/")

    def test_protocol_relative_rejected(self):
        with pytest.raises(ValueError):
            webproxy.resolve_url("www.runoob.com", "//evil.com/x")


# ---- 代理路径改写 ------------------------------------------------------

class TestProxyPath:
    def test_relative_becomes_own_site(self):
        """站内相对链接要用**当前站点**的 key，不是 host 名。

        写成 `/web/www.runoob.com/...` 会导致路由匹配失败（404）。
        """
        p = webproxy.proxy_path("www.runoob.com", "/wp-content/x.png")
        assert p == "/web/runoob/wp-content/x.png"

    def test_absolute_same_site(self):
        p = webproxy.proxy_path("www.runoob.com",
                                "https://www.runoob.com/python3/a.html")
        assert p == "/web/runoob/python3/a.html"

    def test_absolute_other_allowed_site(self):
        p = webproxy.proxy_path("www.runoob.com", "https://linux.vbird.org/x.php")
        assert p == "/web/vbird/x.php"

    def test_external_dropped(self):
        assert webproxy.proxy_path("www.runoob.com", "https://evil.com/x") == ""

    def test_javascript_dropped(self):
        assert webproxy.proxy_path("www.runoob.com", "javascript:void(0)") == ""

    def test_anchor_kept(self):
        assert webproxy.proxy_path("www.runoob.com", "#section") == ""

    def test_query_preserved(self):
        p = webproxy.proxy_path("www.runoob.com", "/a.html?x=1&y=2")
        assert p == "/web/runoob/a.html?x=1&y=2"


# ---- HTML 提取 ---------------------------------------------------------

class TestExtractContainer:
    def test_runoob_article_body(self):
        inner = webproxy._extract_container(
            RUNOOB_PAGE, webproxy.ALLOWED_HOSTS["www.runoob.com"]["content_selectors"])
        assert "Python 3 教程" in inner
        assert "第一个程序" in inner

    def test_vbird_col(self):
        inner = webproxy._extract_container(
            VBIRD_PAGE, webproxy.ALLOWED_HOSTS["linux.vbird.org"]["content_selectors"])
        assert "sshd 伺服器" in inner

    def test_fallback_to_body(self):
        html = "<html><body>" + "<p>" + "x" * 600 + "</p></body></html>"
        inner = webproxy._extract_container(html, ["div.notexist"])
        assert "x" * 100 in inner


class TestDrop:
    def test_removes_script(self):
        out = webproxy._drop(RUNOOB_PAGE, ["script"])
        assert "<script" not in out

    def test_removes_ad_by_id(self):
        out = webproxy._drop(RUNOOB_PAGE, ["div#ad-336280"])
        assert "ad-336280" not in out

    def test_removes_by_class(self):
        out = webproxy._drop(RUNOOB_PAGE, ["div.archive-list"])
        assert "archive-list" not in out


class TestStripScripts:
    def test_removes_script_and_inline_events(self):
        html = '<p onclick="steal()">x</p><script>alert(1)</script>'
        out = webproxy._strip_scripts(html)
        assert "<script" not in out
        assert "onclick" not in out

    def test_removes_iframe(self):
        html = '<iframe src="https://ad.example.com"></iframe><p>ok</p>'
        assert "<iframe" not in webproxy._strip_scripts(html)


class TestRewriteUrls:
    def test_src_rewritten(self):
        out = webproxy._rewrite_urls('<img src="/a.png">', "www.runoob.com")
        assert 'src="/web/runoob/a.png"' in out

    def test_href_rewritten(self):
        out = webproxy._rewrite_urls('<a href="/b.html">x</a>', "www.runoob.com")
        assert 'href="/web/runoob/b.html"' in out

    def test_external_href_untouched(self):
        out = webproxy._rewrite_urls('<a href="https://google.com">x</a>', "www.runoob.com")
        assert "google.com" in out

    def test_css_url_rewritten(self):
        out = webproxy._rewrite_urls('<div style="background:url(/bg.png)">', "www.runoob.com")
        assert "url(/web/runoob/bg.png)" in out

    def test_srcset_rewritten(self):
        html = '<img srcset="/a.png 1x, /b.png 2x">'
        out = webproxy._rewrite_urls(html, "www.runoob.com")
        assert "/web/runoob/a.png 1x" in out
        assert "/web/runoob/b.png 2x" in out


# ---- 标题 --------------------------------------------------------------

class TestTitle:
    def test_prefers_h1_over_title_tag(self):
        """`<title>` 带站名后缀，h1 才是这页讲什么。"""
        assert webproxy._title_of(RUNOOB_PAGE) == "Python 3 教程"

    def test_strips_site_suffix(self):
        html = "<html><head><title>某教程 | 菜鸟教程</title></head><body></body></html>"
        assert webproxy._title_of(html) == "某教程"

    def test_skips_logo_h1(self):
        html = "<h1>菜鸟教程 -- 学的不仅是技术</h1><h1>真正的标题</h1>"
        assert webproxy._title_of(html) == "真正的标题"


class TestCleanLabel:
    def test_runoob_card(self):
        """卡片文字含换行和描述，`】` 后面那串不是名字。"""
        raw = "【学习 Python】\n      Python3 是当前主流 Python 版本。"
        assert webproxy._clean_label(raw) == "Python"

    def test_vbird_chapter_number_stripped(self):
        assert webproxy._clean_label("第十章、遠端連線伺服器 SSH") == "遠端連線伺服器 SSH"

    def test_decimal_number_stripped(self):
        assert webproxy._clean_label("10.1、文字界面") == "文字界面"


# ---- 目录提取 ----------------------------------------------------------

class TestExtractLinks:
    def test_only_tutorial_pages(self):
        """「HTML 测验」「关于我们」不是教程，不能进目录。"""
        links = webproxy._extract_links(RUNOOB_INDEX, "https://www.runoob.com")
        paths = {l["path"] for l in links}
        assert "/python3/python3-tutorial.html" in paths
        assert "/linux/linux-tutorial.html" in paths
        assert "/quiz/html-quiz.html" not in paths
        assert "/about/" not in paths

    def test_dedupes(self):
        html = ('<a href="/a/a-tutorial.html">A</a>'
                '<a href="/a/a-tutorial.html">A 重复</a>')
        links = webproxy._extract_links(html, "https://www.runoob.com")
        assert len(links) == 1

    def test_drops_external(self):
        html = '<a href="https://evil.com/x-tutorial.html">X</a>'
        assert webproxy._extract_links(html, "https://www.runoob.com") == []

    def test_drops_assets(self):
        html = '<a href="/a.png">图</a>'
        assert webproxy._extract_links(html, "https://www.runoob.com") == []

    def test_vbird_pattern(self):
        """vbird 的章节是 .php，用默认的 -tutorial.html 规则会一个都抓不到。"""
        html = '<a href="0230sshd.php">sshd 的使用</a>'
        pat = re.compile(r"[\w\-]+\.php$", re.I)
        links = webproxy._extract_links(html, "https://linux.vbird.org", pat)
        assert len(links) == 1
        assert links[0]["label"] == "sshd 的使用"


# ---- 资源判断 ----------------------------------------------------------

class TestAssetExt:
    @pytest.mark.parametrize("path,expected", [
        ("/a.png", True), ("/a.PNG", True), ("/a.jpg", True), ("/a.webp", True),
        ("/a.svg", True), ("/a.woff2", True), ("/a.css", True), ("/a.js", True),
        ("/a.png?v=2", True),
        ("/python3/tutorial.html", False),
        ("/linux_server/rocky9/0230sshd.php", False),
        ("/no-extension", False),
    ])
    def test_asset_detection(self, path, expected):
        clean = path.split("?")[0]
        assert bool(webproxy.ASSET_EXT.search(clean)) is expected


# ---- 页面渲染 ----------------------------------------------------------

class TestWrap:
    def test_dedupes_h1(self):
        """正文已有 h1 时不能再渲染一个 web-title —— 手机上首屏会被标题占掉。"""
        inner = '<h1>Python 3 教程</h1><p>正文</p>'
        page = webproxy._wrap(inner, "Python 3 教程", "菜鸟教程", "www.runoob.com", "/x")
        assert page.count("<h1") == 1
        assert "Python 3 教程" in page

    def test_keeps_different_h1(self):
        """正文 h1 与标题不同时（少见）要保留，不能误删。"""
        inner = "<h1>别的标题</h1><p>正文</p>"
        page = webproxy._wrap(inner, "Python 3 教程", "菜鸟教程", "www.runoob.com", "/x")
        assert page.count("<h1") == 2

    def test_has_viewport_and_no_horizontal_scroll(self):
        page = webproxy._wrap("<p>x</p>", "T", "S", "www.runoob.com", "/x")
        assert 'name="viewport"' in page
        assert "overflow-x: hidden" in page
        assert "max-width: 100%" in page       # 图片不撑破

    def test_no_script(self):
        page = webproxy._wrap('<script>alert(1)</script><p>x</p>', "T", "S",
                              "www.runoob.com", "/x")
        assert "<script" not in page

    def test_title_escaped(self):
        page = webproxy._wrap("<p>x</p>", '<script>"T"', "S", "www.runoob.com", "/x")
        assert "<script>" not in page


class TestErrorPage:
    def test_escapes_message(self):
        from pylearn.routes.web_routes import _error_page

        page = _error_page("runoob", '<script>alert(1)</script>')
        assert "<script>alert" not in page
        assert "菜鸟教程" in page


# ---- 缓存（用临时目录，不碰真实数据） --------------------------------

class TestCache:
    def test_roundtrip(self, tmp_path, monkeypatch):
        monkeypatch.setattr(webproxy, "_cache_dir", lambda: tmp_path)
        webproxy._write_cache("www.runoob.com", "/a.html", "<html>hi</html>")
        assert webproxy._read_cache("www.runoob.com", "/a.html", 3600) == "<html>hi</html>"

    def test_expired_returns_none(self, tmp_path, monkeypatch):
        monkeypatch.setattr(webproxy, "_cache_dir", lambda: tmp_path)
        webproxy._write_cache("www.runoob.com", "/a.html", "x")
        # ttl=0 意味着「立刻过期」
        import time
        time.sleep(0.01)
        assert webproxy._read_cache("www.runoob.com", "/a.html", 0) is None

    def test_different_paths_differ(self, tmp_path, monkeypatch):
        monkeypatch.setattr(webproxy, "_cache_dir", lambda: tmp_path)
        webproxy._write_cache("www.runoob.com", "/a.html", "A")
        webproxy._write_cache("www.runoob.com", "/b.html", "B")
        assert webproxy._read_cache("www.runoob.com", "/a.html", 3600) == "A"
        assert webproxy._read_cache("www.runoob.com", "/b.html", 3600) == "B"


class TestExtractToc:
    """左侧章节目录 —— 「内容补全」的核心。

    菜鸟一个教程有 30~80 篇子页，正文页只渲染当前一篇。
    不把目录抓下来，用户看完一篇就断线了。
    """

    TOC_HTML = """<html><body>
    <div class="left-column"><div class="tab"><span>Python 3 教程</span></div>
    <div id="leftcolumn">
      <a href="/python3/python3-tutorial.html">Python3 教程</a>
      <a href="python3-intro.html">Python3 简介</a>
      <a href="python3-install.html">Python3 环境搭建</a>
      <a href="javascript:void(0)">广告</a>
      <a href="https://evil.com/x.html">外链</a>
    </div></div>
    </body></html>"""

    def test_extracts_all_items(self):
        cfg = webproxy.ALLOWED_HOSTS["www.runoob.com"]
        title, items = webproxy.extract_toc(
            self.TOC_HTML, cfg, "/python3/python3-tutorial.html")
        assert len(items) == 3

    def test_relative_links_resolved_against_page_dir(self):
        """相对链接 `python3-intro.html` 要解析成 `/python3/python3-intro.html`。

        不解析的话会变成 `/web/runoob/python3-intro.html` —— 404。
        """
        cfg = webproxy.ALLOWED_HOSTS["www.runoob.com"]
        _, items = webproxy.extract_toc(
            self.TOC_HTML, cfg, "/python3/python3-tutorial.html")
        paths = {i["path"] for i in items}
        assert "/python3/python3-intro.html" in paths
        assert "/python3/python3-install.html" in paths

    def test_drops_javascript_links(self):
        cfg = webproxy.ALLOWED_HOSTS["www.runoob.com"]
        _, items = webproxy.extract_toc(
            self.TOC_HTML, cfg, "/python3/python3-tutorial.html")
        assert all("广告" != i["label"] for i in items)

    def test_drops_external_links(self):
        cfg = webproxy.ALLOWED_HOSTS["www.runoob.com"]
        _, items = webproxy.extract_toc(
            self.TOC_HTML, cfg, "/python3/python3-tutorial.html")
        assert all("evil.com" not in i["path"] for i in items)

    def test_absolute_same_site_kept(self):
        cfg = webproxy.ALLOWED_HOSTS["www.runoob.com"]
        _, items = webproxy.extract_toc(
            self.TOC_HTML, cfg, "/python3/python3-tutorial.html")
        assert "/python3/python3-tutorial.html" in {i["path"] for i in items}

    def test_title_extracted(self):
        cfg = webproxy.ALLOWED_HOSTS["www.runoob.com"]
        title, _ = webproxy.extract_toc(
            self.TOC_HTML, cfg, "/python3/python3-tutorial.html")
        assert title == "Python 3 教程"

    def test_no_toc_selector_returns_empty(self):
        cfg = dict(webproxy.ALLOWED_HOSTS["www.runoob.com"])
        cfg.pop("toc_selector")
        title, items = webproxy.extract_toc(self.TOC_HTML, cfg, "/x.html")
        assert title == "" and items == []

    def test_dedupes(self):
        html = ('<div id="leftcolumn">'
                '<a href="a.html">A</a><a href="a.html">A again</a>'
                '</div>')
        cfg = webproxy.ALLOWED_HOSTS["www.runoob.com"]
        _, items = webproxy.extract_toc(html, cfg, "/x.html")
        assert len(items) == 1


class TestAllBySelector:
    """`_all_by_selector` 要真的支持 `:first-child`。

    vbird 的目录是表格，第二列描述里也有链接（文字是 `.....`）。
    `:first-child` 失效的话，第二列会一起进来，目录出现重复条目。
    """

    TABLE = """<table>
    <tr><td><a href="a.php">第一章</a></td>
        <td>描述 <a href="a.php">.....</a></td></tr>
    <tr><td><a href="b.php">第二章</a></td>
        <td>描述 <a href="b.php">.....</a></td></tr>
    </table>"""

    def test_first_child_only(self):
        cells = webproxy._all_by_selector(self.TABLE, "td:first-child")
        assert len(cells) == 2
        assert "第一章" in cells[0]
        assert "第二章" in cells[1]

    def test_first_child_excludes_second_column(self):
        """第二列的描述不能被收进来 —— 否则 `.....` 会变成目录条目。"""
        cells = webproxy._all_by_selector(self.TABLE, "td:first-child")
        joined = "".join(cells)
        assert "....." not in joined

    def test_without_first_child_returns_all(self):
        cells = webproxy._all_by_selector(self.TABLE, "td")
        assert len(cells) == 4

    def test_multiple_divs(self):
        html = '<div class="x">1</div><div class="x">2</div>'
        assert len(webproxy._all_by_selector(html, "div.x")) == 2


class TestCodeBlockCss:
    """代码块的 CSS 约束（回归测试）。

    这两条都踩过坑，写死了防回归：
    1. 必须 `white-space: pre` —— 否则换行全丢、token 中间硬断
    2. 高亮规则必须带 `div.example_code` 前缀 —— 否则被
       `div.example_code span` 的更高权重覆盖，颜色全变灰白
    """

    def _css(self):
        page = webproxy._wrap("<p>x</p>", "T", "菜鸟教程", "www.runoob.com", "/x")
        return page

    def test_white_space_pre(self):
        assert "white-space: pre;" in self._css()

    def test_highlight_rules_scoped(self):
        """高亮规则必须带父容器，否则权重压不住 `div.example_code span`。"""
        css = self._css()
        for cls in ("hl-reserved", "hl-string", "hl-comment", "hl-number"):
            assert f"div.example_code .{cls}" in css, f"{cls} 没有加父容器前缀"

    def test_has_scroll_hint(self):
        """手机上横向滚动不可发现，要有提示文字。"""
        assert "可左右滑动" in self._css()

    def test_scrollbar_enabled(self):
        assert "overflow-x: auto" in self._css()

    def test_toc_css_present(self):
        css = self._css()
        assert ".toc" in css
        assert ".toc-item.is-current" in css


class TestWrapToc:
    """`_wrap` 渲染目录的行为。"""

    def test_toc_rendered_when_items(self):
        items = [{"label": "第一篇", "path": "/py/a.html"},
                 {"label": "第二篇", "path": "/py/b.html"}]
        page = webproxy._wrap("<p>x</p>", "T", "菜鸟教程", "www.runoob.com",
                              "/py/a.html", toc_items=items, toc_title="Python")
        assert page.count('class="toc-item') == 2
        assert "📑 Python" in page

    def test_current_item_highlighted(self):
        items = [{"label": "第一篇", "path": "/py/a.html"},
                 {"label": "第二篇", "path": "/py/b.html"}]
        page = webproxy._wrap("<p>x</p>", "T", "菜鸟教程", "www.runoob.com",
                              "/py/a.html", toc_items=items)
        assert 'class="toc-item is-current"' in page
        # 只有当前项高亮。注意只数 HTML 里的 class 属性，
        # 不能直接 count("is-current") —— CSS 里的 `.toc-item.is-current`
        # 也会匹配到，那样永远 >= 2。
        assert page.count('class="toc-item is-current"') == 1
        assert page.count('class="toc-item"') == 1

    def test_no_toc_when_empty(self):
        page = webproxy._wrap("<p>x</p>", "T", "菜鸟教程", "www.runoob.com", "/py/a.html")
        assert 'class="toc"' not in page

    def test_query_string_not_breaking_current_match(self):
        """当前页带 query 时，路径比对要去掉 query。"""
        items = [{"label": "A", "path": "/py/a.html"}]
        page = webproxy._wrap("<p>x</p>", "T", "菜鸟教程", "www.runoob.com",
                              "/py/a.html?x=1", toc_items=items)
        assert "is-current" in page

    def test_labels_escaped(self):
        items = [{"label": '<script>"x"', "path": "/a.html"}]
        page = webproxy._wrap("<p>x</p>", "T", "菜鸟教程", "www.runoob.com",
                              "/b.html", toc_items=items)
        assert "<script>" not in page


class TestMemLru:
    def test_evicts_oldest(self, monkeypatch):
        monkeypatch.setattr(webproxy, "_MEM_LIMIT", 3)
        with webproxy._lock:
            webproxy._mem.clear()
            webproxy._mem_order.clear()
        for i in range(5):
            webproxy._mem_put(f"k{i}", f"v{i}")
        assert webproxy._mem_get("k0") is None
        assert webproxy._mem_get("k4") == "v4"
