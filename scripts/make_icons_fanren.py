#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 fanren.ico 生成 Briefcase 要求的全部 App 图标尺寸。

源图：fanren.ico 的 256×256 帧（白底圆角块 + 右上墨色引号，四角透明）。

⚠️ 关键处理：源图的引号在**右上角**，直接缩到画布边缘后，
   Android 圆形 mask 会把它切掉（实测只剩圆周上一粒残点）。
   所以这里先把白块缩到 CONTENT_RATIO（留出透明边），
   让引号随之进入圆形/圆角方形的安全区；adaptive 前景再收一档。

输出到 assets/icons/：
  icon-{density}.png           常规图标（四角透明）
  icon-{density}-round.png     圆形版本（引号在安全区内，不被切）
  icon-{density}-foreground.png adaptive 前景（再收 SAFE_INNER）
  icon-{density}-background.png 背景层（纸白）
  icon-512.png / icon-1024.png 商店与文档用
  icon-48-preview.png          可读性预览
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "fanren.ico"
OUT = ROOT / "assets" / "icons"

DENS = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}

#: 白块占画布比例 —— 留出边距，让右上引号不被圆形 mask 切到
CONTENT_RATIO = 0.80
#: adaptive 前景在上一档基础上再收的比例
SAFE_INNER = 0.86
PAPER = (242, 235, 221, 255)      # #F2EBDD


def load_src():
    from PIL import Image
    im = Image.open(SRC)
    sizes = sorted(im.info.get("sizes") or [im.size])
    im.size = sizes[-1]
    return im.convert("RGBA")


def compose(src, size, ratio=CONTENT_RATIO):
    """源图按 ratio 缩进画布并居中（四周留透明边）。"""
    from PIL import Image
    inner = max(1, int(size * ratio))
    off = (size - inner) // 2
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(src.resize((inner, inner), Image.LANCZOS), (off, off))
    return canvas


def circle_mask(size):
    from PIL import Image, ImageDraw
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).ellipse([0, 0, size - 1, size - 1], fill=255)
    return m


def main():
    from PIL import Image
    OUT.mkdir(parents=True, exist_ok=True)
    src = load_src()

    for d, size in DENS.items():
        base = compose(src, size)

        # 常规
        base.save(OUT / f"icon-{d}.png")

        # 圆形：此时引号已在安全区，不会被切
        r = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        r.paste(base, (0, 0), circle_mask(size))
        r.save(OUT / f"icon-{d}-round.png")

        # adaptive 前景：再收一档
        inner = max(1, int(size * SAFE_INNER))
        fg = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        off = (size - inner) // 2
        fg.paste(base.resize((inner, inner), Image.LANCZOS), (off, off))
        fg.save(OUT / f"icon-{d}-foreground.png")

        # 背景层
        Image.new("RGBA", (size, size), PAPER).save(
            OUT / f"icon-{d}-background.png")

    compose(src, 512).save(OUT / "icon-512.png")
    compose(src, 1024).save(OUT / "icon-1024.png")
    compose(src, 48).save(OUT / "icon-48-preview.png")

    print(f"✅ 生成完成 → {OUT}")
    print(f"   白块占 {CONTENT_RATIO:.0%}（留边防圆形裁切），前景再收 {SAFE_INNER:.0%}")
    for d, size in DENS.items():
        print(f"     {d:8s} {size}px")


if __name__ == "__main__":
    main()
