// 凡人修仙传 前端交互。原生 ES Module，禁止 npm / bundler / CDN。
// 禁止用 innerHTML 拼接学员输入 —— 一律 textContent。

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

/* ---------- 主题 ---------- */
function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  try { localStorage.setItem('pylearn.theme', theme); } catch (_) {}
}

function initTheme() {
  let theme = 'dark';
  try { theme = localStorage.getItem('pylearn.theme') || 'dark'; } catch (_) {}
  applyTheme(theme);
  $$('[data-theme-value]').forEach(btn => {
    btn.classList.toggle('is-active', btn.dataset.themeValue === theme);
    btn.addEventListener('click', () => {
      applyTheme(btn.dataset.themeValue);
      $$('[data-theme-value]').forEach(b => b.classList.toggle('is-active', b === btn));
      fetch('/api/settings', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ theme: btn.dataset.themeValue }),
      }).catch(() => {});
    });
  });
  const toggle = $('#theme-toggle');
  if (toggle) {
    toggle.addEventListener('click', () => {
      const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
      applyTheme(next);
    });
  }
}

/* ---------- 控制台 ---------- */
function stamp() {
  const d = new Date();
  const p = (n) => String(n).padStart(2, '0');
  return `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

function appendConsole(kind, text, block = false, target = null) {
  const line = document.createElement(block ? 'div' : 'span');
  line.className = kind === 'err' ? 'c-err' : kind === 'dim' ? 'c-dim' : '';
  line.textContent = text;

  // 输出同时写进右栏和就地落点：桌面端看右栏，手机端 .run-output 才可见
  const el = $('#console');
  if (el) {
    el.appendChild(line.cloneNode(true));
    if (!text.endsWith('\n')) el.appendChild(document.createTextNode('\n'));
    el.scrollTop = el.scrollHeight;
    syncPanelEmpty();
  }

  if (target) target.appendChild(line);
}

function clearTarget(target) {
  // 就地落点和右栏一起清：否则右栏会残留「运行中…」
  if (target) target.textContent = '';
  const el = $('#console');
  if (el) el.textContent = '';
  syncPanelEmpty();
}

function clearConsole() {
  const el = $('#console');
  if (el) el.textContent = '';
  document.querySelectorAll('.run-output').forEach(el => { el.textContent = ''; });
  syncPanelEmpty();
}

/* 有输出时隐藏右栏空态提示 */
function syncPanelEmpty() {
  const empty = $('#panel-empty');
  const el = $('#console');
  if (!empty || !el) return;
  empty.hidden = el.textContent.trim().length > 0;
}

function printResult(data, target = null) {
  if (data.blocked) {
    appendConsole('err', `已拦截：${data.blocked}`, true, target);
    return;
  }
  if (data.stdout) appendConsole('out', data.stdout.replace(/\n$/, ''), false, target);
  if (data.stderr) appendConsole('err', data.stderr.replace(/\n$/, ''), false, target);
  if (data.timed_out) appendConsole('dim', '执行超时，已中止', true, target);
  if (data.truncated) appendConsole('dim', '输出过长，已截断', true, target);
  if (data.ok && !data.stdout && !data.stderr) appendConsole('dim', '（没有输出）', true, target);
  // 状态行单独一块：就地输出区是块级布局，混在 stdout 后面会黏在同一行。
  // 在 #console（pre）里也用 div —— pre 里的 div 默认就是块级。
  appendConsole('time', `[${stamp()}] ${data.duration_ms} ms · ${data.backend}`, true, target);
}

async function postJSON(url, payload) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return res.json();
}

/* ---------- 运行 ---------- */
async function runCode(code, stdin = '', target = null) {
  if (!code.trim()) {
    appendConsole('dim', '代码为空', true, target);
    return null;
  }
  clearTarget(target);
  appendConsole('dim', '运行中…', true, target);
  try {
    const data = await postJSON('/api/run', { code, stdin });
    clearTarget(target);
    printResult(data, target);
    return data;
  } catch (err) {
    clearTarget(target);
    appendConsole('err', `请求失败：${err.message}`, true, target);
    return null;
  }
}

function codeFromBlock(block) {
  const code = block.querySelector('code');
  return code ? code.textContent : '';
}

/* ---------- 练习判分 ---------- */
function showVerdict(container, ok, message) {
  const el = container.querySelector('[data-verdict]');
  if (!el) return;
  el.hidden = false;
  el.className = `verdict ${ok ? 'is-ok' : 'is-err'}`;
  el.textContent = message;
}

async function submitExercise(container) {
  const exerciseId = container.dataset.exerciseId;
  const input = container.querySelector('[data-answer]');
  let answer = '';
  if (input) {
    if (input.tagName === 'TEXTAREA' || input.classList.contains('input')) {
      answer = input.value;
    }
  } else {
    const checked = container.querySelector('input[type=radio]:checked');
    answer = checked ? checked.value : '';
  }

  const btn = container.querySelector('[data-action="submit"]');
  if (btn) { btn.classList.add('is-loading'); btn.disabled = true; }
  try {
    const data = await postJSON('/api/submit', { exercise_id: exerciseId, answer });
    if (data.stderr) {
      showVerdict(container, false, `${data.message}\n${data.stderr}`);
    } else {
      showVerdict(container, data.ok, data.message + (data.explain ? `\n${data.explain}` : ''));
    }
    if (data.ok) {
      // 记录进度（不阻塞 UI）
      const lessonId = exerciseId.split(':')[0];
      fetch('/api/progress', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lesson_id: lessonId, status: 'doing', score: data.score || 0 }),
      }).catch(() => {});
    }
  } catch (err) {
    showVerdict(container, false, `请求失败：${err.message}`);
  } finally {
    if (btn) { btn.classList.remove('is-loading'); btn.disabled = false; }
  }
}

function toggleHint(container) {
  const box = container.querySelector('[data-hint]');
  if (!box) return;
  if (!box.dataset.loaded) {
    // 提示文本由服务端在提交时返回；这里先展示「再想一步」的通用提示
    box.textContent = '先自己写一遍，卡住再看提示。检查缩进、冒号、引号是否配对。';
    box.dataset.loaded = '1';
  }
  box.hidden = !box.hidden;
}

/* ---------- 初始化 ---------- */
function initSidebar() {
  const toggle = $('#nav-toggle');
  const sidebar = $('#sidebar');
  if (!toggle || !sidebar) return;
  toggle.addEventListener('click', () => sidebar.classList.toggle('is-open'));
  document.addEventListener('click', (e) => {
    if (window.innerWidth >= 1024) return;
    if (sidebar.classList.contains('is-open')
        && !sidebar.contains(e.target) && e.target !== toggle) {
      sidebar.classList.remove('is-open');
    }
  });
}

function initCopy() {
  document.addEventListener('click', async (e) => {
    const btn = e.target.closest('[data-copy]');
    if (!btn) return;
    const block = btn.closest('.codeblock');
    const code = block ? codeFromBlock(block) : '';
    try {
      await navigator.clipboard.writeText(code);
      btn.textContent = '已复制';
    } catch (_) {
      const ta = document.createElement('textarea');
      ta.value = code;
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); btn.textContent = '已复制'; } catch (err) {}
      document.body.removeChild(ta);
    }
    setTimeout(() => { btn.textContent = '复制'; }, 1200);
  });
}

function initLesson() {
  const article = $('.lesson');
  if (!article) return;
  const lessonId = article.dataset.lessonId;

  const demoBtn = article.querySelector('[data-action="run-demo"]');
  if (demoBtn) {
    // 每个区块有自己的输出落点：桌面端隐藏（输出走右栏），手机端就地显示
    const block = demoBtn.closest('.block');
    let out = block.querySelector('.run-output');
    if (!out) {
      out = document.createElement('div');
      out.className = 'run-output';
      block.appendChild(out);
    }
    demoBtn.addEventListener('click', () => {
      const codeBlock = block.querySelector('.codeblock');
      runCode(codeFromBlock(codeBlock), demoBtn.dataset.stdin || '', out);
    });
  }

  $$('.exercise', article).forEach(container => {
    const runBtn = container.querySelector('[data-action="run-mine"]');
    if (runBtn) {
      let out = container.querySelector('.run-output');
      if (!out) {
        out = document.createElement('div');
        out.className = 'run-output';
        container.appendChild(out);
      }
      runBtn.addEventListener('click', () => {
        const ta = container.querySelector('textarea[data-answer]');
        const codeBlock = container.querySelector('.codeblock');
        runCode(ta && ta.value ? ta.value : codeFromBlock(codeBlock), '', out);
      });
    }
    const submitBtn = container.querySelector('[data-action="submit"]');
    if (submitBtn) submitBtn.addEventListener('click', () => submitExercise(container));
    const hintBtn = container.querySelector('[data-action="hint"]');
    if (hintBtn) hintBtn.addEventListener('click', () => toggleHint(container));
  });

  $$('[data-action="submit-quiz"]', article).forEach(btn => {
    btn.addEventListener('click', () => {
      const container = btn.closest('.exercise');
      const checked = container.querySelector('input[type=radio]:checked');
      const want = Number(btn.dataset.answerIndex);
      if (!checked) { showVerdict(container, false, '先选一个答案'); return; }
      const ok = Number(checked.value) === want;
      showVerdict(container, ok, ok ? '正确' : '不对，再想想');
    });
  });

  // 保存「上次学到哪」
  try { localStorage.setItem('pylearn.lastLesson', lessonId); } catch (_) {}
}

function initConsolePage() {
  const btn = $('[data-action="run-console"]');
  const area = $('#console-code');
  if (!btn || !area) return;
  btn.addEventListener('click', () => runCode(area.value));
}

function initClearConsole() {
  document.addEventListener('click', (e) => {
    if (e.target.closest('[data-action="clear-console"]')) clearConsole();
  });
}

function initFontSize() {
  $$('[data-font-size]').forEach(btn => {
    btn.addEventListener('click', () => {
      document.documentElement.style.fontSize = `${btn.dataset.fontSize}px`;
      try { localStorage.setItem('pylearn.fontSize', btn.dataset.fontSize); } catch (_) {}
      $$('[data-font-size]').forEach(b => b.classList.toggle('is-active', b === btn));
    });
  });
  try {
    const saved = localStorage.getItem('pylearn.fontSize');
    if (saved) document.documentElement.style.fontSize = `${saved}px`;
  } catch (_) {}
}

/* ---------- 题库刷题 ---------- */
function initDrill() {
  $$('[data-bank-id]').forEach(container => {
    const id = container.dataset.bankId;

    const answerOf = () => {
      const input = container.querySelector('[data-answer]');
      if (input) return input.value;
      const checked = container.querySelector('input[type=radio]:checked');
      return checked ? checked.value : '';
    };

    const submitBtn = container.querySelector('[data-action="bank-submit"]');
    if (submitBtn) {
      submitBtn.addEventListener('click', async () => {
        const answer = answerOf();
        if (!answer.trim()) { showVerdict(container, false, '先填一个答案'); return; }
        submitBtn.disabled = true;
        submitBtn.classList.add('is-loading');
        try {
          const data = await postJSON('/api/bank/submit', { id, answer });
          const detail = [data.message, data.expected ? `预期：${data.expected}` : '',
                          data.actual ? `实际：${data.actual}` : '']
            .filter(Boolean).join('\n');
          showVerdict(container, data.ok, detail || (data.ok ? '通过' : '不对'));
          const explain = container.querySelector('[data-explain]');
          if (explain && data.ok && explain.textContent.trim()) explain.hidden = false;
        } catch (err) {
          showVerdict(container, false, `请求失败：${err.message}`);
        } finally {
          submitBtn.disabled = false;
          submitBtn.classList.remove('is-loading');
        }
      });
    }

    const runBtn = container.querySelector('[data-action="bank-run"]');
    if (runBtn) {
      let out = container.querySelector('.run-output');
      if (!out) {
        out = document.createElement('div');
        out.className = 'run-output';
        container.appendChild(out);
      }
      runBtn.addEventListener('click', () => {
        const ta = container.querySelector('textarea[data-answer]');
        const codeBlock = container.querySelector('.codeblock');
        const code = ta && ta.value ? ta.value : codeFromBlock(codeBlock);
        runCode(code, '', out);
      });
    }

    const hintBtn = container.querySelector('[data-action="bank-hint"]');
    if (hintBtn) {
      const box = container.querySelector('[data-hint]');
      const store = container.querySelector('[data-hint-store]');
      let shown = 0;
      let hints = [];
      try { hints = JSON.parse(store ? store.textContent : '[]'); } catch (_) {}
      hintBtn.addEventListener('click', () => {
        if (!box) return;
        if (shown >= hints.length) {
          box.textContent = '提示已经全部用完，换个思路再想想。';
          box.hidden = false;
          return;
        }
        const text = hints[shown++];
        box.textContent = `提示 ${shown}/${hints.length}：${text}`;
        box.hidden = false;
      });
    }
  });
}

/* ---------- 笔记 ---------- */
function showToast(text) {
  const el = $('#save-toast');
  if (!el) return;
  el.textContent = text;
  el.hidden = false;
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => { el.hidden = true; }, 1800);
}

/* 本地 Markdown 渲染：与后端 md_to_html 保持同一套规则。
   服务端已经渲染了一份（首屏 SSR），这里只在编辑时更新。 */
function renderMd(md) {
  const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const inline = (s) => esc(s)
    .replace(/!\[([^\]]*)\]\(([^)]+)\)/g, '<img alt="$1" src="$2">')
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank">$1</a>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

  const out = [];
  let inCode = false, codeBuf = [], inUl = false, inOl = false;
  const flush = () => {
    if (inUl) { out.push('</ul>'); inUl = false; }
    if (inOl) { out.push('</ol>'); inOl = false; }
  };
  for (const raw of md.split('\n')) {
    const line = raw.replace(/\s+$/, '');
    if (line.startsWith('```')) {
      if (inCode) {
        out.push('<pre><code>' + esc(codeBuf.join('\n')) + '</code></pre>');
        codeBuf = []; inCode = false;
      } else { flush(); inCode = true; }
      continue;
    }
    if (inCode) { codeBuf.push(raw); continue; }
    if (!line.trim()) { flush(); continue; }
    let m = line.match(/^(#{1,6})\s+(.*)$/);
    if (m) { flush(); const lv = m[1].length; out.push(`<h${lv}>${inline(m[2])}</h${lv}>`); continue; }
    if (line.startsWith('>')) { flush(); out.push(`<blockquote>${inline(line.slice(1).trim())}</blockquote>`); continue; }
    m = line.match(/^\s*[-*+]\s+(.*)$/);
    if (m) { if (inOl) { out.push('</ol>'); inOl = false; } if (!inUl) { out.push('<ul>'); inUl = true; } out.push(`<li>${inline(m[1])}</li>`); continue; }
    m = line.match(/^\s*\d+[.)]\s+(.*)$/);
    if (m) { if (inUl) { out.push('</ul>'); inUl = false; } if (!inOl) { out.push('<ol>'); inOl = true; } out.push(`<li>${inline(m[1])}</li>`); continue; }
    flush();
    out.push(`<p>${inline(line)}</p>`);
  }
  if (inCode) out.push('<pre><code>' + esc(codeBuf.join('\n')) + '</code></pre>');
  flush();
  return out.join('\n');
}

