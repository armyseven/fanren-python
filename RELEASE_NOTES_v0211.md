# 0.2.11 — 折线图气泡改为点内嵌（彻底修好）

> 用户反馈：**0.2.10 还是没修好，「579 下面的小字」压着数字、折线气泡看不到**。
> 这一版换了完全不同的方案，并跑了 7 场景压力测试。

---

## 1. 「579 下面的小字」是什么

**y 轴标尺** —— 标出折线图的最大值（579）和最小值（0）。

它压在数字上，是因为 `.chart-yscale { top: 34px }` 是相对**卡片顶部**算的，而折线区在大数字下方约 60px。差 30px，正好落进数字区。

**修法**：把 `.chart-yscale` 和 `.chart-scroll` 包进同一个 `.chart-body` 定位容器，标尺 `top:0` 直接对齐折线区顶部 —— 不再依赖任何魔法数字。

## 2. 折线气泡为什么一直看不到

0.2.10 / 0.2.11 前两版都在**算坐标**，但算不对：

| 元素 | 宽度 | 说明 |
|---|---|---|
| `.chart-wrap`（卡片） | 358px | |
| `.chart-body`（tip 的定位基准） | 324px | |
| `.chart-canvas`（折线画布，可横滑） | **984px** | 被拉宽做横向滚动 |
| `.chart-point`（数据点） | 28px | 挂在 canvas 里 |

tooltip 在 `.chart-body`，数据点在 `.chart-canvas`。两套定位上下文换算时，JS 写入的 `left` **恒为 644px**，而 body 只有 324px —— 气泡飞出卡片 320px，被 `overflow:hidden` 裁掉。

实测 clamp 算出来是 283，写入的却是 644。加日志、换基准、删回退分支都没用 —— 坐标系根本对不上。

**新方案：零坐标计算。** tooltip 内嵌进每个 `.chart-point`，点加 `position:relative`，气泡用 `left:50% / bottom:100%` 纯 CSS 相对点定位 —— 天然跟着点走。

## 3. 改动清单

| 文件 | 改动 |
|---|---|
| `checkin.html` | tooltip 从全局单例改为**每个点内嵌**；加 `is-first` / `is-last` 修饰类 |
| `motion.js` | 删掉 `tip.style.left/top` 的全部计算逻辑，只切换 `is-shown` |
| `app.css` | `.chart-tip` 改相对点定位；首尾两点内收防出血；`.chart-body` 作定位容器 |
| `test_checkin.py` | 适配修饰类；新增 5 条防回归测试 |

## 4. 压力测试（7 场景）

| 场景 | 气泡在卡片内 | 可见 | y 轴不重叠 |
|---|---|---|---|
| 320px 极窄 | ✅ | ✅ | ✅ |
| 360px | ✅ | ✅ | ✅ |
| 390px | ✅ | ✅ | ✅ |
| 414px | ✅ | ✅ | ✅ |
| 430px | ✅ | ✅ | ✅ |
| 390px + 20px 字号 | ✅ | ✅ | ✅ |
| 390px + 13px 字号 | ✅ | ✅ | ✅ |

**视觉确认**：气泡「12月 · 0」完整显示在数据点上方，未被裁切；y 轴刻度 1 / 0 在折线图左侧。

## 5. 新增防回归测试（5 条）

这类问题反复出现三次，值得锁死：

| 测试 | 锁住什么 |
|---|---|
| `test_chart_tooltip_embedded_in_point` | tooltip 必须内嵌在点里，不能再有全局单例 |
| `test_chart_tooltip_has_first_last_markers` | 首尾必须有 `is-first` / `is-last` |
| `test_chart_yscale_css_defined` | y 轴标尺三件套必须有 CSS 且为 absolute |
| `test_chart_value_unit_and_month_have_css` | 「分钟」「12月」必须有独立字号 |
| `test_chart_value_not_overflow_hidden` | `.chart-value` 不能 `overflow:hidden` |

**测试**：418 项全过（原 413 + 新增 5）。

---

**APK**：`dist/PyLearn-0.2.11-arm64-v8a-debug.apk`

| 项 | 值 |
|---|---|
| 字节数 | 32,710,082 |
| MD5 | `e9d38cb1953ed9a88df7270bfab49367` |
| versionCode / versionName | 21100 / 0.2.11 |
| BUILD_ID | `0.2.11-20261230124724` |

**包内校验**（解包 `app.imy` 逐项确认，11 项全过）：

| 检查项 | 结果 |
|---|---|
| 模板：点内嵌 `chart-tip` | ✅ |
| 模板：`is-first` / `is-last` | ✅ |
| 模板：无全局空 tip | ✅ |
| JS：无 `tip.style.left` 计算 | ✅ |
| JS：`classList.toggle('is-shown')` | ✅ |
| CSS：`tip` `left:50%` / `bottom:100%` | ✅ |
| CSS：`chart-yscale` absolute | ✅ |
| CSS：`chart-body` 定位容器 | ✅ |
| CSS：无 `100vh` 残留 | ✅ |
