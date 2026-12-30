"""薄弱点分析 + 错题复习计划。

用规则算，不调模型。理由很实在：让 LLM 判断"哪科教得少、哪题型错得多"，
它会一本正经地胡说。这几件事本来就是聚合统计，SQL 算出来比任何模型都准，
而且离线、不花钱、每条结论都能指回具体数字。

数据来源（全在本地 SQLite，不新增采集）
- `wrong_book`      错题：lesson_id / exercise_key / prompt / solved / updated_at
- `checkin_session` 打卡：subject / subject_name / mastery / minutes / day
- `lesson_progress` 进度：lesson_id / status / score / max_score / attempts

薄弱点怎么算
只看三个维度，各自给结论，不加权成一个分数。合成一个数看着清爽，但用户
看到"薄弱指数 37"没法行动。分开说，他才知道该去补哪科：

1. 时间：本科时长占比低于平均的一半 → "投入不足"
2. 正确率：本科未解决错题占比 ≥40% → "错题集中"
3. 掌握度：自评"没懂/有点懵"占比 ≥1/3 → "理解吃紧"

一个科目可以同时命中多条（既投入少又错题多，很常见），所以不做互斥。

复习计划（间隔重复）
SM-2 的简化版。完整 SM-2 要维护每张卡的 ease factor 和连续正确次数，对一个
错题本来说是过度设计，记错一个字段整条链就歪了。

  首次：错题当天（当天再看一眼，不等）
  之后：+3 天 → +7 天 → +15 天 → +30 天 → 之后固定 30 天

答对升一档，间隔拉长；答错退回第一档，明天再来。REVIEW_INTERVALS 里那个
1 天只给"答错"用。区间按 3/7/15/30 取整，因为人要安排时间，"2.3 天后来复习"
没人记得住。
"""
from __future__ import annotations

import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

#: 间隔重复的复习间隔（天）。索引 = 已复习次数。
REVIEW_INTERVALS = [1, 3, 7, 15, 30]

#: 自评"理解吃紧"的标签
WEAK_MASTERY = {"没懂", "有点懵"}


def _connect(db: Path | None) -> sqlite3.Connection:
    from ..platform import paths
    p = Path(db) if db is not None else Path(paths.db_path())
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init(db: Path | None = None) -> None:
    """建表。

    ⚠️ 除了自己的 review_state，还要兜底建 checkin_session / wrong_book：
       本模块会读这两张表，而它们分别由 checkin / progress 模块创建。
       单独跑 insights（比如测试、或用户还没打过卡）时会 no such table。
       用 CREATE TABLE IF NOT EXISTS 不会覆盖已有定义。
    """
    with closing(_connect(db)) as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS checkin_session (
            id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL,
            start_at TEXT NOT NULL, end_at TEXT, subject TEXT NOT NULL DEFAULT '',
            subject_name TEXT NOT NULL DEFAULT '', content TEXT NOT NULL DEFAULT '',
            mastery TEXT NOT NULL DEFAULT '', minutes INTEGER NOT NULL DEFAULT 0,
            note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS wrong_book (
            exercise_key TEXT PRIMARY KEY, lesson_id TEXT NOT NULL,
            prompt TEXT NOT NULL, your_answer TEXT NOT NULL,
            expected TEXT NOT NULL DEFAULT '', solved INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL
        );
        """)
        # 复习计划单独一张表，不往 wrong_book 加字段。wrong_book 记的是
        # "这道题错过"，review_state 记的是"下次什么时候复习"，两件事的
        # 生命周期不一样：错题可能永久保留，复习计划会随掌握程度退出。
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS review_state (
            exercise_key TEXT PRIMARY KEY,
            lesson_id    TEXT NOT NULL DEFAULT '',
            prompt       TEXT NOT NULL DEFAULT '',
            stage        INTEGER NOT NULL DEFAULT 0,   -- 已复习到第几档
            due_on       TEXT NOT NULL,                -- 下次复习日
            last_review  TEXT,                         -- 上次复习日
            correct_count INTEGER NOT NULL DEFAULT 0,
            wrong_count  INTEGER NOT NULL DEFAULT 0,
            updated_at   TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_review_due ON review_state(due_on);
        """)
        conn.commit()


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ══════════════════════ 薄弱点分析 ══════════════════════

