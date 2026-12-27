# 0.1.6 — 手感修复

这一版没有新功能，全是「用着别扭」的地方：手机上返回键直接退出、笔记传不了图、导出没反应、字太小。

## 修复

### 返回键：第一次返回上一页，第二次退出

原来按返回键**直接退出 App**，这是最伤手感的一个 —— 刷题刷到一半手滑就没了。

现在接管了 `OnBackPressedDispatcher`：还有上一页就正常返回，到栈底再按一次才退出（2 秒内有效，超时重新计时）。

> 实现上没有重写 `MainActivity.onBackPressed`：Briefcase 每次 `create` 都会覆盖
> `src/main/java/org/beeware/android/`，改那里活不过下一次构建。改用 Chaquopy 的
> `dynamic_proxy` 在 Python 里子类化 Android 类，零原生代码、每次构建自动生效。

### 笔记「插入图片/文件」能选文件了

原因：Toga 的 Android WebView **只设了 `WebViewClient`，没设 `WebChromeClient`**。
文件选择器由 `WebChromeClient.onShowFileChooser` 拉起，没这个 client 就没有任何回调 ——
点了按钮，输入框永久沉默。

修法是补一个 `WebChromeClient`，用 `startActivityForResult` 拉起系统文件选择器，
结果通过 `ValueCallback<Uri[]>` 回传给 WebView。

六个坑（都写进代码注释了）：
- `WebChromeClient` 是**抽象类**，`dynamic_proxy` 继承不了（报 `is not a Java interface`），
  必须用 `static_proxy`，并在 `pyproject.toml` 的 `build_gradle_extra_content` 里声明
- `@Override` 的参数类型**必须是 Java 类型**：写 `object` / `str` 会报
  `cannot resolve 'object' (binding not found)`；写 `Object` 能通过检查但生成的
  Java 方法签名对不上父类，报「方法不会覆盖或实现超类型的方法」—— 要写精确的 `WebView`
- 原始类型要用 `jlong` 不是 `java.lang.Long`（后者生成装箱类型，签名不匹配）
- `filePathCallback` 必须**恰好调用一次**：不调 → 输入框永久卡死；调两次 → `IllegalStateException`
- 取消时也要调 `onReceiveValue(null)`，不能直接 return
- 回传值必须是真正的 `Uri[]`（用反射建数组），传 Python list 会 `ClassCastException`
- `onReceiveValue` 必须在**主线程**调用，否则 WebView 静默丢弃（不抛异常、不打日志）

还有两个前端坑：
- `<input type="file">` **不能加 `hidden`**（`display:none`）。Android WebView 里
  这种 input 在 `onReceiveValue()` 回传 Uri 后**不触发 `change` 事件** ——
  原生层日志一切正常，页面毫无反应。改成 off-screen 定位 + 1×1 + `opacity:0`
- `btoa(String.fromCharCode(...new Uint8Array(buf)))` 对 1MB+ 文件会
  `RangeError: Maximum call stack size exceeded`（展开运算符把整个数组当参数）。
  改用 `FileReader.readAsDataURL()`

顺带修了「上传后内容消失」：原来上传成功会 `location.reload()`，把刚插进正文的
Markdown 一起冲掉了。改成只重渲染附件列表。

### 笔记「导出」有反应了

原因：`WebView.setDownloadListener` 没设。WebView 收到 `Content-Disposition: attachment`
时不知道该交给谁，直接把响应丢了 —— 所以点导出链接毫无反应。

修了两层：
- **原生层**：补 `DownloadListener`，在后台线程抓 URL 写进
  `<外部私有目录>/Downloads/`（**不需要任何存储权限**，用户能在「文件」App 里找到）
- **前端层**：`fetch` 拿内容 → base64 → `POST /api/notes/save`，Python 直接写文件

> ⚠️ **WebView 的下载管线在 Android 上完全走不通**，三条路都试过：
> 1. 直接导航到导出 URL → WebView 把响应读进内存，给原生层一个 `blob:` URL，
>    原生层抓不到渲染进程内存 → **0 字节文件**
> 2. `fetch` + `URL.createObjectURL()` + `<a download>` → blob URL 走 WebView
>    内部数据通道，**不触发 DownloadListener**
> 3. `fetch` + `FileReader` → data URL + `<a download>` → WebView 又把
>    data URL 转成 blob URL，回到第 1 种
>
> 最终方案是**完全绕开**：前端把内容 base64 编码后 POST 给 Python 落盘。

> 没用 Android 的 `DownloadManager`：它要 `POST_NOTIFICATIONS` 权限，而且把
> `127.0.0.1` 的 URL 交给系统进程下载很脆弱。

### 预览区显示的是 HTML 源码

