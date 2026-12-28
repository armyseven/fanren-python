"""外部教程站点的服务端代理（菜鸟教程 / 鸟哥私房菜）。

## 为什么要在服务端代理，而不是 WebView 直接打开

1. **适配 App 界面**。两个站点都是桌面宽度设计：runoob 有左右广告栏和多列
   布局，vbird 是 Bootstrap 双栏（侧边目录 + 正文）。直接塞进手机 WebView 要
   横向滚动、字被压到 11px。代理可以把页面重排成单列、套用 App 的字体和配色。

2. **绕开反爬和 CSP**。runoob 有广告脚本和 Anubis 类的机器人拦截；vbird 加载
   Google Fonts。在原生层抓取并改写 HTML，能把这些一律去掉，只做「取正文」。

3. **离线也能进目录**。教程目录（runoob 首页 166 个教程、vbird 的章节树）在
   首次抓取后缓存到本地，没网时至少能看目录和已缓存过的页面。

## 只取内容，不改写事实

代理只做三件事：抓 HTML、提取正文容器、把资源地址改写成走代理的相对路径。
**不翻译、不总结、不生成任何内容** —— 页面上是什么就显示什么，
避免「AI 改写教程」造成的失真。

## 缓存

- 磁盘缓存：`data/webcache/<host>/<sha1(path)>.html`
- 内存 LRU：避免同一次会话里反复读盘
- 目录（各站的教程索引）缓存时间更长（7 天），正文页 1 天

## 安全

- 只允许 `ALLOWED_HOSTS` 里的域名，其余一律拒绝（防 SSRF）
- 不代理 `javascript:` / `data:` / `mailto:` 之外的危险协议
- 响应体大小上限 5MB，超时 12 秒
"""

from __future__ import annotations

import hashlib
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from html import unescape

# ---- 跟随 App 主题（四套一键替换） --------------------------------------
# 教程页是独立 HTML 文档，读不到 app.css。web_routes 会按当前主题的 Cookie
# 在 <html> 上写 data-theme，这里只提供纯 CSS 变量覆盖 —— 绝不注入脚本。
THEME_CSS = """<style>
html[data-theme="light"] { --bg:#F5F1F8; --card:#EDE7F4; --border:#DED6E8;
  --text:#241A2E; --dim:#6A5D77; --accent:#C25A1B;
  --tok-com:#7A746A; --tok-text:#2B2721; }
html[data-theme="celadon"] { --bg:#0C1411; --card:#1A2A22; --border:#2A3A32;
  --text:#E4EDE7; --dim:#96A99E; --accent:#79CBA7;
  --tok-com:#5D7066; --tok-text:#D2DDD6; }
html[data-theme="indigo"] { --bg:#0B0E18; --card:#1B2233; --border:#2B3346;
  --text:#E6E9F2; --dim:#9AA3B8; --accent:#9CB4FF;
  --tok-com:#66708A; --tok-text:#D3DAE8; }
html[data-theme="graphite"] { --bg:#0B0B0C; --card:#1D1E21; --border:#303236;
  --text:#F2F3F4; --dim:#A8ACB2; --accent:#E8EAEE;
  --tok-com:#6B6F76; --tok-text:#DEE0E3; }
</style>"""

# ---- 站点配置 ----------------------------------------------------------

#: 允许代理的站点。**新增站点必须加在这里**，不要放开通配 ——
#: 否则这个代理就变成了一个任意的 SSRF 跳板。
ALLOWED_HOSTS: dict[str, dict] = {
    "www.runoob.com": {
        "key": "runoob",
        "name": "菜鸟教程",
        "home": "/",
        "base": "https://www.runoob.com",
        "charset": "utf-8",
        # 正文容器：优先 article-body，其次 #content
        "content_selectors": ["div.article-body", "div#content"],
        # ⚠️ 左侧章节目录（`div#leftcolumn`）。这是**内容补全**的关键：
        # 一个教程有 30-80 篇子页，正文页只显示当前这一篇。
        # 不把目录抓下来，用户看完一篇就不知道还有哪些。
        # runoob 的目录链接是相对路径（`python3-intro.html`），
        # 必须用当前页所在目录做基准解析 —— 见 `extract_toc`。
        "toc_selector": "div#leftcolumn",
        "toc_title_selector": "div.left-column div.tab span",
        "drop_selectors": [
            "div.respond", "div#ad-336280", "div.responsive_ad1",
            "div.archive-list", "ins.adsbygoogle", "script",
            "div.sidebar-box", "div#rightcolumn", "div#footer",
            "div.topnav", "div.navlogo", "div.navlist",
            # runoob 的广告位命名很杂，按前缀通配
            "div#ad-300x250", "div#ad-728x90", "div#ad-970x250",
            "div.ad", "div.advertisement", "div.google-ad",
            "div#google_ad", "div.ads", "div.ad-wrap",
            "div#bottom-ad", "div#mobile-ad",
        ],
    },
    "linux.vbird.org": {
        "key": "vbird",
        "name": "鸟哥私房菜",
        "home": "/",
        "base": "https://linux.vbird.org",
        "charset": "utf-8",
        # vbird 的正文在 col-lg-9 col-xl-10 里
        "content_selectors": ["div.col-lg-9", "div.container"],
        "drop_selectors": [
            "script", "style", "nav", "div.thintop", "div.subnav",
            "div.navbar", "div#footer", "div.footer",
        ],
        # ⚠️ vbird 是「分类门户 + 章节页」两层结构，首页本身没有教程列表。
        # 目录要分两步抓：先取首页的分类入口，再逐个抓分类页的章节列表。
        # ⚠️ vbird 的结构是三层：首页 → 分类 → 版本 → 章节。
        # `/linux_basic/` 里只有 `centos7`、`centos5` 这类**版本目录**，
        # 真正的章节在 `/linux_basic/centos7/` 里。所以每个分类要写「深一层」的路径。
        "index_sections": [
            ("linux_basic/centos7", "基礎學習（CentOS 7）"),
            ("linux_basic_train/rockylinux9", "基礎訓練（Rocky 9）"),
            ("linux_server/rocky9", "伺服器架設（Rocky 9）"),
            ("linux_server/centos6", "伺服器架設（CentOS 6）"),
            ("enve", "環工與空品模式"),
        ],
        "section_selector": "div.col-lg-9",
        # vbird 的章节是 0230sshd.php、0210dns.php 这类，不是 -tutorial.html
        "path_pattern": r"[\w\-]+\.php$",
        # ⚠️ vbird 的目录是**表格**，每行两列：
        #   第一列 `<td>` —— 章节名（这才是要的）
        #   第二列 `<td>` —— 章节描述，里面也有指向同一章的链接，
        #                   但文字是 `.....` 这种占位符
        # 不去重的话，目录里会出现「安裝CentOS 7.x」和「.....」两条
        # 指向同一个地址的条目。
        "toc_row_selector": "td:first-child",
        "toc_label_min_len": 3,
    },
}

_USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
)

_TIMEOUT = 12.0
_MAX_BYTES = 5 * 1024 * 1024
_CACHE_TTL_PAGE = 24 * 3600
_CACHE_TTL_INDEX = 7 * 24 * 3600

#: 内存 LRU 的上限（条）。手机上内存紧张，别缓存太多。
_MEM_LIMIT = 40

_lock = threading.Lock()
_mem: dict[str, tuple[float, str]] = {}
_mem_order: list[str] = []


# ---- 缓存 --------------------------------------------------------------

def _cache_dir():
    from pylearn.platform import paths

    d = paths.data_dir() / "webcache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _cache_path(host: str, path: str):
    digest = hashlib.sha1(path.encode("utf-8")).hexdigest()[:32]
    safe = re.sub(r"[^\w\-]", "_", path.strip("/"))[:40]
    return _cache_dir() / host / f"{safe}-{digest}.html"


def _read_cache(host: str, path: str, ttl: int) -> str | None:
    p = _cache_path(host, path)
    try:
        if not p.is_file():
            return None
        if time.time() - p.stat().st_mtime > ttl:
            return None
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _write_cache(host: str, path: str, html: str) -> None:
    try:
        p = _cache_path(host, path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    except OSError:
        pass


def _mem_get(key: str) -> str | None:
    with _lock:
        item = _mem.get(key)
        if item is None:
            return None
        ts, html = item
        if time.time() - ts > _CACHE_TTL_PAGE:
            _mem.pop(key, None)
            return None
        return html


def _mem_put(key: str, html: str) -> None:
    with _lock:
        _mem[key] = (time.time(), html)
        _mem_order.append(key)
        while len(_mem_order) > _MEM_LIMIT:
            old = _mem_order.pop(0)
            _mem.pop(old, None)


# ---- 抓取 --------------------------------------------------------------

def _fetch(url: str) -> tuple[str, str]:
    """抓 URL。返回 (html, 最终 charset)。"""
    req = urllib.request.Request(url, headers={
        "User-Agent": _USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,zh-TW;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
        raw = resp.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raw = raw[:_MAX_BYTES]
        ctype = resp.headers.get("Content-Type", "")

    charset = "utf-8"
    m = re.search(r"charset=([\w\-]+)", ctype, re.I)
    if m:
        charset = m.group(1).lower()
    else:
        head = raw[:2048].decode("ascii", errors="replace")
        m = re.search(r'charset=["\']?([\w\-]+)', head, re.I)
        if m:
            charset = m.group(1).lower()

    try:
        return raw.decode(charset, errors="replace"), charset
    except LookupError:
        return raw.decode("utf-8", errors="replace"), "utf-8"


# ---- URL 处理 ----------------------------------------------------------

def resolve_url(host: str, path: str) -> str:
    """把站内相对路径解析成绝对 URL。拒绝非白名单域名。"""
    cfg = ALLOWED_HOSTS.get(host)
    if cfg is None:
        raise ValueError(f"不支持的站点：{host}")

    path = path.strip()
    if not path or path == "/":
        return cfg["base"] + cfg["home"]

    if path.startswith("http://") or path.startswith("https://"):
        parsed = urllib.parse.urlparse(path)
        if parsed.netloc not in ALLOWED_HOSTS:
            raise ValueError(f"域名不在白名单：{parsed.netloc}")
        return path

    if path.startswith("//"):
        raise ValueError("协议相对 URL 不允许")

    # 站内相对路径
    base_path = cfg["base"]
    if path.startswith("/"):
        return base_path + path
    return base_path + "/" + path


def proxy_path(host: str, url: str | None, page_path: str = "") -> str:
    """把任意 URL 改写成 App 内的代理路径。不能改的就返回空串。

    ⚠️ `page_path` 是**当前页的站内路径**，用来解析相对链接。
    vbird 的正文里全是相对链接（`0240ldap.php`、`../linux_basic/x.php`），
    不解析就会指向错误位置。runoob 的链接大多带前导斜杠，不受影响。
    """
    if not url:
        return ""
    url = url.strip()
    if not url or url.startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
        return ""
    if url.startswith("//"):
        url = "https:" + url

    parsed = urllib.parse.urlparse(url)
    # 当前页所属站点的 key（runoob / vbird），不是 host 名
    own = ALLOWED_HOSTS[host]["key"]

    if not parsed.netloc:
        # 站内相对链接 —— 用当前页所在目录做基准解析。
        #
        # ⚠️ 基准必须是**目录**，不是页面本身。写 `urljoin("/a/b.php", "c.zip")`
        # 会得到 `/a/c.zip`（正确），但写 `urljoin("/a/b.php/", "c.zip")`
        # 会得到 `/a/b.php/c.zip` —— 把页面名当目录了。
        # 判断依据：以 `/` 结尾才算目录；否则取 `rsplit("/", 1)[0] + "/"`。
        if page_path and not url.startswith("/"):
            if page_path.endswith("/"):
                base_dir = page_path
            else:
                base_dir = page_path.rsplit("/", 1)[0] + "/"
            resolved = urllib.parse.urljoin(base_dir, url)
        else:
            resolved = url if url.startswith("/") else "/" + url
        # urljoin 会保留 query/fragment
        rp = urllib.parse.urlparse(resolved)
        out = rp.path or "/"
        if rp.query:
            out += "?" + rp.query
        if rp.fragment:
            out += "#" + rp.fragment
        return f"/web/{own}/{out.lstrip('/')}"

    if parsed.netloc not in ALLOWED_HOSTS:
        return ""
    target = ALLOWED_HOSTS[parsed.netloc]["key"]
    real = parsed.path or "/"
    if parsed.query:
        real += "?" + parsed.query
    if parsed.fragment:
        real += "#" + parsed.fragment
    return f"/web/{target}/{real.lstrip('/')}"


# ---- HTML 提取 ---------------------------------------------------------

_TAG_RE = re.compile(r"<[^>]+>")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


def _extract_container(html: str, selectors: list[str]) -> str:
    """按选择器提取正文容器。返回容器**内部**的 HTML。"""
    for sel in selectors:
        inner = _slice_by_selector(html, sel)
        if inner and len(inner) > 500:
            return inner
    # 都失败：退而求其次，取 <body> 里最长的一段文本密度高的区域
    body = _slice_by_selector(html, "body")
    return body or html


def _slice_by_selector(html: str, selector: str) -> str:
    """极简选择器：支持 `tag`、`tag#id`、`tag.class`。返回内部 HTML。"""
    m = re.match(r"^(\w+)(?:([#.])([\w\-]+))?$", selector)
    if not m:
        return ""
    tag, kind, name = m.group(1), m.group(2), m.group(3)

    attr = ""
    if kind == "#":
        attr = rf'\s+id\s*=\s*["\']{re.escape(name)}["\']'
    elif kind == ".":
        # class 可能有多值，用 \b 边界
        attr = rf'\s+class\s*=\s*["\'][^"\']*\b{re.escape(name)}\b[^"\']*["\']'

    open_re = re.compile(rf"<{tag}\b[^>]*{attr}[^>]*>", re.I)
    start = open_re.search(html)
    if not start:
        return ""

    # 从开始标签处做标签配对，找对应的闭合标签
    depth = 0
    pos = start.start()
    token_re = re.compile(rf"<(/?){tag}\b[^>]*?(/?)>", re.I)
    for tok in token_re.finditer(html, pos):
        closing, selfclose = tok.group(1), tok.group(2)
        if selfclose:
            continue
        if closing:
            depth -= 1
            if depth == 0:
                return html[start.end():tok.start()]
        else:
            depth += 1
    return ""


def _all_by_selector(html: str, selector: str) -> list[str]:
    """返回**所有**匹配容器的内部 HTML（不止第一个）。

    `_slice_by_selector` 只取第一个匹配 —— 提取正文时是对的（页面只有一个
    article-body）。但 vbird 的目录是表格，要取**所有** `td:first-child`。
    """
    m = re.match(r"^(\w+)(?:([#.])([\w\-]+))?(?::first-child)?$", selector)
    if not m:
        return []
    tag, kind, name = m.group(1), m.group(2), m.group(3)
    # ⚠️ `:first-child` 不是普通属性，不能当标签名处理。
    # 忽略它的后果很严重：`td:first-child` 会匹配**所有** td，
    # vbird 目录的第二列（描述，里面有文字为 `.....` 的链接）也会进来，
    # 结果目录里出现重复条目。所以这里要真的按「每行第一个 td」取。
    first_child = ":first-child" in selector

    if kind == "#":
        attr = rf'\s+id\s*=\s*["\']{re.escape(name)}["\']'
    elif kind == ".":
        attr = rf'\s+class\s*=\s*["\'][^"\']*\b{re.escape(name)}\b[^"\']*["\']'
    else:
        attr = ""

    open_re = re.compile(rf"<{tag}\b[^>]*{attr}[^>]*>", re.I)
    token_re = re.compile(rf"<(/?){tag}\b[^>]*?(/?)>", re.I)

    out: list[str] = []
    for start in open_re.finditer(html):
        # 找这个标签所属的父行（`<tr>`），确保只取行内第一个 td
        if first_child and tag == "td":
            row_start = html.rfind("<tr", 0, start.start())
            if row_start >= 0:
                between = html[row_start:start.start()]
                # 这一行里已经出现过 <td> 了 → 不是第一个
                if re.search(r"<td\b", between, re.I):
                    continue

        depth = 0
        for tok in token_re.finditer(html, start.start()):
            closing, selfclose = tok.group(1), tok.group(2)
            if selfclose:
                continue
            if closing:
                depth -= 1
                if depth == 0:
                    out.append(html[start.end():tok.start()])
                    break
            else:
                depth += 1
    return out


def _drop(html: str, selectors: list[str]) -> str:
    """删掉指定选择器的整段（含标签）。"""
    for sel in selectors:
        m = re.match(r"^(\w+)(?:([#.])([\w\-]+))?$", sel)
        if not m:
            continue
        tag, kind, name = m.group(1), m.group(2), m.group(3)
        if kind == "#":
            attr = rf'\s+id\s*=\s*["\']{re.escape(name)}["\']'
        elif kind == ".":
            attr = rf'\s+class\s*=\s*["\'][^"\']*\b{re.escape(name)}\b[^"\']*["\']'
        else:
            attr = ""
        open_re = re.compile(rf"<{tag}\b[^>]*{attr}[^>]*>", re.I)
        while True:
            start = open_re.search(html)
            if not start:
                break
            depth = 0
            end = start.end()
            token_re = re.compile(rf"<(/?){tag}\b[^>]*?(/?)>", re.I)
            for tok in token_re.finditer(html, start.start()):
                closing, selfclose = tok.group(1), tok.group(2)
                if selfclose:
                    continue
                if closing:
                    depth -= 1
                    if depth == 0:
                        end = tok.end()
                        break
                else:
                    depth += 1
            else:
                end = start.end()
            html = html[:start.start()] + html[end:]
    return html


def extract_toc(raw: str, cfg: dict, page_path: str) -> tuple[str, list[dict]]:
    """抓左侧章节目录。返回 (教程名, [{label, path, current}])。

    这是「内容补全」的核心 —— 菜鸟一个教程有 30~80 篇子页，
    正文页只渲染当前一篇。不把目录抓下来，用户看完一篇就断线了。

    目录里的链接是**相对路径**（`python3-intro.html`），必须用当前页所在
    目录做基准。当前页是 `/python3/python3-tutorial.html`，
    基准目录就是 `/python3/`。
    """
    sel = cfg.get("toc_selector")
    if not sel:
        return "", []

    toc_html = _slice_by_selector(raw, sel)
    if not toc_html:
        return "", []

    # 教程名（「Python 3 教程」）
    title = ""
    tsel = cfg.get("toc_title_selector", "")
    if tsel:
        m = re.search(r"<span[^>]*>(.*?)</span>", _slice_by_selector(raw, tsel) or "", re.S)
        if m:
            title = re.sub(r"\s+", " ", unescape(_TAG_RE.sub("", m.group(1)))).strip()
    if not title:
        m = re.search(r'<div class="tab"[^>]*>.*?<span[^>]*>(.*?)</span>', raw, re.S)
        if m:
            title = re.sub(r"\s+", " ", unescape(_TAG_RE.sub("", m.group(1)))).strip()

    # 基准目录
    base_dir = page_path.rsplit("/", 1)[0] + "/" if "/" in page_path else "/"

    items: list[dict] = []
    seen: set[str] = set()
    for m in re.finditer(
            r'<a\b[^>]*href\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>',
            toc_html, re.S | re.I):
        href, text = m.group(1), m.group(2)
        href = unescape(href).strip()
        if not href or href.startswith(("javascript:", "mailto:", "#")):
            continue

        # 绝对 URL 转成站内路径
        if href.startswith("http"):
            p = urllib.parse.urlparse(href)
            if p.netloc != urllib.parse.urlparse(cfg["base"]).netloc:
                continue
            path = p.path or "/"
        elif href.startswith("/"):
            path = href
        else:
            path = urllib.parse.urljoin(base_dir, href)

        path = path.split("#")[0]
        if not path or path in seen:
            continue
        # 跳过非 html 页面
        if re.search(r"\.(css|js|png|jpe?g|gif|svg|ico|zip|pdf)$", path, re.I):
            continue

        label = re.sub(r"\s+", " ", unescape(_TAG_RE.sub("", text))).strip()
        if not label:
            continue

        seen.add(path)
        items.append({"label": label, "path": path})

    return title, items


def _rewrite_urls(html: str, host: str, page_path: str = "") -> str:
    """把 HTML 里的资源/链接地址改成走代理。

    `page_path` 用于解析相对链接 —— 见 `proxy_path` 的说明。
    """

    def repl_attr(m: re.Match) -> str:
        attr, quote, url = m.group(1), m.group(2), m.group(3)
        new = proxy_path(host, unescape(url), page_path)
        if not new:
            # 外部链接 / 无法代理的：原样保留，但去掉 target 以免跳出 App
            return m.group(0)
        return f"{attr}={quote}{new}{quote}"

    # href / src / srcset / data-src
    html = re.sub(
        r'\b(href|src|data-src)\s*=\s*(["\'])([^"\']*)\2',
        repl_attr, html, flags=re.I,
    )

    # srcset 单独处理（逗号分隔的多份候选）
    def repl_srcset(m: re.Match) -> str:
        parts = []
        for chunk in m.group(2).split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            bits = chunk.split()
            new = proxy_path(host, unescape(bits[0]), page_path)
            if new:
                bits[0] = new
            parts.append(" ".join(bits))
        return f'{m.group(1)}="{", ".join(parts)}"'

    html = re.sub(
        r'\b(srcset|data-srcset)\s*=\s*"([^"]*)"',
        repl_srcset, html, flags=re.I,
    )

    # CSS 里的 url(...) —— 背景图等
    html = re.sub(
        r'url\(\s*(["\']?)([^"\')]+)\1\s*\)',
        lambda m: f'url({proxy_path(host, unescape(m.group(2)), page_path) or m.group(2)})',
        html,
    )
    return html


def _strip_scripts(html: str) -> str:
    """去掉脚本和内联事件。代理页面不需要任何 JS —— 我们的外壳已经够用。"""
    html = _COMMENT_RE.sub("", html)
    html = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.S | re.I)
    html = re.sub(r"<noscript\b[^>]*>.*?</noscript>", "", html, flags=re.S | re.I)
    html = re.sub(r"<iframe\b[^>]*>.*?</iframe>", "", html, flags=re.S | re.I)
    html = re.sub(r"<style\b[^>]*>.*?</style>", "", html, flags=re.S | re.I)
    # on* 事件属性
    html = re.sub(r'\son\w+\s*=\s*"[^"]*"', "", html, flags=re.I)
    html = re.sub(r"\son\w+\s*=\s*'[^']*'", "", html, flags=re.I)
    return html


# ---- 对外接口 ----------------------------------------------------------

def fetch_page(host_key: str, path: str) -> dict:
    """抓一页并整理成 App 能直接渲染的结构。

    返回：
        {"ok": True, "title", "site", "host", "path", "html", "cached", "updated"}
        {"ok": False, "error": "..."}
    """
    host = next((h for h, c in ALLOWED_HOSTS.items() if c["key"] == host_key), None)
    if host is None:
        return {"ok": False, "error": "不支持的站点"}

    cfg = ALLOWED_HOSTS[host]
    path = path or cfg["home"]
    if not path.startswith("/"):
        path = "/" + path

    key = f"{host}:{path}"
    cached = _mem_get(key)
    if cached is not None:
        return _result(host, path, cached, True)

    disk = _read_cache(host, path, _CACHE_TTL_PAGE)
    if disk is not None:
        _mem_put(key, disk)
        return _result(host, path, disk, True)

    try:
        url = resolve_url(host, path)
        raw, _charset = _fetch(url)
    except Exception as exc:  # noqa: BLE001
        # 网络失败时，退到过期缓存 —— 有旧内容也比空白强
        stale = _read_cache(host, path, 365 * 24 * 3600)
        if stale:
            return _result(host, path, stale, True)
        return {"ok": False, "error": f"抓取失败：{exc}"}

    inner = _extract_container(raw, cfg["content_selectors"])
    inner = _drop(inner, cfg["drop_selectors"])
    inner = _strip_scripts(inner)
    inner = _rewrite_urls(inner, host, path)

    title = _title_of(raw) or cfg["name"]

    # 左侧章节目录：这是「内容补全」的关键 —— 一个教程几十篇子页，
    # 正文页只显示当前一篇。没有目录，用户看完一篇就不知道还能去哪。
    toc_title, toc_items = extract_toc(raw, cfg, path)
    if toc_title and not title:
        title = toc_title

    page = _wrap(inner, title, cfg["name"], host, path,
                 toc_items=toc_items, toc_title=toc_title)

    _mem_put(key, page)
    _write_cache(host, path, page)
    return _result(host, path, page, False)


def _result(host: str, path: str, page: str, cached: bool) -> dict:
    title = _title_of_page(page)
    return {
        "ok": True, "title": title, "site": ALLOWED_HOSTS[host]["name"],
        "host": ALLOWED_HOSTS[host]["key"], "path": path,
        "html": page, "cached": cached,
    }


def _title_of(raw: str) -> str:
    """取页面标题。

    优先用正文里的第一个 `<h1>` —— 原站的 `<title>` 常常带站名后缀
    （「Python3 教程 | 菜鸟教程」「鳥哥私房菜 - 第十章…」），
    直接显示在手机上又长又重复。h1 才是这页讲什么。
    """
    # 正文 h1（跳过站点头部的 logo h1）
    best = ""
    for m in re.finditer(r"<h1\b[^>]*>(.*?)</h1>", raw, re.S | re.I):
        t = re.sub(r"\s+", " ", unescape(_TAG_RE.sub("", m.group(1)))).strip()
        # 菜鸟的站点 logo 也是 h1，特征是含「菜鸟教程」「学的不仅是技术」
        if t and not re.search(r"菜鸟教程|学的不仅是技术|鳥哥的首頁", t):
            best = t
            break
    if best:
        return best[:120]

    m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I)
    if not m:
        return ""
    t = re.sub(r"\s+", " ", unescape(_TAG_RE.sub("", m.group(1)))).strip()
    # 去掉常见的站名后缀：A | B、A - B、A_ B
    t = re.split(r"\s*[|\-–—_]\s*(?:菜鸟教程|鳥哥私房菜|鸟哥私房菜)\s*$", t)[0]
    return t.strip()[:120]


def _norm(s: str) -> str:
    """比较标题时归一化：去空白、去全半角差异。"""
    return re.sub(r"[\s\u3000]+", "", s).lower()


def _title_of_page(page: str) -> str:
    m = re.search(r'<h1 class="web-title">(.*?)</h1>', page, re.S)
    return unescape(_TAG_RE.sub("", m.group(1))).strip() if m else ""


def _wrap(inner: str, title: str, site: str, host: str, path: str,
          toc_items: list[dict] | None = None, toc_title: str = "") -> str:
    """把正文包成完整页面。

    ⚠️ 这个页面是**嵌在 App 的 WebView 里的独立文档**，不继承 app.css。
    所以样式要内联写在这里，且必须和 app.css 的深色主题一致 ——
    否则用户点进教程会看到一块刺眼的白。

    字号用 rem 不生效（独立文档的根 font-size 是浏览器默认 16px），
    所以这里直接写 px，但**跟随用户设置**：`?fs=` 参数传进来。
    """
    # 纵深防御：`_strip_scripts` 在调用链上游已经跑过，但 `_wrap` 是最终的
    # 渲染出口 —— 万一以后有人绕过上游直接调它，脚本会直接进页面。
    # 这里再过滤一次，成本可以忽略。
    inner = _strip_scripts(inner)

    # ⚠️ 正文里已经有 <h1> 了（runoob 的 `article-intro` 第一个就是标题）。
    # 模板再渲染一个 `.web-title` 就重复了 —— 手机上首屏 1/3 都被标题占掉。
    # 所以：**正文第一个 h1 与 web-title 相同**时，删掉正文那个 h1。
    first_h1 = re.search(r"<h1\b[^>]*>(.*?)</h1>", inner, re.S | re.I)
    if first_h1:
        h1_text = re.sub(r"\s+", " ", unescape(_TAG_RE.sub("", first_h1.group(1)))).strip()
        if h1_text and _norm(h1_text) == _norm(title):
            inner = inner[:first_h1.start()] + inner[first_h1.end():]

    # ── 章节目录 ──────────────────────────────────────────────
    # 折叠式：默认收起（手机上正文优先），点一下展开。
    # 当前页高亮，点其他项跳转。
    toc_html = ""
    if toc_items:
        host_key = ALLOWED_HOSTS[host]["key"]
        cur = path.split("?")[0]
        rows = []
        for it in toc_items:
            is_cur = it["path"] == cur
            cls = "toc-item is-current" if is_cur else "toc-item"
            safe_label = it["label"].replace("&", "&amp;").replace("<", "&lt;")
            rows.append(
                f'<a class="{cls}" href="/web/{host_key}/{it["path"].lstrip("/")}">'
                f'<span>{safe_label}</span></a>'
            )
        safe_toc_title = (toc_title or title).replace("&", "&amp;").replace("<", "&lt;")
        toc_html = f"""
<details class="toc" ontoggle="this.classList.toggle('open', this.open)">
  <summary class="toc-head">
    <span class="toc-title">📑 {safe_toc_title}</span>
    <span class="toc-count">{len(toc_items)} 篇</span>
    <svg class="toc-caret" viewBox="0 0 24 24" fill="none" stroke="currentColor"
         stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M6 9l6 6 6-6"/>
    </svg>
  </summary>
  <nav class="toc-list">
    {"".join(rows)}
  </nav>
</details>"""

    safe_title = title.replace("&", "&amp;").replace("<", "&lt;")
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{safe_title}</title>
{THEME_CSS}
<style>
:root {{
  --bg: #0C0812; --card: #1D1429; --border: #392A4E;
  --text: #F6F1FB; --dim: #B9ADD0; --accent: #FF9E57;
  --tok-kw: #C99AD9; --tok-str: #A3C98B; --tok-com: #66635E; --tok-num: #D8A86E;
}}
* {{ box-sizing: border-box; }}
html {{ -webkit-text-size-adjust: 100%; }}
body {{
  margin: 0; padding: 0 16px 96px;
  background: var(--bg); color: var(--text);
  font-family: -apple-system, "PingFang SC", "Noto Sans CJK SC",
               "Source Han Sans SC", "Microsoft YaHei UI", sans-serif;
  font-size: 16px; line-height: 1.75;
  word-wrap: break-word; overflow-wrap: anywhere;
}}
/* 手机端禁止横向滚动：代码块自己滚 */
body {{ overflow-x: hidden; }}

.web-head {{
  position: sticky; top: 0; z-index: 10;
  margin: 0 -16px 20px; padding: 12px 16px;
  background: rgba(15,17,21,.92);
  -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--border);
  font-size: 13px; color: var(--dim);
}}
.web-head b {{ color: var(--text); font-weight: 600; }}
.web-title {{
  font-size: 22px; line-height: 1.4; margin: 20px 0 16px;
  font-weight: 700; letter-spacing: -.01em;
}}
h1 {{ font-size: 22px; line-height: 1.4; margin: 28px 0 14px; font-weight: 700; }}
h2 {{ font-size: 19px; line-height: 1.45; margin: 28px 0 12px; font-weight: 700;
     padding-bottom: 8px; border-bottom: 1px solid var(--border); }}