def weaknesses(db: Path | None = None,
               since_days: int = 30,
               today: date | None = None) -> dict:
    """返回三条独立结论 + 原始数据。不揉成一个分数。

    返回结构
    --------
    {
      "since": "2026-12-01",
      "by_subject": [
         {"subject": "py", "name": "Python", "minutes": 540,
          "minutes_pct": 62.1, "wrong_open": 3, "wrong_total": 8,
          "wrong_pct": 37.5, "weak_mastery": 2, "sessions": 6},
         ...
      ],
      "findings": [
         {"kind": "time", "subject": "linux", "name": "Linux",
          "text": "Linux 只占总时长 8%，低于平均一半"},
         {"kind": "wrong", "subject": "py", "name": "Python",
          "text": "Python 占未解决错题 60%（3/5）"},
         ...
      ],
      "totals": {"minutes": 870, "sessions": 9, "wrong_open": 5, "weak_mastery": 3},
      "empty": False
    }
    """
    today = today or date.today()
    since = today - timedelta(days=since_days)
    init(db)

    with closing(_connect(db)) as conn:
        # 1) 打卡数据（按科目聚合）
        rows = conn.execute(
            """SELECT COALESCE(NULLIF(subject,''),'未分类') AS subj,
                      COALESCE(NULLIF(subject_name,''),'未分类') AS name,
                      SUM(minutes) AS minutes,
                      COUNT(*) AS sessions,
                      SUM(CASE WHEN mastery IN ('没懂','有点懵') THEN 1 ELSE 0 END) AS weak
               FROM checkin_session
               WHERE day >= ? AND minutes > 0
               GROUP BY subj, name
               ORDER BY minutes DESC""",
            (since.isoformat(),)).fetchall()
        time_map = {r["subj"]: dict(r) for r in rows}

        # 2) 错题数据（按 lesson_id 前缀归科目）
        wrong_rows = conn.execute(
            """SELECT lesson_id, solved FROM wrong_book""").fetchall()

    # 错题归属科目：lesson_id 形如 "py-basics-1"，前缀就是科目 key
    wrong_total: dict[str, int] = defaultdict(int)
    wrong_open: dict[str, int] = defaultdict(int)
    for r in wrong_rows:
        subj = (r["lesson_id"] or "").split("-")[0] or "未分类"
        wrong_total[subj] += 1
        if not r["solved"]:
            wrong_open[subj] += 1

    # 合并科目集合
    subjects = set(time_map) | set(wrong_total) | set(wrong_open)
    total_minutes = sum(v.get("minutes") or 0 for v in time_map.values())
    total_sessions = sum(int(v.get("sessions") or 0) for v in time_map.values())
    total_wrong_open = sum(wrong_open.values())
    total_weak = sum(int(v.get("weak") or 0) for v in time_map.values())

    by_subject = []
    for s in subjects:
        t = time_map.get(s, {})
        m = int(t.get("minutes") or 0)
        wt = wrong_total.get(s, 0)
        wo = wrong_open.get(s, 0)
        by_subject.append({
            "subject": s,
            "name": t.get("name") or s,
            "minutes": m,
            "minutes_pct": round(m / total_minutes * 100, 1) if total_minutes else 0.0,
            "wrong_total": wt,
            "wrong_open": wo,
            "wrong_pct": round(wo / total_wrong_open * 100, 1) if total_wrong_open else 0.0,
            "weak_mastery": int(t.get("weak") or 0),
            "sessions": int(t.get("sessions") or 0),
        })
    by_subject.sort(key=lambda x: (-x["wrong_open"], -x["minutes"]))

    findings = _make_findings(by_subject, total_minutes, total_sessions,
                              total_wrong_open, total_weak)

    return {
        "since": since.isoformat(),
        "days": since_days,
        "by_subject": by_subject,
        "findings": findings,
        "totals": {
            "minutes": total_minutes,
            "sessions": total_sessions,
            "wrong_open": total_wrong_open,
            "weak_mastery": total_weak,
        },
        "empty": total_sessions == 0 and not wrong_rows,
    }


