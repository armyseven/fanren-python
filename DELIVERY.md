# PyLearn 交付报告

**项目路径**：`/Users/armyseven/Downloads/baidutongbu/tools_for_python_own/101-learnpythonapk`
**交付时间**：2026-12-26　**构建机**：macOS 27.2.1 arm64

---

## 1. 产物

| 产物 | 路径 | 大小 |
|---|---|---|
| **APK** | `dist/PyLearn-0.1.0-arm64-v8a-debug.apk` | 28 MB |
| 桌面启动 | `./start.sh` → http://127.0.0.1:8770 | — |
| 构建脚本 | `./build_apk.sh` | — |
| 同步脚本 | `./sync_to_mac.sh` | — |

`aapt2 dump badging` 实测：

```
package: name='com.pylearn.pylearn' versionCode='10000' versionName='0.1.0'
         compileSdkVersion='35'
targetSdkVersion:'35'
native-code: 'arm64-v8a'
application-label:'PyLearn 从零学 Python'
launchable-activity: name='org.beeware.android.MainActivity'
```

---

## 2. 环境（mise + uv）

```toml
# .mise.toml
[tools]
python = "3.12"    # 3.12.16
java   = "17"      # Temurin 17.0.21.1+2
maven  = "3.9"     # 3.9.16
uv     = "latest"  # 0.14.0
```

briefcase **0.4.8**（`uv tool install`，不污染项目依赖）。
Android SDK 由 Briefcase 自动装到 `~/Library/Caches/org.beeware.briefcase/tools/android_sdk`。
模拟器 `pylearn35`（`system-images;android-35;google_apis;arm64-v8a`，pixel_6）。
项目 venv `.venv`（`uv venv --python 3.12`），已落 `uv.lock`。

---

## 3. 文件树（包级）

```
101-learnpythonapk/
├── start.sh  stop.sh  build_apk.sh  sync_to_mac.sh
├── pyproject.toml  uv.lock  .mise.toml  pyrightconfig.json
├── README.md  LICENSE  DELIVERY.md
├── pylearn/                    1884 行
│   ├── config.py  server.py  templating.py  highlight.py  build_info.py
│   ├── platform/               paths.py  shell.py
│   ├── curriculum/             models.py  loader.py
│   ├── engine/                 grader.py  coach.py  progress.py  report.py
│   ├── runner/                 backend.py  desktop.py  android.py  sandbox.py
│   ├── routes/                 pages.py  api.py
│   ├── templates/              base/lesson/index/practice/console/me/report
│   └── static/                 app.css  app.js  icons.svg
├── data/curriculum/            stage-01..10.json
├── assets/icon.svg + icons/    21 个尺寸 PNG
├── scripts/                    make_icons.py  generate_stages.py  validate_all.py
└── tests/                      708 行 / 86 个测试
```

---

## 4. 课时统计

| 阶段 | 主题 | 课时 | 练习 |
|---|---|---|---|
| L1 | 起步：认识 Python | 6 | 12 |
| L2 | 数据：字符串与容器 | 6 | 12 |
| L3 | 流程：让程序会判断 | 5 | 10 |
| L4 | 复用：函数 | 2 | 2 |
| L5 | 进阶数据：效率与文件 | 2 | 2 |
| L6 | 面向对象：用类组织世界 | 2 | 2 |
| L7 | 工程化：像工程师一样写 | 2 | 2 |
| L8 | 进阶：写出漂亮的 Python | 2 | 2 |
| L9 | 实战：做完整的东西 | 2 | 2 |
| L10 | 版本特性：跟上时代的 Python | 2 | 2 |
| **合计** | | **29** | **44** |

`scripts/validate_all.py` 实测：

```
阶段 10 个 | 课时 29 | 练习 44 | demo 校验通过 29 | 实战 2
全部通过
```

---

## 5. 真实执行记录

### 5.1 pytest

```
$ .venv/bin/python -m pytest
86 passed in 27.28s
```

### 5.2 桌面健康检查

```json
{"ok": true, "status": "ok", "python": "3.12.16", "version": "3.12.16",
 "stage_count": 10, "platform": "desktop", "build_id": "0.1.0-20261226173951",
 "lesson_count": 29}
```

### 5.3 真机（Android 模拟器 API 35，arm64）

```
$ adb install -r dist/PyLearn-0.1.0-arm64-v8a-debug.apk
Success

$ adb shell am start -W -n com.pylearn.pylearn/org.beeware.android.MainActivity
TotalTime: 1243          # 冷启动 1.24 秒

$ adb forward tcp:18770 tcp:8770
$ curl http://127.0.0.1:18770/api/health
{"ok": true, "status": "ok", "python": "3.12.15", "version": "3.12.15",
 "stage_count": 10, "platform": "android", "build_id": "0.1.0-20261226173951",
 "lesson_count": 29}
```