h3 {{ font-size: 17px; line-height: 1.5; margin: 24px 0 10px; font-weight: 600; }}
h4 {{ font-size: 16px; line-height: 1.5; margin: 20px 0 8px; font-weight: 600; }}

p {{ margin: 12px 0; }}
a {{ color: var(--accent); text-decoration: none; }}
a:active {{ opacity: .7; }}

/* 代码：深色底 + 自己横向滚，不撑破页面 */
pre {{
  background: var(--card); border: 1px solid var(--border); border-radius: 8px;
  padding: 14px; margin: 14px 0; overflow-x: auto;
  font-family: "JetBrains Mono", Consolas, "Courier New", monospace;
  font-size: 14px; line-height: 1.6;
  -webkit-overflow-scrolling: touch;
  /* ⚠️ 代码块用 `pre`（不折行）+ 横向滚动，不用 `pre-wrap`。
     试过 `pre-wrap`：`System.out.println("Hello World")` 会在字符串
     中间折成 `"Hello` / `World")`，读者会以为字符串里有换行。
     横向滚动虽然要滑一下，但代码语义不被破坏 —— 这是代码块的
     正确取舍（参考 GitHub / MDN 的移动端做法）。
     `overflow-x: auto` 在上面已经设了。 */
  white-space: pre;
  word-break: normal;
  overflow-wrap: normal;
  tab-size: 4;
}}
/* example_code 是 div 不是 pre，同样要保留空白 */
div.example_code {{
  white-space: pre;
  word-break: normal;
  overflow-wrap: normal;
  tab-size: 4;
  /* 代码块右侧留白，横向滚动时最后几个字符不被贴边裁掉 */
  padding-right: 14px;
  /* ⚠️ 手机上横向滚动**几乎不可发现** —— 用户看到 `String[] a` 就以为
     代码到这儿结束了。加一个右侧渐变遮罩 + 提示文字，明确「右边还有」。
     遮罩用 pointer-events:none，不挡滚动。 */
  background-image: linear-gradient(to right,
    transparent calc(100% - 28px), color-mix(in srgb, var(--bg) 92%, transparent));
  background-attachment: local, local;
  background-repeat: no-repeat;
}}
/* 首次进入时给个提示，滚过就消失（用 :not(:focus) 近似判断不了，
   所以做成常驻的静态提示，成本最低） */
