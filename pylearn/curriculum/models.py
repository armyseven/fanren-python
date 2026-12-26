"""课程数据模型。

字段与 `data/curriculum/*.json` 的数据契约一一对应，字段名不得随意改
（改契约 = 改全部课程 JSON + 校验脚本）。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Exercise:
    type: str                      # choice / fill_blank / code_fill / debug
    prompt: str
    answer: str = ""
    options: list[str] = field(default_factory=list)
    score: int = 10
    skeleton: str = ""
    answer_code: str = ""          # debug 题的正确代码
    expected_stdout: str = ""
    stdin: str = ""
    assertions: list[str] = field(default_factory=list)
    hints: list[str] = field(default_factory=list)
    explain: str = ""


@dataclass
class Quiz:
    q: str
    options: list[str]
    answer_index: int
    explain: str = ""
    score: int = 5


@dataclass
class Lesson:
    id: str
    title: str
    concept: str
    why: str
    demo_code: str = ""
    demo_expected: str = ""
    demo_stdin: str = ""
    demo_explain: str = ""
    advanced: str = ""
    exercises: list[Exercise] = field(default_factory=list)
    quiz: list[Quiz] = field(default_factory=list)
    stage: int = 0
    chapter: str = ""

    @property
    def max_score(self) -> int:
        return sum(e.score for e in self.exercises) + sum(q.score for q in self.quiz)


@dataclass
class Chapter:
    title: str
    lessons: list[Lesson] = field(default_factory=list)


@dataclass
class Stage:
    stage: int
    title: str
    chapters: list[Chapter] = field(default_factory=list)

    @property
    def lessons(self) -> list[Lesson]:
        return [lesson for chapter in self.chapters for lesson in chapter.lessons]

    @property
    def lesson_count(self) -> int:
        return len(self.lessons)