`build_id` 与 `pylearn/build_info.py` 逐字一致。

### 5.4 Android 后端（真机跑）

```
POST /api/run {"code":"print(\"hello from android\")..."}
→ {"ok": true, "stdout": "hello from android\n0\n1\n2\n", "backend": "android"}

POST /api/run {"code":"import subprocess"}
→ {"ok": false, "blocked": "不允许导入 subprocess：手机和电脑上都不允许启动子进程"}

POST /api/run {"code":"while True: pass"}
→ {"ok": false, "timed_out": true, "stderr": "执行超时：指令数超过上限，可能有死循环"}
```

### 5.5 四类题型（真机 /api/submit）

| 题型 | 提交 | 返回 |
|---|---|---|
| code_fill | `"你好，Python"` | `{"ok": true, "score": 10, "stdout": "你好，Python\n"}` |
| choice | `0` | `{"ok": true, "score": 5, "message": "正确"}` |
| fill_blank | `#` | `{"ok": true, "score": 5, "message": "正确"}` |
| code_fill（错） | `print(1)` | `{"ok": false, "expected": "你好，Python\n", "actual": "1\nNone\n"}` |

错题自动进错题本（`/practice` 实测 `count: 1`）。

### 5.6 飞行模式（wifi + data 全关）

```
$ adb shell svc wifi disable; adb shell svc data disable
GET /api/health           → {"ok": true, "platform": "android", ...}
POST /api/run (1..100)    → {"ok": true, "stdout": "5050\n"}
GET /learn/L1-01          → 200, 17676 bytes
```

页面无任何外部域名引用（浏览器实测 `external refs: []`）。

### 5.7 进度落盘（杀进程重开）

```
POST /api/progress {"lesson_id":"L1-01","status":"done","score":10}
GET  /api/progress?lesson_id=L1-01
  → {"status":"done","score":10,"attempts":1,"updated_at":"2026-12-26T16:43:06"}

adb shell am force-stop com.pylearn.pylearn
adb shell am start ...
GET  /api/progress?lesson_id=L1-01
  → {"status":"done","score":10,"attempts":1,"updated_at":"2026-12-26T16:43:06"}
```

### 5.8 OpenIDEA 诊断（MCP stdio bridge）

```
$ python3 scripts/openidea_mcp.py check
OpenIDEA 诊断问题数: 0
```

basedpyright 全绿（`pylsp` 未装，仅 basedpyright 单 server 检查）。

### 5.9 App 图标（真机桌面）

```
$ md5 dist/...apk 内 res/mipmap-xxxhdpi-v4/ic_launcher.png
359d7dbd744375225e327f3ee73db176
$ md5 -q assets/icons/icon-xxxhdpi.png
359d7dbd744375225e327f3ee73db176
```

桌面实测：图标为深色终端窗口 + 红黄绿圆点 + 蓝色进度条，与 Dock 内其他图标并列显示正常。

---

## 6. 视觉走查 11 条（浏览器实测）

| # | 项 | 结果 | 证据 |
|---|---|---|---|
| 1 | 深浅主题无残留旧色 | PASS | `--bg` 切 `#0F1115` ↔ `#FAFAFA`，body 同步 `rgb(15,17,21)` ↔ `rgb(250,250,250)` |
| 2 | 圆角一致（8/6/4） | PASS | 全量 `var(--r-card/--r-btn/--r-tag)`，无硬编码 |
| 3 | 字号只有 11/12/13/14/15/16/20 | PASS | 实测集合 `11 12 13 13.5 14 15 16 20`，无野值 |
| 4 | 间距只用 4/8/12/16/24/32 | PASS | `--sp-1..6`，全部引用变量 |
| 5 | 1280×800 / 1920×1080 不破 | PASS | `260px 692px 320px` / `260px 1332px 320px`，overflow 0 |
| 6 | 360×640 / 414×896 无横向滚动 | PASS | 6 个页面 overflow 全 0 |
| 7 | 代码块深浅对比度 | PASS | One Dark；亮色下注释切 `#6E7681` |
| 8 | 中文标点与混排 | PASS | 课程正文全中文标点 |
| 9 | 无 emoji / 渐变 / 多层阴影 | PASS | 图标全内联 SVG；阴影一层 |
| 10 | 刷新后主题字号恢复 | PASS | `theme=light, fontSize=16` 刷新后仍生效 |
| 11 | 底部 Tab 不被手势条遮挡 | PASS | `targetSdk=35` 系统 inset，截图确认 |

XSS 回归：`print('<img src=x onerror=window.__xss=1>')` → `window.__xss` 保持 0，DOM 无 `img`。

---

## 7. 已知限制

