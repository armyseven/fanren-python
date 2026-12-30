"""签到（学习打卡）：学习前签到、学完签退，按天累计时长。

为什么不塞进 `lesson_progress`：
- 课时进度回答的是「哪一课学完了」，签到回答的是「哪天学了多久」，粒度不同；
- 一次学习常常横跨多个科目（刷 20 道 Linux + 20 道 K8s），按课时记会把同一次
  学习拆成好几份，日时长就对不上了。

数据结构是一张「学习时段」表：一次签到到一次签退 = 一行。未签退的行
`end_at IS NULL`，即「学习中」；签退时把时长算出来写进 `minutes`。
热力图、连续天数、科目分布全部从这张表聚合，不额外维护计数表 ——
计数表一旦和明细不一致，就没法修了。
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

from pylearn.engine import progress
from pylearn.platform import paths

SCHEMA = """
CREATE TABLE IF NOT EXISTS checkin_session (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    day          TEXT NOT NULL,                 -- 本地日期 YYYY-MM-DD
    start_at     TEXT NOT NULL,                 -- 签到时刻，本地 ISO
    end_at       TEXT,                          -- 签退时刻；NULL = 仍在学习中
    subject      TEXT NOT NULL DEFAULT '',      -- 科目 key（py/linux/...）
    subject_name TEXT NOT NULL DEFAULT '',      -- 科目显示名，冗余一份免得联表
    content      TEXT NOT NULL DEFAULT '',      -- 学了什么（用户自己写）
    mastery      TEXT NOT NULL DEFAULT '',      -- 学习情况：没懂/一般/基本掌握/熟练
    minutes      INTEGER NOT NULL DEFAULT 0,    -- 本次时长；未签退时为 0
    note         TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_checkin_day ON checkin_session(day);
"""

#: 按「本日累计时长（分钟）」分档，对应热力图 4 档绿色。
#: 0 档是「没有记录」，不参与分档。
LEVEL_MAX = (30, 60, 120)   # <=30 → 1 档；<=60 → 2 档；<=120 → 3 档；其余 4 档

_inited: set[str] = set()


def _key(db: Path | None) -> str:
    return str(db or paths.db_path())


def init(db: Path | None = None) -> None:
    """建表。幂等，且每个库路径只跑一次（省掉每次请求的 executescript）。"""
    key = _key(db)
    if key in _inited:
        return
    with closing(progress.connect(db)) as conn, conn:
        conn.executescript(SCHEMA)
    _inited.add(key)


def now_local() -> datetime:
    """本地时间（不带时区）。签到记录的是「人看到的钟点」，不存 UTC。"""
    return datetime.now()


def today_str() -> str:
    return now_local().strftime("%Y-%m-%d")


def human_minutes(m: int | float | None) -> str:
    m = int(m or 0)
    if m <= 0:
        return "0 分"
    h, mm = divmod(m, 60)
    if h and mm:
        return f"{h} 小时 {mm} 分"
    if h:
        return f"{h} 小时"
    return f"{mm} 分"


def level_of(minutes: int | float | None) -> int:
    m = int(minutes or 0)
    if m <= 0:
        return 0
    for idx, cap in enumerate(LEVEL_MAX, start=1):
        if m <= cap:
            return idx
    return len(LEVEL_MAX) + 1


# --------------------------------------------------------------------------
# 读写
# --------------------------------------------------------------------------
def open_session(db: Path | None = None) -> dict | None:
    """当前进行中的那次签到（未签退）。理论上最多一条。"""
    init(db)
    with closing(progress.connect(db)) as conn:
        row = conn.execute(
            "SELECT * FROM checkin_session WHERE end_at IS NULL "
            "ORDER BY id DESC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def start(subject: str = "", subject_name: str = "", content: str = "",
          mastery: str = "", note: str = "", now: datetime | None = None,
          db: Path | None = None) -> dict:
    """签到。已有进行中的签到时拒绝，避免一次学习被拆成两段。"""
    init(db)
    moment = now or now_local()
    with closing(progress.connect(db)) as conn, conn:
        dup = conn.execute(
            "SELECT id, start_at FROM checkin_session WHERE end_at IS NULL "
            "ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if dup:
            raise AlreadyCheckedIn(dup["start_at"])
        cur = conn.execute(
            """INSERT INTO checkin_session
               (day, start_at, end_at, subject, subject_name, content, mastery,
                minutes, note, created_at)
               VALUES (?, ?, NULL, ?, ?, ?, ?, 0, ?, ?)""",
            (moment.strftime("%Y-%m-%d"), moment.isoformat(timespec="seconds"),
             subject, subject_name, content.strip(), mastery.strip(), note.strip(),
             moment.isoformat(timespec="seconds")),
        )
        sid = cur.lastrowid
    return {"id": sid, "start_at": moment.isoformat(timespec="seconds"),
            "day": moment.strftime("%Y-%m-%d")}


def end(subject: str | None = None, subject_name: str | None = None,
        content: str | None = None, mastery: str | None = None,
        note: str | None = None,
        now: datetime | None = None, db: Path | None = None) -> dict | None:
    """签退。把时长算出来落库；没有进行中的签到时返回 None。"""
    init(db)
    moment = now or now_local()
    with closing(progress.connect(db)) as conn, conn:
        row = conn.execute(
            "SELECT * FROM checkin_session WHERE end_at IS NULL "
            "ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if not row:
            return None
        started = datetime.fromisoformat(row["start_at"])
        seconds = max(0, (moment - started).total_seconds())
        # 向上取整：学了 40 秒也算 1 分钟，否则「签到了但没记录」会让用户困惑。
        # 但 0 秒（签到后立刻签退，或手滑点两下）记 0 —— 记 1 分钟是编数据。
        minutes = max(1, int((seconds + 59) // 60)) if seconds >= 1 else 0
        conn.execute(
            """UPDATE checkin_session SET
                 end_at = ?, minutes = ?,
                 subject = COALESCE(?, subject),
                 subject_name = COALESCE(?, subject_name),
                 content = COALESCE(?, content),
                 mastery = COALESCE(?, mastery),
                 note = COALESCE(?, note)
               WHERE id = ?""",
            (moment.isoformat(timespec="seconds"), minutes,
             subject, subject_name,
             content.strip() if content is not None else None,
             mastery.strip() if mastery is not None else None,
             note.strip() if note is not None else None,
             row["id"]),
        )
    return {"id": row["id"], "minutes": minutes,
            "start_at": row["start_at"],
            "end_at": moment.isoformat(timespec="seconds")}


class AlreadyCheckedIn(Exception):
    """重复签到。带上次签到时刻，页面直接提示「你从 X 点就在学」。"""

    def __init__(self, start_at: str):
        super().__init__(f"已有一次进行中的签到（{start_at}）")
        self.start_at = start_at


# --------------------------------------------------------------------------
# 查询
# --------------------------------------------------------------------------
def today_sessions(db: Path | None = None, day: str | None = None) -> list[dict]:
    init(db)
    target = day or today_str()
    with closing(progress.connect(db)) as conn:
        rows = conn.execute(
            "SELECT * FROM checkin_session WHERE day = ? ORDER BY start_at",
            (target,),
        ).fetchall()
    return [dict(r) for r in rows]


def day_minutes(day: str | None = None, db: Path | None = None) -> int:
    init(db)
    target = day or today_str()
    with closing(progress.connect(db)) as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(minutes), 0) FROM checkin_session WHERE day = ?",
            (target,),
        ).fetchone()
    return int(row[0] or 0)


def year_minutes(year: int, db: Path | None = None) -> dict[str, int]:
    """`{ 'YYYY-MM-DD': 分钟 }`，只含有记录的日期。"""
    init(db)
    with closing(progress.connect(db)) as conn:
        rows = conn.execute(
            "SELECT day, SUM(minutes) AS m FROM checkin_session "
            "WHERE day LIKE ? AND minutes > 0 GROUP BY day",
            (f"{year}-%",),
        ).fetchall()
    return {r["day"]: int(r["m"] or 0) for r in rows}


def all_days(db: Path | None = None) -> list[str]:
    """所有有记录的日期（升序）。用来算连续天数和年份列表。"""
    init(db)
    with closing(progress.connect(db)) as conn:
        rows = conn.execute(
            "SELECT DISTINCT day FROM checkin_session WHERE minutes > 0 ORDER BY day"
        ).fetchall()
    return [r["day"] for r in rows]


def streak(today: date | None = None, db: Path | None = None) -> int:
    """连续签到天数。今天还没签不算断 —— 一天没结束就不该判死。"""
    today = today or date.today()
    have = set(all_days(db))
    cursor = today
    if cursor.isoformat() not in have:
        cursor -= timedelta(days=1)
    n = 0
    while cursor.isoformat() in have:
        n += 1
        cursor -= timedelta(days=1)
    return n


def longest_streak(db: Path | None = None) -> int:
    days = sorted(date.fromisoformat(d) for d in all_days(db))
    best = run = 0
    prev: date | None = None
    for d in days:
        run = run + 1 if prev and (d - prev).days == 1 else 1
        best = max(best, run)
        prev = d
    return best


def summary(db: Path | None = None, today: date | None = None) -> dict:
    today = today or date.today()
    init(db)
    days = all_days(db)
    with closing(progress.connect(db)) as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(minutes), 0) AS m "
            "FROM checkin_session WHERE end_at IS NOT NULL"
        ).fetchone()
        month_prefix = today.strftime("%Y-%m")
        mrow = conn.execute(
            "SELECT COALESCE(SUM(minutes), 0) FROM checkin_session WHERE day LIKE ?",
            (f"{month_prefix}%",),
        ).fetchone()
        yrow = conn.execute(
            "SELECT COUNT(DISTINCT day) FROM checkin_session "
            "WHERE minutes > 0 AND day LIKE ?",
            (f"{today.year}-%",),
        ).fetchone()
    total_minutes = int(row["m"] or 0)
    total_days = len(days)
    return {
        "sessions": int(row["n"] or 0),
        "total_minutes": total_minutes,
        "total_days": total_days,
        "total_text": human_minutes(total_minutes),
        "month_minutes": int(mrow[0] or 0),
        "month_text": human_minutes(mrow[0]),
        "year_days": int(yrow[0] or 0),
        "streak": streak(today, db),
        "longest_streak": longest_streak(db),
        "avg_minutes": round(total_minutes / total_days) if total_days else 0,
    }


def monthly_trend(db: Path | None = None, today: date | None = None,
                  months: int = 12) -> list[dict]:
    """按月聚合学习时长，给折线图用。

    返回最近 `months` 个月（含本月），每项 `{"label": "1月", "value": 分钟}`。

    ⚠️ 没有记录的月份也要占位（value=0）—— 折线图要连续的时间轴，
    跳月会让线「折」到不相邻的位置，看起来像数据突变。

    为什么在 Python 里补零而不是 SQL：SQLite 没有 generate_series，
    用递归 CTE 能写但可读性差，而且这里数据量极小（12 行）。
    """
    today = today or date.today()
    init(db)

    # 起点：months-1 个月前
    y, m = today.year, today.month
    for _ in range(months - 1):
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    start_prefix = f"{y:04d}-{m:02d}"

    with closing(progress.connect(db)) as conn:
        rows = conn.execute(
            "SELECT substr(day, 1, 7) AS ym, COALESCE(SUM(minutes), 0) AS mins "
            "FROM checkin_session WHERE end_at IS NOT NULL AND day >= ? "
            "GROUP BY ym ORDER BY ym",
            (start_prefix + "-01",),
        ).fetchall()

    by_month = {r["ym"]: int(r["mins"] or 0) for r in rows}

    out: list[dict] = []
    cy, cm = y, m
    for _ in range(months):
        key = f"{cy:04d}-{cm:02d}"
        out.append({
            "label": f"{cm}月",
            "ym": key,
            "value": by_month.get(key, 0),
        })
        cm += 1
        if cm == 13:
            cm = 1
            cy += 1
    return out


def years(db: Path | None = None, today: date | None = None) -> list[int]:
    """右侧年份列表。

    0.3.0 把「最多 10 年」放开到 100 年（万年历需求）。
    取今年往前 100 年，或第一条记录的年份（更早的话），取更早者。
    没有记录时默认给「今年往前 10 年」—— 空列表太长没意义。
    """
    today = today or date.today()
    days = all_days(db)
    first = date.fromisoformat(days[0]).year if days else today.year - 10
    # ⚠️ 用 min 不用 max：max 会取较晚的年份，10 年 < 100 年限制，
    #    结果永远只返回今年（0.3.0 踩过这个坑）。
    oldest = min(first, today.year - 100)
    return list(range(today.year, oldest - 1, -1))


def subject_breakdown(year: int | None = None, db: Path | None = None) -> list[dict]:
    """按科目的学习时长分布（默认今年）。"""
    init(db)
    prefix = f"{year}-%" if year else "%"
    with closing(progress.connect(db)) as conn:
        rows = conn.execute(
            """SELECT COALESCE(NULLIF(subject_name, ''), '未分类') AS name,
                      SUM(minutes) AS m,
                      COUNT(DISTINCT day) AS d
               FROM checkin_session
               WHERE minutes > 0 AND day LIKE ?
               GROUP BY name ORDER BY m DESC""",
            (prefix,),
        ).fetchall()
    items = [{"name": r["name"], "minutes": int(r["m"] or 0),
              "days": int(r["d"] or 0), "text": human_minutes(r["m"])}
             for r in rows]
    top = items[0]["minutes"] if items else 0
    for it in items:
        it["pct"] = round(it["minutes"] / top * 100) if top else 0
    return items


def recent_days(limit: int = 30, db: Path | None = None) -> list[dict]:
    """最近 N 个有记录的日期，每天带当天各次时段。"""
    init(db)
    with closing(progress.connect(db)) as conn:
        rows = conn.execute(
            "SELECT * FROM checkin_session ORDER BY day DESC, start_at DESC LIMIT 300"
        ).fetchall()
    grouped: dict[str, list[dict]] = {}
    for r in rows:
        grouped.setdefault(r["day"], []).append(dict(r))
    out = []
    for day in sorted(grouped, reverse=True)[:limit]:
        items = grouped[day]
        minutes = sum(int(i["minutes"] or 0) for i in items)
        # 明细也走 human_minutes：否则日总写「1 小时 30 分」、明细写「90 分」，
        # 同一屏两种口径，用户会以为算错了。
        for it in items:
            it["minutes_text"] = human_minutes(it["minutes"]) if it["minutes"] else ""
        out.append({
            "day": day,
            "weekday": "一二三四五六日"[date.fromisoformat(day).weekday()],
            "minutes": minutes,
            "text": human_minutes(minutes),
            "level": level_of(minutes),
            "sessions": items,
        })
    return out


def calendar(year: int | None = None, today: date | None = None,
             db: Path | None = None) -> dict:
    """一年 53 周的签到热力图数据（周日为一周第一天，和 GitHub 一致）。

    为什么用「确定性铺满整年」而不是只画有记录的日期：
    热力图的价值在于「空着的地方」—— 一眼看出哪段断了。
    """
    today = today or date.today()
    year = year or today.year
    minutes = year_minutes(year, db)

    def dow_sun(d: date) -> int:
        return (d.weekday() + 1) % 7

    first = date(year, 1, 1)
    start = first - timedelta(days=dow_sun(first))
    last = date(year, 12, 31)
    end = last + timedelta(days=6 - dow_sun(last))

    weeks: list[list[dict]] = []
    cursor = start
    while cursor <= end:
        week = []
        for i in range(7):
            d = cursor + timedelta(days=i)
            m = minutes.get(d.isoformat(), 0)
            week.append({
                "date": d,
                "iso": d.isoformat(),
                "col": len(weeks) + 2,   # 第 1 列是星期标签，第 1 周从第 2 列起
                "row": i + 1,
                "title": f"{d.month}月{d.day}日 · {human_minutes(m)}"
                         if m else f"{d.month}月{d.day}日 · 无记录",
                "minutes": m,
                "level": level_of(m),
                "future": d > today,
                "outside": d.year != year,
            })
        weeks.append(week)
        cursor += timedelta(days=7)

    # 月份标签：落在「该月 1 号所在的那一周」，且与上一个标签至少隔 4 周，
    # 否则 11px 的格子塞不下两个中文月名，会叠在一起。
    months: list[dict] = []
    last_week = -99
    for wi, week in enumerate(weeks):
        for cell in week:
            d = cell["date"]
            if d.year == year and d.day == 1 and wi - last_week >= 4:
                months.append({"label": f"{d.month}月", "week": wi})
                last_week = wi

    days_with_record = sum(1 for c in (x for w in weeks for x in w)
                           if not c["outside"] and c["minutes"] > 0)
    return {
        "year": year,
        "weeks": weeks,
        "cols": len(weeks),
        "months": months,
        "days_with_record": days_with_record,
        "total_minutes": sum(minutes.values()),
        "total_text": human_minutes(sum(minutes.values())),
        "today": today.isoformat(),
    }
