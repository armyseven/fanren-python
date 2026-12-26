// PyLearn 前端交互。原生 ES Module，禁止 npm / bundler / CDN。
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

document.addEventListener('DOMContentLoaded', () => {
  initTheme();
  initSidebar();
  initCopy();
  initLesson();
  initConsolePage();
  initClearConsole();
  initFontSize();
});
