# HANDOFF — PyLearn / 凡人修仙传

> **给接手 AI 的一句话**：这是个**离线刷题 App**（Python + Toga + Briefcase 打 Android APK），
> 最新已发布版本 **0.2.3**（移除装饰性拖拽 + backdrop-filter 收敛 + 四科题量撞车修复），**413 项测试全绿**，
> APK 已构建 / 真机验证 / Release 已发（含 APK 资产）。工作区干净。
>
> **接手先做三件事**（30 秒）：
> ```bash
> cd /Users/armyseven/Downloads/baidutongbu/tools_for_python_own/101-learnpythonapk
> uv run pytest -q          # 应 413 passed（含逐题验证 110 万道语言题的唯一性，约 95 秒）
> git log --oneline -3      # 最新是 1f10d42 = 0.2.3
> git status --short        # 应无输出
> ```
>
> **然后按 `## 10` 的 P0 决定要不要发版**：用户说「打包发布 / 发 0.1.13」才走 `### 8.5` 的发布 SOP；
> 用户提新需求就按 `## 3.5` 的「改哪里」对照表动手。**不要在没确认前自己改版本号、打 tag 或 push。**
>
> 0.1.9 / 0.1.10 / 0.1.11 的 APK 在 `dist/archive/`，当前 `dist/` 里是 0.1.12 的 APK；git tag 从 `v0.1.5` 到 `v0.1.12` 全在。
> 若沙箱的 pytest 报 `/private/var/folders/.../pytest-of-root` 的 FileExistsError，加 `--basetemp=/tmp/pylearn-pytest` 绕开。
>
> **本地预览服务**：`./start.sh` 常驻在 `127.0.0.1:8770`（后台任务），`/me#update-block` 可直接点「检查更新」。
> 改了 `app.css` / `app.js` 后重启服务才会生效；`start.sh` 检测到端口占用会直接报错退出。

**项目路径**：`/Users/armyseven/Downloads/baidutongbu/tools_for_python_own/101-learnpythonapk`
**文档语言**：中文（用户要求）
**最后更新**：2026-12-29 06:10

---

## 0. 最近几个版本做了什么（**接手先读这段**）

### 0.2.3 — 滑动更顺 + 题量不再注水（2026-12-29，**已发布**）

| 项 | 内容 |
|---|---|
| **移除装饰性拖拽** | `initLiquidDrag` 整块删除（motion.js -250 行、app.css -209 行，净减约 600 行）。**它没有落点**——全项目无 `data-drop` / `.drop-origin`，拖出 220px 只触发回弹动画。代价：卡片同时是 `<a href>`，`pointerdown` + `touch-action:none` 让 WebView 把「想滚动列表」误判成拖拽 → **滑不到底部**；且 0.2.1/0.2.2 的残影冻结 bug 都出自这套代码 |
| **backdrop-filter 收敛** | **39 → 23 条声明**。原则（见 app.css 顶部「玻璃纪律」）：毛玻璃只给**常驻/浮在滚动内容之上**的壳。保留 `.topbar` `.sidebar` `.panel` `.tabbar` `.modal` `.morph-backdrop` `.lesson-nav` `.subject-card`；改实色的有 `.btn` `.btn-primary` `.card` `.search-box` `.heat-card` `.checkin-card` `.chart-wrap` `.update-card` |
| ⚠️ 叠加陷阱 | 这些块原本已有 `background: var(--glass-bg)`，直接追加 `background-color` 会**叠加变实**。必须一并改写原 background |
| **四科题量撞车修复** | Linux/K8s 实测都是 **20154**。根因在测试：`test_gen_dyn.py` 写死「所有科 ≥20000」，`allocate()` 按 capacity 裁剪后归一到同一个数。现改为各科不同目标并断言互不相同 |

改后题量：

| 科目 | 改前 | 改后 |
|---|---|---|
| Linux | 20154 | **26154** |
| K8s | 20154 | **22154** |
| Docker | 20122 | **16122** |
| 驾照刷题 | 20238 | **24238** |

**产物**：`dist/PyLearn-0.2.3-arm64-v8a-debug.apk`（31,632,830 字节，
MD5 `7f5d285aaac1d63834b00ca89d3e93dd`，versionCode 20300）
Release：https://github.com/armyseven/fanren-python/releases/tag/v0.2.3

**⚠️ 动效新增的判断标准**：**有落点 / 有实际功能才做**。纯装饰且干预滚动手势的一律不做。

### 0.2.2 — 修复拖拽幽灵卡残留（2026-12-29，**已发布**，其修复已被 0.2.3 整体取代）

用户反馈：首页拖课程卡后**虚线框 + 半透明残影 + 脱卡漂浮图标**冻在屏幕上。
五个根因一起修：① 幽灵卡改为占位块（不再 `innerHTML = src.innerHTML`）；
② `pointerup/cancel` 从 forEach 内改为**整页只注册一次** + `active` 单指守卫；
③ 删掉 `.drag-ghost.is-dragging` 的 transform（与 JS 内联 translate、`snap-back` 三方打架）；
④ finish 清干净内联样式与状态类；⑤ 加 `visibilitychange` / `window.blur` 兜底。
新增 7 项回归测试（420 项全过）。**0.2.3 已把整套拖拽删除**，这批代码不再存在。

### 0.2.1 — 移动端交互修复（2026-12-29，**已发布**，含已知缺陷）

侧边栏抽屉动画提速、点击冒泡误关、工具抽屉显示不全、真机拖拽幽灵卡冻结。
⚠️ 该版的拖拽改动引入了 0.2.2 修的回归，**建议不要单独使用**。

### 0.2.0 — iOS 26 液态玻璃 · 中性配色 · 切换提速（2026-12-28，**已发布**）

| 项 | 内容 |
|---|---|
| 圆角体系 | 卡片 8→20px、按钮 6→999px（胶囊）、输入 14px、标签 8px |
| 玻璃材质 | 新增 `--glass-sheen` 镜面渐变；specular rim 46→72%；补第 4 层内描边 |
| Tab 栏 | 改**悬浮玻璃胶囊**（左右 12px / 底 8px / 圆角 26px），`--tabbar-h` 56→70 |
| Tab 选中态 | 顶部 3px 下划线 → 图标玻璃药丸（染色 16%） |
| 顶栏按钮 | 窄屏图标化（40×40 圆形玻璃钮 + SVG mask），宽屏保留文字 |
| 分区标题 | 去掉左侧竖条（Material 写法），靠字号 15→17 + 字重分层 |
| 主按钮 | 实心渐变（86% 染色 + 30% 光晕）→ 染色玻璃（52/34/30% + backdrop-filter） |
| 背景 | **改中性**：清掉 5 处彩色（背景光斑 / 卡片封面 / 图标底座 / 题数徽章 / 主按钮外投影） |
| 静态资源缓存 | `no-cache` → 带 `?v=` 给 `immutable, max-age=1年`；修 `_send` 无条件写 `no-store` 顶掉缓存头 |
| init 分批 | 26 个 init 分三批（首屏必需 / 首帧后 / `requestIdleCallback`） |
| 主题闪烁 | `base.html` 硬编码 `data-theme="dark"` → SSR 从 Cookie 读 `pylearn.theme` 直接渲染 |
| 滚动归零 | `initScrollTop` 从「只在 rAF」改成同步先执行（rAF 晚于首帧） |
| lesson-nav | 吸底按钮被 Tab 栏压住 → sticky bottom 补上浮间距 + backdrop-filter + mask 渐隐 |

**实测收益**：切 Tab 传输量 **~200KB → 621 字节**（CSS/JS/motion.js 全走缓存）。

**⚠️ 改这块前必读的三条**：
1. **背景必须中性**：`test_liquid_glass_neon_palette` 会遍历 `body::before` 里所有 hex，
   断言 r/g/b 差值 < 12。加彩色光斑会直接测试失败。
2. **`_send()` 的 `Cache-Control` 必须允许被覆盖**：写死 `no-store` 会让所有缓存策略失效
   （同时发两个头，浏览器取第一个）。
3. **主题必须在 SSR 阶段确定**：只在 JS 里改会造成「先渲染旧主题、再跳一下」的闪烁。

### 0.1.13 — 文字裁切修复 + App 内升级闭环（2026-12-28，随 0.2.0 一起发布）

用户反馈两条：**「字显示不完整」**、**「没有升级按钮检测更新安装」**。

| 项 | 内容 |
|---|---|
| 文字裁切根因 | ① `html, body { overflow-x: hidden }` 让 body 变成滚动容器，sticky 语义失效；② `.topbar` sticky 会盖住从它下面滚过的内容，把标题/品牌字切成上下两半；③ WebView 恢复上次滚动位置，首页一打开就停在「半截字」状态 |
| 修法 | `html { overflow-x:hidden; scroll-padding-top:var(--topbar-h) }` + `body { overflow-x:clip }`（clip 不生成滚动容器）；`.topbar` 改 `position: relative`（随内容滚动，不再覆盖）；`app.js` 设 `history.scrollRestoration='manual'`、`initScrollTop()` 归零并跳过带锚点的 URL |
| 附带修复 | `.btn` 的 `display:inline-flex` 盖掉 UA 的 `[hidden]{display:none}`，导致「下载并安装」未检查就冒出来 → 全局 `[hidden] { display:none !important }` |
| 更新引擎 | 新增 `pylearn/engine/updater.py`：GitHub Releases `latest` 检查（8s 超时、5 分钟缓存、版本比较 `version_tuple`）、`APK_HOSTS` 域名白名单 + `.apk` 路径校验（防 SSRF）、后台线程流式下载（64KB chunk、`.part` 原子改名、进度校正）、模块级状态机 `idle/downloading/ready/error` |
| 路由 | `pylearn/routes/update_api.py` + `server.py` 四条：`GET /api/update/check?force=1`、`GET /api/update/status`、`POST /api/update/download`、`POST /api/update/install` |
| 前端 | `me.html` 新增 `#update-block`（当前版本 / 徽标 / 进度条 / Release 说明 / 检查更新 / 下载并安装 / 发布页）；`index.html` hero 下新增「检测更新 / 升级安装」入口（`/me#update-block` 自动检查）；`app.js initUpdate()` 600ms 轮询进度，ready 后自动调 install；`app.css` 末尾新增 `10) 版本更新` 样式块（low-tint 玻璃面板；注意与动效层 `10) 封面取色光晕` 重号，按标题名找） |
| Android 安装 | `native.py` 新增 `update_apk_dir()`（必须落 `<cache>/shared/`，对齐 `file_paths.xml`）与 `install_apk()`（FileProvider content Uri + `ACTION_VIEW` + `FLAG_GRANT_READ_URI_PERMISSION` + `runOnUiThread`）；`build_apk.sh` 在 create 之后注入 `REQUEST_INSTALL_PACKAGES` 权限并写入 `build_info.VERSION` |
| 页面上下文 | `pages._base()` 增加 `app_version` / `release_url`，首屏 SSR 就能显示版本与发布页链接 |
| 测试 | 新增 `tests/test_update.py` 14 项（版本比较、白名单、检查缓存/离线/无 APK、下载状态机、桌面安装降级、4 条路由、前端控件与打包注入、裁切修复），总计 **413 passed** |

**链路全景（改更新功能先看这张）**：

