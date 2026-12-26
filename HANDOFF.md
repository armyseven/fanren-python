# HANDOFF — PyLearn / 凡人修仙传

> **给接手 AI 的一句话**：这是个离线刷题 App（Python + Briefcase 打 APK）。
> 今天的活是**把四门副科从 100 多题扩到各 2 万题**，已完成、已测、已打包、已提交。
> **唯一没做完的是「上传 GitHub」——缺用户授权**。看第 7 节。

**项目路径**：`/Users/armyseven/Downloads/baidutongbu/tools_for_python_own/101-learnpythonapk`
**文档语言**：中文（用户要求）
**最后更新**：2026-12-26 22:20

---

## 1. 今天做了什么（按时间线）

| 时间 | 提交 | 内容 |
|---|---|---|
| 17:47–18:15 | `8f22b4f` `acfbe4f` `fb02dc2` `a2b151d` `df00964` | **0.1.0 基线**：29 课时 Python 自学系统、86 测试、真机验证、App 图标注入 |
| 18:15–21:15 | `d766c41` | **0.1.3**：图标换成新 logo、UI 玻璃拟态改版、新增笔记板块（Markdown+图片+PDF 导出）、新增搜索、新增 Linux/Docker/K8s/驾照四门副科、作者署名、开源三件套（README/LICENSE/CI） |
| 21:15–22:14 | `3097e14` | **0.1.4**：四门副科各扩到 2 万题（**本次核心工作**） |

### 用户三次提的需求（原话）

1. **0.1.2 轮**：除 Python 外其他科目也要「几万题库」+ 作者署名 `armyseven` / `army.seven@outlook.com` + 上传 GitHub 公开仓库并建项目首页
2. **0.1.3 轮**：优化 0.1.2 → 0.1.3，保留 0.1.2；新增科目要「最新、准确」
3. **0.1.4 轮**（最新）：Linux / Docker / K8s / 驾照**各要几万道题**，都要「最新、准确」

---

## 2. 当前状态（一句话一项，都已验证）

| 项 | 状态 | 证据 |
|---|---|---|
| 版本 | **0.1.4** | `pyproject.toml` 第 3、26 行 |
| 题库总量 | **144,668** | 见第 3 节表格 |
| 测试 | **175 项全绿** | `uv run pytest -q` |
| APK | 已构建，**未装机验证** | `dist/PyLearn-0.1.4-arm64-v8a-debug.apk`（29M，`build_id=0.1.4-20261226221337`）；构建后尝试 `adb install` 时模拟器已关（`no devices/emulators found`），**真机验收待做**，见第 8 节 P1 |
| 0.1.3 保留 | ✅ | `dist/archive/PyLearn-0.1.3-arm64-v8a-debug.apk` + git `d766c41` |
| 0.1.2 保留 | ⚠️ **仅 APK** | git 历史里**没有** 0.1.2 独立提交（只有 0.1.0 / 0.1.3 / 0.1.4）；0.1.2 的代码随 `d766c41` 一起演进，未单独打快照。APK 产物也未单独留存（`dist/archive` 里只有 0.1.3 和 0.1.4） |
| 作者署名 | ✅ | `pyproject.toml:29`、`config.py:15-17`（AUTHOR / AUTHOR_EMAIL / AUTHOR_GITHUB）、关于页 `me.html:46` 用 `{{ author }}` 渲染、`report.py:33` 导出报告带署名、`LICENSE` |
| 工作区 | 干净 | `git status --short` 无输出 |
| **GitHub 上传** | ❌ **未完成** | 见第 7 节 |

---

## 3. 题库最终数字

| 科目 | key | 0.1.3 | 0.1.4 | 模块 |
|---|---|---|---|---|
| Python 修仙编程 | `py` | 64,000 | 64,000 | `gen_stage01..10.py` |
| Linux 运维 | `linux` | 154 | **20,154** | `gen_linux.py` + `gen_linux_dyn.py` |
| Docker 容器 | `docker` | 122 | **20,122** | `gen_docker.py` + `gen_docker_dyn.py` |
| K8s 编排 | `k8s` | 154 | **20,154** | `gen_k8s.py` + `gen_k8s_dyn.py` |
| 驾照刷题 | `driving` | 238 | **20,238** | `gen_driving.py` + `gen_driving_dyn.py` |
| **合计** | | 64,668 | **144,668** | |

各章题量（0.1.4，最少章也要 ≥174，不能失衡）：

```
linux  : L1:3100 L2:6190 L3:2076 L4:1698 L5:1629 L6:2294 L7:1717 L8:1082 L9:368
docker : L1:8546 L2:9230 L3:416  L4:252  L5:502  L6:174  L7:1002
k8s    : L1:223  L2:1770 L3:427  L4:3266 L5:1771 L6:8011 L7:1633 L8:608 L9:394 L10:2051
driving: L1:270  L2:8743 L3:1053 L4:5270 L5:320  L6:4268 L7:314
```

---

## 4. 0.1.4 的核心设计（**接手前必读，这是最容易踩坑的地方**）

