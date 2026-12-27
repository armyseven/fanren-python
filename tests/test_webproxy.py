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
