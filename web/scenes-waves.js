/* Drawers for web/scenes.js: see the comment at the top of that file.
 * Waves, sound and light: geiger, doppler, sonar, sound_meter, tone_generator,
 * resonance, beats, wave, lightning, lens, refraction, color_mixing, seismograph. */
(function (root) {
  'use strict';
  var S = root.LabScenes, K = S.kinds, U = S.util;
  var INK = U.INK, DIM = U.DIM, LINE = U.LINE, GLASS = U.GLASS, ACCENT = U.ACCENT;
  var clamp = U.clamp, text = U.text, line = U.line, arrow = U.arrow, rgb = U.rgb;
  var TAU = 2 * Math.PI, VSOUND = 343;

  function num(x, d, alt) { return typeof x === 'number' && isFinite(x) ? x.toFixed(d) : (alt == null ? '-' : alt); }
  function val(x, def) { return typeof x === 'number' && isFinite(x) ? x : def; }
  // The engine's readouts as lines of text.
  function reads(g, O, x, y, n, size) {
    var rs = (O && O.reads) || [], i;
    for (i = 0; i < Math.min(n, rs.length); i++) {
      var r = rs[i], v = typeof r.value === 'number' ? num(r.value, r.digits == null ? 1 : r.digits) : String(r.value);
      text(g, r.label + ': ' + v + (r.unit ? ' ' + r.unit : ''), x, y + i * (size || 13) * 1.55, size || 13, i ? DIM : INK, 'left', i === 0);
    }
  }
  function dim(g, x1, x2, y, label, color) {            // dimension line with end ticks and a label above
    var c = color || DIM;
    line(g, x1, y, x2, y, c, 1.5); line(g, x1, y - 5, x1, y + 5, c, 1.5); line(g, x2, y - 5, x2, y + 5, c, 1.5);
    if (label) text(g, label, (x1 + x2) / 2, y - 10, 12, c, 'center');
  }
  function dashed(g, x1, y1, x2, y2, color, width) {
    var d = Math.sqrt((x2 - x1) * (x2 - x1) + (y2 - y1) * (y2 - y1)), n = Math.min(80, Math.floor(d / 10)), i;
    for (i = 0; i < n; i += 2) {
      line(g, x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n, x1 + (x2 - x1) * (i + 1) / n, y1 + (y2 - y1) * (i + 1) / n, color, width || 1.5);
    }
  }
  function arcs(g, x, y, r0, gap, n, a0, a1, color, width, alpha) {   // n concentric arcs
    var i;
    g.save(); g.globalAlpha = alpha == null ? 1 : alpha;
    g.strokeStyle = color; g.lineWidth = width || 2;
    for (i = 0; i < n; i++) { g.beginPath(); g.arc(x, y, r0 + i * gap, a0, a1); g.stroke(); }
    g.restore();
  }
  function disc(g, x, y, r, color) { g.fillStyle = color; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill(); }
  function poly(g, pts, color, width) {
    var i; g.strokeStyle = color; g.lineWidth = width || 2; g.beginPath();
    for (i = 0; i < pts.length; i++) { if (i) g.lineTo(pts[i][0], pts[i][1]); else g.moveTo(pts[i][0], pts[i][1]); }
    g.stroke();
  }
  // Short history of a value against time, kept by the drawer (the engine keeps none).
  var HIST = {};
  function record(key, t, v, keep) {
    var h = HIST[key] || (HIST[key] = { t: [], v: [] });
    if (h.t.length && (t < h.t[h.t.length - 1] - 0.5)) { h.t = []; h.v = []; }
    if (!h.t.length || t > h.t[h.t.length - 1] + 0.02) { h.t.push(t); h.v.push(v); }
    while (h.t.length && h.t[0] < t - (keep || 8)) { h.t.shift(); h.v.shift(); }
    return h;
  }

  // ---------------------------------------------------------------- geiger
  K.geiger = function (g, W, H, s, t, O) {
    var p = s.p || {}, st = s.st || {}, I = s.I || {}, i;
    var wallX = 44, cy = 215, near = I.dist != null;
    var xb = near ? 80 + clamp(I.dist, 0, 1200) / 1200 * 530 : 640;
    var sh = I.down && I.down[3] ? 'lead' : I.down && I.down[2] ? 'aluminium' : I.down && I.down[1] ? 'paper' : 'none';
    if (!p.shields) sh = 'none';
    var pass = sh === 'lead' ? 0.03 : sh === 'aluminium' ? 0.35 : sh === 'paper' ? 0.85 : 1;
    var cps = val(st.cps, 0), flash = val(st.flash, 0);

    U.wall(g, wallX, 100, 230, -1);
    // the radioactive source on the wall
    disc(g, wallX + 22, cy, 17, '#3a3f12'); disc(g, wallX + 22, cy, 11, '#c6d52b');
    disc(g, wallX + 22, cy, 4, '#1d2530');
    text(g, 'SOURCE', wallX + 52, cy + 36, 12, DIM, 'center', true);

    // particles streaming out; the shield stops some of them
    var x0 = wallX + 42, mid = (x0 + xb - 30) / 2, n = near ? clamp(Math.round(cps / 3) + 5, 5, 28) : 0;
    for (i = 0; i < n; i++) {
      var ph = (t * 0.7 + i * 0.6180339) % 1, key = (i * 0.37) % 1, yy = cy - 46 + ((i * 0.713) % 1) * 92;
      var px = x0 + ph * (xb - 30 - x0);
      if (sh !== 'none' && px > mid && key > pass) continue;
      disc(g, px, yy, 2.6, 'rgba(198,213,43,0.9)');
    }
    // shield slab
    if (sh !== 'none' && near) {
      var wd = sh === 'lead' ? 22 : sh === 'aluminium' ? 10 : 3, col = sh === 'lead' ? '#59606b' : sh === 'aluminium' ? '#b8c4d0' : '#e8dfc8';
      g.fillStyle = col; g.fillRect(mid - wd / 2, cy - 62, wd, 124);
      text(g, sh.toUpperCase() + ' SHIELD', mid, cy - 76, 12, ACCENT, 'center', true);
    }
    // the counter
    if (near) {
      if (flash > 0.05) { g.save(); g.globalAlpha = clamp(flash, 0, 1) * 0.6; disc(g, xb, cy, 30 + 22 * flash, '#28ff50'); g.restore(); }
      U.board(g, xb, cy, 50, 0, O);
      text(g, 'COUNTER', xb, cy + 42, 12, DIM, 'center', true);
      dim(g, wallX + 2, xb - 28, cy + 86, 'distance ' + num((I.dist || 0) / 10, 1) + ' cm');
      if (flash > 0.3) text(g, 'click!', xb, cy - 44, 14, '#28ff50', 'center', true);
    } else {
      U.board(g, xb, cy, 50, 0, O);
      text(g, 'out of range', xb, cy + 42, 13, DIM, 'center');
    }
    U.gauge(g, 650, 90, 36, clamp(cps / 60, 0, 1) * 2 - 1, num(cps, 1) + ' counts/s', '#28ff50');
    reads(g, O, 24, 26, 3);
    U.hint(g, W, H, !near ? 'Hold the board in front of the sensor, near the wall.' :
      p.shields ? 'Walk away and back: the clicks fade with distance. Hold button 1, 2 or 3 to put a shield between.' :
        'Walk away and back: the clicks fade with distance.');
  };

  // ---------------------------------------------------------------- doppler
  K.doppler = function (g, W, H, s, t, O) {
    var p = s.p || {}, I = s.I || {}, i;
    var wallX = 672, cy = 210, base = val(p.base_hz, 440);
    var v = clamp(val(I.dv, 0) / 1000 * val(p.exaggeration, 40), -150, 150), m = v / VSOUND;
    var f = base * VSOUND / (VSOUND - v);
    var xb = I.dist != null ? wallX - 30 - clamp(I.dist, 50, 1500) / 1500 * 520 : 360;
    var c = 150, T = 0.26, ph = (t / T) % 1;
    U.wall(g, wallX, 90, 250, 1);
    for (i = 0; i < 11; i++) {                       // wavefront emitted tau seconds ago, from where the board was then
      var tau = (i + ph) * T, r = c * tau, cx = xb - m * c * tau;
      if (r < 2) continue;
      var d = (wallX - 4 - cx) / r;
      if (d < -1) continue;
      var a0 = d >= 1 ? 0 : Math.acos(d), a1 = d >= 1 ? TAU : TAU - Math.acos(d);
      g.save(); g.globalAlpha = clamp(1.1 - tau / 3, 0.1, 0.9);
      g.strokeStyle = m >= 0 ? '#64b5f6' : '#ff8a65'; g.lineWidth = 2;
      g.beginPath(); g.arc(cx, cy, r, a0, a1); g.stroke(); g.restore();
    }
    U.board(g, xb, cy, 46, 0, O);
    if (Math.abs(v) > 2) arrow(g, xb, cy - 40, xb + clamp(v, -150, 150) * 0.5, cy - 40, ACCENT, 3);
    text(g, 'v = ' + num(v, 0) + ' m/s (x' + num(val(p.exaggeration, 40), 0) + ')', xb, cy - 54, 12, ACCENT, 'center');
    text(g, 'higher pitch ahead', Math.min(wallX - 70, xb + 90), cy + 88, 12, '#64b5f6', 'center');
    text(g, 'lower pitch behind', Math.max(80, xb - 90), cy + 88, 12, '#ff8a65', 'center');
    text(g, 'wavefronts squeezed in front, stretched behind', W / 2, 340, 12, DIM, 'center');
    // pitch bar
    var bx = 480, by = 28, bw = 200;
    g.fillStyle = '#1d2530'; g.fillRect(bx, by, bw, 10);
    var k = clamp((f / base - 0.6) / 0.8, 0, 1);
    g.fillStyle = m >= 0 ? '#64b5f6' : '#ff8a65'; disc(g, bx + k * bw, by + 5, 7, g.fillStyle);
    line(g, bx + bw * 0.5, by - 4, bx + bw * 0.5, by + 14, DIM, 1.5);
    text(g, num(f, 0) + ' Hz', bx + bw / 2, by + 28, 14, INK, 'center', true);
    reads(g, O, 24, 26, 3);
    U.hint(g, W, H, Math.abs(v) < 2 ? 'Walk toward the wall, then away from it: listen to the pitch.' : v > 0 ? 'Approaching: the pitch is higher.' : 'Moving away: the pitch is lower.');
  };

  // ---------------------------------------------------------------- sonar
  K.sonar = function (g, W, H, s, t, O) {
    var p = s.p || {}, I = s.I || {}, st = s.st || {};
    var wallX = 672, cy = 205, maxmm = val(p.max_mm, 1500), ok = I.dist != null && I.dist <= maxmm;
    var xb = ok ? wallX - 28 - clamp(I.dist, 0, maxmm) / maxmm * 540 : 90, ping = val(st.ping, 0);
    U.wall(g, wallX, 90, 230, 1);
    text(g, 'TARGET', wallX - 30, 74, 12, DIM, 'right', true);
    if (ok) {
      var k = clamp(I.dist / maxmm, 0, 1), gap = 0.07 + 0.9 * k, ph = (t % gap) / gap, xw = wallX - 4;
      var go = ph < 0.5, px = go ? xb + 26 + ph * 2 * (xw - xb - 26) : xw - (ph - 0.5) * 2 * (xw - xb - 26);
      var col = go ? '#6bd0ff' : '#ffb300', dir = go ? 1 : -1, i;
      for (i = 0; i < 3; i++) {
        var qx = px - dir * i * 12, a = 1 - i * 0.3;
        if (qx > xb + 20 && qx < xw) arcs(g, qx, cy, 22, 0, 1, dir > 0 ? -0.9 : Math.PI - 0.9, dir > 0 ? 0.9 : Math.PI + 0.9, col, 3, a);
      }
      // the nearest-gap pulse is repeated: small ghost pulses show the beep rate
      if (ping > 0.1) { g.save(); g.globalAlpha = ping * 0.5; disc(g, xb, cy, 38, '#6bd0ff'); g.restore(); }
      dim(g, xb + 28, xw, cy + 70, 'distance d = ' + num(I.dist / 10, 1) + ' cm');
      text(g, 'out: ' + num(I.dist / 1000 / VSOUND * 1000, 2) + ' ms     back: ' + num(I.dist / 1000 / VSOUND * 1000, 2) + ' ms', (xb + wallX) / 2, cy + 105, 13, DIM, 'center');
      text(g, 'echo time = 2d / 343 m/s = ' + num(2 * I.dist / 1000 / VSOUND * 1000, 2) + ' ms', (xb + wallX) / 2, cy + 128, 14, INK, 'center', true);
      text(g, 'beep every ' + num(gap, 2) + ' s', xb, cy - 56, 12, ACCENT, 'center');
    } else {
      text(g, 'no target in range', W / 2, cy, 18, DIM, 'center', true);
    }
    U.board(g, xb, cy, 46, 0, O);
    text(g, 'SENDS A PULSE, LISTENS', xb, cy + 38, 11, DIM, 'center');
    reads(g, O, 24, 26, 2);
    U.hint(g, W, H, ok ? 'Move toward the wall: the beeps come faster as the echo returns sooner.' : 'Point the sensor at the wall or your hand, within range.');
  };

  // ---------------------------------------------------------------- sound_meter
  K.sound_meter = function (g, W, H, s, t, O) {
    var p = s.p || {}, I = s.I || {}, mic = clamp(val(I.mic, 0), 0, 1), lv = mic * 100, thr = val(p.threshold, 70), i;
    var cy = 215, loud = lv > thr;
    U.board(g, 80, cy, 60, 0, O);
    text(g, 'MICROPHONE', 80, cy + 48, 12, DIM, 'center', true);
    // sound waves arriving; the more sound, the bigger and brighter
    for (i = 0; i < 4; i++) {
      var r = 50 + ((t * 40 + i * 30) % 120);
      arcs(g, 80, cy, r, 0, 1, -0.7, 0.7, loud ? '#ff5a3c' : '#6bd0ff', 2 + 4 * mic, clamp(0.15 + mic * 1.5, 0, 1) * (1 - (r - 50) / 130));
    }
    // waveform at the mic
    var x0 = 190, x1 = 540, amp = 8 + mic * 75, pts = [], x;
    line(g, x0, cy, x1, cy, LINE, 1.5);
    for (x = x0; x <= x1; x += 3) {
      var u = (x - x0) / 40 - t * 7;
      pts.push([x, cy - amp * (0.6 * Math.sin(u * 2.1) + 0.3 * Math.sin(u * 4.9 + 1) + 0.1 * Math.sin(u * 9.3))]);
    }
    poly(g, pts, loud ? '#ff5a3c' : '#6bd0ff', 2.5);
    text(g, 'sound pressure at the microphone (bigger wave = louder)', (x0 + x1) / 2, cy + 110, 12, DIM, 'center');
    // level meter
    var mx = 610, top = 80, h = 250;
    g.fillStyle = '#1d2530'; g.fillRect(mx, top, 36, h);
    g.fillStyle = loud ? '#ff3c1c' : mic > 0.5 * thr / 100 ? '#ffb300' : '#00e65a';
    g.fillRect(mx, top + h * (1 - mic), 36, h * mic);
    g.strokeStyle = GLASS; g.lineWidth = 2; g.strokeRect(mx, top, 36, h);
    var ty = top + h * (1 - thr / 100);
    line(g, mx - 8, ty, mx + 44, ty, ACCENT, 2);
    text(g, 'limit ' + num(thr, 0) + '%', mx - 12, ty, 12, ACCENT, 'right');
    text(g, num(lv, 0) + '%', mx + 18, top - 14, 15, INK, 'center', true);
    text(g, num(mic > 0.001 ? 20 * Math.log(mic) / Math.LN10 : -60, 0) + ' dB', mx + 18, top + h + 16, 12, DIM, 'center');
    if (loud) text(g, 'Too loud!', 360, 92, 22, '#ff5a3c', 'center', true);
    reads(g, O, 24, 26, 2);
    U.hint(g, W, H, loud ? 'That is above the limit: make it quieter.' : 'Clap, talk or hum near the board and watch the level.');
  };

  // ---------------------------------------------------------------- tone_generator
  K.tone_generator = function (g, W, H, s, t, O) {
    var p = s.p || {}, I = s.I || {}, kn = val(I.knob, 0), f;
    if (p.step === '10hz') f = val(p.base_hz, 220) + kn * 10;
    else if (p.step === 'octave') f = val(p.base_hz, 220) * Math.pow(2, kn);
    else f = val(p.base_hz, 220) * Math.pow(2, kn / 12);
    f = clamp(f, 40, 5000);
    var on = s.on !== false, cy = 235, x0 = 130, x1 = 690, amp = 62;
    var cycles = clamp(1.5 + 1.6 * Math.log(f / 50) / Math.LN2, 1.5, 12), wl = (x1 - x0) / cycles, pts = [], x;
    U.board(g, 66, cy, 60, 0, O);
    text(g, 'SPEAKER', 66, cy + 46, 12, DIM, 'center', true);
    for (x = 0; x < 3; x++) arcs(g, 66, cy, 48 + ((t * 30 + x * 14) % 42), 0, 1, -0.6, 0.6, '#6bd0ff', 2, on ? 0.7 : 0.1);
    line(g, x0, cy, x1, cy, LINE, 1.5);
    for (x = x0; x <= x1; x += 2) pts.push([x, cy - (on ? amp : 8) * Math.sin(TAU * ((x - x0) / wl - t * 0.9))]);
    poly(g, pts, on ? '#ffd54f' : DIM, 3);
    // one wavelength marked between two crests
    var cx0 = x0 + wl * (0.25 + ((0.9 * t) % 1)) , c1 = cx0 + wl;
    if (c1 < x1 - 6 && cx0 > x0) {
      dim(g, cx0, c1, cy - amp - 28, 'wavelength ' + num(VSOUND / f * 100, 1) + ' cm', ACCENT);
    } else {
      dim(g, x0 + 4, x0 + 4 + wl, cy - amp - 28, 'wavelength ' + num(VSOUND / f * 100, 1) + ' cm', ACCENT);
    }
    text(g, num(f, 0) + ' Hz', 360, 70, 34, INK, 'center', true);
    var rs = (O && O.reads) || [];
    if (rs[3]) text(g, 'note ' + rs[3].value, 360, 104, 15, ACCENT, 'center', true);
    text(g, 'period T = ' + num(1000 / f, 2) + ' ms   (one wave goes by in T)', 360, cy + 100, 13, DIM, 'center');
    text(g, 'v = f x wavelength = ' + num(f, 0) + ' x ' + num(VSOUND / f, 2) + ' m = 343 m/s', 360, cy + 124, 13, DIM, 'center');
    text(g, on ? '' : 'tone paused', 360, 130, 14, DIM, 'center');
    U.hint(g, W, H, 'Turn the knob: a higher pitch means more waves each second and a shorter wavelength.');
  };

  // ---------------------------------------------------------------- resonance
  K.resonance = function (g, W, H, s, t, O) {
    var p = s.p || {}, I = s.I || {};
    var nat = val(p.natural_hz, 440), q = val(p.q, 8);
    var f = clamp(val(p.start_hz, 300) + val(I.knob, 0) * val(p.hz_per_click, 10), 10, 5000), r = f / nat;
    function amp(ff) {
      var rr = ff / nat;
      return clamp(1 / Math.sqrt(Math.pow(1 - rr * rr, 2) + Math.pow(rr / q, 2)) / q, 0, 1);
    }
    var a = amp(f);
    var fmin = Math.max(10, nat * 0.4), fmax = nat * 1.6, ax = 70, ay = 100, aw = 370, ah = 220, x;
    function X(ff) { return ax + clamp((ff - fmin) / (fmax - fmin), 0, 1) * aw; }
    function Y(aa) { return ay + ah - aa * ah * 0.95; }
    line(g, ax, ay + ah, ax + aw, ay + ah, GLASS, 2); line(g, ax, ay, ax, ay + ah, GLASS, 2);
    text(g, 'driving frequency (Hz)', ax + aw / 2, ay + ah + 30, 12, DIM, 'center');
    text(g, 'amplitude', ax + 2, ay - 12, 12, DIM, 'left');
    text(g, num(fmin, 0), ax, ay + ah + 14, 11, DIM, 'center'); text(g, num(fmax, 0), ax + aw, ay + ah + 14, 11, DIM, 'center');
    var pts = [];
    for (x = 0; x <= 120; x++) { var ff = fmin + (fmax - fmin) * x / 120; pts.push([X(ff), Y(amp(ff))]); }
    poly(g, pts, '#6bd0ff', 3);
    line(g, X(nat), ay + 4, X(nat), ay + ah, ACCENT, 1.5);
    text(g, 'natural ' + num(nat, 0) + ' Hz', X(nat), ay - 2, 12, ACCENT, 'center');
    var inRange = f >= fmin && f <= fmax, mx = X(f);
    disc(g, mx, Y(a), 7, '#ff5a3c');
    line(g, mx, Y(a), mx, ay + ah, 'rgba(255,90,60,0.5)', 1.5);
    text(g, num(f, 0) + ' Hz' + (inRange ? '' : (f < fmin ? ' (off to the left)' : ' (off to the right)')), mx + 12, Y(a) + (Y(a) < ay + 40 ? 24 : 0), 13, '#ff5a3c', 'center', true);
    // the driven thing: the board swinging on a thread, driven at that frequency
    var px = 580, py = 100, len = 150, sw = a * 0.75 * Math.sin(t * 14), bx = px + Math.sin(sw) * len, by = py + Math.cos(sw) * len;
    line(g, px - 40, py, px + 40, py, GLASS, 3);
    line(g, px, py, bx, by, '#c0c8d4', 2);
    U.board(g, bx, by + 22, 44, sw, O);
    text(g, 'swing size ' + num(a * 100, 0) + '%', px, py + 232, 14, a > 0.9 ? '#ff5a3c' : INK, 'left', true);
    if (a > 0.9) text(g, 'RESONANCE!', px, py + 254, 16, '#ff5a3c', 'center', true);
    text(g, 'f / natural = ' + num(r, 2), ax + aw / 2, ay + ah + 48, 12, DIM, 'center');
    reads(g, O, 24, 22, 1);
    U.hint(g, W, H, a > 0.9 ? 'You are pushing at the natural frequency: the swing is biggest.' : 'Turn the knob to change the push frequency; find where the swing is largest.');
  };

  // ---------------------------------------------------------------- beats
  K.beats = function (g, W, H, s, t, O) {
    var p = s.p || {}, I = s.I || {}, f1 = val(p.f1_hz, 440), f2 = f1 + val(p.start_diff_hz, 4) + val(I.knob, 0), fb = Math.abs(f2 - f1);
    var x0 = 50, x1 = 590, i, x;
    var win = 2, nb = clamp(fb * win, 0, 24), n1 = clamp(10 * nb, 40, 160), n2 = n1 + (f2 >= f1 ? nb : -nb);
    if (fb < 0.05) n2 = n1;
    function wave(y, amp, n, ph, color, w) {
      var pts = [];
      for (x = x0; x <= x1; x += 1.5) pts.push([x, y - amp * Math.cos(TAU * n * (x - x0) / (x1 - x0) - ph)]);
      poly(g, pts, color, w || 2);
    }
    var y1 = 120, y2 = 190, y3 = 295;
    line(g, x0, y1, x1, y1, LINE, 1); line(g, x0, y2, x1, y2, LINE, 1); line(g, x0, y3, x1, y3, LINE, 1);
    wave(y1, 22, n1, t * 14, '#64b5f6');
    wave(y2, 22, n2, t * 14 * n2 / n1, '#ff8a65');
    var pts = [], env = [], en = [];
    for (x = x0; x <= x1; x += 1.5) {
      var u = (x - x0) / (x1 - x0);
      var yv = 0.5 * (Math.cos(TAU * n1 * u - t * 14) + Math.cos(TAU * n2 * u - t * 14 * n2 / n1));
      pts.push([x, y3 - 52 * yv]);
      var e = Math.abs(Math.cos(Math.PI * (n2 - n1) * u));
      env.push([x, y3 - 52 * e]); en.push([x, y3 + 52 * e]);
    }
    poly(g, pts, '#ffd54f', 2);
    g.save(); g.globalAlpha = 0.6; poly(g, env, '#ffffff', 1.5); poly(g, en, '#ffffff', 1.5); g.restore();
    text(g, 'tone 1: ' + num(f1, 0) + ' Hz', x0, y1 - 32, 13, '#64b5f6', 'left', true);
    text(g, 'tone 2: ' + num(f2, 0) + ' Hz', x0, y2 - 32, 13, '#ff8a65', 'left', true);
    text(g, 'both together: loud, soft, loud, soft', x0, y3 - 70, 13, '#ffd54f', 'left', true);
    text(g, nb >= 0.5 ? 'about ' + num(nb, 0) + ' beats in this window' : 'under 1 beat in this window', x1, y3 + 70, 12, DIM, 'right');
    // the board pulses at the beat frequency
    var br = fb < 0.05 ? 1 : Math.abs(Math.cos(Math.PI * fb * t));
    g.save(); g.globalAlpha = br * 0.5; disc(g, 655, y3, 38, '#ffd54f'); g.restore();
    U.board(g, 655, y3, 50, 0, O);
    text(g, 'beat ' + num(fb, 0) + ' per second', 655, y3 + 50, 12, ACCENT, 'center', true);
    text(g, '|f1 - f2| = ' + num(fb, 0) + ' Hz', 655, 140, 14, INK, 'center', true);
    text(g, '(waves slowed down)', 655, 160, 11, DIM, 'center');
    reads(g, O, 24, 22, 1);
    U.hint(g, W, H, fb < 0.05 ? 'The tones match: no beats. Turn the knob a click.' : 'Turn the knob toward f1: the beats slow down and stop when the tones match.');
  };

  // ---------------------------------------------------------------- wave
  K.wave = function (g, W, H, s, t, O) {
    var p = s.p || {}, st = s.st || {}, I = s.I || {};
    var f = clamp(val(p.start_hz, 1) + val(I.knob, 0) * 0.25, 0.2, 6), ph = val(st.ph, t * TAU * f);
    var lam = 96, x0 = 150, x1 = 700, cy = 215, amp = 60, col = typeof p.color === 'string' ? p.color : '#00b0ff', pts = [], x;
    U.board(g, 70, cy, lam, 0, O);
    text(g, 'one wavelength = 3 pixels', 70, cy + lam / 2 + 14, 12, DIM, 'center');
    line(g, x0, cy, x1, cy, LINE, 1.5);
    for (x = x0; x <= x1; x += 2) pts.push([x, cy - amp * Math.sin(ph - TAU * (x - x0) / lam)]);
    poly(g, pts, col, 3);
    // crest marked, and a float bobbing up and down in place
    var bx = 430, by = cy - amp * Math.sin(ph - TAU * (bx - x0) / lam);
    disc(g, bx, by, 7, '#ffb300');
    line(g, bx, cy - amp - 6, bx, cy + amp + 6, LINE, 1);
    text(g, 'the float only moves up and down', bx, cy + amp + 22, 12, DIM, 'center');
    var cr = ((ph - Math.PI / 2) / TAU) % 1; if (cr < 0) cr += 1;
    var crx = x0 + lam * (1 - cr) - lam * 0 ;
    while (crx < x0 + lam * 1.0) crx += lam;
    dim(g, crx, crx + lam, cy - amp - 30, 'wavelength = 3 pixels', ACCENT);
    arrow(g, x1 - 80, cy - amp - 34, x1 - 8, cy - amp - 34, '#ffb300', 3);
    text(g, 'the wave travels', x1 - 44, cy - amp - 48, 12, '#ffb300', 'center');
    text(g, 'f = ' + num(f, 2) + ' Hz   v = f x wavelength = ' + num(f * 3, 1) + ' pixels/s', 400, 330, 14, INK, 'center', true);
    reads(g, O, 24, 26, 1);
    U.hint(g, W, H, 'Turn the knob to change the frequency: the wavelength stays, the wave goes faster.');
  };

  // ---------------------------------------------------------------- lightning
  K.lightning = function (g, W, H, s, t, O) {
    var p = s.p || {}, st = s.st || {}, I = s.I || {};
    var km = Math.max(0.1, val(p.start_km, 1) + val(I.knob, 0) * val(p.km_per_click, 0.5)), delay = km * 1000 / VSOUND;
    var gy = 288, ox = 90, scale = 520 / Math.max(10, km), cx = ox + km * scale, i;
    var age = st.t0 != null ? t - st.t0 : null;
    if (age != null && (age < 0 || age > delay + 2.5)) age = null;
    var bolt = age != null && age < 0.35;
    g.fillStyle = bolt ? 'rgba(220,230,255,' + (0.25 * (Math.floor(age * 30) % 2 ? 1 : 0.5)).toFixed(2) + ')' : 'rgba(20,24,60,0.55)';
    g.fillRect(0, 0, W, gy);
    // storm cloud
    var cy = 92;
    g.fillStyle = '#4a5160';
    disc(g, cx - 34, cy + 8, 26, '#4a5160'); disc(g, cx, cy - 6, 34, '#555d6e'); disc(g, cx + 36, cy + 8, 28, '#4a5160'); disc(g, cx, cy + 14, 30, '#434a58');
    text(g, 'STORM', cx, cy - 52, 12, DIM, 'center', true);
    ground(g, 0, gy, W);
    function ground(gc, x, y, w) { U.ground(gc, x, y, w); }
    if (bolt) {
      var pts = [[cx, cy + 36]], y = cy + 36, seed = Math.floor(age * 20);
      while (y < gy) { y += 22; pts.push([cx + (U.rnd(y + seed * 7) - 0.5) * 38, Math.min(y, gy)]); }
      poly(g, pts, 'rgba(255,255,200,0.4)', 9); poly(g, pts, '#fffbe0', 3);
      text(g, 'light arrives at once', ox + 70, 200, 12, '#fffbe0', 'center');
    }
    // the sound front travelling along the ground
    if (age != null) {
      var fr = clamp(age / delay, 0, 1), rr = fr * (cx - ox), a = fr < 1 ? 0.85 : 0;
      for (i = 0; i < 3; i++) if (rr - i * 12 > 3) arcs(g, cx, gy, rr - i * 12, 0, 1, Math.PI, Math.PI + 1.2, '#6bd0ff', 3, a * (1 - i * 0.3));
      text(g, 'time since flash ' + num(Math.min(age, delay), 1) + ' s', 360, 36, 16, INK, 'center', true);
      if (age >= delay) text(g, 'BOOM! thunder arrives after ' + num(delay, 1) + ' s', 360, 62, 18, ACCENT, 'center', true);
    } else {
      text(g, 'press button 1 for lightning', 360, 40, 15, DIM, 'center');
    }
    var shake = age != null && age >= delay ? (U.rnd(Math.floor(t * 30)) - 0.5) * 4 : 0;
    U.board(g, ox + shake, gy - 28, 44, 0, O);
    text(g, 'YOU', ox, gy + 20, 12, DIM, 'center', true);
    dim(g, ox + 28, cx, gy + 46, 'distance ' + num(km, 1) + ' km');
    text(g, 'delay = ' + num(km * 1000, 0) + ' m / 343 m/s = ' + num(delay, 1) + ' s', 360, gy + 66, 13, INK, 'center', true);
    U.hint(g, W, H, 'Press button 1: see the flash, then count the seconds until the thunder. Turn the knob to move the storm.');
  };

  // ---------------------------------------------------------------- lens
  K.lens = function (g, W, H, s, t, O) {
    var p = s.p || {}, I = s.I || {}, f = Math.max(0.5, val(p.focal_cm, 10)), u;
    var ay = 170, cx0 = 60, ho = 34, XE = 700, rc = '#ffd54f';
    if (p.u_source === 'knob') u = Math.max(1, val(p.start_cm, 30) + val(I.knob, 0));
    else u = I.dist == null ? null : I.dist / 10;
    function candle(x) {
      U.wall(g, x - 30, ay - 70, 140, -1);
      g.fillStyle = '#f2ead0'; g.fillRect(x - 5, ay - ho + 10, 10, ho - 10);
      disc(g, x, ay - ho + 2, 5, '#ffb300');
    }
    line(g, 20, ay, XE, ay, LINE, 1.5);
    if (u == null) {
      candle(cx0);
      text(g, 'CANDLE (the wall)', cx0 + 20, ay + 56, 12, DIM, 'left', true);
      U.board(g, 340, ay + 50, 54, 0, O);
      text(g, 'lens: out of range', 340, ay + 90, 13, DIM, 'center');
      reads(g, O, 24, 22, 1);
      U.hint(g, W, H, 'Hold the board (the lens) in front of the wall, facing the candle.');
      return;
    }
    var sc = Math.min(85 / f, 590 / u), uInf = Math.abs(u - f) < 0.05;
    var v = uInf ? null : u * f / (u - f), m = v == null ? 0 : Math.abs(v) / u, real = v != null && v > 0;
    // a virtual image lies beyond the candle: slide the whole bench right to keep it on the page
    var shift = 0;
    if (v != null && !real) shift = clamp(40 - (cx0 + (u - Math.abs(v)) * sc), 0, 300);
    var c0 = cx0 + shift, xl = c0 + u * sc, topY = ay - ho;
    candle(c0);
    arrow(g, c0, ay, c0, topY, rc, 3);
    // F and 2F on both sides of the lens
    var k, d;
    for (k = 0; k < 4; k++) {
      d = (k < 2 ? -1 : 1) * (k % 2 ? 2 : 1);
      var fxx = xl + d * f * sc;
      if (fxx > 14 && fxx < 706) {
        line(g, fxx, ay - 6, fxx, ay + 6, DIM, 2);
        text(g, Math.abs(d) === 2 ? '2F' : 'F', fxx, ay + 18, 12, DIM, 'center', true);
      }
    }
    // the lens, held by the board
    g.save(); g.globalAlpha = 0.9;
    g.fillStyle = 'rgba(140,200,240,0.3)'; g.strokeStyle = '#8fd0ff'; g.lineWidth = 2.5;
    g.beginPath(); g.moveTo(xl, ay - 66); g.quadraticCurveTo(xl + 18, ay, xl, ay + 66); g.quadraticCurveTo(xl - 18, ay, xl, ay - 66);
    g.closePath(); g.fill(); g.stroke(); g.restore();
    line(g, xl, ay + 66, xl, ay + 84, GLASS, 3);
    U.board(g, xl, ay + 104, 40, 0, O);
    text(g, 'LENS (the board)', xl, ay + 134, 11, DIM, 'center', true);
    // principal rays from the top of the candle
    function ext(x1, y1, x2, y2, xe) { return y1 + (y2 - y1) * (xe - x1) / (x2 - x1); }
    line(g, c0, topY, xl, topY, rc, 2);                                  // ray 1: parallel to the axis ...
    line(g, xl, topY, XE, ext(xl, topY, xl + f * sc, ay, XE), rc, 2);   // ... then through the far focus
    if (uInf) {
      line(g, c0, topY, xl, ay, rc, 2);                                  // ray 2: through the centre, parallel to ray 1 after
      line(g, xl, ay, XE, ay + (XE - xl) * (ay - topY) / (xl - c0), rc, 2);
      text(g, 'u = f: no image, the rays leave parallel', 400, 90, 15, ACCENT, 'center', true);
    } else {
      var xi = xl + v * sc, hi = clamp(m * ho, 0, 85), yi = real ? ay + hi : ay - hi;
      line(g, c0, topY, XE, ext(c0, topY, xl, ay, XE), rc, 2);          // ray 2: straight through the centre
      if (xi > 14 && xi < 706) {
        if (real) {
          arrow(g, xi, ay, xi, yi, '#ff9a2a', 4);
          text(g, 'real image', xi, yi + 16, 12, '#ff9a2a', 'center', true);
        } else {
          dashed(g, xl, topY, xi, yi, 'rgba(110,160,255,0.8)', 1.5);      // the rays only seem to come from here
          dashed(g, xl, ay, xi, yi, 'rgba(110,160,255,0.8)', 1.5);
          arrow(g, xi, ay, xi, yi, 'rgba(80,130,255,0.8)', 4);
          text(g, 'virtual image', xi, ay + 32, 12, '#7aa5ff', 'center', true);
        }
      } else {
        text(g, real ? 'the image is far off the page to the right >>' : '<< the image is far off the page to the left', 400, 90, 13, ACCENT, 'center', true);
      }
    }
    dim(g, c0, xl, 335, 'u = ' + num(u, 1) + ' cm', rc);
    if (v != null) {
      if (real && xl + v * sc <= 706) dim(g, xl, xl + v * sc, 360, 'v = ' + num(v, 1) + ' cm', '#ff9a2a');
      else if (!real && xl + v * sc >= 14) dim(g, xl + v * sc, xl, 360, 'v = ' + num(Math.abs(v), 1) + ' cm (virtual)', '#7aa5ff');
    }
    reads(g, O, 24, 22, 3);
    var rs = (O && O.reads) || [], im = rs.length ? rs[rs.length - 1] : null;
    if (im && typeof im.value === 'string') text(g, im.value, 696, 24, 13, ACCENT, 'right', true);
    U.hint(g, W, H, 'Move the lens (board) toward and away from the wall: watch the image change.');
  };

  // ---------------------------------------------------------------- refraction
  K.refraction = function (g, W, H, s, t, O) {
    var p = s.p || {}, I = s.I || {}, medName = p.medium || 'water';
    var N = { water: 1.33, glass: 1.5, diamond: 2.42, mirror: 0 }, n = N[medName] == null ? 1.33 : N[medName];
    var COL = { water: '#2d6cdf', glass: '#3fae90', diamond: '#b8b8ff', mirror: '#9aa4b0' };
    var mirror = medName === 'mirror', out = p.direction === 'out_of' && !mirror;
    var a = clamp(p.angle_source === 'knob' ? val(I.knob, 0) * 5 : val(I.tilt, 0), 0, 89), si = Math.sin(a * Math.PI / 180);
    var so = mirror ? si : out ? si * n : si / n, tir = so > 1;
    if (tir) so = si;
    var b = Math.asin(clamp(so, 0, 1)) * 180 / Math.PI, A = a * Math.PI / 180, B = b * Math.PI / 180;
    var ox = 360, oy = 215, L = 135, rc = '#fff6b0';
    // the surface and the medium
    g.save(); g.globalAlpha = mirror ? 1 : 0.35; g.fillStyle = COL[medName] || '#2d6cdf';
    g.fillRect(40, oy, 640, mirror ? 10 : 140); g.restore();
    line(g, 40, oy, 680, oy, GLASS, 3);
    if (mirror) { var hx; for (hx = 50; hx < 680; hx += 14) line(g, hx, oy + 10, hx - 8, oy + 20, LINE, 2); }
    text(g, mirror ? 'MIRROR' : medName.toUpperCase() + '  n = ' + num(n, 2), 56, oy + 28, 14, INK, 'left', true);
    text(g, 'AIR  n = 1.00', 56, oy - 18, 13, DIM, 'left', true);
    // normal
    dashed(g, ox, oy - 170, ox, oy + 150, DIM, 1.5);
    text(g, 'normal', ox + 6, oy - 160, 12, DIM, 'left');
    // incoming ray: from above (air) unless the ray comes out of the medium (from below)
    var dirI = out ? 1 : -1;              // -1 = above the surface
    var sx = ox - Math.sin(A) * L, sy = oy + dirI * Math.cos(A) * L;
    arrow(g, sx, sy, ox - Math.sin(A) * 8 * 0 + (ox - sx) * 0.02, oy + (sy - oy) * 0.02, rc, 3);
    line(g, sx, sy, ox, oy, rc, 3);
    // outgoing ray
    var refl = tir || mirror;
    var ex, ey;
    if (refl) { ex = ox + Math.sin(B) * L; ey = oy + dirI * Math.cos(B) * L; }
    else { ex = ox + Math.sin(B) * L; ey = oy - dirI * Math.cos(B) * L; }
    var oc = tir ? '#ff5a3c' : mirror ? '#ffdc78' : '#4fe3ff';
    arrow(g, ox, oy, ex, ey, oc, 3);
    if (!refl && a > 0 && !mirror) {      // the faint partial reflection
      g.save(); g.globalAlpha = 0.25; line(g, ox, oy, ox + Math.sin(A) * L * 0.7, oy + dirI * Math.cos(A) * L * 0.7, rc, 2); g.restore();
    }
    // angle arcs and labels
    var aI = dirI < 0 ? -Math.PI / 2 : Math.PI / 2;
    var ar = 60;
    g.strokeStyle = rc; g.lineWidth = 2; g.beginPath();
    if (dirI < 0) g.arc(ox, oy, ar, aI - A, aI); else g.arc(ox, oy, ar, aI, aI + A);
    g.stroke();
    text(g, num(a, 0) + '°', ox - Math.sin(A / 2) * (ar + 22) - 4, oy + dirI * Math.cos(A / 2) * (ar + 22), 14, rc, 'center', true);
    g.strokeStyle = oc; g.lineWidth = 2; g.beginPath();
    var sgn = refl ? dirI : -dirI;
    if (sgn < 0) g.arc(ox, oy, ar + 12, -Math.PI / 2, -Math.PI / 2 + B); else g.arc(ox, oy, ar + 12, Math.PI / 2 - B, Math.PI / 2);
    g.stroke();
    text(g, num(b, 0) + '°', ox + Math.sin(B / 2) * (ar + 38) + 6, oy + sgn * Math.cos(B / 2) * (ar + 38), 14, oc, 'center', true);
    text(g, 'incoming ray', (sx + ox) / 2 - 44, (sy + oy) / 2, 12, rc, 'center');
    text(g, tir ? 'totally reflected' : mirror ? 'reflected ray' : 'refracted ray', ex + 4, ey + (ey < oy ? -14 : 14), 12, oc, 'center');
    if (tir) text(g, 'TOTAL INTERNAL REFLECTION', 360, 40, 18, '#ff5a3c', 'center', true);
    // the board that sets the angle: tilted by the same angle, at the start of the ray
    U.board(g, sx + (sx < ox ? -30 : 30) * 0, sy + (dirI < 0 ? -34 : 34), 40, -A * (dirI < 0 ? 1 : -1) * 0 + A * (dirI < 0 ? 1 : -1), O);
    reads(g, O, 24, 22, 4, 12);
    U.hint(g, W, H, p.angle_source === 'knob' ? 'Turn the knob (5 degrees a click) to change the angle of the ray.' : 'Tilt the board to aim the ray.');
  };

  // ---------------------------------------------------------------- color_mixing
  K.color_mixing = function (g, W, H, s, t, O) {
    var p = s.p || {}, st = s.st || {}, on = st.on || [false, false, false], sub = p.mode === 'subtractive', i, x, y;
    var R = 72, cs = [[220, 150], [310, 150], [265, 228]];
    var prim = sub ? [[0, 255, 255], [255, 0, 255], [255, 255, 0]] : [[255, 0, 0], [0, 255, 0], [0, 0, 255]];
    var names = sub ? ['cyan', 'magenta', 'yellow'] : ['red', 'green', 'blue'];
    var px0 = 110, px1 = 420, py0 = 55, py1 = 330;
    if (sub) { g.fillStyle = '#f4f4f4'; g.fillRect(px0, py0, px1 - px0, py1 - py0); }
    var step = 2, runs;
    for (y = py0; y < py1; y += step) {
      var runC = null, runX = 0;
      for (x = px0; x <= px1; x += step) {
        var col = null;
        if (x < px1) {
          var c = sub ? [255, 255, 255] : [0, 0, 0], any = false;
          for (i = 0; i < 3; i++) {
            var dx = x + 1 - cs[i][0], dy = y + 1 - cs[i][1];
            if (on[i] && dx * dx + dy * dy < R * R) {
              any = true;
              if (sub) c = [c[0] * prim[i][0] / 255, c[1] * prim[i][1] / 255, c[2] * prim[i][2] / 255];
              else c = [Math.min(255, c[0] + prim[i][0]), Math.min(255, c[1] + prim[i][1]), Math.min(255, c[2] + prim[i][2])];
            }
          }
          col = (sub || any) ? rgb(c) : null;
        }
        if (col !== runC) {
          if (runC) { g.fillStyle = runC; g.fillRect(runX, y, x - runX, step + 0.5); }
          runC = col; runX = x;
        }
      }
    }
    for (i = 0; i < 3; i++) {                        // outlines: bright when on, faint when off
      g.strokeStyle = on[i] ? '#ffffff' : (sub ? '#a0a8b4' : '#4a5260'); g.lineWidth = on[i] ? 1.5 : 1.5;
      g.beginPath(); g.arc(cs[i][0], cs[i][1], R, 0, TAU); g.stroke();
    }
    var lab = [[cs[0][0] - 56, cs[0][1] - 88], [cs[1][0] + 56, cs[1][1] - 88], [cs[2][0], cs[2][1] + 96]];
    var btn = ['Button 1', 'Button 2', 'Knob press'];
    for (i = 0; i < 3; i++) {
      var lx = lab[i][0] < px0 + 10 ? px0 + 6 : lab[i][0] > px1 - 10 ? px1 - 6 : lab[i][0];
      text(g, (sub ? names[i] + ' filter' : names[i] + ' light') + ': ' + (on[i] ? 'ON' : 'off'), lx, lab[i][1], 13, sub ? '#202830' : on[i] ? INK : DIM, lx <= px0 + 10 ? 'left' : lx >= px1 - 10 ? 'right' : 'center', true);
      text(g, btn[i], lx, lab[i][1] + 16, 11, sub ? '#4a5260' : DIM, lx <= px0 + 10 ? 'left' : lx >= px1 - 10 ? 'right' : 'center');
    }
    // the result and the real board
    var rs = (O && O.reads) || [], res = rs[0] ? String(rs[0].value) : '';
    U.board(g, 560, 160, 110, 0, O);
    text(g, 'THE BOARD SHOWS', 560, 90, 12, DIM, 'center', true);
    text(g, res, 560, 236, 24, INK, 'center', true);
    text(g, sub ? 'filters take colours away' : 'coloured lights add together', 560, 268, 12, DIM, 'center');
    text(g, sub ? 'SUBTRACTIVE (filters)' : 'ADDITIVE (light)', 560, 60, 13, ACCENT, 'center', true);
    U.hint(g, W, H, sub ? 'Press buttons 1, 2 and the knob to slide cyan, magenta and yellow filters in front of the light.' : 'Press buttons 1, 2 and the knob to switch red, green and blue light on and off.');
  };

  // ---------------------------------------------------------------- seismograph
  K.seismograph = function (g, W, H, s, t, O) {
    var p = s.p || {}, st = s.st || {}, I = s.I || {}, i;
    var adev = Math.max(0, val(I.adev, 0)), thr = Math.max(0.01, val(p.threshold_g, 0.15)), sc = 70 / (thr * 3);
    var h = record('seis', t, adev, 8);
    // the desk with the board on it, shaking
    var sk = Math.min(10, adev * sc * 0.15) * (U.rnd(Math.floor(t * 30)) - 0.5) * 2;
    U.ground(g, 40, 130, 300);
    U.board(g, 130 + sk, 104, 44, 0, O);
    text(g, 'DESK', 280, 112, 12, DIM, 'center', true);
    text(g, 'tap the desk', 130, 62, 12, DIM, 'center');
    // paper on a drum recorder
    var cy = 268, x0 = 190, x1 = 676, penX = 640, spd = 60, hp = 78;
    g.fillStyle = '#e9e3d0'; g.fillRect(x0, cy - hp, x1 - x0, hp * 2);
    for (i = 0; i < 9; i++) {
      var gx = penX - ((t % 1) + i) * spd;
      if (gx > x0 + 2) line(g, gx, cy - hp, gx, cy + hp, '#d3ccb4', 1);
    }
    line(g, x0, cy, x1, cy, '#b8b098', 1.5);
    line(g, x0, cy - thr * sc, x1, cy - thr * sc, 'rgba(220,60,40,0.6)', 1.5);
    line(g, x0, cy + thr * sc, x1, cy + thr * sc, 'rgba(220,60,40,0.6)', 1.5);
    text(g, 'alarm', x0 + 6, cy - thr * sc - 9, 11, '#c0392b', 'left');
    // the trace; a pen only goes up or down, so the swing is drawn from the size of the vibration
    var pts = [], k;
    for (k = 0; k < h.t.length; k++) {
      var xx = penX - (t - h.t[k]) * spd, yy = clamp(h.v[k] * sc, 0, hp - 2);
      if (xx < x0) continue;
      pts.push([xx, cy + (k % 2 ? -yy : yy)]);
    }
    if (pts.length > 1) poly(g, pts, adev > thr ? '#c0392b' : '#1b2a40', 2);
    var pen = pts.length ? pts[pts.length - 1] : [penX, cy];
    disc(g, penX, pen[1], 4, '#d32f2f');
    line(g, penX, cy - hp - 8, penX, pen[1], '#9aa4b0', 2);
    // rollers
    for (i = 0; i < 2; i++) {
      var rx = i ? x1 + 2 : x0 - 2, ang = t * 3 * (i ? 1 : 1);
      disc(g, rx, cy, 14, '#59606b');
      line(g, rx, cy, rx + Math.cos(ang) * 12, cy + Math.sin(ang) * 12, '#c0c8d4', 2);
      line(g, rx, cy, rx - Math.cos(ang) * 12, cy - Math.sin(ang) * 12, '#c0c8d4', 2);
    }
    text(g, 'paper moves this way', x0 + 70, cy + hp + 14, 12, DIM, 'center');
    arrow(g, x0 + 170, cy + hp + 14, x0 + 130, cy + hp + 14, DIM, 2);
    var pk = val(st.peak, 0);
    text(g, 'vibration ' + num(adev, 3) + ' g   peak ' + num(pk, 3) + ' g', 520, 70, 14, adev > thr ? '#ff5a3c' : INK, 'center', true);
    if (adev > thr) text(g, 'Tremor detected!', 520, 100, 20, '#ff5a3c', 'center', true);
    reads(g, O, 24, 22, 0);
    U.hint(g, W, H, 'Put the board on a desk and tap or shake the desk: the pen draws the vibration.');
  };
})(typeof window !== 'undefined' ? window : globalThis);
