# HANDOFF — PyLearn / 凡人修仙传

> **给接手 AI 的一句话**：这是个离线刷题 App（Python + Briefcase 打 APK）。
> **0.1.6 已完成**：修好三个「点了没反应」（文件选择 / 导出下载 / 返回键）、
> 全站字号 px → rem 并整体放大、界面按 UI UX Pro Max 重排。
> **已构建、已真机逐项验证、已提交、已推送、已发 Release（含 APK）**。
> 0.1.5 保留在 `dist/archive/` 和 git tag `v0.1.5`。

**项目路径**：`/Users/armyseven/Downloads/baidutongbu/tools_for_python_own/101-learnpythonapk`
**文档语言**：中文（用户要求）
**最后更新**：2026-12-27 16:20

---

## 0. 0.1.6 做了什么（**接手先读这段**）

### 三个原生功能：Toga 的 WebView 缺三样东西

| 缺什么 | 症状 | 补法 |
|---|---|---|
| `WebChromeClient` | `<input type="file">` 点了不弹选择器 | `android_bridge/chrome.py` |
| `DownloadListener` | 导出 PDF 点了毫无反应 | `android_bridge/download.py` + 前端改走 `/api/notes/save` |
| `OnBackPressedCallback`（enabled） | 返回键直接退出 App | `android_bridge/native.py` |

### 踩过的坑（**每条都是真机验证出来的，别重复踩**）

1. **`WebChromeClient` 是抽象类**，`dynamic_proxy` 继承不了
   （`is not a Java interface`）。必须 `static_proxy` + `pyproject.toml`
   的 `build_gradle_extra_content` 声明。
2. **`@Override` 参数必须是 Java 类型**。写 `object`/`str` 报
   `cannot resolve 'object' (binding not found)`；写 `Object` 能过检查但
   生成的方法签名对不上父类 → 「方法不会覆盖或实现超类型的方法」。
   要写精确的 `WebView`。
3. **原始类型用 `jlong` 不是 `java.lang.Long`**（后者是装箱类型）。
4. **`onReceiveValue` 必须主线程调用**，否则 WebView 静默丢弃
   （不抛异常、不打日志，JS 永远收不到 change）。
5. **`<input type="file">` 不能加 `hidden`**（`display:none`）。Android WebView
   里这种 input 回传 Uri 后**不触发 `change`**。用 off-screen + 1×1 + `opacity:0`。
6. **`btoa(String.fromCharCode(...new Uint8Array(buf)))` 对 1MB+ 文件栈溢出**
   （`Maximum call stack size exceeded`）。改用 `FileReader.readAsDataURL()`。
7. **WebView 的下载管线三条路都不通**（见下），最终绕开：前端 base64 →
   `POST /api/notes/save` → Python 落盘。
8. **`briefcase package` 不会重新拷贝 `sources/`**。改了源码但 APK 里是旧代码，
   构建还「成功」。`build_apk.sh` 里加了 `rsync`，**不能删**。
9. **WebView 包装层级**：`toga.WebView` → `._impl`（Toga 后端）→ `.native`
   （`android.webkit.WebView`）。只跟 `.native` 会停在 Toga 后端对象上。

### WebView 下载管线为什么不通（三条路都试过）

| 做法 | 结果 |
|---|---|
| 直接导航到导出 URL | WebView 读进内存 → 给原生层 `blob:` URL → 原生层抓不到 → **0 字节文件** |
| `fetch` + `URL.createObjectURL()` + `<a download>` | blob URL 走内部通道，**不触发 DownloadListener** |
| `fetch` + `FileReader` → data URL + `<a download>` | WebView 又把 data URL 转成 blob URL，回到第一种 |

**唯一可行**：前端 `fetch` → base64 → `POST /api/notes/save` → Python 写
`getExternalFilesDir(DIRECTORY_DOWNLOADS)`（不需要存储权限）。

---

## 1. 时间线

