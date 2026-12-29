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

#: 图案占画布比例 —— 留出边距，让引号不被圆形 mask 切到
#: ⚠️ 0.80 时引号「偏满、偏紧」（上下几乎贴到白块边缘），
#: 收到 0.66 才有足够安全区（Android adaptive 的安全圆是 66%）。
CONTENT_RATIO = 0.66
#: adaptive 前景在上一档基础上再收的比例
SAFE_INNER = 0.86
PAPER = (242, 235, 221, 255)      # #F2EBDD


def load_src():
    """读 fanren.ico 的最大帧，并把内容**裁到实际边界**。

    ⚠️ 为什么必须裁：源图的白块铺满 256×256，但真正的图案（墨色引号）
    只占 (170,54)-(207,81)，也就是画布的 **14% × 10%**，中心在 (188,67)
    而画布中心是 (128,128)。
    直接整块缩放的话，引号在最终图标上只剩 11% 大小、且偏在右上角 ——
    Android 圆形 mask 一裁就没了，小尺寸下完全看不清。
    裁到内容边界后再居中，引号才能撑满安全区。
    """
    from PIL import Image
    im = Image.open(SRC)
    sizes = sorted(im.info.get("sizes") or [im.size])
    im.size = sizes[-1]
    src = im.convert("RGBA")

    px = src.load()
    w, h = src.size
    minx, miny, maxx, maxy = w, h, 0, 0
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            # 跳过透明与近白（白块是底色，不算内容）
            if a > 10 and not (r > 245 and g > 245 and b > 245):
                if x < minx: minx = x
                if x > maxx: maxx = x
                if y < miny: miny = y
                if y > maxy: maxy = y

    if maxx <= minx or maxy <= miny:
        return src                      # 兜底：没找到内容就用原图

    box = src.crop((minx, miny, maxx + 1, maxy + 1))
    print(f"   裁到内容边界 {box.size}（原 {w}×{h} 中的 {minx},{miny}-{maxx},{maxy}）")

    # ⚠️ 紧框后必须补一圈白边：源图里引号距白块边缘只有 1~2px，
    # 直接按内容裁会让引号贴到图案边界，缩小后显得拥挤、右侧几乎贴死。
    # 补 PAD 比例的白边（底色取内容区最外圈的白），让图案四周留白均匀。
    from PIL import Image
    pad = max(2, int(max(box.size) * 0.28))
    padded = Image.new("RGBA", (box.size[0] + pad * 2, box.size[1] + pad * 2),
                       (255, 255, 255, 255))
    padded.paste(box, (pad, pad))
    return padded


def compose(src, size, ratio=CONTENT_RATIO):
    """把内容按 ratio 缩放后**居中**放进画布（四周留透明边）。

    源图裁过之后是「只有图案」的紧框，所以居中后图案就在正中央，
    不会被圆形 mask 切到。
    """
    from PIL import Image
    # 按较长边对齐，保证图案不变形
    w, h = src.size
    scale = (size * ratio) / max(w, h)
    inner_w = max(1, int(w * scale))
    inner_h = max(1, int(h * scale))
    off_x = (size - inner_w) // 2
    off_y = (size - inner_h) // 2
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(src.resize((inner_w, inner_h), Image.LANCZOS), (off_x, off_y))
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
