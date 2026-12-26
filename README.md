# PyLearn · 从零学 Python（Android APK 版）

一套**离线可用**的交互式 Python 自学系统。装到安卓手机上，从第一个 `print` 学到能独立写 200 行小项目。

- **交付形态**：一个 APK + 一个桌面启动脚本（仅用于开发验证）
- **运行时依赖**：`toga`、`jinja2`、`markupsafe==3.0.3`
- **零前端构建**：没有 npm、没有 webpack、没有 CDN，APK 完全离线
- **界面语言**：全中文

---

## 快速开始

### 桌面版（开发 / 自动化验证）

```bash
uv venv --python 3.12 .venv
uv sync
./start.sh                      # http://127.0.0.1:8770
.venv/bin/python -m pytest -q
.venv/bin/python scripts/validate_all.py
```

### APK（macOS arm64 或 Linux x86_64）

```bash
./build_apk.sh                  # 产出 dist/PyLearn-0.1.0-arm64-v8a-debug.apk

ADB=~/Library/Caches/org.beeware.briefcase/tools/android_sdk/platform-tools/adb
$ADB install -r dist/PyLearn-0.1.0-arm64-v8a-debug.apk
$ADB shell monkey -p com.pylearn.pylearn -c android.intent.category.LAUNCHER 1
```

> Linux aarch64 **不能**构建 APK（Google 只发布 x86_64 的 build-tools）。在 ARM 服务器上写代码，用 `scripts/sync_to_mac.sh` 同步到 Mac 构建。

---

## 学员上手三步

1. **装**：把 `dist/PyLearn-0.1.0-arm64-v8a-debug.apk` 传到手机，点开安装（需要允许「未知来源」）。
2. **开始**：点图标 → 首屏点「开始第一课」→ 往下读「是什么 / 为什么 / 看它跑起来」，点「运行示例」看真实输出，再在「你来写」里做题。
3. **进度存哪**：App 私有存储的 `pylearn/progress.db`（SQLite）。清 App 数据会丢进度，卸载也会。

---

## 目录结构

```
.
├── start.sh / stop.sh          # 桌面启停
├── build_apk.sh                # APK 构建（含架构/JDK/SDK 闸门）
├── sync_to_mac.sh              # ARM 服务器 → Mac 构建机
├── pyproject.toml              # uv 项目 + [tool.briefcase.*]
├── pylearn/                    # 包名必须 = app_name
│   ├── config.py               # 路径/端口/平台判定
│   ├── server.py               # ThreadingHTTPServer + 手写路由
│   ├── templating.py           # Jinja2 环境（autoescape 开启）
│   ├── highlight.py            # tokenize → <span> 高亮
│   ├── platform/               # 数据目录 + Android WebView 壳
│   ├── curriculum/             # 课程模型 + 加载器
│   ├── engine/                 # 判分 / 错误教练 / 进度 / 报告
│   ├── runner/                 # 桌面后端 + Android 后端 + 沙箱
│   ├── routes/                 # 页面路由 + JSON API
│   ├── templates/              # Jinja2 模板
│   └── static/                 # app.css / app.js / icons.svg
├── data/curriculum/            # stage-01..10.json
├── assets/icon.svg             # App 图标源
├── scripts/
│   ├── make_icons.py           # 生成各尺寸 App 图标
│   ├── generate_stages.py      # 生成 L4–L10 骨架（输出由真实解释器产生）
│   └── validate_all.py         # 课程数据校验
└── tests/                      # 85 个测试
```

---

## 课程大纲

| 阶段 | 主题 | 课时 |
|---|---|---|
| L1 | 起步：认识 Python | 6 |
| L2 | 数据：字符串与容器 | 6 |
| L3 | 流程：让程序会判断 | 5 |
| L4 | 复用：函数 | 2 |
| L5 | 进阶数据：效率与文件 | 2 |
| L6 | 面向对象：用类组织世界 | 2 |
| L7 | 工程化：像工程师一样写 | 2 |
| L8 | 进阶：写出漂亮的 Python | 2 |
| L9 | 实战：做完整的东西 | 2 |
| L10 | 版本特性：跟上时代的 Python | 2 |

共 **29 课时 / 44 道练习**，每课固定五步：概念 → 为什么 → 可运行示例 → 你来写 → 即时反馈。

> **改课程要重新打包**。APK 里的资源是只读的，改 `data/curriculum/*.json` 后必须重跑 `./build_apk.sh` 才生效。

---

## 设计与技术要点

- **设计令牌**：所有颜色/字号/间距都在 `pylearn/static/app.css` 顶部的 `:root`，另有 `html[data-theme="light"]` 覆盖。
- **响应式三档**：≥1024 三栏 / 640–1023 两栏抽屉 / <640 单栏 + 底部 4 Tab（课程/练习/控制台/我的）。
- **代码高亮**：标准库 `tokenize` 生成 `<span>`，先 `html.escape` 再拼标签。
- **执行器双后端**：桌面走 `subprocess` + `rlimit`；Android 走进程内 `exec` + `sys.settrace` 指令预算 + 虚拟 stdin。
- **平台判定可注入**：`for_platform("android")` 让 Android 后端在桌面 pytest 里被完整覆盖。
- **进度**：`sqlite3` + WAL，每请求新建连接（并发安全）。

---

## 已知限制（如实说明）

| 限制 | 说明 |
|---|---|
| 这是**教学沙箱，不是安全沙箱** | 静态 AST 扫描只拦常见危险调用。Android 上学员代码与 App 同进程，恶意代码理论上能读 App 私有数据 —— 不要运行来历不明的代码。 |
| `settrace` 有性能损耗 | Android 上代码执行比电脑慢 10–50 倍，这是正常的。 |
| 线程泄漏 | 学员写 `while True: time.sleep(1)` 这类代码时，tracer 不触发，线程无法回收。连续触发会累积，UI 提示「请关闭该练习后重试」。 |
| `input()` 需要预置输入 | Chaquopy 的 `sys.stdin` 永远 EOF。涉及 `input()` 的题目在 JSON 里带 `stdin` 字段。 |
| 仅 arm64-v8a | Python 3.12+ 只有 64 位 ABI，`armeabi-v7a` 装不上。 |
| 改课程需重新打包 | APK 内资源只读。 |
| 构建机限制 | Linux aarch64 无法构建 APK，需在 macOS arm64 或 Linux x86_64 上构建。 |

---

## 验证

```bash
.venv/bin/python -m pytest -q              # 85 passed
.venv/bin/python scripts/validate_all.py   # 阶段 10 | 课时 29 | 练习 44 | 全部通过
curl -s http://127.0.0.1:8770/api/health   # platform: desktop
```

真机（模拟器）验证：

```bash
$ADB shell monkey -p com.pylearn.pylearn -c android.intent.category.LAUNCHER 1
$ADB forward tcp:18770 tcp:8770
curl -s http://127.0.0.1:18770/api/health  # platform: android, build_id 与 pylearn/build_info.py 一致
```
