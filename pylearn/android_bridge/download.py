"""DownloadListener —— 处理 WebView 里的下载（笔记导出 PDF / Markdown / ZIP）。

为什么必须用 static_proxy
-------------------------
`android.webkit.DownloadListener` 是**接口**（interface），按理说
`dynamic_proxy` 就能用。但它有泛型擦除后的方法签名，Chaquopy 在
`dynamic_proxy` 下偶尔会对不上（实测 `onDownloadStart` 有 6 个参数，
其中 5 个 String）。为保证稳定，和 chrome.py 一样走 static_proxy。

`pyproject.toml` 里必须有：
    android.defaultConfig.python {
        staticProxy "pylearn.android_bridge.download"
    }

下载落到哪里
------------
`<外部私有目录>/Downloads/`，也就是
`/sdcard/Android/data/com.pylearn.pylearn/files/Downloads/`。

为什么不用 Android 的 `DownloadManager`
--------------------------------------
1. 要 `POST_NOTIFICATIONS` 权限（Android 13+），还得处理授权流程
2. 它把 URL 交给**系统进程**去下载。我们的 URL 是 `http://127.0.0.1:8770/...`，
   在系统进程里 127.0.0.1 指向的是手机自己 —— 碰巧能通，但极其脆弱
   （换个端口、换个 host 就废了）

这里改成在后台线程用 urllib 直接抓：我们自己的 HTTP 服务，同进程同端口，
必然通。落点用 `getExternalFilesDir` —— **不需要任何存储权限**，
卸载时随之删除，用户也能在「文件」App 里找到。
"""

from __future__ import annotations

from android.webkit import DownloadListener
from java import Override, jlong, jvoid, static_proxy
from java.lang import String

# ⚠️ 第 5 个参数必须用 `jlong`（原始类型 long），**不能用 `java.lang.Long`**。
#    后者会生成装箱类型 `java.lang.Long`，而接口声明的是原始 `long` ——
#    Java 认为签名不同，报 "方法不会覆盖或实现超类型的方法"。
#    Chaquopy 的原始类型映射：jboolean/jbyte/jshort/jint/jlong/jfloat/jdouble/jchar

# ⚠️ `DownloadListener.onDownloadStart` 的**真实签名**（Android SDK）：
#     void onDownloadStart(String url, String userAgent,
#                          String contentDisposition, String mimetype,
#                          long contentLength)
#    只有 5 个参数，**没有 WebView**。第 5 个是 `long` 不是 `String`。
#    写成 6 个参数（凭记忆加个 webview）会报
#    "方法不会覆盖或实现超类型的方法" —— 参数个数或类型对不上就是这个错。

# ⚠️ @Override 的签名里**只能用 Java 类型**，不能用 Python 的 `str` / `object`。
#    Chaquopy 在**构建期**静态分析这些名字，去模块顶层的 import 绑定里查：
#      from java.lang import String  → 绑定 "java.lang.String"  ✓ 能解析
#      str / object                  → Python 内置，不在绑定里     ✗ "binding not found"
#    所有 Java 类型都必须写在模块顶层 —— 函数内部 import 它看不见。


# DownloadListener 是**接口**，不是类。static_proxy 的第一个位置参数会被
# 生成成 `extends`，接口必须作为第二个及之后的参数（生成 `implements`）。
# 写成 static_proxy(DownloadListener) 会报
#   "错误: 此处不需要接口 / public class ... extends android.webkit.DownloadListener"
class SavingDownloadListener(static_proxy(None, DownloadListener)):
    """收到下载请求 → 后台抓取 → 写文件 → Toast 告知路径。"""

    @Override(jvoid, [String, String, String, String, jlong])
    def onDownloadStart(self, url, user_agent, content_disposition,
                        mimetype, content_length):
        """WebView 把响应交给下载管理器时的回调。

        ⚠️ 关键：**WebView 会先把响应读进内存，再给一个 `blob:` URL**。
        实测日志：`下载 blob:http://127.0.0.1:8770/c1e12a1f-... → c1e12a1f....pdf`
        那个 UUID 只是渲染进程内存里的句柄，原生层用 urllib 抓不到 ——
        结果写出一个 0 字节的文件（用户看到「下载了但打不开」）。

        处理办法：对 `blob:` URL，用 `webview.loadUrl("javascript:...")` 让
        **渲染进程自己**把 blob 转成 base64，再通过 JS 桥回传。
        这条路绕开了原生层读不到内存的限制。

        对 `http(s):` URL（服务端直接给文件、没被 WebView 中转的情况），
        仍然走 urllib 直接抓。
        """
        from pylearn.android_bridge.native import _filename_from, _save_download

        name = _filename_from(url, content_disposition, mimetype)
        print(f"[android] 下载 {url} → {name}")

        if url.startswith("blob:"):
            _save_blob_via_js(webview, url, name)
        else:
            _save_download(url, name)
