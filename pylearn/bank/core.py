"""题库：程序化生成的刷题数据。

为什么不用静态 JSON：
- 6 万道题写成 JSON 是几十 MB，塞进 APK 既胖又拖慢首屏；
- 题号稳定（`B3.slice.0123`），调权重不会让别的题整体位移；
- 每道题的 `expectedStdout` 都是**生成时真跑出来的**，不是手写常量。

三条硬约束：
1. 同一个 `id` 永远生成同一道题（RNG 用 `f"{SALT}|{stage}|{slug}|{idx}"` 做种子，
   Python 对 str 种子的哈希是 sha512，跨进程跨版本稳定）。
2. 每道题生成完必须能原样跑出 `expectedStdout`，校验脚本会全量复验。
3. 生成的代码只用 Android 后端白名单里的标准库（见 runner/sandbox.py）。
"""

from __future__ import annotations

import builtins as _builtins
import importlib
import random
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable

#: 每个阶段固定题量。10 个阶段 = 64000 道。
TARGET_PER_STAGE = 6400
SALT = "pylearn.bank.v1"

_STAGE_MODULES = tuple(f"gen_stage{n:02d}" for n in range(1, 11))


class BankError(RuntimeError):
    """题库数据不合法。"""


@dataclass(frozen=True)
class Family:
    """一个出题模板族。

    `weight` 只决定该族在所属阶段里的题量占比，不决定绝对数量 ——
    绝对数量由 `_counts()` 按 `TARGET_PER_STAGE` 均摊得出，所以调权重不会
    改变阶段总题量。
    """

    stage: int
    slug: str
    topic: str
    weight: int
    level: int
    build: Callable[[random.Random], dict]


# --------------------------------------------------------------------------
# 执行取真值
# --------------------------------------------------------------------------
class _Stdin:
    """把 stdin 文本按行喂给 input()。"""

    def __init__(self, text: str) -> None:
        self._lines = iter(text.splitlines())

    def __call__(self, prompt: str = "") -> str:
        try:
            return next(self._lines)
        except StopIteration:
            raise EOFError("EOF when reading a line") from None


def run_code(code: str, stdin: str = "") -> str:
    """在进程内执行生成的代码，返回 stdout。

    不用 `redirect_stdout`：那是改全局 `sys.stdout`，而服务器是每请求一线程，
    两个请求同时生成题目会互相串台。这里把 `print` 直接注入命名空间，天然线程安全。

    同理 `open()` 也被替换掉：生成的代码偶尔要演示文件读写，直接写会落到当前
    工作目录（桌面端污染项目目录，Android 上可能无权限）。这里把相对路径重定向到
    本次调用的临时目录，用完即删。不能用 os.chdir —— 那是进程级状态，多线程会互踩。
    """
    import tempfile

    lines: list[str] = []

    def _print(*args, sep=" ", end="\n", **_kw):
        lines.append(sep.join(str(a) for a in args) + end)

    tmp = tempfile.TemporaryDirectory(prefix="pylearn-bank-")
    base = tmp.name
    real_open = open

    def _open(file, mode="r", *args, **kwargs):
        path = str(file)
        if not path.startswith("/") and not path[1:2] == ":":
            path = __import__("os").path.join(base, path)
        return real_open(path, mode, *args, **kwargs)

    builtins = dict(_builtins.__dict__)
    builtins["open"] = _open

    ns = {"__builtins__": builtins, "__name__": "__main__",
          "print": _print, "input": _Stdin(stdin)}
    # 生成代码里的 logging.basicConfig 演示题会改进程级 root logger，等于把
    # App 自己的日志配置覆盖掉。执行前后快照还原，保证生成题目无副作用。
    import logging as _logging

    root = _logging.getLogger()
    saved_level, saved_handlers = root.level, list(root.handlers)
    try:
        exec(compile(code, "<bank>", "exec"), ns)  # noqa: S102 —— 代码由本模块自己构造
    finally:
        root.setLevel(saved_level)
        root.handlers = saved_handlers
        tmp.cleanup()
    return "".join(lines)


# --------------------------------------------------------------------------
# 题目构造助手
# --------------------------------------------------------------------------
def pick_options(rng: random.Random, correct: str,
                 distractors: list[str]) -> tuple[list[str], int]:
    """把正确项和干扰项打乱，返回 (选项, 正确下标)。"""
    opts = [correct] + [d for d in distractors if d != correct]
    rng.shuffle(opts)
    return opts, opts.index(correct)


