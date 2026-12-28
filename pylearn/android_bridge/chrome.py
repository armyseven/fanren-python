"""WebChromeClient —— 处理 `<input type="file">` 的文件选择。

为什么必须用 static_proxy 而不是 dynamic_proxy
---------------------------------------------
`android.webkit.WebChromeClient` 是**抽象类**，Chaquopy 的 `dynamic_proxy`
只能子类化接口，用它继承抽象类会抛
`<class 'android.webkit.WebChromeClient'> is not a Java interface`。

static_proxy 的做法是：构建期由 Chaquopy 生成一个 Java 壳类，
运行时 Python 实例挂到那个壳上。代价是要在 `pyproject.toml` 的
`build_gradle_extra_content` 里声明
`staticProxy "pylearn.android_bridge.chrome"`，漏了就 `NoClassDefFoundError`。

三个必须注意的点（都会让功能「看起来能用但其实坏了」）
----------------------------------------------------
1. `filePathCallback` 必须**恰好调用一次**。
   不调 → WebView 一直等，输入框永久卡死（再点也不弹）；
   调两次 → `IllegalStateException: ValueCallback already invoked`。
2. 用户取消选择时也要调 `onReceiveValue(null)`，不能直接 return。
3. 回传值必须是真正的 `Uri[]`。`onReceiveValue` 的参数被泛型擦除成 `Object`，
   Chaquopy 不会自动把 Python list 转成数组 —— 得用 `java.lang.reflect.Array`
   反射创建。传 list 进去会 `ClassCastException`。
"""

from __future__ import annotations

from android.app import Activity
from android.net import Uri
from android.webkit import ValueCallback, WebView, WebChromeClient
from java import Override, jboolean, static_proxy
from java.lang.reflect import Array

# ⚠️ `@Override` 的参数类型**必须用 Java 类型**，不能写 Python 的 `object`/`str`。
#    写成 `[object, ...]` 会在构建期报
#    "cannot resolve 'object' (binding not found). Java types must be imported
#    unconditionally at the module top-level."
#
# ⚠️ 而且类型要**精确**。第一个参数是 `WebView`，写成 `Object` 能通过
#    Chaquopy 的检查，但生成的 Java 方法签名对不上父类 ——
#    报 "方法不会覆盖或实现超类型的方法"。