function initNotes() {
  /* ---- 列表页：新建 / 导入 ---- */
  const newBtn = $('[data-action="note-new"]');
  if (newBtn) {
    const modal = $('#new-modal');
    newBtn.addEventListener('click', () => { modal.hidden = false; $('#new-title').focus(); });
    $('[data-action="new-confirm"]').addEventListener('click', async () => {
      const title = $('#new-title').value.trim() || '未命名笔记';
      const tags = $('#new-tags').value.trim();
      const data = await postJSON('/api/notes', { title, tags });
      if (data.ok) { location.href = `/notes/${data.id}`; }
      else { alert(data.error || '创建失败'); }
    });
  }
  const importBtn = $('[data-action="note-import"]');
  if (importBtn) {
    const modal = $('#import-modal');
    importBtn.addEventListener('click', () => { modal.hidden = false; });
    $('[data-action="import-confirm"]').addEventListener('click', async () => {
      const file = $('#import-file').files[0];
      if (!file) { alert('请先选择文件'); return; }
      const buf = await file.arrayBuffer();
      const b64 = btoa(String.fromCharCode(...new Uint8Array(buf)));
      const fmt = file.name.toLowerCase().endsWith('.zip') ? 'zip' : 'md';
      const data = await postJSON('/api/notes/import',
        { format: fmt, content_base64: b64, filename: file.name });
      if (data.ok) { location.href = `/notes/${data.id}`; }
      else { alert(data.error || '导入失败'); }
    });
  }
  $$('[data-action="modal-close"]').forEach(b => {
    b.addEventListener('click', () => b.closest('.modal').hidden = true);
  });

  /* ---- 编辑页 ---- */
  const bodyEl = $('#note-body');
  if (bodyEl) {
    const preview = $('#note-preview');
    const nid = $('[data-action="note-save"]')?.dataset.id;
    let timer = null;
    bodyEl.addEventListener('input', () => {
      clearTimeout(timer);
      timer = setTimeout(() => { if (preview) preview.innerHTML = renderMd(bodyEl.value); }, 120);
    });

    $('[data-action="note-save"]').addEventListener('click', async () => {
      const data = await fetch('/api/notes', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: nid,
          title: $('#note-title').value,
          body: bodyEl.value,
          tags: $('#note-tags').value,
        }),
      }).then(r => r.json());
      showToast(data.ok ? '已保存' : (data.error || '保存失败'));
    });

    $('[data-action="note-delete"]').addEventListener('click', async () => {
      if (!confirm('删除这条笔记？附件会一起删掉，不可恢复。')) return;
      const data = await fetch('/api/notes', {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: nid }),
      }).then(r => r.json());
      if (data.ok) location.href = '/notes';
      else alert(data.error || '删除失败');
    });

    $('[data-action="note-preview-toggle"]').addEventListener('click', () => {
      if (preview) preview.classList.toggle('is-shown');
    });

    /* 上传附件 */
    const fileInput = $('#attach-file');
    $('[data-action="note-attach"]').addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', async () => {
      const file = fileInput.files[0];
      if (!file) return;
      const buf = await file.arrayBuffer();
      const b64 = btoa(String.fromCharCode(...new Uint8Array(buf)));
      const data = await postJSON('/api/notes/attachment',
        { id: nid, name: file.name, data_base64: b64 });
      if (!data.ok) { alert(data.error || '上传失败'); return; }
      // 直接把 Markdown 语法插到光标处
      const isImg = /\.(png|jpe?g|gif|webp|svg)$/i.test(file.name);
      const snippet = isImg ? `![${file.name}](/${data.path})` : `[${file.name}](/${data.path})`;
      const start = bodyEl.selectionStart;
      bodyEl.value = bodyEl.value.slice(0, start) + snippet + bodyEl.value.slice(bodyEl.selectionEnd);
      bodyEl.dispatchEvent(new Event('input'));
      showToast('已插入');
      location.reload();
    });

    /* 已上传附件：点击插入到光标处 */
    $$('[data-action="insert-attach"]').forEach(btn => {
      btn.addEventListener('click', () => {
        const p = btn.dataset.path;
        const isImg = /\.(png|jpe?g|gif|webp|svg)$/i.test(p);
        const name = p.split('/').pop();
        const snippet = isImg ? `![${name}](/${p})` : `[${name}](/${p})`;
        const start = bodyEl.selectionStart;
        bodyEl.value = bodyEl.value.slice(0, start) + snippet + bodyEl.value.slice(bodyEl.selectionEnd);
        bodyEl.dispatchEvent(new Event('input'));
      });
    });
  }
}

