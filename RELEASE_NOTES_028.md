# 0.2.8 — 修复软键盘弹起后布局塌陷

> 用户反馈：**刷题页点输入框后显示异常**。这一版专门修它，其他不动。

---

## 1. 现象

填空 / 代码题点进输入框、软键盘弹起后：

- 中间内容区被压成 0 高，**大片黑色空白**（看不到题目）
- **底部 Tab 栏浮到屏幕中部**（「课程/刷题/打卡/笔记/我的」跑到屏幕上半区）
- Tab 栏下方留一圈**被裁切的图标残影**
- 看不到自己正在往哪个输入框打字

## 2. 根因（三条叠加）

| # | 问题 | 后果 |
|---|---|---|
| 1 | `.layout` / `.sidebar` 的高度用 **`100vh`** 计算 | 键盘弹起后 WebView 可视区变小，但 `100vh` 仍按全屏算 → 内容按全屏高度排，被推出可视区 |
| 2 | `.tabbar` 是 `position: fixed` | 键盘弹起时按**布局视口**定位 → 从底部跳到屏幕中部 |
| 3 | `100vh` 本身包含地址栏高度 | 移动浏览器里本来就不准 |

## 3. 修法

- **引入 `--app-h` 变量**：`app.js` 的 `initViewportHeight()` 监听 `visualViewport`，写入**真实可视高度**；CSS 用 `100dvh` 作纯 CSS 兜底（兼容不支持 `visualViewport` 的老 WebView）。**3 处 `100vh` 全部替换**。
- **键盘弹起时隐藏悬浮 Tab 栏**：给 `html` 加 `.kb-open`，Tab 栏淡出并下移（`opacity:0` + `pointer-events:none`）。键盘已占掉下半屏，用户正在答题不需要导航，也避免它浮到键盘上方。
- **输入框自动滚到可视区中央**：聚焦后 `scrollIntoView`，并用 `scroll-margin` 给键盘留余量。
- **键盘判定更稳**：用 `focusin` / `focusout` 跟踪编辑态；基线只在非编辑态更新（否则键盘压小视口后基线跟着变小，差值永远算不出来）。

## 4. 验收

- CSS 花括号配平；`node --check app.js` 通过
- `uv run pytest -q` **413 项全过**
- 实测 CSS 规则生效：`html.kb-open .tabbar` → `opacity:0` / `pointer-events:none`
- 布局高度改用 `--app-h`，不再依赖 `100vh`

> 说明：浏览器 CDP 模拟的 `visualViewport.height` 不随视口变化，无法在模拟器完整重现键盘流程；
> 实际行为依赖 `visualViewport` API 的跨 WebView 一致性，建议真机复验。

---

**APK**：`dist/PyLearn-0.2.8-arm64-v8a-debug.apk`

| 项 | 值 |
|---|---|
| 字节数 | 32,693,670 |
| MD5 | `3a92dad97bf63855b2a4f0345643d0eb` |
| versionCode / versionName | 20800 / 0.2.8 |
| BUILD_ID | `0.2.8-20261230100857` |

**包内校验**（解包 `app.imy` 逐项确认）：

| 检查项 | 结果 |
|---|---|
| `initViewportHeight` 函数存在 | ✅ |
| `visualViewport` 监听 | ✅ |
| `kb-open` 类切换 | ✅ |
| `focusin` 编辑态跟踪 | ✅ |
| CSS `--app-h` 变量 | ✅ |
| CSS `html.kb-open .tabbar` 规则 | ✅ |
| `100vh` 在代码中残留 | **0 次** ✅ |