### 4.1 为什么不能靠模板凑数

概念题没有可替换的数字。「`--no-cache` 有什么作用」翻来覆去只有一个正确答案。
硬套模板凑到 2 万道只会得到大量**重复题**，而重复题在刷题时表现为「刚做过一模一样的」——
比少而精更糟。

### 4.2 解法：答案由代码算出来

这四门课里有一大片题的**答案本来就能算**，不是背出来的：

| 科目 | 可计算的题 | 例子 |
|---|---|---|
| Linux | 权限位运算、umask 相与、算术展开、字段切分、cron 时刻 | `chmod 754` → `rwxr-xr--`（r=4 w=2 x=1 相加） |
| Docker | 端口映射方向、镜像分层数、层大小求和、单位换算 | `-p 宿主:容器`，问「外部访问哪个端口」→ 冒号前面那个 |
| K8s | QoS 判定、调度可行性、HPA 副本数、探针耗时、DNS 拼接 | requests == limits → Guaranteed；间隔 × 阈值 = 判失败耗时 |
| 驾照 | 记分累加、超速百分比、停车距离、酒精浓度、续航 | 停车距离 = 反应距离 + 制动距离；续航 = 油量 ÷ 油耗 × 100 |

### 4.3 代码结构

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

# 测试（175 项，约 3-5 分钟；生成器容量校验很慢）
uv run pytest -q

# 只跑生成器专项（30 项，最快发现题库问题）
uv run pytest tests/test_gen_dyn.py -q

