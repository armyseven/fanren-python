"""签到模块测试：签到/签退、时长计算、连续天数、热力图、接口。"""

from __future__ import annotations

import http.client
import json
import re
import threading
import time
from datetime import datetime, timedelta

import pytest

from pylearn.engine import checkin


@pytest.fixture()
def client(data_dir):
    """带独立数据目录的服务。签到是有状态的，绝不能打真库 —— 否则测试之间
    会互相污染（前一个用例留下的「进行中签到」会让后一个用例 409）。"""
    from pylearn.server import make_server

    httpd = make_server("127.0.0.1", 0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    port = httpd.server_address[1]
    deadline = time.time() + 5
    while time.time() < deadline:
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
            conn.request("GET", "/api/health")
            conn.getresponse().read()
            conn.close()
            break
        except OSError:
            time.sleep(0.02)
    yield f"http://127.0.0.1:{port}"
    httpd.shutdown()
    httpd.server_close()


def _get(base: str, path: str) -> tuple[int, str]:
    m = re.match(r"http://([^:]+):(\d+)(.*)", base + path)
    conn = http.client.HTTPConnection(m.group(1), int(m.group(2)), timeout=15)
    conn.request("GET", m.group(3))
    resp = conn.getresponse()
    body = resp.read().decode("utf-8")
    status = resp.status
    conn.close()
    return status, body


def _post(base: str, path: str, payload: dict) -> tuple[int, dict]:
    m = re.match(r"http://([^:]+):(\d+)(.*)", base + path)
    conn = http.client.HTTPConnection(m.group(1), int(m.group(2)), timeout=15)
    conn.request("POST", m.group(3), body=json.dumps(payload),
                 headers={"Content-Type": "application/json"})
    resp = conn.getresponse()
    data = json.loads(resp.read().decode("utf-8"))
    status = resp.status
    conn.close()
    return status, data


# --------------------------------------------------------------------------
# 时长分档
# --------------------------------------------------------------------------
@pytest.mark.parametrize("minutes,level", [
    (0, 0), (1, 1), (30, 1), (31, 2), (60, 2),
    (61, 3), (120, 3), (121, 4), (600, 4),
])
def test_level_of(minutes, level):
    assert checkin.level_of(minutes) == level


@pytest.mark.parametrize("minutes,text", [
    (0, "0 分"), (1, "1 分"), (59, "59 分"),
    (60, "1 小时"), (90, "1 小时 30 分"), (120, "2 小时"),
])
def test_human_minutes(minutes, text):
    assert checkin.human_minutes(minutes) == text


# --------------------------------------------------------------------------
# 签到 / 签退
# --------------------------------------------------------------------------
def test_start_then_end_computes_minutes(data_dir):
    checkin.init()
    t0 = datetime(2026, 1, 2, 9, 0, 0)
    checkin.start(subject="linux", subject_name="Linux 运维", now=t0)
    info = checkin.end(now=t0 + timedelta(minutes=45, seconds=30))
    # 45 分 30 秒向上取整 → 46 分钟
    assert info["minutes"] == 46


def test_end_without_start_returns_none(data_dir):
    checkin.init()
    assert checkin.end() is None


def test_double_start_is_rejected(data_dir):
    checkin.init()
    checkin.start(subject="k8s")
    with pytest.raises(checkin.AlreadyCheckedIn):
        checkin.start(subject="k8s")


def test_zero_seconds_records_zero(data_dir):
    """签到后立刻签退：记 0 分，不能凭空造 1 分钟。"""
    checkin.init()
    t0 = datetime(2026, 1, 2, 9, 0, 0)
    checkin.start(now=t0)
    info = checkin.end(now=t0)
    assert info["minutes"] == 0


def test_open_session_cleared_after_end(data_dir):
    checkin.init()
    checkin.start()
    assert checkin.open_session() is not None
    checkin.end()
    assert checkin.open_session() is None


def test_content_and_mastery_saved(data_dir):
    checkin.init()
    t0 = datetime(2026, 1, 2, 9, 0, 0)
    checkin.start(content="chmod 权限位", mastery="一般", now=t0)
    checkin.end(content="chmod 权限位 + umask", mastery="基本掌握",
                now=t0 + timedelta(minutes=20))
    rows = checkin.today_sessions(day="2026-01-02")
    assert rows[0]["content"] == "chmod 权限位 + umask"
    assert rows[0]["mastery"] == "基本掌握"


# --------------------------------------------------------------------------
# 连续天数
# --------------------------------------------------------------------------
def _mark(day: str, minutes: int = 30) -> None:
    """直接插一条已完成记录，绕开 start/end 的时间控制。"""
    from pylearn.engine import progress

    with progress.connect() as conn:
        conn.execute(
            "INSERT INTO checkin_session (day, start_at, end_at, minutes, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (day, f"{day}T09:00:00", f"{day}T09:30:00", minutes,
             f"{day}T09:00:00"),
        )


