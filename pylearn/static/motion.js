/* ==========================================================================
   PyLearn · motion.js —— 交互动效引擎（0.1.9）

   为什么单独一个文件：app.js 已经 1000+ 行，塞进去会难维护。
   这个文件只管「动效」，业务逻辑（签到/笔记/搜索）不在这里。

   ## 性能纪律（每一条都是踩过的坑）

   1. **只动画 transform / opacity / filter**。width/height/top/left 会触发
      重排重绘，在 Android WebView 上差一个数量级。
   2. **指针移动用 rAF 节流**，不是每帧都算。pointermove 在触屏上能到 120Hz，
      直接算会卡。
   3. **passive: true** 给所有 pointermove/scroll 监听 —— 不加会让浏览器
      等你的回调决定要不要滚动，滚动直接掉帧。
   4. **滚动驱动的动效统一在一个 rAF 循环里**，不要每个效果各起一个循环。
   5. **尊重 prefers-reduced-motion** —— 关掉所有动效，但保留 1ms 过渡
      （完全移除会让按压反馈消失）。
   6. **will-change 用完要撤**。长期挂着会占显存，列表项多了掉帧。

   ## 为什么不用现成的弹簧库

   8 个动效里只有「松手回弹」需要真弹簧。CSS 的 cubic-bezier 已经能近似
   （见 app.css 的 --ease-spring），够用。引入弹簧库要多 15KB + 一个依赖，
   在离线 App 里不值得。
   ========================================================================== */

