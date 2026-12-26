"""题库元数据：每个主题必须有学习目的和知识点。

这三条断言守的是「新增的几万道题都要有主题说明」这个需求本身 ——
元数据缺失在 UI 上表现为一段空白，不会报错，所以必须有测试兜着。
"""

from __future__ import annotations

import json

from pylearn.bank import core
from pylearn.bank import meta as meta_mod


def _get(client, path: str) -> tuple[int, str]:
    import http.client
    import re

    m = re.match(r"http://([^:]+):(\d+)(.*)", client + path)
    conn = http.client.HTTPConnection(m.group(1), int(m.group(2)), timeout=15)
    conn.request("GET", m.group(3))
    resp = conn.getresponse()
    body = resp.read().decode("utf-8")
    conn.close()
    return resp.status, body


def test_every_family_has_meta():
    """207 个出题族，一个都不能少 —— 这是「几万道题都要有说明」的根源保证。"""
    slugs = {f.slug for f in core.families()}
    assert len(slugs) == 207
    missing = slugs - set(meta_mod.META)
    assert not missing, f"缺少元数据的主题：{sorted(missing)}"


def test_meta_has_no_stale_entries():
    """反过来也要查：元数据里有、但题库里已经不存在的 slug，说明有人改了 slug。"""
    slugs = {f.slug for f in core.families()}
    stale = set(meta_mod.META) - slugs
    assert not stale, f"元数据指向了不存在的主题：{sorted(stale)}"


def test_meta_quality():
    """学习目的要写成一句话说明，知识点至少 2 条 —— 空话过不了这关。"""
    for slug, (goal, points) in meta_mod.META.items():
        assert len(goal) >= 10, f"{slug} 的学习目的太短：{goal!r}"
        assert goal.strip() == goal, f"{slug} 的学习目的首尾有空白"
        assert len(points) >= 2, f"{slug} 的知识点少于 2 条"
        for p in points:
            assert p.strip(), f"{slug} 有空知识点"
            assert len(p) <= 40, f"{slug} 的知识点过长（应是可检查的一句话）：{p!r}"


def test_topics_api_includes_goal_and_points():
    for stage in range(1, 11):
        for t in core.topics(stage):
            assert t["goal"], f"L{stage}.{t['slug']} 缺 goal"
            assert t["points"], f"L{stage}.{t['slug']} 缺 points"
            assert isinstance(t["points"], list)


def test_single_item_includes_goal_and_points():
    """每道题都要自带说明，前端不必再按主题查一次。"""
    item = core.get("B1.print_hello.0000")
    assert item["goal"]
    assert len(item["points"]) >= 2
    assert item["topic"] == "print 输出字符串"


def test_drill_page_shows_goal():
    status, body = _get_test_page("/drill?stage=1&seed=1")
    assert status == 200
    assert "学什么" in body
    assert "本节主题" in body


def _get_test_page(path: str):
    """drill 页需要完整服务，这里单独起一个（不复用 client fixture 的路径处理）。"""
    import http.client
    import re
    import threading

    from pylearn.server import make_server

    httpd = make_server("127.0.0.1", 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    port = httpd.server_address[1]
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        conn.request("GET", re.sub(r"^http://[^/]+", "", path))
        resp = conn.getresponse()
        body = resp.read().decode("utf-8")
        status = resp.status
        conn.close()
        return status, body
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_topics_api_via_http():
    """走真实 HTTP 接口确认 goal/points 真的发出去了（不是只在 Python 对象里有）。"""
    import http.client
    import re
    import threading

    from pylearn.server import make_server

    httpd = make_server("127.0.0.1", 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    port = httpd.server_address[1]
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        conn.request("GET", "/api/bank/topics?stage=3")
        resp = conn.getresponse()
        payload = json.loads(resp.read().decode("utf-8"))
        conn.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    assert payload["ok"] is True
    for t in payload["data"]["topics"]:
        assert t["goal"] and t["points"], f"{t['slug']} 的接口返回缺元数据"
