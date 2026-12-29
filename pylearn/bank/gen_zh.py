"""`zh` 汉语学习科目题库。

课数按各类真实条目数反推（现共 400 课：常用词/成语/四字成语各 100 课，古诗词/谚语各 50 课）
只需往 CATEGORIES 里追加一项并放好对应的 data/lang/<key>.json。
"""

from __future__ import annotations

from pylearn.bank.langbase import LanguageBank, LanguageCategory

CATEGORIES = [
    LanguageCategory(
        key="zh_poetry",
        name="古诗词",
        mode="poetry",
        source="chinese-poetry 全唐诗（MIT，繁体转简体）",
        license="MIT",
        goal="通过名句补全、作者与诗题对应学习唐诗绝句",
        points=("上下句补全", "作者与诗题对应", "同题诗句辨析"),
    ),
    LanguageCategory(
        key="zh_common",
        name="常用词",
        mode="lex",
        source="chinese-xinhua 词语（MIT）",
        license="MIT",
        goal="积累汉语词语及其准确释义",
        points=("词语与释义对应", "由义查词", "组合辨析防混淆"),
        w_label="词语", t_label="释义",
    ),
    LanguageCategory(
        key="zh_idiom",
        name="成语",
        mode="lex",
        source="chinese-xinhua 成语（MIT）",
        license="MIT",
        goal="掌握成语词形、释义与出处",
        points=("成语与释义对应", "由义查成语", "形近成语辨析"),
        w_label="成语", t_label="释义",
    ),
    LanguageCategory(
        key="zh_four_char",
        name="四字成语",
        mode="lex",
        source="chinese-xinhua 四字成语（MIT）",
        license="MIT",
        goal="集中练习四字格成语的词形与释义",
        points=("四字格辨识", "释义对应", "组合配对练习"),
        w_label="四字成语", t_label="释义",
    ),
    LanguageCategory(
        key="zh_proverb",
        name="谚语 · 歇后语",
        mode="lex",
        source="增广贤文 + chinese-xinhua 歇后语（MIT）",
        license="MIT",
        goal="熟悉民间谚语的上下句与歇后语的前后呼应",
        points=("上下句衔接", "前后句配对", "易混语句辨析"),
        w_label="前半句", t_label="后半句",
    ),
]

bank = LanguageBank("zh", CATEGORIES)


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