div.example_code::after {{
  content: "← 可左右滑动查看完整代码 →";
  display: block;
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px dashed var(--border);
  color: var(--dim);
  font-size: 12px;
  font-family: -apple-system, "PingFang SC", sans-serif;
  text-align: center;
  white-space: normal;
}}
pre code {{ background: none; padding: 0; font-size: inherit; }}
code {{
  background: var(--card); border: 1px solid var(--border);
  border-radius: 4px; padding: 2px 5px;
  font-family: "JetBrains Mono", Consolas, monospace; font-size: .9em;
  color: var(--text);
}}

/* 表格：横向滚 + 首列不收缩 */
table {{
  display: block; width: 100%; overflow-x: auto;
  border-collapse: collapse; margin: 14px 0; font-size: 15px;
  -webkit-overflow-scrolling: touch;
}}
th, td {{
  border: 1px solid var(--border); padding: 8px 10px;
  text-align: left; white-space: nowrap;
}}
th {{ background: var(--card); font-weight: 600; }}
tr:nth-child(even) td {{ background: rgba(27,31,39,.5); }}

img, video {{
  max-width: 100%; height: auto; display: block; margin: 12px auto;
  border-radius: 8px;
}}

blockquote {{
  margin: 14px 0; padding: 10px 14px;
  border-left: 3px solid var(--accent);
  background: rgba(108,140,255,.07);
  color: var(--dim); border-radius: 0 6px 6px 0;
}}
ul, ol {{ padding-left: 22px; margin: 12px 0; }}
li {{ margin: 6px 0; }}

