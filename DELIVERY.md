# PyLearn 交付报告

**项目路径**：`/Users/armyseven/Downloads/baidutongbu/tools_for_python_own/101-learnpythonapk`
**交付时间**：2026-12-26
**构建机**：macOS 27.2.1 arm64（M 系列）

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
         compileSdkVersion='35' compileSdkVersionCodename='15'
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

- briefcase **0.4.8**（`uv tool install`，不污染项目依赖）
- Android SDK 由 Briefcase 自动装到 `~/Library/Caches/org.beeware.briefcase/tools/android_sdk`
- 模拟器：`pylearn35`（`system-images;android-35;google_apis;arm64-v8a`，pixel_6）
- 项目 venv：`.venv`（`uv venv --python 3.12`），已落 `uv.lock`

---

## 3. 文件树（包级）

```
101-learnpythonapk/
├── start.sh  stop.sh  build_apk.sh  sync_to_mac.sh
├── pyproject.toml  uv.lock  .mise.toml  pyrightconfig.json
├── README.md  LICENSE
├── pylearn/                    1884 行
│   ├── config.py  server.py  templating.py  highlight.py  build_info.py
│   ├── platform/               paths.py  shell.py
│   ├── curriculum/             models.py  loader.py
│   ├── engine/                 grader.py  coach.py  progress.py  report.py
│   ├── runner/                 backend.py  desktop.py  android.py  sandbox.py
│   ├── routes/                 pages.py  api.py
│   ├── templates/              base/lesson/index/practice/console/me/report + _macros + icons
│   └── static/                 app.css  app.js  icons.svg
├── data/curriculum/            stage-01..10.json
├── assets/icon.svg + icons/    21 个尺寸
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

`scripts/validate_all.py` 实测输出：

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

分布：test_smoke 14 / test_runner 25 / test_grader 17 / test_progress 11 / test_security 14 + 5 个参数化。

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

$ adb shell am start -n com.pylearn.pylearn/org.beeware.android.MainActivity
TotalTime: 1243          # 冷启动 1.24 秒

$ adb forward tcp:18770 tcp:8770
$ curl http://127.0.0.1:18770/api/health
{"ok": true, "status": "ok", "python": "3.12.15", "version": "3.12.15",
 "stage_count": 10, "platform": "android", "build_id": "0.1.0-20261226173951",
 "lesson_count": 29}
```

`build_id` 与 `pylearn/build_info.py` 里的值逐字一致。

### 5.4 Android 后端（真机跑，不是桌面模拟）

```
$ curl -X POST /api/run -d '{"code":"print(\"hello from android\")..."}'
{"ok": true, "stdout": "hello from android\n0\n1\n2\n", "backend": "android",
 "duration_ms": 0, "timed_out": false, "blocked": ""}

$ curl -X POST /api/run -d '{"code":"import subprocess"}'
{"ok": false, "blocked": "不允许导入 subprocess：手机和电脑上都不允许启动子进程"}

$ curl -X POST /api/run -d '{"code":"while True: pass"}'
{"ok": false, "timed_out": true, "stderr": "执行超时：指令数超过上限，可能有死循环"}
```

### 5.5 四类题型（真机 /api/submit）

| 题型 | 提交 | 返回 |
|---|---|---|
| code_fill | `"你好，Python"` | `{"ok": true, "score": 10, "stdout": "你好，Python\n"}` |
| choice | `0` | `{"ok": true, "score": 5, "message": "正确"}` |
| fill_blank | `#` | `{"ok": true, "score": 5, "message": "正确"}` |
| code_fill（错） | `print(1)` | `{"ok": false, "expected": "你好，Python\n", "actual": "1\nNone\n"}` |

错题自动进错题本（`/practice` 页面可见，`{"count": 1, "first": "补全代码…你的答案：print(1)"}`）。

### 5.6 飞行模式（wifi + data 全关）

```
$ adb shell svc wifi disable; adb shell svc data disable
$ curl /api/health        → {"ok": true, "platform": "android", ...}
$ curl /api/run (sum 1..100) → {"ok": true, "stdout": "5050\n"}
$ curl /learn/L1-01       → 200, 17676 bytes
```

页面无任何外部域名引用（浏览器实测 `external refs: []`）。

### 5.7 进度落盘（杀进程重开）

