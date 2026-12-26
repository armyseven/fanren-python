"""概念型题库的通用引擎（Linux / Docker / K8s / 驾照用）。

和 Python 题库的区别，以及为什么必须分开：
Python 题库靠**数值变体**铺量 —— 同一个模板换一组数字就是新题，64000 道互不
相同。Linux/Docker/K8s/驾照的题绝大多数是**概念题**，没有可替换的数字：
「docker build 的 --no-cache 有什么作用」翻来覆去只有一个正确答案。硬套模板
生成 64000 道，得到的是同一道题换个问法的重复，比少而精更糟。

所以这里的模型是：**一组真实条目（entry）**，每条包含题干、正确项、干扰项、
解析、知识点。条目可以带 `variants` 做有限的措辞变化，但**不虚构知识**。

数据放在 `data/bank/<subject>.json`，和课程 JSON 一样随 APK 打包。
为什么不写成 Python 模块：条目是数据不是逻辑，写 JSON 让非程序员也能补题；
而且 6 万条 Python 代码会让 .pyc 巨大且难以 review。

题号：`<subject>:<stage>.<entry_id>.<variant>`，如 `docker:1.volume_mount.0`。
entry_id 由条目自带，不依赖数组下标 —— 有人往 JSON 中间插一条，老题号不会全乱。
"""

from __future__ import annotations

import json
import random
from functools import lru_cache
from pathlib import Path

from pylearn.bank.core import BankError, run_code
from pylearn.bank.genbase import build_item, seeded
from pylearn.curriculum.models import Exercise

#: 每页/每批抽题数
DEFAULT_DRAW = 5