/* runoob 的示例代码块：原本是浅色主题，统一成深色 */
div.example {{
  background: var(--card); border: 1px solid var(--border);
  border-radius: 8px; padding: 14px; margin: 16px 0;
}}
div.example h2.example {{
  font-size: 15px; margin: 0 0 10px; padding: 0;
  border: 0; color: var(--dim); font-weight: 600;
}}
div.example_code {{
  background: var(--card); border-radius: 6px; padding: 12px;
  overflow-x: auto; font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 14px; line-height: 1.65;
}}
/* ⚠️ 菜鸟的代码高亮类是给**浅色主题**设计的：
     .hl-reserved 用 Green，.hl-comment 用 #a50
   这些颜色在 #12151C 深色底上几乎不可读（#a50 和 gray 直接糊）。
   必须整套覆盖成深色主题可读的配色。类名来自
   `wp-content/themes/runoob/style.css` 的 .hl-* 定义。 */
/* ⚠️ 选择器权重陷阱：`div.example_code span`（0,0,1,2 = 类1+标签2）
   比 `.hl-reserved`（0,0,1,0 = 类1）**更具体**，会把所有高亮类统一刷成
   #ABB2BF —— 表现是「代码有 span、类名也对，但颜色全是灰白，高亮完全失效」。
   所以每条高亮规则都必须带上父容器 `div.example_code`，权重才压得住。
   这也是为什么第一版高亮「看起来没生效」—— 不是颜色写错，是权重不够。 */
