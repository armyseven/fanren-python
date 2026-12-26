#!/usr/bin/env python3
"""从 assets/icon.svg 生成 Briefcase 要求的全部 App 图标尺寸。

为什么不用 rsvg-convert：构建机上不一定装 librsvg，而 Briefcase 只认 PNG。
这里用纯 Python 光栅化：先按 SVG 里的图形参数直接绘制（几何简单，全是圆角
矩形 + 圆 + 一条横条），再用 Pillow 缩放。

⚠️ 禁止手改 android/ 下的任何文件 —— 图标重新生成后要重跑 `briefcase create`。

依赖：Pillow（仅本脚本用，不进项目依赖）。
    uv run --with pillow python scripts/make_icons.py
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "icon.svg"
OUT_DIR = ROOT / "assets" / "icons"

BG = (15, 17, 21)
CARD = (27, 31, 39)
BORDER = (38, 43, 53)
ACCENT = (108, 140, 255)
ACCENT_SOFT = (30, 37, 64)
DOTS = [(248, 81, 73), (210, 153, 34), (63, 185, 80)]

#: Briefcase 需要的尺寸（Android：mdpi…xxxhdpi × square/round/adaptive 前景）
ANDROID_SIZES = {
    "mdpi": 48,
    "hdpi": 72,
    "xhdpi": 96,
    "xxhdpi": 144,
    "xxxhdpi": 192,
}

SCALE = 4  # 超采样倍数，抗锯齿


def render(size: int, *, round_icon: bool = False, adaptive: bool = False) -> "object":
    """渲染一个尺寸。返回 PIL.Image。"""
    from PIL import Image, ImageDraw

    s = size * SCALE
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if adaptive:
        # adaptive 前景图必须**透明底**：背景由 mipmap-anydpi-v26/ic_launcher.xml 的
        # <background android:drawable="@color/colorSplashScreenBackground"> 提供。
        # 这里若铺了深色底，图标会被系统裁成"白底 + 深色小窗"，很难看。
        inner = int(s * 0.66)
        offset = (s - inner) // 2
        _draw_mark(draw, offset, offset, inner)
        return img.resize((size, size), Image.LANCZOS)

    if round_icon:
        draw.ellipse([0, 0, s - 1, s - 1], fill=BG + (255,))
    else:
        draw.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.22),
                               fill=BG + (255,))

    _draw_mark(draw, 0, 0, s)
    return img.resize((size, size), Image.LANCZOS)


def _draw_mark(draw, ox: int, oy: int, span: int) -> None:
    """画窗口 + 代码符号。坐标按 span 归一化。"""
    def p(x: float, y: float) -> tuple[int, int]:
        return int(ox + x * span), int(oy + y * span)

    # 窗口卡片
    draw.rounded_rectangle(
        [*p(0.125, 0.1875), *p(0.875, 0.75)],
        radius=int(span * 0.078),
        fill=CARD + (255,),
        outline=BORDER + (255,),
        width=max(1, int(span * 0.016)),
    )
    # 三个圆点
    for i, color in enumerate(DOTS):
        cx = 0.219 + i * 0.086
        r = span * 0.027
        x, y = p(cx, 0.281)
        draw.ellipse([x - r, y - r, x + r, y + r], fill=color + (255,))
    # 底部进度条槽
    draw.rounded_rectangle(
        [*p(0.125, 0.672), *p(0.875, 0.75)],
        radius=int(span * 0.039),
        fill=ACCENT_SOFT + (255,),
    )
    # 进度条填充
    draw.rounded_rectangle(
        [*p(0.1875, 0.688), *p(0.547, 0.734)],
        radius=int(span * 0.023),
        fill=ACCENT + (255,),
    )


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
        # square
        img = render(size)
        path = out / f"icon-{density}.png"
        img.save(path)
        written += 1
        # round
        img = render(size, round_icon=True)
        path = out / f"icon-{density}-round.png"
        img.save(path)
        written += 1
        # adaptive 前景（内容缩到 66% 安全区）
        img = render(size, adaptive=True)
        path = out / f"icon-{density}-foreground.png"
        img.save(path)
        written += 1
        # adaptive 背景（纯色）
        from PIL import Image as _Image

        bg = _Image.new("RGBA", (size, size), BG + (255,))
        bg.save(out / f"icon-{density}-background.png")
        written += 1

    # 一份 512 源图，方便以后换尺寸
    render(512).save(out / "icon-512.png")

    print(f"生成 {written} 个图标到 {out}")
    print("下一步：把 assets/icons/ 下的 PNG 复制到 Briefcase 生成的")
    print("        android/.../app/src/main/res/mipmap-*/ 对应目录，然后重跑 briefcase create")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
