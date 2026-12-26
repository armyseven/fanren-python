"""JSON API。所有响应统一 `{"ok": bool, ...}`，禁止在 API 里返回 HTML 片段。"""

from __future__ import annotations

import json

from pylearn import config
from pylearn.bank import core as bank
from pylearn.bank import subjects
from pylearn.curriculum import loader
from pylearn.engine import grader, progress
from pylearn.runner import for_platform


def health(handler) -> None:
    stages = loader.load_all()
    bank_total = bank.total()
    handler.send_json({
        "ok": True,
        "status": "ok",
        "python": config.python_version(),
        "version": config.python_version(),
        "stage_count": len(stages),
        "platform": config.detect_platform(),
        "build_id": config.build_id(),
        "lesson_count": sum(s.lesson_count for s in stages),
        "bank_total": bank_total,
        "subjects": len(subjects.SUBJECTS),
    })



def run(handler) -> None:
    body = handler.read_json()
    code = str(body.get("code", ""))
    stdin_text = str(body.get("stdin", ""))
    if not code.strip():
        handler.send_json({"ok": False, "error": "代码为空"}, 400)
        return
    backend = for_platform()
    result = backend.run(code, stdin_text, config.RUN_TIMEOUT)
    handler.send_json({
        "ok": result.ok,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "exit_code": result.exit_code,
        "duration_ms": result.duration_ms,
        "timed_out": result.timed_out,
        "truncated": result.truncated,
        "blocked": result.blocked,
        "backend": result.backend,
    })


def submit(handler) -> None:
    body = handler.read_json()
    stages = loader.load_all()
    exercise_key = str(body.get("exercise_id", ""))
    lesson_id, _, idx = exercise_key.rpartition(":")
    lesson = loader.find_lesson(lesson_id, stages)
    if lesson is None:
        handler.send_json({"ok": False, "error": "课时不存在"}, 404)
        return
    try:
        exercise = lesson.exercises[int(idx)]
    except (ValueError, IndexError):
        handler.send_json({"ok": False, "error": "题目不存在"}, 404)
        return

    answer = body.get("answer", "")
    result = grader.grade(exercise, answer, platform=config.detect_platform())

    hint = None
    hint_index = body.get("hint_index")
    if hint_index is not None and exercise.hints:
        try:
            hint = exercise.hints[int(hint_index)]
        except (ValueError, IndexError):
            hint = None

    if not result["ok"]:
        progress.add_wrong(
            lesson_id=lesson_id,
            exercise_key=exercise_key,
            prompt=exercise.prompt,
            your_answer=str(answer),
            expected=exercise.expected_stdout or exercise.answer,
        )
    else:
        # 重做正确后标记已攻克
        try:
            progress.mark_solved(exercise_key)
        except Exception:
            pass

    result["hint"] = hint
    handler.send_json(result)


def progress_get(handler) -> None:
    lesson_id = (handler.query.get("lesson_id") or [""])[0]
    if not lesson_id:
        handler.send_json({"ok": True, "data": progress.summary()})
        return
    handler.send_json({"ok": True, "data": progress.get_progress(lesson_id) or {}})


def progress_post(handler) -> None:
    body = handler.read_json()
    lesson_id = str(body.get("lesson_id", ""))
    if not lesson_id:
        handler.send_json({"ok": False, "error": "缺少 lesson_id"}, 400)
        return
    progress.save_progress(
        lesson_id=lesson_id,
        status=str(body.get("status", "doing")),
        score=int(body.get("score", 0)),
        max_score=int(body.get("max_score", 0)),
        elapsed_ms=int(body.get("elapsed_ms", 0)),
    )
    handler.send_json({"ok": True})


def settings_get(handler) -> None:
    handler.send_json({"ok": True, "data": progress.load_settings()})


def settings_put(handler) -> None:
    body = handler.read_json()
    current = progress.load_settings()
    current.update({k: v for k, v in body.items() if k in {"theme", "font_size"}})
    progress.save_settings(current)
    handler.send_json({"ok": True, "data": current})


def search(handler) -> None:
    """全站搜索：课程课时 + 题库主题/条目。

    原来只搜课程，用户搜「切片」只能找到那一课，找不到 64000 道题里的相关主题。
    现在把题库也纳入，题号命中排最前。
    """
    from pylearn.bank import search as bank_search

    q = ((handler.query.get("q") or [""])[0]).strip()
    subject = (handler.query.get("subject") or [""])[0] or None
    if subject and subject not in subjects.SUBJECTS:
        subject = None
    if not q:
        handler.send_json({"ok": True, "data": [], "total": 0,
                           "suggestions": bank_search.suggestions()})
        return
    try:
        result = bank_search.search(q, subject=subject)
    except Exception as exc:  # noqa: BLE001
        handler.send_json({"ok": False, "error": f"搜索失败：{exc}"}, 500)
        return
    handler.send_json({"ok": True, "data": result["hits"],
                       "total": result["total"], "query": result["query"]})



