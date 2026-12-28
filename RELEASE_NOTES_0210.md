# 0.1.10 — 四套主题一键替换 + 墨玉暖金配色

> 在 0.1.9「13 组交互动效」基础上重做配色体系、增加多主题一键切换，并优化手机端卡片与设置页排版。
> **13 组动效全部保留，零第三方动画库依赖。**

---

## 1. 四套主题，一键替换

| 主题 | key | 底色 | 强调色 |
|---|---|---|---|
| 墨玉暖金（默认） | `dark` | `#111113` | `#D8A862` |
| 宣纸暖白 | `light` | `#F7F4EE` | `#A96E1F` |
| 青瓷墨绿 | `celadon` | `#0E1412` | `#79CBA7` |
| 星夜靛蓝 | `indigo` | `#0F121B` | `#9CB4FF` |

- **一键切换**：顶栏「主题」按钮循环轮换下一套；「我的 → 设置」提供带双色圆点预览的四选一控件。
- **即时生效并持久化**：`localStorage` + `/api/settings` + 同源 Cookie（供在线教程独立页读取）。
- **在线教程跟随换色**：`web_routes.py` 从 Cookie 读白名单主题并注入 `data-theme`，`webproxy.py` 提供纯 CSS 变量覆盖；**不注入 `<script>`**，保持代理页零脚本安全不变量。
- **新增主题的成本**：环境光斑抽成 `--ambient-1..4` / `--ambient-op`，封面光晕抽成 `--glow-blend` / `--glow-op`，加一套主题只需一段 CSS 变量覆盖 + `THEMES` 数组加一项。

### 配色为什么改

0.1.9 的冷灰蓝底 + 高饱和蓝紫青光斑（`#6C8CFF` / `#7C4DFF` / `#2563EB` / `#22D3EE`）在手机上显得杂乱刺眼，也偏离 README 里「静谧深色 + 单点暖强调」的设计语言。0.1.10 改成中性微暖墨底 + 琥珀金单点强调，光斑降到低饱和 18~30% 透明度，五门科目保留 152/32/196/278/4 五个色相但饱和度从 82% 降到 56%/46%（矿物色）。同时补充 `--accent-fg`，保证琥珀金主按钮上的文字对比度 >7:1。

---

## 2. 手机端 UI 打磨

| 项 | 0.1.9 | 0.1.10 |
|---|---|---|
| 深色主题 `.chip` | 漏了原生 button 底色重置，打卡页选项变成刺眼白底 | 全局清零原生按钮底色，`.chip` 用 `--card` 主题化表面，选中态 accent 高亮 |
| 浅色封面光晕 | `mix-blend-mode: screen` 在白底上把彩色洗白（HANDOFF P1 记录的风险） | 浅色切回 `normal` + 降透明度，四套主题各自控制混合模式 |
| `.cover--css::before` | `z-index` 重复声明 `0` 与 `-1`，注释与生效值矛盾 | 清理为单一 `-1`，注释同步 |
| 首页 / 刷题页科目卡 | 纵向四行，每张约 130px，首屏仅 2.5 张 | 两行紧凑网格（图标底座 + 名称 + 科目色题量徽章 / 副标题），一屏可见全部 5 门 |
| 「我的」页统计行 | 3 项在窄屏 2+1 换行 | `.stat-row--three` 三列一行 |
| 「我的」页设置胶囊 | 固定右下角挡住「导出 HTML」按钮 | 缩小胶囊 + 增加底部留白，滚到底所有按钮可点 |
| 顶栏品牌徽记 | 10px 纯色小方块 | 20px 渐变圆角徽记，与当前主题强调色联动 |

---

## 3. 13 组交互动效完整保留

0.1.9 的 13 组动效（`pylearn/static/motion.js` 11 个 `init*` 函数 + `app.css` 第 9~13 节）全部保留，`motion.js` 无硬编码颜色，随主题变量自动换色：

Card 3D 倾斜 + 流光 + Spring 回正 / 胶囊 Fluid Morph / 按钮 `scale(.96)` 压缩与 Spring Overshoot / 折线图磁吸 + Odometer / 底部抽屉橡皮筋 + 速度吸附 / 旋转渐变描边 + 呼吸背光 / 列表 Stagger Cascade / 共享元素转场 / 液态玻璃栏亮度自适应 / 封面取色光晕插值 / 景深分层滚动 / 圆柱卷收列表 / 液滴粘连拖拽。

---

## 4. 测试与构建

- `uv run pytest -q`：**333 passed**（原 324 + 9 项 UI/主题回归，见 `tests/test_ui_polish.py`）
- 改动文件：`app.css`、`app.js`、`motion.js`（未改）、`index.html`、`me.html`、`base.html`、`note_edit.html`、`webproxy.py`、`web_routes.py`、`pyproject.toml`、`tests/test_ui_polish.py`
- 构建注意：改了 `static/*.css`、`static/*.js` 后必须先清 Chaquopy 增量缓存再 `bash build_apk.sh`，并解包 `app.imy` 核验（见 HANDOFF 第 8 节）
- 本版修复了 `build_apk.sh` 的同步路径：Chaquopy 实际读 `app/src/main/python/pylearn`，原脚本只同步 `build/python/sources/debug/pylearn` 导致增量打包可能打进旧代码；现在两处都同步并清 `app.imy`
- APK：`dist/PyLearn-0.1.10-arm64-v8a-debug.apk`，32,138,060 字节，MD5 `c62c6f3ea7d14ba86ad9dbe7fc87928e`，versionCode 11000，`build_id=0.1.10-20261228184429`；解包 `app.imy` 8 项新代码核验全过
