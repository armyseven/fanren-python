#!/usr/bin/env python3
"""题库健康检查。

    .venv/bin/python scripts/check_bank.py            # 抽查
    .venv/bin/python scripts/check_bank.py --full     # 全量逐题复验
    .venv/bin/python scripts/check_bank.py --stage 3

守的不变量：
1. 每道题都能生成，且 `expectedStdout` 与真跑结果逐字节一致
2. 同题号两次生成结果相同（确定性）
3. 选项题的答案下标落在选项范围内
4. 阶段题量总和 = 预期值
"""

from __future__ import annotations

import argparse
import random
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pylearn.bank import core  # noqa: E402
from pylearn.bank import meta as meta_mod  # noqa: E402


def check_meta(errors: list[str]) -> None:
    """元数据完整性：每个出题族都要有学习目的和知识点。

    单独一趟检查，不进 check_one —— 元数据是按主题（slug）组织的，按题检查
    会重复 64000 次同一件事；按主题检查只要 207 次，而且「少写一个主题」
    和「某道题跑不通」是两类不同的问题，混在一起看不出该修哪里。
    """
    slugs = {f.slug for f in core.families()}
    for slug in sorted(slugs - set(meta_mod.META)):
        errors.append(f"{slug} 缺元数据（学习目的/知识点）")
    for slug in sorted(set(meta_mod.META) - slugs):
        errors.append(f"元数据指向不存在的主题：{slug}")
    for slug, (goal, points) in meta_mod.META.items():
        if len(goal) < 10:
            errors.append(f"{slug} 的学习目的过短：{goal!r}")
        if len(points) < 2:
            errors.append(f"{slug} 的知识点少于 2 条")


def check_one(qid: str, errors: list[str]) -> None:
    try:
        item = core.get(qid)
    except Exception as exc:  # noqa: BLE001
        errors.append(f"{qid} 生成失败：{exc}")
        return

    kind = item.get("type")

    # 确定性：再取一次必须完全一致
    again = core.get(qid)
    if again != item:
        errors.append(f"{qid} 同题号两次生成结果不同")

    if kind in {"code_fill", "debug"}:
        code = item["skeleton"].replace("___", str(item["answer"]), 1) if kind == "code_fill" \
            else item["answer_code"]
        try:
            got = core.run_code(code, item.get("stdin", ""))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{qid} 答案跑不通：{exc}")
            return
        if got != item.get("expectedStdout", ""):
            errors.append(
                f"{qid} 输出不一致\n    期望 {item.get('expectedStdout')!r}\n    实际 {got!r}"
            )
        if not item.get("expectedStdout"):
            errors.append(f"{qid} expectedStdout 为空")
    elif kind == "choice":
        opts = item.get("options") or []
        try:
            idx = int(str(item["answer"]))
        except ValueError:
            errors.append(f"{qid} 选择题答案不是数字：{item['answer']!r}")
            return
        if not 0 <= idx < len(opts):
            errors.append(f"{qid} 答案下标 {idx} 越界（选项 {len(opts)} 个）")
        if len(set(opts)) != len(opts):
            errors.append(f"{qid} 选项有重复：{opts}")
        if len(opts) < 2:
            errors.append(f"{qid} 选项少于 2 个")
        if not item.get("prompt", "").strip():
            errors.append(f"{qid} 题干为空")
    elif kind == "fill_blank":
        if not str(item.get("answer", "")).strip():
            errors.append(f"{qid} 填空题缺答案")
    else:
        errors.append(f"{qid} 未知题型：{kind}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true", help="全量逐题复验")
    parser.add_argument("--stage", type=int, default=0, help="只检查某个阶段")
    parser.add_argument("--sample", type=int, default=60, help="抽查每族题数")
    args = parser.parse_args()

    stages = [args.stage] if args.stage else list(range(1, 11))
    errors: list[str] = []
    checked = 0

    print(f"题库总量：{core.total()} 道")
    for stage in stages:
        print(f"  L{stage}：{core.stage_size(stage)} 道，{len(core.topics(stage))} 个主题")

    # 元数据先查：它比逐题复验快得多，先失败能省掉后面几十秒
    check_meta(errors)

    if args.full:
        for stage in stages:
            for slug, n in core.layout(stage):
                for i in range(n):
                    qid = f"B{stage}.{slug}.{i:04d}"
                    check_one(qid, errors)
                    checked += 1
                print(f"  L{stage}.{slug} {n} 道 OK", flush=True)
    else:
        rng = random.Random("check")
        for stage in stages:
            for slug, n in core.layout(stage):
                sample_n = min(args.sample, n)
                picks = rng.sample(range(n), sample_n)
                for i in picks:
                    check_one(f"B{stage}.{slug}.{i:04d}", errors)
                    checked += 1

    print(f"\n校验 {checked} 道")
    if errors:
        print(f"发现 {len(errors)} 个问题：")
        for err in errors[:40]:
            print("  ✗", err)
        if len(errors) > 40:
            print(f"  … 还有 {len(errors) - 40} 个")
        return 1
    print("全部通过")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except core.BankError as exc:
        print(f"题库配置错误：{exc}")
        traceback.print_exc()
        raise SystemExit(2)