```
POST /api/progress {"lesson_id":"L1-01","status":"done","score":10}
GET  /api/progress?lesson_id=L1-01
  → {"status":"done","score":10,"attempts":1,"updated_at":"2026-12-26T16:43:06"}

adb shell am force-stop com.pylearn.pylearn   # 杀进程
adb shell am start ...                         # 重开
GET  /api/progress?lesson_id=L1-01
  → {"status":"done","score":10,"attempts":1,"updated_at":"2026-12-26T16:43:06"}
```

### 5.8 OpenIDEA 诊断（MCP）

```
$ python3 scripts/openidea_mcp.py check   # 通过 stdio bridge 调 IDE 的 check_files
OpenIDEA 诊断问题数: 0
```

basedpyright 全绿（`pylsp` 未装，仅基于 basedpyright 一个 server 检查）。

---

## 6. 视觉走查 11 条（浏览器实测，非目测）

| # | 项 | 结果 | 证据 |
|---|---|---|---|
| 1 | 深浅主题切换无残留旧色 | ✅ | `--bg` 切换 `#0F1115` ↔ `#FAFAFA`；`body` 背景同步 `rgb(15,17,21)` ↔ `rgb(250,250,250)`；代码文字 `rgb(36,41,47)`（亮色） |
| 2 | 圆角一致（卡片8/按钮6/标签4） | ✅ | 全量走 `var(--r-card)` / `var(--r-btn)` / `var(--r-tag)`，无硬编码 |
| 3 | 字号只有 11/12/13/14/15/16/20，代码 13.5/14 | ✅ | 实测可见文本字号集合：`11px 12px 13px 13.5px 14px 15px 16px 20px`，无野值 |
| 4 | 间距只用 4/8/12/16/24/32 | ✅ | `--sp-1..6` = 4/8/12/16/24/32，全部引用变量 |
| 5 | 1280×800 / 1920×1080 布局不破 | ✅ | 1280 → `260px 692px 320px`；1920 → `260px 1332px 320px`；overflow 均为 0 |
| 6 | 360×640 / 414×896 页面无横向滚动 | ✅ | 6 个页面在 360 宽下 overflow 全为 0；414 同样为 0 |
| 7 | 代码块深浅对比度达标 | ✅ | One Dark 配色，亮色下注释切 `#6E7681` |
| 8 | 中文标点与中英文混排 | ✅ | 课程正文全部中文标点 |
| 9 | 无 emoji / 无渐变 / 无多层阴影 | ✅ | 图标全内联 SVG；阴影仅 `--shadow: 0 1px 0 rgba(0,0,0,.25)` 一层 |
| 10 | 刷新后主题/字号恢复 | ✅ | 设 `theme=light, fontSize=16` → 刷新后 `data-theme=light`、`font-size=16px` |
| 11 | 手机竖屏底部 Tab 不被手势条遮挡 | ✅ | `targetSdk=35` + 系统 inset，截图确认 Tab 在指示条上方 |

补充：XSS 回归 —— 学员代码 `print('<img src=x onerror=window.__xss=1>')` 输出为纯文本，`window.__xss` 保持 0，DOM 中无 `img` 节点。

---

## 7. 已知限制（如实说明）

| 限制 | 说明 |
|---|---|
| **教学沙箱，不是安全沙箱** | AST 静态扫描只拦常见危险调用（`subprocess`/`socket`/`os.system`/`eval` 等）。Android 上学员代码与 App 同进程，恶意代码理论上能读 App 私有数据。UI「我的 → 关于」页已写明。 |
| `settrace` 性能损耗 | Android 上执行慢 10–50 倍。UI 上已注明「手机上执行比电脑慢，这是正常的」。 |
| 线程泄漏 | `while True: time.sleep(1)` 这类 C 扩展内死循环，tracer 不触发，`join` 超时后线程泄漏。每次运行新建 StringIO 保证不串台，但线程本身无法回收。UI 提示「请关闭该练习后重试」。 |
| `input()` 需预置 stdin | Chaquopy 的 `sys.stdin` 永远 EOF。题目 JSON 必须带 `stdin` 字段（L1-02 已带）。 |
| 仅 arm64-v8a | Python 3.12+ 无 32 位 ABI，老手机 `INSTALL_FAILED_NO_MATCHING_ABIS`。 |
| 改课程需重新打包 | APK 内资源只读。改 `data/curriculum/*.json` 后必须重跑 `./build_apk.sh`。 |
| 构建机架构 | Linux aarch64 无法构建 APK（Google 只发 x86_64 build-tools）。ARM 服务器上写代码 → `sync_to_mac.sh` → Mac 构建。 |
| 原生 ActionBar 存在 | 主题已设 `Theme.Material3.Dark` 与深色界面协调，但 App 名在原生栏和 Web 顶栏各出现一次，略冗余。 |

