"""页面路由（SSR）。首屏必须服务端渲染，不能靠 JS 拉数据。"""

from __future__ import annotations

from pylearn import config
from pylearn.curriculum import loader
from pylearn.engine import progress
from pylearn.templating import render

#: 静态资源破缓存用的时间戳（服务启动时刻）
STATIC_CACHE_BUST = __import__("time").time().__int__()


def _base(**extra) -> dict:
    stages = loader.load_all()
    ctx = {
        "stages": stages,
        "records": progress.all_progress(),
        "platform": config.detect_platform(),
        "build_id": config.build_id(),
        "python_version": config.python_version(),
        "interpreter": config.interpreter_path(),
        "app_name": config.APP_NAME,
        "static_v": STATIC_CACHE_BUST,
        "active": "",
    }
    ctx.update(extra)
    return ctx


def index(handler) -> None:
    stages = loader.load_all()
    records = progress.all_progress()
    done = sum(1 for s in stages for l in s.lessons
               if records.get(l.id, {}).get("status") == "done")
    total = sum(s.lesson_count for s in stages)
    last = None
    for stage in reversed(stages):
        for lesson in reversed(stage.lessons):
            if records.get(lesson.id, {}).get("status") in {"doing", "done"}:
                last = lesson
                break
        if last:
            break
    handler.send_html(render("index.html", **_base(
        active="courses", done=done, total=total, last_lesson=last)))


def lesson(handler, lesson_id: str) -> None:
    stages = loader.load_all()
    target = loader.find_lesson(lesson_id, stages)
    if target is None:
        handler.send_json({"ok": False, "error": "课时不存在"}, 404)
        return
    prev_lesson, next_lesson = loader.neighbors(lesson_id, stages)
    handler.send_html(render("lesson.html", **_base(
        active="courses", lesson=target, prev_lesson=prev_lesson,
        next_lesson=next_lesson)))


def practice(handler) -> None:
    handler.send_html(render("practice.html", **_base(
        active="practice", wrong=progress.list_wrong())))


def console(handler) -> None:
    handler.send_html(render("console.html", **_base(active="console")))


def me(handler) -> None:
    stages = loader.load_all()
    records = progress.all_progress()
    done = sum(1 for s in stages for l in s.lessons
               if records.get(l.id, {}).get("status") == "done")
    total = sum(s.lesson_count for s in stages)
    handler.send_html(render("me.html", **_base(
        active="me", done=done, total=total, settings=progress.load_settings())))


def report(handler) -> None:
    from pylearn.engine import report as report_mod

    handler.send_html(render("report.html", **_base(
        active="me", data=report_mod.build())))


def report_export(handler, fmt: str) -> None:
    from pylearn.engine import report as report_mod

    data = report_mod.build()
    if fmt == "html":
        handler._send(200, report_mod.to_html(data).encode("utf-8"),
                      "text/html; charset=utf-8",
                      {"Content-Disposition": 'attachment; filename="pylearn-report.html"'})
    else:
        handler._send(200, report_mod.to_markdown(data).encode("utf-8"),
                      "text/markdown; charset=utf-8",
                      {"Content-Disposition": 'attachment; filename="pylearn-report.md"'})


def static_file(handler, rel: str) -> None:
    import mimetypes

    base = config.static_dir().resolve()
    target = (base / rel).resolve()
    if not str(target).startswith(str(base)) or not target.is_file():
        handler.send_json({"ok": False, "error": "文件不存在"}, 404)
        return
    ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
    if ctype.startswith("text/") or ctype in {"application/javascript", "image/svg+xml"}:
        ctype += "; charset=utf-8"
    handler._send(200, target.read_bytes(), ctype, {"Cache-Control": "no-cache"})


def favicon(handler) -> None:
    handler._send(204, b"", "image/x-icon")
