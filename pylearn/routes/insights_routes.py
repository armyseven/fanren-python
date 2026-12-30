"""提醒 + 薄弱点 + 复习计划 的路由。

URL
---
GET  /reminder               提醒列表
POST /reminder/add           新增提醒
POST /reminder/done          标记完成
POST /reminder/dismiss       稍后（今天不再弹）
POST /reminder/del           删除

GET  /insights               薄弱点分析 + 复习计划 + 学习节奏
POST /insights/review        记录一次复习结果
POST /insights/review-clear  把某题移出复习计划
"""
from __future__ import annotations

from datetime import date

from pylearn.engine import insights, reminder
from pylearn.routes import pages
from pylearn.templating import render

KINDS = reminder.KINDS
WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def _int(v, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _parse_date(s: str) -> date:
    try:
        return date.fromisoformat((s or "").strip())
    except ValueError:
        return date.today()


def _back(handler, path: str) -> None:
    handler.send_response(303)
    handler.send_header("Location", path)
    handler.send_header("Content-Length", "0")
    handler.end_headers()


# ══════════════════════ 提醒 ══════════════════════

def reminder_page(handler) -> None:
    items = reminder.all_reminders()
    today = date.today()
    ctx = {
        "active": "calendar",
        "reminders": items,
        "kinds": KINDS,
        "weekdays": WEEKDAYS,
        "today": today,
        "today_str": today.isoformat(),
        "pending": sum(1 for r in items if not r["done"]),
        "due_today": [r for r in items
                      if not r["done"] and r["next_run"] == today.isoformat()],
    }
    handler.send_html(render("reminder.html", **pages._base(handler, **ctx)))


def reminder_add(handler) -> None:
    form = handler.read_form()
    title = (form.get("title") or "").strip()
    kind = (form.get("kind") or "once").strip()
    detail = (form.get("detail") or "").strip()
    on = _parse_date(form.get("date") or "")
    wd_raw = (form.get("weekday") or "").strip()

    weekday = None
    if wd_raw != "":
        weekday = max(0, min(6, _int(wd_raw, 0)))

    if title:
        reminder.add(title, kind, detail, on=on, weekday=weekday)
    _back(handler, "/reminder")


def reminder_done(handler) -> None:
    form = handler.read_form()
    rid = _int(form.get("id"))
    if rid:
        reminder.complete(rid)
    _back(handler, "/reminder")


def reminder_dismiss(handler) -> None:
    form = handler.read_form()
    rid = _int(form.get("id"))
    if rid:
        reminder.dismiss(rid)
    _back(handler, "/reminder")


def reminder_dismiss_all(handler) -> None:
    """「今天不再提醒」：把当前所有到期提醒都标记为今天已弹。"""
    for r in reminder.due(limit=100):
        reminder.dismiss(r["id"])
    _back(handler, "/reminder")


def reminder_del(handler) -> None:
    form = handler.read_form()
    rid = _int(form.get("id"))
    if rid:
        reminder.delete(rid)
    _back(handler, "/reminder")


# ══════════════════════ 薄弱点 / 复习 ══════════════════════

def insights_page(handler) -> None:
    # 把错题本里还没进复习计划的补进来，再做分析
    insights.sync_from_wrong_book()

    w = insights.weaknesses()
    stats = insights.review_stats()
    due = insights.due_reviews(limit=30)
    pace = insights.pace_forecast()

    ctx = {
        "active": "insights",
        "w": w,
        "stats": stats,
        "due": due,
        "pace": pace,
        "findings_count": len(w["findings"]),
        "review_intervals": insights.REVIEW_INTERVALS,
    }
    handler.send_html(render("insights.html", **pages._base(handler, **ctx)))


def review_submit(handler) -> None:
    form = handler.read_form()
    key = (form.get("key") or "").strip()
    correct = (form.get("correct") or "").lower() in ("1", "true", "on", "yes")
    if key:
        insights.record_review(key, correct)
    _back(handler, "/insights")


def review_clear(handler) -> None:
    form = handler.read_form()
    key = (form.get("key") or "").strip()
    if key:
        insights.clear_review(key)
    _back(handler, "/insights")
