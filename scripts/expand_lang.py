#!/usr/bin/env python3
"""把 11 类语言语料从 2000 条扩到 4000 条（供「每类 100 课」使用）。

## 为什么要扩

`langbase.py` 的常量是 `LESSONS_PER_CATEGORY = 50`、`ITEMS_PER_LESSON = 40`，
也就是每类需要 `50 × 40 = 2000` 条真实条目。改成 100 课后需要 **4000 条**。
课数不能靠复述凑 —— 每课的 40 条必须是互不重复的真实词条，
否则同一课里会出现同一条目被问两次。

## 数据来源（全部真实开源词库，不编造）

| 类别 | 源 | 可用量 |
|---|---|---|
| en_abroad / en_conversation / en_ielts / en_programming | ECDICT `ecdict.csv` | 77 万条 |
| zh_idiom | chinese-xinhua `idiom.json` | 30,895 条成语 |
| zh_four_char | 同上，按四字过滤 | ~2 万 |
| zh_common | chinese-xinhua `word.json` | 16,142 汉字/词 |
| zh_proverb | 增广贤文 + 谚语集（见 `proverb_source()`） | 见该函数 |
| zh_poetry | chinese-poetry 全唐诗 | 见 `poetry_source()` |
| ja_abroad / ko_abroad | 维基词典抽取（见 `wiktext_source()`） | 见该函数 |

## 用法

```bash
python scripts/expand_lang.py --raw /tmp/langraw --out data/lang
```

`--raw` 放离线下载的原始文件（`ecdict.csv` / `idiom.json` / `word.json` /
`tang*.json`）。缺哪个源，对应类别就保持原样并在报告里标注。

## 纪律

- **保留原 2000 条不动**，只追加新条目，避免已有题目变化。
- 每类最终**恰好 4000 条**，按词形去重（与已有条目也不重复）。
- 源不够 4000 时**不编造**，按实际条数写入并在报告里说明，
  让调用方知道该类别的真实上限。
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

TARGET = 4000          # 每类目标条数（= 100 课 × 40 条）
EXISTING = 2000        # 原条目数


# ------------------------------------------------------------------ 英语
def english_source(raw: Path):
    """ECDICT → `{w, p, t, pos}`。

    ECDICT 的字段：`word, phonetic, definition, translation, pos, collins,
    oxford, tag, bnc, frq, exchange, detail, audio`。

    - `w` = word
    - `p` = phonetic（可能为空，如专有名词）
    - `t` = translation 的首个释义（多义用换行分隔，取第一行并截断）
    - `pos` = 从 translation 的行首标记（`n.` / `v.` / `a.` ...）推断，
      没有标记就用 `pos` 字段的首个词
    """
    path = raw / "ecdict.csv"
    if not path.exists():
        return []
    csv.field_size_limit(10 ** 7)
    out = []
    # ⚠️ 两个去重键，缺一不可：
    # ① 小写词形 —— `american`/`American`、`arab`/`Arab` 是同一词的两条记录；
    # ② 音标 —— `abridgement`/`abridgment`、`adjuster`/`adjustor`、
    #    `adviser`/`advisor` 这类**异形同词/真同音词**音标完全相同。
    # 不去重的话，音标题（「音标 X 对应的释义是？」）题干会重复。
    seen_lower: set[str] = set()
    seen_phonetic: set[str] = set()
    with path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            w = (row.get("word") or "").strip()
            if not w or not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{0,30}", w):
                continue
            # ⚠️ 跳过全大写缩写（AID/FAQ/USA 这类）。ECDICT 里同一概念
            # 常以「aid」和「AID」两条并存，两者音标、词性、释义几乎相同，
            # 会导致题干重复（「音标 /eid/、首字母 A、共 3 个字母」×2）。
            # 保留首字母大写的人名/地名（London），只挡全大写的缩写。
            if w.isupper() and len(w) > 1:
                continue
            wl = w.lower()
            if wl in seen_lower:
                continue
            p_raw = (row.get("phonetic") or "").strip()
            # 有音标的才按音标去重（空音标不参与，否则所有无音标词互相挤掉）
            if p_raw and p_raw in seen_phonetic:
                continue
            seen_lower.add(wl)
            if p_raw:
                seen_phonetic.add(p_raw)
            # 只要常见词（有 collins/oxford 标记或出现频次），跳过生僻专名
            try:
                frq = float(row.get("frq") or 0)
            except ValueError:
                frq = 0
            common = frq > 0 or row.get("collins") not in ("", "0", None) \
                or row.get("oxford") not in ("", "0", None)
            if not common:
                continue
            p = (row.get("phonetic") or "").strip()
            tr = (row.get("translation") or "").strip()
            if not tr:
                continue
            # ⚠️ 不许音标为空就跳过 —— ECDICT 里大量常用词的 phonetic 是空的
            # （专有名词、缩写、新词），跳了会损失语料。
            # 题库只在 `stem.get("p")` 有值时才显示音标，空着不影响出题。
            # ⚠️ translation 里可能有多行（`n. xxx\n[化] xxx`），
            # 只取第一行，并清掉 `[化]` 这类学科标注和残留换行。
            first = tr.replace("\r", "\n").split("\n")[0].strip()
            first = re.sub(r"^\d+\.\s*", "", first)
            first = re.sub(r"\[[^\]]{1,8}\]", "", first).strip()
            first = re.sub(r"\s+", " ", first)
            if len(first) > 60:
                first = first[:57] + "..."
            pos = ""
            m = re.match(r"^([a-z]+\.)\s", tr)
            if m and m.group(1) in POS_SET:
                pos = m.group(1)
            else:
                for cand in (row.get("pos") or "").replace("/", " ").split():
                    if cand in POS_SET:
                        pos = cand
                        break
            if not pos:
                pos = "n."
            out.append({"w": w, "p": p, "t": first, "pos": pos})
    return out


POS_SET = {"n.", "v.", "a.", "ad.", "adv.", "prep.", "pron.", "conj.", "aux.",
           "vt.", "vi.", "num.", "int.", "art.", "abbr."}


# ------------------------------------------------------------------ 中文
def idiom_source(raw: Path, four_char_only: bool = False):
    """chinese-xinhua 成语 → `{w, t, p, c}`。

    `four_char_only=True` 时只要正好四字的成语（给 `zh_four_char` 用），
    避免和 `zh_idiom` 完全同源。
    """
    path = raw / "idiom.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for it in data:
        w = (it.get("word") or "").strip()
        if not w:
            continue
        if four_char_only and len(w) != 4:
            continue
        if not re.fullmatch(r"[\u4e00-\u9fff]{2,8}", w):
            continue
        out.append({
            "w": w,
            "t": (it.get("explanation") or "").strip(),
            "p": (it.get("pinyin") or "").strip(),
            "c": (it.get("derivation") or "").strip(),
        })
    return out


def hanzi_source(raw: Path):
    """chinese-xinhua 汉字 → `{w, t, p, c}`（常用字/词）。"""
    path = raw / "word.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for it in data:
        w = (it.get("word") or "").strip()
        if not w or not re.fullmatch(r"[\u4e00-\u9fff]{1,2}", w):
            continue
        exp = (it.get("explanation") or "").strip()
        if not exp:
            continue
        more = it.get("more") or {}
        out.append({
            "w": w,
            "t": exp,
            "p": (it.get("pinyin") or "").strip(),
            "c": (more.get("cibs") or "") if isinstance(more, dict) else "",
        })
    return out


# ------------------------------------------------------------------ 诗词
def poetry_source(raw: Path):
    """chinese-poetry 全唐诗分片 → `{t, a, l}`。

    只取**正好 2 句以上**、且每句 5 或 7 字的诗（近体诗），
    因为题库的 slot 0-7 依赖 `lines[0..7]` 共 8 句 —— 句子太少会 IndexError。
    所以过滤条件：`len(l) >= 8`（凑满 8 句供前 4 组上下句题用）。
    """
    out = []
    for p in sorted(raw.glob("tang*.json")) + sorted(raw.glob("song*.json")):
        for it in json.loads(p.read_text(encoding="utf-8")):
            title = (it.get("title") or "").strip()
            author = (it.get("author") or "").strip()
            lines = [x.strip() for x in (it.get("paragraphs") or [])
                     if x and x.strip()]
            # 去掉「（某某）」这类注释行
            lines = [x for x in lines
                     if not re.match(r"^[（(].*[）)]$", x)]
            if not title or not author or len(lines) < 8:
                continue
            # 每句 5 或 7 字（近体诗），允许带标点
            clean = [re.sub(r"[，。、；：？！]", "", x) for x in lines]
            if not all(len(c) in (5, 7) for c in clean[:8]):
                continue
            out.append({"t": title, "a": author, "l": lines[:8]})
    return out


# ------------------------------------------------------------------ 谚语
def proverb_source(raw: Path):
    """增广贤文 + 论语/孟子/诗经名句 → `{w, t, p, c}`（上句/下句）。

    增广贤文是成对的句子（上句/下句），正好匹配题库的「上句 → 下句」问法。
    这里从原始文本抽取对句；没有文本文件时就返回空，让报告标注。
    """
    out = []
    for name in ("zengguangxianwen.txt", "proverbs.txt"):
        p = raw / name
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip().replace("，", "|").replace("。", "")
            if "|" not in line:
                continue
            a, b = line.split("|", 1)
            a, b = a.strip(), b.strip()
            if not a or not b or len(a) > 20 or len(b) > 20:
                continue
            out.append({"w": a, "t": b, "p": "", "c": name})
    return out


# ------------------------------------------------------------------ 日/韩
def wiktext_source(raw: Path, lang: str):
    """日/韩语 → `{w, t, p, c}`。

    源是维基词典的 JSON 抽取（`ja.json` / `ko.json`），
    每条形如 `{"word": "...", "gloss": "...", "reading": "..."}`。
    """
    p = raw / f"{lang}.json"
    if not p.exists():
        return []
    out = []
    for it in json.loads(p.read_text(encoding="utf-8")):
        w = (it.get("word") or "").strip()
        g = (it.get("gloss") or "").strip()
        if not w or not g:
            continue
        out.append({
            "w": w,
            "t": g,
            "p": (it.get("reading") or "").strip(),
            "c": (it.get("pos") or "").strip(),
        })
    return out


# ------------------------------------------------------------------ 主流程
CATEGORY_SOURCES = {
    "zh_idiom":      lambda raw: idiom_source(raw, four_char_only=False),
    "zh_four_char":  lambda raw: idiom_source(raw, four_char_only=True),
    "zh_common":     hanzi_source,
    "zh_proverb":    proverb_source,
    "zh_poetry":     poetry_source,
    "ja_abroad":     lambda raw: wiktext_source(raw, "ja"),
    "ko_abroad":     lambda raw: wiktext_source(raw, "ko"),
}
for _en in ("en_abroad", "en_conversation", "en_ielts", "en_programming"):
    CATEGORY_SOURCES[_en] = english_source


#: 释义是这些值的一律当垃圾丢弃
_PLACEHOLDER_T = {"?", "？", "-", "—", "无", "None", "null", "N/A", "n/a", "...", "…"}


def _normalize(items: list[dict], dedupe_by_t: bool = True) -> list[dict]:
    """规范化条目：清换行/学科标注，并按释义去重。

    ## 为什么必须做

    1. **换行**：ECDICT 的 `translation` 常是 `n. 肾上腺素\n 肾上腺素`，
       直接用会让题干里出现换行符（界面上一行断成两截，很难看）。
    2. **学科标注**：`[化]`、`[机]` 这类前缀对学习者没用，还会让同一个词
       的不同记录看起来不像同一个释义，从而漏过去重。
    3. **按释义去重**：`adrenalin`/`adrenaline`、`aeroplane`/`airplane`、
       `afterward`/`afterwards` 是同一词的异形，释义相同。留着的话，
       「「X」对应的英语单词是？」会出现两个正确答案 —— 判分对不上。
    """
    out, seen_t, seen_w = [], set(), set()
    for it in items:
        t = re.sub(r"\s*\n\s*", "; ", str(it.get("t", "")))
        t = re.sub(r"\[[^\]]{1,8}\]", "", t)      # [化] / [机] 等学科标注
        t = re.sub(r"\s+", " ", t).strip()
        w = str(it.get("w") or it.get("t") or "")
        # ⚠️ 丢掉释义是占位符的条目。chinese-xinhua 里少量生僻字
        # （鉡/鏪/黐/絒…）的 explanation 就是 `"?"`，直接收进来会生成
        # 「「?」对应的词语是？」这种题干，而且 9 条同样释义必然重复。
        if not t or t in _PLACEHOLDER_T:
            continue
        if dedupe_by_t:
            # 英语/成语：释义必须唯一（异形同词如 adrenalin/adrenaline
            # 若留着，同一道题会有两个正确答案）
            if t in seen_t:
                continue
            seen_t.add(t)
        else:
            # 汉字：**不能**按释义去重。不同汉字本来就常常同义
            # （「流」和「满足」都可能有近似解释），按释义去重会误杀。
            # 汉字的唯一键是字本身。
            if w in seen_w:
                continue
            seen_w.add(w)
        it["t"] = t
        out.append(it)
    return out


def expand(out_dir: Path, raw: Path, report: list) -> None:
    for cat_key, fn in sorted(CATEGORY_SOURCES.items()):
        path = out_dir / f"{cat_key}.json"
        if not path.exists():
            report.append((cat_key, "缺文件", 0, 0))
            continue
        items = json.loads(path.read_text(encoding="utf-8"))
        # ⚠️ 先规范化**已有条目**再判断够不够：
        # ECDICT 的原始 translation 里有换行（`n. xxx\n 节`）和学科标注
        # （`[化]`），不清掉的话，题干里会出现「「n. 肾上腺素\n 肾上腺素」
        # 对应的单词是？」这种带换行的丑题干，而且两条异形同词
        # （adrenalin/adrenaline）会因为释义不同而重复出题。
        items = _normalize(items, dedupe_by_t=(cat_key != "zh_common"))
        before = len(items)
        if before >= TARGET:
            report.append((cat_key, "已达标", before, 0))
            continue

        # 已用词形集合（跨字段兼容：英语用 w，诗词用 t）。
        # ⚠️ 用小写化后的键 —— `American` 和 `american` 对英语是同一个词，
        # 只按原样比较会漏掉，导致题干撞车。
        def ident(x):
            return (x.get("w") or x.get("t") or "").lower()

        # 新增条目也走同一套规范化：清换行、去学科标注，
        # 并且**按规范化后的释义**去重（否则 adrenalin/adrenaline 会漏掉）
        seen_t = {x["t"] for x in items}
        seen = {ident(x) for x in items}
        # ⚠️ 音标也要排除 —— 原 2000 条里可能已有同音词，
        # 新词条与它们同音同样会撞题干（`t` 相同或不同都会重复题干模式）。
        seen_phon = {x.get("p") for x in items if x.get("p")}
        pool = fn(raw)

        added = 0
        for it in pool:
            if len(items) >= TARGET:
                break
            k = ident(it)
            if not k or k in seen or not it.get("t"):
                continue
            # 规范化候选条目（与 _normalize 同一套规则）
            t = re.sub(r"\s*\n\s*", "; ", str(it.get("t", "")))
            t = re.sub(r"\[[^\]]{1,8}\]", "", t)
            t = re.sub(r"\s+", " ", t).strip()
            if not t or t in _PLACEHOLDER_T:
                continue
            # 汉字类按字去重（不同汉字可同义），其余类按释义去重
            if cat_key != "zh_common" and t in seen_t:
                continue
            it["t"] = t
            # ⚠️ 汉字**不能**按拼音去重 —— 同音字是汉语的基本现象
            # （「一/衣/医/依」都读 yī），按拼音去重会把绝大部分字砍掉。
            # 拼音去重只对英语（同音词撞题干）有意义。
            if cat_key == "zh_common":
                seen_t.add(t)
                items.append(it)
                seen.add(k)
                added += 1
                continue
            ip = it.get("p") or ""
            if ip and ip in seen_phon:
                continue
            if ip:
                seen_phon.add(ip)
            seen_t.add(t)
            items.append(it)
            seen.add(k)
            added += 1

        path.write_text(json.dumps(items, ensure_ascii=False, indent=0),
                        encoding="utf-8")
        status = "达标" if len(items) >= TARGET else "源不足"
        report.append((cat_key, status, before, len(items) - before))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/lang", help="语料目录")
    ap.add_argument("--raw", default="/tmp/langraw", help="原始词库目录")
    args = ap.parse_args()

    out_dir = Path(args.out)
    raw = Path(args.raw)
    report: list = []
    expand(out_dir, raw, report)

    print(f"{'类别':<18}{'状态':<10}{'原有':>6}{'新增':>8}{'现在':>8}")
    print("-" * 52)
    for cat, status, before, added in report:
        print(f"{cat:<18}{status:<10}{before:>6}{added:>8}{before + added:>8}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
