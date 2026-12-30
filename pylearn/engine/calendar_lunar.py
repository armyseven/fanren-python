"""万年历 + 中外节日/纪念日。

设计要点
--------
1. 农历用 lunar-python（纯 Python，无网络，APK 内可跑）。
   它给出：农历月日、干支、生肖、节气、内置的中式节日。
2. lunar-python **不含**：西方节日（感恩节、母亲节、父亲节等浮动节日）、
   中国纪念日（抗战胜利日、植树节等）、以及「第 N 个星期 X」这类规则。
   这些在 FESTIVALS 里自己补。
3. 用户自定义纪念日存 SQLite（calendar_note），按 date 或「每年重复」存。

⚠️ 为什么不用 lunardate / zhdate：
   它们只给农历月日，不给节气、干支、生肖，也不带节日表。
"""
from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

# ⚠️ 用**内置副本**（pylearn/_vendor/lunar_python），不装 PyPI 包。
#    原因：lunar-python 只发布 sdist（无 wheel），Chaquopy 不会为 Android
#    编译源码包 —— 写进 pyproject 依赖会让 APK 构建直接失败
#    （"Could not find a version that satisfies the requirement"）。
#    MIT 许可，源码内嵌在 pylearn/_vendor/ 下（440KB / 34 个 .py，无 C 扩展）。
#    保留 fallback 是为了本地开发时装了 PyPI 包也能跑。
try:
    from pylearn._vendor.lunar_python import Lunar, Solar
except ImportError:                                    # pragma: no cover
    from lunar_python import Lunar, Solar

# ── 固定日期节日（公历，月月日日 → 名称）────────────────────────────
FIXED_SOLAR: dict[tuple[int, int], str] = {
    (1, 1): "元旦",
    (2, 14): "情人节",
    (3, 8): "国际妇女节",
    (3, 12): "植树节",
    (4, 1): "愚人节",
    (5, 1): "劳动节",
    (5, 4): "青年节",
    (6, 1): "儿童节",
    (7, 1): "建党节",
    (7, 7): "抗战爆发纪念日",
    (8, 1): "建军节",
    (9, 3): "抗战胜利纪念日",
    (9, 10): "教师节",
    (9, 18): "九一八事变纪念日",
    (10, 1): "国庆节",
    (10, 31): "万圣节前夜",
    (11, 11): "双十一",
    (12, 13): "国家公祭日",
    (12, 24): "平安夜",
    (12, 25): "圣诞节",
    (12, 26): "毛泽东诞辰",
}

# ── 固定日期节日（农历，月月日日 → 名称）────────────────────────────
FIXED_LUNAR: dict[tuple[int, int], str] = {
    (1, 1): "春节",
    (1, 15): "元宵节",
    (2, 2): "龙抬头",
    (5, 5): "端午节",
    (7, 7): "七夕",
    (7, 15): "中元节",
    (8, 15): "中秋节",
    (9, 9): "重阳节",
    (12, 8): "腊八节",
    (12, 23): "小年",
    (12, 30): "除夕",
}

# ── 浮动节日：每年第 N 个星期 X ────────────────────────────────────
# (月, 星期几[0=周一], 第几个, 名称)
FLOATING: list[tuple[int, int, int, str]] = [
    (3, 6, 2, "世界防治结核病日"),   # 3月第2个周日
    (5, 6, 2, "母亲节"),             # 5月第2个周日
    (6, 6, 3, "父亲节"),             # 6月第3个周日
    (11, 3, 4, "感恩节（美）"),       # 11月第4个周四
]

# ── 24 节气（lunar-python 给名称，这里只用于标记）──────────────────
#: 格子里的节日简称。日历格只有 ~50px 宽，"抗战胜利纪念日" 6 个字会截断成
#: "抗战胜..." 更难认。这里给长名字一个 3-4 字的短称，详情页仍显示全名。
FESTIVAL_SHORT: dict[str, str] = {
    "抗战胜利纪念日": "抗战胜利",
    "九一八事变纪念日": "九一八",
    "抗战爆发纪念日": "七七事变",
    "万圣节前夜": "万圣夜",
    "感恩节（美）": "感恩节",
    "世界防治结核病日": "结核病日",
    "国际妇女节": "妇女节",
    "毛泽东诞辰": "毛诞辰",
    "国家公祭日": "公祭日",
}

