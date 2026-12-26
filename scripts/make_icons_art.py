#!/usr/bin/env python3
"""从 `icon.ico` 生成 Briefcase 要求的全部 App 图标尺寸。

源图演进（为什么会有两个图标脚本）：
- 0.1.0：`scripts/make_icons.py` 纯几何生成（深底 + 白色 P + Python 黄 y），
  不依赖任何素材，构建机上没素材也能跑 —— 保留作回退。
- 0.1.1：改用 `favicon.ico`（只有 48×48 帧），放大 4 倍后发虚，得靠 USM 锐化补救。
- 0.1.2（当前）：改用 `icon.ico`，源图带 **256×256** 帧，比 favicon 清晰 5 倍。
  脚本从 256 往下缩，全部是降采样 —— 不需要锐化补偿，所以这里没有任何 USM
  参数。0.1.1 那版锐化量很难调（USM 会让暗部扩散、破坏居中），这个坑不再有。

设计：深色底（#0F1115，与 app.css 的 --bg 同色）+ 居中白圆徽章 + 人物。
  纯白满铺会刺眼，且白脸与白底同明度、缩略图下五官融进底色；深底把亮度收住，
  白圆成为唯一高光，圆形轮廓在小尺寸下最稳。徽章直径取 84% 画布：再大就顶边，
  被系统 mask 裁切时容易伤到主体。

⚠️ 禁止手改 android/ 下的任何文件 —— 图标重新生成后要重跑 `briefcase create`。

依赖：Pillow（仅本脚本用，不进项目依赖）。
    uv run --with pillow python scripts/make_icons_art.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "icon.ico"
OUT_DIR = ROOT / "assets" / "icons"

BG = (15, 17, 21)  # 与 app.css 的 --bg 同色

#: Briefcase 需要的密度与像素
ANDROID_SIZES = {
    "mdpi": 48,
    "hdpi": 72,
    "xhdpi": 96,
    "xxhdpi": 144,
    "xxxhdpi": 192,
}

#: 徽章（白圆）占画布的比例。84% 是"够醒目又不顶边"的折中。
BADGE_RATIO = 0.84
#: adaptive 前景的安全区比例。Android 规范 66/108，取 0.66。
ADAPTIVE_RATIO = 0.66


def load_source():
    """读 `icon.ico` 里最大的那一帧（256×256）。

    源图自带圆角、四角透明（对角首个不透明点在 18px 处）。徽章里要的是完整
    内容，所以不做任何裁切 —— 原图的构图就是最终构图。
    """
    from PIL import Image

    im = Image.open(SRC)
    sizes = sorted(im.info.get("sizes") or [im.size])
    im.size = sizes[-1]  # ICO 是多帧容器，取最大的那帧
    return im.convert("RGBA")


def _circle_mask(size: int):
    """size×size 的实心圆蒙版，用于把徽章裁成圆形。"""
    from PIL import Image, ImageDraw

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
    return mask


def _badge(src, size: int):
    """源图缩到 size×size 并裁成圆。

    只降采样、不锐化：256 → 192/144/96/72/48 全是缩小，LANCZOS 降采样本身就
    足够锐利，再加锐化只会在黑白交界产生光晕。
    """
    from PIL import Image

    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    img = src.resize((size, size), Image.LANCZOS)
    out.paste(img, (0, 0), _circle_mask(size))
    return out


def render(size: int, *, round_icon: bool = False, adaptive: bool = False):
    """渲染一个尺寸。返回 PIL.Image。"""
    from PIL import Image

    src = load_source()

    if adaptive:
        # adaptive 前景必须透明底 —— 背景由 res/values/colors.xml 的
        # colorSplashScreenBackground 提供（见 make_icons.py 里的同一约定）。
        # 内容收进 66% 安全区，否则会被系统裁边。
        diameter = int(size * ADAPTIVE_RATIO)
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        off = (size - diameter) // 2
        img.paste(_badge(src, diameter), (off, off))
        return img

    if round_icon:
        # 圆形图标：整个画布就是一个白圆 + 人物，不要深色底板。
        return _badge(src, size)

    # 常规图标：深色底板 + 居中白圆徽章
    diameter = int(size * BADGE_RATIO)
    img = Image.new("RGBA", (size, size), BG + (255,))
    off = (size - diameter) // 2
    img.paste(_badge(src, diameter), (off, off))
    return img


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(OUT_DIR))
    args = parser.parse_args()

    try:
        from PIL import Image  # noqa: F401
    except ImportError:
        print("需要 Pillow：uv run --with pillow python scripts/make_icons_art.py")
        return 2

    if not SRC.is_file():
        print(f"❌ 找不到源图 {SRC}")
        return 2

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    written = 0
    for density, size in ANDROID_SIZES.items():
        render(size).save(out / f"icon-{density}.png")
        render(size, round_icon=True).save(out / f"icon-{density}-round.png")
        render(size, adaptive=True).save(out / f"icon-{density}-foreground.png")
        # 背景层是纯深色，与 app.css 的 --bg 一致
        Image.new("RGBA", (size, size), BG + (255,)).save(
            out / f"icon-{density}-background.png"
        )
        written += 4

    # 512 源图（应用商店 / 文档用）与 48px 可读性预览
    render(512).save(out / "icon-512.png")
    render(48).save(out / "icon-48-preview.png")

    print(f"生成 {written} 个图标到 {out}")
    print(f"源图：{SRC}（{sorted(load_source().info.get('sizes') or [])}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