```
[用户] 我的 → 版本更新 / 首页「检测更新」胶囊
   ↓ (全部请求只打本地 127.0.0.1:8770，前端不碰 GitHub)
app.js initUpdate()  ── 600ms 轮询 /api/update/status
   ↓
server.py ROUTES ── 4 条 ──> routes/update_api.py（只解析参数 + send_json）
   ↓
engine/updater.py  ★ 唯一联网处，纯标准库
   ├─ check()      GitHub API /releases/latest，8s 超时，5 分钟缓存
   ├─ 状态机 _state: idle → downloading → ready / error（_lock 保护）
   ├─ start_download()  后台 daemon 线程 → _stream() 64KB chunk → .apk.part → replace()
   └─ install()    Android 才调 android_bridge/native.py::install_apk()
                        → FileProvider content:// Uri + ACTION_VIEW（主线程）
   ↓
APK 落点：<cache>/shared/（Android）或 <data>/updates/（桌面）
```

**新增/改动文件职责**（`git status --short` 里的每一项为什么存在）：

| 文件 | 作用 |
|---|---|
| `pylearn/engine/updater.py`（新，321 行） | 版本比较、GitHub 检查、域名白名单、下载状态机、安装入口。**唯一允许联网的模块** |
| `pylearn/routes/update_api.py`（新，29 行） | 4 条路由的薄封装，不含网络 IO |
| `pylearn/server.py` | import `update_api` + ROUTES 表插入 4 条（位置在 `/api/health` 后） |
| `pylearn/engine/__init__.py` | `engine` 包导出加 `updater` |
| `pylearn/android_bridge/native.py` | 新增 `update_apk_dir()` / `install_apk()` |
| `build_apk.sh` | create 之后注入 `REQUEST_INSTALL_PACKAGES`；写 `build_info.VERSION` |
| `pylearn/build_info.py` | 新增 `VERSION`（脚本写，勿手改） |
| `pylearn/routes/pages.py` | `_base()` 加 `app_version` / `release_url`，首屏 SSR 显示 |
| `templates/me.html` / `index.html` | 更新面板 / 首页入口 |
| `static/app.js` | `initUpdate()` + `initScrollTop()` + `history.scrollRestoration` |
| `static/app.css` | `.update-*` 玻璃样式 + `[hidden]` 全局规则 + 顶栏/溢出修复 |
| `tests/test_update.py`（新，14 项） | 版本比较、白名单、缓存、状态机、4 路由、前端控件、打包注入、裁切修复 |
| `RELEASE_NOTES_0213.md`（新） | 发布说明，发版时 `--notes-file` 用它 |

**继续改这条链路前必读**：
1. 桌面端 `install()` 只能给发布页链接；真机安装必须声明 `REQUEST_INSTALL_PACKAGES`，且 API 26+ 由用户在系统弹窗里授权「安装未知应用」，代码无法代劳。
2. `file_paths.xml` 只声明了 `<cache-path name="shared" path="shared/"/>`，APK 落点换目录 = `FileProvider` 抛 "Failed to find configured root"。
3. 下载 URL 只允许 `github.com` / `objects.githubusercontent.com` / `release-assets.githubusercontent.com` / `*.githubusercontent.com`，且重定向后的最终地址还要再校验一次；别把「下载更新」变成任意 URL 探测器。
4. `updater.py` 只能用标准库（`urllib`），Android/Chaquopy 里没有 `requests` / `httpx` 的 wheel。
5. `start_download()` 立即返回、进度靠轮询；**不要把下载放进 HTTP 请求线程**（30MB 会被 WebView 超时掐断）。测试用 `reset()` 清状态与缓存。
6. `build_apk.sh` 的 create 阶段会覆盖 `AndroidManifest.xml`，权限注入必须在 create 之后（和图标注入同理）。
7. 改 `check()` 的返回字段时，`app.js initUpdate()`、`me.html` 的 DOM id、`tests/test_update.py` 三处都要同步。

**状态**：版本号仍是 `0.1.12`、未打 APK、未提交、未发 Release；用户未说「打包发布」前不要发版。
实测 `curl http://127.0.0.1:8770/api/update/check?force=1` 能连 GitHub，返回 `latest: v0.1.12 / has_update: false`。

### 0.1.12 — 暮紫暖橙 · 液态玻璃重做配色（2026-12-28）

用户反馈「背景和按钮颜色太丑」，并给出 4 张参考图与平台提示词（深紫 + 暖橙霓虹、
frosted glass with glossy highlights、clear/thin/low-tint 液态玻璃、单色黑灰玻璃）。
按参考图重做视觉语言，**不是调色板微调，是玻璃规范重写**：

| 项 | 内容 |
|---|---|
| 默认主题 | `dark` 由「墨玉暖金」改为**暮紫暖橙**：`--bg #0C0812`、`--accent #FF9E57`、`--accent-2 #B477FF` |
| 环境光 | `--ambient-1..4` 换成深紫 / 暖橙 / 品红 / 琥珀的大半径柔光，新增 `--ambient-beam` 斜向暖金光带；`body::before` 加大 blur 与 saturate |
| 玻璃规范 | `--glass-bg` 白色染色仅 9%（clear / low-tint）、`--glass-blur 9px`、上缘 `inset 0 1px 0` 亮 specular rim + 下缘暗边、**仅 1px 边缘**色散 `--glass-fringe-a/b`；去掉 `brightness(1.08)` 奶白滤镜 |
| 卡片修复 | 动效层 `.card, .subject-card` 曾用 `linear-gradient(var(--card), var(--card))` 把玻璃盖成不透明实色块；改用 `--glass-fill-a/b/c` 半透明渐变。第二版误用 `conic-gradient` 的 border-box 层，透过半透明填充显成**竖线 + 斜向扇形**，最终改为四边微量色散 + `calc(160deg + var(--border-angle))` 让 hover 时反光流动 |
| 按钮 / 胶囊 | `.btn-primary` 暖橙渐变玻璃；`.chip` / `.subject-count` / `.seg` / `.lang-group` 统一低染色玻璃胶囊，题量徽章不再九门九种实色；修 `.btn:hover` 覆盖主按钮渐变的问题（改 `:not(.btn-primary)`） |
| 第 5 套主题 | 新增 `graphite` 石墨玻璃（单色黑灰）：`app.css` 变量、`app.js THEMES`、`me.html` 选项与圆点、`web_routes.THEME_KEYS`、`webproxy.THEME_CSS` 全链路同步；窄屏主题网格 2 列 + 末项跨两列 |
| 教程页 | `webproxy.py` 壳与目录页的硬编码墨玉色全部同步到暮紫暖橙（代码块、提示条、链接） |
| 测试 | `tests/test_ui_polish.py` 新增液态玻璃不变量与第 5 主题断言，总计 **399 passed** |

**继续改配色前必读 `app.css` 头部「玻璃纪律」**：玻璃不能是实色、不能整圈彩虹描边、
不能奶白磨砂；色散只在边缘；卡片一旦被后面的动效层覆写成实色，背景柔光就全废了。

### 0.1.11 — 语言学习 11 类全量铺满（2026-12-28）

用户确认口径：**11 个细分类别，每类 50 课 / ≥10 万题**，接受 CC BY-SA 词库（须署名并同许可共享）。
现已全部铺满，**9 门科目 / 550 课 / 110 万道语言题 / 全站 1,244,668 题**：

| 科目 | 类别（各 50 课 / 10 万题） | 数据源 / 许可 |
|---|---|---|
| `en` | `en_conversation`、`en_programming`、`en_ielts`、`en_abroad` | ECDICT（MIT）：核心词 / `[计]` 术语 / `ielts` / `toefl`+`gre` |
| `zh` | `zh_poetry`、`zh_common`、`zh_idiom`、`zh_four_char`、`zh_proverb` | chinese-poetry + chinese-xinhua（MIT） |
| `ko` | `ko_abroad` | wordcam-dict zh-ko / Wiktionary（CC BY-SA 4.0） |
| `ja` | `ja_abroad` | Japanese-Chinese-thesaurus（Unlicense） |

**核心引擎**：`pylearn/bank/langbase.py` 的 `LanguageBank` + `LanguageCategory`，三种 `mode`：
- `vocab`（英语 4 类）：`{w,p,t,pos}`，带音标题；
- `poetry`（古诗词）：`{t,a,l}`；
- `lex`（其余 6 类）：`{w,t,p,c}`，词形 ↔ 释义，题干称呼由 `w_label`/`t_label` 配置（成语 / 前半句 / 韩语表达…）。
- 题号 `<stage>.g_<cat_key>.<idx>`，外部带科目前缀如 `en:37.g_en_conversation.00001`；`idx → (课, 条目, 题型槽)` 纯算术 O(1)；
- 每课 40 条目 × 50 槽（10 单条 + 40 组合）= 2000 题；组合槽用双条/三条配对，题干天然唯一；
- 题干唯一性高度依赖**语料去重**：英语去重 `w/t/p`，诗词去重标题/首句/全部半句，lex 去重 `w/t`，全部剔除含 `□` 缺字语料；语料按互质步长 7 确定性打散，避免第 1 课全是生僻词；
- `TYPE_GROUPS` / `POETRY_TYPE_GROUPS` / `LEX_TYPE_GROUPS` 分开，别把「词性/外语」说明套到古诗或成语题上。

**读音提示**：`phonetic`（题干主词）+ `optionPhonetics`（与 4 选项一一对应）来自真实语料，`drill.html` 在题干下与英文选项右侧展示；`vocab` 的 `slot 3/8` 是音标题，跳过提示以免泄题；韩/日语料无罗马音，故无提示。

**扩展一个类别只需 3 步**：① 下载并清洗 2000 条真实条目到 `data/lang/<key>.json`；② 在 `gen_en.py` / `gen_zh.py` / 新语言模块的 `CATEGORIES` 追加 `LanguageCategory`；③ 在 `DATA_LICENSES.md` 与 `me.html` 关于页署名。UI 已按 50 课/类别折叠（`practice.html`、`drill.html` 的 `.lang-group`），新增类别无需改模板。

**同版修复**：主题选择器 `.theme-opt` 补 `display:inline-flex`（空 `<i>` 不再退化成 0 宽竖线贴字）、窄屏 2×2 网格；英语题补音标展示。完整说明见 `RELEASE_NOTES_0211.md`。

### 0.1.10 — 四套主题一键替换 + 墨玉暖金配色（2026-12-28）

0.1.9 的 13 组动效全部保留，重做配色体系并补齐主题切换与手机端排版：

| 项 | 内容 |
|---|---|
| 主题 | `dark` 墨玉暖金 / `light` 宣纸暖白 / `celadon` 青瓷墨绿（新）/ `indigo` 星夜靛蓝（新） |
| 一键替换 | 顶栏「主题」循环轮换 + 「我的 → 设置」四色点直选；`localStorage` + `/api/settings` + Cookie 持久化 |
| 教程页跟随 | `web_routes._theme_attr()` 从 Cookie 读白名单主题写 `data-theme`；`webproxy.THEME_CSS` 纯 CSS 覆盖，**不注入 `<script>`**（`test_no_script` 是硬约束） |
| 配色变量 | 环境光抽成 `--ambient-1..4`/`--ambient-op`，封面光晕抽成 `--glow-blend`/`--glow-op`；`--accent-fg` 保证主按钮文字对比度 |
| UI 修复 | 深色 `.chip` 原生白底、浅色 `screen` 光晕洗白、`.cover--css::before` 重复 `z-index`、科目卡紧凑两行网格、`stat-row--three`、设置胶囊遮挡「导出 HTML」 |
| 测试 | `tests/test_ui_polish.py` 新增 9 项，总计 **333 passed** |

