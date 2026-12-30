"""提醒 + 薄弱点分析 + 间隔重复复习的回归测试。

重点锁的几件事（都是踩过坑的）
------------------------------
1. daily/weekly 弹过之后要**推进 next_run**，不能置 done —— 否则弹一次就永久消失
2. once 弹过要置 done
3. 同一条提醒同一天只弹一次（last_fired_on 去重）
4. 用户跳过几天不开 App，回来要能补上
5. 间隔重复：答对推进、答错退回第一档
6. 薄弱点三条结论各自独立，不揉成一个分数
"""
from __future__ import annotations

import http.client
import sqlite3
import urllib.parse
from datetime import date, timedelta
from pathlib import Path

import pytest

from pylearn.engine import insights, reminder

D = date(2026, 1, 5)      # 固定的"今天"，避免测试依赖真实日期


@pytest.fixture
def db(tmp_path):
    return tmp_path / "t.db"


# ══════════════════════ 提醒：增 ══════════════════════

def test_add_once(db):
    rid = reminder.add("交作业", "once", on=D, db=db)
    items = reminder.all_reminders(db)
    assert len(items) == 1
    assert items[0]["title"] == "交作业"
    assert items[0]["next_run"] == D.isoformat()


def test_add_empty_title_rejected(db):
    assert reminder.add("   ", db=db) is None
    assert reminder.all_reminders(db) == []


def test_add_daily(db):
    reminder.add("每天刷题", "daily", on=D, db=db)
    assert reminder.all_reminders(db)[0]["kind"] == "daily"


def test_add_weekly_with_weekday(db):
    """2026-01-05 是周一。"""
    reminder.add("每周一复盘", "weekly", on=D, weekday=0, db=db)
    r = reminder.all_reminders(db)[0]
    assert r["kind"] == "weekly"
    assert r["weekday"] == 0


# ══════════════════════ 提醒：到期 ══════════════════════

def test_due_on_time(db):
    reminder.add("交作业", "once", on=D, db=db)
    assert len(reminder.due(D, db=db)) == 1


def test_not_due_before(db):
    reminder.add("交作业", "once", on=D + timedelta(days=3), db=db)
    assert reminder.due(D, db=db) == []


def test_overdue_still_due(db):
    """过期没处理的，回来还要弹。"""
    reminder.add("交作业", "once", on=D - timedelta(days=5), db=db)
    assert len(reminder.due(D, db=db)) == 1


# ══════════════════════ 提醒：弹出后 ══════════════════════

def test_once_done_after_shown(db):
    """once 弹完就结束。"""
    rid = reminder.add("交作业", "once", on=D, db=db)
    reminder.mark_shown([rid], D, db)
    assert reminder.due(D, db=db) == []
    assert reminder.all_reminders(db)[0]["done"] == 1


def test_daily_advances_not_done(db):
    """daily 弹完要滚到明天，不能置 done。"""
    rid = reminder.add("每天刷题", "daily", on=D, db=db)
    reminder.mark_shown([rid], D, db)
    r = reminder.all_reminders(db)[0]
    assert r["done"] == 0
    assert r["next_run"] == (D + timedelta(days=1)).isoformat()


def test_daily_next_day_due(db):
    rid = reminder.add("每天刷题", "daily", on=D, db=db)
    reminder.mark_shown([rid], D, db)
    assert len(reminder.due(D + timedelta(days=1), db=db)) == 1


def test_weekly_rolls_to_next_week(db):
    """每周一，标记后应滚到下周一（不是明天）。"""
    rid = reminder.add("每周复盘", "weekly", on=D, weekday=0, db=db)
    reminder.mark_shown([rid], D, db)
    assert reminder.all_reminders(db)[0]["next_run"] == (D + timedelta(days=7)).isoformat()


def test_same_day_no_duplicate(db):
    """同一天不重复弹（这是"稍后"的实现基础）。"""
    rid = reminder.add("每天刷题", "daily", on=D, db=db)
    reminder.mark_shown([rid], D, db)
    assert reminder.due(D, db=db) == []      # 今天不再弹