class FileChooserClient(static_proxy(WebChromeClient)):
    """文件选择回调。实例由 `native.py` 装到 WebView 上。"""

    def __init__(self):
        super().__init__()
        #: 挂起的回调。同一时间只能有一个 —— Android 只支持一个文件选择流程。
        self._pending = None

    @Override(jboolean, [WebView, ValueCallback, WebChromeClient.FileChooserParams])
    def onShowFileChooser(self, webview, callback, params):
        """用户点了 `<input type="file">`。

        ⚠️ 这里必须用 `toga_app().start_activity(intent, on_complete=...)`。
        参数名是 **`on_complete`**（Toga 源码 `def start_activity(self, activity,
        *options, on_complete=None)`），不是 `on_result` —— 写错会**静默忽略**，
        不报错，只是回调永远不触发。

        ⚠️ 反过来，**不要**手动 `startActivityForResult` + 往 `running_intents`
        里注册回调：Toga 的 `onActivityResult` 只处理它自己 `start_activity()`
        创建的那批 Intent，手动注册的回调它不会调用；而且手动注册会**污染**
        这个字典，反而让正常的 `start_activity` 回调也不触发。
        （实测：onActivityResult 打了日志、requestCode 对得上，注册的函数毫无反应。）
        """
        # 上一次还没回就来了新的：先把旧的结掉，否则旧的那次永久悬挂。
        # 实测场景：用户点了按钮又快速点第二次。
        if self._pending is not None:
            self._finish(None)

        self._pending = callback
        try:
            intent = params.createIntent()
        except Exception as exc:  # noqa: BLE001
            print(f"[android] 构造文件选择 Intent 失败：{exc}")
            self._finish(None)
            return False

        try:
            from pylearn.android_bridge.native import toga_app

            app = toga_app()
            # ⚠️ Toga 的 App 对象**没有** `_impl`。`toga.App` 是接口对象，
            # 真正的后端在 `app._impl`（实测报 "AttributeError: 'App' object
            # has no attribute '_impl'"）。用 `_unwrap` 一路剥到原生 Activity。
            activity = self._native_activity(app)
            if activity is None:
                raise RuntimeError("拿不到原生 Activity")

            # 用 Toga 的 `start_activity` 打开（参数名就是 `on_complete`）。
            # 不走手动 startActivityForResult + 注册 running_intents ——
            # 那条路会被 Toga 丢弃，见方法 docstring。
            toga_app().start_activity(intent, on_complete=self._on_result)
            print("[android] 文件选择器已打开（Toga start_activity）")
            return True
        except Exception as exc:  # noqa: BLE001
            print(f"[android] 打开文件选择器失败：{exc}")
            self._finish(None)
            return False

    def _on_result(self, result_code, data, *_extra):
        """Toga 的 onActivityResult 回调。

        Toga 传 `(resultCode, resultData)` 两个参数；但某些版本会多带一个
        `requestCode`，所以用 `*_extra` 吞掉，避免 `TypeError` 被静默吞掉
        （表现是「选了文件但什么都没发生」，极难排查）。
        """
        if result_code != Activity.RESULT_OK or data is None:
            self._finish(None)
            return

        uris = []
        try:
            clip = data.getClipData()
            if clip is not None:
                # 多选：Android 会把多个 Uri 放进 ClipData
                for i in range(clip.getItemCount()):
                    uris.append(clip.getItemAt(i).getUri())
            else:
                single = data.getData()
                if single is not None:
                    uris.append(single)
        except Exception as exc:  # noqa: BLE001
            print(f"[android] 解析选择结果失败：{exc}")

        if not uris:
            self._finish(None)
            return

        # Uri[] 必须是真的 Java 数组（见模块 docstring 第 3 点）
        arr = Array.newInstance(Uri, len(uris))
        for i, u in enumerate(uris):
            Array.set(arr, i, u)
        self._finish(arr)

    # ---------------- 取原生对象 ----------------

    def _native_activity(self, app):
        """从 toga.App 一路剥到 android.app.Activity。"""
        obj = app
        for attr in ("_impl", "native", "app", "interface"):
            nxt = getattr(obj, attr, None)
            if nxt is None:
                continue
            if hasattr(nxt, "startActivityForResult"):
                return nxt
            deeper = getattr(nxt, "native", None)
            if deeper is not None and hasattr(deeper, "startActivityForResult"):
                return deeper
        return None

    def _finish(self, value):
        """回传结果。保证只调一次，且一定调。

        ⚠️ 这个回调**必须在主线程调用**。`_on_result` 是从 Toga 的
        `onActivityResult` 过来的，那条路径在某些情况下不在 UI 线程，
        `ValueCallback.onReceiveValue()` 在非 UI 线程调用会被 WebView 静默丢弃
        （不抛异常、不打日志，JS 那边就是永远收不到 change 事件）。
        """
        cb, self._pending = self._pending, None
        if cb is None:
            return

        def _deliver():
            try:
                cb.onReceiveValue(value)
            except Exception as exc:  # noqa: BLE001
                print(f"[android] 回传文件选择结果失败：{exc}")

        try:
            from android.os import Looper

            if Looper.myLooper() is Looper.getMainLooper():
                _deliver()
            else:
                from pylearn.android_bridge.native import toga_app

                app = toga_app()
                activity = self._native_activity(app)
                if activity is not None:
                    from java import dynamic_proxy
                    from java.lang import Runnable

                    class _Deliver(dynamic_proxy(Runnable)):
                        def run(self):
                            _deliver()

                    activity.runOnUiThread(_Deliver())
                else:
                    _deliver()
        except Exception as exc:  # noqa: BLE001
            print(f"[android] 切线程失败，直接回传：{exc}")
            _deliver()