| 时间 | 提交 | 内容 |
|---|---|---|
| 17:47–18:15 | `8f22b4f` 等 | **0.1.0 基线**：29 课时 Python 自学系统、86 测试、真机验证、图标注入 |
| 18:15–21:15 | `d766c41` | **0.1.3**：新 logo、UI 玻璃拟态、笔记板块、搜索、四门副科、作者署名、开源三件套 |
| 21:15–22:14 | `3097e14` | **0.1.4**：四门副科各扩到 2 万题 |
| 22:20–23:25 | `2c2b247` | **0.1.5**：学习打卡（签到/签退 + 年度热力图 + 学习活动） |
| 12:00–16:20 | `b00ed85` | **0.1.6**：三个原生功能 + 字号系统，**本次核心工作** |

### 用户需求（原话）

1. **0.1.2 轮**：除 Python 外其他科目也要「几万题库」+ 作者署名 + 上传 GitHub
2. **0.1.3 轮**：优化 0.1.2 → 0.1.3，保留 0.1.2；新增科目要「最新、准确」
3. **0.1.4 轮**：Linux / Docker / K8s / 驾照**各要几万道题**
4. **0.1.5 轮**：增加签到页面，类似 GitHub Contributions 热力图
5. **0.1.6 轮**（最新）：
   > 1-增加屏幕内划第一次返回到上一步，内划第二次退出程序；如果没办法实现就增加按钮
   > 2-新版本上传到github新版本标签
   > 3-用UI UX Pro Maxskill优化界面、排版、优化质感
   > 4-笔记点击插入图片/文件按钮没办法选择文件
   > 5-笔记点击导出也没反应
   > 字体太小不太方便看，别忘了也优化下

---

## 2. 当前状态（都已验证）

| 项 | 状态 | 证据 |
|---|---|---|
| 版本 | **0.1.6** | `pyproject.toml:3,26` |
| 测试 | **215 passed** | `uv run pytest` |
| APK | 已构建、**已真机验证** | `dist/PyLearn-0.1.6-arm64-v8a-debug.apk`（30,780,874 字节，`build_id=0.1.6-20261227161151`） |
| 0.1.5 保留 | ✅ | `dist/archive/PyLearn-0.1.5-arm64-v8a-debug.apk` + tag `v0.1.5` |
| 0.1.6 归档 | ✅ | `dist/archive/PyLearn-0.1.6-arm64-v8a-debug.apk` |
| GitHub | ✅ 已推送 | `armyseven/fanren-python` main = `b00ed85` |
| Release | ✅ 已发布 | https://github.com/armyseven/fanren-python/releases/tag/v0.1.6（含 APK） |
| CI | ✅ success | run `52079917608` |
| 工作区 | 干净 | `git status --short` 无输出 |
| 题库总量 | **144,668** | 0.1.6 未动题库 |
| 0.1.4 保留 | ✅ | `dist/archive/PyLearn-0.1.4-arm64-v8a-debug.apk` + git `3097e14` |
| 0.1.3 保留 | ✅ | `dist/archive/PyLearn-0.1.3-arm64-v8a-debug.apk` + git `d766c41` |
| 0.1.2 保留 | ⚠️ **仅 APK** | git 历史里没有 0.1.2 独立提交，代码随 `d766c41` 一起演进 |
| 作者署名 | ✅ | `pyproject.toml:29`、`config.py:15-17`、关于页、报告导出、LICENSE |

---

## 3. 0.1.5 做了什么（历史记录）

### 3.1 新增文件

```
pylearn/engine/checkin.py          签到引擎（表结构 + 签到/签退 + 所有聚合查询）
pylearn/routes/checkin_routes.py   页面 + JSON 接口
pylearn/templates/checkin.html     签到页（SSR）
tests/test_checkin.py              39 项测试
RELEASE_NOTES.md                   0.1.5 发布说明
```

改动文件：`server.py`（4 条路由 + init）、`templates/base.html`（第 6 个 Tab）、
`static/app.css`（+370 行）、`static/app.js`（+140 行）、`pyproject.toml`、`README.md`。