JIEQI = {
    "立春", "雨水", "惊蛰", "春分", "清明", "谷雨",
    "立夏", "小满", "芒种", "夏至", "小暑", "大暑",
    "立秋", "处暑", "白露", "秋分", "寒露", "霜降",
    "立冬", "小雪", "大雪", "冬至", "小寒", "大寒",
}


def _nth_weekday(year: int, month: int, weekday: int, nth: int) -> date:
    """某年某月第 N 个星期几。weekday: 0=周一 ... 6=周日。"""
    d = date(year, month, 1)
    # 第一天是周几（0=周一）
    offset = (weekday - d.weekday()) % 7
    return d + timedelta(days=offset + (nth - 1) * 7)


@dataclass(frozen=True)
class DayInfo:
    """一天的完整信息。"""
    date: date
    lunar: str              # 农历月日，如「冬月廿二」
    lunar_year: str         # 干支年，如「丙午」
    zodiac: str             # 生肖
    gan_zhi: str            # 干支
    jieqi: str              # 节气名（无则空）
    festivals: tuple[str, ...]  # 当天所有节日/纪念日
    is_weekend: bool

    @property
    def is_today(self) -> bool:
        return self.date == date.today()


@lru_cache(maxsize=2048)
def day_info(d: date) -> DayInfo:
    """某天的农历/节气/节日信息。带缓存（万年历要批量渲染）。"""
    solar = Solar.fromYmd(d.year, d.month, d.day)
    lunar = solar.getLunar()

    names: list[str] = []
    # 公历固定节日
    n = FIXED_SOLAR.get((d.month, d.day))
    if n:
        names.append(n)
    # 农历固定节日
    lm, ld = lunar.getMonth(), lunar.getDay()
    n = FIXED_LUNAR.get((lm, ld))
    if n:
        names.append(n)

    # 除夕：腊月最后一天。可能是廿九也可能是三十（各年不同），
    # 不能只认"三十"。可靠判断：这天的次日已进入正月。
    if lm == 12 and ld >= 29:
        nxt = d + timedelta(days=1)
        if Solar.fromYmd(nxt.year, nxt.month, nxt.day).getLunar().getMonth() == 1:
            if "除夕" not in names:
                names.append("除夕")

    # lunar-python 自带的节日（补充我们没列到的）
    for extra in (lunar.getFestivals() or []):
        if extra not in names:
            names.append(extra)

    # 浮动节日
    for m, wd, nth, nm in FLOATING:
        if m == d.month and _nth_weekday(d.year, m, wd, nth) == d:
            names.append(nm)

    # 节气
    jq = lunar.getJieQi() or ""

    return DayInfo(
        date=d,
        lunar=f"{lunar.getMonthInChinese()}月{lunar.getDayInChinese()}",
        lunar_year=lunar.getYearInChinese(),
        zodiac=lunar.getYearShengXiao(),
        gan_zhi=lunar.getYearInGanZhi(),
        jieqi=jq,
        festivals=tuple(names),
        is_weekend=d.weekday() >= 5,
    )


def chunjie_offset(d: date) -> int | None:
    """距下个春节还有几天。用于「距春节 N 天」提示。"""
    for y in (d.year, d.year + 1):
        cj = _lunar_to_solar(y, 1, 1)
        if cj and cj >= d:
            return (cj - d).days
    return None


def _lunar_to_solar(year: int, month: int, day: int) -> date | None:
    """农历 → 公历。失败返回 None（如该年无此月）。"""
    try:
        l = Lunar.fromYmd(year, month, day)
        s = l.getSolar()
        return date(s.getYear(), s.getMonth(), s.getDay())
    except Exception:
        return None


# ══════════════════════ 用户自定义纪念日 ══════════════════════

_SCHEMA = """
CREATE TABLE IF NOT EXISTS calendar_note (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    day         TEXT NOT NULL,           -- YYYY-MM-DD
    title       TEXT NOT NULL,
    kind        TEXT NOT NULL DEFAULT 'note',  -- note|birthday|anniversary|other
    repeat_year INTEGER NOT NULL DEFAULT 0,    -- 1=每年重复
    note        TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(day, title)
);
CREATE INDEX IF NOT EXISTS idx_calendar_note_day ON calendar_note(day);
"""


def _db(db: Path | None) -> Path:
    """数据库路径。不传则走统一入口（保证和打卡/笔记同一个库）。"""
    from ..platform import paths
    return Path(db) if db is not None else Path(paths.db_path())


def init(db: Path | None = None) -> None:
    p = _db(db)
    p.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(p)) as conn:
        conn.row_factory = sqlite3.Row
        conn.executescript(_SCHEMA)


