"""`k8s` 科目题库。

数据在 `data/bank/k8s.json`，逻辑全在 `concept.ConceptBank` —— 这个模块只做
一件事：把章节标题告诉引擎。之所以给每科建一个模块而不是让 subjects.py 直接
new ConceptBank，是为了让「加一门课」变成纯数据操作（往 SUBJECTS 里加一行 +
放一个 json 文件），不用再写 Python。
"""

from __future__ import annotations

from pylearn.bank.concept import ConceptBank

STAGE_TITLES = {
    1: "基础概念与工作负载", 2: "标签与命名空间", 3: "kubectl 命令", 4: "服务发现",
    5: "探针", 6: "资源管理", 7: "存储", 8: "配置与密钥", 9: "安全", 10: "调度",
}

bank = ConceptBank("k8s", STAGE_TITLES,
                   gen_module="pylearn.bank.gen_k8s_dyn")


# 引擎接口转发：subjects.py 只认这几个名字
def total() -> int:
    return bank.total()


def stage_size(stage: int) -> int:
    return bank.stage_size(stage)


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
    """原始条目列表（搜索用）。"""
    return bank.entries()
