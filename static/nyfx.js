/* 新年烟花覆盖层 · NYFX（无依赖，纯 canvas + CSS）
   打开首页即绽放烟花，并缓慢显出「HELLO 2027」。
   只在跨年窗口内出现（北京时间 2026-12-20 → 2027-01-16），过完年自动退场。
   预览：地址后加 ?nyfx=1；关闭：?nyfx=0；点一下任意处 / Esc 可提前进入。 */
(function () {
  'use strict';

  var root = document.getElementById('nyfx');
  if (!root) return;

  var WINDOW_START = new Date('2026-12-20T00:00:00+08:00').getTime();
  var WINDOW_END = new Date('2027-01-16T00:00:00+08:00').getTime();
  var params = new URLSearchParams(location.search);
  var force = params.get('nyfx');
  var nowTs = Date.now();
  var active = force === '1' || (force !== '0' && nowTs >= WINDOW_START && nowTs < WINDOW_END);
  if (!active) {
    if (root.parentNode) root.parentNode.removeChild(root);
    return;
  }

  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var canvas = root.querySelector('.nyfx__canvas');
  var ctx = canvas ? canvas.getContext('2d') : null;

  root.classList.add('is-on');
  if (reduced) root.classList.add('nyfx--reduced');

  var dismissed = false;
  var raf = 0;
  var removeTimer = 0;
  var outTimer = 0;
  var resizeHandler = null;
  var prevOverflow = document.documentElement.style.overflow;
  document.documentElement.style.overflow = 'hidden';

  function dismiss() {
    if (dismissed) return;
    dismissed = true;
    document.documentElement.style.overflow = prevOverflow;
    window.removeEventListener('keydown', onKey);
    root.classList.add('is-out');
    clearTimeout(outTimer);
    clearTimeout(removeTimer);
    removeTimer = window.setTimeout(function () {
      cancelAnimationFrame(raf);
      if (resizeHandler) window.removeEventListener('resize', resizeHandler);
      if (root.parentNode) root.parentNode.removeChild(root);
    }, 1650);
  }
  function onKey(e) {
    if (e.key === 'Escape' || e.key === 'Enter' || e.key === ' ') dismiss();
  }
  root.addEventListener('pointerdown', dismiss);
  window.addEventListener('keydown', onKey);

  // 关掉动效时：没有烟花、没有逐字动画，安静停 4.2 秒自动淡出
  if (reduced || !ctx) {
    outTimer = setTimeout(dismiss, 4200);
    return;
  }

  // --------------------------------------------------------------------------
  // 烟花：粒子数按屏宽收一点，DPR 封顶 2，避免手机发热掉帧
  // --------------------------------------------------------------------------
  var PALETTE = [
    '#ffd36e', '#fff1c9', '#ff8a5c', '#ff6b7a', '#ff9ec4',
    '#7ee8d8', '#8cc8ff', '#c2a6ff', '#ffe066'
  ];
  var rgbCache = {};
  function toRgb(hex) {
    var v = rgbCache[hex];
    if (!v) {
      var n = parseInt(hex.slice(1), 16);
      v = [(n >> 16) & 255, (n >> 8) & 255, n & 255];
      rgbCache[hex] = v;
    }
    return v;
  }
  function rgba(hex, a) {
    var c = toRgb(hex);
    return 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + a + ')';
  }
  function rand(a, b) { return a + Math.random() * (b - a); }
  function pick(arr) { return arr[(Math.random() * arr.length) | 0]; }

  var parts = [];
  var rockets = [];
  var stars = [];
  var MAX_PARTS = 1500;
  var W = 0, H = 0, DPR = 1, scale = 1;

  function resize() {
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    W = root.clientWidth || window.innerWidth;
    H = root.clientHeight || window.innerHeight;
    canvas.width = Math.max(1, Math.round(W * DPR));
    canvas.height = Math.max(1, Math.round(H * DPR));
    canvas.style.width = W + 'px';
    canvas.style.height = H + 'px';
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    scale = Math.min(Math.max(Math.min(W, H) / 760, 0.62), 1.22);
    stars.length = 0;
    var starCount = W < 600 ? 46 : 84;
    for (var i = 0; i < starCount; i++) {
      stars.push({
        x: Math.random() * W,
        y: Math.random() * H * 0.86,
        r: rand(0.5, 1.5),
        p: rand(0, Math.PI * 2),
        s: rand(0.012, 0.03)
      });
    }
  }
  resizeHandler = resize;
  resize();
  window.addEventListener('resize', resizeHandler);

  function addParticle(p) {
    if (parts.length < MAX_PARTS) parts.push(p);
  }

  function burst(x, y, opts) {
    opts = opts || {};
    var style = opts.style || pick(['peony', 'peony', 'peony', 'ring', 'willow', 'crackle']);
    var base = opts.color || pick(PALETTE);
    var accent = pick(PALETTE);
    var guard = 0;
    while (accent === base && guard++ < 6) accent = pick(PALETTE);
    var power = (opts.power || 5.7) * scale * rand(0.88, 1.15);
    var mobile = W < 600;
    var baseCount = mobile ? 46 : 72;
    var age = opts.age || 0;
    var made = [];

    function push(vx, vy, color, life, size, drag, grav, sparkle) {
      var lifeJ = life * rand(0.82, 1.18);
      made.push({
        x: x + vx * age, y: y + vy * age,
        px: x + vx * age, py: y + vy * age,
        vx: vx, vy: vy,
        life: lifeJ - age, maxLife: lifeJ,
        color: color, size: size,
        drag: drag, grav: grav,
        sparkle: sparkle, phase: rand(0, 6.28), flick: rand(0.35, 0.8)
      });
    }

    var i, a, sp, n, c;

    if (style === 'ring') {
      n = mobile ? 40 : 58;
      for (i = 0; i < n; i++) {
        a = (i / n) * Math.PI * 2 + rand(-0.035, 0.035);
        sp = power * (0.94 + rand(-0.04, 0.05));
        push(Math.cos(a) * sp, Math.sin(a) * sp, base, 74, 1.9, 0.976, 0.05, i % 5 === 0);
      }
      var n2 = mobile ? 18 : 28;
      for (i = 0; i < n2; i++) {
        a = (i / n2) * Math.PI * 2 + rand(-0.08, 0.08);
        sp = power * 0.52 * rand(0.9, 1.06);
        push(Math.cos(a) * sp, Math.sin(a) * sp, accent, 62, 1.7, 0.975, 0.045, false);
      }
    } else if (style === 'willow') {
      n = mobile ? 38 : 56;
      for (i = 0; i < n; i++) {
        a = rand(0, Math.PI * 2);
        sp = Math.pow(Math.random(), 0.55) * power * 0.78 + 0.3;
        c = i % 6 === 0 ? accent : pick(['#ffd98a', '#ffe7b0', '#f8c15e', '#ffcf7a']);
        push(Math.cos(a) * sp, Math.sin(a) * sp - 0.35, c, rand(108, 146), rand(1.4, 2.0), 0.986, 0.062, i % 3 === 0);
      }
    } else {
      // peony / crackle：放射状菊形，外圈大、内芯密
      n = style === 'crackle' ? Math.round(baseCount * 1.08) : baseCount;
      for (i = 0; i < n; i++) {
        a = rand(0, Math.PI * 2);
        sp = (0.18 + Math.pow(Math.random(), 0.6) * 0.92) * power;
        c = i % 7 === 0 ? '#fff6e2' : (i % 3 === 0 ? accent : base);
        push(
          Math.cos(a) * sp, Math.sin(a) * sp, c,
          style === 'crackle' ? rand(66, 96) : rand(64, 92),
          rand(1.5, 2.3), 0.978,
          style === 'crackle' ? 0.058 : 0.048,
          style === 'crackle' ? i % 3 === 0 : i % 6 === 0
        );
      }
      var core = mobile ? 7 : 11;
      for (i = 0; i < core; i++) {
        a = rand(0, Math.PI * 2);
        sp = power * rand(0.15, 0.42);
        push(Math.cos(a) * sp, Math.sin(a) * sp, '#fff8e8', rand(42, 58), 1.6, 0.972, 0.04, false);
      }
      if (style === 'crackle') {
        var n3 = mobile ? 16 : 26;
        for (i = 0; i < n3; i++) {
          a = rand(0, Math.PI * 2);
          sp = power * rand(0.3, 0.8);
          push(Math.cos(a) * sp, Math.sin(a) * sp, accent, rand(84, 118), 1.5, 0.982, 0.052, true);
        }
      }
    }

    // 已经「炸开一会儿」的（首帧即绽放）：把年龄补进物理
    if (age > 0) {
      for (i = 0; i < made.length; i++) {
        var p0 = made[i];
        p0.life -= age;
        p0.vx *= Math.pow(p0.drag, age);
        p0.vy = p0.vy * Math.pow(p0.drag, age) + p0.grav * age * 0.5;
        p0.x += p0.vx * age * 0.55;
        p0.y += p0.vy * age * 0.55;
        p0.px = p0.x;
        p0.py = p0.y;
      }
    }
    for (i = 0; i < made.length; i++) {
      if (made[i].life > 4) addParticle(made[i]);
    }

    // 爆炸瞬间的一团白核
    if (!opts.age) {
      addParticle({
        x: x, y: y, px: x, py: y, vx: 0, vy: 0,
        life: 9, maxLife: 9, color: '#fff7e0', size: 9 * scale,
        drag: 0.9, grav: 0, sparkle: false, phase: 0, flick: 0
      });
    }
  }

  function launch(opts) {
    opts = opts || {};
    if (rockets.length >= 5) return;
    var g = 0.185;
    var x = W * (opts.xRatio != null ? opts.xRatio : rand(0.14, 0.86));
    var targetY = H * (opts.targetRatio != null ? opts.targetRatio : rand(0.16, 0.46));
    var startY = H + 12;
    var dy = startY - targetY;
    var flight = Math.min(98, Math.max(44, Math.sqrt((2 * dy) / g)));
    var color = opts.color || pick(['#ffe2a8', '#ffd7a0', '#fff0cf', '#ffcf9a']);
    rockets.push({
      x: x, y: startY, px: x, py: startY,
      vx: rand(-0.35, 0.35), vy: -g * flight,
      targetY: targetY, g: g, t: 0, flight: flight,
      color: color,
      style: opts.style || pick(['peony', 'peony', 'ring', 'willow', 'crackle']),
      power: rand(5.1, 6.6)
    });
  }

  // 开场：三朵提前炸开的 + 三发正在升空的 —— 首页一打开就已经在放
  burst(W * 0.26, H * 0.3, { style: 'peony', color: '#ffd36e', age: 12 });
  burst(W * 0.72, H * 0.26, { style: 'ring', color: '#8cc8ff', age: 17 });
  burst(W * 0.5, H * 0.44, { style: 'willow', color: '#ffcf7a', age: 22 });
  launch({ style: 'peony', xRatio: 0.16, targetRatio: 0.34, color: '#ff8a6a' });
  launch({ style: 'crackle', xRatio: 0.84, targetRatio: 0.3, color: '#7ee8d8' });
  launch({ style: 'peony', xRatio: 0.5, targetRatio: 0.22, color: '#ffd36e' });

  var DURATION = 8000; // 文字完全显完约 5s，再停约 3s 后整体淡出
  var END_SPAWN = DURATION - 900;
  var startTs = 0;
  var lastTs = 0;
  var nextLaunch = 260;
  var burstNo = 0;
  outTimer = window.setTimeout(dismiss, DURATION);

  function tick(ts) {
    if (dismissed) return;
    if (!startTs) startTs = ts;
    var dt = Math.min(2.1, Math.max(0.4, (ts - lastTs) / 16.667 || 1));
    lastTs = ts;
    var elapsed = ts - startTs;

    // 尾迹：用 destination-out 慢慢擦掉上一帧的光，保留透明底
    ctx.globalCompositeOperation = 'destination-out';
    ctx.fillStyle = 'rgba(0,0,0,' + Math.min(0.34, 0.17 * dt) + ')';
    ctx.fillRect(0, 0, W, H);
    ctx.globalCompositeOperation = 'lighter';

    // 背景星点
    var i;
    for (i = 0; i < stars.length; i++) {
      var s = stars[i];
      var sa = 0.28 + 0.42 * (0.5 + 0.5 * Math.sin(s.p + ts * 0.001 * s.s * 60));
      ctx.fillStyle = 'rgba(255,244,220,' + (sa * 0.55) + ')';
      ctx.beginPath();
      ctx.arc(s.x, s.y, s.r * 0.9, 0, 6.2832);
      ctx.fill();
    }

    // 排程升空
    if (elapsed < END_SPAWN) {
      while (elapsed >= nextLaunch) {
        launch({});
        burstNo++;
        if (burstNo % 5 === 0) {
          launch({});
          if (burstNo % 10 === 0) launch({ style: 'willow' });
          nextLaunch = elapsed + rand(520, 760);
        } else {
          nextLaunch = elapsed + rand(340, 560);
        }
      }
    }

    // 火箭
    for (i = rockets.length - 1; i >= 0; i--) {
      var r = rockets[i];
      r.px = r.x;
      r.py = r.y;
      r.vy += r.g * dt;
      r.x += r.vx * dt;
      r.y += r.vy * dt;
      r.t += dt;

      var grad = ctx.createLinearGradient(r.px, r.py, r.x, r.y + 8);
      grad.addColorStop(0, 'rgba(255,224,170,0)');
      grad.addColorStop(1, rgba(r.color, 0.95));
      ctx.strokeStyle = grad;
      ctx.lineWidth = 2.1;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(r.px, r.py);
      ctx.lineTo(r.x, r.y);
      ctx.stroke();
      ctx.fillStyle = 'rgba(255,247,225,0.95)';
      ctx.beginPath();
      ctx.arc(r.x, r.y, 1.7, 0, 6.2832);
      ctx.fill();

      if (r.vy >= -0.9 || r.t >= r.flight || r.y <= r.targetY) {
        burst(r.x, r.y, { style: r.style, color: r.color, power: r.power });
        rockets.splice(i, 1);
      }
    }

    // 粒子
    for (i = parts.length - 1; i >= 0; i--) {
      var p = parts[i];
      p.life -= dt;
      if (p.life <= 0) {
        parts.splice(i, 1);
        continue;
      }
      p.px = p.x;
      p.py = p.y;
      var d = Math.pow(p.drag, dt);
      p.vx *= d;
      p.vy = p.vy * d + p.grav * dt;
      p.x += p.vx * dt;
      p.y += p.vy * dt;

      var lr = p.life / p.maxLife;
      var pa = Math.min(1, (1 - lr) * 9) * Math.pow(lr, 0.72);
      if (p.sparkle) {
        var tw = 0.5 + 0.5 * Math.sin(p.life * p.flick + p.phase);
        pa *= 0.35 + 0.65 * tw * tw;
      }
      if (pa <= 0.01) continue;

      // 光晕 + 亮芯 + 一小截拖尾
      ctx.fillStyle = rgba(p.color, pa * 0.16);
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.size * 2.7, 0, 6.2832);
      ctx.fill();

      ctx.strokeStyle = rgba(p.color, pa * 0.8);
      ctx.lineWidth = p.size * 0.95;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(p.px - (p.x - p.px) * 0.9, p.py - (p.y - p.py) * 0.9);
      ctx.lineTo(p.x, p.y);
      ctx.stroke();

      ctx.fillStyle = rgba(p.color, pa);
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.size, 0, 6.2832);
      ctx.fill();

      if (p.sparkle && lr < 0.5 && Math.random() < 0.16) {
        ctx.fillStyle = 'rgba(255,250,235,' + pa + ')';
        ctx.beginPath();
        ctx.arc(p.x + rand(-3, 3), p.y + rand(-3, 3), p.size * 0.7, 0, 6.2832);
        ctx.fill();
      }
    }

    raf = requestAnimationFrame(tick);
  }
  raf = requestAnimationFrame(tick);
})();
