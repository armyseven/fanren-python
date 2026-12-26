"""`docker` 科目题库。

数据在 `data/bank/docker.json`，逻辑全在 `concept.ConceptBank` —— 这个模块只做
一件事：把章节标题告诉引擎。之所以给每科建一个模块而不是让 subjects.py 直接
new ConceptBank，是为了让「加一门课」变成纯数据操作（往 SUBJECTS 里加一行 +
放一个 json 文件），不用再写 Python。
"""

from __future__ import annotations

from pylearn.bank.concept import ConceptBank

STAGE_TITLES = {
    1: "镜像与容器", 2: "容器生命周期", 3: "网络", 4: "存储",
    5: "运维", 6: "Compose", 7: "Swarm",
}

bank = ConceptBank("docker", STAGE_TITLES,
                   gen_module="pylearn.bank.gen_docker_dyn")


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
