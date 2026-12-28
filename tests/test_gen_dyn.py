"""动态题库生成器的回归测试。

这组图守住的是**「题量是真的」**这件事：

- 每个族声明的 capacity 必须能跑满且题干唯一（否则刷题时会撞上重复题）
- 每科的总量必须达到声明值
- 抽出来的题，把正确答案填回去必须判对（答案必须是代码算出来的，不能是常量）
- 同题号多次生成必须完全一致（否则判分对不上）

`check_capacity` 全量跑很慢，所以按模块分片 + 用 `pytest.mark.slow` 标记，
CI 里可以只跑快的那部分。
"""

from __future__ import annotations

import pytest

from pylearn.bank import subjects
from pylearn.bank.concept import grade_concept
from pylearn.bank.genbase import MEASURE_LIMIT, check_capacity

#: 各科目声明的生成器模块
DYN_MODULES = [
    "gen_linux_dyn",
    "gen_docker_dyn",
    "gen_k8s_dyn",
    "gen_driving_dyn",
]


def _load(mod_name: str):
    import importlib

    return importlib.import_module(f"pylearn.bank.{mod_name}")


@pytest.mark.parametrize("mod_name", DYN_MODULES)
def test_capacity_honest(mod_name: str) -> None:
    """声明的容量必须真能产出那么多唯一题干。

    这条最要紧：容量虚高 = 刷题时撞上重复题，而重复题的体验是「刚做过一样的」。
    早期版本手写容量，实测 Linux 有 69 个族虚高（随机采样撞值、维度有隐藏约束），
    全靠这条测出来。
    """
    mod = _load(mod_name)
    errors = check_capacity(mod.FAMILIES)
    assert not errors, "\n".join(errors[:10])


@pytest.mark.parametrize("mod_name", DYN_MODULES)
def test_target_met(mod_name: str) -> None:
    """每科必须真的达到声明的题量。"""
    mod = _load(mod_name)
    fams = mod.FAMILIES
    total = sum(f.capacity for f in fams)
    assert total >= 20000, (
        f"{mod_name} 总容量只有 {total}，达不到 2 万的目标")


#: 每科的题量目标（0.2.3 起各科不同 —— 原来统一 20000，
#: allocate() 按容量裁剪后各科总量会撞成同一个数，用户会觉得数据是凑的）
SUBJECT_TARGETS = {
    "linux": 26000,
    "k8s": 22000,
    "docker": 16000,
    "driving": 24000,
}


def test_all_subjects_reach_target() -> None:
    """四个概念科目都要达到各自的目标量（Python 另有 6.4 万）。

    ⚠️ 断言的是「各科大体达到自己的 TARGET」，不是统一的 2 万。
    写死 20000 会让生成器把所有科都压到同一个数（实测 Linux/K8s 都是 20154），
    用户看到两科题量完全相同会怀疑数据注水。
    """
    totals = {}
    for s in subjects.subjects():
        # 只看四个概念科（语言科走 langbase，另有量级）
        if s["key"] not in SUBJECT_TARGETS:
            continue
        want = SUBJECT_TARGETS[s["key"]]
        # 允许 ±5% 偏差：allocate() 要同时满足 capacity 上限与阶段保底
        assert s["total"] >= want * 0.95, (
            f"{s['name']} 只有 {s['total']} 道题，目标 {want}")
        totals[s["key"]] = s["total"]

    # 关键回归：任何两科总量都不该相同
    vals = list(totals.values())
    assert len(vals) == len(set(vals)), f"有科目题量撞车：{totals}"


@pytest.mark.parametrize("key", ["linux", "docker", "k8s", "driving"])
def test_answer_grades_correct(key: str) -> None:
    """抽出的题，把正确答案填回去必须判对。

    答案由代码算出来，所以「填回去判对」是能验证的 —— 如果答案是个手写常量
    而题目被改了，这条立刻会炸。
    """
    mod = subjects.bank_of(key)
    checked = 0
    for st in mod.stats()["stages"]:
        for it in mod.sample(st["stage"], 5):
            res = grade_concept(it, it["answer"])
            assert res["ok"], (
                f"{it['id']} 正确答案被判错：{it['prompt'][:60]} / {it['answer']}")
            checked += 1
    assert checked > 0


@pytest.mark.parametrize("key", ["linux", "docker", "k8s", "driving"])
def test_deterministic(key: str) -> None:
    """同题号多次生成必须完全一致。

    判分依赖「题号 → 题目」的确定性。如果生成时用了时间、随机数或 Python
    内置 hash()（跨进程会变），同一个题号会拿到不同的题干和选项，
    用户提交的答案就对不上了。
    """
    mod = subjects.bank_of(key)
    for st in mod.stats()["stages"][:3]:
        for it in mod.sample(st["stage"], 3):
            again = mod.get(it["id"])
            assert again["prompt"] == it["prompt"], f"{it['id']} 题干不稳定"
            assert again["answer"] == it["answer"], f"{it['id']} 答案不稳定"
            if it["type"] == "choice":
                assert again["options"] == it["options"], f"{it['id']} 选项顺序不稳定"


@pytest.mark.parametrize("key", ["linux", "docker", "k8s", "driving"])
def test_no_duplicate_in_sample(key: str) -> None:
    """一次抽 50 道不能有重复题号（`sample` 应该是不放回抽样）。"""
    mod = subjects.bank_of(key)
    for st in mod.stats()["stages"]:
        items = mod.sample(st["stage"], 50)
        ids = [i["id"] for i in items]
        assert len(ids) == len(set(ids)), f"{key} 第 {st['stage']} 章抽到重复题"


@pytest.mark.parametrize("key", ["linux", "docker", "k8s", "driving"])
def test_chapters_have_reasonable_size(key: str) -> None:
    """每章题量不能太失衡。

    失衡的后果：刷到某一章时连续几十道都是同一类题。早期版本 Linux 第 9 章
    只有 18 道，而第 2 章有 1.1 万道。
    """
    mod = subjects.bank_of(key)
    sizes = {st["stage"]: st["size"] for st in mod.stats()["stages"]}
    if not sizes:
        return
    smallest = min(sizes.values())
    assert smallest >= 20, f"{key} 有章节只有 {smallest} 道题：{sizes}"


@pytest.mark.parametrize("key", ["linux", "docker", "k8s", "driving"])
def test_choice_has_distinct_options(key: str) -> None:
    """选择题的选项必须互不相同且包含正确答案。

    重复选项会让「选 A 还是选 B」变成猜谜。
    """
    mod = subjects.bank_of(key)
    for st in mod.stats()["stages"]:
        for it in mod.sample(st["stage"], 8):
            if it["type"] != "choice":
                continue
            opts = it["options"]
            assert len(opts) == len(set(opts)), (
                f"{it['id']} 选项有重复：{opts}")
            assert len(opts) >= 3, f"{it['id']} 选项少于 3 个"
            assert it["correctText"] in opts


def test_measure_limit_is_sane() -> None:
    """容量实测上限必须有界 —— 否则线性族会把额度吃光。"""
    assert 100 <= MEASURE_LIMIT <= 10000
