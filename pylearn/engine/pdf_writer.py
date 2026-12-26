"""极简 PDF 生成器 —— 只用标准库，不依赖 reportlab/weasyprint。

为什么手写：
- 手机上装不了这些库（weasyprint 要 cairo/pango，reportlab 体积大且 ARM 轮子
  不一定有）；
- 笔记导出的 PDF 只需要「标题 + 正文 + 代码块」三种层级，不需要排版引擎；
- 手写能精确控制体积（一份笔记几十 KB，而不是塞进一个 10MB 的库）。

## 中文支持

PDF 的 14 个内置字体（Helvetica 等）**没有中文字形**，必须嵌入字体。做法：

1. `ttf_subset.find_cjk_font()` 从系统字体里找一个覆盖所需汉字的 TTF，子集化到
   只含本文用到的字（13MB 的 STHeiti → 16KB）。
2. 嵌入 PDF 需要三层对象（少一层都显示不出来）：
   - `/Type /Font /Subtype /Type0`：复合字体，带 `/Encoding /Identity-H`
   - `/Type /Font /Subtype /CIDFontType2`：真正描述字形，含 `/CIDToGIDMap /Identity`
     和 `/W`（宽度数组）
   - `/Type /FontDescriptor` + `/Subtype /TrueType` 的 FontFile2 流：实际的 TTF 字节
3. 文本用 **2 字节 CID** 写（`Identity-H` 下 CID = GID），**不是** UTF-16BE。
   UTF-16BE 只在简单字体里有效；Type0 + Identity-H 下每个 2 字节直接当字形索引。

没有可用字体时（比如纯英文内容，或系统字体全是 CFF 轮廓），退回 Helvetica，
`_pdf_string` 走 UTF-16BE 路径 —— 英文仍然正常。
"""

from __future__ import annotations

import zlib

PAGE_W, PAGE_H = 595.28, 841.89  # A4 点
MARGIN = 56
LINE_H = 14.5
FONT_SIZE = 10.5

#: 嵌入字体的资源名
EMBED_NAME = "F4"


def _pdf_string(text: str) -> bytes:
    """简单字体（Helvetica）用的字符串。ASCII 走字面量，其他走 UTF-16BE。"""
    if all(ord(c) < 128 for c in text):
        esc = text.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
        return b"(" + esc.encode("latin-1") + b")"
    return b"<FEFF" + text.encode("utf-16-be").hex().upper().encode() + b">"


def _cid_hex(text: str, font) -> bytes:
    """Type0 + Identity-H 用的字符串：每字符 2 字节 CID（= 子集内字形索引）。"""
    parts = []
    for ch in text:
        gid = font.cmap.get(ord(ch), 0)
        parts.append(f"{gid:04X}")
    return b"<" + "".join(parts).encode() + b">"


def _text_width(text: str, size: float, font=None) -> float:
    """估算文本宽度（点）。有嵌入字体时用真实字宽，否则按经验值。"""
    if font is not None:
        return sum(font.width_of(c) for c in text) / 1000 * size
    # Helvetica 近似：ASCII 0.5em，中文 1em
    return sum(1.0 if ord(c) > 127 else 0.5 for c in text) * size


