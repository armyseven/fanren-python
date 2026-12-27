"""笔记相关 HTTP 处理。

放在 routes 下单独一个模块，不和 api.py / pages.py 混：
- api.py 是「课程/题库」的 JSON 接口，notes 是另一套资源；
- pages.py 是 SSR 页面，笔记的读写必须走 JSON（要传 base64 附件）。

统一前缀 `/api/notes/*`，返回 `{ok, ...}`。
"""

from __future__ import annotations

import base64
import binascii

from pylearn.engine import notes


def list_notes(handler) -> None:
    tag = (handler.query.get("tag") or [""])[0]
    q = (handler.query.get("q") or [""])[0]
    items = notes.list_all(tag=tag, q=q)
    handler.send_json({"ok": True, "data": items, "tags": notes.all_tags()})


def create_note(handler) -> None:
    body = handler.read_json()
    nid = notes.create(
        title=str(body.get("title", "")),
        body=str(body.get("body", "")),
        tags=str(body.get("tags", "")),
    )
    handler.send_json({"ok": True, "data": notes.get(nid), "id": nid})


def get_note(handler) -> None:
    nid = (handler.query.get("id") or [""])[0]
    n = notes.get(nid) if nid else None
    if not n:
        handler.send_json({"ok": False, "error": "笔记不存在"}, 404)
        return
    n["attachments"] = notes.list_attachments(nid)
    handler.send_json({"ok": True, "data": n})


def update_note(handler) -> None:
    body = handler.read_json()
    nid = str(body.get("id", ""))
    if not nid:
        handler.send_json({"ok": False, "error": "缺少 id"}, 400)
        return
    ok = notes.update(
        nid,
        title=body.get("title"),
        body=body.get("body"),
        tags=body.get("tags"),
    )
    if not ok:
        handler.send_json({"ok": False, "error": "笔记不存在"}, 404)
        return
    n = notes.get(nid) or {}
    n["attachments"] = notes.list_attachments(nid)
    handler.send_json({"ok": True, "data": n})


def delete_note(handler) -> None:
    body = handler.read_json()
    nid = str(body.get("id", ""))
    if not nid or not notes.delete(nid):
        handler.send_json({"ok": False, "error": "笔记不存在"}, 404)
        return
    handler.send_json({"ok": True})


def upload_attachment(handler) -> None:
    """上传附件。body: {id, name, data_base64}

    用 base64 而不是 multipart：我们自己的 HTTP 服务器只实现了 JSON 解析，
    为了一个上传接口去写 multipart 解析器不值得，而且 base64 在手机上
    由 JS 的 FileReader 一行就能产出。
    """
    body = handler.read_json()
    nid = str(body.get("id", ""))
    name = str(body.get("name", ""))
    b64 = str(body.get("data_base64", ""))
    if not nid or not name or not b64:
        handler.send_json({"ok": False, "error": "参数不全"}, 400)
        return
    if not notes.get(nid):
        handler.send_json({"ok": False, "error": "笔记不存在"}, 404)
        return
    # 容忍 data URI 前缀
    if "," in b64 and b64.strip().startswith("data:"):
        b64 = b64.split(",", 1)[1]
    try:
        raw = base64.b64decode(b64, validate=False)
    except (binascii.Error, ValueError):
        handler.send_json({"ok": False, "error": "base64 解析失败"}, 400)
        return
    if len(raw) > 8 * 1024 * 1024:
        handler.send_json({"ok": False, "error": "附件超过 8MB"}, 400)
        return
    try:
        rel = notes.save_attachment(nid, name, raw)
    except ValueError as exc:
        handler.send_json({"ok": False, "error": str(exc)}, 400)
        return
    handler.send_json({"ok": True, "path": rel, "size": len(raw),
                       "attachments": notes.list_attachments(nid)})


def save_export(handler) -> None:
    """把导出的文件直接写进设备存储（body: {filename, data_base64}）。

    为什么需要这个接口，而不是让 WebView 走下载流程：

    Android WebView 收到 `Content-Disposition: attachment` 或 `data:` URL 时，
    都会**先把内容读进渲染进程内存，再给原生层一个 `blob:` URL**。
    那个 blob URL 只是内存句柄，原生层用 urllib 抓不到 ——
    实测日志：`下载 blob:http://127.0.0.1:8770/<uuid> → <uuid>.pdf`，
    文件是 0 字节。用户看到的就是「下载了但打不开」或者「点了没反应」。

    绕开的办法：前端 `fetch` 拿到内容 → base64 → POST 到这个接口，
    由 Python 直接写文件。完全不经 WebView 的下载管线。
    """
    body = handler.read_json()
    name = str(body.get("filename", "")).strip()
    b64 = str(body.get("data_base64", ""))
    if not name or not b64:
        handler.send_json({"ok": False, "error": "缺少 filename 或 data_base64"}, 400)
        return

    # 去掉可能的 data:...;base64, 前缀
    if "," in b64 and b64.lstrip().startswith("data:"):
        b64 = b64.split(",", 1)[1]

    # 文件名只保留基名，去掉路径分隔符（防目录穿越）
    import os

    safe = os.path.basename(name).replace("\\", "_").replace("/", "_")
    if not safe or safe in (".", ".."):
        handler.send_json({"ok": False, "error": "文件名无效"}, 400)
        return

    try:
        raw = base64.b64decode(b64, validate=False)
    except (binascii.Error, ValueError) as exc:
        handler.send_json({"ok": False, "error": f"base64 解析失败：{exc}"}, 400)
        return

    # 落盘位置由平台决定：Android 上是 App 私有外部目录（不需要权限），
    # 桌面端是系统下载目录。统一走 android_bridge.downloads_dir()。
    try:
        from pylearn.android_bridge import downloads_dir

        target_dir = downloads_dir()
        target_dir.mkdir(parents=True, exist_ok=True)

        # 同名加序号，不覆盖用户已导出的文件
        target = target_dir / safe
        stem, suffix = target.stem, target.suffix
        n = 1
        while target.exists():
            target = target_dir / f"{stem}-{n}{suffix}"
            n += 1

        target.write_bytes(raw)
    except Exception as exc:  # noqa: BLE001
        handler.send_json({"ok": False, "error": f"写入失败：{exc}"}, 500)
        return

    handler.send_json({
        "ok": True,
        "path": str(target),
        "name": target.name,
        "size": len(raw),
        "dir": str(target.parent),
    })


