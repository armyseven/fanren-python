"""桌面后端：子进程 + rlimit + 超时。

关键：不直接把学员代码写成脚本执行，而是让 bootstrap 读文件后
`exec(compile(src, "<学员代码>", "exec"))`。这样 traceback 里的文件名与 Android
完全一致，"逐字节一致"才可能成立。
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from pylearn.runner import sandbox
from pylearn.runner.backend import RunResult

#: 输出上限（字节）。超过就截断并在末尾加提示。
MAX_OUTPUT_BYTES = 200 * 1024

BOOTSTRAP = r'''
import sys, traceback
src = open(sys.argv[1], encoding="utf-8").read()
g = {"__name__": "__main__"}
try:
    exec(compile(src, "<学员代码>", "exec"), g)
except SystemExit as e:
    sys.exit(e.code if isinstance(e.code, int) else (0 if e.code is None else 1))
except BaseException:
    traceback.print_exc()
    sys.exit(1)
'''


class DesktopBackend:
    name = "desktop"

    def run(self, code: str, stdin_text: str = "", timeout_s: float = 10.0) -> RunResult:
        reason = sandbox.scan(code)
        if reason:
            return RunResult(stderr=reason, exit_code=1, blocked=reason, backend=self.name)

        started = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="pylearn-") as tmp:
            tmp_path = Path(tmp)
            script = tmp_path / "_bootstrap.py"
            payload = tmp_path / "_student.py"
            script.write_text(BOOTSTRAP, encoding="utf-8")
            payload.write_text(code, encoding="utf-8")

            try:
                proc = subprocess.run(
                    [sys.executable, "-u", "-X", "utf8", str(script), str(payload)],
                    input=stdin_text,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout_s,
                    cwd=tmp,
                    env={
                        **os.environ,
                        "PYTHONUTF8": "1",
                        "PYTHONIOENCODING": "utf-8",
                        "PYTHONDONTWRITEBYTECODE": "1",
                    },
                    preexec_fn=sandbox.limits(),
                )
            except subprocess.TimeoutExpired as exc:
                return RunResult(
                    stdout=_text(exc.stdout),
                    stderr=(_text(exc.stderr) + "\n执行超时：超过 10 秒还没跑完").strip(),
                    exit_code=-1,
                    duration_ms=int((time.monotonic() - started) * 1000),
                    timed_out=True,
                    backend=self.name,
                )
            except Exception as exc:  # 兜底，别让服务 500
                return RunResult(stderr=f"执行器异常：{exc}", exit_code=-1, backend=self.name)

        return RunResult(
            stdout=_clip(proc.stdout or ""),
            stderr=_clip(proc.stderr or ""),
            exit_code=proc.returncode,
            duration_ms=int((time.monotonic() - started) * 1000),
            truncated=_is_truncated(proc.stdout, proc.stderr),
            # SIGXCPU(-24)：RLIMIT_CPU 先于 subprocess timeout 触发（CPU 限制 5s <
            # 超时 10s），这是死循环被系统杀掉，对用户来说同样是"跑太久"。
            timed_out=proc.returncode == -24,
            backend=self.name,
        )


def _clip(text: str) -> str:
    if len(text) <= MAX_OUTPUT_BYTES:
        return text
    return text[:MAX_OUTPUT_BYTES] + "\n……（输出过长，已截断）"


def _is_truncated(*texts: str | None) -> bool:
    return any(t is not None and len(t) > MAX_OUTPUT_BYTES for t in texts)


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value)
