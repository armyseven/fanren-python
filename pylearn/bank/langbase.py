"""语言学习题库引擎（确定性枚举 + 真实开源词库）。

## 设计原则

沿用 genbase.py 的纪律：**确定性枚举，不是随机采样**；**答案由数据算出来，
不虚构知识**。语言学习的题量靠「真实条目 × 题型」的组合铺开，而不是靠
换文件名/加编号凑数：

- 每个类别按真实条目数决定课数：`lessons = min(100, 条目数 // 40)`。
  当前 7 类扩到 4000 条（100 课）、4 类保持 2000 条（50 课）；
- 每课 50 个题型槽 × 40 条 = 2000 道题，其中 10 个单条槽 + 40 个组合槽；
- 组合槽用同课两个不同条目的确定性配对，题干自然互不相同，且选项全部
  来自真实词库，不编造释义、诗句或作者。

题号：`<stage>.g_<cat_key>.<idx>`，例如 `1.g_en_conversation.00042`。
`stage` 是全局课号（类别序号 × 50 + 课序号），`idx` 是类别内 0..99999 的题号，
`idx → (stage, slot, entry_idx)` 纯算术映射，取题 O(1)，不需预生成索引。
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from pylearn.bank.core import BankError
from pylearn.curriculum.models import Exercise

#: 每类语言语料的真实条目数。课数由它反推：`lessons = 条目数 / ITEMS_PER_LESSON`
#: ⚠️ 不是所有类别都能给到 100 课 —— 课数上限取决于真实词库有多少条，
#: 不够就少给课，**绝不靠复述同一批词凑课数**（那会让同一课里同一条目
#: 被问两次，等于重复题）。当前语言类共 565 课：
#:   · 7 类各 100 课（4000 条真实条目）：英语四类、成语、四字、常用字
#:   · 4 类各 50 课（2000 条）：日语、韩语、古诗词、谚语
MAX_LESSONS_PER_CATEGORY = 100
ITEMS_PER_LESSON = 40
SLOTS_PER_ITEM = 50
QUESTIONS_PER_LESSON = ITEMS_PER_LESSON * SLOTS_PER_ITEM      # 2000


def lessons_for(item_count: int) -> int:
    """条目数 → 课数。100 课上限（100 × 40 = 4000 条），不足按 40 向下取整。

    ⚠️ 向下取整而不是四舍五入：如果按 2100 条给 53 课，最后一课只有
    `2100 - 52×40 = 20` 条，`_build` 的 `lesson_items` 会取到不足 40 条，
    组合槽 `j = (i + 1 + k) % n` 可能取到同一条 → 题干「「X」和「X」的释义」
    退化成语义错误题。宁可少给一节课，也不要半节课。
    """
    return max(1, min(MAX_LESSONS_PER_CATEGORY,
                      item_count // ITEMS_PER_LESSON))

DATA_ROOT = Path(__file__).resolve().parents[2] / "data" / "lang"

POS_CHOICES = ["n.", "v.", "a.", "adv.", "prep.", "pron.", "conj.", "aux."]

LESSON_THEMES = (
    "核心入门", "基础巩固", "高频辨析", "语境运用", "组合进阶",
)

TYPE_GROUPS = (
    ("词汇识别", "通过单词、释义、音标与词性建立准确的第一印象",
     ["看清词形与拼写", "把释义与词形对应起来", "用音标辅助记忆"]),
    ("反向检索", "从中文释义反推外语表达，训练主动回忆能力",
     ["由义查词", "用词性缩小范围", "区分形近词"]),
    ("组合辨析", "把两个真实条目放进同一道题，训练区分与配对能力",
     ["同时辨认两个条目", "排除相似干扰项", "在组合中巩固记忆"]),
    ("综合巩固", "跨题型混合练习，覆盖本课的拼写、词性与搭配要点",
     ["整合本课全部知识点", "注意题干的问法差异", "错词回到单条题型复习"]),
    ("快速测验", "以更高密度的配对题检验本课掌握程度",
     ["限时完成组合题", "核对易混条目", "记录错题反复练习"]),
)

LEX_TYPE_GROUPS = (
    ("词义识别", "把词形与释义准确对应，建立第一印象",
     ["看清词形", "把释义与词形对应起来", "注意多义与生僻义"]),
    ("反向检索", "从释义反推词形，训练主动回忆能力",
     ["由义查词", "留意题干问法", "排除形近干扰项"]),
    ("组合辨析", "把两个真实条目放进同一道题，训练区分与配对能力",
     ["同时辨认两个条目", "排除相似干扰项", "在组合中巩固记忆"]),
    ("综合巩固", "跨题型混合练习，覆盖本课词形与释义的对应关系",
     ["整合本课全部知识点", "注意题干的问法差异", "错词回到单条题型复习"]),
    ("快速测验", "以更高密度的配对题检验本课掌握程度",
     ["限时完成组合题", "核对易混条目", "记录错题反复练习"]),
)

POETRY_TYPE_GROUPS = (
    ("名句补全", "通过上下句衔接记忆经典诗句，体会对仗与节奏",
     ["辨清上下句顺序", "注意五言七言字数", "结合诗题理解句意"]),
    ("作者诗题", "把诗句与作者、诗题准确对应，建立作品索引",
     ["记住代表诗人", "区分相近诗题", "用首句定位作品"]),
    ("组合辨析", "把两句诗放进同一道题，训练出处与归属辨析",
     ["同时辨认两句诗", "排除同作者干扰项", "核对诗题与诗句"]),
    ("综合巩固", "跨题型混合练习，覆盖本课诗句、作者与诗题",
     ["整合本课全部知识点", "注意题干的问法差异", "错题回到单句补全复习"]),
    ("快速测验", "以更高密度的配对题检验本课掌握程度",
     ["限时完成组合题", "核对易混诗题", "记录错题反复诵读"]),
)


def _groups_for(mode: str):
    if mode == "poetry":
        return POETRY_TYPE_GROUPS
    if mode == "lex":
        return LEX_TYPE_GROUPS
    return TYPE_GROUPS


@dataclass(frozen=True)
class LanguageCategory:
    """一个细分类别（如「交流英语」「古诗词」）。"""

    key: str
    name: str
    mode: str                 # "vocab" | "poetry" | "lex"
    source: str = ""
    license: str = ""
    goal: str = ""
    points: tuple[str, ...] = field(default_factory=tuple)
    # lex 模式题干用的字段称呼，避免「成语」「谚语」「外语表达」互相串词
    w_label: str = "词形"
    t_label: str = "释义"

    # ⚠️ 这里**原来有个 `total` 属性返回固定 100000**（= 50 课 × 2000 题）。
    # 改成按条目数反推课数之后，这个属性就不再成立了 —— 它不知道自己
    # 挂了多少条语料。已由 `LanguageBank.total()` 统一按各类实际课数累加。
    # 如果别处需要单类题量，用 `bank.lessons_of(cat.key) * QUESTIONS_PER_LESSON`。


class LanguageBank:
    """把多个类别挂在同一门语言科目下的题库引擎。

    实现与 ConceptBank 相同的对外接口，供 subjects.py / routes / grader 调用。
    """

    def __init__(self, subject: str, categories: list[LanguageCategory]) -> None:
        self.subject = subject
        self.categories = categories
        self._items: dict[str, list[dict]] = {}
        self._cat_of_stage: dict[int, LanguageCategory] = {}
        self._offset_of_cat: dict[str, int] = {}
        self._lessons_of_cat: dict[str, int] = {}
        stage = 1
        for cat in categories:
            self._offset_of_cat[cat.key] = stage - 1
            # 课数由**该类的真实条目数**决定，不是全局常量。
            # 语料扩到 4000 条的类给 100 课，只有 2000 条的类给 50 课。
            n = len(self._load(cat))
            lessons = lessons_for(n)
            self._lessons_of_cat[cat.key] = lessons
            for _ in range(lessons):
                self._cat_of_stage[stage] = cat
                stage += 1

    # ---------------------------------------------------------------- 数据
    def _load(self, cat: LanguageCategory) -> list[dict]:
        if cat.key not in self._items:
            path = DATA_ROOT / f"{cat.key}.json"
            if not path.exists():
                raise BankError(f"缺少语言题库数据：{path}")
            items = json.loads(path.read_text(encoding="utf-8"))
            # 下限不是「50 课的量」而是「至少 1 课的量」——
            # 课数由实际条目数反推（见 lessons_for），条目少的类课就少。
            if len(items) < ITEMS_PER_LESSON:
                raise BankError(
                    f"{cat.key} 只有 {len(items)} 条真实条目，"
                    f"至少需要 {ITEMS_PER_LESSON} 条（一节课的量）")
            self._items[cat.key] = items
        return self._items[cat.key]

    def entries(self) -> list[dict]:
        """搜索用：每类返回少量代表条目，不把上百万道题塞进索引。"""
        out = []
        for cat in self.categories:
            for it in self._load(cat)[:10]:
                label = it.get("w") or it.get("t") or ""
                out.append({
                    "id": f"{cat.key}:{label}",
                    "stage": self._offset_of_cat[cat.key] + 1,
                    "topic": cat.name,
                    "prompt": label,
                    "answer": it.get("t") or it.get("a") or "",
                    "explain": "",
                    "knowledge": cat.name,
                })
        return out

    # ---------------------------------------------------------------- 元数据
    def total(self) -> int:
        # 按各类实际课数累加，不能用 `c.total`（那是固定 50 课的量）
        return sum(self._lessons_of_cat[c.key] * QUESTIONS_PER_LESSON
                   for c in self.categories)

    def stages(self) -> list[int]:
        return list(range(1, sum(self._lessons_of_cat.values()) + 1))

    def lessons_of(self, cat_key: str) -> int:
        """某类的课数（按该类真实条目数反推）。给 UI/报表用。"""
        if cat_key not in self._lessons_of_cat:
            raise BankError(f"{self.subject} 没有类别 {cat_key}")
        return self._lessons_of_cat[cat_key]

    def lessons_breakdown(self) -> list[dict]:
        """各类课数明细。首页「共 N 课」的分布说明用它。"""
        return [{"key": c.key, "name": c.name,
                 "lessons": self._lessons_of_cat[c.key],
                 "items": len(self._load(c))}
                for c in self.categories]

    def stage_size(self, stage: int) -> int:
        self._check_stage(stage)
        return QUESTIONS_PER_LESSON

    def stage_title(self, stage: int) -> str:
        cat = self._cat_of_stage[stage]
        lesson = stage - self._offset_of_cat[cat.key]
        theme = LESSON_THEMES[(lesson - 1) % len(LESSON_THEMES)]
        return f"{cat.name} · 第 {lesson} 课 · {theme}"

    def topics(self, stage: int) -> list[dict]:
        cat = self._cat_of_stage[stage]
        out = []
        for i, (name, goal, points) in enumerate(_groups_for(cat.mode)):
            out.append({
                "slug": f"{cat.key}_t{i}",
                "topic": name,
                "count": QUESTIONS_PER_LESSON // len(TYPE_GROUPS),
                "goal": goal,
                "points": list(points),
            })
        return out

    def _check_stage(self, stage: int) -> None:
        if stage not in self._cat_of_stage:
            raise BankError(f"{self.subject} 没有第 {stage} 课")

    def stats(self) -> dict:
        return {
            "total": self.total(),
            "stages": [
                {"stage": s, "size": self.stage_size(s),
                 "title": self.stage_title(s),
                 "topics": len(self.topics(s))}
                for s in self.stages()
            ],
        }

    # ---------------------------------------------------------------- 取题
    def parse_id(self, qid: str) -> tuple[int, str, int]:
        """`1.g_en_conversation.00042` → (1, 'g_en_conversation', 42)。"""
        try:
            head, eid, idx = qid.split(".")
            return int(head.lstrip("Cc")), eid, int(idx)
        except (ValueError, AttributeError):
            raise BankError(f"题号不合法：{qid}") from None

    @lru_cache(maxsize=8192)
    def _get_cached(self, qid: str) -> dict:
        stage, eid, idx = self.parse_id(qid)
        if not eid.startswith("g_"):
            raise BankError(f"题号不合法：{qid}")
        cat_key = eid[2:]
        cat = next((c for c in self.categories if c.key == cat_key), None)
        if cat is None:
            raise BankError(f"{self.subject} 没有类别 {cat_key}")
        # 上限按**该类实际课数**算，不是全局常量：
        # 100 课的类 idx 到 199999，50 课的类只到 99999
        cat_capacity = self._lessons_of_cat[cat.key] * QUESTIONS_PER_LESSON
        if not (0 <= idx < cat_capacity):
            raise BankError(f"题号越界：{qid}")
        expected_stage = self._offset_of_cat[cat_key] + 1 + idx // QUESTIONS_PER_LESSON
        if stage != expected_stage:
            raise BankError(f"题号 {qid} 的课号与题目不符")
        return self._build(cat, idx)

    def get(self, qid: str) -> dict:
        return dict(self._get_cached(qid))

    def sample(self, stage: int, n: int, topic: str | None = None,
               seed=None) -> list[dict]:
        self._check_stage(stage)
        cat = self._cat_of_stage[stage]
        rng = random.Random(seed if seed is not None else f"draw|{self.subject}|{stage}|{topic}")
        base = (stage - self._offset_of_cat[cat.key] - 1) * QUESTIONS_PER_LESSON
        pool = range(base, base + QUESTIONS_PER_LESSON)
        k = min(n, QUESTIONS_PER_LESSON)
        chosen = rng.sample(list(pool), k)
        return [self.get(f"{stage}.g_{cat.key}.{idx:05d}") for idx in chosen]

    def to_exercise(self, item: dict) -> Exercise:
        return Exercise(
            type="choice", prompt=item["prompt"], answer=str(item["answer"]),
            options=list(item["options"]), score=5,
            hints=list(item.get("hints") or []), explain=item.get("explain", ""),
        )

    # ---------------------------------------------------------------- 构造器
    def _build(self, cat: LanguageCategory, idx: int) -> dict:
        items = self._load(cat)
        lesson = idx // QUESTIONS_PER_LESSON + 1          # 1..该类课数
        slot_in_lesson = idx % QUESTIONS_PER_LESSON       # 0..1999
        entry_i = slot_in_lesson // SLOTS_PER_ITEM        # 0..39
        slot = slot_in_lesson % SLOTS_PER_ITEM            # 0..49
        base = (lesson - 1) * ITEMS_PER_LESSON
        lesson_items = items[base:base + ITEMS_PER_LESSON]
        pool = items  # 干扰项从全库取，保证同一课内不会互相撞答案

        stage = self._offset_of_cat[cat.key] + lesson
        if cat.mode == "vocab":
            prompt, correct, distractors, explain = _vocab_question(
                cat, lesson_items, pool, entry_i, slot)
        elif cat.mode == "poetry":
            prompt, correct, distractors, explain = _poetry_question(
                cat, lesson_items, pool, entry_i, slot)
        elif cat.mode == "lex":
            prompt, correct, distractors, explain = _lex_question(
                cat, lesson_items, pool, entry_i, slot)
        else:
            raise BankError(f"未知语言题型模式：{cat.mode}")

        # 去重 + 补位到 4 个选项（真实条目不足时从全库补齐）
        opts = [correct]
        for d in distractors:
            if d != correct and d not in opts:
                opts.append(d)
                if len(opts) == 4:
                    break
        if len(opts) < 4:
            filler = _filler_options(cat, pool, entry_i, opts, 4 - len(opts))
            opts.extend(filler)
        rng = random.Random(f"{self.subject}|{cat.key}|{idx}")
        rng.shuffle(opts)
        group = _groups_for(cat.mode)[min(4, slot // 10)]

        # 读音提示：英语类题目把音标摆在题干下与选项旁，避免「认得词、不会读」。
        # slot 3 是「听音选词」、slot 8 是「看词选音标」，这两类题再给音标等于泄题，
        # 所以整组读音提示都跳过；其余槽只在题干确实出现该词形时才显示主词音标。
        # ⚠️ 音标为空的词条（专有名词/缩写）一律不给提示，也不生成
        # `optionPhonetics`——否则前端会拿到一堆空串。
        phonetic = ""
        option_phonetics = None
        if cat.mode in ("vocab", "lex"):
            # vocab 的 slot 3/8 是音标题，再给读音等于泄题；lex 没有音标题
            if not (cat.mode == "vocab" and slot in (3, 8)):
                index = _phonetic_index(cat)
                stem = lesson_items[entry_i]
                if stem.get("p") and stem["w"] in prompt:
                    phonetic = stem.get("p", "")
                if index:
                    cand = [_option_phonetic(o, index) for o in opts]
                    # 全是空串就不要这个字段，免得前端渲染出空白提示
                    if any(cand):
                        option_phonetics = cand

        return {
            "id": f"{stage}.g_{cat.key}.{idx:05d}",
            "stage": stage,
            "topic": group[0],
            "level": 1 + slot // 17,
            "prompt": prompt,
            "explain": explain,
            "hints": [cat.goal],
            "goal": group[1],
            "points": list(group[2]),
            "knowledge": cat.name,
            "source": cat.source,
            "type": "choice",
            "options": opts,
            "answer": str(opts.index(correct)),
            "correctText": correct,
            "phonetic": phonetic,
            "optionPhonetics": option_phonetics,
        }


@lru_cache(maxsize=16)
def _phonetic_index(cat: LanguageCategory) -> dict[str, str]:
    """词形 → 音标，供题干与选项的读音提示使用（每个类别只解析一次）。"""
    path = DATA_ROOT / f"{cat.key}.json"
    items = json.loads(path.read_text(encoding="utf-8"))
    return {it["w"]: it["p"] for it in items
            if it.get("w") and it.get("p")}


def _option_phonetic(opt: str, index: dict[str, str]) -> str:
    """选项是英文词形（或 `w1 / w2` 组合）时给出音标；中文释义、词性等返回空串。"""
    parts = [x.strip() for x in opt.split(" / ")]
    hits = [index[p] for p in parts if p in index]
    return " / ".join(hits) if hits and len(hits) == len(parts) else ""


def _filler_options(cat: LanguageCategory, pool: list[dict], entry_i: int,
                    used: list[str], need: int) -> list[str]:
    out = []
    for step in range(1, len(pool)):
        if len(out) >= need:
            break
        it = pool[(entry_i + step * 7) % len(pool)]
        val = _primary(it)
        if val and val not in used and val not in out:
            out.append(val)
    return out


def _primary(item: dict) -> str:
    return item.get("w") or item.get("t") or ""


def _peers(lesson_items: list[dict], entry_i: int, k: int) -> list[str]:
    """同课内确定性取 k 个其他条目的主字段作为干扰项。"""
    n = len(lesson_items)
    return [lesson_items[(entry_i + 1 + s * 7) % n].get("w")
            or lesson_items[(entry_i + 1 + s * 7) % n].get("t") or ""
            for s in range(k)]


def _vocab_question(cat: LanguageCategory, lesson: list[dict], pool: list[dict],
                    i: int, slot: int) -> tuple[str, str, list[str], str]:
    a = lesson[i]
    w, p, t, pos = a["w"], a["p"], a["t"], a.get("pos", "n.")
    n = len(lesson)

    # ⚠️ 音标为空的词条必须换题型：ECDICT 里大量词（专有名词、缩写、
    # 新词）没有 phonetic，如果硬用「根据音标 //，选出对应的单词」，
    # 217 条空音标词条会生成**完全相同的题干**，题型退化成语义错误的重复题。
    # slot 3 和 slot 8 都依赖音标，一起换。
    has_phonetic = bool(p and p.strip())

    def _phonetic_free_question(variant: int) -> tuple[str, str, list[str], str]:
        """无音标时的替代题型（slot 3 / slot 8 各用一种问法）。

        ⚠️ 两个坑：
        ① 不能用「「{t}」（{pos}）对应的单词是？」—— 和 slot 6 撞题。
        ② **slot 3 和 slot 8 不能共用同一个问法** —— 同一个词条会被
           生成两道一模一样的题。所以这里按 variant 分两种措辞。
        """
        peers = [lesson[(i + 1 + s * 3) % n]["w"] for s in range(1, 6)]
        if variant == 3:
            return (f"「{t}」是什么词？其首字母为「{w[0].upper()}」",
                    w, peers, f"{w} {pos} {t}")
        return (f"拼写「{w[:1]}…」（{pos}，释义：{t}）补全的是哪个词？",
                w, peers, f"{w} {pos} {t}")

    k = slot - 10                              # 组合槽 0..39
    j = (i + 1 + k) % n if 0 <= k < 39 else (i + 13) % n
    b = lesson[j]
    w2, t2 = b["w"], b["t"]
    if k == 39:
        # 第 40 个组合槽用三条组合，保证与前面 39 个双条槽题干绝不撞车
        c = lesson[(i + 27) % n]
        return (f"「{w}」「{w2}」「{c['w']}」分别对应哪三组释义？",
                f"{t} / {t2} / {c['t']}",
                [f"{lesson[(i + 1 + s * 3) % n]['t']} / "
                 f"{lesson[(j + 1 + s * 3) % n]['t']} / "
                 f"{lesson[((i + 27) + 1 + s * 3) % n]['t']}"
                 for s in range(1, 6)],
                f"{w}={t}；{w2}={t2}；{c['w']}={c['t']}")

    if slot < 10:
        if slot == 0:
            return (f"「{w}」的中文意思是？", t,
                    [lesson[(i + 1 + s * 3) % n]["t"] for s in range(1, 6)],
                    f"{w} /{p}/ {pos} {t}（{cat.source}）")
        if slot == 1:
            return (f"「{t}」对应的英语单词是？", w,
                    [lesson[(i + 1 + s * 3) % n]["w"] for s in range(1, 6)],
                    f"{t} → {w} /{p}/（{cat.source}）")
        if slot == 2:
            return (f"「{w}」的词性是？", pos,
                    [x for x in POS_CHOICES if x != pos],
                    f"{w} {pos} {t}")
        if slot == 3:
            # 音标为空时换题型，避免「根据音标 //」这种空洞且重复的题干
            if not has_phonetic:
                return _phonetic_free_question(3)
            # ⚠️ 这里是**选释义**而不是选单词。原因：ECDICT 里有真正的
            # 同音词（adjuster/adjustor、adviser/advisor、ail/ale、
            # altar/alter），它们的音标、首字母、字母数三者全相同 ——
            # 无论怎么叠线索，问「音标 X 是哪个词」题干都必然重复。
            # 但同音词的**释义**不同，所以问「音标 X 的释义是？」
            # 既保留了训练目标（听音辨义），又天然不会撞题干。
            return (f"音标 /{p}/ 对应的释义是？", t,
                    [lesson[(i + 1 + s * 3) % n]["t"] for s in range(1, 6)],
                    f"/{p}/ → {w}（{t}）")
        if slot == 4:
            k = len(w)
            return (f"单词「{w}」由几个字母组成？", str(k),
                    [str(x) for x in (k - 2, k - 1, k + 1, k + 2) if x > 0],
                    f"{w} 共 {k} 个字母，释义为「{t}」")
        if slot == 5:
            return (f"「{w}」的首字母是？", w[0].upper(),
                    [x for x in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if x != w[0].upper()][:6],
                    f"{w} 的首字母是 {w[0].upper()}，意为「{t}」")
        if slot == 6:
            return (f"「{t}」（{pos}）对应的英语单词是？", w,
                    [lesson[(i + 1 + s * 3) % n]["w"] for s in range(1, 6)],
                    f"{t} → {w} /{p}/")
        if slot == 7:
            return (f"选出与「{w}」拼写完全一致的单词", w,
                    [lesson[(i + 1 + s * 3) % n]["w"] for s in range(1, 6)],
                    f"{w} /{p}/，中文「{t}」")
        if slot == 8:
            if not has_phonetic:
                return _phonetic_free_question(8)
            # 同音词的「音标是？」题干会重复（cite/sight/site 同音），
            # 加词性与释义做限定，把同音词区分开。
            return (f"「{w}」（{pos}，{t}）的音标是？", p,
                    [lesson[(i + 1 + s * 3) % n]["p"] for s in range(1, 6)],
                    f"{w} /{p}/，中文「{t}」")
        return (f"「{w}」的释义与词性组合是？", f"{pos} {t}",
                [f"{lesson[(i + 1 + s * 3) % n]['pos']} {lesson[(i + 1 + s * 3) % n]['t']}"
                 for s in range(1, 6)],
                f"{w} /{p}/ {pos} {t}")

    # 40 个组合槽：每槽的配对 (i, j) 与问法都不同，题干互不重复
    mode = (slot - 10) % 3
    if mode == 0:
        return (f"「{w}」和「{w2}」的中文释义分别是？", f"{t} / {t2}",
                [f"{lesson[(i + 1 + s * 3) % n]['t']} / {lesson[(j + 1 + s * 3) % n]['t']}"
                 for s in range(1, 6)],
                f"{w}={t}；{w2}={t2}")
    if mode == 1:
        return (f"「{t}」「{t2}」分别对应哪两个英语单词？", f"{w} / {w2}",
                [f"{lesson[(i + 1 + s * 3) % n]['w']} / {lesson[(j + 1 + s * 3) % n]['w']}"
                 for s in range(1, 6)],
                f"{t}={w}；{t2}={w2}")
    return (f"「{w}」意为「{t}」，那么「{w2}」意为？", t2,
            [lesson[(j + 1 + s * 3) % n]["t"] for s in range(1, 6)],
            f"{w}={t}；{w2}={t2}")


def _poetry_question(cat: LanguageCategory, lesson: list[dict], pool: list[dict],
                     i: int, slot: int) -> tuple[str, str, list[str], str]:
    a = lesson[i]
    t, author, lines = a["t"], a["a"], a["l"]
    n = len(lesson)
    k = slot - 10                              # 组合槽 0..39
    j = (i + 1 + k) % n if 0 <= k < 39 else (i + 13) % n
    b = lesson[j]
    t2, author2, lines2 = b["t"], b["a"], b["l"]
    if k == 39:
        c = lesson[(i + 27) % n]
        return (f"「{lines[0]}」「{lines2[0]}」「{c['l'][0]}」分别出自哪三首诗？",
                f"{t} / {t2} / {c['t']}",
                [f"{lesson[(i + 1 + s * 3) % n]['t']} / "
                 f"{lesson[(j + 1 + s * 3) % n]['t']} / "
                 f"{lesson[((i + 27) + 1 + s * 3) % n]['t']}"
                 for s in range(1, 6)],
                f"《{t}》· {author}；《{t2}》· {author2}；《{c['t']}》· {c['a']}")
    pairs = ((0, 1), (2, 3), (4, 5), (6, 7))

    if slot < 10:
        if slot < 8:
            x, y = pairs[slot // 2]
            forward = (slot % 2 == 0)
            src, dst = (lines[x], lines[y]) if forward else (lines[y], lines[x])
            word = "下一句" if forward else "上一句"
            cand = []
            for s in range(1, 6):
                q = lesson[(i + 1 + s * 3) % n]["l"]
                cand.append(q[y] if forward else q[x])
            return (f"「{src}」的{word}是？", dst, cand,
                    f"《{t}》· {author}：「{lines[x]}，{lines[y]}」")
        if slot == 8:
            return (f"「{lines[0]}」出自哪位诗人？", author,
                    [lesson[(i + 1 + s * 3) % n]["a"] for s in range(1, 6)],
                    f"《{t}》· {author}：「{lines[0]}，{lines[1]}」")
        return (f"「{t}」的首句是？", lines[0],
                [lesson[(i + 1 + s * 3) % n]["l"][0] for s in range(1, 6)],
                f"《{t}》· {author}：「{lines[0]}，{lines[1]}」")

    mode = (slot - 10) % 3
    if mode == 0:
        return (f"「{lines[0]}」与「{lines2[0]}」分别出自哪两首诗？", f"{t} / {t2}",
                [f"{lesson[(i + 1 + s * 3) % n]['t']} / "
                 f"{lesson[(j + 1 + s * 3) % n]['t']}" for s in range(1, 6)],
                f"「{lines[0]}」出自《{t}》；「{lines2[0]}」出自《{t2}》")
    if mode == 1:
        return (f"「{lines[0]}」的作者是「{author}」，「{lines2[0]}」的作者是？", author2,
                [lesson[(j + 1 + s * 3) % n]["a"] for s in range(1, 6)],
                f"《{t2}》· {author2}：「{lines2[0]}，{lines2[1]}」")
    return (f"诗句「{lines[0]}」与「{lines2[0]}」中，出自《{t}》的是哪一句？",
            lines[0],
            [lesson[(i + 1 + s * 3) % n]["l"][0] for s in range(1, 6)],
            f"《{t}》· {author}：「{lines[0]}，{lines[1]}」")


def _lex_question(cat: LanguageCategory, lesson: list[dict], pool: list[dict],
                  i: int, slot: int) -> tuple[str, str, list[str], str]:
    """通用词汇/短语模式：词形 w ↔ 释义 t，不含音标题。

    覆盖成语、谚语、常用词以及没有音标的韩语/日语词条。10 个单条槽的
    措辞互不相同，40 个组合槽用不同 (i, j) 配对 + 3 种问法，保证题干唯一。
    """
    a = lesson[i]
    w, t = a["w"], a["t"]
    wl, tl = cat.w_label, cat.t_label
    n = len(lesson)
    k = slot - 10
    j = (i + 1 + k) % n if 0 <= k < 39 else (i + 13) % n
    b = lesson[j]
    w2, t2 = b["w"], b["t"]
    pick = lambda s, f: lesson[(i + 1 + s * 3) % n][f]
    source = a.get("c") or cat.source

    if k == 39:
        c = lesson[(i + 27) % n]
        return (f"「{w}」「{w2}」「{c['w']}」分别对应哪三组{tl}？",
                f"{t} / {t2} / {c['t']}",
                [f"{lesson[(i + 1 + s * 3) % n]['t']} / "
                 f"{lesson[(j + 1 + s * 3) % n]['t']} / "
                 f"{lesson[((i + 27) + 1 + s * 3) % n]['t']}"
                 for s in range(1, 6)],
                f"{w}={t}；{w2}={t2}；{c['w']}={c['t']}（{source}）")

    if slot < 10:
        if slot == 0:
            return (f"「{w}」的{tl}是？", t,
                    [pick(s, "t") for s in range(1, 6)], f"{w} → {t}（{source}）")
        if slot == 1:
            return (f"「{t}」对应的{wl}是？", w,
                    [pick(s, "w") for s in range(1, 6)], f"{t} → {w}")
        if slot == 2:
            size = len(w)
            return (f"「{w}」共有几个字？", str(size),
                    [str(x) for x in (size - 2, size - 1, size + 1, size + 2)
                     if x > 0],
                    f"{w} 共 {size} 字，{tl}「{t}」")
        if slot == 3:
            return (f"选出与「{w}」完全一致的{wl}", w,
                    [pick(s, "w") for s in range(1, 6)], f"{w} → {t}")
        if slot == 4:
            return (f"根据{tl}「{t}」，选出对应的{wl}", w,
                    [pick(s, "w") for s in range(1, 6)], f"{t} → {w}")
        if slot == 5:
            return (f"「{t}」这一{tl}属于哪个{wl}？", w,
                    [pick(s, "w") for s in range(1, 6)], f"{t} → {w}")
        if slot == 6:
            return (f"「{w}」的{tl}与{wl}组合是？", f"{w}：{t}",
                    [f"{pick(s, 'w')}：{pick(s, 't')}" for s in range(1, 6)],
                    f"{w} → {t}")
        if slot == 7:
            return (f"「{w}」对应的{tl}配对是？", f"{w} → {t}",
                    [f"{pick(s, 'w')} → {pick(s, 't')}" for s in range(1, 6)],
                    f"{w} → {t}")
        if slot == 8:
            return (f"选出{tl}为「{t}」的一项", f"{t}（{w}）",
                    [f"{pick(s, 't')}（{pick(s, 'w')}）" for s in range(1, 6)],
                    f"{t} → {w}")
        return (f"「{w}」这一{wl}的{tl}为何？", t,
                [pick(s, "t") for s in range(1, 6)], f"{w} → {t}")

    mode = (slot - 10) % 3
    if mode == 0:
        return (f"「{w}」和「{w2}」的{tl}分别是？", f"{t} / {t2}",
                [f"{lesson[(i + 1 + s * 3) % n]['t']} / "
                 f"{lesson[(j + 1 + s * 3) % n]['t']}" for s in range(1, 6)],
                f"{w}={t}；{w2}={t2}")
    if mode == 1:
        return (f"「{t}」「{t2}」分别对应哪两个{wl}？", f"{w} / {w2}",
                [f"{lesson[(i + 1 + s * 3) % n]['w']} / "
                 f"{lesson[(j + 1 + s * 3) % n]['w']}" for s in range(1, 6)],
                f"{t}={w}；{t2}={w2}")
    return (f"「{w}」的{tl}是「{t}」，那么「{w2}」的{tl}是？", t2,
            [lesson[(j + 1 + s * 3) % n]["t"] for s in range(1, 6)],
            f"{w}={t}；{w2}={t2}")