def test_streak_counts_consecutive_days(data_dir):
    from datetime import date

    checkin.init()
    today = date(2026, 3, 10)
    for back in (0, 1, 2):
        _mark((today - timedelta(days=back)).isoformat())
    assert checkin.streak(today) == 3


def test_streak_tolerates_missing_today(data_dir):
    """今天还没签不算断 —— 一天没结束就不该判死。"""
    from datetime import date

    checkin.init()
    today = date(2026, 3, 10)
    for back in (1, 2, 3):
        _mark((today - timedelta(days=back)).isoformat())
    assert checkin.streak(today) == 3


def test_streak_breaks_on_gap(data_dir):
    from datetime import date

    checkin.init()
    today = date(2026, 3, 10)
    _mark(today.isoformat())
    _mark((today - timedelta(days=2)).isoformat())
    assert checkin.streak(today) == 1


def test_longest_streak(data_dir):
    from datetime import date

    checkin.init()
    base = date(2026, 1, 1)
    for i in range(5):
        _mark((base + timedelta(days=i)).isoformat())
    _mark("2026-02-01")
    _mark("2026-02-02")
    assert checkin.longest_streak() == 5


# --------------------------------------------------------------------------
# 热力图
# --------------------------------------------------------------------------
def test_calendar_covers_full_year(data_dir):
    checkin.init()
    cal = checkin.calendar(2026)
    # 2026-01-01 是周四 → 第一周从 2025-12-28(周日) 起；年末要覆盖到 12-31 之后
    assert cal["weeks"][0][0]["iso"] == "2025-12-28"
    assert any(c["iso"] == "2026-12-31" for w in cal["weeks"] for c in w)
    # 每周边 7 天，行号 1..7，列号从 2 起（第 1 列是星期标签）
    for wi, week in enumerate(cal["weeks"]):
        assert len(week) == 7
        for i, cell in enumerate(week):
            assert cell["row"] == i + 1
            assert cell["col"] == wi + 2


def test_calendar_month_labels(data_dir):
    checkin.init()
    cal = checkin.calendar(2026)
    labels = [m["label"] for m in cal["months"]]
    assert labels == [f"{i}月" for i in range(1, 13)]
    # 相邻标签至少隔 4 周，否则 11px 格子塞不下两个月名
    weeks = [m["week"] for m in cal["months"]]
    assert all(b - a >= 4 for a, b in zip(weeks, weeks[1:]))


def test_calendar_counts_only_inside_year(data_dir):
    checkin.init()
    # 2025-12-29 属于 2026 热力图的第一周，但 outside=True，不能算进 2026 的记录天数
    _mark("2025-12-29")
    _mark("2026-01-05")
    cal = checkin.calendar(2026)
    assert cal["days_with_record"] == 1


def test_calendar_totals(data_dir):
    checkin.init()
    _mark("2026-04-01", minutes=30)
    _mark("2026-04-02", minutes=90)
    cal = checkin.calendar(2026)
    assert cal["total_minutes"] == 120
    assert cal["total_text"] == "2 小时"


