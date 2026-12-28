"""`ko` 韩语学习科目题库（出国韩语）。

语料来自 CC BY-SA 4.0 的 wordcam-dict zh-ko（Wiktionary 派生），
中文词 ↔ 韩语词一一对应；50 课 / 10 万题。
"""

from __future__ import annotations

from pylearn.bank.langbase import LanguageBank, LanguageCategory

CATEGORIES = [
    LanguageCategory(
        key="ko_abroad",
        name="出国韩语",
        mode="lex",
        source="wordcam-dict zh-ko / Wiktionary（CC BY-SA 4.0）",
        license="CC BY-SA 4.0",
        goal="建立韩语表达与中文意思的对应关系",
        points=("韩中词义对应", "由义查词", "组合辨析防混淆"),
        w_label="韩语表达", t_label="中文意思",
    ),
]

bank = LanguageBank("ko", CATEGORIES)


def total() -> int:
    return bank.total()


def stage_size(stage: int) -> int:
    return bank.stage_size(stage)


def stage_title(stage: int) -> str:
    return bank.stage_title(stage)


def stages() -> list[int]:
    return bank.stages()


def topics(stage: int) -> list[dict]:
    return bank.topics(stage)


def get(qid: str) -> dict:
    return bank.get(qid)


def sample(stage: int, n: int, topic: str | None = None, seed=None) -> list[dict]:
    return bank.sample(stage, n, topic=topic, seed=seed)


def stats() -> dict:
    return bank.stats()


def to_exercise(item: dict):
    return bank.to_exercise(item)


def parse_id(qid: str):
    return bank.parse_id(qid)


def entries() -> list[dict]:
    return bank.entries()
