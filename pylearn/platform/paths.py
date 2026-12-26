"""用户数据目录（不写项目目录）。

桌面：`~/.local/share/pylearn/`（尊重 XDG_DATA_HOME）
Android：`$HOME/pylearn/`（Android 上 HOME 是 App 私有存储）
"""

from __future__ import annotations

import os
from pathlib import Path

from pylearn.config import detect_platform


def data_dir() -> Path:
    """返回可写的数据根目录，不存在则创建。"""
    if detect_platform() == "android":
        base = Path(os.environ.get("HOME", "/data/local/tmp")) / "pylearn"
    else:
        xdg = os.environ.get("XDG_DATA_HOME")
        root = Path(xdg) if xdg else Path.home() / ".local" / "share"
        base = root / "pylearn"
    base.mkdir(parents=True, exist_ok=True)
    return base


def db_path() -> Path:
    return data_dir() / "progress.db"


def settings_path() -> Path:
    return data_dir() / "settings.json"


def reports_dir() -> Path:
    path = data_dir() / "reports"
    path.mkdir(parents=True, exist_ok=True)
    return path
