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
#: 源图。可用命令行参数覆盖：`python scripts/make_icons_fanren.py fanren13.ico`
SRC = ROOT / "fanren.ico"
OUT = ROOT / "assets" / "icons"

DENS = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}

#: 图案占画布比例 —— 留出边距，避免被圆形 mask 切到。
#: ⚠️ 这个值要按源图的内容占比分两种情况（见 load_src 的说明）：
#:   · 内容只占画布一小块（如 fanren.ico 的引号只占 14%×10%）→ 裁到内容后 0.66
#:   · 内容已经满幅（如 fanren13.ico 的三叶草占 100%）→ 裁不出东西，靠 0.66 内缩
CONTENT_RATIO = 0.66
#: adaptive 前景在上一档基础上再收的比例
SAFE_INNER = 0.86
PAPER = (242, 235, 221, 255)      # #F2EBDD


def load_src(path=None):
    """读源图的最大帧（不做裁切 —— 裁切由 `compose()` 负责）。

    为什么裁切放在 compose：compose 需要按**目标尺寸**算比例，
    而不同尺寸（48 / 512 / 1024）的最优边距不同。
    在 load 阶段裁一次再缩放，会丢掉「按尺寸调整」的余地。

    源图有两种，都踩过：
      · `fanren.ico`：内容只占 14%×10%，偏右上角 → 必须裁，否则圆形 mask 裁没
      · `fanren13.ico`：内容占 99%×77%，满幅 → 不能裁（裁了等于原图）
    compose 用「明度 < 200」找内容边界，两种都能正确处理。
    """
    from PIL import Image
    src_path = Path(path) if path else SRC
    im = Image.open(src_path)
    sizes = sorted(im.info.get("sizes") or [im.size])
    im.size = sizes[-1]
    print(f"   {src_path.name}：{im.size[0]}×{im.size[1]}")
    return im.convert("RGBA")


def compose(src, size, ratio=CONTENT_RATIO):
    """纸白底**铺满**画布，图案按内容边界缩到 `ratio` 居中。

    ⚠️ 三个踩过的坑：

    ① **不要把「图案 + 它的纸白底」一起缩**。那会让内容只占画布 66%、
       四周全透明 —— iOS 明确不允许图标带透明通道，adaptive 图标也需要
       全出血背景。所以画布先铺满 PAPER，再只把图案贴上去。

    ② **裁切阈值要用「明度 < 200」**，不能用「非近白」。
       源图（fanren13.ico）是炭笔手绘，有大量中灰笔触和纸张纹理，
       用「非白」判断会把整个纸面都算成内容，裁出来的框就是整张图。

    ③ **纵向要按内容框居中，不能按源图画布居中**。
       源图里图案占纵向 6%~85%（偏上，下方留白多），
       按画布居中会让图案在最终图标上仍然偏上。
       所以这里先裁到内容框，再居中贴入。
    """
    from PIL import Image
    canvas = Image.new("RGBA", (size, size), PAPER)

    px = src.load()
    w, h = src.size
    minx, miny, maxx, maxy = w, h, 0, 0
    found = False
    for y in range(h):
        for x in range(w):
            p = px[x, y]
            r, g, b = p[0], p[1], p[2]
            a = p[3] if len(p) > 3 else 255
            if a > 10 and (r + g + b) / 3 < 200:
                found = True
                if x < minx: minx = x
                if x > maxx: maxx = x
                if y < miny: miny = y
                if y > maxy: maxy = y

    if not found:
        return canvas                   # 没有图案就只给底色

    glyph = src.crop((minx, miny, maxx + 1, maxy + 1))

    # ⚠️ 必须把图案区的「纸白底」替换成 PAPER，否则会出现「图里套图」的接缝。
    # 源图是扫描/拍照的纸面，图案区的白比画布四周略浅（或有纹理），
    # 直接贴到纯色 PAPER 上会露出一块浅色矩形边界 ——
    # 实测被识破「中央还有一块更浅的矩形，像贴了一张纸」。
    #
    # 做法：把接近白的像素（明度 > 235）全部改成 PAPER，
    # 深色笔触保留。这样图案和底色是同一个色，接缝消失。
    gp = glyph.load()
    gw0, gh0 = glyph.size
    for yy in range(gh0):
        for xx in range(gw0):
            p = gp[xx, yy]
            r, g, b = p[0], p[1], p[2]
            a = p[3] if len(p) > 3 else 255
            if a < 10 or (r + g + b) / 3 > 235:
                gp[xx, yy] = PAPER
            else:
                # 半透明边缘保留 alpha，避免锯齿变硬
                gp[xx, yy] = (r, g, b, a)

    gw, gh = glyph.size
    # 按较长边等比缩放，保证不变形
    scale = (size * ratio) / max(gw, gh)
    iw = max(1, int(gw * scale))
    ih = max(1, int(gh * scale))
    canvas.paste(glyph.resize((iw, ih), Image.LANCZOS),
                 ((size - iw) // 2, (size - ih) // 2))
    return canvas


def circle_mask(size):
    from PIL import Image, ImageDraw
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).ellipse([0, 0, size - 1, size - 1], fill=255)
    return m


def main():
    import sys
    from PIL import Image
    OUT.mkdir(parents=True, exist_ok=True)
    # 支持命令行指定源图：`python scripts/make_icons_fanren.py fanren13.ico`
    src = load_src(sys.argv[1] if len(sys.argv) > 1 else None)

    for d, size in DENS.items():
        base = compose(src, size)

        # 常规
        base.save(OUT / f"icon-{d}.png")

        # 圆形：此时图案已在安全区，不会被切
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