def simple_pdf(title: str, lines: list[tuple[str, str]], font=None) -> bytes:
    """生成单栏 PDF。

    `lines` 是 [(style, text), ...]，style ∈ h1/h2/body/code/note/blank。
    `font` 传 `ttf_subset.SubsetFont` 时走嵌入路径（支持中文）；
    为 None 时用 Helvetica（只有 ASCII 能正常显示）。

    布局：顺序排版，超出页高就换新页。不做分栏、不做图文混排。
    """
    # ---- 按页切分 ----
    pages: list[list[tuple[str, str, float]]] = []  # (style, text, y)
    cur: list[tuple[str, str, float]] = []
    y = PAGE_H - MARGIN
    for style, text in lines:
        h = _height_of(style, text, font)
        if y - h < MARGIN and cur:  # cur 为空时也要放，否则超长的单行会死循环
            pages.append(cur)
            cur, y = [], PAGE_H - MARGIN
        cur.append((style, text, y))
        y -= h
    if cur:
        pages.append(cur)

    # ---- 构建对象 ----
    objs: list[bytes] = []

    def add(obj: bytes) -> int:
        objs.append(obj)
        return len(objs)  # 1-based

    font_regular = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    font_bold = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")
    font_mono = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>")

    # 嵌入字体对象（如果提供了字体）
    embed_id = 0
    if font is not None and font.data:
        embed_id = _add_embedded_font(add, font)

    # 每页两个对象：Page 和它的 Contents。先占位，稍后回填。
    page_ids: list[int] = []
    content_ids: list[int] = []
    for _ in pages:
        page_ids.append(add(b""))
        content_ids.append(add(b""))

    pages_id = add(b"")  # Pages 占位

    # ---- 逐页填充 ----
    for idx, plines in enumerate(pages):
        content = _render_page(plines, font_regular, font_bold, font_mono, embed_id, font)
        stream = zlib.compress(content)
        cid = content_ids[idx]
        objs[cid - 1] = (b"<< /Length " + str(len(stream)).encode()
                         + b" /Filter /FlateDecode >>\nstream\n" + stream + b"\nendstream")

        res = (b"/Font << /F1 " + str(font_regular).encode()
               + b" 0 R /F2 " + str(font_bold).encode()
               + b" 0 R /F3 " + str(font_mono).encode() + b" 0 R")
        if embed_id:
            res += b" /" + EMBED_NAME.encode() + b" " + str(embed_id).encode() + b" 0 R"
        res += b" >>"

        pid = page_ids[idx]
        objs[pid - 1] = (
            b"<< /Type /Page /Parent " + str(pages_id).encode()
            + b" 0 R /MediaBox [0 0 " + str(PAGE_W).encode() + b" " + str(PAGE_H).encode()
            + b"] /Resources << " + res
            + b" >> /Contents " + str(cid).encode() + b" 0 R >>"
        )

    kids = " ".join(f"{i} 0 R" for i in page_ids)
    objs[pages_id - 1] = (
        b"<< /Type /Pages /Count " + str(len(pages)).encode()
        + b" /Kids [" + kids.encode() + b"] >>"
    )

    catalog_id = add(b"<< /Type /Catalog /Pages " + str(pages_id).encode() + b" 0 R >>")

    # ---- 序列化 ----
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0] * (len(objs) + 1)
    for i, obj in enumerate(objs, start=1):
        offsets[i] = len(out)
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"

    xref_pos = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for i in range(1, len(objs) + 1):
        out += f"{offsets[i]:010d} 00000 n \n".encode()

    out += (f"trailer\n<< /Size {len(objs) + 1} /Root {catalog_id} 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n").encode()
    return bytes(out)


def _add_embedded_font(add, font) -> int:
    """把子集字体做成 PDF 需要的三个对象，返回 Type0 字体的对象号。

    顺序：FontFile2 流 → FontDescriptor → CIDFont → Type0。
    Type0 在最后，因为它要引用 CIDFont；CIDFont 要引用 FontDescriptor。
    """
    # 1) FontFile2：原始 TTF 字节（Flate 压缩）
    compressed = zlib.compress(font.data)
    ff_id = add(b"<< /Length " + str(len(compressed)).encode()
                + b" /Length1 " + str(len(font.data)).encode()
                + b" /Filter /FlateDecode >>\nstream\n" + compressed + b"\nendstream")

    # 2) FontDescriptor：度量信息。字体名不能带空格/括号（PDF 名字对象）
    ps_name = b"PyLearnSubset+" + _safe_name(font.name)
    bbox = b"[-200 -300 1200 1000]"  # 保守包围盒，够覆盖 CJK
    flags = 1 << 3  # Symbolic（非拉丁文字必须置这一位）
    fd_id = add(
        b"<< /Type /FontDescriptor /FontName /" + ps_name
        + b" /Flags " + str(flags).encode()
        + b" /FontBBox " + bbox
        + b" /ItalicAngle 0 /Ascent " + str(font.ascent).encode()
        + b" /Descent " + str(font.descent).encode()
        + b" /CapHeight " + str(font.ascent).encode()
        + b" /StemV 80 /FontFile2 " + str(ff_id).encode() + b" 0 R >>"
    )

    # 3) CIDFont：宽度数组 + CIDToGIDMap=Identity
    widths = _widths_array(font)
    cid_id = add(
        b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /" + ps_name
        + b" /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >>"
        + b" /FontDescriptor " + str(fd_id).encode() + b" 0 R"
        + b" /CIDToGIDMap /Identity"
        + b" /DW 1000"
        + b" /W [" + widths + b"] >>"
    )

    # 4) Type0：Identity-H 编码，2 字节 CID
    t0_id = add(
        b"<< /Type /Font /Subtype /Type0 /BaseFont /" + ps_name
        + b" /Encoding /Identity-H"
        + b" /DescendantFonts [" + str(cid_id).encode() + b" 0 R] >>"
    )
    return t0_id


def _safe_name(raw: str) -> bytes:
    """把字体文件名转成合法的 PDF name（只留字母数字）。"""
    clean = "".join(c for c in raw if c.isalnum() and ord(c) < 128)[:24]
    return (clean or "Font").encode()


