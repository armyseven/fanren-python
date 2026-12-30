"""万年历：农历、节日、节气、纪念日的回归测试。

这些测试锁住的是「数据正确性」——日历页最难测的就是日期对不对，
一旦 lunar-python 升级或节日表被改错，界面上很难看出来。
"""
from __future__ import annotations

import http.client
import json
import re
import urllib.parse
from datetime import date
from pathlib import Path

import pytest

from pylearn.engine import calendar_lunar as cal


# ══════════════════ 单日信息 ══════════════════

@pytest.mark.parametrize("d,lunar,festival", [
    (date(2026, 1, 1), "冬月十三", "元旦"),
    (date(2026, 2, 17), "正月初一", "春节"),
    (date(2026, 6, 19), "五月初五", "端午节"),
    (date(2026, 9, 25), "八月十五", "中秋节"),
    (date(2026, 10, 1), "八月廿一", "国庆节"),
])
def test_day_info_lunar_and_festival(d, lunar, festival):
    info = cal.day_info(d)
    assert info.lunar == lunar, f"{d} 农历应为 {lunar}，实得 {info.lunar}"
    assert festival in info.festivals, f"{d} 应含 {festival}，实得 {info.festivals}"


def test_day_info_ganzhi_zodiac():
    """2026 是丙午马年。"""
    info = cal.day_info(date(2026, 12, 30))
    assert info.gan_zhi == "丙午"
    assert info.zodiac == "马"


def test_day_info_jieqi():
    """清明是节气，不是普通节日。"""
    info = cal.day_info(date(2026, 4, 5))
    assert info.jieqi == "清明"


def test_day_info_weekend():
    assert cal.day_info(date(2026, 9, 26)).is_weekend is True   # 周六
    assert cal.day_info(date(2026, 9, 25)).is_weekend is False  # 周五


def test_day_info_is_today():
    assert cal.day_info(date.today()).is_today is True
    assert cal.day_info(date(2000, 1, 1)).is_today is False


# ══════════════════ 除夕 ══════════════════

@pytest.mark.parametrize("d", [
    date(2026, 2, 16),   # 腊月廿九（2026 年腊月只有廿九天）
    date(2025, 1, 28),   # 腊月廿九
])
def test_chuxi_is_day_before_spring(d):
    """除夕 = 春节前一天，可能是廿九也可能是三十，不能只认三十。"""
    info = cal.day_info(d)
    assert "除夕" in info.festivals, f"{d} 应为除夕，实得 {info.festivals}"
    nxt = date.fromordinal(d.toordinal() + 1)
    assert "春节" in cal.day_info(nxt).festivals, "除夕次日必须是春节"


# ══════════════════ 浮动节日 ══════════════════

def test_mothers_day_2026():
    """2026 年母亲节 = 5 月第 2 个周日 = 5 月 10 日。"""
    assert "母亲节" in cal.day_info(date(2026, 5, 10)).festivals
    assert "母亲节" not in cal.day_info(date(2026, 5, 3)).festivals


def test_thanksgiving_2026():
    """2026 年感恩节 = 11 月第 4 个周四 = 11 月 26 日。"""
    assert "感恩节（美）" in cal.day_info(date(2026, 11, 26)).festivals


def test_fathers_day_2026():
    """2026 年父亲节 = 6 月第 3 个周日 = 6 月 21 日。"""
    assert "父亲节" in cal.day_info(date(2026, 6, 21)).festivals


# ══════════════════ 月度数据 ══════════════════

def test_month_festivals_september_2026():
    """2026 年 9 月应有：抗战胜利纪念日、白露、教师节、九一八、秋分、中秋。"""
    fests = cal.month_festivals(2026, 9)
    all_names = set()
    for f in fests:
        all_names.update(f["festivals"])
        if f["jieqi"]:
            all_names.add(f["jieqi"])
    for want in ("抗战胜利纪念日", "白露", "教师节", "九一八事变纪念日",
                 "秋分", "中秋节"):
        assert want in all_names, f"9 月应含 {want}"


def test_calendar_month_42_cells():
    """日历网格固定 6 行 × 7 列 = 42 格。"""
    cells = cal.calendar_month(2026, 9)
    assert len(cells) == 42