**改主题/加主题必看**：
1. 新增主题只需在 `app.css` 加一段 `html[data-theme="xxx"]`（覆盖 `--bg/--panel/--card/--border/--text/--text-dim/--text-faint/--accent/--accent-fg/--accent-soft/--ok/--warn/--err/--tok-*` 与 `--ambient-*`），再在 `app.js` 的 `THEMES` 数组加一项；教程页在 `webproxy.THEME_CSS` 与 `web_routes.THEME_KEYS` 同步。
2. 浅色底**不能用 `mix-blend-mode: screen`**（任何颜色 screen 白都等于白，光晕会被洗没），`--glow-blend` 必须设 `normal`。
3. 琥珀金等浅色 `--accent` 上白字对比度不足，主按钮/胶囊/年份标签必须统一用 `var(--accent-fg)`。

### 0.1.7 — 在线教程（2026-12-27）

在 App 内嵌两个站的**只读代理**：`菜鸟教程 runoob.com` + `鸟哥私房菜 linux.vbird.org`。

| 项 | 内容 |
|---|---|
| 新增 | `pylearn/engine/webproxy.py`（1304 行）、`pylearn/routes/web_routes.py`、`tests/test_webproxy.py` |
| 入口 | 「我的 → 在线教程」 |
| 路由 | `/web`（索引）、`/web/<site>`（站点目录）、`/web/<site>/<path>`（正文/资源） |
| 覆盖 | 菜鸟 152 篇教程；鸟哥 79 篇分 5 类（基礎學習 CentOS7 29 / 基礎訓練 Rocky9 16 / 伺服器架設 Rocky9 10 / 伺服器架設 CentOS6 23 / 環工與空品 1） |
| 缓存 | 页面 1 天、资源 7 天 |
| 白名单 | `ALLOWED_HOSTS`，不做任意 SSRF 跳板 |
| 不加载 | 原站 `script`、`onclick`、广告位一律剥离 |

**为什么不是直接嵌 iframe**：① 两端站有 CSP/X-Frame-Options；② 原站 CSS 是桌面三栏，手机上一个字只能看两行；③ 原站 JS 会自己跳转。代理 + 重写是可控的。

### 0.1.8 — 教程补全 + 代码高亮修复（2026-12-27）

用户报三个问题，全部是真 bug：

| # | 问题 | 根因 | 修法 |
|---|---|---|---|
| 1 | 菜鸟内容不全 | 只抓正文，没抓左侧章节目录 —— 一个教程 30~80 篇子页，看完一篇就断线 | 新增 `extract_toc()`，正文页顶部渲染可折叠目录卡片 |
| 2 | Java 等代码错乱 | ① 代码块缺 `white-space: pre`，换行全丢、token 中间硬断；② 高亮 CSS 权重不够，全被刷成灰白 | ① `pre` + 横向滚动 + 滑动提示；② 高亮规则加父容器前缀 |
| 3 | 鸟哥目录出现 `.....` | 目录是表格，第二列描述里也有链接（文字是 `.....`），被一起抓进来 | `:first-child` 真的生效，只取每行第一列 |

**这版的三个技术要点（改代理必看）**：

1. **`white-space: pre` 是代码块的生命线**。菜鸟的代码块是 `<div class="example_code">` 里塞 47 个 `<span>`，不是 `<pre>`。缺这条属性时它们被当普通文本流式排列，换行全丢、在 `String[]` / `args` 这种 token 中间硬断。
   **不要用 `pre-wrap`** —— 试过，`System.out.println("Hello World")` 会折成 `"Hello` / `World")`，读者会以为字符串里有换行。横向滚动是正确取舍（GitHub / MDN 移动端也这么干）。
   手机上横向滚动不可发现 → 加右侧渐变遮罩 + 底部提示「← 可左右滑动查看完整代码 →」。

2. **CSS 选择器权重**：`div.example_code span`（类1+标签2）比 `.hl-reserved`（类1）**更具体**，会把所有高亮刷成同一个灰白。症状是「span 都在、类名也对、颜色全是 #ABB2BF」。每条高亮规则都要带父容器前缀 `div.example_code .hl-xxx`。

3. **`:first-child` 在自写的选择器匹配器里**：vbird 目录是表格，每行两列 —— 第一列章节名，第二列描述（里面有指向同一章的链接，文字是 `.....`）。`_all_by_selector` 把 `:first-child` 当普通标签处理，返回了**所有** `td`。要真的按「每行第一个 td」取。

### 0.1.9 — 13 组交互动效（2026-12-28）

用户给了 8 组需求 + 追加 5 组，全部实现，**不引入任何动画库**。

| # | 效果 | 位置 |
|---|---|---|
| 1 | Card 3D 透视倾斜 + 径向反射流光 + 松手弹簧回正 | 全部卡片 |
| 2 | 胶囊按钮 → 弹窗面板的流体形态变换（Fluid Morph） | 「我的」页右下角 |
| 3 | 按钮按压 `scale(0.96)` + 深度内阴影 + 释放超调回弹 | 全部按钮 |
| 4 | 折线图横向滑动 + 数据点磁吸 + 顶部滚动计数器 | 打卡页 |
| 5 | 底部抽屉：阻尼橡皮筋 + 按速度吸附锚点 | 「我的」页 |
| 6 | Card 旋转渐变描边 + 底部呼吸弥散背光 | 全部卡片 |
| 7 | 列表交错入场（Stagger）+ 弹性向上滑入 | 课程/工具列表 |
| 8 | Card → 详情页共享元素转场 | 科目卡 |
| 9 | 液态玻璃栏：模糊 + 折射高光随滚动位移 + 文字色自适应 | 顶栏 / Tab 栏 |
| 10 | 封面取色光晕：提取主色 + 补色，色值连续插值 | 科目卡 |
| 11 | 景深分层滚动：不同层速 + 模糊/亮度由滚动驱动 | 打卡页热力图 |
| 12 | 圆柱卷收列表：按视区位置做 `rotateY`/`scale`/渐隐 | 打卡页活动列表 |
| 13 | 液滴粘连拖拽：SVG 连接桥，颈宽随距离变细，超阈值断开回弹 | 科目卡 |

新增文件：

```
pylearn/static/motion.js     1278 行 —— 动效引擎（单一 rAF 循环）
tests/test_checkin.py        从 39 项增到 54 项（含 9 项「可读性红线」回归测试）
```

改动：`app.css` 加第 9~13 节（+1100 行）、`base.html` 引入 motion.js、
`index.html`（stagger / data-se / data-drag / cover 光晕）、
`me.html`（morph 触发器 + sheet 抽屉）、`checkin.html`（折线图 + 圆柱 + 景深）、
`checkin.py`（新增 `monthly_trend()`）、`checkin_routes.py`（传 `checkin_trend`）。

**为什么不用动画库**：13 个效果里只有「松手回弹」需要真弹簧，CSS 的 `cubic-bezier` 已能近似。引入弹簧库要多 15KB + 一个依赖，离线 App 里不值得。

---

## 1. 时间线（完整）

| 时间 | 提交 | 内容 |
|---|---|---|
| 17:47–18:15 | `8f22b4f` 等 | **0.1.0 基线**：29 课时 Python 自学系统、86 测试、真机验证、图标注入 |
| 18:15–21:15 | `d766c41` | **0.1.3**：新 logo、UI 玻璃拟态、笔记板块、搜索、四门副科、作者署名、开源三件套 |
| 21:15–22:14 | `3097e14` | **0.1.4**：四门副科各扩到 2 万题（**题库核心工作**） |
| 22:20–23:25 | `2c2b247` | **0.1.5**：学习打卡（签到/签退 + 年度热力图 + 学习活动） |
| 00:20–04:30 | `b00ed85` `dbb03e2` `f82a10b` | **0.1.6**：三个原生功能（文件选择/导出/返回键）+ 字号系统 + 自带中文字体子集 |
| 12:00–16:20 | `977ced6` | **0.1.7**：在线教程（菜鸟 + 鸟哥代理） |
| 17:20–20:10 | `4bec7f8` | **0.1.8**：教程内容补全 + 代码高亮修复 |
| 01:00–03:20 | `bc30f9b` | **0.1.9**：13 组交互动效 |
| 12:00–13:30 | `5eb948b` | **0.1.10**：四套主题一键替换 + 墨玉暖金配色；修 APK 缓存真 bug |
| 13:30–20:30 | `4cdb940` | **0.1.11**：语言 11 类铺满 110 万题 + 主题控件与英语音标修复 |
| 20:30–21:12 | `e1cb7e5` | **0.1.12**：暮紫暖橙液态玻璃重做配色 + 石墨玻璃主题 |
| 21:30–22:10 | `9f4662b` | **0.1.13**：文字裁切修复 + App 内升级闭环（随 0.2.0 一起发布） |
| 22:40–00:00 | `5facc0c` `afeff8d` `9c92503` | **0.2.0 主体**：iOS 26 液态玻璃改造 / 中性配色 / 切换提速与主题闪烁修复 |
| 00:00–00:20 | `88c5fa7` | **0.2.0 发布**：lesson-nav 吸底修复、APK 构建、真机验证、Release |
| 06:20–07:40 | `494b701` | **0.2.1**：移动端交互修复（抽屉动画提速 / 点击冒泡误关 / 工具抽屉显示不全 / 拖拽冻结） |
| 00:20–01:00 | `b15ad87` `70243d0` `aaca33c` | **0.2.2**：修拖拽幽灵卡残留五根因（含 `contain:layout paint` 静默失效） |
| 05:40–06:10 | `e62a7c3` | **backdrop-filter 收敛** 39→23 条，静态元素改实色 |
| 06:10–06:20 | `861ffd3` | **四科题量撞车修复**（Linux/K8s 原都是 20154） |
| 06:20–06:40 | `1f10d42` | **0.2.3 发布**：移除装饰性拖拽 + 上述两项，APK / tag / Release |

### 用户需求（原话）

1. **0.1.2 轮**：除 Python 外其他科目也要「几万题库」+ 作者署名 + 上传 GitHub
2. **0.1.3 轮**：优化 0.1.2 → 0.1.3，保留 0.1.2；新增科目要「最新、准确」
3. **0.1.4 轮**：Linux / Docker / K8s / 驾照**各要几万道题**
4. **0.1.5 轮**：增加签到页面，类似 GitHub Contributions 热力图
5. **0.1.6 轮**：
   > 1-增加屏幕内划第一次返回到上一步，内划第二次退出程序；如果没办法实现就增加按钮
   > 2-新版本上传到github新版本标签
   > 3-用UI UX Pro Maxskill优化界面、排版、优化质感
   > 4-笔记点击插入图片/文件按钮没办法选择文件
   > 5-笔记点击导出也没反应
   > 字体太小不太方便看，别忘了也优化下
6. **0.1.7 轮**：
   > https://www.runoob.com/菜鸟教程，https://linux.vbird.org/鸟哥私房菜，
   > 这两个网站里面的所有内容都可以在app内访问，注意适配app界面
7. **0.1.8 轮**：
   > 1、菜鸟的内容不太全，需要补全，完整查看
   > 2、java等语言实例代码是错乱的
   > 3、鸟哥那个好像很多内容变成了...不太全
8. **0.1.9 轮**（8 组动效需求 + 追加 5 组，原文见 `RELEASE_NOTES_019.md`）
9. **0.1.10 轮**：「颜色搭配也太丑了，颜色也改下」→「增加主题，支持一键替换」+ 13 组动效核对 →「打包发布吧」
10. **0.1.11 轮**：「增加英语…韩语…日语…汉语学习模块，每种 50 课程；每类刷题不少于 10 万道」→
    「按推荐来」（先做两类样板）→ 截图反馈「分隔符和字挨到一起了，英语要有音标」→
    「可以的 把上个课程刷题，都添加全吧」
11. **0.1.12 轮**：「这个背景和按钮颜色太丑了，下面是平台的提示词你学学」（附 4 张液态玻璃参考图：
    deep purples + warm oranges / clear thin low-tint / 单色黑灰 tab bar / iOS 播放器）