def test_skip_days_catches_up(db):
    """用户隔了几天不开 App，回来要能补上。"""
    rid = reminder.add("每天刷题", "daily", on=D, db=db)
    reminder.mark_shown([rid], D, db)
    # 直接跳到 4 天后
    later = D + timedelta(days=4)
    assert len(reminder.due(later, db=db)) == 1
    reminder.mark_shown([rid], later, db)
    assert reminder.all_reminders(db)[0]["next_run"] == (later + timedelta(days=1)).isoformat()


# ══════════════════════ 提醒：完成 / 稍后 / 删除 ══════════════════════

def test_complete_once(db):
    rid = reminder.add("交作业", "once", on=D, db=db)
    reminder.complete(rid, db)
    r = reminder.all_reminders(db)[0]
    assert r["done"] == 1
    assert r["hit_count"] == 1


def test_complete_daily_advances_and_counts(db):
    rid = reminder.add("每天刷题", "daily", on=D, db=db)
    reminder.complete(rid, db)
    r = reminder.all_reminders(db)[0]
    assert r["done"] == 0
    assert r["hit_count"] == 1
    assert r["next_run"] > D.isoformat()


def test_dismiss_defers_today_only(db):
    rid = reminder.add("每天刷题", "daily", on=D, db=db)
    reminder.dismiss(rid, db, D)
    assert reminder.due(D, db=db) == []                       # 今天不弹
    assert len(reminder.due(D + timedelta(days=1), db=db)) == 1  # 明天还来
    # 稍后不推进 next_run —— 只是今天不再骚扰
    assert reminder.all_reminders(db)[0]["next_run"] == D.isoformat()


def test_delete(db):
    rid = reminder.add("交作业", on=D, db=db)
    assert reminder.delete(rid, db) is True
    assert reminder.all_reminders(db) == []
    assert reminder.delete(rid, db) is False


def test_pending_count(db):
    reminder.add("a", on=D, db=db)
    rid = reminder.add("b", on=D, db=db)
    assert reminder.pending_count(db) == 2
    reminder.complete(rid, db)
    assert reminder.pending_count(db) == 1


# ══════════════════════ 间隔重复 ══════════════════════

