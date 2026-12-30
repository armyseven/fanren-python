"""提醒事项：本地 SQLite + 打开 App 时检查到期。

设计取舍
--------
1. **为什么不用系统通知栏**：Android 的定时通知要 AlarmManager + BroadcastReceiver
   + 通知渠道，全是 Java/Kotlin 原生代码，Briefcase 里调不到。而且"提醒"这个
   场景用户本来就会打开 App（学习类 App），打开时弹一条到位就够了。
   → 真要系统通知是另一个量级的工作，先不做。

2. **提醒存 SQLite**，和打卡/错题同一个库（paths.db_path()），不另起文件。

3. 三种提醒类型：
   - once      一次性（如"周五交作业"）
   - daily     每天（如"每天刷 20 题"）
   - weekly    每周几（如"每周一复盘"）
   用 NEXT_RUN 字段预计算下次触发时间，检查时只比 now >= next_run，不重算规则。

4. 到期后怎么处理：
   - once → done=1，不再弹
   - daily/weekly → 重新算下次 next_run，并记一次 hit

5. **去重**：同一条提醒在同一天只弹一次（last_fired_on），避免用户开一次 App
   连点几次"稍后"就刷屏。
"""
from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS reminder (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT NOT NULL,
    detail        TEXT NOT NULL DEFAULT '',
    kind          TEXT NOT NULL DEFAULT 'once',   -- once|daily|weekly
    weekday       INTEGER,                        -- kind=weekly 用，0=周一
    next_run      TEXT,                           -- ISO 日期，到点触发
    last_fired_on TEXT,                           -- 最后一次弹出的日期
    done          INTEGER NOT NULL DEFAULT 0,
    hit_count     INTEGER NOT NULL DEFAULT 0,     -- 累计完成次数
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_reminder_next ON reminder(next_run, done);
"""

KINDS = {"once": "一次", "daily": "每天", "weekly": "每周"}


def _connect(db: Path | None) -> sqlite3.Connection:
    from ..platform import paths
    p = Path(db) if db is not None else Path(paths.db_path())
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init(db: Path | None = None) -> None:
    with closing(_connect(db)) as conn:
        conn.executescript(_SCHEMA)
        conn.commit()


def _iso(d: date) -> str:
    return d.isoformat()


def add(title: str, kind: str = "once", detail: str = "",
        on: date | None = None, weekday: int | None = None,
        db: Path | None = None) -> int | None:
    """新增提醒。返回 id；标题为空返回 None。"""
    title = (title or "").strip()
    if not title:
        return None
    init(db)
    kind = kind if kind in KINDS else "once"
    on = on or date.today()
    wd = weekday if (kind == "weekly" and weekday is not None and 0 <= weekday <= 6) else None
    if kind == "weekly" and wd is None:
        wd = on.weekday()

    with closing(_connect(db)) as conn, conn:
        cur = conn.execute(
            """INSERT INTO reminder(title, detail, kind, weekday, next_run)
               VALUES (?,?,?,?,?)""",
            (title, detail.strip(), kind, wd, _iso(on)))
        return int(cur.lastrowid)


def _next_after(d: date, kind: str, weekday: int | None) -> date | None:
    """从 d 起算下一次触发日。once 返回 None（不再重复）。"""
    if kind == "daily":
        return d + timedelta(days=1)
    if kind == "weekly" and weekday is not None:
        # 下次同一星期几
        delta = (weekday - d.weekday()) % 7
        return d + timedelta(days=delta if delta else 7)
    return None


def due(now: date | None = None, db: Path | None = None,
        limit: int = 20) -> list[dict]:
    """当前到期的提醒。

    判定：done=0 且 next_run <= now 且 last_fired_on != now（今天没弹过）。
    """
    now = now or date.today()
    init(db)
    with closing(_connect(db)) as conn:
        rows = conn.execute(
            """SELECT * FROM reminder
               WHERE done = 0
                 AND next_run IS NOT NULL
                 AND next_run <= ?
                 AND (last_fired_on IS NULL OR last_fired_on != ?)
               ORDER BY next_run, created_at
               LIMIT ?""",
            (_iso(now), _iso(now), limit)).fetchall()
        return [dict(r) for r in rows]


def mark_shown(ids: list[int], on: date | None = None, db: Path | None = None) -> None:
    """标记"今天已弹过"，并推进重复提醒的 next_run。

    ⚠️ 这里对 daily/weekly 是**推进 next_run**而不是简单置 done=1 ——
       否则周期提醒弹一次就永久消失。
       once 类则置 done=1（弹完就结束）。
    """
    on = on or date.today()
    if not ids:
        return
    init(db)
    with closing(_connect(db)) as conn, conn:
        for rid in ids:
            row = conn.execute(
                "SELECT kind, weekday, next_run FROM reminder WHERE id=?",
                (rid,)).fetchone()
            if not row:
                continue
            kind = row["kind"]
            base = date.fromisoformat(row["next_run"]) if row["next_run"] else on
            nxt = _next_after(max(base, on), kind, row["weekday"])
            if nxt is None:
                conn.execute(
                    """UPDATE reminder
                       SET last_fired_on=?, done=1 WHERE id=?""",
                    (_iso(on), rid))
            else:
                conn.execute(
                    """UPDATE reminder
                       SET last_fired_on=?, next_run=? WHERE id=?""",
                    (_iso(on), _iso(nxt), rid))


def complete(rid: int, db: Path | None = None) -> None:
    """用户点了"完成了"。对 once 直接置 done；重复类只记 hit 并推进下次。"""
    init(db)
    with closing(_connect(db)) as conn, conn:
        row = conn.execute(
            "SELECT kind, weekday, next_run FROM reminder WHERE id=?", (rid,)).fetchone()
        if not row:
            return
        today = date.today()
        base = date.fromisoformat(row["next_run"]) if row["next_run"] else today
        nxt = _next_after(max(base, today), row["kind"], row["weekday"])
        if nxt is None:
            conn.execute("UPDATE reminder SET done=1, hit_count=hit_count+1 WHERE id=?", (rid,))
        else:
            conn.execute(
                """UPDATE reminder
                   SET next_run=?, hit_count=hit_count+1, last_fired_on=?
                   WHERE id=?""",
                (_iso(nxt), _iso(today), rid))


def dismiss(rid: int, db: Path | None = None,
            on: date | None = None) -> None:
    """「稍后」：当天不再弹，但保留（下次到期还会来）。

    ⚠️ on 参数是可注入的（测试要用固定日期），默认今天。
       注意它写的是 last_fired_on，不是推进 next_run ——
       这样"稍后"只是不再骚扰今天，明天到期照常弹。
    """
    init(db)
    with closing(_connect(db)) as conn, conn:
        conn.execute("UPDATE reminder SET last_fired_on=? WHERE id=?",
                     (_iso(on or date.today()), rid))


def delete(rid: int, db: Path | None = None) -> bool:
    init(db)
    with closing(_connect(db)) as conn, conn:
        cur = conn.execute("DELETE FROM reminder WHERE id=?", (rid,))
        return cur.rowcount > 0


def all_reminders(db: Path | None = None) -> list[dict]:
    init(db)
    with closing(_connect(db)) as conn:
        rows = conn.execute(
            "SELECT * FROM reminder ORDER BY done, next_run IS NULL, next_run, created_at"
        ).fetchall()
        return [dict(r) for r in rows]


def pending_count(db: Path | None = None) -> int:
    init(db)
    with closing(_connect(db)) as conn:
        return int(conn.execute(
            "SELECT COUNT(*) FROM reminder WHERE done = 0").fetchone()[0])