def _make_findings(by_subject: list[dict], total_minutes: int, total_sessions: int,
                   total_wrong_open: int, total_weak: int) -> list[dict]:
    """生成三条独立结论。每条单独成立，不互相推导。"""
    out: list[dict] = []
    n = len([s for s in by_subject if s["sessions"] > 0])
    if not n:
        return out

    avg_pct = 100 / n

    # 1) 时间投入：低于均值一半
    for s in by_subject:
        if s["sessions"] and s["minutes_pct"] < avg_pct / 2:
            out.append({
                "kind": "time", "subject": s["subject"], "name": s["name"],
                "text": (f"{s['name']} 只占总时长 {s['minutes_pct']}%，"
                         f"不到平均（{avg_pct:.0f}%）的一半"),
            })

    # 2) 错题集中：未解决错题占比 ≥40%
    if total_wrong_open >= 3:
        for s in by_subject:
            if s["wrong_open"] >= 2 and s["wrong_pct"] >= 40:
                out.append({
                    "kind": "wrong", "subject": s["subject"], "name": s["name"],
                    "text": (f"{s['name']} 占未解决错题 {s['wrong_pct']}%"
                             f"（{s['wrong_open']}/{total_wrong_open}）"),
                })

    # 3) 理解吃紧：自评"没懂/有点懵"超过 1/3
    if total_sessions >= 3 and total_weak / total_sessions >= 1 / 3:
        worst = max(by_subject, key=lambda s: s["weak_mastery"])
        if worst["weak_mastery"] >= 2:
            out.append({
                "kind": "mastery", "subject": worst["subject"], "name": worst["name"],
                "text": (f"{worst['name']} 有 {worst['weak_mastery']} 次自评"
                         f"「没懂/有点懵」，占全部分比的 "
                         f"{total_weak / total_sessions * 100:.0f}%"),
            })

    return out


# ══════════════════════ 间隔重复复习计划 ══════════════════════

def _interval(stage: int) -> int:
    """第 stage 档的复习间隔（天）。超过表长固定用最后一档。"""
    if stage <= 0:
        return REVIEW_INTERVALS[0]
    return REVIEW_INTERVALS[min(stage, len(REVIEW_INTERVALS) - 1)]


def sync_from_wrong_book(db: Path | None = None,
                         today: date | None = None) -> int:
    """把错题本里还没进复习计划的题补进去。

    为什么需要这一步：wrong_book 是答题时自动写的（每次答错都记），
    review_state 是"复习计划"（要主动管理）。两张表生命周期不同，
    用 sync 对齐，不在 add_wrong 里连带写复习状态。后者会让"记录错误"
    依赖"复习算法"，两件事耦合在一起，改一个就可能弄坏另一个。
    """
    today = today or date.today()
    init(db)
    with closing(_connect(db)) as conn, conn:
        rows = conn.execute(
            """SELECT w.exercise_key, w.lesson_id, w.prompt, w.updated_at
               FROM wrong_book w
               LEFT JOIN review_state r ON r.exercise_key = w.exercise_key
               WHERE r.exercise_key IS NULL AND w.solved = 0"""
        ).fetchall()
        n = 0
        for r in rows:
            conn.execute(
                """INSERT OR IGNORE INTO review_state
                   (exercise_key, lesson_id, prompt, stage, due_on, updated_at)
                   VALUES (?,?,?,0,?,?)""",
                (r["exercise_key"], r["lesson_id"] or "", r["prompt"] or "",
                 today.isoformat(), _now()))
            n += 1
        return n


def due_reviews(now: date | None = None, limit: int = 20,
                db: Path | None = None) -> list[dict]:
    """今天该复习的题。"""
    now = now or date.today()
    init(db)
    with closing(_connect(db)) as conn:
        rows = conn.execute(
            """SELECT * FROM review_state
               WHERE due_on <= ?
               ORDER BY due_on, updated_at
               LIMIT ?""",
            (now.isoformat(), limit)).fetchall()
        return [dict(r) for r in rows]


def review_count(db: Path | None = None, now: date | None = None) -> int:
    now = now or date.today()
    init(db)
    with closing(_connect(db)) as conn:
        return int(conn.execute(
            "SELECT COUNT(*) FROM review_state WHERE due_on <= ?",
            (now.isoformat(),)).fetchone()[0])


