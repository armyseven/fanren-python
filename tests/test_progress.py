"""进度落盘测试：SQLite WAL、原子写、错题本、杀进程重开仍能读回。"""

from __future__ import annotations

import sqlite3

from pylearn.engine import progress


def test_init_creates_tables(data_dir):
    progress.init()
    with sqlite3.connect(data_dir / "progress.db") as conn:
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"lesson_progress", "wrong_book", "run_history"} <= tables


def test_wal_enabled(data_dir):
    progress.init()
    conn = progress.connect()
    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    conn.close()
    assert mode.lower() == "wal"


def test_save_and_read(data_dir):
    progress.init()
    progress.save_progress("L1-01", "done", score=10, max_score=10, elapsed_ms=1200)
    record = progress.get_progress("L1-01")
    assert record["status"] == "done"
    assert record["score"] == 10


def test_score_keeps_max(data_dir):
    progress.init()
    progress.save_progress("L1-01", "doing", score=5)
    progress.save_progress("L1-01", "done", score=10)
    record = progress.get_progress("L1-01")
    assert record["score"] == 10
    assert record["attempts"] == 2


def test_persists_across_connections(data_dir):
    """模拟「杀进程重开」：换一个全新连接仍然读得到。"""
    progress.init()
    progress.save_progress("L2-03", "done", score=8, max_score=10)
    again = progress.connect()
    row = again.execute(
        "SELECT status FROM lesson_progress WHERE lesson_id = 'L2-03'"
    ).fetchone()
    again.close()
    assert row[0] == "done"


def test_wrong_book_roundtrip(data_dir):
    progress.init()
    progress.add_wrong("L1-01", "L1-01:0", "补全代码", "print()", "print('x')")
    items = progress.list_wrong()
    assert len(items) == 1
    assert items[0]["solved"] == 0
    progress.mark_solved("L1-01:0")
    assert progress.list_wrong()[0]["solved"] == 1


def test_wrong_book_upsert(data_dir):
    progress.init()
    progress.add_wrong("L1-01", "L1-01:0", "补全代码", "a")
    progress.add_wrong("L1-01", "L1-01:0", "补全代码", "b")
    items = progress.list_wrong()
    assert len(items) == 1
    assert items[0]["your_answer"] == "b"


def test_summary(data_dir):
    progress.init()
    progress.save_progress("L1-01", "done", score=10)
    progress.save_progress("L1-02", "doing", score=5)
    summary = progress.summary()
    assert summary["done_lessons"] == 1
    assert summary["total_score"] == 15


def test_settings_roundtrip(data_dir):
    progress.save_settings({"theme": "light", "font_size": 16})
    loaded = progress.load_settings()
    assert loaded == {"theme": "light", "font_size": 16}


def test_settings_defaults_when_missing(data_dir):
    assert progress.load_settings()["theme"] == "dark"


def test_concurrent_writes_do_not_lock(data_dir):
    """服务是每请求一线程，并发写不能报 database is locked。"""
    import threading

    progress.init()
    errors: list[Exception] = []

    def worker(i: int) -> None:
        try:
            progress.save_progress(f"L1-{i:02d}", "done", score=i)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, errors
    assert len(progress.all_progress()) == 20