def _make_wrong(db, key="py-1", lesson="py-basics", solved=0):
    with sqlite3.connect(db) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS wrong_book
                     (exercise_key TEXT PRIMARY KEY, lesson_id TEXT, prompt TEXT,
                      your_answer TEXT, expected TEXT, solved INTEGER, updated_at TEXT)""")
        c.execute("INSERT OR REPLACE INTO wrong_book VALUES(?,?,?,?,?,?,?)",
                  (key, lesson, "题目", "错答", "正解", solved, "2026-01-01T10:00:00"))


def test_sync_from_wrong_book(db):
    _make_wrong(db)
    assert insights.sync_from_wrong_book(db, D) == 1
    assert insights.sync_from_wrong_book(db, D) == 0     # 幂等
    assert len(insights.due_reviews(D, db=db)) == 1


def test_sync_skips_solved(db):
    _make_wrong(db, solved=1)
    assert insights.sync_from_wrong_book(db, D) == 0


def test_first_review_due_immediately(db):
    _make_wrong(db)
    insights.sync_from_wrong_book(db, D)
    assert len(insights.due_reviews(D, db=db)) == 1


def test_correct_advances_stage(db):
    _make_wrong(db)
    insights.sync_from_wrong_book(db, D)
    r = insights.record_review("py-1", True, db, D)
    assert r["stage"] == 1
    assert r["days_until"] == insights.REVIEW_INTERVALS[1]      # 3 天
    assert r["next_due"] == (D + timedelta(days=3)).isoformat()


def test_stage_progression(db):
    """连对的间隔递进：3 → 7 → 15 → 30 → 30 天。

    设计说明：首次复习就在当天（错题当天就再看一眼，不需要等），
    所以第 1 次答对后 stage 0→1，用 REVIEW_INTERVALS[1]=3 天。
    REVIEW_INTERVALS[0]=1 只用在"答错退回"时（明天再来）。
    """
    _make_wrong(db)
    insights.sync_from_wrong_book(db, D)
    expect = [3, 7, 15, 30, 30]
    d = D
    for i, gap in enumerate(expect):
        r = insights.record_review("py-1", True, db, d)
        assert r["days_until"] == gap, f"第 {i + 1} 次应对应 {gap} 天，实得 {r['days_until']}"
        d = date.fromisoformat(r["next_due"])


def test_wrong_resets_stage(db):
    """答错退回第一档（明天再来）。"""
    _make_wrong(db)
    insights.sync_from_wrong_book(db, D)
    insights.record_review("py-1", True, db, D)         # stage 1
    insights.record_review("py-1", True, db, D)         # stage 2
    r = insights.record_review("py-1", False, db, D)
    assert r["stage"] == 0
    assert r["days_until"] == insights.REVIEW_INTERVALS[0]   # 1 天


def test_not_due_before_interval(db):
    _make_wrong(db)
    insights.sync_from_wrong_book(db, D)
    insights.record_review("py-1", True, db, D)         # 下次 +3 天
    assert insights.due_reviews(D + timedelta(days=2), db=db) == []
    assert len(insights.due_reviews(D + timedelta(days=3), db=db)) == 1


def test_clear_review(db):
    _make_wrong(db)
    insights.sync_from_wrong_book(db, D)
    insights.clear_review("py-1", db)
    assert insights.due_reviews(D, db=db) == []


def test_review_stats(db):
    _make_wrong(db, "k1")
    _make_wrong(db, "k2")
    insights.sync_from_wrong_book(db, D)
    insights.record_review("k1", True, db, D)
    insights.record_review("k2", False, db, D)
    s = insights.review_stats(db, D)
    assert s["total"] == 2
    assert s["correct"] == 1
    assert s["wrong"] == 1
    assert s["accuracy"] == 50.0


def test_review_stats_empty(db):
    s = insights.review_stats(db, D)
    assert s["total"] == 0
    assert s["accuracy"] == 0.0


# ══════════════════════ 薄弱点分析 ══════════════════════

def _seed(db, sessions: list[tuple[str, str, str, int]],
          wrong: list[tuple[str, str]] | None = None):
    """造数据：sessions=[(day, subject, mastery, minutes)]，wrong=[(key, lesson)]"""
    with sqlite3.connect(db) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS checkin_session
                     (id INTEGER PRIMARY KEY, day TEXT, start_at TEXT, end_at TEXT,
                      subject TEXT, subject_name TEXT, content TEXT, mastery TEXT,
                      minutes INTEGER, note TEXT, created_at TEXT)""")
        for day, subj, mastery, m in sessions:
            c.execute("""INSERT INTO checkin_session
                         (day,start_at,subject,subject_name,mastery,minutes,created_at)
                         VALUES(?,?,?,?,?,?,?)""",
                      (day, day + "T10:00:00", subj, subj.upper(), mastery, m,
                       day + "T10:00:00"))
        c.execute("""CREATE TABLE IF NOT EXISTS wrong_book
                     (exercise_key TEXT PRIMARY KEY, lesson_id TEXT, prompt TEXT,
                      your_answer TEXT, expected TEXT, solved INTEGER, updated_at TEXT)""")
        for k, lid in (wrong or []):
            c.execute("INSERT OR REPLACE INTO wrong_book VALUES(?,?,?,?,?,0,?)",
                      (k, lid, "题", "x", "y", "2026-01-01T10:00:00"))


def test_weaknesses_empty(db):
    """没数据时不能崩，要标 empty。"""
    w = insights.weaknesses(db, today=D)
    assert w["empty"] is True
    assert w["findings"] == []


def test_weaknesses_time_imbalance(db):
    """一个科目远少于其他 → 命中 time 结论。"""
    _seed(db, [
        (D.isoformat(), "py", "基本掌握", 240),
        (D.isoformat(), "py", "基本掌握", 240),
        (D.isoformat(), "linux", "基本掌握", 10),
    ])
    w = insights.weaknesses(db, today=D)
    kinds = {f["kind"] for f in w["findings"]}
    assert "time" in kinds
    time_f = [f for f in w["findings"] if f["kind"] == "time"]
    assert any("linux" in f["subject"] or "LINUX" in f["text"] for f in time_f)