### 3.2 数据模型

一张 `checkin_session` 表，一次签到到一次签退 = 一行：

| 字段 | 含义 |
|---|---|
| `day` | 本地日期 `YYYY-MM-DD` |
| `start_at` / `end_at` | 签到 / 签退时刻；`end_at IS NULL` = 仍在学习中 |
| `subject` / `subject_name` | 科目 key 与显示名（冗余一份免得联表） |
| `content` | 学了什么（用户自己写） |
| `mastery` | 学习情况：没懂 / 有点懵 / 一般 / 基本掌握 / 很熟练 |
| `minutes` | 本次时长；未签退时为 0 |

**为什么不维护计数表**：热力图、连续天数、科目分布全部从这张明细表聚合。
计数表一旦和明细不一致，就没法修了。

### 3.3 页面结构（从上到下）

1. **签到卡片**（两个状态）
   - 未签到：科目 chip（默认选中第一项）→ 学习内容输入 → 掌握程度 chip（默认「一般」）→ 签到按钮
   - 学习中：脉冲绿点 + 秒表 `00:23:24` + 事实表（签到时间/科目/学习内容/学习情况）
     + 可补记的输入框 + 签退按钮
2. **热力图**：标题行（累计时长 + 连续天数 + 有记录天数 + 年份 chip 横排）
   → 月份标签 → 7 行 × 53 列格子 → 页脚（点方块提示 + 少→多图例）
3. **学习数据**：连续天数 / 最长连续 / 今年签到 / 本月时长 / 累计时长
4. **科目分布**：按年度的科目时长条形图
5. **学习活动**：按月分组的时间线，每条带日期、时间区间、科目、掌握程度、时长、内容

### 3.4 热力图布局的三条硬约束（**踩过的坑，改这里前必读**）

三条都写进 README 的「开发约定 → 签到页的布局」了。

**① 月份标签、星期标签、格子必须共用同一份 `grid-template-columns`**

任何一边靠手算 `margin-left` / `padding-left` 去对齐，都会在某个月份或某个字号下
错开半格。第一版就是「月份用 `margin-left: calc(...)` 算偏移」，结果月份和格子
差了 1 个格宽。

**② 星期标签字号必须小于格子**

这是「一二三行对齐、五六行错位」的唯一根因：11px 的字放在 10px 的格子里，
会把 `grid-template-rows: repeat(7, auto)` 的行撑高，于是标签逐行往下漂。
改成 `font-size: 9px` + `align-self: center` 后完全对齐。

**③ 格子宽度用 `minmax(下限, 1fr)`，不要写死像素**

写死 11px 的话：1440 窗口下内容区只有 692px（53 列 × 11 + 52 × 3 = 739 > 692），
要横向滚动；而 1920 窗口下又空一大片。**热力图一滚动，「全年」这个整体就没了** ——
这是热力图存在的意义。

改成 `minmax(8px, 1fr)` 后，格子随窗口自动分配宽度，窄屏降到下限 4px（手机上
53 列 × 4 + 52 × 2 = 316px，塞得进 332px 的内容区）。

配套：单元格高度靠 `aspect-ratio: 1` 跟随宽度，否则窗口变宽会变成扁方块。

### 3.5 秒表为什么以服务端时刻为基准

`initCheckin()` 里不用「页面打开后每秒 +1」，而是拿 `data-started-at`（服务端
写入的签到时刻）算 `(Date.now() - startedAt) / 1000`。原因：

- 手机锁屏时 `setInterval` 会停，回来时本地累加的值就少了一段
- 系统休眠会让 `Date.now()` 直接跳一大截 —— 但**这正是我们想要的**「真实过去的时间」
- 还做一次服务端对时：偏差超 1 分钟就以服务端时刻为锚重算

### 3.6 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/checkin` | 页面（SSR）。`?year=2025` 切换年份 |
| GET | `/api/checkin` | 当前状态：`{open, session, today_minutes, server_now}` |
| POST | `/api/checkin/start` | 签到。已有进行中的 → **409** |
| POST | `/api/checkin/end` | 签退。没有进行中的 → **409** |