def test_calendar_month_seven_columns_aligned():
    """每 7 格是一周，且第一格必须是周一。"""
    cells = cal.calendar_month(2026, 9)
    for i in range(0, 42, 7):
        row = cells[i:i + 7]
        d0 = date.fromisoformat(row[0]["date"])
        assert d0.weekday() == 0, f"第 {i // 7 + 1} 行首日应为周一"


def test_calendar_month_in_month_flags():
    """9 月应有 30 个 in_month 格。"""
    cells = cal.calendar_month(2026, 9)
    assert sum(1 for c in cells if c["in_month"]) == 30


# ══════════════════ 纪念日 CRUD ══════════════════

@pytest.fixture
def tmpdb(tmp_path):
    return tmp_path / "cal.db"


def test_note_add_and_query(tmpdb):
    nid = cal.add_note("2026-05-20", "结婚纪念日", "anniversary", 1, "每年", tmpdb)
    notes = cal.notes_on("2026-05-20", tmpdb)
    assert len(notes) == 1
    assert notes[0]["title"] == "结婚纪念日"
    assert notes[0]["repeat_year"] == 1


def test_note_repeat_year(tmpdb):
    """每年重复的项，在别的年份同一天也要出现。"""
    cal.add_note("2026-05-20", "结婚纪念日", "anniversary", 1, "", tmpdb)
    assert len(cal.notes_on("2027-05-20", tmpdb)) == 1
    assert len(cal.notes_on("2030-05-20", tmpdb)) == 1


def test_note_not_repeated(tmpdb):
    """不勾「每年」的只在当天出现。"""
    cal.add_note("2026-12-31", "跨年", "note", 0, "", tmpdb)
    assert len(cal.notes_on("2026-12-31", tmpdb)) == 1
    assert len(cal.notes_on("2027-12-31", tmpdb)) == 0


def test_note_idempotent(tmpdb):
    """同一天的同一标题不重复插入。"""
    cal.add_note("2026-05-20", "纪念日", "note", 0, "", tmpdb)
    cal.add_note("2026-05-20", "纪念日", "note", 0, "", tmpdb)
    assert len(cal.all_notes(tmpdb)) == 1


def test_note_delete(tmpdb):
    nid = cal.add_note("2026-05-20", "纪念日", "note", 0, "", tmpdb)
    assert cal.del_note(nid, tmpdb) is True
    assert cal.all_notes(tmpdb) == []
    assert cal.del_note(nid, tmpdb) is False


def test_upcoming_notes_sorted(tmpdb):
    """未来 90 天的纪念日按天数升序。"""
    cal.add_note("2027-01-10", "远的", "note", 0, "", tmpdb)
    cal.add_note("2027-01-02", "近的", "note", 0, "", tmpdb)
    items = cal.upcoming_notes(date(2027, 1, 1), 90, tmpdb)
    assert [i["title"] for i in items] == ["近的", "远的"]
    assert items[0]["days_left"] == 1


def test_upcoming_notes_excludes_past(tmpdb):
    cal.add_note("2020-01-01", "很久以前", "note", 0, "", tmpdb)
    assert cal.upcoming_notes(date(2026, 12, 30), 90, tmpdb) == []


# ══════════════════ 春节倒计时 ══════════════════

def test_chunjie_offset():
    """距下个春节的天数。

    2026-12-30 → 2027 春节(2/6) = 38 天
    2026-09-25 → 2027 春节(2/6) = 134 天
    2026-02-17（春节当天）= 0 天
    """
    assert cal.chunjie_offset(date(2026, 12, 30)) == 38
    assert cal.chunjie_offset(date(2026, 9, 25)) == 134


def test_chunjie_offset_on_spring_day():
    """春节当天返回 0。"""
    assert cal.chunjie_offset(date(2026, 2, 17)) == 0


# ══════════════════ 节日简称 ══════════════════

def test_festival_short_names():
    """长节日名在格子里要用简称，否则被截断成「抗战胜…」。"""
    cells = cal.calendar_month(2026, 9)
    texts = {c["date"]: c["festival"] for c in cells if c["festival"]}
    assert texts.get("2026-09-03") == "抗战胜利"
    assert texts.get("2026-09-18") == "九一八"
    # 短名原样保留
    assert texts.get("2026-09-25") == "中秋节"
    # 但全名仍保留在 festivals 里
    cell03 = next(c for c in cells if c["date"] == "2026-09-03")
    assert "抗战胜利纪念日" in cell03["festivals"]