def test_weaknesses_wrong_concentration(db):
    """错题集中在一个科目 → 命中 wrong 结论。"""
    _seed(db, [(D.isoformat(), "py", "基本掌握", 60)],
          wrong=[(f"py-{i}", "py-basics") for i in range(4)])
    w = insights.weaknesses(db, today=D)
    kinds = {f["kind"] for f in w["findings"]}
    assert "wrong" in kinds


def test_weaknesses_mastery(db):
    """自评"没懂/有点懵"超过 1/3 → 命中 mastery 结论。"""
    _seed(db, [
        (D.isoformat(), "py", "没懂", 30),
        (D.isoformat(), "py", "有点懵", 30),
        (D.isoformat(), "py", "基本掌握", 30),
    ])
    w = insights.weaknesses(db, today=D)
    kinds = {f["kind"] for f in w["findings"]}
    assert "mastery" in kinds


def test_weaknesses_totals(db):
    _seed(db, [
        (D.isoformat(), "py", "基本掌握", 120),
        (D.isoformat(), "py", "没懂", 60),
    ])
    w = insights.weaknesses(db, today=D)
    assert w["totals"]["minutes"] == 180
    assert w["totals"]["sessions"] == 2
    assert w["totals"]["weak_mastery"] == 1


def test_weaknesses_respects_since_days(db):
    """区间外的数据不参与统计。"""
    old = (D - timedelta(days=60)).isoformat()
    new = D.isoformat()
    _seed(db, [(old, "py", "基本掌握", 999), (new, "py", "基本掌握", 60)])
    w = insights.weaknesses(db, since_days=30, today=D)
    assert w["totals"]["minutes"] == 60


def test_weaknesses_subject_breakdown_has_pct(db):
    _seed(db, [(D.isoformat(), "py", "基本掌握", 300)])
    w = insights.weaknesses(db, today=D)
    assert w["by_subject"][0]["minutes_pct"] == 100.0


# ══════════════════════ 学习节奏 ══════════════════════

def test_pace_forecast(db):
    _seed(db, [(D.isoformat(), "py", "基本掌握", 120)])
    p = insights.pace_forecast(db, D, since_days=14)
    assert p["minutes_total"] == 120
    assert p["minutes_per_day"] == round(120 / 14, 1)
    assert p["active_days"] == 1


def test_pace_forecast_empty(db):
    p = insights.pace_forecast(db, D)
    assert p["minutes_total"] == 0
    assert p["minutes_per_day"] == 0


# ══════════════════════ 页面 ══════════════════════

def _req(base, path, method="GET", form=None):
    u = urllib.parse.urlparse(base + path)
    conn = http.client.HTTPConnection(u.hostname, u.port, timeout=15)
    body = urllib.parse.urlencode(form) if form is not None else None
    headers = {"Content-Type": "application/x-www-form-urlencoded"} if form is not None else {}
    conn.request(method, u.path + (("?" + u.query) if u.query else ""),
                 body=body, headers=headers)
    r = conn.getresponse()
    text = r.read().decode("utf-8")
    status = r.status
    hdrs = dict(r.getheaders())
    conn.close()
    return status, text, hdrs


def test_reminder_page_ok(client):
    status, body, _ = _req(client, "/reminder")
    assert status == 200
    assert "提醒" in body


def test_insights_page_ok(client):
    status, body, _ = _req(client, "/insights")
    assert status == 200
    assert "薄弱点" in body


def test_reminder_add_redirect(client):
    status, _, hdrs = _req(client, "/reminder/add", "POST", {
        "title": "测试提醒", "kind": "daily", "date": "2026-01-05",
    })
    assert status == 303
    assert "/reminder" in hdrs.get("Location", "")


def test_reminder_add_empty_title_ok(client):
    """空标题不写库但也不报错。"""
    status, _, _ = _req(client, "/reminder/add", "POST", {"title": "  "})
    assert status == 303


def test_me_has_entries(client):
    _, body, _ = _req(client, "/me")
    assert "/reminder" in body
    assert "/insights" in body