def cf(prompt: str, skeleton: str, answer: str, hints=(), explain: str = "",
       stdin: str = "") -> dict:
    """代码补全题。`expectedStdout` 由真跑得到。"""
    code = skeleton.replace("___", str(answer), 1)
    stdout = run_code(code, stdin)
    if not stdout.strip():
        # 空输出会让 grader 跳过输出比对（if exercise.expected_stdout:），
        # 等于这题只检查「不报错」。出题人几乎从不是这个意思。
        raise BankError(f"题目「{prompt[:30]}…」的答案不产生任何输出，无法判分")
    return {
        "type": "code_fill",
        "prompt": prompt,
        "skeleton": skeleton,
        "answer": str(answer),
        "expectedStdout": stdout,
        "stdin": stdin,
        "hints": list(hints),
        "explain": explain,
    }


def ch(prompt: str, correct: str, distractors: list[str], rng: random.Random,
       explain: str = "", hints=()) -> dict:
    opts, idx = pick_options(rng, correct, distractors)
    return {
        "type": "choice",
        "prompt": prompt,
        "options": opts,
        "answer": str(idx),
        "explain": explain,
        "hints": list(hints),
    }


def fb(prompt: str, answer: str, hints=(), explain: str = "") -> dict:
    return {"type": "fill_blank", "prompt": prompt, "answer": str(answer),
            "hints": list(hints), "explain": explain}


def dbg(prompt: str, broken: str, fixed: str, hints=(), explain: str = "",
        stdin: str = "") -> dict:
    return {
        "type": "debug",
        "prompt": prompt,
        "skeleton": broken,
        "answer_code": fixed,
        "answer": "",
        "expectedStdout": run_code(fixed, stdin),
        "stdin": stdin,
        "hints": list(hints),
        "explain": explain,
    }


# --------------------------------------------------------------------------
# 注册表
# --------------------------------------------------------------------------
@lru_cache(maxsize=1)
def families() -> tuple[Family, ...]:
    out: list[Family] = []
    for name in _STAGE_MODULES:
        mod = importlib.import_module(f"pylearn.bank.{name}")
        out.extend(mod.FAMILIES)

    seen: set[tuple[int, str]] = set()
    for fam in out:
        if fam.stage < 1 or fam.stage > 10:
            raise BankError(f"族 {fam.slug} 的 stage 越界：{fam.stage}")
        key = (fam.stage, fam.slug)
        if key in seen:
            raise BankError(f"同阶段内 slug 重复：{fam.stage}.{fam.slug}")
        seen.add(key)
        if fam.weight < 1:
            raise BankError(f"族 {fam.slug} 的 weight 必须 >= 1")
    return tuple(out)


def _raw_counts(stage: int) -> dict[str, int]:
    fams = [f for f in families() if f.stage == stage]
    if not fams:
        return {}
    weight_sum = sum(f.weight for f in fams)
    counts = {f.slug: max(1, round(TARGET_PER_STAGE * f.weight / weight_sum)) for f in fams}

    # 把差额（四舍五入的余量）补给权重最大的族，保证阶段题量正好 TARGET_PER_STAGE
    diff = TARGET_PER_STAGE - sum(counts.values())
    order = sorted(fams, key=lambda f: f.weight, reverse=True)
    i = 0
    while diff != 0 and i < len(order):
        slug = order[i].slug
        if diff > 0:
            counts[slug] += diff
            diff = 0
        elif counts[slug] + diff >= 1:
            counts[slug] += diff
            diff = 0
        else:
            diff += counts[slug] - 1
            counts[slug] = 1
        i += 1
    if diff != 0:
        raise BankError(f"阶段 {stage} 题量无法配平，还差 {diff}")
    return counts


@lru_cache(maxsize=None)
def counts(stage: int) -> dict[str, int]:
    return dict(_raw_counts(stage))


@lru_cache(maxsize=None)
def layout(stage: int) -> tuple[tuple[str, int], ...]:
    """该阶段可用的 (slug, 题量) 列表，按族声明顺序。"""
    order = [f.slug for f in families() if f.stage == stage]
    c = counts(stage)
    return tuple((slug, c[slug]) for slug in order)


@lru_cache(maxsize=None)
def _ids(stage: int) -> tuple[str, ...]:
    return tuple(
        f"B{stage}.{slug}.{i:04d}"
        for slug, n in layout(stage)
        for i in range(n)
    )


def stage_size(stage: int) -> int:
    return sum(n for _, n in layout(stage))


def total() -> int:
    return sum(stage_size(s) for s in range(1, 11))


