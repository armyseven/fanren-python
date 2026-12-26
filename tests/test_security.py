"""安全与健壮性回归：XSS、路径穿越、并发、超长输出、异常输入。"""

from __future__ import annotations

import http.client
import json
import re


def _get(base: str, path: str) -> tuple[int, str]:
    match = re.match(r"http://([^:]+):(\d+)(.*)", base + path)
    conn = http.client.HTTPConnection(match.group(1), int(match.group(2)), timeout=20)
    conn.request("GET", match.group(3))
    resp = conn.getresponse()
    body = resp.read().decode("utf-8", "replace")
    status = resp.status
    conn.close()
    return status, body


def _post(base: str, path: str, payload: dict) -> dict:
    match = re.match(r"http://([^:]+):(\d+)(.*)", base + path)
    conn = http.client.HTTPConnection(match.group(1), int(match.group(2)), timeout=60)
    conn.request("POST", match.group(3), body=json.dumps(payload),
                 headers={"Content-Type": "application/json"})
    resp = conn.getresponse()
    data = json.loads(resp.read().decode("utf-8"))
    conn.close()
    return data


def test_xss_in_code_is_escaped(client):
    """学员代码里的 <script> 不能被当成标签渲染。"""
    status, body = _get(client, "/learn/L1-01")
    assert status == 200
    assert "<script>alert" not in body


def test_xss_via_run_output_is_not_executed(client):
    data = _post(client, "/api/run", {"code": "print('<script>alert(1)</script>')"})
    assert data["stdout"].strip() == "<script>alert(1)</script>"
    # 输出走 JSON，前端用 textContent 渲染，不会执行


def test_static_traversal_variants(client):
    for path in ["/static/../pyproject.toml",
                 "/static/../../etc/passwd",
                 "/static/%2e%2e/pyproject.toml"]:
        status, _ = _get(client, path)
        assert status in {404, 400}, f"{path} 返回 {status}"


def test_unknown_route_404(client):
    status, _ = _get(client, "/nope")
    assert status == 404


def test_malformed_json_body(client):
    match = re.match(r"http://([^:]+):(\d+)(.*)", client + "/api/run")
    conn = http.client.HTTPConnection(match.group(1), int(match.group(2)), timeout=10)
    conn.request("POST", match.group(3), body="{not json",
                 headers={"Content-Type": "application/json"})
    resp = conn.getresponse()
    status = resp.status
    resp.read()
    conn.close()
    assert status == 400


def test_huge_output_is_capped(client):
    data = _post(client, "/api/run", {"code": "print('x' * 1000000)"})
    assert data["truncated"] is True
    assert len(data["stdout"]) < 300 * 1024


def test_infinite_loop_times_out(client):
    data = _post(client, "/api/run", {"code": "while True: pass"})
    assert data["timed_out"] is True
    assert data["ok"] is False


def test_syntax_error_is_reported_not_crashed(client):
    data = _post(client, "/api/run", {"code": "def f(:"})
    assert data["ok"] is False
    assert "SyntaxError" in data["stderr"]


def test_unicode_output_roundtrip(client):
    data = _post(client, "/api/run", {"code": "print('你好，世界')"})
    assert data["stdout"] == "你好，世界\n"


def test_submit_unknown_exercise(client):
    data = _post(client, "/api/submit", {"exercise_id": "NOPE:0", "answer": "x"})
    assert data["ok"] is False


def test_submit_wrong_goes_to_wrong_book(client, data_dir):
    data = _post(client, "/api/submit",
                 {"exercise_id": "L1-01:0", "answer": "print(1)"})
    assert data["ok"] is False
    from pylearn.engine import progress

    assert len(progress.list_wrong()) == 1


def test_submit_correct(client):
    data = _post(client, "/api/submit",
                 {"exercise_id": "L1-01:0", "answer": '"你好，Python"'})
    assert data["ok"] is True
    assert data["score"] == 10


def test_progress_post_then_get(client):
    _post(client, "/api/progress",
          {"lesson_id": "L1-01", "status": "done", "score": 10, "max_score": 10})
    match = re.match(r"http://([^:]+):(\d+)(.*)", client + "/api/progress?lesson_id=L1-01")
    conn = http.client.HTTPConnection(match.group(1), int(match.group(2)), timeout=10)
    conn.request("GET", match.group(3))
    resp = conn.getresponse()
    data = json.loads(resp.read().decode("utf-8"))
    conn.close()
    assert data["data"]["status"] == "done"


def test_concurrent_requests(client):
    import threading

    results: list[int] = []
    errors: list[Exception] = []

    def worker() -> None:
        try:
            status, _ = _get(client, "/api/health")
            results.append(status)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(15)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert results.count(200) == 15
