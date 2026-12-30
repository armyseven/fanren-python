"""签到页（SSR）与签到 JSON 接口。

和 notes_api 一样单独成模块：签到既有页面也有接口，混进 pages.py / api.py
会让那两个文件各自多出一半不相关的代码。

页面路径 `/checkin`，接口前缀 `/api/checkin/*`，返回 `{ok, ...}`。
"""

from __future__ import annotations

from datetime import datetime

from pylearn.engine import checkin
from pylearn.templating import render

#: 学习情况的可选值。存在库里的是原样字符串，这里只负责给出选项。
MASTERY_CHOICES = ["没懂", "有点懵", "一般", "基本掌握", "很熟练"]


def _subject_choices() -> list[dict]:
    from pylearn.bank import subjects

    return [{"key": s["key"], "name": s["name"], "icon": s["icon"]}
            for s in subjects.subjects()]


def _ctx(handler) -> dict:
    """页面公共上下文。抽出来是因为「渲染页面」和「接口出错后重渲染」都要用。"""
    from pylearn import config
    from pylearn.engine import progress

    year_raw = (handler.query.get("year") or [""])[0]
    try:
        year = int(year_raw) if year_raw else datetime.now().year
    except ValueError:
        year = datetime.now().year

    open_sess = checkin.open_session()
    today = checkin.today_sessions()
    return {
        "checkin_groups": _group_by_month(checkin.recent_days(24)),
        "active": "checkin",
        "checkin_open": open_sess,
        "checkin_today": today,
        "checkin_today_minutes": checkin.day_minutes(),
        "checkin_today_text": checkin.human_minutes(checkin.day_minutes()),
        "checkin_cal": checkin.calendar(year),
        "checkin_years": checkin.years(),
        # 折叠式年份选择器要用：当年永远常显，其余收进「往年」
        "current_year": datetime.now().year,
        "checkin_year": year,
        "checkin_stats": checkin.summary(),
        "checkin_trend": checkin.monthly_trend(),
        "checkin_breakdown": checkin.subject_breakdown(year),
        "checkin_recent": checkin.recent_days(12),
        "checkin_mastery": MASTERY_CHOICES,
        "checkin_subjects": _subject_choices(),
        "checkin_now": checkin.now_local(),
        "checkin_started_at": open_sess["start_at"] if open_sess else "",
        "settings": progress.load_settings(),
        "build_id": config.build_id(),
    }


def _group_by_month(days: list[dict]) -> list[dict]:
    """把「按天」的记录折成「按月」分组 —— 时间线要的是月份标题 + 下面的条目。

    和 GitHub 的 Contribution activity 一样：月份标题后面跟一条分隔线，
    下面每条记录左侧一条竖线串起来。
    """
    groups: dict[str, list[dict]] = {}
    for d in days:
        groups.setdefault(d["day"][:7], []).append(d)
    out = []
    for key in sorted(groups, reverse=True):
        y, m = key.split("-")
        out.append({
            "label": f"{y} 年 {int(m)} 月",
            "days": groups[key],
            "minutes": sum(d["minutes"] for d in groups[key]),
            "text": checkin.human_minutes(sum(d["minutes"] for d in groups[key])),
        })
    return out


def page(handler) -> None:
    from pylearn.routes import pages

    ctx = _ctx(handler)
    ctx["title_suffix"] = "打卡"
    handler.send_html(render("checkin.html", **pages._base(handler, **ctx)))


# --------------------------------------------------------------------------
# 接口
# --------------------------------------------------------------------------
def state(handler) -> None:
    """当前签到状态。页面上那个走秒计时器靠它兜底（刷新后不丢）。"""
    sess = checkin.open_session()
    handler.send_json({
        "ok": True,
        "open": bool(sess),
        "session": sess,
        "today_minutes": checkin.day_minutes(),
        "server_now": checkin.now_local().isoformat(timespec="seconds"),
    })


def _subject_name(key: str) -> str:
    from pylearn.bank import subjects

    try:
        return subjects.get_subject(key).name
    except Exception:  # noqa: BLE001
        return ""


def start(handler) -> None:
    body = handler.read_json()
    skey = str(body.get("subject", ""))
    try:
        info = checkin.start(
            subject=skey,
            subject_name=str(body.get("subject_name", "")) or _subject_name(skey),
            content=str(body.get("content", "")),
            mastery=str(body.get("mastery", "")),
        )
    except checkin.AlreadyCheckedIn as exc:
        handler.send_json({"ok": False, "error": f"已经签到过了（{exc.start_at}）",
                           "start_at": exc.start_at}, 409)
        return
    handler.send_json({"ok": True, "data": info,
                       "start_at": info["start_at"],
                       "message": "签到成功"})


def end(handler) -> None:
    body = handler.read_json()
    try:
        info = checkin.end(
            subject=str(body.get("subject") or "") or None,
            subject_name=str(body.get("subject_name") or "") or None,
            content=str(body.get("content") or "") or None,
            mastery=str(body.get("mastery") or "") or None,
            note=str(body.get("note") or "") or None,
        )
    except Exception as exc:  # noqa: BLE001
        handler.send_json({"ok": False, "error": f"签退失败：{exc}"}, 500)
        return
    if info is None:
        handler.send_json({"ok": False, "error": "当前没有进行中的签到"}, 409)
        return
    handler.send_json({"ok": True, "data": info,
                       "minutes": info["minutes"],
                       "minutes_text": checkin.human_minutes(info["minutes"]),
                       "message": f"签退成功，本次 {checkin.human_minutes(info['minutes'])}"})
