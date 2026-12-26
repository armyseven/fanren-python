#!/usr/bin/env python3
"""从几何参数生成 Briefcase 要求的全部 App 图标尺寸。

为什么不用 rsvg-convert：构建机上不一定装 librsvg，而 Briefcase 只认 PNG。
这里用纯 Python 光栅化：所有形状（圆角矩形 / 多边形）坐标写死，再用 Pillow
缩放。不使用任何字体 —— 否则图标会随构建机的字体而变。

设计：深色底板 + 白色 P + Python 黄 y。
  近黑底（#0F1115，与 App 界面同色）保证小尺寸下边界稳定；
  白色 P 与黄色 y 双色对比，48px 下仍能读出字母；
  黄色取自 Python 品牌色 #FFD43B，唯一可识别的语义锚点。

⚠️ 禁止手改 android/ 下的任何文件 —— 图标重新生成后要重跑 `briefcase create`。

依赖：Pillow（仅本脚本用，不进项目依赖）。
    uv run --with pillow python scripts/make_icons.py
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets" / "icons"

BG = (15, 17, 21)          # 与 app.css 的 --bg 同色
WHITE = (255, 255, 255)
PY_YELLOW = (255, 212, 59)  # Python 品牌黄

#: Briefcase 需要的密度与像素
ANDROID_SIZES = {
    "mdpi": 48,
    "hdpi": 72,
    "xhdpi": 96,
    "xxhdpi": 144,
    "xxxhdpi": 192,
}

SCALE = 4  # 超采样倍数，抗锯齿


def _thick_line(draw, p0, p1, width, fill) -> None:
    """画一条两端平的粗线（旋转矩形），用于字母斜笔画。"""
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    draw.polygon(
        [
            (x0 + nx, y0 + ny),
            (x1 + nx, y1 + ny),
            (x1 - nx, y1 - ny),
            (x0 - nx, y0 - ny),
        ],
        fill=fill,
    )


def _glyph_layers(total: int, span: int, origin: int = 0) -> tuple["object", "object"]:
    """在 (origin,origin,origin+span) 区域画字母，返回 (白罩, 黄罩)。

    `total` 始终是整张画布边长 —— paste 用的 mask 必须和画布同尺寸，
    否则 Pillow 报 "images do not match"。
    坐标系按 512 设计稿归一化：x 96..406，y 128..384。
    """
    from PIL import Image, ImageDraw

    white = Image.new("L", (total, total), 0)
    yellow = Image.new("L", (total, total), 0)
    dw = ImageDraw.Draw(white)
    dy = ImageDraw.Draw(yellow)

    def sx(x: float) -> float:
        return origin + x / 512 * span

    def sy(y: float) -> float:
        return origin + y / 512 * span

    stroke = 46 / 512 * span

    # ---- P：竖干 + 圆头碗 ----
    # 整体偏左，给 y 留出足够负空间：48px 下字母间距必须 >= 3px 才不会粘连。
    dw.rounded_rectangle(
        [sx(80), sy(126), sx(126), sy(390)],
        radius=stroke * 0.15,
        fill=255,
    )
    dw.rounded_rectangle(
        [sx(80), sy(126), sx(262), sy(278)],
        radius=(sy(278) - sy(126)) / 2,
        fill=255,
    )
    # 碗里挖空。内孔保持接近正圆（宽 92 / 高 70 单位），太大会把碗壁掏薄，
    # 48px 下 P 会糊成实心块。
    dw.rounded_rectangle(
        [sx(126), sy(170), sx(218), sy(240)],
        radius=(sy(240) - sy(170)) / 2,
        fill=0,
    )

    # ---- y：两笔斜臂 + 竖干（几何式 y，无弯钩） ----
    # 分叉夹角收大一点，尖端别太细，否则低分辨率下两臂会互相吃掉。
    arm_l = (sx(300), sy(132))
    arm_r = (sx(412), sy(132))
    vertex = (sx(356), sy(244))
    _thick_line(dy, arm_l, vertex, stroke, 255)
    _thick_line(dy, arm_r, vertex, stroke, 255)
    _thick_line(dy, vertex, (sx(356), sy(384)), stroke, 255)

    return white, yellow


def render(size: int, *, round_icon: bool = False, adaptive: bool = False) -> "object":
    """渲染一个尺寸。返回 PIL.Image。"""
    from PIL import Image, ImageDraw

    s = size * SCALE
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))

    if adaptive:
        # adaptive 前景必须透明底：背景由 @color/colorSplashScreenBackground 提供。
        # 内容缩到 66% 安全区，否则会被系统裁边。
        inner = int(s * 0.66)
        offset = (s - inner) // 2
        white, yellow = _glyph_layers(s, inner, offset)
    else:
        draw = ImageDraw.Draw(img)
        if round_icon:
            draw.ellipse([0, 0, s - 1, s - 1], fill=BG + (255,))
        else:
            draw.rounded_rectangle(
                [0, 0, s - 1, s - 1], radius=int(s * 0.22), fill=BG + (255,)
            )
        white, yellow = _glyph_layers(s, s)

    img.paste(WHITE + (255,), (0, 0, s, s), white)
    img.paste(PY_YELLOW + (255,), (0, 0, s, s), yellow)
    return img.resize((size, size), Image.LANCZOS)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(OUT_DIR))
    args = parser.parse_args()

    try:
        from PIL import Image  # noqa: F401
    except ImportError:
        print("需要 Pillow：uv run --with pillow python scripts/make_icons.py")
        return 2

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    written = 0
    for density, size in ANDROID_SIZES.items():
        render(size).save(out / f"icon-{density}.png")
        render(size, round_icon=True).save(out / f"icon-{density}-round.png")
        render(size, adaptive=True).save(out / f"icon-{density}-foreground.png")
        Image.new("RGBA", (size, size), BG + (255,)).save(
            out / f"icon-{density}-background.png"
        )
        written += 4

    # 一份 512 源图，方便以后换尺寸
    render(512).save(out / "icon-512.png")
    render(48).save(out / "icon-48-preview.png")

    print(f"生成 {written} 个图标到 {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