class ConceptBank:
    """一个概念型科目的题库。

    `load()` 读 JSON，`get()` 按题号取题，`sample()` 抽题。全部结果做缓存：
    同一条目每次生成都必须完全一致（否则提交判分对不上）。
    """

    def __init__(self, subject: str, stage_titles: dict[int, str],
                 gen_module: str | None = None) -> None:
        self.subject = subject
        self.stage_titles = stage_titles
        self._data: dict | None = None
        #: 动态生成器模块路径（如 `pylearn.bank.gen_linux_dyn`）。
        #: 为 None 时只用 JSON 条目。生成器和条目共存：条目是人工精选的概念题，
        #: 生成器产出可计算出答案的题，题号靠 `g_` 前缀区分。
        self._gen_module_path = gen_module
        self._gen_mod = None
        self._gen_counts: dict[str, int] = {}
        self._gen_index: list[tuple[str, int]] = []   # (slug, count) 扁平表

    # ------------------------------------------------------------------ 生成器
    def gen_module(self):
        """惰性导入生成器模块。没有就返回 None。"""
        if self._gen_module_path is None:
            return None
        if self._gen_mod is None:
            import importlib

            self._gen_mod = importlib.import_module(self._gen_module_path)
            for f in self._gen_mod.FAMILIES:
                # 用 object.__setattr__ 因为 GenFamily 是 frozen dataclass
                object.__setattr__(f, "subject", self.subject)
        return self._gen_mod

    def _ensure_gen_counts(self) -> None:
        """算出每个生成族的题量（按阶段权重分配，不超 capacity）。

        注意：不能按「每阶段 target = TARGET / 阶段数」平均切。各阶段的容量
        差异很大（有的阶段只有 3 道，有的有 2 万），平均切会让大容量阶段被
        压到很小、小容量阶段又填不满，总量远低于目标。

        正确做法：按**阶段容量占比**分配总额度，这样总题量能贴近 TARGET，
        且每个族都不超过自己的 capacity。
        """
        mod = self.gen_module()
        if mod is None or self._gen_index:
            return
        from pylearn.bank.genbase import allocate

        fams = list(mod.FAMILIES)
        target = getattr(mod, "TARGET", 20000)
        # 每章至少 300 道：容量分布不均（有的章只有几个族、容量又小）会让
        # 某些章只剩几十道，刷到那里连续几十题同一类，体验很差。
        counts = allocate(fams, target, floor_per_stage=300)
        for f in fams:
            n = counts.get(f.slug, 0)
            if n > 0:
                self._gen_counts[f.slug] = n
                self._gen_index.append((f.slug, n))

    def _family(self, slug: str):
        mod = self.gen_module()
        if mod is None:
            return None
        for f in mod.FAMILIES:
            if f.slug == slug:
                return f
        return None

    def _gen_item(self, slug: str, idx: int) -> dict:
        """按生成族取一道题，组装成与其他题一致的形状。"""
        fam = self._family(slug)
        if fam is None:
            raise BankError(f"{self.subject} 没有生成族 {slug}")
        if idx < 0 or idx >= fam.capacity:
            raise BankError(f"题号越界：{slug}.{idx}（容量 {fam.capacity}）")
        raw = build_item(fam, idx)
        kind = raw.get("type", "choice")
        item = {
            "id": f"{fam.stage}.g_{slug}.{idx}",
            "stage": fam.stage,
            "topic": fam.topic,
            "level": fam.level,
            "prompt": raw["prompt"],
            "type": "choice" if kind == "choice" else "fill_blank",
            "answer": str(raw["answer"]),
            "explain": raw.get("explain", ""),
            "hints": list(raw.get("hints") or []),
            "goal": fam.goal,
            "points": list(fam.points),
            "generated": True,
        }
        if kind == "choice":
            # 选项顺序也要确定性（用题号做种子），否则同一题号每次抽到的选项
            # 顺序不同，看答案时会对不上。
            opts = [str(raw["answer"])] + [str(d) for d in (raw.get("distractors") or [])]
            seeded_opts = seeded(self.subject, f"{slug}.opts", idx)
            seeded_opts.shuffle(opts)
            item["options"] = opts
            item["answer"] = str(opts.index(str(raw["answer"])))
            item["correctText"] = str(raw["answer"])
        else:
            item["accept"] = [str(a) for a in
                              (raw.get("accept") or [raw["answer"]])]
        return item

    # ------------------------------------------------------------------ 数据
    @property
    def path(self) -> Path:
        from pylearn.config import project_root

        return project_root() / "data" / "bank" / f"{self.subject}.json"

    def load(self) -> dict:
        if self._data is None:
            p = self.path
            if not p.is_file():
                raise BankError(f"科目 {self.subject} 的题库文件不存在：{p}")
            try:
                self._data = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise BankError(f"{p.name} 不是合法 JSON：{exc}") from None
            self._validate(self._data)
        return self._data

    def _validate(self, data: dict) -> None:
        """导入时校验，把「JSON 写错了」变成启动时报错而不是运行时 500。"""
        if not isinstance(data, dict) or "entries" not in data:
            raise BankError(f"{self.subject}.json 缺少 entries 数组")
        seen: set[str] = set()
        for i, e in enumerate(data["entries"]):
            where = f"{self.subject}.json 第 {i + 1} 条"
            for key in ("id", "stage", "prompt", "answer", "explain"):
                if key not in e:
                    raise BankError(f"{where} 缺少字段 {key}")
            if e["id"] in seen:
                raise BankError(f"{where} 的 id 重复：{e['id']}")
            seen.add(e["id"])
            if not 1 <= int(e["stage"]) <= len(self.stage_titles):
                raise BankError(f"{where} 的 stage {e['stage']} 越界")
            if e.get("type", "choice") == "choice":
                opts = [e["answer"], *(e.get("distractors") or [])]
                if len(set(opts)) != len(opts):
                    raise BankError(f"{where} 的选项有重复")
                if len(opts) < 3:
                    raise BankError(f"{where} 的选项少于 3 个")

    def entries(self) -> list[dict]:
        return self.load()["entries"]

    # ------------------------------------------------------------------ 统计
    def stages(self) -> list[int]:
        return sorted(self.stage_titles)

    def stage_size(self, stage: int) -> int:
        self._ensure_gen_counts()
        static = sum(1 for e in self.entries() if int(e["stage"]) == stage)
        gen = sum(n for slug, n in self._gen_index
                  if self._family(slug) and self._family(slug).stage == stage)
        return static + gen

    def total(self) -> int:
        self._ensure_gen_counts()
        return len(self.entries()) + sum(n for _s, n in self._gen_index)

    def stage_title(self, stage: int) -> str:
        return self.stage_titles.get(stage, f"第 {stage} 章")

    def topics(self, stage: int) -> list[dict]:
        """该章的主题清单。JSON 条目按 `topic` 聚合，生成族按 `topic` 聚合。"""
        self._ensure_gen_counts()
        groups: dict[str, dict] = {}

        for e in self.entries():
            if int(e["stage"]) != stage:
                continue
            t = e.get("topic", "综合")
            g = groups.setdefault(t, {"count": 0, "goal": e.get("goal", ""),
                                      "points": e.get("points") or []})
            g["count"] += 1

        for slug, n in self._gen_index:
            fam = self._family(slug)
            if fam is None or fam.stage != stage:
                continue
            g = groups.setdefault(fam.topic, {"count": 0, "goal": fam.goal,
                                              "points": fam.points})
            g["count"] += n

        out = []
        for topic, g in groups.items():
            goal, points = self._topic_meta(
                {"goal": g["goal"], "points": g["points"]}, topic)
            out.append({
                "slug": _slug(topic),
                "topic": topic,
                "count": g["count"],
                "goal": goal,
                "points": points,
            })
        return out

    def _topic_meta(self, entry: dict, topic: str) -> tuple[str, list[str]]:
        """主题说明。条目可自带 `topicGoal`/`topicPoints`，否则用条目的 goal/points。"""
        goal = entry.get("topicGoal") or entry.get("goal") or f"掌握「{topic}」相关的概念与命令用法。"
        points = entry.get("topicPoints") or entry.get("points") or [f"理解 {topic} 的核心概念"]
        return goal, list(points)

    # ------------------------------------------------------------------ 取题
    def parse_id(self, qid: str) -> tuple[int, str, int]:
        try:
            head, eid, var = qid.split(".")
            return int(head.lstrip("Cc")), eid, int(var)
        except (ValueError, AttributeError):
            raise BankError(f"题号不合法：{qid}") from None

    def _entry_by_id(self, eid: str) -> dict:
        for e in self.entries():
            if e["id"] == eid:
                return e
        raise BankError(f"{self.subject} 没有条目 {eid}")

    @lru_cache(maxsize=8192)
    def _get_cached(self, qid: str) -> dict:
        stage, eid, var = self.parse_id(qid)
        # 生成题：id 形如 `g_<slug>`
        if eid.startswith("g_"):
            slug = eid[2:]
            item = self._gen_item(slug, var)
            if int(item["stage"]) != stage:
                raise BankError(f"题号 {qid} 的章节与题目不符")
            return item
        entry = self._entry_by_id(eid)
        if int(entry["stage"]) != stage:
            raise BankError(f"题号 {qid} 的章节与条目不符")
        return self._build(entry, var)

    def get(self, qid: str) -> dict:
        return dict(self._get_cached(qid))

    def _build(self, entry: dict, variant: int) -> dict:
        """把一条 entry 组装成题目。`variant` 只影响选项顺序，不改内容。"""
        rng = random.Random(f"{self.subject}|{entry['id']}|{variant}")
        kind = entry.get("type", "choice")
        base = {
            "id": f"{entry['stage']}.{entry['id']}.{variant}",
            "stage": int(entry["stage"]),
            "topic": entry.get("topic", "综合"),
            "level": int(entry.get("level", 2)),
            "prompt": entry["prompt"],
            "explain": entry.get("explain", ""),
            "hints": list(entry.get("hints") or []),
            "goal": entry.get("goal", ""),
            "points": list(entry.get("points") or []),
            "knowledge": entry.get("knowledge", ""),
            "source": entry.get("source", ""),
        }
        if kind == "choice":
            correct = entry["answer"]
            distractors = list(entry.get("distractors") or [])
            opts = [correct] + [d for d in distractors if d != correct]
            rng.shuffle(opts)
            base.update({
                "type": "choice",
                "options": opts,
                "answer": str(opts.index(correct)),
                "correctText": correct,
            })
        elif kind == "multi":
            # 多选题：答案是个列表，全部选中才算对
            base.update({
                "type": "choice",
                "options": list(entry["options"]),
                "answer": str(entry["answerIndex"]),
                "correctText": entry["answer"],
            })
        else:
            base.update({
                "type": "fill_blank",
                "answer": str(entry["answer"]),
                "accept": list(entry.get("accept") or [entry["answer"]]),
            })
        return base

    # ------------------------------------------------------------------ 抽题
    def layout(self, stage: int) -> tuple[tuple[str, int], ...]:
        """该章的 (topic_slug, 条目数)，按字母序稳定输出。"""
        return tuple(sorted(
            (t["slug"], t["count"]) for t in self.topics(stage)
        ))

    def counts(self, stage: int) -> dict[str, int]:
        return dict(self.layout(stage))

    def _ids(self, stage: int) -> list[str]:
        """该章的全部题号（JSON 条目 + 生成题）。"""
        self._ensure_gen_counts()
        out = []
        for e in self.entries():
            if int(e["stage"]) == stage:
                for v in range(len(e.get("variants") or [""])):
                    out.append(f"{stage}.{e['id']}.{v}")
        for slug, n in self._gen_index:
            fam = self._family(slug)
            if fam is None or fam.stage != stage:
                continue
            out.extend(f"{stage}.g_{slug}.{i}" for i in range(n))
        return out

    def _ids_by_topic(self, stage: int, topic: str) -> list[str]:
        """按主题取题号池。"""
        self._ensure_gen_counts()
        out = []
        for e in self.entries():
            if int(e["stage"]) == stage and _slug(e.get("topic", "综合")) == topic:
                for v in range(len(e.get("variants") or [""])):
                    out.append(f"{stage}.{e['id']}.{v}")
        for slug, n in self._gen_index:
            fam = self._family(slug)
            if fam is None or fam.stage != stage:
                continue
            if _slug(fam.topic) != topic:
                continue
            out.extend(f"{stage}.g_{slug}.{i}" for i in range(n))
        return out

    def sample(self, stage: int, n: int, topic: str | None = None,
               seed: int | str | None = None) -> list[dict]:
        rng = random.Random(seed if seed is not None else f"draw|{self.subject}|{stage}|{topic}")
        pool = (self._ids_by_topic(stage, topic) if topic else self._ids(stage))
        if not pool:
            raise BankError(f"{self.subject} 第 {stage} 章没有题目")
        # 池子够大时不放回抽样（避免同一页出现重复题）
        k = min(n, len(pool))
        return [self.get(q) for q in rng.sample(pool, k)]

    def stats(self) -> dict:
        return {
            "total": self.total(),
            "stages": [{"stage": s, "size": self.stage_size(s),
                        "title": self.stage_title(s),
                        "topics": len(self.topics(s))} for s in self.stages()],
        }

    # ------------------------------------------------------------------ 判分
    def to_exercise(self, item: dict) -> Exercise:
        kind = item["type"]
        if kind == "choice":
            return Exercise(
                type="choice", prompt=item["prompt"], answer=str(item["answer"]),
                options=list(item.get("options") or []), score=5,
                hints=list(item.get("hints") or []), explain=item.get("explain", ""),
            )
        return Exercise(
            type="fill_blank", prompt=item["prompt"], answer=str(item["answer"]),
            score=5, hints=list(item.get("hints") or []), explain=item.get("explain", ""),
        )


