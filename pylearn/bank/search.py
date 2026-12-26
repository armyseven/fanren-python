"""题库搜索：跨科目按题号、主题、知识点、关键字检索。

为什么单独一个模块，而不是塞进 routes/api.py：
- 搜索要**跨五个科目**，每个科目的数据模型不同（Python 是生成式，
  其他是 JSON 条目），需要一个统一的索引层把差异吸收掉；
- 索引要缓存 —— 每次搜索都遍历 64000 道 Python 题会慢到用户以为卡死
  （实测全量生成一遍约 20 秒）；
- 排序规则（精确题号 > 主题 > 关键字）是产品行为，不该散落在路由里。

## 索引策略

**Python 题库不预生成题目**。64000 道题如果全部实例化，内存和时间都吃不消。
做法是只索引**元数据层**：207 个主题（每个主题有 topic/goal/points）+
题号模式。搜到主题后，返回该主题下的一个具体题号（`B{stage}.{slug}.0000`），
用户点进去就能看到真实题目。这样索引只需 207 条，毫秒级。

概念型科目（linux/docker/k8s/driving）条目少，直接全量索引，每条都能命中。
"""

from __future__ import annotations

from functools import lru_cache

from pylearn.bank import subjects

#: 单次返回上限
MAX_HITS = 40


def search(q: str, subject: str | None = None, limit: int = MAX_HITS) -> dict:
    """搜索。返回 `{hits, total, query}`。

    `hits` 每项：`{id, subject, subject_name, title, subtitle, kind, stage}`
    - `kind="topic"`  —— Python 的主题（点击会打开该主题的一道题）
    - `kind="question"` —— 概念题的具体条目
    - `kind="lesson"` —— 课程课时（顺带搜课程，用户很可能想找某课）
    """
    query = (q or "").strip()
    if not query:
        return {"hits": [], "total": 0, "query": ""}

    lowered = query.lower()
    hits: list[dict] = []
    keys = [subject] if subject else list(subjects.SUBJECTS)

    for key in keys:
        if key not in subjects.SUBJECTS:
            continue
        try:
            mod = subjects.bank_of(key)
        except Exception:  # noqa: BLE001 —— 某科数据坏了不该让搜索整体失败
            continue
        hits.extend(_search_subject(key, mod, query, lowered))

    # 课程也搜：用户输「切片」很可能想找那一课，而不只是题
    hits.extend(_search_lessons(lowered))

    hits.sort(key=_rank)
    return {"hits": hits[:limit], "total": len(hits), "query": query}


def _search_subject(key: str, mod, query: str, lowered: str) -> list[dict]:
    """在一个科目里搜。Python 走主题索引，其他走条目索引。"""
    name = subjects.get_subject(key).name

    if key == subjects.DEFAULT_SUBJECT:
        return _search_py_topics(key, mod, name, query, lowered)
    return _search_concept_entries(key, mod, name, query, lowered)


def _search_py_topics(key: str, mod, name: str, query: str, lowered: str) -> list[dict]:
    """Python：按主题搜（元数据层），命中后给一个该主题的题号。

    不逐题搜的原因见模块 docstring：64000 道全实例化太慢。

    除了搜主题文字，还要支持**按题号搜**（`B1.print_hello`、`print_hello`）。
    用户手里常常只有一个题号（从错题本、笔记、别人分享里拿到的），
    这种情况必须直接定位到那一道题，不能只返回主题。
    """
    out: list[dict] = []

    # ---- 题号精确/前缀匹配（最高优先级）----
    qid_hit = _match_qid(query, mod)
    if qid_hit:
        out.append(qid_hit)

    for stage in mod.stats()["stages"]:
        for t in mod.topics(stage["stage"]):
            haystack = " ".join([t["topic"], t.get("goal", ""),
                                 " ".join(t.get("points") or [])]).lower()
            if lowered not in haystack:
                continue
            score = 0
            if lowered in t["slug"].lower():
                score += 30
            if lowered in t["topic"].lower():
                score += 20
            if lowered in (t.get("goal") or "").lower():
                score += 10
            if any(lowered in p.lower() for p in (t.get("points") or [])):
                score += 8
            out.append({
                "id": f"B{stage['stage']}.{t['slug']}.0000",
                "subject": key,
                "subject_name": name,
                "title": t["topic"],
                "subtitle": t.get("goal", ""),
                "kind": "topic",
                "stage": stage["stage"],
                "count": t.get("count", 0),
                "score": score,
            })
    return out


#: 题号形态：可选的科目:前缀 + 可选的阶段 + .slug + 可选的 .序号
#: 覆盖 B1.print_hello.0000 / B1.print_hello / print_hello / 3.slice_range
_QID_RE = None


