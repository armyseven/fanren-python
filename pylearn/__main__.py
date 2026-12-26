"""唯一入口。

桌面：起 HTTP 服务，浏览器访问 http://127.0.0.1:8770
Android：HTTP 服务跑在后台线程，前台用 Toga WebView 加载同一地址
（Toga WebView 只接受 http:// / https://，不接受 file://）。
"""

if __name__ == "__main__":
    from pylearn.server import serve

    serve(host="127.0.0.1", port=8770)