def _slug(text: str) -> str:
    """把主题名转成题号里能用的 slug。

    中文主题转拼音不现实（要装第三方库，手机上还会拖慢启动），所以直接用
    md5 前 8 位 —— 稳定、无碰撞风险、不含特殊字符。可读性靠 topics() 里的
    `topic` 字段，题号只是内部标识。
    """
    import hashlib

    return hashlib.md5(text.encode("utf-8")).hexdigest()[:8]


def grade_concept(item: dict, answer: str) -> dict:
    """概念题判分。与 grader.grade 分开的理由：

    `grader.grade` 是给「要跑代码、比对 stdout」的题用的；概念题只需要比字符串。
    把概念题塞进 grader 会逼它处理一堆 `expected_stdout` 为空的用例，而
    grader 对空 stdout 是**跳过比对**的 —— 那等于每道概念题都判对。
    """
    kind = item["type"]
    if kind == "choice":
        try:
            got = int(str(answer).strip())
        except (TypeError, ValueError):
            return {"ok": False, "message": "请选择一个选项", "answer": item["answer"]}
        want = int(str(item["answer"]))
        ok = got == want
        msg = "正确" if ok else f"不对，正确答案是：{item.get('correctText', '')}"
        return {"ok": ok, "message": msg, "explain": item.get("explain", "")}

    # 填空题：归一化后比，接受多个等价答案
    def norm(s: str) -> str:
        return "".join(str(s).lower().split())

    got = norm(answer)
    accepts = [norm(a) for a in item.get("accept") or [item["answer"]]]
    ok = got in accepts
    return {
        "ok": ok,
        "message": "正确" if ok else f"不对，参考答案：{item['answer']}",
        "explain": item.get("explain", ""),
    }


def run_code_unused(code: str) -> str:  # pragma: no cover - 占位，避免误导入
    """保留导入位：概念题不执行代码，但模块加载路径与其他科目一致。"""
    return run_code(code)
