"""Android WebView 的原生能力桥接（Chaquopy static proxy）。

为什么需要这个文件
-----------------
Toga 的 Android WebView 只设了 `WebViewClient`，**没有设 `WebChromeClient`、
没有设 `DownloadListener`、也不处理返回键**。结果三个功能在手机上完全失效：

1. `<input type="file">` 点了没反应 —— 文件选择器由 `WebChromeClient.onShowFileChooser`
   拉起，没有 client 就没有回调。
2. 点「导出 PDF」没反应 —— 下载要 `WebView.setDownloadListener`，否则 WebView
   不知道该把响应交给系统下载管理器。
3. 按返回键直接退出 App —— 没有 `canGoBack()` 判断。

三类回调都通过 Chaquopy 的 `dynamic_proxy` 在 Python 里子类化 Android 类实现
（见 `native.py`）。不用 `static_proxy`：后者要求改 Java 源码或在 pyproject 里
声明，而 `dynamic_proxy` 只需运行时继承，对构建零侵入。

对外只暴露一个函数：`install(webview)`，由 `pylearn/platform/shell.py` 在
WebView 创建后调用。

设计取舍
-------
- **不重写 MainActivity**：Briefcase 的 `create` 每次都会覆盖
  `src/main/java/org/beeware/android/MainActivity.java`，改那里等于下次构建失效。
  返回键改由 Python 侧挂 `on_key_down` 处理，原生层只提供 WebView 能力。
- **下载落 App 私有目录**：Android 10+ 的 scoped storage 下写公共 Downloads 需要
  MediaStore，代码量大且要处理权限。落 `getExternalFilesDir(DIRECTORY_DOWNLOADS)`
  既不用权限、用户也能通过「文件」App 找到，导出后同时在页面提示完整路径。
- **文件选择用 `startActivityForResult` + 保存 `ValueCallback`**：这是 Android
  官方给 WebView 文件上传的标准做法，回调必须在 `onActivityResult` 里
  `onReceiveValue`，否则 WebView 会一直等，输入框永久卡死。
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

#: 是否已经装过（同一个 WebView 只装一次）
_installed = False


def install(webview) -> bool:
    """给 WebView 装上文件选择、下载、返回键三件原生能力。

    返回是否成功。失败不抛异常 —— 顶多退回「功能不可用」，不该让整个 App 起不来。
    桌面端也会调用（`platform/shell.py` 统一收口），此时 import 不到 android 模块，
    直接返回 False。
    """
    global _installed
    if _installed:
        return True
    try:
        from pylearn.android_bridge import native

        if native.install(webview):
            _installed = True
            return True
    except ImportError:
        return False          # 桌面端：没有 android.* 模块，正常
    except Exception as exc:  # noqa: BLE001
        print(f"[android] 原生桥接安装失败（非致命）：{exc}")
    return False


def downloads_dir() -> Path:
    """下载目录。Android 上是 App 私有外部存储，桌面端是系统下载目录。"""
    try:
        from pylearn.android_bridge import native

        return Path(native.downloads_dir())
    except Exception:  # noqa: BLE001
        return Path.home() / "Downloads"


# --------------------------------------------------------------------------
# 返回键：第一次内划（返回上一页），第二次退出
# --------------------------------------------------------------------------
#: 距上次「返回栈已空」的时间间隔（秒）。超过这个间隔再按返回键，
#: 视为用户已经离开，不提示「再按一次退出」，避免提示与实际行为脱节。
BACK_EXIT_WINDOW = 2.0

#: 页面上「还能往上返回」的判断：WebView.canGoBack() 为真即可。
#: 但 WebView 的历史记录和用户的「上一页」直觉并不总是一致（同一个 Tab 内
#: 点链接会累加历史），所以额外维护一个「Tab 级」的栈，见 shell.py。


class BackHandler:
    """双击返回退出。第一次按返回上一页，到栈底后再按一次才退出。

    为什么不在原生层重写 onBackPressed：Briefcase create 会覆盖 MainActivity，
    改原生代码活不过下一次构建。挂在 Python 侧的 on_key_down 上更耐久。
    """

    def __init__(self) -> None:
        self._last_empty_at: float = 0.0
        self._armed: bool = False

    def should_exit(self, can_go_back: bool, now: float | None = None) -> bool:
        """返回 True 表示「应该退出 App」。

        - `can_go_back=True`：还有上一页，返回 False（让 WebView 自己后退）
        - `can_go_back=False` 且距上次提示未超过窗口：True（第二次按，退出）
        - `can_go_back=False` 且是第一次：False，同时记下时间等第二次
        """
        import time

        if can_go_back:
            self._armed = False
            return False

        t = now if now is not None else time.monotonic()
        if self._armed and (t - self._last_empty_at) <= BACK_EXIT_WINDOW:
            return True

        self._armed = True
        self._last_empty_at = t
        return False

    def reset(self) -> None:
        self._armed = False
        self._last_empty_at = 0.0
