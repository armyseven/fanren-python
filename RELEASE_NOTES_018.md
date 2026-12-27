# 0.1.8 — 在线教程补全 + 代码高亮修复

> 发布：2026-12-27 ｜ 作者：armyseven ｜ MIT
> 上一版：0.1.7（已归档到 `dist/archive/`）

---

## 用户报的三个问题

| # | 问题 | 根因 | 修法 |
|---|---|---|---|
| 1 | 菜鸟内容不太全 | 只抓了正文，没抓左侧章节目录 —— 一个教程 30~80 篇子页，看完一篇就断线 | 新增 `extract_toc()`，正文页顶部加可折叠目录 |
| 2 | Java 等语言代码错乱 | ① 代码块缺 `white-space: pre`，换行全丢、token 中间硬断；② 高亮 CSS 权重不够，全被刷成灰白 | ① 改 `pre` + 横向滚动 + 滑动提示；② 高亮规则加父容器前缀 |
| 3 | 鸟哥内容变成 `...` | 目录是表格，第二列描述里也有链接（文字是 `.....`），被一起抓进来了 | `:first-child` 真的生效，只取每行第一列 |

---

## 修复 1：菜鸟内容补全

**问题**：之前只看得到当前这一篇。菜鸟的 Python 3 教程有 82 篇子页，
Java 有 57 篇，MySQL 有 41 篇 —— 用户看完一篇就不知道还能去哪。

**修法**：抓 `div#leftcolumn`（菜鸟的左侧目录），渲染成正文页顶部的
**可折叠目录卡片**：

```
📑 Python 3 教程                    82 篇  ⌄
─────────────────────────────────────
Python3 教程          ← 当前页，蓝色高亮 + 左侧蓝条
Python3 简介
Python3 环境搭建
Python3 基础语法
...
```

- 默认收起（手机上正文优先），点一下展开
- 展开后 `max-height: 52vh` 可滚动，不会把正文顶下去
- 当前页高亮（`is-current`）
- 用原生 `<details>/<summary>`，不写 JS

**实测目录数**：Python 82、Java 57、MySQL 41、Pandas 54、jQuery UI 54、
LangChain 43、Docker 32、Linux 32、Ollama 29、OpenCV 31、Electron 21、
Next.js 11、Web Service 6。

随机抽 8 篇验证全部能打开。

---

## 修复 2：代码块错乱 + 高亮失效

### 2a. 换行全丢

**症状**：`public static void main(String[] args) {` 显示成
`public static void main(String[] a` / `rgs) {` —— 在 token 中间硬断。

**根因**：菜鸟的代码块是 `<div class="example_code">` 里塞一大串 `<span>`，
缺 `white-space: pre` 时会被当普通文本流式排列。

**修法**：`white-space: pre` + `overflow-x: auto` + `tab-size: 4`。

**为什么不用 `pre-wrap`**：试过，`System.out.println("Hello World")` 会在
字符串中间折成 `"Hello` / `World")`，读者会以为字符串里有换行。
横向滚动虽然要滑一下，但代码语义不被破坏 —— 这是 GitHub / MDN 的移动端做法。

**可发现性**：手机上横向滚动几乎没人发现。加了：
- 右侧渐变遮罩（暗示右边还有内容）
- 底部提示文字「← 可左右滑动查看完整代码 →」
- 原生滚动条

### 2b. 高亮完全失效

**症状**：代码有 `<span class="hl-reserved">`，类名也对，但**颜色全是灰白**。

**根因**：**CSS 选择器权重**。`div.example_code span`（类 1 + 标签 2）
比 `.hl-reserved`（类 1）**更具体**，把所有高亮统一刷成了 `#ABB2BF`。

**修法**：每条高亮规则都带父容器 —— `div.example_code .hl-reserved`。

顺带把菜鸟原本的浅色主题配色（`.hl-reserved { color: Green }`、
`.hl-comment { color: #a50 }`）换成 One Dark：

| 类 | 颜色 | 用途 |
|---|---|---|
| `.hl-reserved` | `#C678DD` + 700 | 关键字（public/class/static） |
| `.hl-types` | `#E5C07B` + 600 | 类型（void/String） |
| `.hl-string` | `#98C379` | 字符串 |
| `.hl-comment` | `#7F848E` 斜体 | 注释 |
| `.hl-identifier` | `#61AFEF` | 标识符/函数名 |
| `.hl-number` | `#D19A66` + 600 | 数字 |

关键字加粗 —— 手机上 14px 单色代码很难扫读，粗体是唯一不靠颜色
也能区分关键字的手段。

---

## 修复 3：鸟哥目录的 `.....`

**症状**：目录里出现一条只有 `.....` 的条目，点和正常章节一样能跳转。

**根因**：鸟哥的目录是**表格**，每行两列：
- 第一列 `<td>` —— 章节名（要的）
- 第二列 `<td>` —— 章节描述，里面也有指向同一章的链接，但文字是 `.....`

之前的 `_all_by_selector(html, "td:first-child")` 把 `:first-child` 当普通
标签处理了，实际返回**所有** `td` —— 第二列混了进来。

**修法**：真的按「每行第一个 td」取 —— 找到 `<tr>` 起点，检查这段区间内
有没有出现过 `<td>`，有就跳过。

修完：vbird 目录 79 → 78 条，`.....` 消失。

---

## 测试

```
296 passed in 48.52s
```

`tests/test_webproxy.py` 从 59 项增到 **81 项**，新增：

- `TestExtractToc`（8 项）—— 相对链接解析、过滤 javascript/外链、去重、取标题
- `TestAllBySelector`（4 项）—— `:first-child` 真的只取第一列
- `TestCodeBlockCss`（5 项）—— `white-space: pre`、高亮规则带父容器、滑动提示
- `TestWrapToc`（5 项）—— 目录渲染、当前页高亮、query 不影响匹配、标签转义

其中 `TestCodeBlockCss.test_highlight_rules_scoped` 是**权重回归测试** ——
把这次的坑写死，防止以后有人把 `div.example_code` 前缀删掉。

---

## 真机验证（emulator-5554, API 35）

| 项 | 结果 |
|---|---|
| 菜鸟目录 | ✅ 152 篇 |
| 正文页目录卡片 | ✅ 显示「📑 OpenCV 教程 · 31 篇」，可展开 |
| 目录展开 | ✅ 章节列表正常，当前页蓝色高亮 + 左侧蓝条 |
| 代码高亮 | ✅ 关键字紫、字符串绿、注释灰斜体、类型黄 |
| 代码换行 | ✅ 缩进正常，长行横向滚动 |
| 滑动提示 | ✅ 「← 可左右滑动查看完整代码 →」 |
| 鸟哥目录 | ✅ 78 条，`.....` 已消失 |

---

## 已知限制

1. 代码块长行要横向滚动（有意为之，避免字符串被折行）
2. 原站的交互式演示（「运行实例」按钮）不工作 —— 那些是 `javascript:` 链接
3. 菜鸟没有 K8s 教程（站内只有 Docker / Linux）

---

## 构建

```bash
export JAVA_HOME=$(ls -d ~/.local/share/mise/installs/java/17*/ | head -1)
export PATH="$HOME/.local/share/mise/installs/python/3.12.16/bin:$JAVA_HOME/bin:$PATH"
export ANDROID_HOME="$HOME/Library/Caches/org.beeware.briefcase/tools/android_sdk"
bash build_apk.sh
```

产物：`dist/PyLearn-0.1.8-arm64-v8a-debug.apk`
