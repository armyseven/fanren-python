"""签到模块测试：签到/签退、时长计算、连续天数、热力图、接口。"""

from __future__ import annotations

import http.client
import json
import re
import sqlite3
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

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


# ==========================================================================
# 月度趋势（折线图数据源）
#
# 关键约束：**没有记录的月份必须补零**。折线图需要连续的时间轴，
# 跳月会让线「折」到不相邻的位置，看起来像数据突变。
# ==========================================================================

def _seed_monthly(db, rows):
    """往库里塞几条已签退的记录。rows = [(day, minutes), ...]"""
    checkin.init(db)
    with sqlite3.connect(db) as conn:
        for day, mins in rows:
            conn.execute(
                "INSERT INTO checkin_session "
                "(day,start_at,end_at,subject,subject_name,content,mastery,minutes,note,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (day, f"{day} 20:00:00", f"{day} 21:00:00",
                 "py", "Python", "练习", "熟练", mins, "", f"{day} 20:00:00"),
            )


def test_trend_returns_requested_length(tmp_path):
    trend = checkin.monthly_trend(tmp_path / "p.db", today=date(2026, 12, 28), months=12)
    assert len(trend) == 12


def test_trend_ends_at_current_month(tmp_path):
    trend = checkin.monthly_trend(tmp_path / "p.db", today=date(2026, 12, 28))
    assert trend[-1]["ym"] == "2026-12"
    assert trend[0]["ym"] == "2026-01"


def test_trend_crosses_year_boundary(tmp_path):
    """12 个月跨年时，起点要退到上一年 —— 不能用 `year - 1` 硬减。"""
    trend = checkin.monthly_trend(tmp_path / "p.db", today=date(2026, 3, 15), months=12)
    assert trend[0]["ym"] == "2025-04"
    assert trend[-1]["ym"] == "2026-03"


def test_trend_sums_minutes_by_month(tmp_path):
    db = tmp_path / "p.db"
    _seed_monthly(db, [("2026-11-01", 30), ("2026-11-15", 45), ("2026-12-01", 60)])
    by = {t["ym"]: t["value"] for t in
          checkin.monthly_trend(db, today=date(2026, 12, 28))}
    assert by["2026-11"] == 75
    assert by["2026-12"] == 60


def test_trend_fills_gap_months_with_zero(tmp_path):
    """没记录的月份补 0，不跳月。"""
    db = tmp_path / "p.db"
    _seed_monthly(db, [("2026-01-05", 30), ("2026-12-05", 60)])
    by = {t["ym"]: t["value"] for t in
          checkin.monthly_trend(db, today=date(2026, 12, 28))}
    assert by["2026-01"] == 30
    assert by["2026-06"] == 0       # 中间月份必须有占位
    assert by["2026-12"] == 60


def test_trend_excludes_running_sessions(tmp_path):
    """未签退（end_at 为 NULL）的不算 —— 时长还没定。"""
    db = tmp_path / "p.db"
    checkin.init(db)
    with sqlite3.connect(db) as conn:
        conn.execute(
            "INSERT INTO checkin_session "
            "(day,start_at,end_at,subject,subject_name,content,mastery,minutes,note,created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("2026-12-01", "2026-12-01 20:00:00", None,
             "py", "Python", "练习", "熟练", 999, "", "2026-12-01 20:00:00"))
    trend = checkin.monthly_trend(db, today=date(2026, 12, 28))
    assert trend[-1]["value"] == 0


def test_trend_label_is_chinese_month(tmp_path):
    trend = checkin.monthly_trend(tmp_path / "p.db", today=date(2026, 12, 28))
    assert trend[0]["label"] == "1月"
    assert trend[-1]["label"] == "12月"


def test_trend_empty_db_all_zero(tmp_path):
    trend = checkin.monthly_trend(tmp_path / "p.db", today=date(2026, 12, 28))
    assert all(t["value"] == 0 for t in trend)