def _widths_array(font) -> bytes:
    """PDF `/W` 数组。

    格式是 `[ cid [w1 w2 ...] cid [w...] ]`。为了简单起见每个字形单独一段 ——
    子集只有几百个字形，体积差异可以忽略，而连续段合并会引入边界 bug。
    """
    parts = []
    for cid in sorted(font.cmap.values()):
        if 0 <= cid < len(font.widths):
            parts.append(f"{cid} [{font.widths[cid]}]".encode())
    return b" ".join(parts)


def _height_of(style: str, text: str, font=None) -> float:
    if style == "blank":
        return LINE_H * 0.6
    if style == "h1":
        return LINE_H * 1.9
    if style == "h2":
        return LINE_H * 1.5
    if style == "code":
        return LINE_H * 1.1
    if style == "note":
        return LINE_H * 1.2
    return LINE_H * max(1, _wrap_count(text, font))


def _wrap_count(text: str, font=None, width: float = PAGE_W - MARGIN * 2) -> int:
    """按实际字宽算折行数。有字体时用真实宽度，否则按经验值。"""
    if font is not None:
        n, cur = 1, 0.0
        for ch in text:
            cur += font.width_of(ch) / 1000 * FONT_SIZE
            if cur > width:
                n += 1
                cur = font.width_of(ch) / 1000 * FONT_SIZE
        return n
    per_line = max(10, int(width / (FONT_SIZE * 0.55)))
    n, cur = 1, 0
    for ch in text:
        cur += 2 if ord(ch) > 127 else 1
        if cur >= per_line * 2:
            n += 1
            cur = 0
    return n


def _wrap(text: str, font=None, width: float = PAGE_W - MARGIN * 2) -> list[str]:
    """按实际字宽折行。中文逐字断，英文按词断（避免把单词劈开）。"""
    if font is not None:
        out: list[str] = []
        cur, cur_w = "", 0.0
        for ch in text:
            w = font.width_of(ch) / 1000 * FONT_SIZE
            if cur_w + w > width and cur:
                # 英文：如果当前在单词中间，回退到上一个空格
                if ch.isascii() and ch.isalnum() and " " in cur:
                    idx = cur.rfind(" ")
                    out.append(cur[:idx])
                    rest = cur[idx + 1:]
                    cur, cur_w = rest + ch, (
                        sum(font.width_of(c) for c in rest + ch) / 1000 * FONT_SIZE)
                else:
                    out.append(cur)
                    cur, cur_w = ch, w
            else:
                cur += ch
                cur_w += w
        if cur:
            out.append(cur)
        return out or [""]

    per_line = max(10, int(width / (FONT_SIZE * 0.55)))
    out, cur, n = [], "", 0
    for ch in text:
        w = 2 if ord(ch) > 127 else 1
        if n + w > per_line * 2:
            out.append(cur)
            cur, n = ch, w
        else:
            cur += ch
            n += w
    if cur:
        out.append(cur)
    return out or [""]


def _render_page(lines: list[tuple[str, str, float]], f1: int, f2: int,
                 f3: int, embed_id: int = 0, font=None) -> bytes:
    # 先铺白底、再设黑色文字。不显式设置时多数阅读器默认黑底/未定义颜色，
    # 在暗色模式下会渲染成全黑一片（测试时真实踩到）。
    parts: list[bytes] = [
        b"1 1 1 rg 0 0 " + str(PAGE_W).encode() + b" " + str(PAGE_H).encode() + b" re f\n",
        b"0 0 0 rg\n0 0 0 RG\n",
    ]
    for style, text, y in lines:
        if style == "blank":
            continue
        if style == "h1":
            size = 17
        elif style == "h2":
            size = 13.5
        elif style == "code":
            size = 9
        elif style == "note":
            size = 9.5
        else:
            size = FONT_SIZE

        yy = y
        for chunk in _wrap(text, font) if style in {"body", "note"} else [text]:
            if not chunk:
                continue
            # 有嵌入字体就用它（能显示中文），否则退回 Helvetica
            if embed_id and font is not None:
                fname = EMBED_NAME.encode()
                shown = _cid_hex(chunk, font)
            else:
                fname = f"F{f2 if style in {'h1', 'h2'} else (f3 if style == 'code' else f1)}".encode()
                shown = _pdf_string(chunk)
            parts.append(
                b"BT /" + fname + f" {size} Tf 1 0 0 1 {MARGIN} {yy:.2f} Tm ".encode()
                + shown + b" Tj ET\n"
            )
            yy -= size * 1.35
    return b"".join(parts)