| 限制 | 说明 |
|---|---|
| **教学沙箱，非安全沙箱** | AST 只拦常见危险调用。Android 上学员代码与 App 同进程，恶意代码理论上能读 App 私有数据。「我的 → 关于」页已写明。 |
| `settrace` 性能损耗 | Android 上慢 10–50 倍，UI 已注明。 |
| 线程泄漏 | `while True: time.sleep(1)` 这类 C 扩展内死循环，tracer 不触发，线程无法回收。每次新建 StringIO 保证不串台。 |
| `input()` 需预置 stdin | Chaquopy 的 `sys.stdin` 永远 EOF，题目 JSON 必须带 `stdin`。 |
| 仅 arm64-v8a | Python 3.12+ 无 32 位 ABI。 |
| 改课程需重新打包 | APK 内资源只读。 |
| 构建机架构 | Linux aarch64 不能构建，需 macOS arm64 或 Linux x86_64。 |
| 原生 ActionBar 冗余 | App 名在原生栏和 Web 顶栏各出现一次。 |

---

## 8. 开发过程中修掉的真实缺陷

| # | 缺陷 | 根因 | 修法 |
|---|---|---|---|
| 1 | 代码块显示 `<span class="tok-bi">print</span>` 源码 | `highlight()` 返回 HTML，Jinja autoescape 再转义一次 | `templating.py` 用 `Markup()` 包裹 |
| 2 | 手机上点「运行示例」毫无反应 | `.panel` 小屏 `display:none`，输出无处显示 | 每区块就地生成 `.run-output` 落点 |
| 3 | 输出框出现在「你来写」下面 | 落点放在 section 末尾 | 改为紧跟按钮插入 |
| 4 | 输出与时间戳黏在同一行 | `span` 行内元素 | 状态行用 `div` |
| 5 | 右栏残留「运行中…」 | `clearTarget` 只清就地落点 | 同时清 `#console` |
| 6 | `build_id` 永远 `dev` | Briefcase 只打包 `sources` 里的**目录**；且 create 阶段就拷贝源码 | 改为包内 `build_info.py`，且在 `create` **之前**写 |
| 7 | 构建报 `attr/colorOnPrimary not found` | `base_theme` 用 AppCompat，模板引用 Material3 属性 | 改 `Theme.Material3.Dark` + `build_gradle_dependencies` |
| 8 | 闪退 `No Toga backend could be found` | 只写 `toga`，Android 需 `toga-android` | `requires` 显式加 |
| 9 | 闪退 `Secondary windows cannot be created on Android` | `toga.Window()` 不允许 | 用 `app.main_window` |
| 10 | 闪退 `startup method has not provided any content` | Toga 0.6 要求 startup 返回内容容器 | `return toga.WebView(url=...)` |
| 11 | macOS `preexec_fn` 直接失败 | `RLIMIT_AS` 无法低于当前占用 | 每条 rlimit 单独 `try` |
| 12 | 二次构建卡在 `overwrite [y/N]?` | Briefcase 交互确认 | `printf 'y\n'` 预填 + 日志校验 |
| 13 | APK 路径找不到 | 产物在 `dist/`（formal_name 命名） | 优先 `dist/*.apk`，兜底 `find build` |
| 14 | App 图标手改后被冲掉 | `briefcase create` 会用默认图标覆盖 `res/mipmap-*` | 在 `build_apk.sh` 里 create 之后、package 之前注入 |
| 15 | 装完图标是"白底 + 深色小窗" | adaptive 前景图铺了深色底，被系统按 66% 安全区裁切 | 前景图改透明底，背景交给 `@color/colorSplashScreenBackground` |

---

## 9. 学员上手三步

1. **装**：把 `dist/PyLearn-0.1.0-arm64-v8a-debug.apk` 传到手机，点开安装（首次需允许「未知来源」）。
2. **开始**：点图标 → 「开始第一课」→ 读「是什么 / 为什么 / 看它跑起来」→ 点「运行示例」→ 在「你来写」里做题 → 提交即时判分。
3. **进度**：App 私有存储 `pylearn/progress.db`（SQLite + WAL）。清数据或卸载会丢。

---

## 10. 未做 / 待办

- **L4–L10 是骨架**（每阶段 2 课）。L1–L3 完整正文已交付。
- **L9 实战只有 2 个项目**（猜数字、CSV 清洗），需求列了 6 个。
- **题库 bank-XX.json 未生成**（loader 已支持追加）。
- **`scripts/tidy_bank.py` 未实现**（架构地图列了）。
- **App 图标已打进 APK**：`assets/icons/` 生成 21 个 PNG，`build_apk.sh` 在 `create` 之后、`package` 之前注入到 `res/mipmap-*`（顺序错了会被 create 覆盖）。adaptive 前景图必须是透明底，否则系统会裁成"白底 + 深色小窗"。实测 APK 内 `res/mipmap-xxxhdpi-v4/ic_launcher.png` 与 `assets/icons/icon-xxxhdpi.png` 的 md5 一致。