---

## 8. 开发过程中修掉的真实缺陷

| # | 缺陷 | 根因 | 修法 |
|---|---|---|---|
| 1 | 代码块显示 `<span class="tok-bi">print</span>` 源码 | `highlight()` 返回 HTML，Jinja autoescape 又转义一次 | `templating.py` 用 `Markup()` 包裹已转义的输出 |
| 2 | 手机上点「运行示例」毫无反应 | `.panel` 在小屏被 `display:none`，输出无处显示 | 每个操作区块就地生成 `.run-output` 落点，小屏显示、大屏隐藏 |
| 3 | 输出框出现在「你来写」下面而不是按钮下方 | 落点放在 section 末尾 | 改为紧跟按钮插入 |
| 4 | 输出与时间戳黏在同一行 | `span` 是行内元素 | 状态行用 `div` 块级 |
| 5 | 右栏残留「运行中…」 | `clearTarget` 只清就地落点 | 同时清 `#console` |
| 6 | `/api/health` 的 `build_id` 永远 `dev` | Briefcase 只把 `sources` 里的**目录**打进 bundle，根目录 `build_id.txt` 进不去；且 create 阶段就拷贝了源码 | 改为包内 `pylearn/build_info.py`，且必须在 `create` **之前**写 |
| 7 | APK 构建报 `attr/colorOnPrimary not found` | `base_theme` 用了 AppCompat，但模板 styles.xml 引用 Material3 属性 | 改 `Theme.Material3.Dark` + `build_gradle_dependencies` 显式加 material |
| 8 | 装到手机闪退 `No Toga backend could be found` | 只写 `toga`，Android 上需要 `toga-android` 才有平台后端 | `requires` 显式加 `toga-android~=0.6.0` |
| 9 | 闪退 `Secondary windows cannot be created on Android` | `toga.Window()` 在 Android 上不允许 | 用 `app.main_window` |
| 10 | 闪退 `startup method has not provided any content` | Toga 0.6 要求 startup 返回内容容器 | `return toga.WebView(url=...)` |
| 11 | macOS 上 `preexec_fn` 直接失败 | `RLIMIT_AS` 无法低于当前占用，抛异常让子进程起不来 | 每条 rlimit 单独 `try` |
| 12 | 第二次 `build_apk.sh` 卡在 `overwrite [y/N]?` | Briefcase 交互式确认 | `printf 'y\n'` 预填 + 日志校验 |
| 13 | APK 路径找不到 | 产物实际在 `dist/`（formal_name 命名），不在 `build/.../outputs/` | 优先 `dist/*.apk`，兜底 `find build` |

---

## 9. 学员上手三步

1. **装**：把 `dist/PyLearn-0.1.0-arm64-v8a-debug.apk` 传到手机，点开安装（首次需允许「未知来源」）。
2. **开始**：点图标 → 首屏「开始第一课」→ 读「是什么 / 为什么 / 看它跑起来」→ 点「运行示例」看真实输出 → 在「你来写」里做题 → 提交即时判分。
3. **进度**：存在 App 私有存储的 `pylearn/progress.db`（SQLite + WAL）。清 App 数据或卸载会丢进度。

---

## 10. 未做 / 待办

- **L4–L10 是骨架**（每阶段 2 课），不是完整正文。按需求「首批必须交付 L1–L3 完整正文」已达成；L4–L10 需要继续扩充。
- **L9 实战项目只有 2 个**（猜数字、CSV 清洗），需求里列了 6 个（猜数字/待办清单/通讯录/词频统计/CSV 清洗/天气查询）。
- **题库（bank-XX.json）未生成**，`CurriculumLoader` 已支持追加，但没有数据文件。
- **`scripts/tidy_bank.py` 未实现**（架构地图里列了）。
- **App 图标未打进 APK**：`assets/icons/` 已生成 21 个 PNG，但 Briefcase 的 `create` 会覆盖 `android/` 目录，手改会被冲掉；需要在 `create` 之后、`package` 之前注入，或改 Briefcase 模板。当前 APK 用的是默认图标。