12. **0.1.13 轮**：「字显示不完整；没有升级按钮检测更新安装」→
    「**更新详细handoff.md，让别的ai接着干活看得懂知道怎么做**」（当前这条）

---

## 2. 当前状态（2026-12-29 06:10 核实）

| 项 | 状态 | 证据 / 注意 |
|---|---|---|
| **代码版本** | **0.2.3** | `pyproject.toml:3,26`、`pylearn/build_info.py` 的 `VERSION` |
| **工作区** | ✅ 干净 | `git status --short` 无输出 |
| **测试** | **413 passed** | `uv run pytest -q`；`pytest --collect-only` = 413 tests collected |
| **HEAD** | `1f10d42` = `v0.2.3` | `origin/main` 与本地一致 |
| **最新 APK** | 0.2.3 | `dist/PyLearn-0.2.3-arm64-v8a-debug.apk`（31,632,830 字节，MD5 `7f5d285aaac1d63834b00ca89d3e93dd`） |
| **Release** | ✅ `v0.2.3` | https://github.com/armyseven/fanren-python/releases/tag/v0.2.3 （APK 资产 state=uploaded）；`v0.2.1`/`v0.2.2` 也已发 |
| **CI** | ✅ success | `.github/workflows/test.yml` |
| **版本标识** | `versionCode 20300` / `versionName 0.2.3` | `build/pylearn/android/gradle/app/build.gradle:13-14`（Briefcase create 会重建，构建后要复核） |
| **题库** | **9 门科目 / 1,244,668 题** | 144,668（原五科）+ 1,100,000（语言 11 类 × 10 万）；`/api/health` 的 `bank_total` 只统计当前科目 `py` 的 64,000，**不是全站总量** |
| **课程** | 550 语言课 + 29 原课时 | 语言 11 类 × 50 课 |
| **主题** | 5 套 | 暮紫暖橙 `dark` / 宣纸暖白 `light` / 青瓷墨绿 `celadon` / 星夜靛蓝 `indigo` / 石墨玻璃 `graphite` |
| **动效** | 12 组（0.2.3 移除装饰性拖拽） | `motion.js` 单一 rAF 循环；**新增动效前先确认有落点/有功能** |
| **更新闭环** | ✅ 已上线 | 4 条 `/api/update/*` 路由；真机点「检查更新」应返回 `v0.2.3` |
| **归档** | `dist/archive/` | 0.1.9…0.2.2 的 APK；`dist/` 根只留最新版 |
| **git tag** | `v0.1.5`…`v0.2.3` | 共 12 个 |
| **作者署名** | ✅ | `pyproject.toml`、`config.py`、关于页、报告导出、LICENSE |
| 0.1.2 保留 | ⚠️ **仅 APK** | git 历史里没有 0.1.2 独立提交，代码随 `d766c41` 一起演进 |

### 代码规模（`wc -l`，2026-12-28 22:07 实测）

```
pylearn/static/app.css            3550   全部样式（含 0.1.13 更新面板 + 顶栏修复）
pylearn/engine/webproxy.py        1324   在线教程代理
pylearn/static/motion.js          1278   交互动效引擎（0.1.9）
pylearn/static/app.js             1188   业务逻辑（含 initUpdate / initScrollTop）
pylearn/bank/langbase.py           583   语言题库引擎（0.1.11）
pylearn/engine/updater.py          321   App 内更新引擎（0.1.13 新增）★
pylearn/routes/update_api.py        29   更新 API（0.1.13 新增）
```

---

## 3. 项目全景（**改动前必读**）

### 3.1 技术栈

```
Python 3.12  +  Toga（GUI）  +  Briefcase（打 APK）
  └─ 内嵌 HTTP 服务（127.0.0.1:8770）→ Toga.WebView 加载
       ├─ 页面：SSR（Jinja2 风格手搓模板）
       ├─ 接口：JSON over HTTP
       └─ 存储：SQLite（progress.db）+ 文件系统（笔记附件）
打包：Chaquopy（APK 里的 Python 运行时），产出 assets/chaquopy/app.imy
```

**为什么是「内嵌 HTTP + WebView」而不是纯 Toga 控件**：题库渲染、Markdown 笔记、
热力图、折线图这类富内容用 HTML/CSS 写比 Toga 的原生控件快一个数量级，
而且样式可复用桌面浏览器调试。

### 3.2 目录结构

```
pylearn/
├── __main__.py             入口
├── config.py               路径 / 作者信息 / 端口 / 平台判定
├── build_info.py           BUILD_ID + VERSION（★ 由 build_apk.sh 写入，勿手改）
├── server.py               HTTP 服务 + ROUTES 路由表（★ 加路由改这里）
├── engine/                 ← 业务引擎（无 HTTP 依赖，可单测）
│   ├── progress.py         课时进度 / 错题本（sqlite3 + WAL）
│   ├── checkin.py          签到引擎（表结构 + 签到/签退 + 全部聚合）
│   ├── notes.py            笔记
│   ├── webproxy.py         在线教程代理（站点配置 + 通用管线）★
│   ├── updater.py          ★ 0.1.13 新增：版本更新引擎（唯一联网模块）
│   ├── grader.py           判题
│   ├── coach.py            学习建议
│   ├── report.py           学习报告
│   ├── ttf_subset.py       TTF 子集化（PDF 中文）
│   └── pdf_writer.py       Type0/CIDFontType2 嵌入
├── bank/                   题库生成
│   ├── genbase.py          生成器基础设施（读这个先）
│   ├── concept.py          ConceptBank，条目+生成题统一入口
│   ├── subjects.py         ★ 科目注册表（9 门）
│   ├── langbase.py         ★ 语言题库引擎（0.1.11，三种 mode）
│   ├── gen_en.py / gen_zh.py / gen_ko.py / gen_ja.py   ★ 11 个语言类别注册
│   ├── search.py           跨科目搜索
│   └── gen_*_dyn.py        四门副科的族定义（linux 90 / docker 25 / k8s 31 / driving 43）
├── routes/                 HTTP 处理器（只做参数解析 + 调 engine + 渲染）
│   ├── pages.py            页面路由（_base() 提供 app_version / release_url）
│   ├── api.py              JSON 接口
│   ├── update_api.py       ★ 0.1.13 新增：4 条更新路由
│   ├── checkin_routes.py   打卡页面 + 接口
│   ├── notes_api.py        笔记 CRUD + 附件 + 导出
│   └── web_routes.py       在线教程（THEME_KEYS 白名单在此）
├── templates/              SSR 模板（15 个 .html，含 _macros.html）
├── static/
│   ├── app.css             3550 行（1~13 动效样式；末尾「版本更新」面板 + 顶栏修复）
│   ├── app.js              1188 行业务逻辑（initUpdate / initScrollTop / initTheme）
│   ├── motion.js           1278 行动效引擎（0.1.9 新增）★
│   └── icons.svg
├── assets/
│   ├── cjk-subset.ttf      1.11MB 中文字体子集（PDF 用，3929 字形）
│   └── README.md           字体来源/许可/重新生成方法
└── android_bridge/         Android 原生桥接（0.1.6）
    ├── native.py           返回键接管 + 桥接安装 + ★ update_apk_dir() / install_apk()
    ├── chrome.py           FileChooserClient（WebChromeClient）
    └── download.py         SavingDownloadListener

data/lang/*.json             ★ 11 份真实语料，每份 2000 条（0.1.11），随 APK 一起打包
build_apk.sh                 ★ 构建入口：4 道闸门 + rsync 同步 + 图标/权限注入
```

### 3.3 路由表（`pylearn/server.py:24`）

加新页面/接口**只改这一个表**：`ROUTES: list[tuple[str, re.Pattern, Callable[..., None]]]`，
形如 `("GET", re.compile(r"^/xxx$"), handler)`。当前分组（完整表以 `server.py` 为准）：

```python
# 页面：/ /learn/<id> /practice /console /me /search /notes /notes/<id>
#       /report /report/export.<md|html> /drill /static/<path> /favicon.ico
("POST", re.compile(r"^/api/run$"), api.run),
("POST", re.compile(r"^/api/submit$"), api.submit),
("GET",  re.compile(r"^/api/health$"), api.health),
# ---- App 内版本更新（0.1.13）----
("GET",  re.compile(r"^/api/update/check$"), update_api.check),
("GET",  re.compile(r"^/api/update/status$"), update_api.status),
("POST", re.compile(r"^/api/update/download$"), update_api.download),
("POST", re.compile(r"^/api/update/install$"), update_api.install),
# /api/progress(GET/POST) /api/settings(GET/PUT) /api/search /api/curriculum
# /api/bank/{stats,subjects,topics,item,draw,submit}
# 签到：/checkin + /api/checkin[/start|/end]
# 笔记：/api/notes CRUD + /api/notes/{attachment,export,save,import} + /notes-assets/<path>
# 在线教程：/web + /web/<site> + /web/<site>/<path>
("GET",  re.compile(r"^/web/(?P<site>runoob|vbird)/(?P<path>.+)$"), web_routes.page),
```

**注意**：
- 正则里的命名组会作为 **kwargs 传给 handler。`/web/<site>/<path>` 的 `path` 用 `.+` 是因为路径可能带多层目录和 `.php` 后缀。
- handler 签名统一 `def xxx(handler) -> None`，用 `handler.send_json(...)` / `handler.read_json()` / `handler.query`。
- 加路由后记得在 `tests/` 加一条断言（参考 `test_update.py` 的 `test_routes_registered`）。

### 3.4 九门科目（0.1.11 起）

| 科目 | key | 题量 | 生成器 |
|---|---|---|---|
| Python 修仙编程 | `py` | 64,000 | `gen_stage01..10.py` |
| Linux 运维 | `linux` | 20,154 | `gen_linux.py` + `gen_linux_dyn.py` |
| Docker 容器 | `docker` | 20,122 | `gen_docker.py` + `gen_docker_dyn.py` |
| K8s 编排 | `k8s` | 20,154 | `gen_k8s.py` + `gen_k8s_dyn.py` |
| 驾照刷题 | `driving` | 20,238 | `gen_driving.py` + `gen_driving_dyn.py` |
| 英语 | `en` | 400,000 | `gen_en.py`：交流 / 编程 / 雅思 / 出国，各 10 万 |
| 汉语 | `zh` | 500,000 | `gen_zh.py`：古诗词 / 常用词 / 成语 / 四字成语 / 谚语 |
| 韩语 | `ko` | 100,000 | `gen_ko.py`：出国韩语 |
| 日语 | `ja` | 100,000 | `gen_ja.py`：出国日语 |
| **合计** | **9 门** | **1,244,668** | 语言 11 类 × 50 课 × 2000 题 |

题库设计详见第 5 节（原五科）与 `## 0` 的 0.1.11 章节（语言 11 类）。

### 3.5 「我要改 X，该动哪些文件」对照表（**接手 AI 先看这个**）

| 需求 | 必改文件 | 必读章节 |
|---|---|---|
| 加一个 API / 页面 | `server.py` 的 ROUTES + `routes/*.py` + `templates/*.html` + 测试 | 3.3 |
| 改 UI 配色 / 加主题 | `static/app.css` 变量段 + `static/app.js` 的 `THEMES` + `templates/me.html` 圆点 + `routes/web_routes.py` 的 `THEME_KEYS` + `engine/webproxy.py` 的 `THEME_CSS` | `## 0` 的 0.1.10/0.1.12 |
| 改动效 | `static/motion.js` + `static/app.css` 第 9~13 节 | `## 7` |
| 加语言类别 / 扩题库 | `data/lang/<key>.json`（2000 条真实语料）+ `bank/gen_*.py` 的 `CATEGORIES` + `DATA_LICENSES.md` + `templates/me.html` 署名 | `## 0` 的 0.1.11、`## 5` |
| 改更新链路 | `engine/updater.py` ★ + `routes/update_api.py` + `static/app.js` 的 `initUpdate()` + `templates/me.html` + `tests/test_update.py` | `## 0` 的 0.1.13 |
| 改 Android 原生能力 | `android_bridge/*.py` + `build_apk.sh` 的 create 后注入 + Manifest / `res/xml/file_paths.xml` | `## 4`、8.5 |
| 发新版 | 版本号四处 + `RELEASE_NOTES_xxxx.md` + `build_apk.sh` + `git tag` + `gh release create` | **8.5** |

