#!/usr/bin/env python3
"""端点验收：对题库的每个主题抽一题，用「正确答案」提交，必须判过。

守的不变量：题库生成的答案一定能被 grader 接受。
如果题目生成器和 grader 对同一份数据的理解不一致（比如占位符替换位置、
选项下标含义），这里会立刻暴露出来 —— 光看 expectedStdout 是对的还不够。
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pylearn.bank import core as bank  # noqa: E402


def post(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.loads(resp.read())


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8770"
    failures: list[str] = []
    checked = 0

    for stage in range(1, 11):
        for topic in bank.topics(stage):
            slug = topic["slug"]
            try:
                drawn = get(f"{base}/api/bank/draw?stage={stage}&n=1&topic={slug}&seed=accept")
            except urllib.error.HTTPError as exc:
                failures.append(f"L{stage}.{slug} 抽题失败 HTTP {exc.code}")
                continue
            if not drawn.get("ok"):
                failures.append(f"L{stage}.{slug} 抽题返回 ok=false：{drawn.get('error')}")
                continue

            item = drawn["data"][0]
            # debug 题的正确答案在 answer_code（改错题没有单一「空」要填，
            # 学员交的是整段修好的代码），其余题型在 answer。
            answer = str(item.get("answer") or item.get("answer_code") or "")
            if not answer:
                failures.append(f"{item['id']} 没有答案字段")
                continue

            result = post(f"{base}/api/bank/submit", {"id": item["id"], "answer": answer})
            checked += 1
            if not result.get("ok"):
                failures.append(
                    f"{item['id']} 正确答案被判错：{result.get('message')} "
                    f"expected={result.get('expected')!r} actual={result.get('actual')!r}"
                )

    print(f"验收 {checked} 个主题")
    if failures:
        print(f"发现 {len(failures)} 个问题：")
        for f in failures[:30]:
            print("  ✗", f)
        if len(failures) > 30:
            print(f"  … 还有 {len(failures) - 30} 个")
        return 1
    print("全部通过：每个主题的正确答案都被判过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
