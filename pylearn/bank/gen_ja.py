"""`ja` 日语学习科目题库（出国日语）。

语料来自 Unlicense（公有领域）的 Japanese-Chinese-thesaurus 中日词典，
日语词形/句型 ↔ 中文解释一一对应；语料 2000 条 → 50 课 / 10 万题。
"""

from __future__ import annotations

from pylearn.bank.langbase import LanguageBank, LanguageCategory

CATEGORIES = [
    LanguageCategory(
        key="ja_abroad",
        name="出国日语",
        mode="lex",
        source="Japanese-Chinese-thesaurus（Unlicense）",
        license="Unlicense",
        goal="建立日语表达与中文解释的对应关系",
        points=("日中文义对应", "由义查词", "组合辨析防混淆"),
        w_label="日语表达", t_label="中文意思",
    ),
]

bank = LanguageBank("ja", CATEGORIES)


def total() -> int:
    return bank.total()


def stage_size(stage: int) -> int:
    return bank.stage_size(stage)


def stages() -> list[int]:
    return bank.stages()


def stage_title(stage: int) -> str:
    return bank.stage_title(stage)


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