# 查看题库数字
uv run python -c "
from pylearn.bank import subjects
for s in subjects.subjects(): print(f\"{s['icon']} {s['name']}: {s['total']:,}\")
"

# 桌面启动 → http://127.0.0.1:8770
./start.sh

# 构建 APK（必须 macOS arm64 或 Linux x86_64；需要 JDK 17）
export JAVA_HOME=$(ls -d ~/.local/share/mise/installs/java/17*/ | head -1)
export PATH="$JAVA_HOME/bin:$PATH"
bash build_apk.sh

# 装到真机（当前有 emulator-5554 在线）
ADB=~/Library/Caches/org.beeware.briefcase/tools/android_sdk/platform-tools/adb
$ADB install -r dist/PyLearn-0.1.4-arm64-v8a-debug.apk
$ADB shell monkey -p com.pylearn.pylearn -c android.intent.category.LAUNCHER 1
$ADB logcat -s python.stdout python.stderr
```

### 构建顺序（**顺序错了 build_id 会是 "dev"**）

Briefcase 的 `create` 阶段会把 `sources` 整份拷贝，之后再写 `build_info.py` 不会重新拷贝。
`build_apk.sh` 已处理，顺序是：**写 build_id → create → 注入图标 → package**。

---

## 6. 已知限制（写进 README 了，别当 bug 修）

1. **APK 是 debug 签名**，不是 release。上架需要 keystore。
2. **题库是确定性生成**，不是从权威题库抓取。「最新、准确」靠的是：答案由代码算（可验证）、
   条目经人工核对。不是数据源同步。
3. **低变体族靠外壳机制扩量**（见 4.5）。这是设计选择，不是缺陷。
4. **PDF 中文靠自研字体子集化**（`ttf_subset.py` + `pdf_writer.py`），
   只支持 glyf 型 TTF，CFF/OTF 会降级。
5. **`gen_*_dyn.py` 的 `TARGET = 20000` 是声明值**，实际以 `finalize()` 实测容量为准。

---

## 7. 未完成：GitHub 上传（**卡在这里，需要用户授权**）

### 现状

- `gh` CLI **已安装**：`/opt/homebrew/bin/gh` v2.108.0
- **未登录**：`gh auth status` → `You are not logged into any GitHub hosts`
- **无远程**：`git remote -v` 空
- **无标签**：`git tag` 空
- SSH 公钥**未**加到 GitHub（`ssh -T git@github.com` → `Permission denied (publickey)`）
- 无 `GH_TOKEN` / `GITHUB_TOKEN` 环境变量

### 需要用户做的一件事（三选一）

| 方案 | 操作 |
|---|---|
| **A. token（最快）** | 去 https://github.com/settings/tokens 建 classic token（勾 `repo`），把值给 AI |
| **B. 网页授权** | 用户自己跑 `gh auth login`（选 HTTPS → 浏览器授权），完事告诉 AI |
| **C. SSH key** | 把 `~/.ssh/id_ed25519.pub` 内容加到 GitHub → Settings → SSH keys |

**倾向 A 或 B。**

### 授权完成后要做的（按顺序）

```bash
export PATH="/opt/homebrew/bin:$PATH"
cd /Users/armyseven/Downloads/baidutongbu/tools_for_python_own/101-learnpythonapk

# 1. 确认登录
gh auth status

# 2. 建公开仓库并推送（仓库名用户未定，建议 fanren-python 或 pylearn）
gh repo create armyseven/<repo> --public --source=. --push \
   --description "离线多科目刷题 App：Python / Linux / Docker / K8s / 驾照，14 万题"

# 3. 加 topics
gh repo edit --add-topic python --add-topic android --add-topic apk \
   --add-topic quiz --add-topic offline --add-topic learning

# 4. 打 tag 并发 Release（附 APK）
git tag -a v0.1.4 -m "0.1.4 — 四门副科各 2 万题"
git push origin v0.1.4
gh release create v0.1.4 dist/PyLearn-0.1.4-arm64-v8a-debug.apk \
   --title "0.1.4" --notes-file RELEASE_NOTES.md   # 需要的话先写这个文件
```

### 仓库需要的东西（都已备好，就在仓库里）

- `README.md` — 五科目表、题量说明、功能、构建流程、项目结构、开发约定、已知限制
- `LICENSE` — MIT，`Copyright (c) 2026 armyseven`
- `.github/workflows/test.yml` — CI（pytest + `scripts/check_bank.py`）
- `.gitignore` — 已排除 `out.txt` / `test.txt` / `*.log` / `.idea/` / `.vscode/` / `*.swp`

### 提交前检查清单（已做过，重置后要重做）

```bash
git status --short                                    # 确认无调试残留
git log --oneline -1                                  # 3097e14
grep -rn "password\|token\|secret\|\.pem\|\.key" --include="*.py" pylearn/ | head
# 上面这条要人工看，确认没有硬编码凭证（当前没有）
```

---

## 8. 交给下一个 AI 的活（按优先级）

### P0：GitHub 上传
等用户授权（第 7 节）。授权后按第 7 节命令执行。

### P1：真机验收 0.1.4
APK 已构建但**未装机验证**。当前 `emulator-5554` 在线，可以直接：
```bash
ADB=~/Library/Caches/org.beeware.briefcase/tools/android_sdk/platform-tools/adb
$ADB install -r dist/PyLearn-0.1.4-arm64-v8a-debug.apk
# 然后验证：
# 1. 首页显示五张科目卡片
# 2. 进 Linux 刷题，抽 10 道，答案要判对（重点：生成题）
# 3. 进 Docker / K8s / 驾照 各抽 10 道
# 4. 点「再来五道」，确认不重复
# 5. 笔记板块：写一条 → 导出 PDF → 确认中文正常
# 6. 搜索：搜「探针」「chmod」
```

### P2：APK 体积（可选）
29MB 偏大（Python 运行时）。若要减小：查 `build/` 里是否有重复资源、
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
| Gradle 报 `UP-TO-DATE` | 以为代码没打进去 | 用 `uv run python` 解包 `assets/chaquopy/app.imy` 核对 `.pyc` 和 `build_id`（今天就这么验证的） |
| `patch` 报 `file was modified since last read` | 文件被外部改过 | 先 `read_file` 全量读，再 `write_file` 重写 |
| 正则批量改代码 | 改坏语法（今天踩了） | 改完立刻 `python3 -c "import ast; ast.parse(...)"` 验语法 |
| 内置 `hash()` | 跨进程不稳定 | 用 `sum(ord(c))` 或 `hashlib` |
| 概念题硬凑模板 | 重复题 | 只扩「能算答案」的族；低变体用 `variant_dim` 外壳 |
| 每章题量悬殊 | 刷题体验差 | `allocate(floor_per_stage=300)` + 补弱章族 |
| `@url:` 前缀 | 用户粘的 URL 会带 `@url:\`...\`` 进 shell | 执行前去掉前缀和反引号 |
| 用户纠正过：别凭截图断言「抄错」 | 长字符串 OCR 不可靠 | 让用户从服务端打印真值 |

---

## 10. 关键文件速查

```
pylearn/bank/genbase.py           ← 生成器基础设施（最重要，先读）
pylearn/bank/concept.py           ← ConceptBank，条目+生成题统一入口
pylearn/bank/gen_linux_dyn.py     ← 90 族
pylearn/bank/gen_docker_dyn.py    ← 25 族
pylearn/bank/gen_k8s_dyn.py       ← 31 族
pylearn/bank/gen_driving_dyn.py   ← 43 族
pylearn/bank/subjects.py          ← 科目注册表
pylearn/bank/search.py            ← 跨科目搜索
pylearn/engine/ttf_subset.py      ← TTF 子集化（PDF 中文）
pylearn/engine/pdf_writer.py      ← Type0/CIDFontType2 嵌入
tests/test_gen_dyn.py             ← 生成器专项测试（30 项）
tests/test_subjects_notes.py      ← 多科目+笔记测试
scripts/check_bank.py             ← 题库校验（Python 题库用）
scripts/make_icons_art.py         ← 图标生成（256px 源）
build_apk.sh                      ← 构建入口（含 4 道闸门）
DELIVERY.md                       ← 0.1.0 的交付报告（**内容已过期**，看本文档）
```

---

**接手时第一件事**：跑 `uv run pytest -q` 确认 175 项全绿，再看 `git log --oneline -3` 确认在 `3097e14`。