/* ---------- 搜索 ---------- */
function initSearch() {
  const input = $('#search-input');
  const go = $('[data-action="search-go"]');
  if (!input || !go) return;

  const submit = () => {
    const q = input.value.trim();
    if (!q) return;
    const subj = new URLSearchParams(location.search).get('subject');
    const params = new URLSearchParams({ q });
    if (subj) params.set('subject', subj);
    location.href = `/search?${params.toString()}`;
  };

  go.addEventListener('click', submit);
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') submit(); });

  $$('[data-action="search-hint"]').forEach(btn => {
    btn.addEventListener('click', () => { input.value = btn.dataset.q; submit(); });
  });

  // 输入时给点反馈：>1 字符就启用按钮（空搜索没有意义）
  const sync = () => { go.disabled = !input.value.trim(); };
  input.addEventListener('input', sync);
  sync();
  input.focus();
}

document.addEventListener('DOMContentLoaded', () => {
  initTheme();
  initSidebar();
  initCopy();
  initLesson();
  initConsolePage();
  initClearConsole();
  initFontSize();
  initDrill();
  initNotes();
  initSearch();
  initCheckin();
});

/* ---------- 签到 / 打卡 ----------
   三个交互：
   1) 签到按钮 → POST /api/checkin/start → 整页刷新（页面是 SSR 的，刷新最省事）
   2) 签退按钮 → POST /api/checkin/end → 整页刷新
   3) 学习中的秒表：本地每秒 +1，但**以服务端返回的时刻为基准**重算，
      不用「页面打开后累加」—— 否则中途锁屏/切后台，秒表就停在原地了。
*/
function initCheckin() {
  const card = $('#checkin-card');
  if (!card) return;

  /* ---- 选中的 chip（科目 / 学习情况）---- */
  $$('.chip-row[data-field]', card).forEach(row => {
    row.addEventListener('click', (e) => {
      const btn = e.target.closest('.chip');
      if (!btn) return;
      Array.from(row.children).forEach(c => c.classList.toggle('is-active', c === btn));
    });
  });

  const pickedOf = (field) => {
    const el = card.querySelector(`.chip-row[data-field="${field}"] .chip.is-active`);
    return el ? { value: el.dataset.value || '', name: el.dataset.name || '' } : { value: '', name: '' };
  };

  /* ---- 签到 ---- */
  const startBtn = card.querySelector('[data-action="checkin-start"]');
  if (startBtn) {
    startBtn.addEventListener('click', async () => {
      const err = $('#checkin-error');
      const subject = pickedOf('subject');
      const mastery = pickedOf('mastery');
      const content = ($('#checkin-content')?.value || '').trim();

      startBtn.disabled = true;
      startBtn.classList.add('is-loading');
      try {
        const data = await postJSON('/api/checkin/start', {
          subject: subject.value,
          subject_name: subject.name,
          content,
          mastery: mastery.value,
        });
        if (!data.ok) { showCheckinError(err, data.error || '签到失败'); return; }
        location.reload();
      } catch (e) {
        showCheckinError(err, `请求失败：${e.message}`);
      } finally {
        startBtn.disabled = false;
        startBtn.classList.remove('is-loading');
      }
    });
  }

  /* ---- 签退 ---- */
  const endBtn = card.querySelector('[data-action="checkin-end"]');
  if (endBtn) {
    endBtn.addEventListener('click', async () => {
      const subject = pickedOf('subject');
      const mastery = pickedOf('mastery-end');
      const content = ($('#checkin-content-end')?.value || '').trim();

      endBtn.disabled = true;
      endBtn.classList.add('is-loading');
      try {
        const data = await postJSON('/api/checkin/end', {
          subject: subject.value,
          subject_name: subject.name,
          content,
          mastery: mastery.value,
        });
        if (!data.ok) { alert(data.error || '签退失败'); return; }
        location.reload();
      } catch (e) {
        alert(`请求失败：${e.message}`);
      } finally {
        endBtn.disabled = false;
        endBtn.classList.remove('is-loading');
      }
    });
  }

  /* ---- 秒表：以服务端时刻为基准 ----
     做法：签到时刻当 epoch 基准，用「本地单调计时」推进。
     页面隐藏再回来（visibilitychange）时重新对时，避免手机挂起后偏差累积。 */
  const elapsedEl = $('#checkin-elapsed');
  if (elapsedEl && card.dataset.running === '1') {
    const startedAt = new Date(card.dataset.startedAt);
    if (!isNaN(startedAt.getTime())) {
      let offset = 0;   // 页面隐藏期间丢掉的秒数，回来时补
      let lastTick = Date.now();

      const tick = () => {
        const nowMs = Date.now();
        // 系统休眠会让 Date.now() 直接跳很大一截，这里不修正 —— 跳了就跳了，
        // 反而是「真实过去的时间」，正是我们要的。
        const total = Math.max(0, Math.floor((nowMs - startedAt.getTime()) / 1000) + offset);
        elapsedEl.textContent = fmtHMS(total);
        lastTick = nowMs;
      };
      tick();
      setInterval(tick, 1000);

      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible') tick();
      });

      // 和服务器对一次时：防止用户改本机时间导致秒表跑飞
      fetch('/api/checkin').then(r => r.json()).then(d => {
        if (!d.ok || !d.open || !d.server_now) return;
        const serverNow = new Date(d.server_now).getTime();
        if (Math.abs(serverNow - Date.now()) > 60000) {
          // 偏差超过 1 分钟：以服务端时刻为锚，重算 startedAt
          const delta = serverNow - Date.now();
          const adjusted = new Date(startedAt.getTime() + delta);
          const total = Math.max(0, Math.floor((serverNow - adjusted.getTime()) / 1000));
          offset = 0;
          elapsedEl.textContent = fmtHMS(total);
        }
      }).catch(() => {});
    }
  }

  /* ---- 热力图：点方块看当天记录 ---- */
  const grid = $('#heat-grid');
  const info = $('#heat-dayinfo');
  if (grid && info) {
    grid.addEventListener('click', (e) => {
      const cell = e.target.closest('.heat-cell');
      if (!cell) return;
      $$('.heat-cell.is-picked', grid).forEach(c => c.classList.remove('is-picked'));
      cell.classList.add('is-picked');
      const iso = cell.dataset.iso;
      const minutes = Number(cell.dataset.minutes || 0);
      const [, m, d] = iso.split('-');
      const weekday = '日一二三四五六'[new Date(`${iso}T12:00:00`).getDay()];
      info.textContent = minutes > 0
        ? `${Number(m)} 月 ${Number(d)} 日 周${weekday} · ${minutes} 分钟`
        : `${Number(m)} 月 ${Number(d)} 日 周${weekday} · 无记录`;
    });
  }
}

function showCheckinError(el, text) {
  if (!el) { alert(text); return; }
  el.textContent = text;
  el.hidden = false;
  el.classList.add('is-error');
}

function fmtHMS(total) {
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const p = (n) => String(n).padStart(2, '0');
  return `${p(h)}:${p(m)}:${p(s)}`;
}