def test_trend_ignores_old_records(tmp_path):
    """超出窗口的记录不能算进最近 N 个月。"""
    db = tmp_path / "p.db"
    _seed_monthly(db, [("2025-06-01", 500), ("2026-12-01", 60)])
    trend = checkin.monthly_trend(db, today=date(2026, 12, 28), months=12)
    assert trend[-1]["value"] == 60
    assert all(t["value"] != 500 for t in trend)


# ==========================================================================
# 页面里的动效挂载点（回归测试）
#
# 这些选择器是 motion.js 的入口 —— 少了任何一个，对应的动效就静默失效，
# 而且不报错（JS 里都是 `if (!el) return`）。所以要用测试钉住。
# ==========================================================================

def test_checkin_has_chart_mounts(client):
    status, body = _get(client, "/checkin")
    assert status == 200
    # 折线图：滚动容器 / 数据点 / 计数器 / 数据源
    assert "chart-scroll" in body
    assert "chart-point" in body
    assert "odo-digits" in body
    assert 'class="chart-data"' in body
    # y 轴刻度
    assert "chart-yscale" in body


def test_checkin_chart_data_is_valid_json(client):
    """图表数据放在 <script type="application/json"> 里。

    ⚠️ 回归点：第一版放在 `data-points="..."` 属性上，`|tojson` 输出的
    双引号提前终结了 HTML 属性，JS 拿到的只是 `[{"`，JSON.parse 抛错 ——
    计数器一个都不建，图表完全没有交互。
    """
    status, body = _get(client, "/checkin")
    assert status == 200
    m = re.search(r'<script type="application/json" class="chart-data">(.*?)</script>',
                  body, re.S)
    assert m, "找不到 chart-data script 标签"
    data = json.loads(m.group(1))
    assert isinstance(data, list) and len(data) == 12
    assert set(data[0]) >= {"label", "value", "ym"}


def test_checkin_chart_points_match_data(client):
    """数据点数要和月份数一致 —— 否则磁吸会吸到空位。"""
    status, body = _get(client, "/checkin")
    assert status == 200
    m = re.search(r'<script type="application/json" class="chart-data">(.*?)</script>',
                  body, re.S)
    n_months = len(json.loads(m.group(1)))
    # ⚠️ 点现在带修饰类（is-first / is-last），不能按 `class="chart-point"`
    # 精确匹配 —— 那样首尾两个点会漏掉。按 token 计数。
    n_points = len(re.findall(r'class="chart-point(?:\s[^"]*)?"', body))
    assert n_points == n_months, f"点 {n_points} != 月份 {n_months}"


def test_checkin_has_depth_layer(client):
    """景深分层的挂载点。"""
    status, body = _get(client, "/checkin")
    assert "depth-layer" in body


def test_checkin_activity_list_is_cylinder(data_dir):
    """学习活动列表要挂圆柱卷收。

    ⚠️ 这个测试必须**先造一条记录**：整段列表在 `{% if checkin_groups %}`
    里，空库时模板根本不渲染，断言会假失败（测的不是「有没有挂类名」，
    而是「有没有数据」）。
    """
    import datetime

    from pylearn.engine import checkin as _c

    db = data_dir / "progress.db"
    _c.init(db)
    today = datetime.date.today().isoformat()
    with sqlite3.connect(db) as conn:
        conn.execute(
            "INSERT INTO checkin_session "
            "(day,start_at,end_at,subject,subject_name,content,mastery,minutes,note,created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (today, f"{today} 20:00:00", f"{today} 21:00:00",
             "py", "Python", "练习", "熟练", 60, "", f"{today} 20:00:00"))

    from pylearn.server import make_server
    import threading
    import time as _t

    httpd = make_server("127.0.0.1", 0)
    th = threading.Thread(target=httpd.serve_forever, daemon=True)
    th.start()
    port = httpd.server_address[1]
    deadline = _t.time() + 5
    while _t.time() < deadline:
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
            conn.request("GET", "/checkin")
            resp = conn.getresponse()
            body = resp.read().decode("utf-8")
            conn.close()
            break
        except OSError:
            _t.sleep(0.05)
    httpd.shutdown()

    assert "cylinder-list" in body
    assert "cylinder-item" in body


# ==========================================================================
# 「我的」页的动效挂载点
# ==========================================================================