def record_review(exercise_key: str, correct: bool,
                  db: Path | None = None, today: date | None = None) -> dict:
    """记录一次复习结果，推进/退回档位，返回新状态。

    答对 → stage + 1，下次间隔变长
    答错 → stage 归 0，明天再来
    """
    today = today or date.today()
    init(db)
    with closing(_connect(db)) as conn, conn:
        row = conn.execute(
            "SELECT stage, correct_count, wrong_count FROM review_state WHERE exercise_key=?",
            (exercise_key,)).fetchone()
        if not row:
            # 题不在复习计划里（可能是历史错题），先补一条
            conn.execute(
                """INSERT INTO review_state
                   (exercise_key, stage, due_on, updated_at)
                   VALUES (?,?,?,?)""",
                (exercise_key, 0, today.isoformat(), _now()))
            conn.commit()
            row = conn.execute(
                "SELECT stage, correct_count, wrong_count FROM review_state WHERE exercise_key=?",
                (exercise_key,)).fetchone()

        stage = int(row["stage"])
        cc = int(row["correct_count"])
        wc = int(row["wrong_count"])

        if correct:
            new_stage = stage + 1
            cc += 1
        else:
            new_stage = 0
            wc += 1

        nxt = today + timedelta(days=_interval(new_stage))
        conn.execute(
            """UPDATE review_state
               SET stage=?, due_on=?, last_review=?, correct_count=?, wrong_count=?,
                   updated_at=?
               WHERE exercise_key=?""",
            (new_stage, nxt.isoformat(), today.isoformat(), cc, wc, _now(),
             exercise_key))

    return {
        "exercise_key": exercise_key,
        "correct": correct,
        "stage": new_stage,
        "next_due": nxt.isoformat(),
        "days_until": _interval(new_stage),
    }


def clear_review(exercise_key: str, db: Path | None = None) -> None:
    """题目已经掌握（不再错），从复习计划里移出。"""
    init(db)
    with closing(_connect(db)) as conn, conn:
        conn.execute("DELETE FROM review_state WHERE exercise_key=?", (exercise_key,))


def review_stats(db: Path | None = None, now: date | None = None) -> dict:
    """复习进度概览。"""
    now = now or date.today()
    init(db)
    with closing(_connect(db)) as conn:
        total = int(conn.execute("SELECT COUNT(*) FROM review_state").fetchone()[0])
        due = int(conn.execute(
            "SELECT COUNT(*) FROM review_state WHERE due_on <= ?",
            (now.isoformat(),)).fetchone()[0])
        later = total - due
        mastered = int(conn.execute(
            f"SELECT COUNT(*) FROM review_state WHERE stage >= {len(REVIEW_INTERVALS)}"
        ).fetchone()[0])
        acc = conn.execute(
            "SELECT SUM(correct_count), SUM(wrong_count) FROM review_state").fetchone()
        cc = int(acc[0] or 0)
        wc = int(acc[1] or 0)
    return {
        "total": total,
        "due": due,
        "later": later,
        "mastered": mastered,
        "correct": cc,
        "wrong": wc,
        "accuracy": round(cc / (cc + wc) * 100, 1) if (cc + wc) else 0.0,
    }


# ══════════════════════ 学习预测 ══════════════════════

def pace_forecast(db: Path | None = None, today: date | None = None,
                  since_days: int = 14) -> dict:
    """按近 N 天的节奏，预测还有多久练完。

    不做复杂预测（线性外推对"学习"这种波动大的行为本来就不可靠），
    只给两个数：日均时长、日均刷题数。让用户自己判断。
    """
    today = today or date.today()
    since = today - timedelta(days=since_days)
    init(db)
    with closing(_connect(db)) as conn:
        row = conn.execute(
            """SELECT SUM(minutes), COUNT(DISTINCT day), COUNT(*)
               FROM checkin_session WHERE day >= ? AND minutes > 0""",
            (since.isoformat(),)).fetchone()
        minutes = int(row[0] or 0)
        active_days = int(row[1] or 0)
        sessions = int(row[2] or 0)

        # 刷题数：run_history 里的成功次数。
        # 这张表由 progress 模块建，单独跑 insights 时可能不存在。
        # 不存在就当 0，刷题数拿不到不该让整页崩。
        try:
            rr = conn.execute(
                "SELECT COUNT(*) FROM run_history WHERE created_at >= ? AND ok = 1",
                (since.isoformat(),)).fetchone()
            runs = int(rr[0] or 0)
        except sqlite3.OperationalError:
            runs = 0

    span = max(since_days, 1)
    return {
        "since": since.isoformat(),
        "days": since_days,
        "minutes_total": minutes,
        "minutes_per_day": round(minutes / span, 1),
        "active_days": active_days,
        "sessions": sessions,
        "sessions_per_day": round(sessions / span, 2),
        "runs_ok": runs,
        "runs_per_day": round(runs / span, 2),
    }
