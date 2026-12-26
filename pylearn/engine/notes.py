"""Markdown 笔记：存储、附件、导入导出。

三条设计约束：

1. **附件存在磁盘、正文存 sqlite**。笔记正文通常几 KB，附件可能是几 MB 的图。
   把图片塞进 sqlite 会让每次列表查询都拖着我不想加载的二进制，而且备份/导出
   变复杂。附件落到 `data_dir/notes/assets/<note_id>/<name>`，正文里写相对路径。

2. **导出不依赖第三方库**。手机上装不了报告类依赖（weasyprint、pandoc 都不行）。
   所以：
   - Markdown 导出 = 原样正文 + 附件一起打包 zip
   - HTML 导出 = 自己写的极简 MD→HTML（只覆盖常用语法，够读）
   - PDF 导出 = 生成一份**手工 PDF**（见 pdf_writer），不靠外部工具
   这三条路径都能在无网络的手机上跑。

3. **导入要能回环**。导出成 md/zip 之后再导入，内容必须一致。所以导出格式
   就是导入格式，不做「只写不读」的转换。
"""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

from pylearn.engine.progress import connect, now
from pylearn.platform import paths

SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    id          TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    body        TEXT NOT NULL DEFAULT '',
    tags        TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notes_updated ON notes(updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_notes_title ON notes(title);
"""

#: 允许的附件扩展名。不在表里的直接拒（手机存储权限敏感，不收未知类型）
ALLOWED_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg",
    ".pdf", ".txt", ".md", ".csv", ".json", ".log",
    ".zip", ".py", ".sh", ".yaml", ".yml", ".toml",
}


def init(db: Path | None = None) -> None:
    with closing(connect(db)) as conn, conn:
        conn.executescript(SCHEMA)


def assets_root() -> Path:
    p = paths.data_dir() / "notes" / "assets"
    p.mkdir(parents=True, exist_ok=True)
    return p


def note_assets(note_id: str) -> Path:
    """某条笔记的附件目录。note_id 会被清洗，防止路径穿越。"""
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", note_id)
    p = assets_root() / safe
    p.mkdir(parents=True, exist_ok=True)
    return p


# -------------------------------------------------------------------------- CRUD
def create(title: str, body: str = "", tags: str = "", db: Path | None = None) -> str:
    import uuid

    nid = uuid.uuid4().hex[:12]
    ts = now()
    with closing(connect(db)) as conn, conn:
        conn.execute(
            "INSERT INTO notes (id,title,body,tags,created_at,updated_at)"
            " VALUES (?,?,?,?,?,?)",
            (nid, title.strip() or "未命名笔记", body, tags, ts, ts),
        )
    return nid


def update(note_id: str, title: str | None = None, body: str | None = None,
           tags: str | None = None, db: Path | None = None) -> bool:
    fields, params = [], []
    if title is not None:
        fields.append("title=?")
        params.append(title.strip() or "未命名笔记")
    if body is not None:
        fields.append("body=?")
        params.append(body)
    if tags is not None:
        fields.append("tags=?")
        params.append(tags)
    if not fields:
        return False
    fields.append("updated_at=?")
    params.append(now())
    params.append(note_id)
    with closing(connect(db)) as conn, conn:
        cur = conn.execute(f"UPDATE notes SET {', '.join(fields)} WHERE id=?", params)
        return cur.rowcount > 0


def get(note_id: str, db: Path | None = None) -> dict | None:
    with closing(connect(db)) as conn:
        row = conn.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    return _to_dict(row) if row else None


def delete(note_id: str, db: Path | None = None) -> bool:
    """删笔记同时删附件目录 —— 否则会攒下一堆孤儿文件。"""
    with closing(connect(db)) as conn, conn:
        cur = conn.execute("DELETE FROM notes WHERE id=?", (note_id,))
        ok = cur.rowcount > 0
    if ok:
        shutil.rmtree(note_assets(note_id), ignore_errors=True)
    return ok


def list_all(tag: str = "", q: str = "", limit: int = 200,
             db: Path | None = None) -> list[dict]:
    sql = "SELECT * FROM notes WHERE 1=1"
    params: list = []
    if tag:
        sql += " AND (',' || tags || ',') LIKE ?"
        params.append(f"%,{tag},%")
    if q:
        sql += " AND (title LIKE ? OR body LIKE ?)"
        params += [f"%{q}%", f"%{q}%"]
    sql += " ORDER BY updated_at DESC LIMIT ?"
    params.append(limit)
    with closing(connect(db)) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_to_dict(r) for r in rows]


def all_tags(db: Path | None = None) -> list[str]:
    with closing(connect(db)) as conn:
        rows = conn.execute("SELECT tags FROM notes").fetchall()
    out: set[str] = set()
    for r in rows:
        for t in (r["tags"] or "").split(","):
            if t.strip():
                out.add(t.strip())
    return sorted(out)


def _to_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["tag_list"] = [t.strip() for t in (d.get("tags") or "").split(",") if t.strip()]
    return d


# -------------------------------------------------------------------------- 附件
def save_attachment(note_id: str, filename: str, data: bytes) -> str:
    """存附件，返回相对路径（写进 Markdown 用）。

    同名文件会加序号而不是覆盖 —— 用户往往先插同一张图再改，覆盖会丢内容。
    """
    name = Path(filename or "file").name
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise ValueError(f"不支持的文件类型：{ext or '(无扩展名)'}")

    d = note_assets(note_id)
    target = d / name
    n = 1
    stem = Path(name).stem
    while target.exists():
        n += 1
        target = d / f"{stem}-{n}{ext}"
    target.write_bytes(data)
    return f"notes/assets/{note_id}/{target.name}"


def list_attachments(note_id: str) -> list[dict]:
    d = note_assets(note_id)
    out = []
    for f in sorted(d.iterdir()):
        if f.is_file():
            out.append({"name": f.name, "size": f.stat().st_size,
                        "path": f"notes/assets/{note_id}/{f.name}"})
    return out


def resolve_attachment(rel: str) -> Path | None:
    """把 Markdown 里的相对路径还原成真实文件。越界返回 None。

    `rel` 形如 `notes/assets/<note_id>/<name>`，**以 data_dir 为基准**。
    注意 data_dir 本身就指向 `<data>/`，而 assets 在 `<data>/notes/assets/`，
    所以基准是 data_dir 而不是 assets_root 的父目录（assets_root().parent
    是 `<data>/notes`，再拼 `notes/assets/...` 会变成 `notes/notes/assets`，
    永远找不到文件 —— 这个坑真实踩到过）。
    """
    root = paths.data_dir()
    target = (root / rel).resolve()
    if not str(target).startswith(str(root.resolve())) or not target.is_file():
        return None
    return target


# -------------------------------------------------------------------------- 导出
def export_markdown(note_id: str, db: Path | None = None) -> str:
    """导出成带 YAML front matter 的 Markdown。"""
    n = get(note_id, db)
    if not n:
        raise KeyError(note_id)
    lines = ["---", f"title: {json.dumps(n['title'], ensure_ascii=False)}",
             f"tags: {json.dumps(n['tag_list'], ensure_ascii=False)}",
             f"created: {n['created_at']}", f"updated: {n['updated_at']}", "---", ""]
    lines.append(n["body"])
    return "\n".join(lines)


def export_zip(note_id: str, db: Path | None = None) -> bytes:
    """Markdown + 附件一起打包。导出的 zip 能被 import_zip 原样读回。"""
    import io

    n = get(note_id, db)
    if not n:
        raise KeyError(note_id)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("note.md", export_markdown(note_id, db))
        for a in list_attachments(note_id):
            f = resolve_attachment(a["path"])
            if f:
                z.writestr(f"assets/{a['name']}", f.read_bytes())
    return buf.getvalue()


def export_html(note_id: str, db: Path | None = None) -> str:
    """单文件 HTML（图片转 base64 内嵌，方便单独分享）。"""
    import base64
    import html as html_mod
    import mimetypes

    n = get(note_id, db)
    if not n:
        raise KeyError(note_id)
    body = md_to_html(n["body"])

    # 把 ![](notes/assets/...) 里的图片换成 data URI
    def _embed(m: re.Match) -> str:
        alt, rel = m.group(1), m.group(2)
        f = resolve_attachment(rel)
        if not f:
            return m.group(0)
        ctype = mimetypes.guess_type(str(f))[0] or "application/octet-stream"
        b64 = base64.b64encode(f.read_bytes()).decode()
        return f'<img alt="{html_mod.escape(alt)}" src="data:{ctype};base64,{b64}">'

    body = re.sub(r'<img alt="([^"]*)" src="([^"]+)">', _embed, body)

    tags = "".join(f'<span class="tag">{html_mod.escape(t)}</span>' for t in n["tag_list"])
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>{html_mod.escape(n['title'])}</title>
<style>
  body {{ font-family: -apple-system,"PingFang SC","Noto Sans CJK SC",sans-serif;
         max-width: 760px; margin: 32px auto; padding: 0 20px; line-height: 1.75; color:#1a1d22; }}
  h1 {{ font-size: 24px; border-bottom: 1px solid #e3e5e9; padding-bottom: 12px; }}
  h2,h3 {{ margin-top: 28px; }}
  code {{ background:#f3f4f6; padding:1px 5px; border-radius:3px; font-size: 0.92em; }}
  pre {{ background:#f6f8fa; padding:14px; border-radius:6px; overflow-x:auto; }}
  pre code {{ background:none; padding:0; }}
  img {{ max-width:100%; border-radius:6px; }}
  blockquote {{ border-left:3px solid #d0d7de; margin:0; padding-left:16px; color:#5f6672; }}
  .tag {{ display:inline-block; background:#eaeefF; color:#3b5bff; border-radius:4px;
          padding:2px 8px; font-size:12px; margin-right:6px; }}
  .meta {{ color:#5f6672; font-size:13px; margin-bottom:24px; }}
  table {{ border-collapse:collapse; width:100%; }}
  th,td {{ border:1px solid #e3e5e9; padding:6px 10px; }}
</style></head><body>
<h1>{html_mod.escape(n['title'])}</h1>
<div class="meta">{tags} 更新于 {html_mod.escape(n['updated_at'])}</div>
{body}
</body></html>"""


def md_to_html(md: str) -> str:
    """极简 Markdown → HTML。

    为什么不引库：手机 APK 里塞一个完整 MD 解析器会多几百 KB，而笔记只需要
    标题/列表/代码/图片/链接/表格这几样。用库换来的体积不值得。

    顺序有讲究：先处理 fenced code（里面的内容不能再被别的规则改写），
    再做行内替换，最后处理块级。
    """
    import html as h

    out: list[str] = []
    in_code = False
    code_lang = ""
    code_buf: list[str] = []
    in_ul = False
    in_ol = False

    def flush_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    for raw in md.split("\n"):
        line = raw.rstrip()

        # fenced code
        if line.startswith("```"):
            if in_code:
                out.append(f'<pre><code class="language-{h.escape(code_lang)}">'
                           + h.escape("\n".join(code_buf)) + "</code></pre>")
                code_buf, in_code, code_lang = [], False, ""
            else:
                flush_lists()
                in_code, code_lang = True, line[3:].strip()
            continue
        if in_code:
            code_buf.append(raw)
            continue

        if not line.strip():
            flush_lists()
            continue

        # 表格
        if line.startswith("|") and line.endswith("|"):
            flush_lists()
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                continue  # 分隔行
            tag = "th" if not out or not out[-1].startswith("<tr>") else "td"
            out.append("<tr>" + "".join(f"<{tag}>{_inline(c)}</{tag}>" for c in cells) + "</tr>")
            continue

        # 标题
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            flush_lists()
            lv = len(m.group(1))
            out.append(f"<h{lv}>{_inline(m.group(2))}</h{lv}>")
            continue

        # 引用
        if line.startswith(">"):
            flush_lists()
            out.append(f"<blockquote>{_inline(line[1:].strip())}</blockquote>")
            continue

        # 列表
        m = re.match(r"^\s*[-*+]\s+(.*)$", line)
        if m:
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{_inline(m.group(1))}</li>")
            continue
        m = re.match(r"^\s*\d+[.)]\s+(.*)$", line)
        if m:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{_inline(m.group(1))}</li>")
            continue

        # 分隔线
        if re.fullmatch(r"-{3,}|\*{3,}", line.strip()):
            flush_lists()
            out.append("<hr>")
            continue

        flush_lists()
        out.append(f"<p>{_inline(line)}</p>")

    if in_code:
        out.append("<pre><code>" + h.escape("\n".join(code_buf)) + "</code></pre>")
    flush_lists()
    return "\n".join(out)


def _inline(text: str) -> str:
    """行内元素：转义 → 图片 → 链接 → 粗体/斜体/行内码。"""
    import html as h

    s = h.escape(text)
    s = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img alt="\1" src="\2">', s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![*\w])\*([^*\n]+)\*(?![*\w])", r"<em>\1</em>", s)
    return s


# -------------------------------------------------------------------------- 导入
def parse_front_matter(text: str) -> tuple[dict, str]:
    """解析 YAML front matter（只支持我们导出的那几种简单键值）。

    不引 PyYAML：手机上多一个依赖就多一分打包风险，而导出的格式是我们自己
    控制的，只可能是字符串/字符串数组。
    """
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    head = text[3:end].strip()
    body = text[end + 4:].lstrip("\n")
    meta: dict = {}
    for line in head.split("\n"):
        if ":" not in line:
            continue
        k, _, v = line.partition(":")
        k, v = k.strip(), v.strip()
        try:
            meta[k] = json.loads(v)  # 我们导出时用了 json.dumps
        except json.JSONDecodeError:
            meta[k] = v.strip('"')
    return meta, body


def import_markdown(text: str, fallback_title: str = "导入的笔记",
                    db: Path | None = None) -> str:
    """从 Markdown 文本导入（含 front matter）。"""
    meta, body = parse_front_matter(text)
    title = meta.get("title") or fallback_title
    tags = meta.get("tags") or ""
    if isinstance(tags, list):
        tags = ",".join(str(t) for t in tags)
    return create(str(title), body, str(tags), db)


def import_zip(data: bytes, db: Path | None = None) -> str:
    """导入导出的 zip：读 note.md，附件落回 assets 目录。"""
    import io

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        if "note.md" not in names:
            raise ValueError("压缩包里没有 note.md")
        text = z.read("note.md").decode("utf-8")
        meta, _ = parse_front_matter(text)
        fallback = Path(meta.get("title") or "导入的笔记").name
        nid = import_markdown(text, fallback_title=fallback, db=db)

        # 正文里的图片路径形如 notes/assets/<old_id>/<name>，
        # 导入后 id 变了，需要把引用改写到新目录，否则图片全裂。
        for name in names:
            if not name.startswith("assets/"):
                continue
            fname = Path(name).name
            try:
                rel = save_attachment(nid, fname, z.read(name))
            except ValueError:
                continue  # 不支持的类型跳过，不因一个附件让整次导入失败
            new_rel = rel
            # 替换正文里所有指向这个文件名的旧路径
            n = get(nid, db)
            if n:
                body = re.sub(
                    r"\(([^)]*/)" + re.escape(fname) + r"\)",
                    f"({new_rel})", n["body"])
                update(nid, body=body, db=db)
    return nid


def export_pdf(note_id: str, db: Path | None = None) -> bytes:
    """导出 PDF。中文靠嵌入子集字体（见 `pdf_writer` 和 `ttf_subset`）。"""
    from pylearn.engine.pdf_writer import simple_pdf
    from pylearn.engine.ttf_subset import find_cjk_font

    n = get(note_id, db)
    if not n:
        raise KeyError(note_id)
    lines = _md_to_plain_lines(n["body"])
    # 标题也要参与字体覆盖判断，否则标题里的中文会是空白
    all_text = n["title"] + "".join(t for _s, t in lines)
    font = find_cjk_font(all_text)
    return simple_pdf(n["title"], lines, font=font)


def _md_to_plain_lines(md: str) -> list[tuple[str, str]]:
    """把 Markdown 转成 PDF 能画的行：[(样式, 文本), ...]。

    样式只有三种：h1 / h2 / body。PDF 里画图（base64 图片）代价太大，
    图片位置用一行文字代替，明确告诉用户去 md 或 html 版本看。
    """
    out: list[tuple[str, str]] = []
    in_code = False
    for raw in md.split("\n"):
        line = raw.rstrip()
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            out.append(("code", raw))
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            out.append(("h1" if len(m.group(1)) <= 2 else "h2",
                        re.sub(r"[*`]", "", m.group(2))))
            continue
        if not line.strip():
            out.append(("blank", ""))
            continue
        if re.match(r"!\[", line):
            alt = re.search(r"!\[([^\]]*)\]", line)
            out.append(("note", f"[图片] {alt.group(1) if alt else ''}（见图床版本）"))
            continue
        line = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", line)
        line = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", line)
        line = re.sub(r"[*`>]", "", line)
        out.append(("body", line))
    return out
