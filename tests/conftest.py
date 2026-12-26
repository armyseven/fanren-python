"""测试用公共夹具。"""

from __future__ import annotations

import http.client
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture()
def client():
    """启动一个跑在随机端口上的服务，返回 base_url。"""
    from pylearn.server import make_server

    httpd = make_server("127.0.0.1", 0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    port = httpd.server_address[1]
    deadline = time.time() + 5
    while time.time() < deadline:
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
            conn.request("GET", "/api/health")
            conn.getresponse().read()
            conn.close()
            break
        except OSError:
            time.sleep(0.02)

    yield f"http://127.0.0.1:{port}"
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture()
def data_dir(tmp_path, monkeypatch):
    """把用户数据目录指到临时目录，避免污染真实数据。"""
    from pylearn.platform import paths

    target = tmp_path / "pylearn-data"
    target.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(paths, "data_dir", lambda: target)
    monkeypatch.setattr(paths, "db_path", lambda: target / "progress.db")
    monkeypatch.setattr(paths, "settings_path", lambda: target / "settings.json")
    monkeypatch.setattr(paths, "reports_dir", lambda: target / "reports")
    # 服务启动时建表用的就是这里的 data_dir
    from pylearn.engine import progress
    progress.init()
    return target
