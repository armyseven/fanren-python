"""UI 打磨的回归测试。

这些约束来自真实渲染发现的问题：
1. 原生 <button> 自带浅灰白底，深色主题下 .chip 变成刺眼白块；
2. 浅色主题下 mix-blend-mode: screen 把科目光晕洗白，失去色彩层次；
3. .cover--css::before 重复声明 z-index，注释与实际生效值矛盾；
4. 首页科目卡纵向四行太占屏；「我的」页 3 个统计项 2+1 换行；
5. 固定悬浮的设置胶囊挡住「导出 HTML」按钮。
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


def test_button_resets_native_face():
    """全局清零原生按钮底色，深色主题才不会出现白底控件。"""
    rule = _rule("button")
    assert "background: none" in rule
    assert "color: inherit" in rule
    assert "font-family: inherit" in rule


def test_chip_has_themed_surface():
    """.chip 必须显式用 --card 做底色，不能依赖浏览器默认外观。"""
    rule = _rule(".chip")
    assert "background: var(--card)" in rule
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
    assert "body:has(.morph-trigger) .content" in CSS
    assert "padding-bottom: calc(var(--tabbar-h) + 96px)" in CSS


def test_warm_ink_and_gold_palette():
    """配色锁定：墨玉底 + 琥珀金，禁止回退到高饱和蓝紫霓虹。"""
    root = _rule(":root")
    light = _rule('html[data-theme="light"]')
    assert "--bg: #111113" in root
    assert "--accent: #D8A862" in root
    assert "--accent-fg: #1B1610" in root
    assert "--accent: #A96E1F" in light
    assert "--accent-fg: #FFFFFF" in light
    # 主按钮 / 胶囊 / 提示条的文字色都走 --accent-fg，保证对比度
    for selector in (".btn-primary", ".morph-trigger", ".year-tab.is-active"):
        assert "color: var(--accent-fg)" in _rule(selector)
    for neon in ("#7C4DFF", "#2563EB", "#22D3EE", "#6C8CFF"):
        assert neon not in _rule("body::before")
    # 科目光晕保持低饱和矿物色（原 82%/78% 过艳）
    assert "56% 54%" in INDEX
    assert "46% 50%" in INDEX


def test_four_themes_one_click_switch():
    """四套主题一键替换：CSS 变量、切换控件、持久化、教程页同步都要齐。"""
    for key in ("dark", "light", "celadon", "indigo"):
        assert f'data-theme-value="{key}"' in ME
        assert f"'{key}'" in APP_JS
    for key in ("light", "celadon", "indigo"):
        block = _rule(f'html[data-theme="{key}"]')
        for var in ("--bg:", "--panel:", "--card:", "--accent:", "--accent-fg:"):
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
    assert "pylearn.theme=" in APP_JS
    from pylearn.routes import web_routes

    assert web_routes._theme_attr(_CookieHandler("celadon")) == ' data-theme="celadon"'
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
    # 窄屏四项放不下一行，按 2×2 等宽排，避免 3+1 孤行
    narrow = re.search(r"@media \(max-width: 639px\) \{\s*\.theme-seg \{[^}]*\}\s*\}", CSS)
    assert narrow and "grid-template-columns: repeat(2, minmax(0, 1fr))" in narrow.group(0)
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
        "initCylinder", "initLiquidDrag",
    ):
        assert f"function {init}()" in MOTION_JS
        assert f"    {init}();" in MOTION_JS