时长计算：签退 − 签到，**向上取整到分钟**；0 秒记 0（不凭空造 1 分钟）。

---

## 4. 题库设计（0.1.4 的核心，本轮未改）

### 4.1 为什么不能靠模板凑数

概念题没有可替换的数字。「`--no-cache` 有什么作用」翻来覆去只有一个正确答案。
硬套模板凑到 2 万道只会得到大量**重复题**，而重复题在刷题时表现为「刚做过一模一样的」——
比少而精更糟。

### 4.2 解法：答案由代码算出来

| 科目 | 可计算的题 | 例子 |
|---|---|---|
| Linux | 权限位运算、umask 相与、算术展开、字段切分、cron 时刻 | `chmod 754` → `rwxr-xr--` |
| Docker | 端口映射方向、镜像分层数、层大小求和、单位换算 | `-p 宿主:容器`，问「外部访问哪个端口」 |
| K8s | QoS 判定、调度可行性、HPA 副本数、探针耗时、DNS 拼接 | requests == limits → Guaranteed |
| 驾照 | 记分累加、超速百分比、停车距离、酒精浓度、续航 | 停车距离 = 反应距离 + 制动距离 |

### 4.3 题量与代码结构

| 科目 | key | 题量 | 模块 |
|---|---|---|---|
| Python 修仙编程 | `py` | 64,000 | `gen_stage01..10.py` |
| Linux 运维 | `linux` | 20,154 | `gen_linux.py` + `gen_linux_dyn.py` |
| Docker 容器 | `docker` | 20,122 | `gen_docker.py` + `gen_docker_dyn.py` |
| K8s 编排 | `k8s` | 20,154 | `gen_k8s.py` + `gen_k8s_dyn.py` |
| 驾照刷题 | `driving` | 20,238 | `gen_driving.py` + `gen_driving_dyn.py` |
| **合计** | | **144,668** | |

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
├── gen_linux_dyn.py        90 族
├── gen_docker_dyn.py       25 族
├── gen_k8s_dyn.py          31 族
├── gen_driving_dyn.py      43 族
└── concept.py              ConceptBank：条目和生成题统一入口
```

`ConceptBank` 靠题号前缀区分：`1.g_chmod_num_sym.0042` 是生成题（`g_` 前缀），
`1.linux_perm_01.0` 是 JSON 条目。生成题走 `build_item()`，条目走 `_build()`。

### 4.4 五个踩过的坑（**都已写进代码注释，但一定要知道**）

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

各章题量（0.1.4，最少章也要 ≥174，不能失衡）：

```
linux  : L1:3100 L2:6190 L3:2076 L4:1698 L5:1629 L6:2294 L7:1717 L8:1082 L9:368
docker : L1:8546 L2:9230 L3:416  L4:252  L5:502  L6:174  L7:1002
k8s    : L1:223  L2:1770 L3:427  L4:3266 L5:1771 L6:8011 L7:1633 L8:608 L9:394 L10:2051
driving: L1:270  L2:8743 L3:1053 L4:5270 L5:320  L6:4268 L7:314
```

### 4.5 低变体族的外壳机制（`variant_dim`）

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

## 5. 怎么跑（命令清单，可直接复制）

```bash
cd /Users/armyseven/Downloads/baidutongbu/tools_for_python_own/101-learnpythonapk

# 环境：uv 虚拟环境（.venv 已存在）
# 若缺失：uv venv --python 3.12 .venv && uv sync

# 测试（214 项，约 65 秒）
uv run pytest -q

# 只跑签到专项（39 项，最快发现打卡问题）
uv run pytest tests/test_checkin.py -q

# 只跑生成器专项（30 项）
uv run pytest tests/test_gen_dyn.py -q