def test_me_has_morph_mounts(client):
    """流体形变的挂载点。

    motion.js 里全是 `if (!el) return`，少一个选择器对应的动效就静默失效。
    """
    status, body = _get(client, "/me")
    assert status == 200
    assert "morph-trigger" in body
    assert "morph-panel" in body
    assert "morph-backdrop" in body


def test_me_has_sheet_mounts(client):
    """底部抽屉的挂载点 + 启动按钮。"""
    status, body = _get(client, "/me")
    assert status == 200
    assert "sheet-handle" in body
    assert "sheet-backdrop" in body
    assert "sheet-launcher" in body


def test_base_loads_motion_js(client):
    """base.html 必须引入 motion.js，否则所有动效都不生效。"""
    status, body = _get(client, "/")
    assert status == 200
    assert "/static/motion.js" in body


def test_index_has_stagger_and_se(client):
    """课程页要有交错入场 + 共享元素转场的挂载点。"""
    status, body = _get(client, "/")
    assert status == 200
    assert "stagger" in body
    assert "data-se" in body


# ==========================================================================
# 动效的「可读性红线」—— 这组数值被真机打回过，钉住防回归
# ==========================================================================

def test_depth_blur_is_subtle():
    """景深模糊上限必须很小。

    ⚠️ 第一版用 3.2px，包住多行内容的 section 在滚到边缘时**整片糊掉**，
    文字全部不可读。景深只做暗示，不做滤镜特效 —— 上限 1.4px。
    """
    css = Path("pylearn/static/motion.js").read_text()
    assert "* 1.4 : 0" in css, "景深模糊上限被改大了？超过 ~1.5px 会糊掉文字"
    assert "* 3.2 : 0" not in css, "3.2px 的模糊会让内容不可读"


def test_cylinder_rotation_is_readable():
    """圆柱卷收的旋转角/渐隐必须保守。

    ⚠️ 34° / 0.72 渐隐时，边缘项几乎看不见且文字倾斜到难辨认。
    这个效果是「提示列表还在延伸」，不是把边缘内容藏起来。
    """
    css = Path("pylearn/static/motion.js").read_text()
    assert "const MAX_ROT = 20;" in css, "旋转角过大（>25°）会让文字难辨认"
    assert "const MAX_DIM = 0.34;" in css, "渐隐过强（>0.5）会让边缘项看不见"


def test_touch_action_on_drag_source():
    """拖拽源必须有 `touch-action: none`。

    ⚠️ 不加这个，Android WebView 会把触摸当滚动处理，
    甚至不派发 `pointermove` —— 表现为「按住了但拖不动」。
    """
    css = Path("pylearn/static/app.css").read_text()
    assert "touch-action: none" in css


def test_leading_zeros_are_dimmed():
    """计数器的前导零要淡化，不能直接显示。

    ⚠️ 直接 padStart 会显示成「0900 分钟」，用户看到的就是错值；
    不补零又会让数字宽度抖动。淡化是折中。
    """
    js = Path("pylearn/static/motion.js").read_text()
    assert "firstSig" in js
    # 0.05：0.18 在真机上还能看出灰影，用户仍会读成错值
    assert "'0.05'" in js


def test_motion_js_loaded_before_close_body(client):
    """motion.js 用 defer 加载，且必须在 app.js 之后（依赖它在前面定义的工具）。"""
    status, body = _get(client, "/")
    assert status == 200
    i_app = body.index("app.js")
    i_motion = body.index("motion.js")
    assert i_app < i_motion, "motion.js 必须在 app.js 之后加载"


def test_chart_odo_digits_scoped(client):
    """计数器只挂在 .odo-digits 上。

    ⚠️ 挂在 .chart-value 上会连 .chart-value-month / .chart-value-unit
    一起清空 —— 月份标签和单位会永久消失。
    """
    js = Path("pylearn/static/motion.js").read_text()
    assert "$('.odo-digits', wrap)" in js


def test_chart_points_have_snap_align():
    """数据点必须有 scroll-snap-align（磁吸的基础）。"""
    css = Path("pylearn/static/app.css").read_text()
    assert "scroll-snap-align: center" in css
    assert "scroll-snap-type: x proximity" in css