# ══════════════════ 页面 ══════════════════

def _req(base: str, path: str, method: str = "GET",
         form: dict | None = None) -> tuple[int, str, dict]:
    """发请求，返回 (status, body, headers)。

    conftest 的 client fixture 给的是 base_url 字符串（不是 httpx.Client），
    跟 test_checkin.py 里的做法保持一致，用 http.client。
    """
    u = urllib.parse.urlparse(base + path)
    conn = http.client.HTTPConnection(u.hostname, u.port, timeout=15)
    body = None
    headers = {}
    if form is not None:
        body = urllib.parse.urlencode(form)
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    conn.request(method, u.path + (("?" + u.query) if u.query else ""),
                 body=body, headers=headers)
    resp = conn.getresponse()
    text = resp.read().decode("utf-8")
    status = resp.status
    hdrs = dict(resp.getheaders())
    conn.close()
    return status, text, hdrs


def test_calendar_page_ok(client):
    status, body, _ = _req(client, "/calendar")
    assert status == 200
    assert "万年历" in body


def test_calendar_page_specific_month(client):
    status, body, _ = _req(client, "/calendar?year=2026&month=9")
    assert status == 200
    assert "2026 年 9 月" in body
    # 9 月应有的节日
    assert "中秋节" in body
    assert "教师节" in body


def test_calendar_page_clamps_invalid_year(client):
    """年份超范围要夹回合法区间，不能 500。"""
    assert _req(client, "/calendar?year=99999&month=9")[0] == 200
    assert _req(client, "/calendar?year=abc&month=xyz")[0] == 200
    assert _req(client, "/calendar?year=0&month=0")[0] == 200


def test_calendar_add_note(client):
    """POST 新增纪念日 → 303 重定向。"""
    status, _, hdrs = _req(client, "/calendar/note/add", "POST", {
        "date": "2026-09-25", "title": "测试节日",
        "kind": "festival", "repeat_year": "1", "note": "",
    })
    assert status == 303
    assert "/calendar" in hdrs.get("Location", "")


def test_calendar_add_note_empty_title_ignored(client):
    """空标题不写库，但仍 303 回去（不报错）。"""
    status, _, _ = _req(client, "/calendar/note/add", "POST", {
        "date": "2026-09-25", "title": "   ", "kind": "note",
    })
    assert status == 303


def test_calendar_add_note_bad_date_ignored(client):
    status, _, _ = _req(client, "/calendar/note/add", "POST", {
        "date": "不是日期", "title": "x", "kind": "note",
    })
    assert status == 303


def test_calendar_me_has_entry(client):
    """「我的」页要有万年历入口。"""
    status, body, _ = _req(client, "/me")
    assert status == 200
    assert "/calendar" in body


def test_checkin_years_stops_at_first_record():
    """打卡页年份只列到有记录的最早那年，不列没用过 App 的年份。

    0.3.0 曾经无脑往前推 100 年（配合万年历的 1901-2100），结果打卡页
    出现 2026 到 1926 一整屏，最老 70 年一条记录都没有。
    """
    from pylearn.engine import checkin
    ys = checkin.years()
    # 今年必须是第一项
    assert ys[0] == date.today().year
    # 不能凭空多出没有记录的年份：没数据时只该有今年
    assert all(y <= date.today().year for y in ys)
    # 严格递减
    assert ys == sorted(ys, reverse=True)


def test_checkin_years_with_history(db=None):
    """有历史记录时，从今年列到最早那条记录的年份。"""
    import tempfile
    from pathlib import Path as P
    from pylearn.engine import checkin

    tmp = P(tempfile.mkdtemp()) / "t.db"
    checkin.init(tmp)
    # 造 2024 年的一条记录
    with __import__("sqlite3").connect(tmp) as c:
        c.execute("""INSERT INTO checkin_session
                     (day,start_at,end_at,subject,subject_name,content,mastery,minutes,created_at)
                     VALUES(?,?,?,?,?,?,?,?,?)""",
                  ("2024-06-15", "2024-06-15T10:00:00", "2024-06-15T11:00:00",
                   "py", "Python", "", "基本掌握", 60, "2024-06-15T10:00:00"))
    ys = checkin.years(tmp, today=date(2026, 12, 30))
    assert ys == [2026, 2025, 2024], f"应为 2026→2024，实得 {ys}"
