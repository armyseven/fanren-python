# 0.2.4 — 全新 Logo 与 App 图标

> 这一版只换视觉资产：**新 Logo + 全套 App 图标**。代码、题库、功能全部不变。

---

## 1. 新图标

设计：**纸白圆角块 + 右上角一对墨色闭引号**（极简排版风）。

- 白底 `#F2EBDD`，墨色 `#14100C`
- 引号两笔同高同向（同一母版平移，非镜像翻转）
- 无文字、无渐变、无阴影

## 2. 图标适配（关键）

⚠️ 源图的引号在**右上角**。如果直接缩放铺满画布，Android 圆形 mask 会把它**整个切掉**——
实测只剩圆周上一粒残点，图标看起来像个空白圆。

处理方式：把白块缩到画布的 **80%**、四周留透明边，引号随之进入圆形/圆角方形安全区；
adaptive 前景层再收一档（86%）。三种 mask（方形 / 圆形 / 圆角方）实测引号均完整。

## 3. 产出清单

| 用途 | 文件 |
|---|---|
| 常规图标 | `icon-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}.png`（48–192px） |
| 圆形图标 | `icon-*-round.png` |
| adaptive 前景 | `icon-*-foreground.png` |
| adaptive 背景 | `icon-*-background.png`（纸白） |
| 商店/文档 | `icon-512.png` / `icon-1024.png` |
| 可读性预览 | `icon-48-preview.png` |
| 矢量源 | `assets/logo/logo-corner-quote.svg` |

共 **22 张** PNG + 2 份 SVG。

## 4. 生成脚本

`scripts/make_icons_fanren.py` —— 从 `fanren.ico`（256px 帧）批量生成。
换源图只需改脚本顶部的 `SRC` 路径。

## 5. 验收

- `uv run pytest -q` **413 项全过**（本版未改代码）
- APK 包内 `ic_launcher.png` 与源文件 MD5 一致
- 三种 mask 实测：引号无裁切

---

**APK**：待构建后回填。
