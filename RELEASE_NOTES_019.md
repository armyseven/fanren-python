# 0.1.9 — 13 组交互动效

> 发布：2026-12-28 ｜ 作者：armyseven ｜ MIT
> 上一版：0.1.8（已归档到 `dist/archive/`）

---

## 原始需求 8 组

| # | 效果 | 位置 |
|---|---|---|
| 1 | Card 3D 透视倾斜 + 径向反射流光 + 松手弹簧回正 | 全部卡片 |
| 2 | 胶囊按钮 → 弹窗面板的流体形态变换 | 「我的」页右下角 |
| 3 | 按钮按压 `scale(0.96)` + 深度内阴影 + 释放超调回弹 | 全部按钮 |
| 4 | 折线图横向滑动 + 数据点磁吸 + 顶部滚动计数器 | 打卡页 |
| 5 | 底部抽屉：阻尼橡皮筋 + 按速度吸附锚点 | 「我的」页 |
| 6 | Card 旋转渐变描边 + 底部呼吸弥散背光 | 全部卡片 |
| 7 | 列表交错入场（Stagger）+ 弹性向上滑入 | 课程/工具列表 |
| 8 | Card → 详情页共享元素转场 | 科目卡 |

## 追加 5 组

| # | 效果 |
|---|---|
| 9 | 液态玻璃栏：模糊 + 折射高光随滚动位移 + 文字色按内容亮度自适应 |
| 10 | 封面取色光晕：提取主色 + 补色，色值连续插值 |
| 11 | 景深分层滚动：不同层速 + 模糊/亮度由滚动驱动 |
| 12 | 圆柱卷收列表：按视区位置做 `rotateY`/`scale`/渐隐 |
| 13 | 液滴粘连拖拽：SVG 连接桥，颈宽随距离变细，超阈值断开回弹 |

---

## 实现要点

### 不引入任何动画库

8 个效果里只有「松手回弹」需要真弹簧，CSS 的 `cubic-bezier` 已能近似：

```css
--ease-spring: cubic-bezier(.34, 1.56, .64, 1);   /* 轻微超调 4% */
--ease-fluid:  cubic-bezier(.22, 1, .36, 1);      /* 高阻尼，无超调 —— morph 专用 */
--ease-out-expo: cubic-bezier(.16, 1, .3, 1);     /* 入场：快起步长尾巴 */
```

引入弹簧库要多 15KB + 一个依赖，离线 App 里不值得。

### 代码组织

- `pylearn/static/motion.js` —— 动效引擎（约 1200 行），单一 rAF 循环
- `pylearn/static/app.css` 第 9~13 节 —— 全部动效样式
- 业务逻辑（签到/笔记/搜索）在 `app.js`，不混进 motion.js

### 性能纪律

1. **只动画 `transform` / `opacity` / `filter`** —— 前两者走合成器（GPU），
   `width`/`height`/`top`/`left` 触发重排重绘，Android WebView 上差一个数量级
2. **指针移动用 rAF 节流** —— 触屏 `pointermove` 能到 120Hz
3. **所有 `pointermove`/`scroll` 监听加 `{passive: true}`**
4. **滚动驱动的动效统一在一个 rAF 循环**
5. **`will-change` 用完撤掉** —— 长期挂着占显存
6. **尊重 `prefers-reduced-motion`** —— 关动效但保留 1ms 过渡

实测：打卡页整屏滚动 8 次，`PerformanceObserver` 的 long task（>50ms）为 0。

---

## 真机调出来的 6 个坑

这些都在真机上踩过，代码注释里写了完整原因：

### 1. `setPointerCapture` 抛异常会打断整个拖拽

对合成事件调用抛 `NotFoundError`，`onDown` 中断 ——
`dragging=true`、幽灵已插入，但后续 `pointermove` 全在 `if (!ghost) return` 处返回。
表现：「幽灵出现了、卡片高亮了，但拖不动、也没有连线」。
**必须 `try/catch`。**

### 2. `touch-action: none` 不加，拖拽根本不触发

不加的话 Android WebView 把触摸当滚动处理，甚至不派发 `pointermove`。

### 3. `@property` 的 `inherits: false` 让伪元素读不到变量

