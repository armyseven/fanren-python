"""JSON API。所有响应统一 `{"ok": bool, ...}`，禁止在 API 里返回 HTML 片段。"""

from __future__ import annotations

import json

from pylearn import config
from pylearn.curriculum import loader
from pylearn.engine import grader, progress
from pylearn.runner import for_platform


def health(handler) -> None:
    stages = loader.load_all()
    handler.send_json({
        "ok": True,
        "status": "ok",
        "python": config.python_version(),
        "version": config.python_version(),
        "stage_count": len(stages),
        "platform": config.detect_platform(),
        "build_id": config.build_id(),
        "lesson_count": sum(s.lesson_count for s in stages),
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
    q = ((handler.query.get("q") or [""])[0]).strip().lower()
    stages = loader.load_all()
    if not q:
        handler.send_json({"ok": True, "data": []})
        return
    hits = []
    for stage in stages:
        for lesson in stage.lessons:
            haystack = f"{lesson.title} {lesson.concept} {lesson.why}".lower()
            if q in haystack or q in lesson.id.lower():
                hits.append({"id": lesson.id, "title": lesson.title,
                             "stage": stage.stage, "chapter": lesson.chapter})
    handler.send_json({"ok": True, "data": hits[:30]})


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