def _match_qid(query: str, mod) -> dict | None:
    """把用户输入当题号解释，命中就返回那条结果。

    允许几种宽松写法（用户不会严格照格式敲）：
    - `B1.print_hello.0000` 完整题号
    - `B1.print_hello`      省略序号，默认第 0 道
    - `print_hello`         省略阶段，在全部阶段里找
    - `1.print_hello`       省略 B 前缀
    """
    import re

    global _QID_RE
    if _QID_RE is None:
        _QID_RE = re.compile(
            r"^(?:(?P<subj>[a-z]+):)?"
            r"(?:(?:[Bb](?P<stage>\d+)|(?P<stage2>\d+))?\.)?"
            r"(?P<slug>[a-z][a-z0-9_]*?)"
            r"(?:\.(?P<idx>\d+))?$"
        )
    m = _QID_RE.match(query.strip())
    if not m:
        return None

    slug = m.group("slug")
    stage = m.group("stage") or m.group("stage2")
    idx = int(m.group("idx") or 0)

    # 先确认这个 slug 真的存在
    known = {f.slug for f in mod.families()}
    if slug not in known:
        return None

    if stage:
        qid = f"B{int(stage)}.{slug}.{idx:04d}"
        try:
            item = mod.get(qid)
        except Exception:  # noqa: BLE001 —— 越界/不匹配
            return None
        return _py_hit(qid, item, "精确题号")

    # 没给阶段：在该 slug 所属阶段里找
    for f in mod.families():
        if f.slug == slug:
            qid = f"B{f.stage}.{slug}.{idx:04d}"
            try:
                item = mod.get(qid)
            except Exception:  # noqa: BLE001
                continue
            return _py_hit(qid, item, "题号")

    return None


def _py_hit(qid: str, item: dict, why: str) -> dict:
    return {
        "id": qid,
        "subject": subjects.DEFAULT_SUBJECT,
        "subject_name": subjects.get_subject(subjects.DEFAULT_SUBJECT).name,
        "title": item["topic"],
        "subtitle": f"{why} · {item['prompt'][:70]}",
        "kind": "topic",
        "stage": item["stage"],
        "count": 1,
        "score": 100,  # 题号命中永远排最前
    }


def _search_concept_entries(key: str, mod, name: str, query: str, lowered: str) -> list[dict]:
    """概念型科目：逐条搜题干、答案、解析、知识点。"""
    out: list[dict] = []
    for e in mod.entries():
        haystack = " ".join([
            str(e.get("prompt", "")),
            str(e.get("answer", "")),
            str(e.get("explain", "")),
            str(e.get("topic", "")),
            " ".join(e.get("points") or []),
            " ".join(e.get("hints") or []),
        ]).lower()
        if lowered not in haystack:
            continue
        score = 0
        if lowered in str(e.get("id", "")).lower():
            score += 40
        if lowered in str(e.get("prompt", "")).lower():
            score += 20
        if lowered in str(e.get("topic", "")).lower():
            score += 12
        if lowered in str(e.get("answer", "")).lower():
            score += 6
        out.append({
            "id": f"{e['stage']}.{e['id']}.0",
            "subject": key,
            "subject_name": name,
            "title": str(e.get("prompt", ""))[:80],
            "subtitle": str(e.get("explain", ""))[:100],
            "kind": "question",
            "stage": int(e["stage"]),
            "score": score,
        })
    return out


def _search_lessons(lowered: str) -> list[dict]:
    """课程课时。搜不到题时用户往往是想找课。"""
    from pylearn.curriculum import loader

    out: list[dict] = []
    try:
        stages = loader.load_all()
    except Exception:  # noqa: BLE001
        return out
    for st in stages:
        for lesson in st.lessons:
            haystack = f"{lesson.title} {lesson.concept} {lesson.why}".lower()
            if lowered not in haystack and lowered not in lesson.id.lower():
                continue
            out.append({
                "id": lesson.id,
                "subject": subjects.DEFAULT_SUBJECT,
                "subject_name": "课程",
                "title": lesson.title,
                "subtitle": (lesson.concept or "")[:100],
                "kind": "lesson",
                "stage": st.stage,
                "score": 15 if lowered in lesson.title.lower() else 5,
            })
    return out


def _rank(hit: dict) -> tuple:
    """排序：分数降序 → 科目 → 阶段。

    分数里已经编码了「题号精确命中 > 题干命中 > 主题命中」。
    同分时按科目和阶段排，保证多次搜索结果稳定（否则用户刷新会看到顺序变）。
    """
    return (-hit.get("score", 0), hit.get("subject", ""), hit.get("stage", 0),
            hit.get("id", ""))


def suggestions(limit: int = 8) -> list[dict]:
    """搜索框的默认推荐：按题量最多的主题取前几个。

    给用户一个「可以搜什么」的暗示，比空搜索框友好。
    """
    out: list[dict] = []
    try:
        mod = subjects.bank_of(subjects.DEFAULT_SUBJECT)
        for stage in mod.stats()["stages"][:2]:
            for t in mod.topics(stage["stage"])[:limit // 2]:
                out.append({
                    "label": t["topic"],
                    "subject": subjects.DEFAULT_SUBJECT,
                    "goal": t.get("goal", ""),
                })
    except Exception:  # noqa: BLE001
        pass
    return out[:limit]


def stats() -> dict:
    """搜索能力总览（给调试页/关于页用）。"""
    return {
        "subjects": len(subjects.SUBJECTS),
        "python_topics": len(_py_topic_index()),
        "concept_entries": sum(
            len(subjects.bank_of(k).entries())
            for k in subjects.SUBJECTS if k != subjects.DEFAULT_SUBJECT
        ),
    }


@lru_cache(maxsize=1)
def _py_topic_index() -> tuple[dict, ...]:
    """Python 主题索引缓存。数据是确定性的，进程内缓存一次就够。"""
    try:
        mod = subjects.bank_of(subjects.DEFAULT_SUBJECT)
        return tuple(
            t for stage in mod.stats()["stages"] for t in mod.topics(stage["stage"])
        )
    except Exception:  # noqa: BLE001
        return ()
