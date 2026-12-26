# assets/cjk-subset.ttf

PDF 导出用的中文字体子集。

## 为什么需要它

Android 14+ 的 `/system/fonts/NotoSansCJK-Regular.ttc` 是 **CFF2 轮廓**，
而 `pylearn/engine/ttf_subset.py` 只处理 TrueType（`glyf` 表）。
设备上没有其他候选字体，`find_cjk_font()` 返回 `None`，PDF 导出会
**静默退化**成只有 Helvetica —— 文件合法，但打开全是空白。

真机（emulator-5554, API 35）实测踩到过：导出的 PDF 920 字节、无 `/FontFile2`。

## 这个字体是什么

从**文泉驿正黑**（WenQuanYi Zen Hei）子集化而来：

| 项 | 值 |
|---|---|
| 源字体 | `wqy-zenhei.ttc`（16MB，4 万+ 字形） |
| 内容 | GB2312 一级字库 3755 字 + ASCII 可打印 + 常用中文标点 |
| 字形数 | 3929 |
| 体积 | 1.11 MB |
| 轮廓 | TrueType（glyf），可被 `ttf_subset` 二次子集化 |

## 许可

文泉驿正黑采用 **GPL-2 + 字体嵌入例外（font embedding exception）** 与
M+ FONTS License。嵌入例外允许把字体嵌入文档而不必以 GPL 授权该文档。

- 上游：http://wenq.org/
- 版权：2007-2009 Qianqian Fang and The WenQuanYi Project Board of Trustees 等

## 怎么重新生成

```python
from pylearn.engine import ttf_subset as T

chars = []
for hi in range(0xB0, 0xD8):
    for lo in range(0xA1, 0xFF):
        try:
            ch = bytes([hi, lo]).decode("gb2312")
        except UnicodeDecodeError:
            continue
        if '\u4e00' <= ch <= '\u9fff':
            chars.append(ch)
chars += [chr(c) for c in range(0x20, 0x7F)]
chars += list("　、。〃〈〉《》「」『』【】〔〕〖〗！＂＃＄％＆＇（）＊＋，－．／：；＜＝＞？＠［＼］＾＿｀｛｜｝～"
              "…—‘’“”·×÷±°′″€£¥©®™①②③④⑤⑥⑦⑧⑨⑩")

font = T.load_font("/path/to/wqy-zenhei.ttc", "".join(dict.fromkeys(chars)))
open("pylearn/assets/cjk-subset.ttf", "wb").write(font.data)
```

需要 Deiban/Ubuntu 包：`apt-get install fonts-wqy-zenhei`
（字体在 `/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc`）。

## 注意

`post` 表必须重建为 version 3.0（见 `ttf_subset._build_post_v3`），
否则文泉驿的 450KB 字形名表会被原样复制进子集，子集化白做。