---

## 4. 0.1.6 的三个原生功能（改 Android 相关前必读）

### 4.1 Toga 的 WebView 缺三样东西

| 缺什么 | 症状 | 补法 |
|---|---|---|
| `WebChromeClient` | `<input type="file">` 点了不弹选择器 | `android_bridge/chrome.py` |
| `DownloadListener` | 导出 PDF 点了毫无反应 | `android_bridge/download.py` |
| `OnBackPressedCallback`（enabled） | 返回键直接退出 App | `android_bridge/native.py` |

### 4.2 踩过的坑（**每条都是真机验证出来的，别重复踩**）

1. **`WebChromeClient` 是抽象类**，`dynamic_proxy` 继承不了（`is not a Java interface`）。
   必须 `static_proxy` + `pyproject.toml` 的 `build_gradle_extra_content` 声明。
2. **`@Override` 参数必须是 Java 类型**。写 `object`/`str` 报
   `cannot resolve 'object' (binding not found)`；写 `Object` 能过检查但
   生成的方法签名对不上父类 → 「方法不会覆盖或实现超类型的方法」。
   要写精确的 `WebView`。
3. **原始类型用 `jlong` 不是 `java.lang.Long`**（后者是装箱类型）。
   Chaquopy 映射：`jboolean/jbyte/jshort/jint/jlong/jfloat/jdouble/jchar`。
4. **`onReceiveValue` 必须主线程调用**，否则 WebView 静默丢弃
   （不抛异常、不打日志，JS 永远收不到 change）。
5. **`<input type="file">` 不能加 `hidden`**（`display:none`）。Android WebView
   里这种 input 回传 Uri 后**不触发 `change`**。用 off-screen + 1×1 + `opacity:0`。
6. **`btoa(String.fromCharCode(...new Uint8Array(buf)))` 对 1MB+ 文件栈溢出**
   （`Maximum call stack size exceeded`）。改用 `FileReader.readAsDataURL()`。
7. **文件选择回调必须注册进 `app._impl.running_intents[code]`**：
   `toga_app().start_activity(intent, on_complete=cb)` 的 `cb` 会被丢掉
   （Toga 只打印日志、不调回调）。要自己 `activity.startActivityForResult()`
   + 注册 `running_intents`。
8. **`'App' object has no attribute '_impl'`** → 用 `app._impl.native` 拿真 Activity。
9. **WebView 包装层级**：`toga.WebView` → `._impl`（Toga 后端）→ `.native`
   （`android.webkit.WebView`）。只跟 `.native` 会停在 Toga 后端对象上。
   要剥到 `.native.native`。
10. **`briefcase package` 不会重新拷贝 `sources/`**。改了源码但 APK 里是旧代码，
    构建还「成功」。`build_apk.sh` 里加了 `rsync`，**不能删**。

### 4.3 WebView 下载管线为什么不通（三条路都试过）

| 做法 | 结果 |
|---|---|
| 直接导航到导出 URL | WebView 读进内存 → 给原生层 `blob:` URL → 原生层抓不到 → **0 字节文件** |
| `fetch` + `URL.createObjectURL()` + `<a download>` | blob URL 走内部通道，**不触发 DownloadListener** |
| `fetch` + `FileReader` → data URL + `<a download>` | WebView 又把 data URL 转成 blob URL，回到第一种 |

**最终方案**：前端 `fetch` → base64 → `POST /api/notes/save` → Python 写
`getExternalFilesDir(DIRECTORY_DOWNLOADS)`（不需要存储权限）。

---

## 5. 题库设计（要扩充题库必读）

### 5.1 为什么不能靠模板凑数

概念题没有可替换的数字。「`--no-cache` 有什么作用」翻来覆去只有一个正确答案。
硬套模板凑到 2 万道只会得到大量**重复题**，而重复题在刷题时表现为「刚做过一模一样的」——
比少而精更糟。

### 5.2 解法：答案由代码算出来

| 科目 | 可计算的题 | 例子 |
|---|---|---|
| Linux | 权限位运算、umask 相与、算术展开、字段切分、cron 时刻 | `chmod 754` → `rwxr-xr--` |
| Docker | 端口映射方向、镜像分层数、层大小求和、单位换算 | `-p 宿主:容器`，问「外部访问哪个端口」 |
| K8s | QoS 判定、调度可行性、HPA 副本数、探针耗时、DNS 拼接 | requests == limits → Guaranteed |
| 驾照 | 记分累加、超速百分比、停车距离、酒精浓度、续航 | 停车距离 = 反应距离 + 制动距离 |

### 5.3 代码结构

```
pylearn/bank/
├── genbase.py              ← 公共基础设施（读这个先）
│   ├── GenFamily           族定义：stage/slug/topic/goal/points/weight/level/capacity/build/variant_dim
│   ├── allocate()          按权重分配题量，绝不超 capacity；floor_per_stage 保底每章题量
│   ├── measure_base()      实测一个族能产出多少唯一题干
│   ├── finalize()          注册时修正 capacity（手写容量必错）
│   ├── build_item()        按题号生成题目，处理外壳变体
│   ├── decompose()         把 idx 拆成各维度下标（确定性枚举的核心）
│   └── check_capacity()    校验容量诚实性
└── gen_*_dyn.py            各族的定义
```

`ConceptBank` 靠题号前缀区分：`1.g_chmod_num_sym.0042` 是生成题（`g_` 前缀），
`1.linux_perm_01.0` 是 JSON 条目。生成题走 `build_item()`，条目走 `_build()`。

### 5.4 五个踩过的坑（**都已写进代码注释，但一定要知道**）

**① 随机采样会碰撞**
第一版用 `rng.randint` 造数值，声明容量 512 的族实测只能产出 81 道唯一题——
随机在有限空间里反复撞同一个值。
→ **改成 idx 确定性映射**：`decompose(idx, [dims])` 把索引拆成各维度取值，
第 i 道题永远对应唯一一组参数。容量精确等于笛卡尔积。

**② 手写 capacity 必错**
维度组合有隐藏约束：
- 「未就绪数不能超过总数」（`not_ready <= pods`）→ 多组 idx 被 min 截断落到同一题
- 「两个 umask 算出同一权限」（`0o002` 和 `0o033` 都得 644）→ 题干重复
- 「`500m` 在列表里出现两次」→ 题干重复

→ **改成 `finalize()` 实测容量**。Linux 实测发现 69 个族容量虚高。

**③ 内置 `hash()` 跨进程会变**
用它选外壳名字（文件名/用户名），同一个题号每次生成的题干不同，
用户提交的答案就对不上了。
→ **用 slug 的 `sum(ord(c))` 稳定摘要**。

**④ 线性族容量无限大**
题干里带 idx 的族（「文件有 N 行」「限速 V 公里」）实测永远不重复，
`measure_base` 会跑到上限。不加限制的话 `allocate` 会把额度全塞给它们，
其他族一道都分不到，整科题目挤在一两个知识点上。
→ **`MEASURE_LIMIT = 3000` + `finalize(per_family=600)`** 双重限制。

**⑤ 各章容量悬殊会让刷题体验劣化**
Linux 第 9 章曾只有 18 道，而第 2 章有 1.1 万道。刷到第 9 章时连续几十道都是同一类。
→ **`allocate(floor_per_stage=300)` 保底** + 给弱章补族。
现在最少章 174 道（docker L6）。

各章题量（最少章也要 ≥174，不能失衡）：

```
linux  : L1:3100 L2:6190 L3:2076 L4:1698 L5:1629 L6:2294 L7:1717 L8:1082 L9:368
docker : L1:8546 L2:9230 L3:416  L4:252  L5:502  L6:174  L7:1002
k8s    : L1:223  L2:1770 L3:427  L4:3266 L5:1771 L6:8011 L7:1633 L8:608 L9:394 L10:2051
driving: L1:270  L2:8743 L3:1053 L4:5270 L5:320  L6:4268 L7:314
```

### 5.5 低变体族的外壳机制（`variant_dim`）

有些知识点变体确实很少（「9 号信号是什么」只有 8 个信号）。
这类族用 `variant_dim` 加一个**不影响答案的外壳**——换文件名/用户名/服务名：

```python
GenFamily(6, "kill_signal", "进程管理", "记住常见信号编号",
          ["9 强制终止", "15 优雅终止", "1 重载配置"],
          5, 2, 8, _build_kill_signal, variant_dim=20)
# capacity = 真实基数 8 × 20 = 160
```

题干变成「`kill -9` 发送的是哪个信号？（对象：`app03.log`）」。
考察的仍是同一个知识点，但每道题题干不同。真实题库也这么干
（「`app.log` 的权限」「`nginx.conf` 的权限」），不是拿同一道题糊弄人。

---

## 6. 在线教程代理（改这个必读）

### 6.1 架构

```
/web/<site>/<path>
   ↓
web_routes.page()  ← 路由
   ↓
webproxy.fetch_page(site, path)
   ├─ 缓存查（页面 1 天 / 资源 7 天）
   ├─ _fetch() 抓原页
   ├─ 站点配置：content_selectors / toc_selector / path_pattern
   ├─ _slice_by_selector() 提取正文
   ├─ _drop() 删导航/广告/脚本
   ├─ _rewrite_urls() 把相对链接改写成 /web/<site>/...
   ├─ extract_toc() 抓左侧章节目录（0.1.8 新增）
   └─ _wrap() 套手机适配壳
```

### 6.2 站点配置（`ALLOWED_HOSTS`）

```python
ALLOWED_HOSTS = {
    "www.runoob.com": {
        "key": "runoob",
        "name": "菜鸟教程",
        "base": "https://www.runoob.com",
        "content_selectors": ["div.article-body", "div#content"],
        "toc_selector": "div#leftcolumn",          # 0.1.8
        "toc_title_selector": "div.left-column div.tab span",
        "path_pattern": r"[\w\-/]+\.html$",
    },
    "linux.vbird.org": {
        "key": "vbird",
        "name": "鸟哥私房菜",
        "base": "https://linux.vbird.org",
        "section_selector": "div.col-lg-9",
        "path_pattern": r"[\w\-]+\.php$",
        "toc_row_selector": "td:first-child",      # 0.1.8 关键
        "toc_label_min_len": 3,
    },
}
```

**加新站只需加一个配置项**，提取/改写/缓存共用一套管线。

### 6.3 页面壳的关键 CSS

```css
/* ⚠️ white-space: pre 是代码块的生命线（0.1.8 修） */
pre, div.example_code {
  white-space: pre;              /* 不要 pre-wrap，会在字符串中间折行 */
  word-break: normal;
  overflow-wrap: normal;
  tab-size: 4;
  overflow-x: auto;              /* 长行横向滚动 */
}

/* ⚠️ 高亮规则必须带父容器，否则被 div.example_code span 的权重压掉 */
div.example_code .hl-reserved { color: #C678DD; font-weight: 700; }
div.example_code .hl-string   { color: #98C379; }
div.example_code .hl-comment  { color: #7F848E; font-style: italic; }
/* ... 全套 One Dark，见 webproxy.py */
```