这是 0.1.3 就有的 bug，一直没人发现。`md_to_html()` 返回的是**已转义好的 HTML**，
但 Jinja 的 autoescape 不知道，又转义了一次 —— 预览区显示 `<h1>标题</h1>` 而不是渲染后的标题。

修法是在 `pages.py` 里用 `Markup` 包一层。加了回归测试。

## 界面优化

用 [ui-ux-pro-max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) 的设计规则做的。

### 字体整体放大

**这是这版最直接的改进。**

- 字号系统从写死 `px` 改成 `rem`。原来「我的 → 设置 → 字号」那个按钮**点了没用** ——
  全站都是 px，改 `html` 的 font-size 没有任何元素跟随
- 基准从 13-14px 提到 **15-16px**：正文 15px（原 13）、次要信息 14px（原 12）、辅助 13px（原 11）
- 手机上再整体放大一档：正文 16px、标题 22px
- 字号档位从「13 / 14 / 16」改成「标准 / 大 / 特大」（15 / 16 / 18），并且现在**真的生效**

### 触控目标 44 / 48px

- 按钮 `min-height` 36 → **44px**（手机 48px），Android 推荐 48dp
- 图标按钮 36 → 44px，输入框最小高度 48px
- 底部 Tab 整块 56px 可点

### 底部导航：6 个 → 5 个，图标 + 文字

6 个 Tab 在手机上每个不到 65px，字挤到 11px 还要折行。

- 砍掉「控制台」Tab（不是日常入口），移到「我的 → 工具」
- 剩下 5 个改成**竖排图标 + 文字**：眼睛先看到图标形状，不用逐字读就能定位
- 选中项：顶部一条短横 + 图标上浮，不再用整块背景（深色玻璃底上加底色会发糊）

### 笔记编辑页

- **状态条**：字数统计（中文按字、英文按词）+ 保存状态（已保存 / 有未保存的修改 / 保存中 / 失败）
- **Markdown 工具栏**：H1 / H2 / 粗体 / 斜体 / 代码 / 列表 / 引用 / 链接，选中文字就包裹
- **双栏带标题栏**：「Markdown」/「预览」一眼分清，不用再靠内容猜
- **Ctrl/⌘ + S 保存**（手机上自动隐藏提示）
- 上传附件不再整页刷新

### 可访问性

- **焦点环**：所有可交互元素统一 `:focus-visible`，原来只有 5 个控件有
- **`prefers-reduced-motion`**：保留 1ms 过渡（否则按压反馈完全消失），去掉位移/缩放
- **`hover: none` 设备**：触屏上 `:hover` 会「粘」在最后一个点过的元素上，看着像选中态 —— 只在真支持 hover 的设备上应用
- 保存状态用**颜色 + 文字**双表达，不只靠颜色（色盲用户分不出绿黄）
- 大屏内容区最大宽度 1120px：超宽屏上正文拉到 1500px+ 行长过宽，阅读疲劳

## 数据

无数据库变更，旧版本升级直接覆盖安装即可。

## 测试

`uv run pytest` → **216 项全绿**（新增 2 项：预览渲染回归、Tab 结构适配）

真机（emulator-5554, API 35）验证：
- 返回键第一次返回上一页、第二次退出
- 文件选择器能弹出
- 导出 PDF 落到 Downloads 目录
- 5 个 Tab 图标 + 文字正常
- 字号「标准 / 大 / 特大」切换生效

---

**作者**：armyseven · army.seven@outlook.com

---

# 0.1.5 — 学习打卡

新增「打卡」板块：学习前签到，学完签退，系统自动累计时长并铺成一年的热力图。

**签到 / 签退**
- 学习前点「签到」，记下科目、这次学什么、学得怎么样（没懂 / 有点懵 / 一般 / 基本掌握 / 很熟练）
- 学习中显示实时秒表，以服务端时刻为基准 —— 锁屏、切后台、系统休眠都算数，不会停摆
- 学完点「签退并记录」，自动计算本次时长（向上取整到分钟）
- 忘了签退也不丢：下次打开显示「学习中」，补个内容就能签退

**年度热力图**（GitHub Contributions 风格）
- 7 行 × 53 列，按当日累计时长分 5 档绿色
- 月份标签压在对应周列左边缘，左侧只标「一/三/五」
- 点任意方块看当天累计时长；格子宽度随窗口自适应，全年不横向滚动

**学习活动**（GitHub Contribution activity 风格）
- 按月分组的时间线，月份标题 + 横线 + 当月总时长
- 每条记录：日期、时间区间、科目、掌握程度、时长、学习内容

**统计**
- 连续签到天数、最长连续、本月时长、累计时长、平均每次时长
- 按科目的年度时长分布条形图

签到记录存在 `progress.db` 的 `checkin_session` 表，热力图、连续天数、科目分布
全部从明细聚合，不维护额外计数表。
