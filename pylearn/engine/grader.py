"""判分：choice / fill_blank / code_fill / debug。

原则：能真跑的题一律真跑，不比对字符串。只有客观题（选择/填空）才做文本匹配。
"""

from __future__ import annotations

import re

from pylearn.curriculum.models import Exercise
from pylearn.runner.backend import RunResult, for_platform


def normalize(text: str) -> str:
    """归一化空白：去掉行尾空格、合并连续空行、strip 整体。"""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    out: list[str] = []
    for line in lines:
        if line == "" and (not out or out[-1] == ""):
            continue
        out.append(line)
    return "\n".join(out).strip()


def grade(exercise: Exercise, answer: str, platform: str | None = None) -> dict:
    """判分。返回 {ok, score, message, line?, hint?}。"""
    kind = exercise.type
    if kind == "choice":
        return _grade_choice(exercise, answer)
    if kind == "fill_blank":
        return _grade_fill(exercise, answer)
    if kind in {"code_fill", "debug"}:
        return _grade_code(exercise, answer, platform)
    return {"ok": False, "score": 0, "message": f"未知题型：{kind}"}


def _grade_choice(exercise: Exercise, answer: str) -> dict:
    ok = str(answer).strip() == str(exercise.answer).strip()
    return {
        "ok": ok,
        "score": exercise.score if ok else 0,
        "message": "正确" if ok else f"不对，正确答案是 {exercise.answer}",
        "explain": exercise.explain,
    }


def _grade_fill(exercise: Exercise, answer: str) -> dict:
    got = normalize(answer)
    expected = normalize(exercise.answer)
    ok = got == expected
    if not ok and exercise.expected_stdout:
        # 正则匹配（题目把答案写成正则时）
        try:
            ok = re.fullmatch(exercise.answer, got) is not None
        except re.error:
            ok = False
    return {
        "ok": ok,
        "score": exercise.score if ok else 0,
        "message": "正确" if ok else "答案不对，再想想",
        "explain": exercise.explain,
    }


def _grade_code(exercise: Exercise, answer: str, platform: str | None) -> dict:
    code = _fill_skeleton(exercise, answer)
    backend = for_platform(platform)
    result: RunResult = backend.run(code, exercise.stdin, 10.0)

    if result.blocked:
        return {"ok": False, "score": 0, "message": result.blocked}
    if result.timed_out:
        return {"ok": False, "score": 0, "message": "运行超时，检查是不是有死循环"}
    if result.exit_code != 0:
        return {
            "ok": False,
            "score": 0,
            "message": "代码报错，没跑通",
            "stderr": result.stderr,
            "line": _error_line(result.stderr),
        }

    if exercise.assertions:
        failures = _check_assertions(exercise.assertions, result.stdout)
        if failures:
            return {"ok": False, "score": 0, "message": failures[0],
                    "stderr": result.stderr}

    if exercise.expected_stdout:
        got = normalize(result.stdout)
        want = normalize(exercise.expected_stdout)
        if got != want:
            return {
                "ok": False,
                "score": 0,
                "message": "输出和预期不一致",
                "expected": exercise.expected_stdout,
                "actual": result.stdout,
            }

    return {
        "ok": True,
        "score": exercise.score,
        "message": "通过",
        "stdout": result.stdout,
        "explain": exercise.explain,
    }


def _fill_skeleton(exercise: Exercise, answer: str) -> str:
    """把学员填的内容补进 skeleton 的 ___ 占位符。"""
    if exercise.type != "code_fill":
        return answer
    if "___" in exercise.skeleton:
        return exercise.skeleton.replace("___", answer, 1)
    return answer


def _check_assertions(assertions: list[str], stdout: str) -> list[str]:
    """执行题目内置断言，例如 `stdout == "ok"`。"""
    failures = []
    env = {"stdout": stdout, "len": len, "str": str, "int": int, "float": float}
    for expr in assertions:
        try:
            if not eval(expr, {"__builtins__": {}}, env):  # noqa: S307 —— 表达式来自课程数据
                failures.append(f"断言未通过：{expr}")
        except Exception as exc:  # noqa: BLE001
            failures.append(f"断言无法执行：{expr}（{exc}）")
    return failures


def _error_line(stderr: str) -> int | None:
    match = re.search(r'File "<学员代码>", line (\d+)', stderr)
    return int(match.group(1)) if match else None
