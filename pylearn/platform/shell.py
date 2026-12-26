"""Android 上负责把 Toga WebView 拉起来；桌面端是空操作。

Toga 只在 Android 上作为「壳」存在 —— 真正的界面是 HTTP 服务渲染的 HTML。
之所以要 WebView 而不是直接显示原生控件，是因为课程内容是 HTML/CSS/JS，
重写一套原生界面等于把设计系统做两遍。

⚠️ Android 上有两条硬规矩（都踩过）：
1. **只能有一个窗口**：`toga.Window()` 会抛
   "Secondary windows cannot be created on Android"。必须用 `app.main_window`。
2. **startup 必须返回内容容器**：返回 None 会抛
   "Your app's startup method has not provided any content for your app's main
   window"。Toga 0.6 的契约是 startup 返回主窗口的内容，而不是手动设置 content。
"""

from __future__ import annotations

import threading

from pylearn import config


def serve_webview(url: str, title: str = config.APP_NAME) -> None:
    """在 Android 上打开全屏 WebView；桌面端直接返回。"""
    if config.detect_platform() != "android":
        return

    import toga  # type: ignore[import-not-found]  # 只在 Android bundle 里存在

    def _startup(app):
        # Android 上不能新建 Window，只能用模板创建的 main_window。
        # startup 必须把内容容器 return 出去，否则 Toga 抛 ValueError。
        app.main_window.title = title
        return toga.WebView(url=url)

    toga.App("com.pylearn.pylearn", title, startup=_startup).main_loop()


def start_background(fn, name: str = "pylearn-http") -> threading.Thread:
    """把阻塞函数放到后台线程（Android 上主线程必须留给 UI）。"""
    thread = threading.Thread(target=fn, name=name, daemon=True)
    thread.start()
    return thread
