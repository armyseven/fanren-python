# 词库数据来源与许可

App 内置的语言学习题库基于以下开源语料清洗生成，所有词条、诗词、成语与释义均来自真实语料，不虚构内容。
App 自身代码仍是 MIT License，与各数据文件的许可分别标注。

## 英语（MIT）

| 类别 | 文件 | 来源 | 许可 |
|---|---|---|---|
| 交流英语 | `data/lang/en_conversation.json` | [ECDICT](https://github.com/skywind3000/ECDICT) 核心 2 万词子集（经 FluentRead 整理） | MIT |
| 编程英语 | `data/lang/en_programming.json` | ECDICT `ecdict.csv` 中带 `[计]` 计算机术语标签的词条 | MIT |
| 雅思英语 | `data/lang/en_ielts.json` | ECDICT `tag` 含 `ielts` 的词条 | MIT |
| 出国英语 | `data/lang/en_abroad.json` | ECDICT `tag` 含 `toefl` / `gre` 的词条 | MIT |

ECDICT：MIT License，Copyright (c) 2016 Linwei（skywind3000）。
处理：保留英文词形、音标、词性与中文首义项；对词形、释义、音标分别去重，避免答案歧义；
编程英语取首条 `[计]` 义项；四个类别之间不复用词形。

## 韩语（CC BY-SA 4.0）

- **类别**：出国韩语 `data/lang/ko_abroad.json`
- **来源**：[wordcam-dict](https://github.com/hiio420pr/wordcam-dict) 的 `data/zh-ko.senses.tsv`，由 [Wiktextract](https://github.com/tatuylonen/wiktextract) 从 [kaikki.org](https://kaikki.org) 的 Wiktionary 机器可读转储提取
- **作者**：hiio（改编）；English Wiktionary、韩语 Wiktionary 及各语种 Wiktionary 贡献者（原始语料）
- **许可**：Creative Commons Attribution-ShareAlike 4.0 International（CC BY-SA 4.0），全文见上游 `LICENSE.txt`；原始语料取自 English Wiktionary 等，同为 CC BY-SA 4.0
- **处理**：取中文 headword 与首个韩语词义组成词条，繁体转简体，对韩语词形与中文词形分别去重
- **衍生数据**：`ko_abroad.json` 是对上游数据的改编，按 CC BY-SA 4.0 以**相同许可**共享；署名与修改说明保留在本文件与 App「我的 → 关于」页

## 日语（Unlicense / 公有领域）

- **类别**：出国日语 `data/lang/ja_abroad.json`
- **来源**：[Japanese-Chinese-thesaurus](https://github.com/lxl66566/Japanese-Chinese-thesaurus) `final.json`（12,716 条中日词典条目）
- **许可**：Unlicense（公有领域贡献）
- **处理**：取日语词形/句型与中文解释的首句，繁体转简体，对词形与解释分别去重

## 汉语（MIT）

| 类别 | 文件 | 来源 | 许可 |
|---|---|---|---|
| 古诗词 | `data/lang/zh_poetry.json` | [chinese-poetry](https://github.com/chinese-poetry/chinese-poetry) 全唐诗 | MIT |
| 常用词 | `data/lang/zh_common.json` | [chinese-xinhua](https://github.com/pwxcoo/chinese-xinhua) `data/ci.json` | MIT |
| 成语 | `data/lang/zh_idiom.json` | chinese-xinhua `data/idiom.json` | MIT |
| 四字成语 | `data/lang/zh_four_char.json` | chinese-xinhua `data/idiom.json` 中四字条目 | MIT |
| 谚语 · 歇后语 | `data/lang/zh_proverb.json` | chinese-poetry 蒙学《增广贤文》+ chinese-xinhua `data/xiehouyu.json` | MIT |

处理：用 OpenCC `t2s` 将繁体转为简体；筛除含 `□` 缺字的语料；
对标题、首句、全部半句、词形与释义分别去重，保证补全题与选择题答案唯一；
成语与四字成语取自同一词库但**互不重叠**，避免两类题目重复。

## 题库规模

课数按各类真实条目数反推（`lessons = min(100, 条目数 // 40)`）：

| 类别 | 条目数 | 课数 | 题量 |
|---|---|---|---|
| 英语 4 类（交流/编程/雅思/出国） | 各 4000 | 各 100 | 各 20 万 |
| 常用词 / 成语 / 四字成语 | 各 4000 | 各 100 | 各 20 万 |
| 古诗词 / 谚语 / 日语 / 韩语 | 各 2000 | 各 50 | 各 10 万 |

合计 **900 课 / 180 万道题**，全部由语言题库引擎按题号确定性枚举生成，
不预生成百万条索引。每课 40 条真实条目 × 50 个题型槽 = 2000 题。