div.example_code span {{ color: #D6D2CA; }}
div.example_code .hl-default    {{ color: #D6D2CA; }}
div.example_code .hl-code       {{ color: #D6D2CA; }}
div.example_code .hl-brackets   {{ color: #79C3BF; }}
div.example_code .hl-comment    {{ color: #7A746A; font-style: italic; }}
div.example_code .hl-quotes     {{ color: #A3C98B; }}
div.example_code .hl-string     {{ color: #A3C98B; }}
div.example_code .hl-identifier {{ color: #7AB8D9; }}
div.example_code .hl-builtin    {{ color: #79C3BF; font-weight: 600; }}
div.example_code .hl-reserved   {{ color: #C99AD9; font-weight: 700; }}
div.example_code .hl-types      {{ color: #E0B66B; font-weight: 600; }}
div.example_code .hl-inlinedoc  {{ color: #7AB8D9; }}
div.example_code .hl-var        {{ color: #E08C84; }}
div.example_code .hl-url        {{ color: #7AB8D9; text-decoration: underline; }}
div.example_code .hl-special    {{ color: #D8A86E; }}
div.example_code .hl-number     {{ color: #D8A86E; font-weight: 600; }}
div.example_code .hl-inlinetags {{ color: #7AB8D9; }}
div.example_code .hl-gutter     {{ background-color: transparent; color: #5B5750; }}
.showbtn {{
  display: inline-block; margin-top: 10px; padding: 8px 14px;
  background: rgba(216,168,98,.14); border: 1px solid rgba(216,168,98,.3);
  border-radius: 6px; color: var(--accent); font-size: 14px;
}}

/* vbird 的 block1 是每节一个容器 */
div.block1 {{ margin-bottom: 22px; }}
div.abstract {{
  background: rgba(108,140,255,.07); border-left: 3px solid var(--accent);
  padding: 12px 14px; border-radius: 0 6px 6px 0; margin: 16px 0;
}}
div.links {{ background: var(--card); border: 1px solid var(--border);
             border-radius: 8px; padding: 12px 14px; margin: 16px 0; }}
div.links ul {{ margin: 0; padding-left: 20px; font-size: 15px; }}

/* ── 章节目录（折叠） ─────────────────────────────────────
   手机上正文优先，所以默认收起。展开后是一个可滚动的列表。
   不用 JS —— <details>/<summary> 原生支持折叠，ontoggle 只用来
   给容器加 class 以便旋转箭头。 */
.toc {{
  margin: 18px 0; background: var(--card);
  border: 1px solid var(--border); border-radius: 10px; overflow: hidden;
}}
.toc-head {{
  display: flex; align-items: center; gap: 8px;
  padding: 14px 16px; cursor: pointer;
  list-style: none; -webkit-tap-highlight-color: transparent;
}}
.toc-head::-webkit-details-marker {{ display: none; }}
.toc-title {{
  flex: 1; font-size: 16px; font-weight: 600;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}}
.toc-count {{
  flex: none; font-size: 12px; color: var(--dim);
  background: var(--bg); border: 1px solid var(--border);
  border-radius: 10px; padding: 2px 8px;
}}
.toc-caret {{
  flex: none; width: 18px; height: 18px; color: var(--dim);
  transition: transform .2s ease;
}}
.toc.open .toc-caret {{ transform: rotate(180deg); }}
.toc-list {{
  max-height: 52vh; overflow-y: auto;
  border-top: 1px solid var(--border);
  padding: 6px 0; -webkit-overflow-scrolling: touch;
}}
.toc-item {{
  display: block; padding: 11px 16px;
  font-size: 15px; color: var(--text); text-decoration: none;
  border-left: 3px solid transparent;
  -webkit-tap-highlight-color: transparent;
}}
.toc-item:active {{ background: var(--card); }}
/* 当前页：左侧蓝色条 + 高亮 */
.toc-item.is-current {{
  border-left-color: var(--accent);
  background: rgba(108,140,255,.1);
  color: var(--accent); font-weight: 600;
}}

/* 广告位：即使漏删了也压成 0 高度，不留白块 */
ins.adsbygoogle, div[class*="ad-"], div[id^="ad-"],
iframe[src*="ads"], .responsive_ad1 {{ display: none !important; }}

/* 页脚 */
.web-foot {{
  margin-top: 40px; padding-top: 16px; border-top: 1px solid var(--border);
  font-size: 13px; color: var(--dim); text-align: center;
}}
.web-foot a {{ color: var(--dim); text-decoration: underline; }}
</style>
</head>
<body>
<div class="web-head">来自 <b>{site}</b> · 内容版权归原作者所有</div>
<h1 class="web-title">{safe_title}</h1>
{toc_html}
{inner}
<div class="web-foot">
  <p>教程内容来自 {site}，仅供学习参考</p>
</div>
</body>
</html>"""


#: 静态资源的扩展名。这些请求不能走正文提取 —— 要把原始字节直接透传。
ASSET_EXT = re.compile(
    r"\.(png|jpe?g|gif|webp|svg|ico|bmp|avif|woff2?|ttf|otf|eot|css|js|json|xml|txt)$",
    re.I,
)


def fetch_asset(host_key: str, path: str) -> tuple[bytes, str] | None:
    """抓静态资源（图片 / 字体 / CSS）。返回 (bytes, content_type)。

    ⚠️ 这个函数和 `fetch_page` 的区别很重要：正文页要**提取 + 改写**，
    资源要**原样透传**。用正文管线去处理图片，会把二进制当 HTML 解析，
    返回一个 34KB 的 HTML 页面 —— 表现是「图片位置显示的是网页」。

    不落盘缓存：资源请求量大（一页可能十几张图），而且原站的图 bed 地址
    不稳定。走内存 LRU，同一次会话内不重复抓。
    """
    host = next((h for h, c in ALLOWED_HOSTS.items() if c["key"] == host_key), None)
    if host is None:
        return None
    cfg = ALLOWED_HOSTS[host]

    real = path or ""
    if not real.startswith("/"):
        real = "/" + real
    # 去掉 query 再判断扩展名（`x.png?v=2` 也是图片）
    clean = real.split("?")[0]
    if not ASSET_EXT.search(clean):
        return None

    key = f"asset:{host}:{real}"
    hit = _mem_get(key)
    if hit is not None:
        # 内存里存的是 "content_type\x00base64"，避免二进制塞 str 出错
        ctype, _, b64 = hit.partition("\x00")
        try:
            import base64

            return base64.b64decode(b64), ctype
        except Exception:  # noqa: BLE001
            return None

    try:
        url = resolve_url(host, real)
        req = urllib.request.Request(url, headers={
            "User-Agent": _USER_AGENT,
            "Referer": cfg["base"] + "/",
        })
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            data = resp.read(_MAX_BYTES + 1)[:_MAX_BYTES]
            ctype = resp.headers.get("Content-Type", "") or "application/octet-stream"
    except Exception:  # noqa: BLE001
        return None

    # 只缓存看起来像资源的内容（有些 CDN 会把 404 页当 200 返回 HTML）
    if "text/html" in ctype:
        return None

    try:
        import base64

        _mem_put(key, f"{ctype}\x00{base64.b64encode(data).decode('ascii')}")
    except Exception:  # noqa: BLE001
        pass
    return data, ctype


def index_page(host_key: str) -> dict:
    """站点目录页（教程列表）。

    目录单独缓存更久（7 天），因为它几乎不变，而且用户可能在没网时翻目录。
    """
    host = next((h for h, c in ALLOWED_HOSTS.items() if c["key"] == host_key), None)
    if host is None:
        return {"ok": False, "error": "不支持的站点"}
    cfg = ALLOWED_HOSTS[host]

    disk = _read_cache(host, "__index__", _CACHE_TTL_INDEX)
    if disk is not None:
        return {"ok": True, "site": cfg["name"], "host": host_key,
                "html": disk, "cached": True}

    sections = cfg.get("index_sections")
    if sections:
        groups = _index_from_sections(host, cfg, sections)
    else:
        groups = [_index_from_home(host, cfg)]

    groups = [g for g in groups if g["links"]]
    page = _render_index(cfg["name"], host_key, groups)
    _write_cache(host, "__index__", page)
    return {"ok": True, "site": cfg["name"], "host": host_key,
            "html": page, "cached": False}


def _index_from_home(host: str, cfg: dict) -> dict:
    """从站点首页抓教程列表（runoob 这种「首页即目录」的）。"""
    raw, _ = _fetch(cfg["base"] + cfg["home"])
    pat = re.compile(cfg["path_pattern"], re.I) if cfg.get("path_pattern") else None
    return {"name": "全部教程",
            "links": _extract_links(raw, cfg["base"], pat)}


def _index_from_sections(host: str, cfg: dict, sections: list) -> list[dict]:
    """多分类站点：逐个抓分类页，各成一组。

    vbird 首页只有 5 个分类入口，真正的章节列表在每个分类页里。
    单个分类抓失败不能拖累其他分类 —— 用户至少还能看到成功的那些。
    """
    groups: list[dict] = []
    selector = cfg.get("section_selector", "div.col-lg-9")
    for slug, name in sections:
        try:
            raw, _ = _fetch(f"{cfg['base']}/{slug}/")
        except Exception:  # noqa: BLE001
            continue
        # 只在正文区找链接，避免把导航栏的分类名也收进来
        area = _slice_by_selector(raw, selector) or raw
        pat = re.compile(cfg["path_pattern"], re.I) if cfg.get("path_pattern") else None
        # ⚠️ 必须传 base_path：分类页里的链接是相对路径（`0130designlinux.php`），
        # 不补前缀会 404。
        #
        # ⚠️ 有 toc_row_selector 的站点（vbird）目录是表格，只取第一列 ——
        # 第二列的描述里也有链接，文字是 `.....`，会生成重复条目。
        row_sel = cfg.get("toc_row_selector")
        if row_sel:
            cells = _all_by_selector(area, row_sel)
            if cells:
                area = "".join(cells)
        links = _extract_links(area, cfg["base"], pat, base_path=f"/{slug}")
        if links:
            groups.append({"name": name, "links": links})
    return groups


#: 教程路径的特征。runoob 的教程几乎都是 `<slug>/<slug>-tutorial.html`，
#: 少数是 `-intro.html` / `-tutorial.html` 变体。用它过滤掉「测验」「关于我们」
#: 「本地书签」这类非教程链接 —— 首页上这类链接有近 100 个，混进目录里
#: 用户根本找不到真正的教程。
_TUTORIAL_PATH_RE = re.compile(
    r"/[\w\-]+/[\w\-]*(?:tutorial|intro|quick-guide|reference)\.html$", re.I
)


def _extract_links(raw: str, base: str, pattern: re.Pattern | None = None,
                   base_path: str = "") -> list[dict]:
    """提取教程链接（去重、去广告、按出现顺序）。

    `pattern` 是「什么算教程页」的正则，按站点给 ——
    runoob 是 `xxx-tutorial.html`，vbird 是 `xxxx.php`。
    不给就用 runoob 的默认规则。

    ⚠️ `base_path` 是**相对链接的基准目录**。vbird 的分类页里链接写成
    `0130designlinux.php`（没有前导斜杠），如果直接当站内路径用，
    会变成 `/web/vbird/0130designlinux.php` —— 而真实地址是
    `/linux_basic/centos7/0130designlinux.php`，结果 404。
    所以从分类页抓链接时必须把分类路径传进来。
    """
    seen: set[str] = set()
    out: list[dict] = []

    for m in re.finditer(r'<a\b[^>]*href\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>',
                         raw, re.S | re.I):
        href, text = m.group(1), m.group(2)
        href = unescape(href).strip()
        if not href or href.startswith(("#", "javascript:", "mailto:")):
            continue
        # 只要站内链接
        if href.startswith("//"):
            href = "https:" + href
        if href.startswith("http"):
            p = urllib.parse.urlparse(href)
            if p.netloc != urllib.parse.urlparse(base).netloc:
                continue
            path = p.path
        else:
            path = href
            # 相对路径要补上基准目录
            if base_path and not path.startswith("/"):
                path = base_path.rstrip("/") + "/" + path.lstrip("./")

        path = path.split("#")[0]
        if not path or path == "/":
            continue
        # 过滤掉静态资源
        if re.search(r"\.(css|js|png|jpg|jpeg|gif|svg|ico|pdf|zip)$", path, re.I):
            continue
        # ⚠️ 只留**教程页**。runoob 首页上混着大量「HTML 测验」「本地书签」
        # 「关于我们」「文章归档」之类的链接（近 100 个），全收进目录的话
        # 用户翻半天找不到真正的教程。用路径特征过滤最稳。
        if not (pattern or _TUTORIAL_PATH_RE).search(path):
            continue
        if path in seen:
            continue

        label = _clean_label(text)
        if not label or len(label) > 60:
            continue

        seen.add(path)
        out.append({"label": label, "path": path})

    return out


def _clean_label(text: str) -> str:
    """把链接文字清成教程名。

    runoob 的卡片文字长这样（含换行和描述）：
        【学习 Python】
                       Python3 是当前主流 Python 版本。
    vbird 的则是：
        第十章、遠端連線伺服器 SSH / X / VNC

    处理顺序很重要：**先切 `】`**，再去掉 `【学习 `。反过来做的话
    `】` 后面那串描述会被当成标题的一部分留下来。
    """
    t = unescape(_TAG_RE.sub("", text))
    t = re.sub(r"\s+", " ", t).strip()
    # 含 】 时只取 】 之前 —— 后面是教程描述，不是名字
    if "】" in t:
        t = t.split("】", 1)[0]
    t = re.sub(r"^【\s*(?:学习|【)?\s*", "", t).strip()
    # 去掉开头的编号：「第十章、」「10.1、」
    t = re.sub(r"^第[\u4e00-\u9fa5\d]+[章节]\s*[、.．]?\s*", "", t)
    t = re.sub(r"^\d+(?:\.\d+)*\s*[、.．]\s*", "", t)
    return t.strip()


def _render_index(site: str, host_key: str, groups: list[dict]) -> str:
    """渲染目录页。用 App 的卡片风格，不是原站的表格。

    `groups` 是 `[{"name": 分组名, "links": [...]}]`。runoob 只有一个分组
    （「全部教程」），vbird 有五个分类。
    """
    total = sum(len(g["links"]) for g in groups)

    blocks = []
    for g in groups:
        items = []
        for l in g["links"]:
            safe = l["label"].replace("&", "&amp;").replace("<", "&lt;")
            items.append(
                f'<a class="idx-item" href="/web/{host_key}/{l["path"].lstrip("/")}">'
                f'<span>{safe}</span>'
                f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
                f'<path d="M9 6l6 6-6 6"/></svg></a>'
            )
        blocks.append(
            f'<h2 class="idx-group">{g["name"]}'
            f'<span class="idx-count">{len(g["links"])}</span></h2>'
            + "\n".join(items)
        )

    body = "\n".join(blocks) or '<p class="empty">没有抓到目录，请检查网络</p>'
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{site} · 目录</title>
{THEME_CSS}
<style>
:root {{ --bg:#0C0812; --card:#1D1429; --border:#392A4E; --text:#F6F1FB;
        --dim:#B9ADD0; --accent:#FF9E57; }}
* {{ box-sizing:border-box; }}
html {{ -webkit-text-size-adjust:100%; }}
body {{ margin:0; padding:0 16px 96px; background:var(--bg); color:var(--text);
  font-family:-apple-system,"PingFang SC","Noto Sans CJK SC",sans-serif;
  font-size:16px; line-height:1.6; overflow-x:hidden; }}
.idx-head {{ margin:20px 0 4px; }}
.idx-head h1 {{ font-size:22px; margin:0 0 6px; font-weight:700; }}
.idx-head p {{ margin:0; color:var(--dim); font-size:14px; }}
.idx-group {{
  font-size:14px; font-weight:600; color:var(--dim); margin:28px 0 10px;
  display:flex; align-items:center; gap:8px;
  letter-spacing:.02em;
}}
.idx-count {{
  font-size:12px; font-weight:400; color:var(--dim);
  background:var(--card); border:1px solid var(--border);
  border-radius:10px; padding:1px 7px;
}}
.idx-item {{
  display:flex; align-items:center; justify-content:space-between;
  gap:12px; padding:14px 16px; margin:8px 0;
  background:var(--card); border:1px solid var(--border);
  border-radius:8px; color:var(--text); text-decoration:none;
  font-size:16px; -webkit-tap-highlight-color:transparent;
}}
.idx-item:active {{ background:var(--card); }}
.idx-item svg {{ width:18px; height:18px; flex:none; color:var(--dim); }}
.empty {{ color:var(--dim); padding:32px 0; text-align:center; }}
</style>
</head>
<body>
<div class="idx-head">
  <h1>{site}</h1>
  <p>共 {total} 篇 · 点击阅读全文</p>
</div>
{body}
</body>
</html>"""