def test_perspective_is_large_enough():
    """perspective 必须远大于元素宽度。

    ⚠️ 900px 配 358px 宽的卡片（只有 2.5 倍），7° 倾斜就会让边缘明显变形，
    真机上像「卡片在翻」。经验值是元素宽度的 5~8 倍。
    """
    css = Path("pylearn/static/app.css").read_text()
    assert "perspective: 900px" not in css, "900px 会让卡片倾斜时明显变形"
    assert "perspective: 2400px" in css
    assert "perspective: 2600px" in css

def test_chart_tooltip_embedded_in_point(client):
    """tooltip 必须是点的子元素 —— 这是 0.2.12 的修复，防回归。

    历史：0.2.10/0.2.11 用「全局一个 tip + JS 算 left」的方案，
    tip 挂在 .chart-body、点在 .chart-plot（canvas 被拉宽到 984px），
    两套定位上下文换算时写入的 left 恒为 644px（body 只有 324px），
    气泡永远飞出卡片，用户看不到「12月」。改成内嵌后纯 CSS 定位，
    不需要任何坐标计算。
    """
    status, body = _get(client, "/checkin")
    assert status == 200
    # 每个点内部要有 chart-tip
    assert body.count('class="chart-tip"') == 12
    # 不能再有全局单例 tip（直接挂在 chart-body 下的空 tip）
    assert '<div class="chart-tip"></div>' not in body


def test_chart_tooltip_has_first_last_markers(client):
    """首尾两点必须有 is-first / is-last —— 气泡内收防出血。"""
    status, body = _get(client, "/checkin")
    assert status == 200
    assert "is-first" in body
    assert "is-last" in body


def test_chart_yscale_css_defined():
    """y 轴标尺三个 class 必须有 CSS 定义。

    历史：模板写了 .chart-yscale / .chart-ymax / .chart-yzero，
    CSS 里从未定义 → 它们是普通块级元素，最大值(579) 和 0 上下堆叠
    显示在大数字下方，看起来像第二行「579 0」（用户反馈的核心 bug）。
    """
    css = (Path(__file__).parent.parent / "pylearn" / "static" / "app.css").read_text()
    assert ".chart-yscale {" in css, "chart-yscale 缺样式"
    assert ".chart-ymax" in css, "chart-ymax 缺样式"
    assert ".chart-yzero" in css, "chart-yzero 缺样式"
    # 必须是绝对定位（否则占文档流，会挤在大数字下面）
    m = re.search(r"\.chart-yscale \{([^}]*)\}", css, re.S)
    assert m and "position: absolute" in m.group(1), "chart-yscale 必须是 absolute"


def test_chart_value_unit_and_month_have_css():
    """「分钟」「12月」两个标签必须有独立字号。

    历史：这两个 class 在 CSS 里从未定义 → 继承 .chart-value 的 34px/700，
    与大数字一样大、挤成一坨。
    """
    css = (Path(__file__).parent.parent / "pylearn" / "static" / "app.css").read_text()
    u = re.search(r"\.chart-value-unit \{([^}]*)\}", css, re.S)
    m = re.search(r"\.chart-value-month \{([^}]*)\}", css, re.S)
    assert u and "font-size" in u.group(1), "chart-value-unit 缺 font-size"
    assert m and "font-size" in m.group(1), "chart-value-month 缺 font-size"


def test_chart_value_not_overflow_hidden():
    """.chart-value 不能 overflow:hidden —— 那会裁掉单位/月份标签。

    历史：height:34px + overflow:hidden 把「分钟」「12月」裁掉只剩上半截，
    用户截图里看到的「579 0」残影就是这么来的。
    """
    css = (Path(__file__).parent.parent / "pylearn" / "static" / "app.css").read_text()
    m = re.search(r"\.chart-value \{([^}]*)\}", css, re.S)
    assert m, "找不到 .chart-value"
    assert "overflow: hidden" not in m.group(1), ".chart-value 不该 overflow:hidden"
