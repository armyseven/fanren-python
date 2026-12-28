# 0.1.13（待发布）— 文字裁切修复 + App 内检测更新 / 升级安装

> 用户反馈：「字显示不完整；没有升级按钮检测更新安装」。
> 这一版把首页顶部被切成半截的文字修掉，并在 App 内补上完整的
> **检查更新 → 下载 APK → 调起系统安装器** 闭环。11 类语言题库、13 组动效、5 套主题全部保留。

**当前状态**：代码与测试已完成（413 passed），版本号仍为 `0.1.12`，
未打包 APK、未提交、未发 Release —— 等用户说「打包发布」再走发布流程。

---

## 1. 「字显示不完整」的三个根因

截图里顶栏下方的首页大标题只剩下半截。排查下来不是字体或字号问题，是滚动与定位：

1. `html, body { overflow-x: hidden; }` 让 **body 变成滚动容器**。里面的
   `position: sticky` 不再相对视口吸附，滚动时顶栏跟着内容一起往上跑；
   不同 WebView 版本下表现还不一样（有的顶栏被切、有的内容被切）。
2. `.topbar` 是 sticky + `z-index: 20`，会**盖住从它下面滚过的内容**：
   内容上移几十像素时，标题上半在栏背后、下半露在栏外，正是「半截字」。
3. WebView 会**恢复上次的滚动位置**，App 一打开就可能停在这个半截状态。

修复：

```css
html { overflow-x: hidden; scroll-padding-top: var(--topbar-h); }
body { overflow-x: clip; }   /* clip 只裁切，不生成滚动容器 */
.topbar { position: relative; }  /* 随内容滚动，不再覆盖内容 */
```

```js
if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
function initScrollTop() { /* 带锚点时不干预，否则 scrollTo(0,0) + rAF 兜一次 */ }
```

底部 `tabbar` 仍是 fixed，导航入口不丢；`motion.js` 里依赖 `window.scrollY`
的景深滚动 / 圆柱列表 / 高光位移完全不受影响（滚动容器没换）。

**顺手修掉一个真 bug**：`.btn { display: inline-flex }` 覆盖了浏览器 UA 的
`[hidden] { display: none }`，导致「下载并安装」按钮在还没检查更新时就显示出来。
补了全局 `[hidden] { display: none !important; }`。

## 2. 升级闭环

| 环节 | 实现 |
|---|---|
| 入口 | 「我的 → 版本更新」面板；首页 hero 下「检测更新 / 升级安装」胶囊，跳 `/me#update-block` 自动开始检查 |
| 检查 | `GET /api/update/check?force=1` → GitHub Releases `latest`；8s 超时、5 分钟缓存、三段版本号比较；返回新版号、发布时间、Release 说明、APK 资产与大小 |
| 下载 | `POST /api/update/download` 起后台线程流式下载（64KB chunk、`.part` 原子改名），`GET /api/update/status` 给 phase/进度；前端 600ms 轮询画进度条 |
| 安装 | 下载完成自动 `POST /api/update/install` → Android 调起系统安装器；桌面版明确提示并给发布页链接 |
| 安全 | `APK_HOSTS` 只允许 `github.com` / `*.githubusercontent.com`，路径必须是 `.apk`，且 302 后的最终地址再校验一次；离线/失败时给可读错误与发布页 |

前端 `initUpdate()` 的所有请求都打本地 `127.0.0.1:8770`，GitHub 请求只在后端
`pylearn/engine/updater.py` 发生；离线自学路径完全不受影响。

## 3. Android 安装的三条硬约束

1. API 26+ 装 APK 必须声明 `android.permission.REQUEST_INSTALL_PACKAGES`，
   并由用户在系统弹窗里授予「安装未知应用」—— 代码无法代劳。
   `build_apk.sh` 在 **briefcase create 之后**注入该权限（create 会整份覆盖 Manifest，
   和图标注入是同一个坑）。
2. Android 7+ 不能用 `file://` Uri。`install_apk()` 走 `FileProvider`
   （`com.pylearn.pylearn.fileprovider`）+ `ACTION_VIEW` +
   `FLAG_GRANT_READ_URI_PERMISSION`，且 `startActivity` 放主线程。
3. `file_paths.xml` 只声明 `<cache-path name="shared" path="shared/"/>`，
   所以 `update_apk_dir()` 必须落在 `<cache>/shared/`，换目录会抛
   "Failed to find configured root"。

`build_apk.sh` 同时把 `VERSION = "${VER}"` 写进 `pylearn/build_info.py`，
`updater.current_version()` 优先读它，回退解析 `BUILD_ID` 前缀。

## 4. 验证

- `pytest -q`：**413 passed**（新增 `tests/test_update.py` 14 项：版本比较、
  域名白名单、缓存/离线/无 APK 分支、下载状态机、4 条路由、前端控件、
  打包注入、裁切修复断言）。沙箱里若 `tmp_path` 报 FileExistsError，
  加 `--basetemp=/tmp/pylearn-pytest`。
- 真机之外的实测：`curl /api/update/check?force=1` 成功连上 GitHub，
  返回 `latest: v0.1.12 / has_update: false`，Release 说明正常截断。
- 412×915 视口快照：首页品牌名、大标题与新入口完整无裁切；
  「我的 → 版本更新」面板只显示「检查更新」与「发布页」，进度条/说明/下载按钮正确隐藏。
