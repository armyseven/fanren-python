"""UI 打磨的回归测试。

这些约束来自真实渲染发现的问题：
1. 原生 <button> 自带浅灰白底，深色主题下 .chip 变成刺眼白块；
2. 浅色主题下 mix-blend-mode: screen 把科目光晕洗白，失去色彩层次；
3. .cover--css::before 重复声明 z-index，注释与实际生效值矛盾；
4. 首页科目卡纵向四行太占屏；「我的」页 3 个统计项 2+1 换行；
5. 固定悬浮的设置胶囊挡住「导出 HTML」按钮；
6. 动效层的双层渐变描边把玻璃卡盖成不透明实色块（背景光透不过来）；
7. conic-gradient 的 border-box 层画满整张卡，透过半透明填充显成竖线扇形。
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "pylearn/static/app.css").read_text(encoding="utf-8")
ME = (ROOT / "pylearn/templates/me.html").read_text(encoding="utf-8")
INDEX = (ROOT / "pylearn/templates/index.html").read_text(encoding="utf-8")
BASE = (ROOT / "pylearn/templates/base.html").read_text(encoding="utf-8")
APP_JS = (ROOT / "pylearn/static/app.js").read_text(encoding="utf-8")
MOTION_JS = (ROOT / "pylearn/static/motion.js").read_text(encoding="utf-8")
WEBPROXY = (ROOT / "pylearn/engine/webproxy.py").read_text(encoding="utf-8")
DRILL = (ROOT / "pylearn/templates/drill.html").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    """取某个规则块（从选择器行到第一个结束花括号）。

    只用于断言单条规则内部的声明，避免跨规则误匹配。允许缩进（媒体查询内）。
    """
    m = re.search(rf"^\s*{re.escape(selector)} \{{", CSS, re.M)
    assert m, f"找不到规则 {selector}"
    end = CSS.find("\n}", m.end())
    assert end != -1, f"规则 {selector} 没有结束"
    return CSS[m.start():end]


def _decls(selector: str) -> str:
    """只取声明，剥掉注释 —— 注释里会提到被禁止的历史写法，不能拿来断言。"""
    return re.sub(r"/\*.*?\*/", "", _rule(selector), flags=re.S)


def test_button_resets_native_face():
    """全局清零原生按钮底色，深色主题才不会出现白底控件。"""
    rule = _rule("button")
    assert "background: none" in rule
    assert "color: inherit" in rule
    assert "font-family: inherit" in rule


def test_chip_has_themed_surface():
    """.chip 必须是显式声明的低染色玻璃胶囊，不能依赖浏览器默认外观。"""
    rule = _rule(".chip")
    assert "background: var(--glass-bg)" in rule
    assert "box-shadow:" in rule and "inset" in rule   # 上缘 specular rim
    assert "border-radius: 999px" in rule
    assert "min-height: 36px" in rule
    active = _rule(".chip.is-active")
    assert "color-mix(in srgb, var(--accent)" in active


def test_light_cover_glow_not_screen():
    """浅色底上 screen 会把任何彩色洗成白色，必须切回 normal。"""
    m = re.search(r'^\s*html\[data-theme="light"\] \.cover--css::before \{', CSS, re.M)
    assert m, "缺少浅色主题光晕覆盖"
    end = CSS.find("\n}", m.end())
    rule = CSS[m.start():end]
    assert "mix-blend-mode: normal" in rule
    assert "opacity" in rule


def test_cover_css_has_single_z_index():
    """同名规则里重复声明 z-index 会让注释和实际生效值互相矛盾。"""
    rule = _rule(".cover--css::before")
    assert len(re.findall(r"^\s*z-index:", rule, re.M)) == 1, "z-index 重复声明"
    assert "z-index: -1;" in rule


def test_subject_card_uses_subject_accent():
    """五门科目靠 --glow-a 区分：图标底座和题量徽章都要用到它。"""
    assert "grid-template-areas:" in _rule(".subject-card")
    assert "var(--glow-a" in _rule(".subject-icon")
    assert "var(--glow-a" in _rule(".subject-count")
    assert "--glow-a" in INDEX


def test_me_stats_and_fab_clearance():
    """「我的」页三项统计单行展示，且底部留白避开固定设置胶囊。"""
    assert "stat-row--three" in ME
    assert "grid-template-columns: repeat(3, minmax(0, 1fr))" in _rule(".stat-row--three")
    # 底部留白必须让开固定设置胶囊。0.1.14 把 `body:has(.morph-trigger)` 那条
    # 重复规则合并进 .content 单条规则（两条同权重规则叠写，改一条不生效），
    # 并把 +96px 收到 +56px（96 会让长页面底部空出约 200px，内容「悬空」）。
    # 0.2.5 又调到 +104px：+56px 时悬浮「设置」胶囊会压住「字号」行的
    # 最后一个选项（「特大」被遮一半、点不到）。
    assert "calc(var(--tabbar-h) + 104px)" in CSS


def test_liquid_glass_neon_palette():
    """配色锁定：暮紫底 + 暖橙霓虹，玻璃是 clear / thin / low-tint。"""
    root = _decls(":root")
    light = _decls('html[data-theme="light"]')
    assert "--bg: #0C0812" in root
    assert "--accent: #FF9E57" in root
    assert "--accent-2: #B477FF" in root
    assert "--accent-fg: #2B1408" in root
    assert "--accent: #C25A1B" in light
    assert "--accent-fg: #FFFFFF" in light
    # 主按钮 / 胶囊 / 提示条的文字色都走 --accent-fg，保证对比度
    for selector in (".btn-primary", ".morph-trigger", ".year-tab.is-active"):
        assert "color: var(--accent-fg)" in _rule(selector)
    # 背景必须是**中性**的：用户明确反馈「花花绿绿的底色能不能取消掉」。
    # 这里锁定的是「不带色相」这条约束 —— 允许用白/灰的径向光给玻璃
    # 提供可折射的底（低染色玻璃没有底就隐形），但不允许再引入
    # --ambient-* 那种深紫/暖橙/品红的彩色光斑。
    ambient = _decls("body::before")
    assert "#7B3BFF" in root and "#FF8A3D" in root      # 变量仍保留供主题派生
    # 只禁颜色变量（--ambient-1..4 / --ambient-beam）。
    # --ambient-op 是整体不透明度，属于亮度而非色相，允许保留。
    for var in ("--ambient-1", "--ambient-2", "--ambient-3",
                "--ambient-4", "--ambient-beam"):
        assert var not in ambient, f"背景仍在用彩色变量 {var}"
    assert "radial-gradient(" in ambient
    assert "blur(" in ambient
    # 背景只能出现中性色（#fff / #000），不能出现色相。
    # 兼容三位缩写（#fff）与六位（#ffffff）两种写法。
    for m in re.findall(r"#[0-9A-Fa-f]{3,8}", ambient):
        h = m[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if len(h) < 6:
            continue
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        assert abs(r - g) < 12 and abs(g - b) < 12, f"背景出现彩色 {m}"
    # 低染色 + 上缘亮高光 + 仅边缘色散，禁止奶白磨砂 / 厚倒角 / 彩虹描边
    assert "--glass-bg: color-mix(in srgb, #fff 9%, transparent)" in root
    assert "--glass-blur: 9px" in root
    assert "--glass-fringe-a" in root and "--glass-fringe-b" in root
    # iOS 26 的 specular rim 比传统毛玻璃更亮（72%）：玻璃要把周围的光收到边缘，
    # 46% 在深紫底上几乎看不见，玻璃会显得「没有厚度」。
    assert "0 1px 0 color-mix(in srgb, #fff 72%, transparent) inset" in root
    # 镜面渐变（玻璃正面那道从上缘亮到中段透明的过渡）必须存在，
    # 否则玻璃退化成「描边色块」。
    assert "--glass-sheen" in root
    assert "brightness(1.08)" not in re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    # 科目光晕保持低饱和矿物色，作为边缘色散色而不是实色填充
    assert "56% 54%" in INDEX
    assert "46% 50%" in INDEX


def test_liquid_glass_cards_are_not_opaque():
    """卡片必须保持半透明玻璃，历史上被双层描边盖成实色块 / 扇形竖线。"""
    card = _decls(".card, .subject-card")
    assert "linear-gradient(var(--card), var(--card))" not in card
    assert "conic-gradient(" not in card            # 会画满整张卡形成扇形硬边
    assert "var(--glass-fill-a)" in card
    assert "background-clip: padding-box" in card
    assert "border-top-color:" in card             # 上缘细亮 specular rim
    assert "--border-angle" in card                # hover 时渐变反光流动
    # .btn 的玻璃声明在第二段同名规则里（基础规则之后），这里查全文
    assert "background: var(--glass-bg);" in CSS
    assert "blur(var(--glass-blur))" in CSS
    assert "var(--glass-bg)" in _decls(".subject-count")
    assert "var(--glass-bg)" in _decls(".chip")
    # 主按钮 hover 不能被玻璃灰底覆盖
    assert ".btn:not(.btn-primary):not(.btn-danger):hover" in CSS


def test_five_themes_one_click_switch():
    """五套液态玻璃主题一键替换：CSS 变量、切换控件、持久化、教程页同步都要齐。"""
    for key in ("dark", "light", "celadon", "indigo", "graphite"):
        assert f'data-theme-value="{key}"' in ME
        assert f"'{key}'" in APP_JS
        assert f"theme-dot--{key}" in CSS
    for key in ("light", "celadon", "indigo", "graphite"):
        block = _rule(f'html[data-theme="{key}"]')
        for var in ("--bg:", "--panel:", "--card:", "--accent:", "--accent-fg:", "--accent-2:"):
            assert var in block, f"{key} 缺少 {var}"
    # 一键轮换 + 提示 + 后端持久化
    assert "THEMES[(idx + 1) % THEMES.length]" in APP_JS
    assert "已切换：" in APP_JS
    assert "JSON.stringify({ theme })" in APP_JS
    assert BASE.count('id="save-toast"') == 1
    # 在线教程页跟随主题（纯 CSS，绝不注入 script）
    from pylearn.engine import webproxy

    assert WEBPROXY.count("{THEME_CSS}") == 2
    wrapped = webproxy._wrap("<p>x</p>", "T", "S", "www.runoob.com", "/x")
    assert "<script" not in wrapped
    assert 'html[data-theme="celadon"]' in wrapped
    assert 'html[data-theme="graphite"]' in wrapped
    assert "pylearn.theme=" in APP_JS
    from pylearn.routes import web_routes

    assert "graphite" in web_routes.THEME_KEYS
    assert web_routes._theme_attr(_CookieHandler("celadon")) == ' data-theme="celadon"'
    assert web_routes._theme_attr(_CookieHandler("graphite")) == ' data-theme="graphite"'
    assert web_routes._theme_attr(_CookieHandler("bogus")) == ""


class _CookieHandler:
    def __init__(self, theme: str):
        self.headers = {"Cookie": f"pylearn.theme={theme}"}


def test_theme_dot_is_a_dot_not_an_inline_bar():
    """空 <i> 若不是 flex item，width/height 失效，box-shadow 会退化成贴字的竖线。"""
    opt = _rule(".theme-opt")
    assert "display: inline-flex" in opt
    assert "align-items: center" in opt
    assert "gap: 8px" in opt
    assert "padding: 0 var(--sp-3)" in opt
    assert "display: inline-block" in _rule(".theme-dot")
    # 窄屏五项放不下一行，按 2 列等宽排，最后一项跨两列避免 2+2+1 孤行
    narrow = re.search(
        r"@media \(max-width: 639px\) \{\s*\.theme-seg \{[^}]*\}\s*\.theme-opt:last-child \{[^}]*\}\s*\}",
        CSS)
    assert narrow and "grid-template-columns: repeat(2, minmax(0, 1fr))" in narrow.group(0)
    assert "grid-column: 1 / -1" in narrow.group(0)
    assert "white-space: nowrap" in _rule(".setting-row > span:first-child")


def test_drill_renders_phonetic_hints():
    """英语题要能读：题干下读音行 + 选项右侧音标，且不改选项文本以免影响判分。"""
    assert 'class="exercise-phonetic"' in DRILL
    assert 'class="choice-phonetic"' in DRILL
    assert "ex.optionPhonetics and ex.optionPhonetics[loop.index0]" in DRILL
    assert "margin-left: auto" in _rule(".choice-phonetic")
    assert "var(--font-mono)" in _rule(".exercise-phonetic")


def test_all_13_motion_effects_still_mounted():
    """主题扩展不能影响 0.1.9 的 13 组交互动效挂载。"""
    for init in (
        "initTilt", "initMorph", "initSheet", "initChart", "initCascade",
        "initSharedElement", "initLiquidBar", "initCoverGlow", "initDepth",
        "initCylinder",
    ):
        assert f"function {init}()" in MOTION_JS
        assert f"    {init}();" in MOTION_JS


# ------------------------------------------------ 装饰性拖拽已移除（0.2.3）

def test_decorative_liquid_drag_removed():
    """无落点的卡片拖拽必须保持移除状态。

    它没有 `data-drop` / `.drop-origin` 落点 —— 拖出 220px 只触发回弹动画，
    没有任何功能，却带来三个真实代价：
      1. 卡片同时是 `<a href>`，pointerdown + touch-action:none 让 WebView
         把「想滚动列表」误判成拖拽，用户滑不到底部；
      2. 残影 / 冻结 bug 反复（0.2.1 引入、0.2.2 修）；
      3. 首屏白背 250 行动效代码 + 一层 pointer 监听。
    """
    js = Path("pylearn/static/motion.js").read_text()
    assert "function initLiquidDrag" not in js, \
        "initLiquidDrag 回来了 —— 无落点、且会抢滚动手势"
    assert "initLiquidDrag()" not in js, "boot 里不应再挂载它"

    tmpl = Path("pylearn/templates/index.html").read_text()
    assert "data-drag" not in tmpl, "课程卡不该再带 data-drag"


def test_no_leftover_drag_dom_hooks():
    """CSS 里只服务拖拽的选择器应一并清掉。

    注意 `.drop-origin` 允许出现 —— 它现在只是一段说明性注释里的词，
    不是规则。这里只查**可作为选择器生效**的形式。
    """
    css = Path("pylearn/static/app.css").read_text()
    # 去掉注释再查，避免注释里的说明文字误报
    import re as _re
    code = _re.sub(r"/\*.*?\*/", "", css, flags=_re.S)
    for sel in ("[data-drag]", ".drag-ghost", ".liquid-bridge", ".drop-origin"):
        assert sel not in code, f"CSS 仍有拖拽残留选择器: {sel}"