模板设了 5 种不同的科目色相，渲染出来全是同一个蓝紫色。
光晕画在 `::before` 上，伪元素必须从宿主继承变量 → `inherits: true`。

### 4. SVG 不设 `width`/`height` 会锁死在 300×150

`position: fixed; inset: 0` 的 SVG，内部坐标系仍是替换元素默认尺寸。
画在屏幕坐标上的路径只有一小块能显示 —— 表现是「连线只有一个模糊圆斑」。

### 5. `perspective` 不能小于元素宽度的 5 倍

900px 配 358px 卡片（2.5 倍），7° 倾斜就明显变形，真机上像「卡片在翻」。
调到 2400px / 2600px 才正常。

### 6. 景深模糊超过 ~1.5px 会让内容不可读

第一版 3.2px 套在包含多个 section 的容器上，真机实测「页面下半屏突然花了」。
景深只做暗示，上限 1.4px，且只作用于热力图这一小块。

---

## 折线图的三个细节

**磁吸用 CSS `scroll-snap`，不用 JS** —— JS 设 `scrollLeft` 会和惯性滚动打架（抖）。

**滚动计数器**：每位数字竖排 0-9，`translateY` 滚过去。位数按**最大值**定
（按第一个值定会在数值变大时截断）。前导零淡化到 5% —— 直接补零会显示成
「0900 分钟」，不补零又会让宽度抖动。

**初始化分两步**：设 `scrollLeft` 后等一个宏任务再 `activate`。
否则 `scroll` 事件异步触发，里面的「找最近点」会把选中项改回去
（真机上停在 4 月，而数据是 12 月）。

---

## 测试

```
307 passed
```

新增 36 项，其中 9 项是**可读性红线**回归测试，把真机调出来的参数钉住：

| 测试 | 钉住什么 |
|---|---|
| `test_depth_blur_is_subtle` | 景深模糊上限 1.4px（超过会糊） |
| `test_cylinder_rotation_is_readable` | 旋转 20° / 渐隐 0.34 |
| `test_perspective_is_large_enough` | perspective ≥ 卡宽 5 倍 |
| `test_pointer_capture_is_guarded` | `setPointerCapture` 必须有 try/catch |
| `test_touch_action_on_drag_source` | 拖拽源必须有 `touch-action: none` |
| `test_liquid_bridge_has_svg_size` | SVG 必须显式设 width/height |
| `test_leading_zeros_are_dimmed` | 前导零淡化 5% |
| `test_chart_points_have_snap_align` | 磁吸的 CSS 基础 |
| `test_odo_digits_scoped` | 计数器只挂在 `.odo-digits` |

---

## 真机验证（emulator-5554, API 35）

| 项 | 结果 |
|---|---|
| 13 组动效全部挂载 | ✅ |
| 卡片 3D 倾斜 + 流光 | ✅ |
| 旋转描边 + 呼吸背光 | ✅ |
| 按钮按压回弹 | ✅ |
| 胶囊 → 面板流体形变 | ✅ 358×560、16px 圆角、内容延迟淡入 |
| 底部抽屉三锚点 | ✅ peek/half/full，按速度吸附 |
| 折线图磁吸 + 计数器 | ✅ 12 个月、tooltip、月份标签同步 |
| 列表交错入场 | ✅ `--i` 递增 + 入场后撤 will-change |
| 液态玻璃栏 | ✅ blur 20px / saturate 220% / glint 随滚动 |
| 封面取色光晕 | ✅ 5 科目 5 色（绿/橙/蓝/紫/红） |
| 景深分层 | ✅ 只作用于热力图，blur 0~1.4px |
| 圆柱卷收 | ✅ 旋转 20°、缩放 0.9、渐隐 0.34，仍可读 |
| 液滴拖拽 | ✅ 幽灵 + 虚线框 + 哑铃桥 |
| 滚动性能 | ✅ 无 long task |

---

## 已知取舍

1. **代码块长行仍要横向滑动**（0.1.8 的取舍，未变）
2. **景深只做暗示** —— 不做「虚化背景」。要做到那种效果需要给背景单独一个元素加滤镜，
   而不是给内容容器加（会给文字也糊上）
3. **共享元素转场是「视觉连续」不是真连续** —— 跨页面无法真正连续，
   做的是旧页淡出 + 幽灵放大 → 新页从幽灵位置淡入
