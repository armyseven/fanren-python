"""校验全部课程数据。

守三条不变量：
1. `demo.expected` 与真实 stdout **逐字节一致**（含末尾换行）
2. 每道 code_fill / debug 的 expectedStdout 由真实运行产生
3. 阶段数 = STAGE_COUNT，课时 ID 不重复，练习题至少 1 道
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CURRICULUM = ROOT / "data" / "curriculum"
sys.path.insert(0, str(ROOT))

EXPECTED_STAGE_COUNT = 10


def run_real(code: str, stdin_text: str = "") -> tuple[str, str, int]:
    """用真实解释器执行，返回 (stdout, stderr, returncode)。"""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "case.py"
        path.write_text(code, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-u", "-X", "utf8", str(path)],
            input=stdin_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            cwd=tmp,
        )
        return proc.stdout, proc.stderr, proc.returncode


def fill(skeleton: str, answer: str) -> str:
    return skeleton.replace("___", answer, 1) if "___" in skeleton else skeleton


def check_stage(path: Path, errors: list[str]) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    stats = {"lessons": 0, "exercises": 0, "demos": 0, "projects": 0}

    for chapter in data.get("chapters", []):
        for lesson in chapter.get("lessons", []):
            stats["lessons"] += 1
            lid = lesson.get("id", "?")

            demo = lesson.get("demo") or {}
            if demo.get("code"):
                out, err, code = run_real(demo["code"], demo.get("stdin", ""))
                if code != 0:
                    errors.append(f"{path.name} {lid} demo 执行失败：{err.strip()[:200]}")
                elif out != demo.get("expected", ""):
                    errors.append(
                        f"{path.name} {lid} demo 输出不一致\n"
                        f"    期望 {demo.get('expected')!r}\n    实际 {out!r}"
                    )
                else:
                    stats["demos"] += 1

            exercises = lesson.get("exercises", [])
            if not exercises:
                errors.append(f"{path.name} {lid} 没有练习题")
            for idx, ex in enumerate(exercises):
                stats["exercises"] += 1
                kind = ex.get("type")
                if kind == "code_fill":
                    code_str = fill(ex.get("skeleton", ""), str(ex.get("answer", "")))
                    if not code_str.strip():
                        errors.append(f"{path.name} {lid} 练习{idx} 代码补全为空")
                        continue
                    out, err, code = run_real(code_str, ex.get("stdin", ""))
                    if code != 0:
                        errors.append(
                            f"{path.name} {lid} 练习{idx} 答案跑不通：{err.strip()[:200]}"
                        )
                    elif "expectedStdout" in ex and out != ex["expectedStdout"]:
                        errors.append(
                            f"{path.name} {lid} 练习{idx} 输出不一致\n"
                            f"    期望 {ex['expectedStdout']!r}\n    实际 {out!r}"
                        )
                elif kind == "debug":
                    code_str = str(ex.get("answer_code", ""))
                    out, err, code = run_real(code_str, ex.get("stdin", ""))
                    if code != 0:
                        errors.append(f"{path.name} {lid} 练习{idx} 改错答案跑不通：{err.strip()[:200]}")
                    elif "expectedStdout" in ex and out != ex["expectedStdout"]:
                        errors.append(f"{path.name} {lid} 练习{idx} 改错输出不一致")
                elif kind in {"choice", "fill_blank"}:
                    if not str(ex.get("answer", "")).strip():
                        errors.append(f"{path.name} {lid} 练习{idx} 缺少答案")

            if lesson.get("advanced") is None:
                errors.append(f"{path.name} {lid} 缺少 advanced 字段")
            if lid.startswith("L9-"):
                stats["projects"] += 1

    return stats


def main() -> int:
    errors: list[str] = []
    files = sorted(CURRICULUM.glob("stage-*.json"))
    if len(files) != EXPECTED_STAGE_COUNT:
        errors.append(f"阶段文件数 {len(files)} != {EXPECTED_STAGE_COUNT}")

    ids: set[str] = set()
    total = {"lessons": 0, "exercises": 0, "demos": 0, "projects": 0}

    for path in files:
        try:
            stats = check_stage(path, errors)
        except json.JSONDecodeError as exc:
            errors.append(f"{path.name} JSON 解析失败：{exc}")
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if int(data.get("stage", 0)) != int(path.stem.split("-")[1]):
            errors.append(f"{path.name} 的 stage 字段与文件名不符")
        for chapter in data.get("chapters", []):
            for lesson in chapter.get("lessons", []):
                if lesson.get("id") in ids:
                    errors.append(f"课时 ID 重复：{lesson.get('id')}")
                ids.add(lesson.get("id", ""))
        for key in total:
            total[key] += stats[key]

    print(f"阶段 {len(files)} 个 | 课时 {total['lessons']} | 练习 {total['exercises']} "
          f"| demo 校验通过 {total['demos']} | 实战 {total['projects']}")

    if errors:
        print(f"\n发现 {len(errors)} 个问题：")
        for err in errors:
            print("  ✗", err)
        return 1

    print("全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