# 查看题库数字
uv run python -c "
from pylearn.bank import subjects
for s in subjects.subjects(): print(f\"{s['icon']} {s['name']}: {s['total']:,}\")
"

# 桌面启动 → http://127.0.0.1:8770
./start.sh
# 或后台跑 + 直接看打卡页
(XDG_DATA_HOME=/tmp/pylearn-preview uv run python -m pylearn &)
curl -s http://127.0.0.1:8770/api/checkin

# 构建 APK（必须 macOS arm64 或 Linux x86_64；需要 JDK 17）
export JAVA_HOME=$(ls -d ~/.local/share/mise/installs/java/17*/ | head -1)
export PATH="$JAVA_HOME/bin:$PATH"
bash build_apk.sh

# 装到真机 / 模拟器
ADB=~/Library/Caches/org.beeware.briefcase/tools/android_sdk/platform-tools/adb
$ADB install -r dist/PyLearn-0.1.5-arm64-v8a-debug.apk
$ADB shell monkey -p com.pylearn.pylearn -c android.intent.category.LAUNCHER 1
$ADB logcat -s python.stdout python.stderr

# ⭐ 调试真机后端：端口转发后就能用 curl 打 App 里的服务
$ADB forward tcp:8799 tcp:8770
curl -s http://127.0.0.1:8799/api/health          # 应看到 platform=android
curl -s -X POST http://127.0.0.1:8799/api/checkin/start -H 'Content-Type: application/json' \
     -d '{"subject":"linux","content":"chmod"}'
$ADB forward --remove-all

# ⭐ 往真机塞测试数据（pull → 改 → push）
$ADB shell "run-as com.pylearn.pylearn cat /data/user/0/com.pylearn.pylearn/files/pylearn/progress.db" > /tmp/db
# ... 用 sqlite3 改 ...
cat /tmp/db | $ADB shell "run-as com.pylearn.pylearn sh -c 'cat > /data/user/0/com.pylearn.pylearn/files/pylearn/progress.db'"
$ADB shell am force-stop com.pylearn.pylearn && $ADB shell am start -n com.pylearn.pylearn/org.beeware.android.MainActivity
```

### 构建顺序（**顺序错了 build_id 会是 "dev"**）

Briefcase 的 `create` 阶段会把 `sources` 整份拷贝，之后再写 `build_info.py` 不会重新拷贝。
`build_apk.sh` 已处理，顺序是：**写 build_id → create → 注入图标 → package**。

### 怎么验证 APK 里真的有新代码

```bash
uv run python -c "
import zipfile, io, re
z = zipfile.ZipFile('dist/PyLearn-0.1.5-arm64-v8a-debug.apk')
inner = zipfile.ZipFile(io.BytesIO(z.read('assets/chaquopy/app.imy')))
print([n for n in inner.namelist() if 'checkin' in n])       # 应有 3 个
print(re.findall(rb'0\.1\.5-\d{14}', inner.read('pylearn/build_info.pyc')))
"
```

---

## 6. 已知限制（写进 README 了，别当 bug 修）

1. **APK 是 debug 签名**，不是 release。上架需要 keystore。
2. **题库是确定性生成**，不是从权威题库抓取。「最新、准确」靠的是：答案由代码算（可验证）、
   条目经人工核对。不是数据源同步。
3. **低变体族靠外壳机制扩量**（见 4.5）。这是设计选择，不是缺陷。
4. **PDF 中文靠自研字体子集化**（`ttf_subset.py` + `pdf_writer.py`），
   只支持 glyf 型 TTF，CFF/OTF 会降级。
5. **`gen_*_dyn.py` 的 `TARGET = 20000` 是声明值**，实际以 `finalize()` 实测容量为准。
6. **热力图格子在小屏上很小**（手机约 4px）。这是「全年 53 周不横向滚动」的代价 ——
   想要更大就只能滚动，或改成按月分段。当前选择是不滚动。

---

## 7. GitHub 发布（**已完成**）

仓库：https://github.com/armyseven/fanren-python

```bash
export PATH="/opt/homebrew/bin:$PATH"
cd /Users/armyseven/Downloads/baidutongbu/tools_for_python_own/101-learnpythonapk

# 推送
git push -u origin main

# 打 tag + Release（附 APK）
git tag -a v0.1.6 -m "0.1.6 — 原生能力补齐 + 字号系统"
git push origin v0.1.6
gh release create v0.1.6 dist/PyLearn-0.1.6-arm64-v8a-debug.apk \
   --title "0.1.6 — 原生能力补齐 + 字号系统" --notes-file RELEASE_NOTES.md
```

已发布的 tag：`v0.1.5`、`v0.1.6`（0.1.5 的 Release 未发，APK 在 `dist/archive/`）

### 提交前检查清单

```bash
git status --short                                    # 确认无调试残留
git log --oneline -1                                  # b00ed85
grep -rn "password\|token\|secret\|\.pem\|\.key" --include="*.py" pylearn/ | head
# 上面这条要人工看，确认没有硬编码凭证（当前只有题库里的示例字符串）
```

---

## 8. 交给下一个 AI 的活（按优先级）

### P0：无（0.1.6 全部完成）

### P1：0.1.6 真机细验（可选，核心路径已验）

**已验**：文件选择器能弹出并选中文件、附件上传落盘、导出 PDF 中文正常、
返回键第一次回上一页 / 第二次退出、5 个 Tab、字号切换。

**未验**：
- 浅色模式（只在深色下测过）
- 超宽屏（>1120px）布局
- 笔记 ZIP 导出（含附件）
- 字号「特大」档在长笔记下的排版

还可以验：
- 真机上点「签退并记录」后，时间线是否立刻出现新条目
- 点热力图方块，「点方块看当天记录」是否变成具体日期和时长
- 切到 2025 年（`?year=2025`），热力图应全灰、年份 chip 高亮正确
- 真机打卡页首屏，热力图本体在折叠线以下（月份标签刚好在首屏底部）——
  这是「先签到、再看图」的预期顺序，不算 bug；但若用户反馈「看不到图」就加个锚点

### P2：APK 体积（可选）
30MB 偏大（Python 运行时）。若要减小：查 `build/` 里是否有重复资源、
考虑 `--release` + ProGuard（Briefcase 支持有限）。

### P3：题库再扩充（可选）
当前四科各 2 万。若要更多：
1. 在 `gen_*_dyn.py` 加新的 `GenFamily` + `_build_xxx` 函数
2. 每族必须：① 答案由代码算 ② 容量能被 `check_capacity` 跑满 ③ 题干唯一
3. 跑 `uv run pytest tests/test_gen_dyn.py -q` 验证
4. **不要**手写容量数字——`finalize()` 会实测修正

---

## 9. 常见坑（给下一个 AI 的预警）

| 坑 | 症状 | 解法 |
|---|---|---|
| Gradle 报 `UP-TO-DATE` | 以为代码没打进去 | 用 `uv run python` 解包 `assets/chaquopy/app.imy` 核对 `.pyc` 和 `build_id`（第 5 节有现成命令） |
| `patch` 报 `file was modified since last read` | 文件被外部改过 | 先 `read_file` 全量读，再 `write_file` 重写 |
| 正则批量改代码 | 改坏语法 | 改完立刻 `python3 -c "import ast; ast.parse(...)"` 验语法 |
| 内置 `hash()` | 跨进程不稳定 | 用 `sum(ord(c))` 或 `hashlib` |
| 概念题硬凑模板 | 重复题 | 只扩「能算答案」的族；低变体用 `variant_dim` 外壳 |
| 每章题量悬殊 | 刷题体验差 | `allocate(floor_per_stage=300)` + 补弱章族 |
| **热力图月份/星期标签错位** | 标签和格子差半格 | 三者必须共用同一份 `grid-template-columns`；星期字号必须小于格子（见 3.4） |
| **Jinja `loop.parent`** | `'LoopContext' object has no attribute 'parent'` | Jinja 的 loop 没有 `.parent`。嵌套循环要在后端算好索引（`checkin.calendar()` 给每个格子算了 `row`/`col`） |
| **`browser_exec` 的 `page_info()`** | 返回 dict，不能切片 | `page_info()` 返回 dict，要 `str(info)[:1500]` |
| **`browser_exec` + `location.reload()`** | 页面变 `about:blank` | reload 后要重新 `new_tab(url)`，或直接 `new_tab` 一次 |
| **`vision_analyze` 图片太大** | `Image width exceeds maximum allowed size (5120px)` | `sips -Z 2800 <in> --out <out>` 先缩 |
| **`terminal` 里 `nohup ... &`** | 被工具拒绝（`uses shell-level background wrappers`） | 改用 `terminal(background=true)` |
| 模拟器看不到 UI | `monkey` 起不来 / 停在桌面 | 用 `am start -n com.pylearn.pylearn/org.beeware.android.MainActivity` |
| **测试夹具 `client` 污染** | 前一个用例的「进行中签到」让后一个 409 | 有状态的功能不能共用全局 `client`，要写 `client(data_dir)` 的局部夹具 |
| `@url:` 前缀 | 用户粘的 URL 会带 `@url:\`...\`` 进 shell | 执行前去掉前缀和反引号 |
| 用户纠正过：别凭截图断言「抄错」 | 长字符串 OCR 不可靠 | 让用户从服务端打印真值 |

---

## 10. 关键文件速查

```
pylearn/engine/checkin.py          ← 签到引擎（0.1.5 新增，改打卡先读）
pylearn/routes/checkin_routes.py   ← 打卡页面 + 接口
pylearn/templates/checkin.html     ← 签到页模板
tests/test_checkin.py              ← 签到测试（39 项）
pylearn/bank/genbase.py            ← 生成器基础设施
pylearn/bank/concept.py            ← ConceptBank，条目+生成题统一入口
pylearn/bank/gen_linux_dyn.py      ← 90 族
pylearn/bank/gen_docker_dyn.py     ← 25 族
pylearn/bank/gen_k8s_dyn.py        ← 31 族
pylearn/bank/gen_driving_dyn.py    ← 43 族
pylearn/bank/subjects.py           ← 科目注册表
pylearn/bank/search.py             ← 跨科目搜索
pylearn/engine/progress.py         ← 课时进度 / 错题本（sqlite3 + WAL）
pylearn/engine/notes.py            ← 笔记
pylearn/engine/ttf_subset.py       ← TTF 子集化（PDF 中文）
pylearn/engine/pdf_writer.py       ← Type0/CIDFontType2 嵌入
pylearn/static/app.css             ← 全部样式（含热力图，约 1500 行）
pylearn/static/app.js              ← 全部前端逻辑（含 initCheckin）
tests/test_gen_dyn.py              ← 生成器专项测试（30 项）
tests/test_subjects_notes.py       ← 多科目+笔记测试
scripts/check_bank.py              ← 题库校验
scripts/make_icons_art.py          ← 图标生成（256px 源）
build_apk.sh                       ← 构建入口（含 4 道闸门）
RELEASE_NOTES.md                   ← 0.1.5 发布说明
DELIVERY.md                        ← 0.1.0 的交付报告（**内容已过期**，看本文档）
```

### 造测试数据的脚本（`/tmp/seed_checkin.py`）

```python
import os, random
from datetime import datetime, timedelta
os.environ["XDG_DATA_HOME"] = "/tmp/pylearn-preview"   # 指到临时目录，别污染真库
from pylearn.engine import checkin, progress
checkin.init()
today = datetime.now().date()
# 循环 back in range(0, 200)，按概率插入 checkin_session 行
# WITH_OPEN=1 时额外插一条 end_at IS NULL 的「学习中」
```

---

**接手时第一件事**：跑 `uv run pytest -q` 确认 214 项全绿，再看 `git log --oneline -3`
确认在 `2c2b247`。