def add_note(day: str, title: str, kind: str = "note",
             repeat_year: int = 0, note: str = "",
             db: Path | None = None) -> int:
    """新增纪念日。返回 id（重复则返回已存在的 id）。"""
    init(db)
    with closing(sqlite3.connect(_db(db))) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute(
            """INSERT INTO calendar_note(day, title, kind, repeat_year, note)
               VALUES (?,?,?,?,?)
               ON CONFLICT(day, title) DO NOTHING""",
            (day, title, kind, repeat_year, note))
        conn.commit()
        row = conn.execute(
            "SELECT id FROM calendar_note WHERE day=? AND title=?",
            (day, title)).fetchone()
        return int(row["id"])


def del_note(note_id: int, db: Path | None = None) -> bool:
    init(db)
    with closing(sqlite3.connect(_db(db))) as conn:
        cur = conn.execute("DELETE FROM calendar_note WHERE id=?", (note_id,))
        conn.commit()
        return cur.rowcount > 0


def notes_on(day: str, db: Path | None = None) -> list[dict]:
    """某天的自定义记录（含每年重复的，重复项按「月-日」匹配）。"""
    init(db)
    mmdd = day[5:]
    with closing(sqlite3.connect(_db(db))) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """SELECT * FROM calendar_note
               WHERE day = ? OR (repeat_year = 1 AND substr(day, 6) = ?)
               ORDER BY created_at""",
            (day, mmdd)).fetchall()
        return [dict(r) for r in rows]


def all_notes(db: Path | None = None) -> list[dict]:
    init(db)
    with closing(sqlite3.connect(_db(db))) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM calendar_note ORDER BY day DESC, created_at DESC").fetchall()
        return [dict(r) for r in rows]


def upcoming_notes(today: date | None = None,
                   days: int = 60,
                   db: Path | None = None) -> list[dict]:
    """未来 N 天内的纪念日（含每年重复的，换算到今年/明年）。"""
    today = today or date.today()
    out: list[dict] = []
    for n in all_notes(db):
        d = date.fromisoformat(n["day"])
        if n["repeat_year"]:
            # 换算到今年，若已过则算明年
            try:
                d = d.replace(year=today.year)
            except ValueError:          # 2/29
                d = d.replace(year=today.year, day=28)
            if d < today:
                try:
                    d = d.replace(year=today.year + 1)
                except ValueError:
                    d = d.replace(year=today.year + 1, day=28)
        delta = (d - today).days
        if 0 <= delta <= days:
            item = dict(n)
            item["next_date"] = d.isoformat()
            item["days_left"] = delta
            out.append(item)
    out.sort(key=lambda x: x["days_left"])
    return out


def month_festivals(year: int, month: int) -> list[dict]:
    """某月的所有节日/节气（不含用户自定义）。"""
    from calendar import monthrange
    out = []
    for day in range(1, monthrange(year, month)[1] + 1):
        info = day_info(date(year, month, day))
        if info.festivals or info.jieqi:
            out.append({
                "date": info.date.isoformat(),
                "day": day,
                "festivals": list(info.festivals),
                "jieqi": info.jieqi,
                "lunar": info.lunar,
            })
    return out


def calendar_month(year: int, month: int) -> list[dict]:
    """渲染某月所需的完整数据（6 周网格）。"""
    from calendar import monthrange
    first = date(year, month, 1)
    ndays = monthrange(year, month)[1]
    # 日历网格从周日开始（中国习惯周一开始，用 0=周一）
    start_offset = first.weekday()   # 0=周一
    grid_start = first - timedelta(days=start_offset)

    cells = []
    for i in range(42):              # 6 行 × 7 列
        d = grid_start + timedelta(days=i)
        info = day_info(d)
        cells.append({
            "date": d.isoformat(),
            "day": d.day,
            "in_month": d.month == month,
            "is_today": d == date.today(),
            "is_weekend": info.is_weekend,
            "lunar": info.lunar,
            "jieqi": info.jieqi,
            # 格子窄（~50px），长节日名会截断成"抗战胜..."，改用简称。
            # 详情页仍显示全名（festivals 原样保留）。
            "festival": (FESTIVAL_SHORT.get(info.festivals[0], info.festivals[0])
                         if info.festivals else ""),
            "festivals": list(info.festivals),
            "notes": [n["title"] for n in notes_on(d.isoformat())],
        })
    return cells