def topics(stage: int) -> list[dict]:
    """题目页左侧要用的主题清单（含题量、学习目的、知识点）。

    `goal`/`points` 来自 `meta.py`，缺元数据会在那里抛 BankError —— 这里不吞。
    """
    from pylearn.bank.meta import meta_for

    detail = {f.slug: f.topic for f in families() if f.stage == stage}
    out: list[dict] = []
    for slug, n in layout(stage):
        goal, points = meta_for(slug)
        out.append({"slug": slug, "topic": detail[slug], "count": n,
                    "goal": goal, "points": list(points)})
    return out


@lru_cache(maxsize=None)
def _family_map() -> dict[tuple[int, str], Family]:
    return {(f.stage, f.slug): f for f in families()}


def parse_id(qid: str) -> tuple[int, str, int]:
    try:
        head, slug, num = qid.split(".")
        stage = int(head.lstrip("Bb"))
        idx = int(num)
    except (ValueError, AttributeError):
        raise BankError(f"题号不合法：{qid}") from None
    return stage, slug, idx


@lru_cache(maxsize=4096)
def get(qid: str) -> dict:
    """按题号取题。同一个题号永远返回同一道题。"""
    stage, slug, idx = parse_id(qid)
    fam = _family_map().get((stage, slug))
    if fam is None:
        raise BankError(f"题库里没有 {stage}.{slug}")
    if idx < 0 or idx >= counts(stage).get(slug, 0):
        raise BankError(f"题号越界：{qid}")

    rng = random.Random(f"{SALT}|{stage}|{slug}|{idx:04d}")
    payload = fam.build(rng)
    if not isinstance(payload, dict) or "type" not in payload:
        raise BankError(f"{qid} 生成失败")

    payload.update({"id": qid, "stage": stage, "topic": fam.topic,
                    "slug": slug, "level": fam.level})
    # 每道题都带上主题的学习目的和知识点，前端不必再按主题去查一次。
    # 放在 update 之后：meta 缺失会抛 BankError，让「漏写元数据」在出题时就暴露。
    from pylearn.bank.meta import meta_for

    goal, points = meta_for(slug)
    payload["goal"] = goal
    payload["points"] = list(points)
    payload.setdefault("hints", [])
    payload.setdefault("explain", "")
    payload.setdefault("stdin", "")
    return payload


def sample(stage: int, n: int, topic: str | None = None,
           seed: int | str | None = None) -> list[dict]:
    """随机抽 n 道题。topic 给定时只从该主题抽。"""
    rng = random.Random(seed if seed is not None else f"draw|{stage}|{topic}")
    if topic:
        n_slots = counts(stage).get(topic, 0)
        if not n_slots:
            raise BankError(f"阶段 {stage} 没有主题 {topic}")
        picks = [f"B{stage}.{topic}.{rng.randrange(n_slots)}" for _ in range(n)]
    else:
        pool = _ids(stage)
        picks = [rng.choice(pool) for _ in range(n)]
    return [get(qid) for qid in picks]


def stats() -> dict:
    return {
        "total": total(),
        "stages": [{"stage": s, "size": stage_size(s),
                    "topics": len(topics(s))} for s in range(1, 11)],
    }


def to_exercise(item: dict):
    """把生成的题转成 grader 认识的形式。

    放在这里而不是 routes 里：grader 依赖 `Exercise` 数据类，题库是唯一
    需要「现场造 Exercise」的地方，转换规则跟着数据源走才不会两边不同步。
    """
    from pylearn.curriculum.models import Exercise

    kind = item["type"]
    if kind == "choice":
        return Exercise(
            type=kind,
            prompt=item["prompt"],
            answer=str(item["answer"]),
            options=list(item.get("options") or []),
            score=item.get("score", 5),
            hints=list(item.get("hints") or []),
            explain=item.get("explain", ""),
        )
    if kind == "fill_blank":
        return Exercise(
            type=kind,
            prompt=item["prompt"],
            answer=str(item["answer"]),
            score=item.get("score", 5),
            hints=list(item.get("hints") or []),
            explain=item.get("explain", ""),
        )
    return Exercise(
        type=kind,
        prompt=item["prompt"],
        answer=str(item.get("answer", "")),
        skeleton=item.get("skeleton", ""),
        answer_code=item.get("answer_code", ""),
        expected_stdout=item.get("expectedStdout", ""),
        stdin=item.get("stdin", ""),
        assertions=list(item.get("assertions") or []),
        hints=list(item.get("hints") or []),
        explain=item.get("explain", ""),
        score=item.get("score", 10),
    )
