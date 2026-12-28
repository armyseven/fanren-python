# 0.2.1 — 移动端交互修复（抽屉 / 点击 / 拖拽）

> 用户反馈：App 在手机上「点汉堡菜单没反应、开了又关」「抽屉文字发虚」
> 「学习工具抽屉显示不全被挡住」「拖卡片松手后幽灵卡冻在半空」。
> 这一版专修移动端手势与动画，不动功能、不动题库。
> 0.2.0 的 iOS 26 液态玻璃、中性配色、切换提速全部保留。

---

## 1. 修了哪四个问题

| 现象 | 根因 | 修法 |
|---|---|---|
| **点一下没反应 / 开了又关** | `toggle` 的 click 冒泡到 document，被「点外部关闭」监听器误判。原来用 `e.target !== toggle` 排除，但点到按钮内的 svg/line 时 `target` 是 svg，判断失效 | 改 `toggle.contains(e.target)`；`toggle` 的 click 里 `stopPropagation()` |
| **抽屉点开慢、文字重影** | sidebar 带 `backdrop-filter` 毛玻璃，动画每帧重算模糊，且模糊层与文字层不同步 | `translate3d` + `will-change: transform` 提前建合成层；动画期间加 `.is-animating` 摘掉 `backdrop-filter`（CSS+JS 一起） |
| **学习工具抽屉显示不全** | 启动器固定开到 `half`（50vh），而里面 1 段说明 + 6 个工具项放不下 | 改 `full`（86vh），需要收用户自己往下拖 |
| **拖卡片后幽灵卡冻结** | `pointermove/up` 挂在卡片上，真机 WebView 的 `setPointerCapture` 不总是生效，手指移出边界就收不到事件 | move/up 挂到 `window`；补「ghost 未创建」的兜底清理；`touch-action:none` 只给把手 |

## 2. 顺带调的细节

- 图标按钮 `420ms spring` → `150ms ease`（弹簧适合「按下反馈」，不适合「触发动作」）
- 拖拽时原卡淡出到 `opacity: .18`，消除「一摞卡片被拖起来」的错觉
- 点课程树里的课自动收起抽屉

---

## 3. 验收

- `node --check app.js motion.js` 通过
- `uv run pytest -q` **413 项全过**
- 提交：`3f63a32` fix: 移动端交互修复（抽屉动画/点击冒泡/拖拽冻结）
  `0745e6f` fix: sidebar 去掉 contain:layout paint（与 fixed+will-change 组合会让 is-open 静默失效）

---

**APK**：`dist/PyLearn-0.2.1-arm64-v8a-debug.apk`

| 项 | 值 |
|---|---|
| 字节数 | 31,632,882 |
| MD5 | `878658190a8570b669a9f5e6594c8f0c` |
| versionCode / versionName | 20100 / 0.2.1 |
| BUILD_ID | `0.2.1-20261229004455` |

**包内校验**：7 个新代码标识符全部命中；`data/lang/` 11 份语料齐全；
构建目录 Manifest 含 `REQUEST_INSTALL_PACKAGES`。