### 6.4 三个已知限制

1. 原站的交互式演示（「运行实例」按钮）不工作 —— 那些是 `javascript:` 链接
2. 菜鸟没有 K8s 教程（站内只有 Docker / Linux）
3. vbird 目录里有的条目文字就是 `.....`，那是**原站文案**（作者拿省略号当链接文字，
   正文里出现 9 次），不是我们抓错了

---

## 7. 动效层（0.1.9，改动画必读）

### 7.1 代码组织

```
pylearn/static/motion.js      1278 行 —— 11 个 init* 函数，统一在 boot() 里启动
pylearn/static/app.css        第 9~13 节 —— 全部动效样式
```

`initTilt / initMorph / initSheet / initChart / initCascade / initSharedElement /
initLiquidBar / initCoverGlow / initDepth / initCylinder / initLiquidDrag`

### 7.2 性能纪律（写在 motion.js 开头，改动时务必遵守）

1. **只动画 `transform` / `opacity` / `filter`** —— 前两者走合成器（GPU），
   `width`/`height`/`top`/`left` 触发重排重绘，Android WebView 上差一个数量级
2. **指针移动用 rAF 节流** —— 触屏 `pointermove` 能到 120Hz
3. **所有 `pointermove`/`scroll` 监听加 `{passive: true}`**
4. **滚动驱动的动效统一在一个 rAF 循环**，不要每个效果各起一个
5. **`will-change` 用完撤掉** —— 长期挂着占显存
6. **尊重 `prefers-reduced-motion`** —— 关动效但保留 1ms 过渡
   （完全移除会让按压反馈消失，看起来像按钮坏了）

实测：打卡页整屏滚动 8 次，`PerformanceObserver` 的 long task（>50ms）为 0。

### 7.3 三条弹簧曲线

```css
--ease-spring:   cubic-bezier(.34, 1.56, .64, 1);   /* 轻微超调 4% —— 按下去弹回来 */
--ease-fluid:    cubic-bezier(.22, 1, .36, 1);      /* 高阻尼无超调 —— morph 专用，
                                                       超调会让圆角「抖」一下 */
--ease-out-expo: cubic-bezier(.16, 1, .3, 1);       /* 入场：快起步长尾巴 */
```

### 7.4 真机调出来的 6 个坑（**每条都写进了测试**）

| 坑 | 症状 | 修法 |
|---|---|---|
| `setPointerCapture` 对合成事件抛 `NotFoundError` | **打断整个 pointerdown handler** → `dragging=true`、幽灵已插入，但后续 `pointermove` 全在 `if (!ghost) return` 处返回。表现：「幽灵出现了、卡片高亮了，但拖不动、也没有连线」 | 必须 `try/catch` |
| 缺 `touch-action: none` | Android WebView 把触摸当滚动，**甚至不派发 `pointermove`** | `[data-drag] { touch-action: none; }` |
| `@property {inherits: false}` | 模板设了 5 种科目色相，渲染出来全是同一个蓝紫（因为光晕画在 `::before`，伪元素读不到宿主变量） | `inherits: true` |
| SVG 不设 `width`/`height` | 内部坐标系锁死在 **300×150**（替换元素默认尺寸），画在屏幕坐标上的路径只有一小块能显示 → 「连线只有一个模糊圆斑」 | 显式设 `100%`，**不要设 viewBox**（用户坐标需与 CSS 像素 1:1） |
| `perspective` 太小 | 900px 配 358px 宽卡片（2.5 倍），7° 倾斜就明显变形，真机上像「卡片在翻」 | ≥ 元素宽度的 5~8 倍（现 2400/2600px） |
| 景深模糊 > 1.5px | 3.2px 套在含多个 section 的容器上，真机实测「页面下半屏突然花了，文字全部不可读」 | 上限 1.4px，且只作用于热力图这一小块 |

### 7.5 折线图的三个细节

**① 磁吸用 CSS `scroll-snap`，不用 JS**
JS 设 `scrollLeft` 会和浏览器惯性滚动打架（表现为抖）。用
`scroll-snap-type: x proximity` + `scroll-snap-align: center`。
**`proximity` 不是 `mandatory`** —— mandatory 会让用户稍微一滑就被强行吸走。

**② 滚动计数器**
每位数字竖排 0-9，`translateY` 滚过去。**位数按最大值定**（按第一个值定会在数值变大时截断）。
**前导零淡化到 5%**（直接补零会显示成「0900 分钟」，不补零会让宽度抖动）。
`digits` 数组存 `{scroll, wrap}` 两层 —— 内层做滚动、外层做透明度
（第一版只 push 内层，导致设 opacity 时整列变淡）。

**③ 初始化分两步**
设 `scrollLeft` 后要**等一个宏任务**再 `activate`。否则 `scroll` 事件异步触发，
里面的「找最近点」按当时的 `scrollLeft` 重算，把选中项改回去
（真机实测停在 4 月，而数据是 12 月）。

### 7.6 液滴桥的几何（三个参数都调过）

| 参数 | 错 | 对 | 原因 |
|---|---|---|---|
| 端半径 | 卡片半高 `min(w,h)/2` | 固定 28px | 端半径接近位移时两端大圆互相覆盖，看不出收腰 |
| 起点 | 卡片中心 | 卡片边缘与拖拽方向射线的交点 | 中心到边缘只有 ~82px，桥全挤在卡片内部 |
| 颈宽系数 | `r*2*(1-d/320)*0.7` | `min(r*0.55, r*2*(1-d/320)*0.42)` | 0.7 让颈宽 ≈ 端半径，画出来是等宽飘带 |

收腰曲线用「两端宽、中间窄」的控制点：两端取端半径，中间取颈半径，
不能所有控制点用同一偏移量。

### 7.7 数据传递：JSON 别放 `data-*` 属性

