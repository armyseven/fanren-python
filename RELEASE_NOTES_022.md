# 0.2.2 — 修复拖拽后幽灵卡残留

> 用户反馈：首页拖课程卡片后，**虚线框 + 半透明残影 + 脱卡漂浮的图标**
> 冻在屏幕上不动。这是 0.2.1 引入的回归 —— 0.2.1 只改了事件绑定位置，
> 没清干净状态机。功能、题库、视觉全部不变，这一版专修它。

---

## 1. 五个根因

| # | 根因 | 现象 |
|---|---|---|
| 1 | `ghost.innerHTML = src.innerHTML` 把整张卡搬进幽灵元素 | `.subject-icon` / `.subject-name` 是给 `.subject-card` 排版的，到了 `.drag-ghost` 里就错位 → **图标脱卡漂浮、同一张卡重复出现三份** |
| 2 | `pointerup/cancel` 写在 `sources.forEach` 里 | 9 张卡往 window 挂 9 组监听器；多指触摸时 A 抬起触发所有处理器，删掉 B 的 ghost → **状态错位** |
| 3 | `.drag-ghost.is-dragging { transform: rotate scale }` | JS 每帧写内联 `translate` 会覆盖它，`snap-back` 动画又操作 transform → **三方打架，收尾不干净** |
| 4 | finish 不清内联样式 | 内联 transform 顶掉 CSS 规则，下次拖动带着旧值 → **位置错乱** |
| 5 | 没有切后台兜底 | 来电/切后台时 pointerup 永不来 → **幽灵卡和虚线框永久冻住** |

## 2. 修法

- 幽灵卡只放一个 `.drag-ghost-fill` 色块占位（视觉仍是「卡片被拎起来」）
- `pointerup/cancel` **整页只注册一次**，用 `active` 跟踪当前手指，onDown 挡住第二根
- `finish()` 两条分支都清 `transform` / `opacity` / `is-dragging` / `is-snapping` / svg
- 加 `visibilitychange` + `window.blur` 兜底清理
- 删掉 `.drag-ghost.is-dragging` 上的 transform

---

## 3. 验收

- `node --check motion.js app.js` 通过
- `uv run pytest -q` **420 项全过**（新增 7 个专测拖拽残留，此前完全没有覆盖）
- 新测试覆盖：监听器唯一性、单指守卫、内联样式清理、幽灵卡占位、CSS transform 冲突、手势打断兜底、状态类清理

---

**APK**：`dist/PyLearn-0.2.2-arm64-v8a-debug.apk`

| 项 | 值 |
|---|---|
| 字节数 | 31,632,930 |
| MD5 | `80719d45c2e077a37a89a15370736937` |
| versionCode / versionName | 20200 / 0.2.2 |
| BUILD_ID | `0.2.2-20261229010841` |

**包内校验**：8 个修复标识符全部命中；`data/lang/` 11 份语料齐全。