# --------------------------------------------------------------------------
# 汇总
# --------------------------------------------------------------------------
def test_summary_totals(data_dir):
    checkin.init()
    _mark("2026-01-01", minutes=30)
    _mark("2026-01-02", minutes=90)
    s = checkin.summary()
    assert s["sessions"] == 2
    assert s["total_minutes"] == 120
    assert s["total_days"] == 2
    assert s["avg_minutes"] == 60


def test_breakdown_groups_by_subject(data_dir):
    from pylearn.engine import progress

    checkin.init()
    with progress.connect() as conn:
        for day, name, mins in [("2026-01-01", "Linux 运维", 30),
                                ("2026-01-02", "Linux 运维", 30),
                                ("2026-01-03", "Docker 容器", 60)]:
            conn.execute(
                "INSERT INTO checkin_session (day,start_at,end_at,subject_name,minutes,created_at)"
                " VALUES (?,?,?,?,?,?)",
                (day, f"{day}T09:00:00", f"{day}T10:00:00", name, mins,
                 f"{day}T09:00:00"),
            )
    items = checkin.subject_breakdown(2026)
    assert items[0]["name"] == "Linux 运维"
    assert items[0]["minutes"] == 60
    assert items[0]["days"] == 2
    assert items[0]["pct"] == 100
    assert items[1]["pct"] == 100   # 60/60，两者都是最长项


def test_years_includes_record_years(data_dir):
    from datetime import date

    checkin.init()
    _mark("2024-05-01")
    assert checkin.years(today=date(2026, 12, 26))[:3] == [2026, 2025, 2024]


# --------------------------------------------------------------------------
# 接口
# --------------------------------------------------------------------------
def test_page_renders(client):
    status, body = _get(client, "/checkin")
    assert status == 200
    assert "学习打卡" in body
    assert "heat-grid" in body
    # 371 个格子 = 53 周 × 7 天
    assert body.count('class="heat-cell') >= 371
    # 未签到时要有表单
    assert "签到 · 开始学习" in body


def test_page_has_tab(client):
    """底部导航里有打卡入口。

    0.1.6 把 tab 改成了「图标 + 文字」的竖排结构，断言不能再匹配
    `href="...">文字</a>` 这种连写形式，改成分别检查 href 和 aria-label。
    """
    _, body = _get(client, "/checkin")
    assert 'href="/checkin"' in body
    assert 'aria-label="打卡"' in body


def test_api_start_end_roundtrip(client):
    status, data = _post(client, "/api/checkin/start",
                         {"subject": "linux", "content": "chmod", "mastery": "一般"})
    assert status == 200
    assert data["ok"] is True
    assert data["start_at"]

    # 重复签到 → 409
    status, data = _post(client, "/api/checkin/start", {"subject": "linux"})
    assert status == 409
    assert data["ok"] is False

    status, data = _post(client, "/api/checkin/end", {"mastery": "基本掌握"})
    assert status == 200
    assert data["ok"] is True
    assert "minutes" in data

    # 再签退 → 409
    status, data = _post(client, "/api/checkin/end", {})
    assert status == 409


def test_api_state(client):
    status, body = _get(client, "/api/checkin")
    assert status == 200
    payload = json.loads(body)
    assert payload["ok"] is True
    assert "open" in payload
    assert "server_now" in payload


def test_page_shows_running_state(client):
    _post(client, "/api/checkin/start", {"subject": "k8s", "content": "QoS"})
    status, body = _get(client, "/checkin")
    assert status == 200
    assert "学习中" in body
    assert "签退并记录" in body
    # 秒表要有挂载点
    assert 'id="checkin-elapsed"' in body


def test_page_year_param(client):
    status, body = _get(client, "/checkin?year=2025")
    assert status == 200
    assert "2025" in body


def test_page_bad_year_falls_back(client):
    status, body = _get(client, "/checkin?year=abc")
    assert status == 200
    assert "heat-grid" in body