def export_note(handler) -> None:
    """导出。GET /api/notes/export?id=x&format=md|html|pdf|zip"""
    nid = (handler.query.get("id") or [""])[0]
    fmt = (handler.query.get("format") or ["md"])[0]
    if not nid or not notes.get(nid):
        handler.send_json({"ok": False, "error": "笔记不存在"}, 404)
        return

    n = notes.get(nid) or {}
    safe = _safe_filename(n.get("title") or nid)
    try:
        if fmt == "md":
            data = notes.export_markdown(nid).encode("utf-8")
            ctype, ext = "text/markdown; charset=utf-8", "md"
        elif fmt == "html":
            data = notes.export_html(nid).encode("utf-8")
            ctype, ext = "text/html; charset=utf-8", "html"
        elif fmt == "pdf":
            data = notes.export_pdf(nid)
            ctype, ext = "application/pdf", "pdf"
        elif fmt == "zip":
            data = notes.export_zip(nid)
            ctype, ext = "application/zip", "zip"
        else:
            handler.send_json({"ok": False, "error": f"不支持的格式：{fmt}"}, 400)
            return
    except Exception as exc:  # noqa: BLE001
        handler.send_json({"ok": False, "error": f"导出失败：{exc}"}, 500)
        return

    # Content-Disposition 只能放 ASCII。中文文件名直接塞进去会让
    # BaseHTTPRequestHandler 用 latin-1 编码时抛 UnicodeEncodeError（实测踩到）。
    # 标准做法：filename= 放 ASCII 兜底名，filename*= 用 RFC 5987 编码放真名。
    from urllib.parse import quote

    disp = (f"attachment; filename=\"note.{ext}\"; "
            f"filename*=UTF-8''{quote(safe + '.' + ext)}")
    handler._send(200, data, ctype, {"Content-Disposition": disp})


def import_note(handler) -> None:
    """导入。body: {format: md|zip, content_base64, filename?}"""
    body = handler.read_json()
    fmt = str(body.get("format", "md"))
    b64 = str(body.get("content_base64", ""))
    filename = str(body.get("filename", "导入的笔记"))
    if not b64:
        handler.send_json({"ok": False, "error": "内容为空"}, 400)
        return
    if "," in b64 and b64.strip().startswith("data:"):
        b64 = b64.split(",", 1)[1]
    try:
        raw = base64.b64decode(b64)
    except (binascii.Error, ValueError):
        handler.send_json({"ok": False, "error": "base64 解析失败"}, 400)
        return

    try:
        if fmt == "zip":
            nid = notes.import_zip(raw)
        else:
            text = raw.decode("utf-8", errors="replace")
            stem = filename.rsplit(".", 1)[0] if "." in filename else filename
            nid = notes.import_markdown(text, fallback_title=stem)
    except Exception as exc:  # noqa: BLE001
        handler.send_json({"ok": False, "error": f"导入失败：{exc}"}, 400)
        return
    handler.send_json({"ok": True, "id": nid, "data": notes.get(nid)})


def attachment_file(handler, path: str) -> None:
    """直接返回附件二进制（给 <img src> 用）。

    URL 是 `/notes-assets/<rel>`，但磁盘上的相对路径不带这个前缀
    （`notes/assets/<id>/<name>`）。这里把 URL 前缀换成磁盘前缀。
    """
    import mimetypes

    rel = path if path.startswith("notes/") else f"notes/assets/{path}"
    f = notes.resolve_attachment(rel)
    if not f:
        handler.send_json({"ok": False, "error": "文件不存在"}, 404)
        return
    ctype = mimetypes.guess_type(str(f))[0] or "application/octet-stream"
    handler._send(200, f.read_bytes(), ctype, {"Cache-Control": "no-cache"})


def _safe_filename(name: str) -> str:
    """去掉路径分隔符和引号，避免 Content-Disposition 注入。"""
    out = "".join(c for c in name if c.isalnum() or c in " -_（）()【】")
    return out.strip() or "note"
