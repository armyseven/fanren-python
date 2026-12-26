"""Android 后端：进程内 exec + sys.settrace 指令预算 + 虚拟 stdin。

为什么必须这么做（写在代码里，免得以后有人"优化"掉）：
- Chaquopy 把 Python 跑在 App 主进程内，**没有独立解释器可 spawn**。
  `subprocess.run([sys.executable, ...])` 会重新启动整个 App。
- `sys.stdin` 在 Chaquopy 上永远返回 EOF，`input()` 全部失败，必须注入 StringIO。
- `sys.settrace` 的 line 事件能**从 tracer 抛异常**，这是 Android 上唯一可靠的
  软超时手段。代价是执行慢 10–50 倍，UI 上必须如实说明。
"""

from __future__ import annotations

import contextlib
import io
import sys
import threading
import time

from pylearn import config
from pylearn.runner import sandbox
from pylearn.runner.backend import RunResult

import builtins

SAFE_BUILTINS = {
    name: getattr(builtins, name)
    for name in (
        "abs", "all", "any", "bin", "bool", "bytearray", "bytes", "callable", "chr",
        "dict", "divmod", "enumerate", "filter", "float", "format", "frozenset",
        "hasattr", "hash", "hex", "id", "input", "int", "isinstance", "issubclass",
        "iter", "len", "list", "map", "max", "min", "next", "object", "oct", "open",
        "ord", "pow", "print", "range", "repr", "reversed", "round", "set", "slice",
        "sorted", "str", "sum", "tuple", "type", "vars", "zip", "__import__",
        "Exception", "ValueError", "TypeError", "KeyError", "IndexError",
        "AttributeError", "NameError", "ZeroDivisionError", "StopIteration",
        "RuntimeError", "NotImplementedError", "ArithmeticError", "LookupError",
        "OSError", "FileNotFoundError", "ImportError", "ModuleNotFoundError",
        "SyntaxError", "AssertionError", "BaseException", "True", "False", "None",
        "Ellipsis", "NotImplemented",
    )
}


def _make_tracer(state: dict, deadline: float, max_ops: int):
    def tracer(frame, event, arg):
        if event == "line":
            state["ops"] += 1
            if state["ops"] > max_ops:
                state["killed"] = True
                state["why"] = "执行超时：指令数超过上限，可能有死循环"
                raise TimeoutError(state["why"])
            if time.monotonic() > deadline:
                state["killed"] = True
                state["why"] = "执行超时：超过 10 秒还没跑完"
                raise TimeoutError(state["why"])
        return tracer

    return tracer


def run_android(code: str, stdin_text: str = "", timeout_s: float = 10.0,
                max_ops: int = 200_000) -> RunResult:
    """进程内执行。桌面 pytest 用 `for_platform("android")` 直接覆盖此路径。"""
    reason = sandbox.scan(code, whitelist=sandbox.ANDROID_WHITELIST)
    if reason:
        return RunResult(stderr=reason, exit_code=1, blocked=reason,
                         backend="android")

    out, err = io.StringIO(), io.StringIO()
    started = time.monotonic()
    deadline = started + timeout_s
    state = {"ops": 0, "killed": False, "why": ""}
    result: dict = {}

    def worker():
        old_stdin = sys.stdin
        sys.settrace(_make_tracer(state, deadline, max_ops))
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                # Chaquopy 的 sys.stdin 永远 EOF，必须换成 StringIO
                sys.stdin = io.StringIO(stdin_text)
                exec(compile(code, "<学员代码>", "exec"),
                     {"__name__": "__main__", "__builtins__": SAFE_BUILTINS})
            result["ok"] = True
        except SystemExit as exc:
            result["exit"] = exc.code if isinstance(exc.code, int) else 0
        except BaseException as exc:  # noqa: BLE001 —— 学员代码什么都能抛
            # tracer 抛的 TimeoutError 是超时，不是学员代码的异常
            if state["killed"]:
                result["killed"] = True
            else:
                result["exc"] = exc
        finally:
            sys.settrace(None)
            sys.stdin = old_stdin

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    thread.join(timeout_s + 1.0)
    duration = int((time.monotonic() - started) * 1000)

    if thread.is_alive():
        # 线程泄漏：tracer 不触发（C 扩展里死循环）时 join 超时，线程仍活着。
        # 每次运行新建 StringIO，泄漏的线程持有旧引用，不影响下一次；但线程本身
        # 无法回收，连续触发会累积 —— UI 上要提示"请关闭该练习后重试"。
        return RunResult(stdout="", stderr="执行超时，已中止。请关闭该练习后重试",
                         exit_code=-1, duration_ms=duration, timed_out=True,
                         backend="android")

    stdout = _clip(out.getvalue())
    stderr = _clip(err.getvalue())
    truncated = len(stdout) >= config.MAX_OUTPUT_BYTES or len(stderr) >= config.MAX_OUTPUT_BYTES

    if result.get("killed"):
        return RunResult(stdout=stdout, stderr=state["why"] or "执行超时",
                         exit_code=-1, duration_ms=duration, timed_out=True,
                         truncated=truncated, backend="android")

    if "exc" in result:
        import traceback

        stderr = (stderr + "".join(
            traceback.format_exception(type(result["exc"]), result["exc"],
                                       result["exc"].__traceback__)
        )).strip()
        # traceback 里的文件名统一成 <学员代码>（compile 已指定，这里兜底）
        stderr = stderr.replace("<string>", "<学员代码>")
        return RunResult(stdout=stdout, stderr=stderr, exit_code=1,
                         duration_ms=duration, truncated=truncated,
                         backend="android")

    return RunResult(stdout=stdout, stderr=stderr,
                     exit_code=int(result.get("exit", 0)),
                     duration_ms=duration, truncated=truncated, backend="android")


def _clip(text: str) -> str:
    limit = config.MAX_OUTPUT_BYTES
    if len(text) <= limit:
        return text
    return text[:limit] + "\n……（输出过长，已截断）"


class AndroidBackend:
    name = "android"

    def run(self, code: str, stdin_text: str = "", timeout_s: float = 10.0) -> RunResult:
        return run_android(code, stdin_text, timeout_s)