def bank_stats(handler) -> None:
    """题库总览。带 `subject` 参数时只返回该科目。"""
    key = _subject_arg(handler)
    try:
        mod = subjects.bank_of(key)
        data = mod.stats()
    except Exception as exc:  # noqa: BLE001
        handler.send_json({"ok": False, "error": str(exc)}, 400)
        return
    handler.send_json({"ok": True, "data": data, "subject": key})


def bank_subjects(handler) -> None:
    """所有科目（含各自题量）。首页和题库页都用它。"""
    handler.send_json({"ok": True, "data": subjects.subjects()})


def bank_topics(handler) -> None:
    stage = _int_arg(handler, "stage", 1)
    key = _subject_arg(handler)
    try:
        mod = subjects.bank_of(key)
        items = mod.topics(stage)
    except Exception as exc:  # noqa: BLE001
        handler.send_json({"ok": False, "error": str(exc)}, 400)
        return
    handler.send_json({"ok": True, "data": {
        "subject": key,
        "stage": stage,
        "size": mod.stage_size(stage),
        "title": mod.stage_title(stage) if hasattr(mod, "stage_title") else "",
        "topics": items,
    }})


def bank_item(handler) -> None:
    """单题。题号形如 `B3.slice_range.0042`（Python）或 `docker:1.image_vs_container.0`。"""
    qid = (handler.query.get("id") or [""])[0]
    if not qid:
        handler.send_json({"ok": False, "error": "缺少 id"}, 400)
        return
    try:
        key, inner = subjects.split_qid(qid)
        item = subjects.bank_of(key).get(inner)
    except Exception as exc:  # noqa: BLE001
        handler.send_json({"ok": False, "error": str(exc)}, 404)
        return
    handler.send_json({"ok": True, "data": item})


def bank_draw(handler) -> None:
    """抽题。GET /api/bank/draw?subject=docker&stage=2&n=10&topic=xxx

    同一组参数返回同一批题（seed 由参数决定），所以刷新页面不会换题，
    提交判分也才能对得上。想换一批就改 seed。
    """
    key = _subject_arg(handler)
    stage = _int_arg(handler, "stage", 1)
    n = max(1, min(50, _int_arg(handler, "n", 10)))
    topic = (handler.query.get("topic") or [""])[0] or None
    seed = (handler.query.get("seed") or [""])[0] or None
    try:
        items = subjects.bank_of(key).sample(stage, n, topic=topic, seed=seed)
    except Exception as exc:  # noqa: BLE001
        handler.send_json({"ok": False, "error": str(exc)}, 400)
        return
    handler.send_json({"ok": True, "data": items, "subject": key})


def bank_submit(handler) -> None:
    """题库判分。

    Python 题走 grader（要比对 stdout），概念题走 grade_concept（只比字符串）。
    两条路径必须分开：grader 对 `expected_stdout` 为空的题是**跳过比对**的，
    概念题没有 stdout，塞进 grader 会全部判对。
    """
    body = handler.read_json()
    qid = str(body.get("id", ""))
    answer = body.get("answer", "")
    if not qid:
        handler.send_json({"ok": False, "error": "缺少 id"}, 400)
        return

    try:
        key, inner = subjects.split_qid(qid)
        mod = subjects.bank_of(key)
        item = mod.get(inner)
    except Exception as exc:  # noqa: BLE001
        handler.send_json({"ok": False, "error": str(exc)}, 404)
        return

    if key == subjects.DEFAULT_SUBJECT:
        exercise = bank.to_exercise(item)
        result = grader.grade(exercise, answer, platform=config.detect_platform())
    else:
        from pylearn.bank.concept import grade_concept

        result = grade_concept(item, answer)

    if not result["ok"]:
        progress.add_wrong(
            lesson_id=f"bank:{key}:{item['stage']}",
            exercise_key=qid,
            prompt=item["prompt"],
            your_answer=str(answer),
            expected=item.get("expectedStdout") or item.get("correctText")
            or str(item.get("answer", "")),
        )
    else:
        try:
            progress.mark_solved(qid)
        except Exception:  # noqa: BLE001
            pass

    result["id"] = qid
    handler.send_json(result)


def _subject_arg(handler) -> str:
    """从 query 取科目，缺省是 Python。非法科目直接回落到默认值。"""
    raw = (handler.query.get("subject") or [""])[0]
    return raw if raw in subjects.SUBJECTS else subjects.DEFAULT_SUBJECT


def _int_arg(handler, name: str, default: int) -> int:
    raw = (handler.query.get(name) or [""])[0]
    try:
        return int(raw)
    except (TypeError, ValueError):
        return default



def curriculum(handler) -> None:
    stages = loader.load_all()
    handler.send_json({
        "ok": True,
        "data": [
            {
                "stage": s.stage,
                "title": s.title,
                "chapters": [
                    {"title": c.title,
                     "lessons": [{"id": l.id, "title": l.title} for l in c.lessons]}
                    for c in s.chapters
                ],
            }
            for s in stages
        ],
    })