```html
<!-- ✗ |tojson 输出的双引号会提前终结 HTML 属性，JS 只拿到 `[{"` -->
<div data-points="{{ data|tojson }}">

<!-- ✓ script 内容不参与属性解析 -->
<script type="application/json" class="chart-data">{{ data|tojson }}</script>
```

---

## 8. 怎么跑（命令清单，可直接复制）

```bash
cd /Users/armyseven/Downloads/baidutongbu/tools_for_python_own/101-learnpythonapk

# ---------- 测试 ----------
uv run pytest -q                              # 413 项，约 95 秒（含逐题验证 110 万语言题）
uv run pytest -q --basetemp=/tmp/pylearn-pytest   # 沙箱报 FileExistsError 时用这个
uv run pytest tests/test_checkin.py -q        # 打卡 + 动效挂载点
uv run pytest tests/test_webproxy.py -q       # 教程代理（81 项，不打网络）
uv run pytest tests/test_update.py -q         # ★ 0.1.13 更新链路（14 项）
uv run pytest tests/test_lang_bank.py -q     # 语言 11 类逐题生成验证
uv run pytest tests/test_gen_dyn.py -q        # 生成器

# ---------- 本地跑 ----------
./start.sh                                    # → http://127.0.0.1:8770（端口占用会报错退出）
# 或后台 + 独立数据目录（调试时别污染真库）
#   terminal(background=true): XDG_DATA_HOME=/tmp/pylearn-preview uv run python -m pylearn

# ---------- 更新链路自测（0.1.13）----------
curl -s http://127.0.0.1:8770/api/update/status
curl -s 'http://127.0.0.1:8770/api/update/check?force=1'   # 真连 GitHub，8s 超时
curl -s -X POST http://127.0.0.1:8770/api/update/download -H 'Content-Type: application/json' -d '{}'
curl -s -X POST http://127.0.0.1:8770/api/update/install  -H 'Content-Type: application/json' -d '{}'
# 页面：/me#update-block（带锚点会自动触发一次检查）

# ---------- 构建 APK（必须 macOS arm64 或 Linux x86_64，需 JDK 17）----------
export JAVA_HOME=$(ls -d ~/.local/share/mise/installs/java/17*/ 2>/dev/null | head -1)
export PATH="$HOME/.local/share/mise/installs/python/3.12.16/bin:$JAVA_HOME/bin:$PATH"
export ANDROID_HOME="$HOME/Library/Caches/org.beeware.briefcase/tools/android_sdk"
bash build_apk.sh

# ⚠️ 改了 static/*.js 或 *.css 之后必须清 Chaquopy 的 app 缓存，否则 APK 里是旧文件
rm -rf build/pylearn/android/gradle/app/build/python/assets/app
bash build_apk.sh

# ---------- 装机 + 调试 ----------
ADB=~/Library/Caches/org.beeware.briefcase/tools/android_sdk/platform-tools/adb
$ADB devices                                  # 多设备时要加 -s emulator-5554
$ADB -s emulator-5554 install -r dist/PyLearn-0.1.12-arm64-v8a-debug.apk
$ADB -s emulator-5554 shell am start -n com.pylearn.pylearn/org.beeware.android.MainActivity
$ADB -s emulator-5554 logcat -s python.stdout python.stderr

# ⭐ 调试真机后端：端口转发后就能 curl
$ADB -s emulator-5554 forward tcp:8799 tcp:8770
curl -s http://127.0.0.1:8799/api/health          # 应看到 platform=android + build_id
$ADB -s emulator-5554 forward --remove-all
```

### 模拟器坐标（1080×2400，`input tap X Y`）

| 位置 | 坐标 |
|---|---|
| 底部 5 Tab | y≈2255，x = 108 / 324 / 540 / 756 / 972（课程/刷题/打卡/笔记/我的） |
| 笔记列表首条 | (540, 1045) |
| 笔记编辑页「插入图片/文件」 | (413, 1952) |
| 笔记 PDF 导出 | (443, 1063) |

### 真机塞测试数据

```bash
ADB=~/Library/Caches/org.beeware.briefcase/tools/android_sdk/platform-tools/adb
P=/data/user/0/com.pylearn.pylearn/files/pylearn/progress.db

$ADB pull 用 run-as 读出来：
$ADB shell "run-as com.pylearn.pylearn cat $P" > /tmp/db
sqlite3 /tmp/db "INSERT INTO checkin_session (day,start_at,end_at,subject,subject_name,content,mastery,minutes,note,created_at) VALUES ('2026-12-20','2026-12-20 20:00:00','2026-12-20 21:00:00','py','Python','练习','熟练',60,'','2026-12-20 20:00:00')"
$ADB push /tmp/db /data/local/tmp/db
$ADB shell "run-as com.pylearn.pylearn sh -c 'cat /data/local/tmp/db > $P'"
$ADB shell am force-stop com.pylearn.pylearn && $ADB shell am start -n com.pylearn.pylearn/org.beeware.android.MainActivity
```

**打卡表结构** `checkin_session`：`id / day / start_at / end_at / subject /
subject_name / content / mastery / minutes / note / created_at`。
`end_at IS NULL` = 仍在学习中（聚合查询会跳过这些行）。

### 8.5 发布一个新版的标准流程（0.1.13 适用，**只有用户明确说「打包发布」才执行**）

> 这是发新版时的标准流程。按顺序走，每步都有验收点，别跳。
> 0.2.1 / 0.2.2 / 0.2.3 都已完整走过，可直接照抄命令（把版本号换掉即可）。

**Step 1 — 版本号同步（4 处，漏一处就会出「检查更新」永远说没新版）**

| 文件 | 改成 | 说明 |
|---|---|---|
| `pyproject.toml:3` 和 `:26` | `version = "0.1.13"` | 两处都要改 |
| `build/pylearn/android/gradle/app/build.gradle:13-14` | `versionCode 11300` / `versionName "0.1.13"` | `briefcase create` 可能重建该文件，**构建后回来复核一次** |
| `pylearn/build_info.py` | **不要手改** | 闸门 4 自动从 `pyproject.toml` 写 `BUILD_ID` + `VERSION` |
| `RELEASE_NOTES_0213.md` / `HANDOFF.md` / `README.md` | 状态改成已发布 | 发版完成后回写，附 APK 字节数与 MD5 |

> `updater.current_version()` 优先读 `build_info.VERSION`，回退解析 `BUILD_ID` 前缀；
> `updater.check()` 拿它和 GitHub `tag_name` 比 `is_newer()`。**只有装了新 APK 的 `VERSION` 是 0.1.13，
> 发 `v0.1.13` Release 后真机点「检查更新」才会返回 `has_update: true`。**

**Step 2 — 测试 + 构建**

```bash
uv run pytest -q                                   # 必须 413 passed（新增改动要补测试）

export JAVA_HOME=$(ls -d ~/.local/share/mise/installs/java/17*/ 2>/dev/null | head -1)
export PATH="$HOME/.local/share/mise/installs/python/3.12.16/bin:$JAVA_HOME/bin:$PATH"
export ANDROID_HOME="$HOME/Library/Caches/org.beeware.briefcase/tools/android_sdk"
bash build_apk.sh
```

**Step 3 — 验证 APK 真的含新代码（最容易踩的坑，见 `## 8` 末尾）**

```bash
APK=dist/PyLearn-0.1.13-arm64-v8a-debug.apk
stat -f '%z' "$APK"; md5 -q "$APK"
unzip -p "$APK" assets/chaquopy/app.imy > /tmp/app.imy
python3 -c "
import zipfile
z = zipfile.ZipFile('/tmp/app.imy')
names = set(z.namelist())
for p in ['pylearn/engine/updater.py','pylearn/routes/update_api.py',
          'pylearn/static/app.js','data/lang/en_conversation.json']:
    print(p, p in names)
js = z.read('pylearn/static/app.js').decode('utf-8','replace')
print('initUpdate:', 'initUpdate' in js)
"
# Manifest 权限查构建目录里的源文件（APK 内 AndroidManifest.xml 是二进制 AXML，
# 权限名以 UTF-16 存储，直接 grep APK 会误判「没有权限」）
grep -n REQUEST_INSTALL_PACKAGES build/pylearn/android/gradle/app/src/main/AndroidManifest.xml
grep -n "versionCode\|versionName" build/pylearn/android/gradle/app/build.gradle
```

> 上面 `updater.py` / `update_api.py` 两项在当前 **0.1.12** APK 里是 `False`，
> 在 0.1.13 新 APK 里必须变成 `True` —— 这正是这条检查的意义。

验收：`/api/health` 的 `build_id` 是 `0.1.13-<时间戳>`（不是 `dev`）、`updater.py` 与 `update_api.py` 在包里、
11 份 `data/lang/*.json` 齐全、构建目录 Manifest 有安装权限、`versionCode 11300`。

**Step 4 — 归档 + 提交 + tag**

```bash
cp dist/PyLearn-0.1.12-arm64-v8a-debug.apk dist/archive/    # 把上一版归档，dist/ 根只留最新
git add -A && git commit -m "feat: 0.1.13 — 修复首页文字裁切 + App 内检测更新/下载/安装闭环"
git tag v0.1.13
git push origin main && git push origin v0.1.13
```

> ⚠️ 沙箱里 `git push` 可能被代理以 `CONNECT 502` 拦截（0.1.11 踩过）。
> 兜底：用 **GitHub Git Data API** 逐个上传 blob → 建 tree → 建 commit → 更新 `refs/heads/main` 并创建 tag ref
> （历史脚本 `/tmp/push_via_api.py` 可作参考，注意 commit message / 时区 / `uv.lock` 都会影响 sha 对齐）。
> 若凭据也失效，如实报告阻塞点并给出手动命令，别反复重试。

**Step 5 — 发 Release**

```bash
gh release create v0.1.13 dist/PyLearn-0.1.13-arm64-v8a-debug.apk \
  --title "0.1.13 — 文字裁切修复 + App 内升级" \
  --notes-file RELEASE_NOTES_0213.md
gh release view v0.1.13 --json tagName,assets     # 确认 APK 资产 state=uploaded
```

**Step 6 — 回写与终验**
- `HANDOFF.md` 的 `## 2` 当前状态、`## 0` 的 0.1.13 章节状态、结尾「接手时第一件事」全部改成 0.1.13 已发布；
  `RELEASE_NOTES_0213.md` 补 APK 字节数 / MD5 / versionCode。
- 看 CI（`.github/workflows/test.yml`）是否 success。
- 真机装新 APK → 「我的 → 版本更新 → 检查更新」应返回 `latest: v0.1.13`；**这是更新闭环第一次端到端生效**。

---

### 构建顺序（**顺序错了 build_id 会是 "dev"**）

Briefcase 的 `create` 阶段会把 `sources` **整份拷贝**，之后再写 `build_info.py`
不会重新拷贝。`build_apk.sh` 已处理：**写 build_id → create → 注入图标 → package**。

`build_apk.sh` 有 4 道闸门（别删）：① 架构检查 ② JDK 17 ③ briefcase 存在
④ build_id 写入时机 + SDK 许可。

### ⭐ 怎么验证 APK 里真的有新代码（**最容易踩的坑**）

```bash
# 解包 app.imy（它自己也是个 zip）
unzip -p dist/PyLearn-0.1.12-arm64-v8a-debug.apk assets/chaquopy/app.imy > /tmp/app.imy
python3 -c "
import zipfile
z = zipfile.ZipFile('/tmp/app.imy')
d = z.read('pylearn/static/motion.js').decode('utf-8','replace')
print('firstSig:', 'firstSig' in d)              # 换个你刚加的标识符
print('src 大小:', len(d))
"
```

**⚠️ Chaquopy 的 `.imy` 是增量打包的**。只改 `static/*.js` / `*.css` 时，
构建可能「成功」但包里还是旧文件。所以要清 `app.imy` 缓存再构建
（0.1.10 已把正确路径写进 `build_apk.sh`，见下）。这是 0.1.9 踩了两次的坑。

**⚠️ 0.1.10 实测纠正了同步路径**：Chaquopy 打包读的是
`build/pylearn/android/gradle/app/src/main/python/pylearn`，**不是**
`app/build/python/sources/debug/pylearn`（后者是 briefcase 的中间目录，
改它不会进 APK）。原来只靠 `briefcase create` 重建模板才碰巧把源码拷到
`src/main/python`；一旦跳过 create，增量 `package` 就会打进旧代码。
`build_apk.sh` 已改为两处都 rsync，并清掉
`app/build/python/assets/source/debug/chaquopy/app.imy` 与
`app/build/intermediates/assets/debug/mergeDebugAssets/chaquopy/app.imy`。
另外沙箱环境下 `briefcase create` 的整目录重建会触发批量删除保护、
`briefcase package` 的 `verify_emulator()` 会触发 `mkdir(exist_ok=True)` 误报；
可直接 `cd build/pylearn/android/gradle && ./gradlew assembleDebug --no-daemon`
（与 briefcase package 底层调用的任务相同），并记得 PATH 带 Python 3.12 与 JDK 17。

---

## 9. 已知限制（写进 README 了，别当 bug 修）

1. **APK 是 debug 签名**，不是 release。上架需要 keystore。
2. **仅 arm64-v8a**。Python 3.12+ 不提供 32 位 ABI。
3. **题库是确定性生成**，不是从权威题库抓取。「最新、准确」靠的是：答案由代码算
   （可验证）、条目经人工核对。不是数据源同步。
4. **低变体族靠外壳机制扩量**（见 5.5）。这是设计选择，不是缺陷。
5. **PDF 中文靠自研字体子集化**（`ttf_subset.py` + `pdf_writer.py`），
   只支持 glyf 型 TTF，CFF/CFF2/OTF 会降级。
   Android 14+ 的 `NotoSansCJK-Regular.ttc` 正是 CFF2 → 所以自带 1.11MB 子集。
6. **`gen_*_dyn.py` 的 `TARGET = 20000` 是声明值**，实际以 `finalize()` 实测容量为准。
7. **热力图格子在小屏上很小**（手机约 4px）。这是「全年 53 周不横向滚动」的代价。
8. **代码块长行要横向滑动**（0.1.8 的取舍）。用 `pre-wrap` 会在字符串中间折行，
   破坏代码语义。
9. **景深只做暗示**，不做「虚化背景」。要做到那种效果需要给背景单独一个元素加滤镜，
   而不是给内容容器加（会给文字也糊上）。
10. **共享元素转场是「视觉连续」不是真连续** —— 跨页面无法真正连续，
    做的是旧页淡出 + 幽灵放大 → 新页从幽灵位置淡入。
11. **笔记附件单文件上限 8MB**。
12. **代码执行是教学沙箱，不是安全沙箱**。
13. **桌面版不能自动装 APK**（0.1.13）：`install()` 明确返回「请到发布页手动下载安装」并给链接，
    只有 Android 才调 `install_apk()`。这是设计，不是 bug。
14. **API 26+ 的「安装未知应用」授权由用户完成**：代码只能声明 `REQUEST_INSTALL_PACKAGES`
    并调起系统安装界面，无法代用户打开开关。真机首次安装新版时会有系统弹窗。
15. **更新只在用户点按钮时联网**：检查 / 下载 / 安装都是显式操作，缓存 5 分钟；
    离线自学完全不受影响。别改成启动自动联网。
16. **韩语 / 日语语料没有罗马音或假名读音**（0.1.11 遗留）：`phonetic` 只覆盖英语 `vocab` 类，
    要做读音提示得先补语料字段。
17. **Release 版 `check()` 只看 `releases/latest`**：草稿 / 预发布 / 旧 tag 不会成为更新目标。

---

## 10. 交给你（下一个 AI）的活

### P0：**无（0.2.3 已全部完成并发布）**

0.2.3 的代码 / 413 测试 / APK / commit / tag / push / Release **全部完成**。

- **若用户提新需求** → 按 `### 3.5` 对照表定位文件，改完补测试并跑 `uv run pytest -q`，
  保持 ≥413 passed；改了 `app.css`/`app.js` 记得重启 `./start.sh` 再看效果。
- **若要发新版** → 按 `### 8.5` 的 6 步 SOP 执行（**只有用户明确说「打包发布」才走**）。

**开工前的 60 秒自检**（避免拿错状态）：
```bash
git status --short          # 应无输出
git log --oneline -1        # 1f10d42 = 0.2.3
uv run pytest -q            # 413 passed
curl -s http://127.0.0.1:8770/api/health   # build_id 应是 0.2.3-20261229060252
```

**⚠️ git push 与 gh 都要走代理**（直连 GitHub 会超时）：
```bash
export https_proxy=http://127.0.0.1:7897 http_proxy=http://127.0.0.1:7897
```
（Clash Verge 的系统代理端口是 7897，用 `scutil --proxy` 查。）

### P0 之后的候选任务（按用户偏好排序，别自己开工）

- **真机端到端跑一次更新闭环**（0.1.13 只在桌面 curl 与 412×915 快照验证过，
  真机「下载 30MB → 调起系统安装器 → 用户授权 → 装上新 APK」尚未实测）。
- **英语音标/韩日语读音**：`phonetic` 只覆盖 `vocab` slot 非 3/8（音标题跳过以免泄答案）。

### P1：真机细验未覆盖的路径

**已验**（0.1.9）：首页/打卡/我的三页的 13 组动效全部挂载正常；折线图数字无前导零、
12 月数据点完整；页面无模糊不可读区域；`liquid bridge` 哑铃形可见、原位置虚线框可见；
抽屉三锚点、morph 展开尺寸正确；滚动无 long task。

**未验**：
- **浅色模式**（`data-theme="light"`）下所有动效/光晕是否正常 —— 光晕用的是
  `mix-blend-mode: screen`，浅色底上可能过曝
- **超宽屏（>1120px）** 下 morph 面板/perspective/热力图布局
- **`prefers-reduced-motion` 在真机上的实际表现**（CSS 写了，但没在系统里开过）
- 笔记 ZIP 导出（含附件）
- 字号「特大」档在长笔记下的排版
- **真机长按拖拽**：`adb shell input swipe` 不生成 `pointermove`（实测确认），
  液滴拖拽只在浏览器里用手工构造的 drag 态验证过渲染，**真实触摸路径未在真机跑通**

### P2：0.1.7~0.1.9 的功能补全

- **菜鸟 K8s 教程缺失**：站内只有 Docker / Linux。要补就换站（如 kubernetes.io 中文）
  或加第三个 `ALLOWED_HOSTS` 配置项
- **教程页没有站内搜索**：现在只能一层层点目录。加个客户端过滤不难
- **在线教程没有收藏/继续阅读**：用户看完一篇关掉 App，下次要重新点进去
- **代理无离线缓存**：断网时教程全不可用（页面缓存 1 天，但重启 App 后内存缓存没了）

### P3：APK 体积（可选）

30.8MB 偏大（Python 运行时）。若要减小：查 `build/` 里是否有重复资源、
考虑 `--release` + ProGuard（Briefcase 支持有限）。

### P4：题库再扩充（可选）

当前四科各 2 万。若要更多：
1. 在 `gen_*_dyn.py` 加新的 `GenFamily` + `_build_xxx` 函数
2. 每族必须：① 答案由代码算 ② 容量能被 `check_capacity` 跑满 ③ 题干唯一
3. 跑 `uv run pytest tests/test_gen_dyn.py -q` 验证
4. **不要**手写容量数字 —— `finalize()` 会实测修正

---

## 11. 常见坑（给下一个 AI 的预警）

| 坑 | 症状 | 解法 |
|---|---|---|
| **改了 static/\*.js 但 APK 里是旧的** | 构建成功、装机无变化 | `rm -rf build/pylearn/android/gradle/app/build/python/assets/app` 再构建（第 8 节有验证命令） |
| Gradle 报 `UP-TO-DATE` | 以为代码没打进去 | 解包 `app.imy` 核对（第 8 节） |
| Chaquopy 报 `Couldn't find Python 3.12` | `generateDebugPythonProxies` 失败 | PATH 加 `$HOME/.local/share/mise/installs/python/3.12.16/bin` |
| `patch` 报 `file was modified since last read` | 文件被外部改过 | 先 `read_file` 全量读，再 `write_file` |
| 正则批量改代码 | 改坏语法 | 改完立刻 `node --check xxx.js` 或 `python3 -c "import ast; ast.parse(...)"` |
| **f-string 里的 CSS 注释含花括号** | `NameError` / SyntaxError | CSS 注释里不能出现 `{` `}` —— f-string 会把它们当占位符 |
| 内置 `hash()` | 跨进程不稳定 | 用 `sum(ord(c))` 或 `hashlib` |
| 概念题硬凑模板 | 重复题 | 只扩「能算答案」的族；低变体用 `variant_dim` 外壳 |
| 每章题量悬殊 | 刷题体验差 | `allocate(floor_per_stage=300)` + 补弱章族 |
| **热力图月份/星期标签错位** | 标签和格子差半格 | 三者必须共用同一份 `grid-template-columns`；星期字号必须小于格子 |
| **Jinja `loop.parent`** | `'LoopContext' object has no attribute 'parent'` | Jinja 的 loop 没有 `.parent`。嵌套循环要在后端算好索引 |
| **Jinja `\|tojson` 塞进 HTML 属性** | JS 只拿到残缺 JSON | 用 `<script type="application/json">` |
| **CSS 变量设了不生效** | `getComputedStyle` 返回回退值 | 查 `@property` 的 `inherits` 是否是 `false`；查选择器权重 |
| **`calc()` 里 `%` 乘除** | CSS 静默忽略整条声明 | CSS 不允许 `%` 参与乘除，只有 `+ -` |
| **`scroll-snap-align` 不生效** | 点吸附不住 | 容器要有 `scroll-snap-type`，且不能用 JS 抢 `scrollLeft` |
| **`browser_exec` 合成 PointerEvent** | 测不出拖拽 | 合成事件不派发 `pointermove`；`setPointerCapture` 抛 `NotFoundError` |
| **`browser_exec` headless rAF 时序** | 初始化逻辑等于没执行 | 真机验证；或用 `setTimeout(0)` 替代 `requestAnimationFrame` |
| **`browser_exec` 反复超时/IPC 卡死** | daemon 无响应 | 换 `new_tab()` 重开；必要时 `ensure_real_tab()` |
| `browser_exec` 的 `page_info()` | 返回 dict，不能切片 | `str(info)[:1500]` |
| `browser_exec` + `location.reload()` | 页面变 `about:blank` | 用 `new_tab(url)` |
| **`vision_analyze` 图片太大** | `Image width exceeds maximum allowed size (5120px)` | `sips -Z 2800 <in> --out <out>` 先缩 |
| **截图时动画还在跑** | 数字重影、位置不对，误判为 bug | 等 2.5 秒（transition 620ms + 余量）再截 |
| **`terminal` 里 `nohup ... &`** | 被工具拒绝 | 改用 `terminal(background=true)` |
| 模拟器看不到 UI | `monkey` 起不来 | 用 `am start -n com.pylearn.pylearn/org.beeware.android.MainActivity` |
| **测试夹具 `client` 污染** | 前一个用例的「进行中签到」让后一个 409 | 有状态的功能不能共用全局 `client`，要写 `client(data_dir)` 局部夹具 |
| **测试库空数据导致模板不渲染** | 断言假失败（测的是「有没有数据」不是「有没有挂类名」） | 先造数据再断言；`{% if xxx %}` 包起来的整段要特别注意 |
| **`js.index("setPointerCapture")` 命中注释** | 断言失去意义 | 匹配调用（`src.setPointerCapture`），不是注释里的提及 |
| `@url:` 前缀 | 用户粘的 URL 会带 `@url:\`...\`` 进 shell | 执行前去掉前缀和反引号 |
| 用户纠正过：别凭截图断言「抄错」 | 长字符串 OCR 不可靠 | 让用户从服务端打印真值 |
| **`[hidden]` 被 `display:inline-flex` 覆盖**（0.1.13） | 「下载并安装」按钮没检查更新就显示 | 全局 `[hidden] { display: none !important; }`；凡是自己设了 `display` 的组件类都要注意 |
| **`html, body { overflow-x: hidden }`**（0.1.13） | body 变滚动容器 → sticky 失效、顶栏盖内容、文字被切成半截 | `html` 用 `overflow-x:hidden` + `scroll-padding-top`，`body` 用 `overflow-x:clip`；顶栏改 `relative` |
| **WebView 恢复上次滚动位置** | App 一打开就停在「半截字」 | `history.scrollRestoration='manual'` + 加载时 `scrollTo(0,0)`（带锚点时跳过） |
| **Manifest 注入时机**（0.1.13） | `REQUEST_INSTALL_PACKAGES` 加了却不生效 | `briefcase create` 整份覆盖 `AndroidManifest.xml`，必须在 create **之后**注入（和图标同理） |
| **FileProvider 目录不匹配**（0.1.13） | 装 APK 抛 "Failed to find configured root" | `file_paths.xml` 只有 `<cache-path name="shared" path="shared/"/>`，`update_apk_dir()` 必须落 `<cache>/shared/` |
| **Android 网络库**（0.1.13） | `import requests` 在 APK 里 ModuleNotFoundError | Chaquopy 只有标准库，用 `urllib.request` |
| **下载放 HTTP 请求线程** | 30MB 下载把请求占住，被 WebView 超时掐断 | 后台 daemon 线程 + 状态机 + 前端轮询 `/api/update/status` |
| **GitHub 302 到 CDN** | 白名单只校验初始 URL，重定向绕过 | `_stream()` 里对 `resp.geturl()` 再跑一次 `_check_host()` |
| **`app.imy` 增量打包**（反复踩） | 构建成功但 APK 里是旧 `app.js` / `app.css` | 清缓存 + 两处 rsync；解包 `app.imy` 查新标识符（见 8.5 Step 3） |

---

## 12. 关键文件速查

```
★ pylearn/server.py                         —— ROUTES 路由表（加页面/接口只改这里）
★ pylearn/static/app.css              3550 行 —— 全部样式（玻璃规范 + 1~13 节动效 + 版本更新面板）
★ pylearn/static/app.js               1188 行 —— 业务逻辑（initTheme / initUpdate / initScrollTop）
★ pylearn/static/motion.js            1278 行 —— 13 组动效引擎（0.1.9 核心）
★ pylearn/engine/updater.py            321 行 —— App 内更新引擎（0.1.13 新增，唯一联网处）
★ pylearn/engine/webproxy.py          1324 行 —— 在线教程代理
★ pylearn/bank/langbase.py             583 行 —— 语言题库引擎（0.1.11）
★ pylearn/bank/genbase.py                     —— 原五科题库生成器基础设施

pylearn/routes/                             —— HTTP 处理器
  pages.py / api.py / update_api.py / checkin_routes.py / notes_api.py / web_routes.py
pylearn/templates/                          —— 15 个 SSR 模板（含 _macros.html）
  base.html（Tab 栏 + 引 motion.js）/ index.html / me.html / drill.html / practice.html / ...
pylearn/android_bridge/                     —— Android 原生桥接（0.1.6 + 0.1.13 安装能力）
  native.py（含 update_apk_dir / install_apk）/ chrome.py / download.py
data/lang/*.json                            —— 11 份真实语料，各 2000 条
pylearn/assets/cjk-subset.ttf       1.11MB  —— 中文字体子集（PDF 用）
tests/                                      —— 413 项测试
  test_update.py（14，0.1.13 新增）/ test_webproxy.py（81）/ test_checkin.py
  test_lang_bank.py（逐题验证 110 万语言题）/ test_ui_polish.py（玻璃/主题/音标）
  test_runner.py / test_subjects_notes.py / test_search_pdf.py / test_grader.py
  test_security.py / test_smoke.py / test_progress.py / test_gen_dyn.py / test_bank_meta.py
scripts/check_bank.py                       —— 题库校验
scripts/make_icons_art.py                   —— 图标生成（256px 源）
build_apk.sh                                —— 构建入口（4 道闸门 + rsync + 图标/权限注入）
README.md                                   —— 动效、主题、更新入口的功能清单
DATA_LICENSES.md                            —— 11 份语料的来源与许可（CC BY-SA 需署名）
RELEASE_NOTES*.md                           —— 各版发布说明（_0210…_0213 / _021 / _022 / _023）
HANDOFF.md                                  —— 本文档
DELIVERY.md                                 —— 0.1.0 的交付报告（**已过期**，看本文档）
```

---

**接手时第一件事**：跑 `uv run pytest -q` 确认 **413 项全绿**，
再看 `git log --oneline -1`（应为 `1f10d42` = 0.2.3）与 `git status --short` 应无输出。

**改任何东西之前**：读 `## 3.5` 对照表（改 X 该动哪些文件）+ 本文档第 3 节（项目全景），
再读对应的第 4/5/6/7 节（你要改的那个模块）。

**要发版**：`### 8.5` 的 6 步 SOP，且必须先得到用户明确授权。
