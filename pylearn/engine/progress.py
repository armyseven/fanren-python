"""进度落盘：sqlite3 + WAL。

并发模型是每请求一线程，所以**必须每请求新建连接**（全局单连接跨线程复用会
database is locked，Android 上 Activity 重建后还会变野指针）。
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from pylearn.platform import paths

SCHEMA = """
CREATE TABLE IF NOT EXISTS lesson_progress (
    lesson_id   TEXT PRIMARY KEY,
    status      TEXT NOT NULL DEFAULT 'todo',
    score       INTEGER NOT NULL DEFAULT 0,
    max_score   INTEGER NOT NULL DEFAULT 0,
    attempts    INTEGER NOT NULL DEFAULT 0,
    elapsed_ms  INTEGER NOT NULL DEFAULT 0,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS wrong_book (
    exercise_key TEXT PRIMARY KEY,
    lesson_id    TEXT NOT NULL,
    prompt       TEXT NOT NULL,
    your_answer  TEXT NOT NULL,
    expected     TEXT NOT NULL DEFAULT '',
    solved       INTEGER NOT NULL DEFAULT 0,
    updated_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS run_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id   TEXT,
    code        TEXT NOT NULL,
    ok          INTEGER NOT NULL,
    created_at  TEXT NOT NULL
);
"""


def connect(db: Path | None = None) -> sqlite3.Connection:
    path = db or paths.db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


def init(db: Path | None = None) -> None:
    with closing(connect(db)) as conn, conn:
        conn.executescript(SCHEMA)


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def save_progress(lesson_id: str, status: str, score: int = 0, max_score: int = 0,
                  elapsed_ms: int = 0, db: Path | None = None) -> None:
    with closing(connect(db)) as conn, conn:
        conn.execute(
            """INSERT INTO lesson_progress
               (lesson_id, status, score, max_score, attempts, elapsed_ms, updated_at)
               VALUES (?, ?, ?, ?, 1, ?, ?)
               ON CONFLICT(lesson_id) DO UPDATE SET
                 status = excluded.status,
                 score = MAX(lesson_progress.score, excluded.score),
                 max_score = MAX(lesson_progress.max_score, excluded.max_score),
                 attempts = lesson_progress.attempts + 1,
                 elapsed_ms = lesson_progress.elapsed_ms + excluded.elapsed_ms,
                 updated_at = excluded.updated_at""",
            (lesson_id, status, score, max_score, elapsed_ms, now()),
        )


def get_progress(lesson_id: str, db: Path | None = None) -> dict | None:
    with closing(connect(db)) as conn:
        row = conn.execute(
            "SELECT * FROM lesson_progress WHERE lesson_id = ?", (lesson_id,)
        ).fetchone()
    return dict(row) if row else None


def all_progress(db: Path | None = None) -> dict[str, dict]:
    with closing(connect(db)) as conn:
        rows = conn.execute("SELECT * FROM lesson_progress").fetchall()
    return {row["lesson_id"]: dict(row) for row in rows}


def summary(db: Path | None = None) -> dict:
    """总进度：已完成课时 / 总课时由调用方传，这里只算已记录的。"""
    with closing(connect(db)) as conn:
        total = conn.execute("SELECT COUNT(*) FROM lesson_progress WHERE status = 'done'").fetchone()[0]
        score = conn.execute("SELECT COALESCE(SUM(score), 0) FROM lesson_progress").fetchone()[0]
        wrong = conn.execute("SELECT COUNT(*) FROM wrong_book WHERE solved = 0").fetchone()[0]
    return {"done_lessons": total, "total_score": score, "unsolved_wrong": wrong}


def add_wrong(lesson_id: str, exercise_key: str, prompt: str, your_answer: str,
              expected: str = "", db: Path | None = None) -> None:
    with closing(connect(db)) as conn, conn:
        conn.execute(
            """INSERT INTO wrong_book
               (exercise_key, lesson_id, prompt, your_answer, expected, solved, updated_at)
               VALUES (?, ?, ?, ?, ?, 0, ?)
               ON CONFLICT(exercise_key) DO UPDATE SET
                 your_answer = excluded.your_answer,
                 solved = 0,
                 updated_at = excluded.updated_at""",
            (exercise_key, lesson_id, prompt, your_answer, expected, now()),
        )


def list_wrong(db: Path | None = None) -> list[dict]:
    with closing(connect(db)) as conn:
        rows = conn.execute(
            "SELECT * FROM wrong_book ORDER BY updated_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def mark_solved(exercise_key: str, db: Path | None = None) -> None:
    with closing(connect(db)) as conn, conn:
        conn.execute(
            "UPDATE wrong_book SET solved = 1, updated_at = ? WHERE exercise_key = ?",
            (now(), exercise_key),
        )


def save_settings(data: dict, db: Path | None = None) -> None:
    paths.settings_path().write_text(json.dumps(data, ensure_ascii=False, indent=2),
                                    encoding="utf-8")


def load_settings() -> dict:
    path = paths.settings_path()
    if not path.exists():
        return {"theme": "dark", "font_size": 14}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"theme": "dark", "font_size": 14}
