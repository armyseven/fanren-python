"""执行结果与后端协议。

关键设计：平台判定**可注入**。Android 后端只能在真机上验证，如果平台判断写死
在全局变量里，桌面 pytest 完全覆盖不到 Android 分支，等于闭眼写。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from pylearn.config import detect_platform


@dataclass
class RunResult:
    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0
    duration_ms: int = 0
    timed_out: bool = False
    truncated: bool = False
    blocked: str = ""              # 沙箱拦截原因（空 = 未拦截）
    backend: str = "desktop"
    extra: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.blocked and not self.timed_out and self.exit_code == 0


@runtime_checkable
class RunnerBackend(Protocol):
    name: str

    def run(self, code: str, stdin_text: str = "", timeout_s: float = 10.0) -> RunResult:
        ...


def for_platform(name: str | None = None) -> RunnerBackend:
    """按平台名返回后端，`name` 显式传入时不读全局状态。"""
    from pylearn.runner.android import AndroidBackend
    from pylearn.runner.desktop import DesktopBackend

    resolved = name or detect_platform()
    return AndroidBackend() if resolved == "android" else DesktopBackend()
