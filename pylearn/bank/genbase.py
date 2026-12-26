"""可计算出答案的题目生成器基类（Linux / Docker / K8s / 驾照用）。

## 核心原则：确定性枚举，不是随机采样

**随机生成会碰撞。** 第一版用 `rng.randint` 造数值，声明容量 512 的族实测只能
产出 81 道唯一题 —— 随机在有限空间里反复撞同一个值。而重复题在刷题时的体验是
「刚做过一模一样的」，是最糟的。

所以这里用 **idx 确定性映射**：`build(idx)` 把题号索引直接分解成各维度的取值，
第 i 道题永远对应唯一一组参数。容量因此**精确等于笛卡尔积**，不是估算：

```
idx → (d, g, o) = (4 + idx//64, (idx//8)%8, idx%8)   # chmod 三位权限
```

这样的好处：
1. 容量精确，`check_capacity()` 实测一定等于声明值
2. 同一题号永远同一道题（确定性，判分对得上）
3. 遍历 0..capacity-1 就是全部题，不会漏也不会重

`rng` 仍然可用，但只用于**打乱选项顺序**这类不影响题干的事。

## 容量约束

每个族必须声明 `capacity`。`allocate()` 分配题量时
`count = min(capacity, 按比例算出的份额)`，**绝不超过 capacity**。
`check_capacity()` 会真的生成 capacity 道，断言 prompt 全部唯一。

## 题号

`<stage>.g_<slug>.<idx>`，例如 `1.g_chmod_num_sym.0042`。
`g_` 前缀和 JSON 条目区分开，`ConceptBank.get()` 靠它决定走生成路径还是查表路径。
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable

#: 生成器的种子盐。改了它 = 选项顺序全变（题干不变），只在需要时动。
SALT = "pylearn.gen.v2"


@dataclass(frozen=True)
class GenFamily:
    """一个可计算出答案的出题族。

    `build(idx)` 必须对 0 <= idx < capacity 的每个值返回**唯一**的题干。

    ## 容量小的族怎么扩

    有些知识点本身只有几个变体（如「9 号信号是什么」只有 8 个信号），
    硬凑容量会重复出题。这类族给 `variant_dim` 加一个**不影响答案的维度**
    —— 最常见的是换个文件名/用户名/服务名：

    ```
    GenFamily(..., capacity=48, variant_dim=6, ...)
    # idx 分解为 (变体序号, 外壳序号)，外壳只改题干里的名字
    ```

    答案仍然由代码算，题干仍然各不相同，但考察的是同一个知识点。
    这在真实题库里很常见（「file1 的权限」「file2 的权限」）。
    """

    stage: int
    slug: str
    topic: str
    goal: str
    points: list[str]
    weight: int
    level: int
    capacity: int
    build: Callable[[int], dict]
    #: 外壳变体数（换文件名/用户名/服务名等不影响答案的东西）。
    #: 1 = 不加外壳。容量必须是 base_capacity × variant_dim。
    variant_dim: int = 1

    #: 科目（注册时填入，用于选项打乱的种子）
    subject: str = field(default="", compare=False)

    @property
    def base_capacity(self) -> int:
        """真正考察不同知识点的题数。"""
        return max(1, self.capacity // max(1, self.variant_dim))


#: 外壳变体：文件名、用户名、服务名、目录名。
#: 换它们只影响题干措辞，不影响答案 —— 用来给低容量族扩题。
SHELL_NAMES: dict[str, list[str]] = {
    "file": [f"app{i:02d}.log" for i in range(1, 31)],
    "user": ["alice", "bob", "carol", "dave", "erin", "frank", "grace",
             "henry", "iris", "jack", "kate", "liam", "mia", "noah",
             "olivia", "peter", "quinn", "rosa", "sam", "tina", "uma",
             "victor", "wendy", "xena", "yuri", "zoe", "adam", "bella",
             "carl", "diana"],
    "service": [f"svc{i:02d}" for i in range(1, 31)],
    "dir": [f"/data/vol{i:02d}" for i in range(1, 31)],
    "host": [f"node{i:02d}" for i in range(1, 31)],
}


def shell_of(idx: int, dim: int, kind: str = "file") -> str:
    """取第 idx 个外壳变体。名字池按 kind 取，池子不足时补序号。"""
    names = SHELL_NAMES.get(kind) or SHELL_NAMES["file"]
    if idx < len(names):
        return names[idx]
    # 池子用尽时补后缀，保证不重复
    return f"{names[idx % len(names)]}-{idx // len(names) + 1}"


#: 实测容量的上限。超过这个数就按「线性族」处理：
#: 这类族的题干里带 idx（如「文件有 N 行」），理论上无限，但仍要给一个
#: 合理上限，否则 allocate 会把额度全塞给它，导致其他族一道都分不到。
MEASURE_LIMIT = 3000


def measure_base(fam: "GenFamily", limit: int = MEASURE_LIMIT) -> int:
    """实测 build() 能产出多少个互不相同的题干。

    遇到重复就停 —— 说明该族的真实容量到此为止。这是唯一可靠的容量来源：
    手写 capacity 必错（维度组合有隐藏约束，比如「未就绪数不能超过总数」、
    「两个 mask 算出同一个权限」），实测不会错。

    跑到 `limit` 仍未重复，说明是线性族（题干里带序号），返回 limit。
    """
    seen: set[str] = set()
    for i in range(limit):
        try:
            p = fam.build(i).get("prompt", "")
        except Exception:
            break
        if not p or p in seen:
            break
        seen.add(p)
    return len(seen)


def finalize(families: list["GenFamily"], per_family: int = 600) -> list["GenFamily"]:
    """实测并修正每个族的 capacity，返回同一批对象。

    `capacity = min(实测基数, per_family) × variant_dim`。

    为什么要有 `per_family` 上限：线性族（题干里带序号的，如「文件有 N 行」）
    实测会一直不重复，容量无限大。若不加限制，`allocate` 会把额度全塞给它们，
    其他族一道都分不到，结果整科题目挤在一两个知识点上。

    所有族必须在注册后调用一次，否则手写容量里的偏差会让 `allocate` 分配出重复题。
    """
    for f in families:
        base = measure_base(f)
        if base == 0:
            raise ValueError(f"{f.slug} 一道题都生成不出来")
        object.__setattr__(f, "capacity", min(base, per_family) * max(1, f.variant_dim))
    return families


#: 外壳种类轮换：让不同族用不同名字，避免全篇都是文件名。
SHELL_KINDS = ["file", "user", "service", "dir", "host"]


def build_item(fam: "GenFamily", idx: int) -> dict:
    """按题号索引生成题目内容，处理外壳变体。

    外壳变体（`variant_dim > 1`）把 idx 拆成 (内核序号, 外壳序号)：
    内核序号决定考什么，外壳序号决定题干里用哪个名字。
    这样「SUID 是什么」这类只有 4 个知识点的族也能扩到 80 道，
    且每道题的题干都不同（`app01.log` / `alice` / `svc03` …）。

    外壳以「（对象：xxx）」追加在题干末尾 —— 不改动 build() 的逻辑，
    因此不会出现「改了名字但答案没跟着改」的错误。
    """
    base = fam.base_capacity
    core, shell_idx = (idx // fam.variant_dim, idx % fam.variant_dim) \
        if fam.variant_dim > 1 else (idx, 0)
    core = core % base if base else core
    raw = fam.build(core)
    if fam.variant_dim > 1:
        # 注意：不能用内置 hash() —— 它在不同进程/解释器启动时是随机的，
        # 同一题号每次生成的题干外壳会变，判分就对不上了。用 slug 的
        # 稳定摘要（sum of ord）选外壳种类。
        k = sum(ord(c) for c in fam.slug) % len(SHELL_KINDS)
        name = shell_of(shell_idx, fam.variant_dim, SHELL_KINDS[k])
        raw = dict(raw)
        raw["prompt"] = f"{raw['prompt']}（对象：{name}）"
    return raw



# --------------------------------------------------------------------------
# 分配
# --------------------------------------------------------------------------
def allocate(families: list[GenFamily], target: int,
             floor_per_stage: int = 0) -> dict[str, int]:
    """按权重分配题量，但绝不超过各自的 capacity。

    1. 按权重算理想份额，裁到 capacity
    2. 把因裁剪空出来的额度分给还有余量的族（否则总题量会低于 target）

    `floor_per_stage` > 0 时，先保证每个**阶段**至少有这么多样题。
    如果不做这一步，容量分布不均会让某些章只有几十道题 ——
    刷到那一章时连续几十道都是同一类，体验很差。
    """
    if not families:
        return {}
    weight_sum = sum(f.weight for f in families)
    counts: dict[str, int] = {}
    for f in families:
        ideal = round(target * f.weight / weight_sum)
        counts[f.slug] = max(1, min(f.capacity, ideal))

    # 阶段保底：容量不足时在阶段内按容量比例重分
    if floor_per_stage > 0:
        stages = sorted({f.stage for f in families})
        for st in stages:
            fams = [f for f in families if f.stage == st]
            cur = sum(counts[f.slug] for f in fams)
            cap = sum(f.capacity for f in fams)
            want = min(floor_per_stage, cap)
            if cur >= want or cap == 0:
                continue
            # 先按容量比例分 want，再裁到 capacity，剩余额度补足
            need = want - cur
            stage_cap_sum = sum(f.capacity for f in fams)
            for f in fams:
                add = max(1, round(need * f.capacity / stage_cap_sum))
                counts[f.slug] = min(f.capacity, counts[f.slug] + add)
            # 逐步补齐差额（有的族可能已满）
            guard = 0
            while sum(counts[f.slug] for f in fams) < want and guard < 5000:
                guard += 1
                progressed = False
                for f in sorted(fams, key=lambda x: x.capacity - counts[x.slug],
                                reverse=True):
                    if counts[f.slug] < f.capacity:
                        counts[f.slug] += 1
                        progressed = True
                        break
                if not progressed:
                    break
            # 超了就从余量最大的往回减（保持不低于原值）
            over = sum(counts[f.slug] for f in fams) - want
            guard = 0
            while over > 0 and guard < 5000:
                guard += 1
                cand = [f for f in fams if counts[f.slug] > 1]
                if not cand:
                    break
                f = max(cand, key=lambda x: counts[x.slug] - 1)
                counts[f.slug] -= 1
                over -= 1

    diff = target - sum(counts.values())
    guard = 0
    while diff > 0 and guard < 20000:
        guard += 1
        progressed = False
        # 补差时优先补「同阶段内占比小」的族，避免把额度全塞给已经很大的族，
        # 导致各章题量重新失衡（保底白做）。
        cand = sorted(families,
                      key=lambda x: (counts[x.slug] / max(1, x.capacity),
                                     x.capacity - counts[x.slug]))
        for f in cand:
            if counts[f.slug] >= f.capacity:
                continue
            counts[f.slug] += 1
            diff -= 1
            progressed = True
            if diff <= 0:
                break
        if not progressed:
            break
    return counts


# --------------------------------------------------------------------------
# 工具
# --------------------------------------------------------------------------
def decompose(idx: int, dims: list[int]) -> list[int]:
    """把 idx 按各维度大小分解成一组下标。

    `decompose(37, [4, 8, 8])` → `[0, 4, 5]`（37 = 0*64 + 4*8 + 5）。

    这是确定性枚举的核心：容量就是各维度之积，idx 一一映射。
    """
    out = []
    rest = idx
    for d in reversed(dims):
        out.append(rest % d)
        rest //= d
    return list(reversed(out))


def choice(rng: random.Random, prompt: str, correct: str,
           distractors: list[str]) -> dict:
    """组装选择题。去重并剔除与正确答案相同的。"""
    seen = {correct}
    uniq: list[str] = []
    for d in distractors:
        if d not in seen:
            seen.add(d)
            uniq.append(d)
    return {"type": "choice", "prompt": prompt, "answer": correct,
            "distractors": uniq}


def fill(prompt: str, answer: str, accept: list[str] | None = None) -> dict:
    """组装填空题。`accept` 是等价答案列表。"""
    d = {"type": "fill_blank", "prompt": prompt, "answer": str(answer)}
    if accept:
        d["accept"] = [str(a) for a in accept]
    return d


def with_explain(item: dict, explain: str, **extra) -> dict:
    item["explain"] = explain
    item.update(extra)
    return item


def seeded(subject: str, slug: str, idx: int) -> random.Random:
    """按 (科目, 族, 题号) 建 RNG，只用于打乱选项顺序。"""
    return random.Random(f"{SALT}|{subject}|{slug}|{idx:05d}")


# --------------------------------------------------------------------------
# 容量校验
# --------------------------------------------------------------------------
def check_capacity(families: list[GenFamily], sample: int = 0) -> list[str]:
    """实测每个族能否产出声明的 capacity 道唯一题目。

    返回错误列表（空 = 全部通过）。确定性枚举下这个检查一定通过；
    如果失败，说明 build() 里有隐藏的碰撞（比如某个维度被忽略了）。
    """
    errors: list[str] = []
    for f in families:
        n = f.capacity if sample <= 0 else min(sample, f.capacity)
        prompts: set[str] = set()
        for i in range(n):
            try:
                item = build_item(f, i)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{f.subject}.{f.slug} #{i} 生成失败：{exc}")
                break
            p = item.get("prompt", "")
            if not p:
                errors.append(f"{f.subject}.{f.slug} #{i} 题干为空")
                break
            if p in prompts:
                errors.append(
                    f"{f.subject}.{f.slug} 在 #{i} 重复（声明容量 {f.capacity}，"
                    f"实际不足）：{p[:60]}")
                break
            prompts.add(p)

            if item.get("type", "choice") == "choice":
                if not item.get("answer"):
                    errors.append(f"{f.subject}.{f.slug} #{i} 缺正确答案")
                    break
                if len(item.get("distractors") or []) < 2:
                    errors.append(f"{f.subject}.{f.slug} #{i} 干扰项少于 2 个")
                    break
                opts = [item["answer"]] + list(item["distractors"])
                if len(set(opts)) != len(opts):
                    errors.append(f"{f.subject}.{f.slug} #{i} 选项有重复")
                    break
    return errors