(function () {
  'use strict';

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const raf = (fn) => requestAnimationFrame(fn);

  /** 系统是否要求减少动效 */
  const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /** 是否触屏设备（决定要不要 3D 倾斜 —— 鼠标悬停的倾斜在触屏上没意义） */
  const isTouch = () => window.matchMedia('(hover: none)').matches;

  /** 数值限制 */
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

  /** 线性插值 */
  const lerp = (a, b, t) => a + (b - a) * t;

  /* ======================================================================
     1) Card 3D 透视倾斜 + 径向流光
     ====================================================================== */

  /**
   * 给卡片加 3D 倾斜。
   *
   * ⚠️ 触屏上不做「悬停倾斜」—— 手指按下去时卡片已经在手指下面了，
   * 倾斜反而挡住内容。只在 pointermove 且**未按下**时倾斜（触屏几乎没有
   * 这种时刻），所以触屏实际上只走「按下压缩」。鼠标设备才有悬停倾斜。
   *
   * 但用户要求「跟随触摸位置」，所以触屏也做：按下并拖动时倾斜。
   * 关键是**不要在手指按下瞬间就倾斜**，要有 8px 的位移阈值，
   * 否则每次点击都会看到卡片抖一下。
   */
  function initTilt() {
    if (reduced()) return;

    const cards = $$('.card, .subject-card, .tool-card');
    if (!cards.length) return;

    const MAX_TILT = 7;          // 最大倾斜角（度）。超过 10 度会失真
    const DRAG_THRESHOLD = 8;    // 位移阈值（px），防止点击时误触发

    cards.forEach((card) => {
      let startX = 0, startY = 0;
      let dragging = false;
      let frame = 0;
      let pending = null;

      const reset = () => {
        card.style.setProperty('--rx', '0deg');
        card.style.setProperty('--ry', '0deg');
        card.classList.remove('is-tilting');
        // 松手后撤掉 will-change，别长期占显存
        setTimeout(() => { card.style.willChange = 'auto'; }, 500);
      };

      const apply = (x, y) => {
        const r = card.getBoundingClientRect();
        // 归一化到 -0.5 ~ 0.5（卡片中心为原点）
        const nx = (x - r.left) / r.width - 0.5;
        const ny = (y - r.top) / r.height - 0.5;

        // 倾斜方向：手指在右上 → 卡片右上翘起 → rotateY 正、rotateX 负
        const ry = nx * 2 * MAX_TILT;
        const rx = -ny * 2 * MAX_TILT;

        card.style.setProperty('--rx', rx.toFixed(2) + 'deg');
        card.style.setProperty('--ry', ry.toFixed(2) + 'deg');
        // 流光圆心跟到手指位置
        card.style.setProperty('--mx', ((nx + 0.5) * 100).toFixed(1) + '%');
        card.style.setProperty('--my', ((ny + 0.5) * 100).toFixed(1) + '%');
      };

      card.addEventListener('pointerdown', (e) => {
        startX = e.clientX; startY = e.clientY;
        dragging = false;
      }, { passive: true });

      card.addEventListener('pointermove', (e) => {
        if (e.buttons === 0 && !isTouch()) {
          // 鼠标悬停：直接跟（不要求按下）
          if (!frame) frame = raf(() => { apply(e.clientX, e.clientY); frame = 0; });
          return;
        }
        // 触屏/按下拖动：先过阈值
        if (!dragging) {
          if (Math.hypot(e.clientX - startX, e.clientY - startY) < DRAG_THRESHOLD) return;
          dragging = true;
          card.classList.add('is-tilting');
          card.style.willChange = 'transform';
        }
        if (!frame) {
          pending = { x: e.clientX, y: e.clientY };
          frame = raf(() => { apply(pending.x, pending.y); frame = 0; });
        }
      }, { passive: true });

      const end = () => {
        if (!dragging && !isTouch()) return;
        dragging = false;
        if (frame) { cancelAnimationFrame(frame); frame = 0; }
        reset();   // 松手 → 弹簧曲线回正（CSS 的 --ease-spring 会超调）
      };

      card.addEventListener('pointerup', end, { passive: true });
      card.addEventListener('pointercancel', end, { passive: true });
      card.addEventListener('pointerleave', () => {
        if (!isTouch()) reset();
      }, { passive: true });
    });
  }

  /* ======================================================================
     2) 胶囊 → 面板 流体形态变换
     ====================================================================== */

  /**
   * 让一个胶囊按钮「流」成面板。
   *
   * 原理：按钮和面板是**同一个 DOM 元素**（.morph-trigger），
   * 展开时把它的 width/height/left/bottom/border-radius 改成面板的值。
   * CSS 对这些属性做了 transition（--ease-fluid），所以是连续形变。
   *
   * ⚠️ 为什么不用 FLIP（先量再动画 transform）：
   * FLIP 只能缩放，圆角不会跟着变，缩放过程中圆角比例会失真（胶囊的
   * 999px 圆角被压扁成椭圆）。改真实尺寸 + 圆角才能保持形态正确。
   * 代价是触发布局，但这是一次性动画（不是滚动帧），可以接受。
   */
  function initMorph() {
    if (reduced()) return;

    const trigger = $('.morph-trigger');
    if (!trigger) return;

    const backdrop = $('.morph-backdrop');
    const panel = $('.morph-panel', trigger);
    let open = false;

    const openPanel = () => {
      if (open) return;
      open = true;

      // 目标尺寸：手机上接近全屏宽，桌面上固定 380px
      const isNarrow = window.innerWidth < 640;
      const w = isNarrow ? window.innerWidth - 32 : 380;
      const h = Math.min(isNarrow ? 560 : 520, window.innerHeight - 120);
      const x = isNarrow ? 16 : (window.innerWidth - w) / 2;
      const y = isNarrow ? 24 : Math.max(40, (window.innerHeight - h) / 2);

      trigger.style.setProperty('--morph-w', w + 'px');
      trigger.style.setProperty('--morph-h', h + 'px');
      trigger.style.setProperty('--morph-x', x + 'px');
      trigger.style.setProperty('--morph-y', y + 'px');
      trigger.style.setProperty('--morph-radius', isNarrow ? '16px' : 'var(--r-card)');
      trigger.classList.add('is-open');
      if (backdrop) backdrop.classList.add('is-open');

      // 展开后把焦点移进面板（无障碍）
      if (panel) {
        panel.setAttribute('tabindex', '-1');
        setTimeout(() => panel.focus({ preventScroll: true }), 420);
      }
    };

    const closePanel = () => {
      if (!open) return;
      open = false;
      trigger.classList.remove('is-open');
      if (backdrop) backdrop.classList.remove('is-open');
      // 清掉内联尺寸，让元素回到胶囊态（靠 CSS 默认值）
      ['--morph-w', '--morph-h', '--morph-x', '--morph-y', '--morph-radius']
        .forEach((k) => trigger.style.removeProperty(k));
    };

    trigger.addEventListener('click', (e) => {
      // 展开后触发器本身 pointer-events:none，点不到；
      // 这里的 click 只在胶囊态触发
      if (!open) { e.preventDefault(); openPanel(); }
    });

    if (backdrop) backdrop.addEventListener('click', closePanel);
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && open) closePanel();
    });
  }

  /* ======================================================================
     3) 底部抽屉：阻尼橡皮筋 + 速度吸附
     ====================================================================== */

  /**
   * 可拖拽的底部抽屉。
   *
   * ## 三个锚点
   * - `peek`   : 只露把手 + 标题（约 140px）
   * - `half`   : 半屏（50vh）
   * - `full`   : 接近全屏（86vh，CSS 的 max-height）
   *
   * ## 松手吸附：用**速度**而不是位移
   * 用户快速一甩（即使只拖了 20px）也应该直接弹到 full ——
   * 这是所有成熟 bottom sheet 的行为。只看位移会让人觉得很「钝」。
   *
   * ## 橡皮筋
   * 拖过边界时用渐进阻尼：`overshoot = (1 - 1/(excess/120 + 1)) * 90`。
   * 拖得越远越难拖，但不会硬顶住 —— 硬顶住会让用户以为卡住了。
   */
  function initSheet() {
    if (reduced()) return;

    const sheet = $('.sheet');
    if (!sheet) return;

    const backdrop = $('.sheet-backdrop');
    const handle = $('.sheet-handle', sheet) || sheet;
    const body = $('.sheet-body', sheet);

    /* ⚠️ 锚点必须基于**抽屉自身的高度**算 translateY，不是直接写视区高度。

       抽屉是 `height: 86vh; bottom: 0`，所以：
         完全隐藏 → translateY(sheetHeight)      （整个推到屏幕外）
         full     → translateY(0)                （整块贴着底，顶部留 14vh）
         half     → 露出屏幕高度的一半
         peek     → 只露 PEEK 高

       translateY 的值 = 要藏起来的那部分像素数 = sheetHeight - 想露出的高度。

       第一版写的是 `translateY(vh()*0.5)` —— 那是「视区的一半」，
       不是「抽屉要往下挪多少」。结果 86vh 的抽屉被推下去 422px 后，
       只剩 106px 还露着，看着像 peek。 */
    const PEEK = 132;
    const vh = () => window.innerHeight;
    const sheetH = () => sheet.getBoundingClientRect().height || vh() * 0.86;

    const anchors = () => {
      const h = sheetH();
      return {
        // full：整个抽屉都在屏内，不推移
        full: 0,
        // half：抽屉上半部分露出来（露出视区高度的一半）
        half: Math.max(0, h - vh() * 0.5),
        // peek：只露 PEEK 高
        peek: Math.max(0, h - PEEK),
        // closed：整个藏到屏幕下方（多留 2px 防子像素残影）
        closed: h + 2,
      };
    };

    let startY = 0;
    let startTime = 0;
    let dragging = false;
    let current = 'peek';
    let frame = 0;
    let pendingY = 0;

    const setY = (y) => { sheet.style.transform = `translateY(${y}px)`; };

    const snapTo = (name) => {
      current = name;
      sheet.classList.remove('is-dragging');
      const a = anchors();
      setY(a[name] ?? a.closed);
      const isOpen = name !== 'closed';
      sheet.classList.toggle('is-open', isOpen);
      if (backdrop) backdrop.classList.toggle('is-open', isOpen);
    };

    /** 橡皮筋：超过边界后阻力递增 */
    const rubber = (excess) => (1 - 1 / (Math.abs(excess) / 120 + 1)) * 90 * Math.sign(excess);

    const onDown = (e) => {
      // 手指在 body 里且 body 已经滚到顶部时，才允许下拉关闭。
      // 否则会和 body 的内部滚动打架。
      if (body && body.scrollTop > 4 && handle === sheet) return;
      dragging = true;
      startY = e.clientY;
      startTime = performance.now();
      sheet.classList.add('is-dragging');
      sheet.setPointerCapture?.(e.pointerId);
    };

    const onMove = (e) => {
      if (!dragging) return;
      pendingY = e.clientY;
      if (!frame) {
        frame = raf(() => {
          frame = 0;
          const a = anchors();
          const base = a[current] ?? a.peek;
          let y = base + (pendingY - startY);

          // 橡皮筋：超出 [full, peek] 范围时加阻尼
          if (y < a.full) y = a.full + rubber(y - a.full);
          if (y > a.peek) y = a.peek + rubber(y - a.peek);

          setY(y);
        });
      }
    };

    const onUp = (e) => {
      if (!dragging) return;
      dragging = false;
      if (frame) { cancelAnimationFrame(frame); frame = 0; }

      const a = anchors();
      const dy = e.clientY - startY;
      const dt = Math.max(1, performance.now() - startTime);
      const velocity = dy / dt;          // px/ms，正数向下

      // 速度阈值：0.55 px/ms ≈ 550 px/s，这是「甩」和「拖」的分界
      const FLICK = 0.55;
      const y = a[current] + dy;

      if (velocity > FLICK) {
        // 向下甩：本来就在 peek → 彻底关闭；否则退到 peek
        snapTo(current === 'peek' ? 'closed' : 'peek');
        return;
      }
      if (velocity < -FLICK) {
        // 向上甩：half → full；其他 → half
        snapTo(current === 'half' ? 'full' : 'half');
        return;
      }

      // 慢速：按位置找最近锚点
      const candidates = [
        { name: 'full', y: a.full },
        { name: 'half', y: a.half },
        { name: 'peek', y: a.peek },
      ];
      let best = candidates[0];
      let bestDist = Infinity;
      candidates.forEach((c) => {
        const d = Math.abs(y - c.y);
        if (d < bestDist) { bestDist = d; best = c; }
      });
      snapTo(best.name);
    };

    handle.addEventListener('pointerdown', onDown, { passive: true });
    handle.addEventListener('pointermove', onMove, { passive: true });
    handle.addEventListener('pointerup', onUp, { passive: true });
    handle.addEventListener('pointercancel', onUp, { passive: true });

    if (backdrop) backdrop.addEventListener('click', () => {
      sheet.classList.remove('is-open');
      if (backdrop) backdrop.classList.remove('is-open');
    });

    // 启动按钮：点开抽屉到 **full** 锚点。
    // ⚠️ 原来是 'half'（半屏 50vh）—— 抽屉里有 1 段说明 + 6 个工具项，
    // 半屏放不下，实测「打开学习工具抽屉，显示不全被挡住了」。
    // 打开时应该一次给足空间（full = 86vh），需要收的话用户往下拖。
    const launcher = $('#sheet-launcher');
    if (launcher) {
      launcher.addEventListener('click', () => {
        snapTo('full');
      });
    }

    // 初始：彻底隐藏
    setY(anchors().closed);
  }

  /* ======================================================================
     4) 折线图：磁吸 + 滚动计数器
     ====================================================================== */

  /**
   * 折线图交互。
   *
   * ## 磁吸为什么用 scroll-snap 而不是 JS
   * JS 算吸附位置会和浏览器的惯性滚动打架（你设 scrollLeft 时用户还在滑），
   * 结果是「吸附」和「惯性」互相覆盖，表现为抖。
   * 用 CSS `scroll-snap-type: x proximity` + 每个点的 `scroll-snap-align: center`，
   * 浏览器原生处理，跟手且不冲突。proximity 而非 mandatory —— mandatory 会
   * 让用户稍微一滑就被强行吸走，很烦。
   *
   * ## 计数器为什么用 DOM 而不是改 textContent
   * 改 textContent 是**跳变**（3 → 5，中间没有 4）。
   * 每位数字竖排 0-9，translateY 滚过去，才是「滚动计数器」。
   */
  function initChart() {
    const wrap = $('.chart-wrap');
    if (!wrap) return;

    const scroll = $('.chart-scroll', wrap);
    const canvas = $('.chart-canvas', wrap);
    const tip = $('.chart-tip', wrap);
    const guide = $('.chart-guide', wrap);
    // ⚠️ 计数器只挂在 .odo-digits 上，不挂在 .chart-value。
    // 后者的 innerHTML 里还有 .chart-value-month / .chart-value-unit 两个
    // 静态外壳，清空会把它们一起删掉 —— 月份标签和单位就永久消失了。
    const valueEl = $('.odo-digits', wrap);
    const points = $$('.chart-point', wrap);
    if (!scroll || !canvas || !points.length) return;

    /* ⚠️ 从 <script type="application/json"> 读，不读 data-* 属性。
       原因见 checkin.html 里的注释：JSON 的双引号会提前终结 HTML 属性，
       `dataset.points` 只拿到 `[{"`，JSON.parse 直接抛错。
       script 标签内容不参与属性解析。 */
    const dataEl = document.querySelector('.chart-data');
    let data = [];
    try {
      data = JSON.parse(dataEl ? dataEl.textContent : '[]');
    } catch (err) {
      console.warn('[motion] 图表数据解析失败', err);
      return;
    }
    if (!data.length) return;

    /* ---- 滚动计数器 ---- */
    const digits = [];
    if (valueEl) {
      /* ⚠️ 位数按**最大值**定，不是第一个值。
         如果按第一个值（比如年初 0 → 1 位），后面滚到 1310 分钟时
         就放不下 4 位，数字会被截断成 "310"。
         反过来按最大值定，小数字左侧补 0（"0045"）——
         补零比截断好，至少能看出量级。 */
      const maxVal = Math.max(...data.map((d) => Number(d.value) || 0));
      const raw = String(maxVal || 0);
      valueEl.innerHTML = '';
      for (const ch of raw) {
        if (ch >= '0' && ch <= '9') {
          const d = document.createElement('span');
          d.className = 'odo-digit';
          const inner = document.createElement('span');
          for (let i = 0; i < 10; i++) {
            const n = document.createElement('i');
            n.textContent = String(i);
            inner.appendChild(n);
          }
          d.appendChild(inner);
          valueEl.appendChild(d);
          /* 存**两层**：`inner` 用来做 translateY 滚动，
             `d`（外层 .odo-digit）用来设 opacity。
             ⚠️ 第一版只 push 了 `inner`，导致后面想设 `opacity`
             时设在了内层 —— 内层是那个 10 倍高的滚动列，
             给它设 opacity 会让**整列**变淡，而不是只淡掉前导零。
             而且 `getComputedStyle` 查外层的 opacity 全是空，
             表现为「前导零淡化完全不生效」。 */
          digits.push({ scroll: inner, wrap: d });
        } else {
          const s = document.createElement('span');
          s.className = 'odo-sep';
          s.textContent = ch;
          s.style.cssText = 'height:34px;line-height:34px;display:inline-block';
          valueEl.appendChild(s);
        }
      }
    }

    /** 把数字滚动到目标值（每位独立滚）。
     *
     * ⚠️ 月份标签也在这里改，但**不能直接读 `activeIdx`** ——
     * 那个变量在下面才声明（`let activeIdx = -1`），
     * 在它上面引用会命中 TDZ（暂时性死区），抛
     * `ReferenceError: Cannot access 'activeIdx' before initialization`。
     * 而且函数体虽然事后才执行，但 let 的作用域判定是静态的 ——
     * 所以这里改由调用方传 idx。
     *
     * ⚠️ 前导零要**淡化**，不能直接隐藏。
     * 真机实测：直接 `padStart` 补零会显示成「0900 分钟」，
     * 用户看到的就是个错值。但不补零又不行 —— 位数一变，
     * 数字的宽度跟着变，计数器和右侧的「10月」会左右抖。
     * 解法是保留位数（宽度稳定），但把不起作用的前导零调成半透明，
     * 视觉上等于不显示，布局上还在。 */
    const setValue = (num, idx = 0) => {
      if (!digits.length) return;
      const s = String(Math.round(num)).padStart(digits.length, '0');
      // 第一个非零位的位置；全是 0 时保留最后一位（否则整个数字消失）
      const firstSig = Math.max(0, s.search(/[1-9]/));
      digits.forEach((el, i) => {
        const d = Number(s[s.length - digits.length + i] ?? 0);
        // el.scroll 是内层（做滚动），el.wrap 是外层（做透明度）
        el.scroll.style.transform = `translateY(${-d * 34}px)`;
        /* 前导零淡到**几乎不可见**。
           ⚠️ 第一版用 0.18 —— 真机上还是能看出一个灰影（「0900」里的那个 0），
           用户仍会读成错值。降到 0.05：只剩一点点宽度占位，肉眼等于没有。
           为什么不干脆 `display:none`：那会改变宽度，计数器会左右抖。 */
        el.wrap.style.opacity = (i < firstSig && s.length > 1) ? '0.05' : '1';
      });
      // 月份标签跟着换
      const lbl = document.querySelector('.chart-value-month');
      if (lbl) lbl.textContent = data[idx]?.label || '';
    };

    /* ---- 选中某个点 ---- */
    let activeIdx = -1;

    const activate = (idx, scrollIt) => {
      if (idx === activeIdx) return;
      activeIdx = idx;
      const d = data[idx];
      const p = points[idx];

      points.forEach((el, i) => el.classList.toggle('is-active', i === idx));

      if (tip) {
        tip.textContent = `${d.label} · ${d.value}${d.unit || ''}`;
        tip.style.left = p.style.left;
        tip.style.top = p.style.top;
        tip.classList.add('is-shown');
      }
      if (guide) {
        guide.style.left = p.style.left;
        guide.classList.add('is-shown');
      }
      setValue(d.value, idx);

      if (scrollIt) {
        // 让点居中。scroll-snap 会自动微调，这里只做粗定位
        const target = p.offsetLeft - scroll.clientWidth / 2 + 14;
        scroll.scrollTo({ left: target, behavior: 'smooth' });
      }
    };

    points.forEach((p, i) => {
      p.addEventListener('click', () => activate(i, true));
      p.addEventListener('pointerenter', () => { if (!isTouch()) activate(i, false); }, { passive: true });
    });

    /* ---- 滚动时找最近的点（粗定位，磁吸交给 scroll-snap）---- */
    let scrollFrame = 0;
    scroll.addEventListener('scroll', () => {
      if (scrollFrame) return;
      scrollFrame = raf(() => {
        scrollFrame = 0;
        const mid = scroll.scrollLeft + scroll.clientWidth / 2;
        let best = 0;
        let bestDist = Infinity;
        points.forEach((p, i) => {
          const d = Math.abs(p.offsetLeft + 14 - mid);
          if (d < bestDist) { bestDist = d; best = i; }
        });
        activate(best, false);
      });
    }, { passive: true });

    /* 初始化必须**分两步**，且两步都要在布局稳定后。

       ⚠️ 实测踩到的坑：只调用一次 `scrollLeft = scrollWidth` + `activate(last)`，
       结果选中项经常错到中间某个月（真机上停在 4 月）。
       原因是 `scroll` 事件是**异步**派发的 —— 我们设 scrollLeft 后，
       浏览器的 scroll 回调还没跑；紧接着 `activate(last)` 把选中项设成最后一个月，
       然后 scroll 回调才执行，里面的「找最近点」按**当时的 scrollLeft**
       （还在中间）重新算了一遍，把选中项覆盖了。

       解法：设完 scrollLeft 等一个宏任务，**再** activate。
       这样 scroll 回调先跑完（把选中项设成它认为的位置），
       我们再用正确的 scrollLeft 覆盖它，之后不再有 scroll 事件。

       另外 `activate` 前有 `if (idx === activeIdx) return` 早退 ——
       第一次调用时 activeIdx 是 -1，会被跳过，所以必须确保这里真的执行。 */
    scroll.scrollLeft = scroll.scrollWidth;
    setTimeout(() => {
      scroll.scrollLeft = scroll.scrollWidth;
      setTimeout(() => {
        activate(data.length - 1, false);
      }, 0);
    }, 0);
  }

  /* ======================================================================
     5) 列表交错入场
     ====================================================================== */

  /**
   * 给列表加交错入场。
   *
   * 用 CSS 变量 --i 控制延迟，CSS 里的
   * `animation-delay: calc(var(--i) * 46ms)` 生效。
   *
   * 入场完成后加 .is-in 撤掉 will-change —— 长期挂着会占显存。
   */
  function initCascade() {
    if (reduced()) return;

    const lists = $$('.stagger');
    if (!lists.length) return;

    lists.forEach((list) => {
      const items = Array.from(list.children);
      items.forEach((el, i) => el.style.setProperty('--i', String(i)));

      // 入场结束后撤 will-change
      const total = items.length * 46 + 520;
      setTimeout(() => {
        items.forEach((el) => el.classList.add('is-in'));
      }, total);
    });
  }

  /* ======================================================================
     6) 共享元素转场
     ====================================================================== */

  /**
   * 卡片 → 详情页的共享元素转场。
   *
   * ## 原理
   * 1. 点击卡片时，量出它的 rect
   * 2. 在 body 上盖一个「幽灵」div，放在卡片位置
   * 3. 跳转前把幽灵动画到目标位置（详情页容器的 rect）
   * 4. 同时整页背景做一次轻微缩放，掩盖跳转的「跳」感
   *
   * ⚠️ 跨页面转场没法真正连续（新页面要重新加载），
   * 所以做的是「视觉连续」：旧页面淡出 + 幽灵放大 → 新页面从幽灵位置淡入。
   * 新页面用 `sessionStorage` 里存的 rect 做入场起点。
   */
  const SE_KEY = 'pylearn:se';

  function initSharedElement() {
    if (reduced()) return;

    // ── 入场：新页面从幽灵位置展开 ──
    let saved = null;
    try { saved = JSON.parse(sessionStorage.getItem(SE_KEY) || 'null'); } catch (_) {}
    if (saved && saved.to) {
      const target = $(saved.selector);
      if (target) {
        const to = target.getBoundingClientRect();
        const ghost = document.createElement('div');
        ghost.className = 'se-ghost';
        ghost.style.cssText = `left:${saved.from.x}px;top:${saved.from.y}px;` +
          `width:${saved.from.w}px;height:${saved.from.h}px;opacity:0;` +
          `border-radius:${saved.radius || 'var(--r-card)'};`;
        document.body.appendChild(ghost);

        const bg = document.createElement('div');
        bg.className = 'se-bg';
        bg.style.setProperty('--se-origin',
          `${saved.from.x + saved.from.w / 2}px ${saved.from.y + saved.from.h / 2}px`);
        bg.style.opacity = '0';
        document.body.appendChild(bg);

        document.documentElement.classList.add('se-active');
        target.style.opacity = '0';

        raf(() => {
          ghost.style.transform =
            `translate(${to.x - saved.from.x}px, ${to.y - saved.from.y}px) ` +
            `scale(${to.width / saved.from.w}, ${to.height / saved.from.h})`;
          ghost.style.borderRadius = '0';
          ghost.style.opacity = '1';
          bg.style.opacity = '1';
          bg.style.transform = 'scale(1.06)';

          setTimeout(() => {
            ghost.style.opacity = '0';
            target.style.opacity = '';
            bg.style.opacity = '0';
            bg.style.transform = 'none';
            document.documentElement.classList.remove('se-active');
            setTimeout(() => { ghost.remove(); bg.remove(); }, 400);
          }, 340);
        });
      }
      sessionStorage.removeItem(SE_KEY);
    }

    // ── 出场：点卡片时记录起点 ──
    const cards = $$('[data-se]');
    cards.forEach((card) => {
      card.addEventListener('click', (e) => {
        // 只处理同站跳转（链接）
        const a = card.closest('a') || (card.tagName === 'A' ? card : null);
        if (!a) return;
        const href = a.getAttribute('href');
        if (!href || href.startsWith('http') || href.startsWith('#')) return;

        const r = card.getBoundingClientRect();
        const sel = card.dataset.se || '';
        try {
          sessionStorage.setItem(SE_KEY, JSON.stringify({
            from: { x: r.x, y: r.y, w: r.width, h: r.height },
            selector: sel,
            radius: getComputedStyle(card).borderRadius,
          }));
        } catch (_) { /* 隐私模式下 sessionStorage 可能不可用 */ }
      }, { passive: true });
    });
  }

  /* ======================================================================
     7) 液态玻璃栏：边缘高光随滚动位移 + 文字色自适应
     ====================================================================== */

  /**
   * 顶栏的两个效果：
   * 1. 边缘高光位置随滚动平移（模拟折射位移）
   * 2. 采样顶栏**下方**内容的平均亮度，亮背景上把文字压暗
   *
   * ## 亮度采样为什么用 canvas
   * 不能用 getComputedStyle —— 那只拿到颜色值，拿不到「实际显示亮度」
   * （背景图、渐变、图片都算不进去）。
   * 用 canvas 画一小块（1x1 或 4x4）然后读像素，是浏览器里唯一可靠的办法。
   *
   * ⚠️ 但 `html2canvas` 那种全屏截图太贵。这里只在**顶栏正下方 8px 的
   * 一条窄带**上采样，而且**只在滚动停止后**采样（不是每帧）。
   */
  function initLiquidBar() {
    const bar = $('.topbar');
    if (!bar) return;

    /* ---- 高光随滚动位移 ---- */
    let ticking = false;
    const onScroll = () => {
      if (ticking) return;
      ticking = true;
      raf(() => {
        ticking = false;
        const y = window.scrollY || document.documentElement.scrollTop;
        // 0~100% 映射到 15%~85%，不要跑到边缘外
        const pct = 15 + ((y * 0.35) % 70);
        bar.style.setProperty('--glint-x', pct.toFixed(1) + '%');
      });
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();

    /* ---- 亮度自适应（只在滚动停止后采样）---- */
    if (reduced()) return;

    let stopTimer = 0;
    const sample = () => {
      // 取顶栏下方 12px 处的一条 1x1 像素
      // 用 elementFromPoint 找到那块内容，再取它的背景色近似
      // （真正的截图像素读取需要 canvas + CORS，这里用计算样式近似，
      //  成本低且对纯色/渐变背景足够准确）
      const y = bar.getBoundingClientRect().bottom + 6;
      const el = document.elementFromPoint(window.innerWidth / 2, y);
      if (!el) return;

      // 往上找最近的有背景色的祖先
      let node = el;
      let bg = 'transparent';
      for (let i = 0; i < 6 && node; i++) {
        const c = getComputedStyle(node).backgroundColor;
        if (c && c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent') { bg = c; break; }
        node = node.parentElement;
      }
      if (bg === 'transparent') return;

      const m = bg.match(/rgba?\(([^)]+)\)/);
      if (!m) return;
      const [r, g, b] = m[1].split(',').map((v) => parseFloat(v));
      // 相对亮度（sRGB → 线性 → 加权）。0.179 是 WCAG 的阈值
      const lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
      bar.classList.toggle('is-on-light', lum > 0.62);
    };

    window.addEventListener('scroll', () => {
      clearTimeout(stopTimer);
      stopTimer = setTimeout(sample, 160);   // 滚动停 160ms 后才采样
    }, { passive: true });

    sample();
  }

  /* ======================================================================
     8) 封面取色光晕
     ====================================================================== */

  /**
   * 从封面图提取主色，铺到环境光晕上，切图时色值连续插值。
   *
   * ## 取色
   * 用 canvas 降采样到 1x1（`drawImage` 到 1x1 画布）——
   * 浏览器会做平均，得到的就是「视觉主色」。比 k-means 快几个数量级，
   * 而且对「提取氛围色」这个用途更合适（k-means 会挑出最饱和的色，
   * 往往是一小块高亮，不是整体氛围）。
   *
   * ⚠️ 跨域图片会污染 canvas（`getImageData` 抛 SecurityError）。
   * 我们的图都是同源（/notes-assets/...），但要 try/catch 兜底。
   *
   * ## 连续插值
   * CSS 的 `@property --glow-a { syntax: "<color>" }` 让颜色成为可插值属性，
   * `transition: --glow-a 700ms` 会自动做 RGB 插值 ——
   * 不需要 JS 逐帧算颜色。
   */
  function initCoverGlow() {
    if (reduced()) return;

    const covers = $$('.cover');
    if (!covers.length) return;

    /** 取平均色，返回 [r,g,b] */
    const averageColor = (img) => {
      try {
        const c = document.createElement('canvas');
        c.width = 1; c.height = 1;
        const ctx = c.getContext('2d', { willReadFrequently: true });
        ctx.drawImage(img, 0, 0, 1, 1);
        const d = ctx.getImageData(0, 0, 1, 1).data;
        return [d[0], d[1], d[2]];
      } catch (_) {
        return null;   // 跨域污染 / 图片未加载
      }
    };

    /** RGB → 补色（色相 +180°），用作第二层光晕 */
    const complement = ([r, g, b]) => [255 - r, 255 - g, 255 - b];

    const apply = (cover, img) => {
      const c = averageColor(img);
      if (!c) return;
      const [r, g, b] = c;
      const [cr, cg, cb] = complement(c);
      cover.style.setProperty('--glow-a', `rgb(${r},${g},${b})`);
      cover.style.setProperty('--glow-b', `rgb(${cr},${cg},${cb})`);
    };

    covers.forEach((cover) => {
      const img = $('img', cover);
      if (!img) return;
      if (img.complete && img.naturalWidth) apply(cover, img);
      else img.addEventListener('load', () => apply(cover, img), { once: true });

      // 换图（src 变化）时重新取色
      const mo = new MutationObserver(() => {
        if (img.complete && img.naturalWidth) apply(cover, img);
      });
      mo.observe(img, { attributes: true, attributeFilter: ['src'] });
    });
  }

  /* ======================================================================
     9) 景深分层滚动
     ====================================================================== */

  /**
   * 三层景深。每层速度不同（--depth 0/1/2），模糊和亮度由滚动进度驱动。
   *
   * ⚠️ 只在元素**接近视区边缘**时才加模糊。全程模糊会让中间内容也糊，
   * 而且 filter 每帧改会触发重绘 —— 只在边缘加，成本可控。
   */
  function initDepth() {
    if (reduced()) return;

    const layers = $$('.depth-layer');
    if (!layers.length) return;

    let frame = 0;

    const update = () => {
      frame = 0;
      const vh = window.innerHeight;
      layers.forEach((el) => {
        const r = el.getBoundingClientRect();
        // 元素中心相对视区中心的归一化距离（-1 ~ 1）
        const center = r.top + r.height / 2;
        const t = clamp((center - vh / 2) / (vh / 2), -1, 1);

        // 滚动进度 → 位移由 CSS 用 --depth 算，这里只给全局进度
        el.style.setProperty('--scroll-progress',
          ((window.scrollY || 0) / Math.max(1, document.body.scrollHeight - vh)).toFixed(4));

        /* 越靠边缘越模糊、越暗。用 t² 让中间区域几乎不受影响。
           ⚠️ blur 上限 1.4px、dim 上限 0.12 —— 这两个数字是被真机打回来的：
           第一版用 3.2px / 0.22，实测「页面下半屏突然花了，文字全部不可读」，
           因为 filter 作用在**整个 section** 上（含所有文字），
           不是只作用于背景。景深在这里只能做「暗示」，做不到「虚化背景」。
           如果确实需要强景深，正确做法是给背景层单独一个元素加滤镜，
           而不是给内容容器加。 */
        const edge = Math.abs(t);
        const blur = edge > 0.78 ? ((edge - 0.78) / 0.22) * 1.4 : 0;
        const dim = edge > 0.78 ? ((edge - 0.78) / 0.22) * 0.12 : 0;
        el.style.setProperty('--blur-px', blur.toFixed(2));
        el.style.setProperty('--dim', dim.toFixed(3));
      });
    };

    const onScroll = () => {
      if (frame) return;
      frame = raf(update);
    };

    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll, { passive: true });
    update();
  }

  /* ======================================================================
     10) 圆柱卷收列表
     ====================================================================== */

  /**
   * 列表项按「到视区中心的距离」做圆柱形变。
   *
   * 圆柱的几何：把列表想成一个竖直圆柱的侧面，
   * 视区中心正对圆柱正面（旋转 0°、scale 1），
   * 越靠上下边缘越转到侧面（rotateY 越大、scale 越小、越暗）。
   *
   * ⚠️ 这里用 rotateY 而不是 rotateX —— 因为列表是竖直排列的，
   * 用 rotateX 会让项「前后翻」，看起来像翻书而不是卷在圆柱上。
   * rotateY 让左右边缘朝内转，配合 scale 才有「圆柱侧面」的体积感。
   *
   * 两侧渐隐：opacity 和 brightness 都随 |t| 递减。
   */
  function initCylinder() {
    if (reduced()) return;

    const lists = $$('.cylinder-list');
    if (!lists.length) return;

    /* ⚠️ 这三个上限是**可调不可大**的，全部被真机打回过：
       旋转 34° / 缩放 0.86 / 渐隐 0.72 时，实测「上下项几乎看不见，
       而且旋转让文字倾斜到难以辨认」。
       圆柱卷收的目的是「提示列表还在延伸」，不是把边缘内容藏起来 ——
       用户真的要读边缘那一项时，它必须还是可读的。
       现在的值（20° / 0.9 / 0.34）在保留体积感的前提下不牺牲可读性。 */
    const MAX_ROT = 20;      // 最大旋转角（度）。45° 会看到卡片背面
    const MIN_SCALE = 0.9;   // 最小缩放
    const MAX_DIM = 0.34;    // 最大渐隐（opacity 最低值）

    let frame = 0;

    const update = () => {
      frame = 0;
      const vh = window.innerHeight;

      lists.forEach((list) => {
        const items = Array.from(list.children);
        if (!items.length) return;

        // 列表自己的中心，作为「圆柱正面」
        const lr = list.getBoundingClientRect();
        const listCenter = lr.top + lr.height / 2;

        items.forEach((el) => {
          const r = el.getBoundingClientRect();
          const c = r.top + r.height / 2;
          // 归一化：-1（列表顶部）~ 1（列表底部）
          const t = clamp((c - listCenter) / Math.max(1, lr.height / 2), -1, 1);
          const a = Math.abs(t);

          // 旋转：顶部项向左转（正），底部项向右转（负）
          const rot = -t * MAX_ROT;
          // 缩放：越靠边越小
          const scale = lerp(1, MIN_SCALE, a * a);
          // 渐隐：越靠边越淡
          const dim = a * a * MAX_DIM;

          el.style.setProperty('--cy-rot', rot.toFixed(2));
          el.style.setProperty('--cy-scale', scale.toFixed(3));
          el.style.setProperty('--cy-dim', dim.toFixed(3));
          el.classList.toggle('is-edge', a > 0.62);

          // 顺便把「视区中心」也考虑进去：列表整体在屏幕上半时，
          // 视觉中心要上移 —— 用视区中心做二次修正
          const vc = clamp((c - vh / 2) / (vh / 2), -1, 1);
          if (Math.abs(vc) > 0.75) {
            el.style.setProperty('--cy-dim',
              Math.min(1, dim + (Math.abs(vc) - 0.75) * 0.9).toFixed(3));
          }
        });
      });
    };

    const onScroll = () => {
      if (frame) return;
      frame = raf(update);
    };

    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll, { passive: true });
    update();
  }

  /* ======================================================================
     11) 液滴粘连拖拽
     ====================================================================== */

  /**
   * 拖拽时在原位和元素之间生成液态连接桥。
   *
   * ## 桥的几何
   * 两个圆（源和拖拽物）之间连一条「颈」。
   * 颈的宽度随距离变细：`w = max(2, 26 * (1 - d/320))`。
   * 用 SVG path 画：两条贝塞尔曲线 + 两端的弧，形成「哑铃」形。
   *
   * ## 断开
   * 距离超过 320px 时断开。断开瞬间：
   * - 桥消失
   * - 两端各做一个「回弹成圆」的动画（CSS 的 snap-back）
   *
   * ⚠️ 为什么不用 canvas：SVG path 的 `d` 属性可以每帧改，
   * 而且不需要处理 DPR 缩放。canvas 要自己算 devicePixelRatio。
   */
  function initLiquidDrag() {
    if (reduced()) return;

    const sources = $$('[data-drag]');
    if (!sources.length) return;

    const SVG_NS = 'http://www.w3.org/2000/svg';
    let svg = null;
    let path = null;

    const ensureSvg = () => {
      if (svg) return;
      svg = document.createElementNS(SVG_NS, 'svg');
      svg.setAttribute('class', 'liquid-bridge');
      /* ⚠️ 必须显式设 viewBox 和宽高 —— 不设置的 SVG 默认 300×150
         （CSS 规范里的替换元素默认尺寸）。
         实测后果：`inset: 0` 让 SVG 铺满屏幕，但内部坐标系还是 300×150，
         我画的坐标（屏宽 390、屏高 844）全部落在坐标系外，
         **只有路径在 300×150 内的一小块能露出来** ——
         表现为「桥只有一个模糊的圆斑，看不到哑铃形状」。
         `width="100%" height="100%"` + 无 viewBox 时用户坐标 == CSS 像素，
         这才是我们要的（1:1 映射）。 */
      svg.setAttribute('width', '100%');
      svg.setAttribute('height', '100%');
      path = document.createElementNS(SVG_NS, 'path');
      svg.appendChild(path);
      document.body.appendChild(svg);
    };

    const BREAK_DIST = 220;

    sources.forEach((src) => {
      let ghost = null;
      let startX = 0, startY = 0;
      let dragging = false;
      let moved = false;          // 是否真的拖过（区别于点击）
      let frame = 0;
      let last = { x: 0, y: 0 };

      /** 画桥。a 是源中心，b 是拖拽物中心 */
      const drawBridge = (ax, ay, bx, by, r) => {
        ensureSvg();
        const dx = bx - ax;
        const dy = by - ay;
        const dist = Math.hypot(dx, dy);
        if (dist < 1) { path.setAttribute('d', ''); return; }

        /* 颈宽：越远越细。
           ⚠️ 系数 0.7 太大 —— 它让颈宽几乎等于端半径（28×2×0.7 = 39px），
           实测画出来是一条「等宽的斜飘带」，完全没有收腰。
           改成 0.42，并且取 min 限制：颈宽最多是端半径的 75%，
           这样「两端粗、中间细」的对比才成立。
           距离越远颈越细（线性衰减到 2px 下限），
           到 BREAK_DIST 时彻底断开。 */
        const neck = Math.max(2, Math.min(r * 0.55, r * 2 * (1 - dist / BREAK_DIST) * 0.42));
        // 垂直方向的单位向量（用来偏移出颈的两侧）
        const nx = -dy / dist;
        const ny = dx / dist;

        /* 两端各留一点半径。
           ⚠️ 这个系数不能大。它跟调用方算的「边缘交点」是**叠加**的：
           调用方已经把起点挪到卡片边缘了，这里再往内收 `r*0.55`，
           等于又多缩了 15px，位移小时桥会被缩成一小段。
           改成 `r*0.15`（只收一点点，避免端盖和卡片圆角打架）就够。 */
        const a2x = ax + (dx / dist) * r * 0.15;
        const a2y = ay + (dy / dist) * r * 0.15;
        const b2x = bx - (dx / dist) * r * 0.15;
        const b2y = by - (dy / dist) * r * 0.15;

        /* ⚠️ 哑铃形状的关键：**两端宽、中间窄**。
           第一版把控制点都放在同一条偏移线上（都用 `neck`），
           结果是两端也被收窄了 —— 实测看起来像「一个球带两个尖角」，
           不是哑铃。
           正确做法：控制点的偏移量在两端取「端半径」，在中间取「颈半径」，
           形成从 `r*0.72` → `neck` → `r*0.72` 的收腰曲线。 */
        const endHalf = r * 0.72;          // 两端半宽
        const c1x = lerp(a2x, b2x, 0.26) + nx * endHalf;
        const c1y = lerp(a2y, b2y, 0.26) + ny * endHalf;
        const c2x = lerp(a2x, b2x, 0.74) + nx * endHalf;
        const c2y = lerp(a2y, b2y, 0.74) + ny * endHalf;
        const c3x = lerp(a2x, b2x, 0.74) - nx * endHalf;
        const c3y = lerp(a2y, b2y, 0.74) - ny * endHalf;
        const c4x = lerp(a2x, b2x, 0.26) - nx * endHalf;
        const c4y = lerp(a2y, b2y, 0.26) - ny * endHalf;

        path.setAttribute('d',
          `M ${a2x + nx * r * 0.85} ${a2y + ny * r * 0.85} ` +
          `C ${c1x} ${c1y}, ${c2x} ${c2y}, ${b2x + nx * r * 0.85} ${b2y + ny * r * 0.85} ` +
          `A ${r * 0.85} ${r * 0.85} 0 0 1 ${b2x - nx * r * 0.85} ${b2y - ny * r * 0.85} ` +
          `C ${c3x} ${c3y}, ${c4x} ${c4y}, ${a2x - nx * r * 0.85} ${a2y - ny * r * 0.85} ` +
          `A ${r * 0.85} ${r * 0.85} 0 0 1 ${a2x + nx * r * 0.85} ${a2y + ny * r * 0.85} Z`
        );
      };

      const onDown = (e) => {
        if (e.button !== undefined && e.button !== 0) return;

        /* ⚠️ 先清掉上一次残留的状态。
           手指按下 → 页面滚动/被系统打断时，`pointerup` 可能永远不来，
           `frame` 就永久卡在非 0，后续所有 pointermove 都在
           `if (frame) return` 处返回 —— 表现为「第一次拖能用，
           之后就再也拖不动，也没有液态桥」。
           每次按下都重置，保证不会带着脏状态进入新一轮。 */
        if (frame) { cancelAnimationFrame(frame); frame = 0; }
        if (ghost) { ghost.remove(); ghost = null; }
        dragging = false;

        const r = src.getBoundingClientRect();
        startX = e.clientX; startY = e.clientY;
        last = { x: e.clientX, y: e.clientY };
        // ⚠️ 这里**不调用 preventDefault**。
        // 元素同时是链接（`<a href>`），在 pointerdown 就 preventDefault
        // 会让 click 永远不触发 —— 表现为「卡片点不动了，只有拖动有用」。
        // 真正的阻止放在 onMove 里、且只在位移超过阈值后做。

        moved = false;

        ghost = document.createElement('div');
        ghost.className = 'drag-ghost';
        ghost.style.cssText =
          `left:${r.x}px;top:${r.y}px;width:${r.width}px;height:${r.height}px;` +
          `border-radius:${getComputedStyle(src).borderRadius};`;
        ghost.innerHTML = src.innerHTML;
        document.body.appendChild(ghost);

        src.classList.add('is-dragging');
        dragging = true;

        /* ⚠️ setPointerCapture 必须 try/catch。
           对**合成事件**（测试里 dispatchEvent 造的 PointerEvent，
           或系统取消后残留的 pointerId）调用会抛 NotFoundError：
           `No active pointer with the given id is found`。
           这行在 onDown 末尾，一抛就把整个 handler 打断 ——
           `dragging` 是 true 了，但 `ghost` 刚建好就没人管，
           后续 pointermove 全在 `if (!ghost) return` 处返回，
           表现是「手指按下了、幽灵出现了、但拖不动也没有液态桥」。 */
        try {
          src.setPointerCapture?.(e.pointerId);
        } catch (_) { /* 合成事件/已失效的 pointerId，忽略 */ }
      };

      const onMove = (e) => {
        if (!dragging || !ghost) return;
        /* ⚠️ 只记录最新坐标，不要在这里 return。
           原来写 `if (frame) return` —— 高采样率下（触屏 pointermove 能到 120Hz）
           大部分事件会被丢掉，只有恰好落在帧间隙的那些才更新 `last`，
           拖起来一顿一顿的（用户感觉「卡」）。
           正确做法：每次事件都更新 `last`，rAF 里读**最新**的值画一帧。 */
        last = { x: e.clientX, y: e.clientY };
        if (frame) return;
        frame = raf(() => {
          frame = 0;
          const dx = last.x - startX;
          const dy = last.y - startY;
          const dist = Math.hypot(dx, dy);

          /* 位移阈值：小于 6px 当作「点击」，不进入拖拽。
             没有这个阈值，手指轻微抖动就会被判定成拖拽，
             然后 click 被吞掉 —— 用户会觉得「卡片点不动了」。 */
          if (dist < 6) return;
          moved = true;

          // 断开
          if (dist > BREAK_DIST) {
            finish(true);
            return;
          }

          ghost.style.transform = `translate(${dx}px, ${dy}px)`;

          /* ⚠️ 两个关键的几何修正（都踩过坑）：

             1. 端半径用**固定小值**（28px），不是卡片的半高。
                第一版传 `min(w,h)/2`（卡片 164px → 半径 82px），
                两端就是两个 164px 直径的圆，彼此重叠盖住大半屏幕，
                真正该看见的「收腰」完全被吞掉，实测只是「一团圆形光晕」。

             2. 桥的**起点不是卡片中心**，而是「卡片边缘朝拖拽方向的那个点」。
                卡片 358×164，中心到边缘最近只有 82px。
                第一版从中心出发，位移 100px 时桥的长度只有 18px ——
                整条桥挤在卡片内部，等于没画。
                现在先算卡片边界与「朝拖拽方向的射线」的交点，从这里出发，
                桥才真的跨在卡片外面。 */
          const r = src.getBoundingClientRect();
          const ox = r.x + r.width / 2;
          const oy = r.y + r.height / 2;
          const vx = last.x - ox;
          const vy = last.y - oy;
          const vlen = Math.hypot(vx, vy) || 1;
          // 射线与矩形边界的交点参数 t（0<t<=1 表示边在射线方向上）
          const tx = vx === 0 ? Infinity : (r.width / 2) / Math.abs(vx);
          const ty = vy === 0 ? Infinity : (r.height / 2) / Math.abs(vy);
          const tEdge = Math.min(tx, ty);
          const ex = ox + vx * tEdge;
          const ey = oy + vy * tEdge;

          // 拖拽点朝反方向也退一点，让桥的两个端点都在可见区域
          const bx2 = last.x - (vx / vlen) * 20;
          const by2 = last.y - (vy / vlen) * 20;

          drawBridge(ex, ey, bx2, by2, 28);
        });
      };

      const finish = (broken) => {
        if (frame) { cancelAnimationFrame(frame); frame = 0; }
        dragging = false;

        if (ghost) {
          if (broken) {
            ghost.classList.add('is-snapping');
            src.classList.add('is-snapping');
            setTimeout(() => {
              ghost?.remove();
              src.classList.remove('is-snapping', 'is-dragging');
              if (path) path.setAttribute('d', '');
            }, 400);
          } else {
            ghost.remove();
            src.classList.remove('is-dragging');
            if (path) path.setAttribute('d', '');
          }
          ghost = null;
        } else {
          /* 兜底：ghost 不存在时也要清干净状态。
             原来这里什么都不做 —— 如果 pointerup 在 ghost 创建前到达
             （快速点击、或 onDown 中途异常），`is-dragging` 的虚线框
             会永久留在卡片上，桥也不会清。 */
          src.classList.remove('is-dragging', 'is-snapping');
          if (path) path.setAttribute('d', '');
        }
        /* ⚠️ 这里**不能**重置 `moved`。
           `click` 在 `pointerup` 之后才派发，click 拦截靠的就是 `moved`。
           在这里清掉会让「拖完松手」变成一次点击 → 卡片跳转。
           `moved` 在下次 `pointerdown` 时会重置（见 onDown）。 */
      };

      src.addEventListener('pointerdown', onDown);

      /* ⚠️ move/up 必须挂在 **window** 上，不能挂在 src 上。
         第一版挂在 src：`setPointerCapture` 在真机 WebView 上并不总是生效
         （touch 指针被系统手势接管、或 capture 抛 NotFoundError 被吞掉），
         一旦手指移出卡片边界就再也收不到 pointermove ——
         **幽灵卡片和液态桥永久冻结在半空，怎么动都不动**。
         挂 window 后，无论手指拖到屏幕哪里都收得到事件。

         另一个收益：拖到卡片外面松手也能正常结束（不会卡在 dragging=true）。 */
      window.addEventListener('pointermove', onMove, { passive: true });
      window.addEventListener('pointerup', () => finish(false));
      window.addEventListener('pointercancel', () => finish(false));

      /* 拖过之后拦截 click。
         注意用 **capture** 阶段 + 一次性：`click` 在 pointerup 之后派发，
         这时 `moved` 还是 true。不用 capture 的话，链接的默认导航
         可能已经在冒泡阶段被处理了。 */
      src.addEventListener('click', (e) => {
        if (moved) {
          e.preventDefault();
          e.stopPropagation();
        }
      }, true);
    });
  }

  /* ======================================================================
     启动
     ====================================================================== */

  /* ⚠️ 分批启动，不要一次性全跑。
     原来 11 个 init 全在 DOMContentLoaded 里同步执行，每次切 Tab（整页跳转）
     都要重跑一遍，实测表现为「切换标签很卡」—— 首屏被这些初始化堵住，
     即使 CSS 已走缓存、SSR 只要 10ms，用户仍然觉得慢。

     分三档：
     ① 首屏必需（影响视觉与可交互性）：倾斜、入场、玻璃栏 —— 立即执行；
     ② 可见但可延后：图表、圆柱、景深 —— 首帧后再跑；
     ③ 低频交互（拖动、morph、抽屉、共享元素）：等主线程空下来再跑。
     这样首屏只付出 ① 的代价。 */
  const boot = () => {
    initTilt();
    initCascade();
    initLiquidBar();

    const idle = (fn) => {
      if ('requestIdleCallback' in window) {
        requestIdleCallback(fn, { timeout: 1200 });
      } else {
        setTimeout(fn, 60);
      }
    };
    idle(() => {
      initChart();
      initCylinder();
      initDepth();
    });
    idle(() => {
      initMorph();
      initSheet();
      initSharedElement();
      initCoverGlow();
      initLiquidDrag();
    });
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
