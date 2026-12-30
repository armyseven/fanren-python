# 0.2.9 — 修复打卡页三处显示问题

> 用户反馈：**打卡页有遮挡、字显示不完整**。这一版专门修它。

---

## 1. 现象

| # | 现象 |
|---|---|
| 1 | 「月度趋势」卡片里 **「579分钟12月」三样挤成一坨**，下面还叠出一行 `579 0` |
| 2 | 折线末端的数据点和「12月」标签**顶到卡片右边缘被裁** |
| 3 | 底部悬浮 Tab 栏**遮住「学习数据」区** |

## 2. 根因

**核心问题：`.chart-value-unit`（「分钟」）和 `.chart-value-month`（「12月」）在 CSS 里从未定义过。**

模板里写了这两个 class，但样式一直没加。结果它们继承 `.chart-value` 的 `34px / 700` —— 「分钟」「12月」和大数字一样大，全挤在一起。

再叠加第二条：`.chart-value` 用了 `height: 34px; overflow: hidden`，把这两个标签**裁掉只剩上半截**。用户截图里看到的 `579 0` 就是被裁的残影。

## 3. 修法

| 项 | 改前 | 改后 |
|---|---|---|
| `.chart-value` `overflow` | `hidden`（裁切） | **`visible`** |
| `.chart-value` 高度 | `34px` 写死 | 43px 自适应 |
| `.chart-value` `gap` | `2px` | `8px` |
| `.chart-value` `line-height` | `1` | `1.2`，并允许 `flex-wrap` |
| 「分钟」字号 | 34px（继承） | **16px**，次色 |
| 「12月」字号 | 34px（继承） | **18px**，强调色 |
| 折线右缘 | 无留白 | `.chart-scroll` `padding-right: 32px` |
| 学习数据区 | 无间距 | `.stat-row` `margin-bottom: 8px` |

## 4. 实测验证

| 检查项 | 结果 |
|---|---|
| `overflow` | `visible` ✅ |
| 容器高度 | 34px → **43px**（自适应） ✅ |
| 「分钟」字号 / 颜色 | `16px` / `rgb(198,186,219)` ✅ |
| 「12月」字号 / 颜色 | `18px` / `rgb(255,158,87)` ✅ |
| 三者横向位置 | 数字止于 62px → 单位 107px，**全在卡片内** ✅ |
| 折线 `padding-right` | `32px` ✅ |
| `.stat-row` `margin-bottom` | `8px` ✅ |

- `uv run pytest -q` **413 项全过**
- CSS 花括号配平

---

**APK**：`dist/PyLearn-0.2.9-arm64-v8a-debug.apk`

| 项 | 值 |
|---|---|
| 字节数 | 32,693,586 |
| MD5 | `bb421397b13227fcb61e6a4690630350` |
| versionCode / versionName | 20900 / 0.2.9 |
| BUILD_ID | `0.2.9-20261230103126` |

**包内校验**（解包 `app.imy` 逐项确认）：

| 检查项 | 结果 |
|---|---|
| `.chart-value-unit` 已定义 | ✅ |
| `.chart-value-month` 已定义 | ✅ |
| `.chart-value` `overflow: visible` | ✅ |
| `.chart-value` `gap: var(--sp-2)`（8px） | ✅ |
| `.chart-scroll` `padding-right` | ✅ |
| `.stat-row` `margin-bottom` | ✅ |
