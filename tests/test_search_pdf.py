"""搜索与 PDF 中文嵌入的测试。

搜索最容易出的错不是「搜不到」，而是：
- 按题号搜返回 0 条（用户手里只有题号时最直接的需求）；
- 某科数据坏了导致整个搜索 500（应该降级，其他科目仍能搜）；
- 排序不稳定（同一查询刷新后顺序变了）。

PDF 最容易出的错是「生成了但中文全是空白」——文件合法、体积正常，
打开却是空的。所以测试必须验证字体真的嵌进去了，不能只看 %PDF 头。
"""

from __future__ import annotations

import base64
import http.client
import json
import re
import threading

import pytest

from pylearn.bank import search


# ---------------------------------------------------------------- 工具
@pytest.fixture()
def srv(data_dir):
    from pylearn.server import make_server

    httpd = make_server("127.0.0.1", 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()


def _get(port, path, raw=False):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    conn.request("GET", path)
    resp = conn.getresponse()
    data = resp.read()
    status, ctype = resp.status, resp.getheader("Content-Type") or ""
    conn.close()
    if raw:
        return status, ctype, data
    return status, ctype, json.loads(data.decode("utf-8"))


# ---------------------------------------------------------------- 搜索
def test_search_by_full_qid():
    """完整题号必须命中，且排在第一位。"""
    r = search.search("B1.print_hello.0000")
    assert r["total"] >= 1
    assert r["hits"][0]["id"] == "B1.print_hello.0000"


@pytest.mark.parametrize("q", [
    "B1.print_hello",   # 省略序号
    "print_hello",      # 省略阶段
    "1.print_hello",    # 省略 B 前缀
    "b1.print_hello",   # 小写 b
])
def test_search_qid_variants(q):
    """用户不会严格照格式敲题号，这几种宽松写法都得能定位到题。"""
    r = search.search(q)
    assert r["hits"], f"{q!r} 没搜到"
    assert r["hits"][0]["id"].startswith("B1.print_hello")


def test_search_wrong_stage_qid_returns_nothing():
    """题号和阶段对不上时不该硬凑结果（slice_range 在 L2 不在 L3）。"""
    r = search.search("3.slice_range.0005")
    assert r["hits"] == []


def test_search_by_topic_text():
    r = search.search("切片")
    titles = [h["title"] for h in r["hits"]]
    assert any("切片" in t for t in titles)


def test_search_by_knowledge_point():
    """知识点（points 里的短句）也要能搜到。"""
    r = search.search("花括号")
    assert r["hits"], "按知识点没搜到"


def test_search_across_subjects():
    """一次搜索要覆盖多个科目。"""
    r = search.search("卷")
    subs = {h["subject"] for h in r["hits"]}
    assert len(subs) >= 2, f"只搜到一个科目：{subs}"


def test_search_concept_question_by_keyword():
    r = search.search("探针")
    assert any(h["kind"] == "question" for h in r["hits"])


def test_search_includes_lessons():
    """课程也要能搜到 —— 用户输「切片」很可能想找那一课。"""
    r = search.search("切片")
    assert any(h["kind"] == "lesson" for h in r["hits"])


def test_search_empty_query():
    assert search.search("")["hits"] == []
    assert search.search("   ")["hits"] == []


def test_search_result_limited():
    r = search.search("的")  # 极常见字，命中会很多
    assert len(r["hits"]) <= search.MAX_HITS


def test_search_ranking_stable():
    """同一查询多次搜索结果必须一致，否则用户刷新会看到顺序跳动。"""
    a = [h["id"] for h in search.search("切片")["hits"]]
    b = [h["id"] for h in search.search("切片")["hits"]]
    assert a == b


def test_search_subject_filter():
    """限定科目时不应返回其他科目的结果。"""
    r = search.search("docker", subject="docker")
    assert all(h["subject"] == "docker" for h in r["hits"])


def test_search_broken_subject_degrades(monkeypatch):
    """某科模块坏了不能让整个搜索 500 —— 其他科目仍应可用。"""
    from pylearn.bank import subjects as S

    original = S.bank_of

    def boom(key):
        if key == "docker":
            raise RuntimeError("模拟数据损坏")
        return original(key)

    monkeypatch.setattr(S, "bank_of", boom)
    r = search.search("probe")  # k8s 的题，应该还能搜到
    assert any(h["subject"] == "k8s" for h in r["hits"])


# ---------------------------------------------------------------- 搜索接口
def test_search_api(srv):
    status, _, data = _get(srv, "/api/search?q=%E5%88%87%E7%89%87")
    assert status == 200
    assert data["ok"] is True
    assert data["data"], "接口返回空"
    assert "total" in data


def test_search_api_empty_returns_suggestions(srv):
    status, _, data = _get(srv, "/api/search?q=")
    assert status == 200
    assert data["data"] == []
    assert "suggestions" in data


def test_search_page_renders(srv):
    status, _, body = _get(srv, "/search?q=%E5%88%87%E7%89%87", raw=True)
    text = body.decode("utf-8")
    assert status == 200
    assert "切片" in text
    assert "条结果" in text


def test_search_page_empty_query(srv):
    status, _, body = _get(srv, "/search", raw=True)
    assert status == 200
    assert "输入关键字" in body.decode("utf-8")


# ---------------------------------------------------------------- PDF 中文
def test_pdf_contains_embedded_font():
    """中文 PDF 必须真的嵌了字体。

    只看 `%PDF` 头不够 —— 不嵌字体时文件也合法，只是打开全是空白。
    这里检查 `/FontFile2`（嵌入的 TrueType 流）和 `/Subtype /Type0`。
    """
    from pylearn.engine.pdf_writer import simple_pdf
    from pylearn.engine.ttf_subset import find_cjk_font

    text = "凡人修仙传笔记：中文 PDF 导出测试"
    font = find_cjk_font(text)
    assert font is not None, "系统里没找到可用中文字体"

    pdf = simple_pdf("中文标题", [("h1", "凡人修仙传"), ("body", "韩立站在府中。")],
                     font=font)
    assert b"/FontFile2" in pdf, "没嵌入字体文件"
    assert b"/Type0" in pdf, "没有 Type0 复合字体"
    assert b"/Identity-H" in pdf, "没有 Identity-H 编码"
    assert b"/CIDFontType2" in pdf, "没有 CIDFontType2"


def test_pdf_chinese_text_uses_cid_encoding():
    """嵌入字体时文本必须是 2 字节 CID，不能是 UTF-16BE。

    UTF-16BE 在 Type0+Identity-H 下会被当成语义错误的双字节序列，
    渲染出来是乱码或空白。
    """
    import zlib

    from pylearn.engine.pdf_writer import simple_pdf
    from pylearn.engine.ttf_subset import find_cjk_font

    font = find_cjk_font("凡人修仙传")
    assert font is not None
    pdf = simple_pdf("t", [("body", "凡人")], font=font)

    # 找内容流并解压，检查是 <XXXX> 十六进制形式而不是 <FEFF...>。
    #
    # 注意：不能只判断 `b"Tj" in content` —— 嵌入的字体流也是 zlib 压缩的，
    # 解压后的二进制数据里很可能恰好出现 "Tj" 这两个字节（实测文泉驿的字体流
    # 里就有），会被误判成内容流，然后在 <XXXX> 里找不到东西而失败。
    # 内容流的特征是 BT...ET 文本块，用它来区分。
    for m in re.finditer(rb"stream\n(.*?)\nendstream", pdf, re.S):
        try:
            content = zlib.decompress(m.group(1))
        except zlib.error:
            continue
        if b"BT" in content and b"Tj" in content:
            hex_strs = re.findall(rb"<([0-9A-F]+)>\s*Tj", content)
            assert hex_strs, f"内容流里没有 CID 十六进制字符串：{content[:200]}"
            # 每段必须是 4 的倍数（每字符 2 字节 = 4 个 hex 字符）
            for h in hex_strs:
                assert len(h) % 4 == 0, f"CID 串长度不是 4 的倍数：{h}"
            assert not any(h.startswith(b"FEFF") for h in hex_strs), \
                "用了 UTF-16BE BOM，Type0 下会乱码"
            return
    pytest.fail("没找到内容流")


def test_pdf_ascii_falls_back_to_helvetica():
    """纯英文内容不需要嵌字体，体积应该很小。"""
    from pylearn.engine.pdf_writer import simple_pdf

    pdf = simple_pdf("Note", [("body", "Hello world")])
    assert b"/FontFile2" not in pdf
    assert b"Helvetica" in pdf
    assert len(pdf) < 3000


def test_ttf_subset_keeps_only_needed_glyphs():
    """子集化必须真的变小 —— 否则导出 5 行笔记会得到 13MB 的 PDF。"""
    from pylearn.engine.ttf_subset import find_cjk_font, load_font

    font = find_cjk_font("凡人修仙传")
    assert font is not None
    assert len(font.data) < 200_000, f"子集太大：{len(font.data)} 字节"
    # 用到的字都在
    for ch in "凡人修仙传":
        assert ord(ch) in font.cmap, f"{ch} 不在子集里"
    # 没用的字不该在（随便挑个生僻字）
    assert ord("鑫") not in font.cmap or len(font.cmap) < 50


def test_pdf_via_api(srv):
    """走真实接口导出中文笔记 PDF。"""
    conn = http.client.HTTPConnection("127.0.0.1", srv, timeout=30)
    conn.request("POST", "/api/notes",
                 body=json.dumps({"title": "中文笔记", "body": "# 标题\n\n韩立站在府中。"}),
                 headers={"Content-Type": "application/json"})
    created = json.loads(conn.getresponse().read().decode())
    conn.close()
    nid = created["id"]

    status, ctype, raw = _get(srv, f"/api/notes/export?id={nid}&format=pdf", raw=True)
    assert status == 200
    assert raw.startswith(b"%PDF")
    assert b"/FontFile2" in raw, "导出的 PDF 没嵌中文字体"


def test_drill_qid_direct_link(srv):
    """从搜索页点进来的 qid 要能直达那一道题。

    没有这段的话，搜索结果的链接会打开一个「随机五道」的页面 ——
    用户搜到的题和看到的题对不上。
    """
    status, _, body = _get(srv, "/drill?subject=py&stage=1&qid=B1.print_hello.0000",
                           raw=True)
    text = body.decode("utf-8")
    assert status == 200
    assert 'data-bank-id="py:B1.print_hello.0000"' in text, "没定位到指定题号"


def test_drill_qid_direct_link_other_subject(srv):
    """概念题的 qid 直达也要能工作（题号带科目前缀）。"""
    status, _, body = _get(
        srv, "/drill?subject=docker&stage=1&qid=docker:1.image_vs_container.0",
        raw=True)
    text = body.decode("utf-8")
    assert status == 200
    assert 'data-bank-id="docker:1.image_vs_container.0"' in text


def test_drill_bad_qid_falls_back(srv):
    """qid 不合法时不能 500，要退回普通抽题。"""
    status, _, body = _get(srv, "/drill?subject=py&stage=1&qid=not-a-qid", raw=True)
    assert status == 200
    assert "exercise" in body.decode("utf-8")
