"""课程 JSON → 模型。

设计要点：
- 数据契约固定，解析失败要报出文件名与字段名，别静默跳过（静默跳过会让学生
  在课程树里看到空白章节，没人知道为什么）
- `demo.expected` 必须与真实 stdout 逐字节一致，由 scripts/validate_all.py 守
- 课程改完必须重新打包才能进 APK（APK 内资源只读）
"""

from __future__ import annotations

import json
from pathlib import Path

from pylearn.config import curriculum_dir
from pylearn.curriculum.models import Chapter, Exercise, Lesson, Quiz, Stage

STAGE_COUNT = 10


class CurriculumError(RuntimeError):
    """课程数据不合法。"""


def _exercise(raw: dict) -> Exercise:
    return Exercise(
        type=raw.get("type", ""),
        prompt=raw.get("prompt", ""),
        answer=str(raw.get("answer", "")),
        options=[str(o) for o in raw.get("options", [])],
        score=int(raw.get("score", 10)),
        skeleton=raw.get("skeleton", ""),
        answer_code=raw.get("answer_code", raw.get("answer", "")),
        expected_stdout=raw.get("expectedStdout", ""),
        stdin=raw.get("stdin", ""),
        assertions=list(raw.get("assertions", [])),
        hints=list(raw.get("hints", [])),
        explain=raw.get("explain", ""),
    )


def _lesson(raw: dict, stage_no: int, chapter_title: str) -> Lesson:
    demo = raw.get("demo") or {}
    return Lesson(
        id=raw["id"],
        title=raw.get("title", ""),
        concept=raw.get("concept", ""),
        why=raw.get("why", ""),
        demo_code=demo.get("code", ""),
        demo_expected=demo.get("expected", ""),
        demo_stdin=demo.get("stdin", ""),
        demo_explain=demo.get("explain", ""),
        advanced=raw.get("advanced", ""),
        exercises=[_exercise(e) for e in raw.get("exercises", [])],
        quiz=[Quiz(q=q["q"], options=list(q["options"]),
                   answer_index=int(q["answerIndex"]),
                   explain=q.get("explain", ""),
                   score=int(q.get("score", 5)))
              for q in raw.get("quiz", [])],
        stage=stage_no,
        chapter=chapter_title,
    )


def load_stage_file(path: Path) -> Stage:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CurriculumError(f"{path.name} 不是合法 JSON：{exc}") from exc

    stage_no = int(raw.get("stage", 0))
    if not stage_no:
        raise CurriculumError(f"{path.name} 缺少 stage 字段")

    chapters = []
    for chapter_raw in raw.get("chapters", []):
        lessons = [_lesson(l, stage_no, chapter_raw.get("title", "")) for l in chapter_raw.get("lessons", [])]
        chapters.append(Chapter(title=chapter_raw.get("title", ""), lessons=lessons))

    return Stage(stage=stage_no, title=raw.get("title", ""), chapters=chapters)


def load_all(directory: Path | None = None) -> list[Stage]:
    """按文件名顺序读取 stage-XX.json，返回阶段列表。"""
    directory = directory or curriculum_dir()
    if not directory.exists():
        raise CurriculumError(f"课程目录不存在：{directory}")

    stages: list[Stage] = []
    for path in sorted(directory.glob("stage-*.json")):
        stages.append(load_stage_file(path))

    if not stages:
        raise CurriculumError(f"{directory} 下没有任何 stage-*.json")

    # 题库追加到对应阶段末尾（bank-XX.json 与 stage-XX.json 同构）
    by_no = {stage.stage: stage for stage in stages}
    for path in sorted(directory.glob("bank-*.json")):
        bank = load_stage_file(path)
        target = by_no.get(bank.stage)
        if target is None:
            continue
        for chapter in bank.chapters:
            target.chapters.append(chapter)

    return stages


def find_lesson(lesson_id: str, stages: list[Stage]) -> Lesson | None:
    for stage in stages:
        for lesson in stage.lessons:
            if lesson.id == lesson_id:
                return lesson
    return None


def lesson_index(stages: list[Stage]) -> list[Lesson]:
    return [lesson for stage in stages for lesson in stage.lessons]


def neighbors(lesson_id: str, stages: list[Stage]) -> tuple[Lesson | None, Lesson | None]:
    """返回 (上一课, 下一课)。"""
    lessons = lesson_index(stages)
    for i, lesson in enumerate(lessons):
        if lesson.id == lesson_id:
            return (lessons[i - 1] if i else None,
                    lessons[i + 1] if i + 1 < len(lessons) else None)
    return None, None
