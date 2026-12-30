# 0.2.10 — 修对打卡页「579 0」与折线标签被裁

> 用户反馈：**0.2.9 没修好，折线图的数字还是遮挡，「12月」都看不到了**。
> 这一版找到了真正的根因。前两版都查错了方向，在此说明。

---

## 1. 前两版为什么没修对

| 版本 | 我以为是 | 实际 |
|---|---|---|
| 0.2.9 | `unit` / `month` 两个 class 没定义 | 方向对了一半，但那不是 `579 0` 的成因 |
| 0.2.9 | 折线出血要给 `chart-scroll` 加 `padding-right` | 反而把 canvas 挤窄，tooltip 更容易出界 |

## 2. 真正的根因

**`.chart-yscale` / `.chart-ymax` / `.chart-yzero` 这三个 class 在 CSS 里从未定义过。**

模板结构：

```html
<div class="chart-yscale">
  <span class="chart-ymax">579</span>
  <span class="chart-yzero">0</span>
</div>
```

没有样式 → 普通块级元素 → `579` 和 `0` 在文档流里**上下堆叠**，显示在大数字下方。

用户看到的「579 0」第二行就是它，**跟数字滚动组件无关**。

第二个问题：`.chart-canvas { overflow: hidden }` 加上 `.chart-tip` 的 `translate(-50%, -120%)`，最高点的气泡超出 canvas 上边缘被裁 —— 「12月」就这么没了。

## 3. 修法

| 问题 | 修法 |
|---|---|
| `579 0` 堆叠 | 补上 `chart-yscale` 三件套样式：**绝对定位**贴在图表左侧、竖排小字、弱色、`pointer-events: none`、不占文档流 |
| 折线让开标尺 | `.chart-scroll { margin-left: 34px }` |
| 「12月」被裁 | `.chart-canvas { padding-top: 34px }` 预留展开空间；`.chart-tip` 的 transform 从 `-120%` 收到 `-105%` |
| 撤销错误改动 | 删掉 0.2.9 加的 `.chart-scroll { padding-right }` |

## 4. 实测验证

| 检查项 | 结果 |
|---|---|
| `.chart-yscale` `position` | `absolute` ✅ |
| 尺寸 / 位置 | 34 × 234px，`left: 17px`，不再占文档流 ✅ |
| `.chart-canvas` `padding-top` | `34px` ✅ |
| `.chart-value` 高度 | 43px（不再撑出第二行） ✅ |
| CSS 花括号 | 631 / 631 配平 ✅ |
| `uv run pytest -q` | **413 项全过** ✅ |

> 本地无打卡数据（`ns.max` 保持初值 1），y 标尺显示 `1 / 0`；
> 真机有数据时显示 `579 / 0`。这是数据差异，非样式问题。

---

**APK**：`dist/PyLearn-0.2.10-arm64-v8a-debug.apk`

| 项 | 值 |
|---|---|
| 字节数 | 32,710,046 |
| MD5 | `746eda47c6f6276831dc22f7e2b1b1f0` |
| versionCode / versionName | 21000 / 0.2.10 |
| BUILD_ID | `0.2.10-20261230104919` |

**包内校验**（解包 `app.imy` 逐项确认）：

| 检查项 | 结果 |
|---|---|
| `.chart-yscale` 已定义 | ✅ |
| `position: absolute` | ✅ |
| `.chart-ymax` / `.chart-yzero` 已定义 | ✅ |
| `.chart-canvas` `padding-top: 34px` | ✅ |
| `.chart-scroll` `margin-left: 34px` | ✅ |
| tooltip transform `-105%` | ✅ |
| 已撤掉错误的 `padding-right` | ✅ |
