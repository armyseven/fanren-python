"""`en` 英语学习科目题库。

类别按 50 课一组挂在同一科目下，后续新增「编程英语 / 雅思英语 / 出国英语」
只需往 CATEGORIES 里追加一项并放好对应的 data/lang/<key>.json。
"""

from __future__ import annotations

from pylearn.bank.langbase import LanguageBank, LanguageCategory

CATEGORIES = [
    LanguageCategory(
        key="en_conversation",
        name="交流英语",
        mode="vocab",
        source="ECDICT 核心词库（MIT）",
        license="MIT",
        goal="掌握高频英语词汇的词义、拼写、音标与词性",
        points=("词义与词形对应", "音标辅助记忆", "组合辨析防混淆"),
    ),
    LanguageCategory(
        key="en_programming",
        name="编程英语",
        mode="vocab",
        source="ECDICT [计] 计算机术语（MIT）",
        license="MIT",
        goal="掌握计算机与编程领域的高频英文术语与缩写",
        points=("术语与缩写对应", "音标辅助记忆", "组合辨析防混淆"),
    ),
    LanguageCategory(
        key="en_ielts",
        name="雅思英语",
        mode="vocab",
        source="ECDICT ielts 标签词汇（MIT）",
        license="MIT",
        goal="按雅思考试词表系统扩充词义、拼写与音标",
        points=("考试词形与释义", "音标辅助记忆", "易混词组合辨析"),
    ),
    LanguageCategory(
        key="en_abroad",
        name="出国英语",
        mode="vocab",
        source="ECDICT toefl/gre 标签词汇（MIT）",
        license="MIT",
        goal="覆盖留学与海外生活常用的进阶词汇",
        points=("进阶词义与拼写", "音标辅助记忆", "词形组合辨析"),
    ),
]

bank = LanguageBank("en", CATEGORIES)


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
