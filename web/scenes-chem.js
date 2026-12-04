/* Drawers for web/scenes.js: see the comment at the top of that file. */
(function (root) {
  'use strict';
  var S = root.LabScenes, K = S.kinds, U = S.util;
  var INK = U.INK, DIM = U.DIM, LINE = U.LINE, GLASS = U.GLASS, ACCENT = U.ACCENT;
  var clamp = U.clamp, mix = U.mix, rgb = U.rgb, rnd = U.rnd, text = U.text, line = U.line;
  var WHITE = [255, 255, 255];

  // ---------------------------------------------------------------- helpers
  function hx(s) {
    if (s && typeof s === 'object') return s;
    var m = /^#?([0-9a-f]{6})$/i.exec(String(s == null ? '' : s).trim());
    if (!m) return [255, 255, 255];
    var v = parseInt(m[1], 16);
    return [(v >> 16) & 255, (v >> 8) & 255, v & 255];
  }
  function num(x, d) { return typeof x === 'number' && isFinite(x) ? x : d; }
  function fx(x, d) { return typeof x === 'number' && isFinite(x) ? x.toFixed(d) : '-'; }
  function rd(O, label) {                              // a readout's value, or null
    var r = (O && O.reads) || [];
    for (var i = 0; i < r.length; i++) if (r[i].label === label) return r[i].value;
    return null;
  }
  function readouts(g, O, x, y, align, max) {
    var r = (O && O.reads) || [], n = Math.min(r.length, max || 3), i;
    for (i = 0; i < n; i++) {
      var v = typeof r[i].value === 'number' ? fx(r[i].value, r[i].digits) : String(r[i].value);
      text(g, r[i].label + ': ' + v + (r[i].unit ? ' ' + r[i].unit : ''), x, y + i * 20, 13, i ? DIM : INK, align || 'left', i === 0);
    }
  }
  function heatCol(t) {                                // blue .. red, as the engine
    t = clamp(t, 0, 1);
    var h = 240 - 240 * t, c = 1, x = c * (1 - Math.abs((h / 60) % 2 - 1)), r = 0, gg = 0, b = 0;
    if (h < 60) { r = c; gg = x; } else if (h < 120) { r = x; gg = c; } else if (h < 180) { gg = c; b = x; }
    else if (h < 240) { gg = x; b = c; } else { r = x; b = c; }
    return [r * 255, gg * 255, b * 255];
  }
  function tint(c) { return c ? c : [90, 100, 112]; }
  function thermometer(g, x, top, h, frac, col, lo, hi, unit) {
    frac = clamp(frac, 0, 1);
    var bot = top + h;
    g.fillStyle = '#0b0d10'; g.fillRect(x - 5, top, 10, h);
    g.fillStyle = rgb(col || [255, 60, 40]);
    g.fillRect(x - 3, bot - h * frac, 6, h * frac + 4);
    g.beginPath(); g.arc(x, bot + 6, 9, 0, 2 * Math.PI); g.fill();
    g.strokeStyle = GLASS; g.lineWidth = 2; g.strokeRect(x - 5, top, 10, h);
    g.beginPath(); g.arc(x, bot + 6, 9, 0, 2 * Math.PI); g.stroke();
    if (lo != null) text(g, fx(lo, 0), x + 12, bot, 10, DIM, 'left');
    if (hi != null) text(g, fx(hi, 0) + (unit || ''), x + 12, top, 10, DIM, 'left');
  }
  // A flame blob: outer shape with a point at the top.
  function blob(g, cx, y, w, h, col, a, sway) {
    g.fillStyle = rgb(col, a);
    g.beginPath();
    g.moveTo(cx - w / 2, y);
    g.quadraticCurveTo(cx - w * 0.62, y - h * 0.45, cx + sway, y - h);
    g.quadraticCurveTo(cx + w * 0.62, y - h * 0.45, cx + w / 2, y);
    g.closePath(); g.fill();
  }
  // A burner (Bunsen or spirit heater): body with its top at yTop, flame k 0..1.
  function burner(g, cx, baseY, k, t, col1, col2, bw) {
    var w = bw || 16, top = baseY - 64;
    g.fillStyle = '#2a323d';
    g.beginPath(); g.ellipse(cx, baseY - 4, 44, 9, 0, 0, 2 * Math.PI); g.fill();
    g.strokeStyle = GLASS; g.lineWidth = 2; g.stroke();
    g.fillStyle = '#3a4350'; g.fillRect(cx - w / 2, top, w, baseY - 8 - top);
    g.strokeStyle = GLASS; g.strokeRect(cx - w / 2, top, w, baseY - 8 - top);
    g.fillStyle = '#10141a'; g.fillRect(cx - w / 2 + 3, baseY - 36, w - 6, 7);
    if (k > 0.02) {
      var sw = 3 * Math.sin(t * 9 + cx), h = 20 + 70 * k;
      blob(g, cx, top, w + 6, h, col1 || [255, 90, 20], 0.9, sw);
      blob(g, cx, top, w - 2, h * 0.62, col2 || [255, 200, 60], 0.95, sw * 0.6);
    }
  }
  function axes(g, x, y, w, h, xmax, ymax, xl, yl, xs, ys) {
    var i;
    g.fillStyle = 'rgba(255,255,255,0.03)'; g.fillRect(x, y, w, h);
    for (i = 0; i <= ys; i++) {
      var yy = y + h - h * i / ys;
      line(g, x, yy, x + w, yy, i ? '#232a34' : GLASS, i ? 1 : 2);
      text(g, fx(ymax * i / ys, (ymax / ys) % 1 ? 1 : 0), x - 6, yy, 10, DIM, 'right');
    }
    for (i = 0; i <= xs; i++) {
      var xx = x + w * i / xs;
      line(g, xx, y, xx, y + h, i ? '#232a34' : GLASS, i ? 1 : 2);
      text(g, fx(xmax * i / xs, (xmax / xs) % 1 ? 1 : 0), xx, y + h + 11, 10, DIM, 'center');
    }
    text(g, xl, x + w / 2, y + h + 26, 11, DIM, 'center');
    text(g, yl, x, y - 10, 11, DIM, 'left');
  }
  function bubblesAt(g, x, y0, w, span, n, speed, t, seed) {
    g.strokeStyle = 'rgba(255,255,255,0.8)'; g.lineWidth = 1.5;
    for (var i = 0; i < n; i++) {
      var ph = (rnd(i + seed) + t * speed * (0.6 + 0.6 * rnd(i + seed + 40))) % 1;
      g.beginPath(); g.arc(x + 6 + rnd(i + seed + 11) * (w - 12) + 3 * Math.sin(t * 3 + i), y0 - ph * span, 2 + 2.5 * rnd(i + seed + 5), 0, 2 * Math.PI);
      g.stroke();
    }
  }
  function swatch(g, x, y, c, label) {
    g.fillStyle = rgb(c); g.fillRect(x, y - 8, 16, 16);
    g.strokeStyle = GLASS; g.lineWidth = 1.5; g.strokeRect(x, y - 8, 16, 16);
    text(g, label, x + 22, y, 12, DIM, 'left');
  }

  // Indicator colours, as in the engine (for drawing the pH scale).
  var CLEAR = [85, 96, 106];
  var IND = {
    universal: [[0, '#d50000'], [2, '#ff3d00'], [4, '#ff9100'], [6, '#ffea00'], [7, '#00c853'],
                [8, '#00bfa5'], [10, '#2962ff'], [12, '#304ffe'], [14, '#6200ea']],
    litmus: [[4.5, '#e53935'], [6.4, '#8e24aa'], [8.3, '#1e40ff']],
    phenolphthalein: [[8.2, CLEAR], [10, '#ff2d95']],
    methyl_orange: [[3.1, '#ff1744'], [4.4, '#ffd600']],
    bromothymol_blue: [[6, '#ffd600'], [6.8, '#00c853'], [7.6, '#2962ff']],
    red_cabbage: [[1, '#e53935'], [4, '#d81b60'], [7, '#7b1fa2'], [9, '#1e40ff'], [11, '#00c853'], [13, '#ffd600']]
  };
  function indCol(name, ph) {
    var tb = IND[name] || IND.universal, i;
    if (ph <= tb[0][0]) return hx(tb[0][1]);
    for (i = 1; i < tb.length; i++) {
      if (ph <= tb[i][0]) return mix(hx(tb[i - 1][1]), hx(tb[i][1]), (ph - tb[i - 1][0]) / (tb[i][0] - tb[i - 1][0]));
    }
    return hx(tb[tb.length - 1][1]);
  }
  var IND_NAME = { universal: 'Universal indicator', litmus: 'Litmus', phenolphthalein: 'Phenolphthalein',
                   methyl_orange: 'Methyl orange', bromothymol_blue: 'Bromothymol blue', red_cabbage: 'Red cabbage juice' };

  // ------------------------------------------------------------------ flame
  // Row colours of the live light grid: the board's pixels are the flame.
  function rowCol(O, r) {
    var px = (O && O.px) || [], sum = [0, 0, 0], i, m;
    for (i = r * 3; i < r * 3 + 3; i++) { var p = px[i] || [0, 0, 0]; sum[0] += p[0]; sum[1] += p[1]; sum[2] += p[2]; }
    sum = [sum[0] / 3, sum[1] / 3, sum[2] / 3];
    m = Math.max(sum[0], sum[1], sum[2]);
    if (m < 6) return null;
    return { c: [sum[0] / m * 255, sum[1] / m * 255, sum[2] / m * 255], a: clamp(m / 170, 0.25, 1) };
  }
  K.flame = function (g, W, H, s, t, O) {
    var cx = 250, baseY = 346, top = baseY - 64, out = rd(O, 'Flame') === 'out';
    var top3 = rowCol(O, 0), mid = rowCol(O, 1), bot = rowCol(O, 2);
    var k = clamp(num(rd(O, 'Flame size'), 0) / 100, 0, 1), el = rd(O, 'Element'), i;
    text(g, 'BUNSEN BURNER', cx, 30, 12, DIM, 'center', true);
    // gas tube and burner
    line(g, cx + 44, baseY - 4, cx + 110, baseY - 4, GLASS, 4);
    text(g, 'gas', cx + 110, baseY - 18, 11, DIM, 'center');
    burner(g, cx, baseY, 0, t, null, null, 18);
    if (!out && bot) {
      var h = 40 + 140 * k, sw = 5 * Math.sin(t * 8) + 2 * Math.sin(t * 13);
      blob(g, cx, top, 40, h, (top3 || mid || bot).c, 0.55 * (top3 || mid || bot).a + 0.25, sw);
      blob(g, cx, top, 30, h * 0.75, (mid || bot).c, 0.8 * (mid || bot).a + 0.2, sw * 0.7);
      blob(g, cx, top, 18, h * 0.42, mix(bot.c, WHITE, 0.45), 0.95, sw * 0.4);
      // a wire loop with a salt sample held in the flame
      if (el && el !== 'none') {
        line(g, cx + 70, top - 30, cx + 12, top - h * 0.3, '#b0b8c4', 2);
        g.fillStyle = '#e8ecf1'; g.beginPath(); g.arc(cx + 12, top - h * 0.3, 4, 0, 2 * Math.PI); g.fill();
        text(g, el + ' salt on a wire', cx + 74, top - 40, 12, DIM, 'left');
      }
    } else if (out) {
      for (i = 0; i < 5; i++) {
        var up = ((t * 0.5 + rnd(i + 2)) % 1);
        g.fillStyle = 'rgba(150,150,150,' + (0.35 * (1 - up)).toFixed(3) + ')';
        g.beginPath(); g.arc(cx + 8 * Math.sin(t * 2 + i) * up + (rnd(i) - 0.5) * 8, top - up * 110, 6 + 12 * up, 0, 2 * Math.PI); g.fill();
      }
      text(g, 'Blown out', cx, top - 40, 15, '#ff8a65', 'center', true);
    }
    // the board: its nine lights are the flame, tall flame at the top rows
    U.board(g, 540, 140, 120, 0, O, 'the board lights show the flame');
    readouts(g, O, 540, 250, 'center', 2);
    if (bot && !out) {
      swatch(g, 470, 300, mix(bot.c, WHITE, 0.45), 'inner');
      swatch(g, 535, 300, (mid || bot).c, 'middle');
      swatch(g, 612, 300, (top3 || mid || bot).c, 'outer');
    }
    U.hint(g, W, H, out ? 'Press any button to relight the flame' :
      el && el !== 'none' ? 'Watch the colour of the flame: ' + el + ' gives its own colour' :
      'Press a button to dip a salt in the flame; blow at the microphone to put it out');
  };

  // ------------------------------------------------------------- ph_indicator
  K.ph_indicator = function (g, W, H, s, t, O) {
    var p = s.p || {}, ph = clamp(num(s.st && s.st.ph, num(p.start_ph, 7)), 0, 14), ind = p.indicator || 'universal';
    var col = indCol(ind, ph), i;
    text(g, (IND_NAME[ind] || 'Indicator').toUpperCase(), 170, 30, 12, DIM, 'center', true);
    U.beaker(g, 120, 70, 100, 170, { color: col, level: 0.7, t: t });
    text(g, ph < 6.5 ? 'acidic' : ph > 7.5 ? 'basic' : 'neutral', 170, 262, 16, INK, 'center', true);
    // the pH scale in this indicator's colours
    var sx = 60, sw = 600, sy = 312;
    for (i = 0; i < 150; i++) {
      g.fillStyle = rgb(indCol(ind, i / 150 * 14));
      g.fillRect(sx + i * sw / 150, sy, sw / 150 + 1, 22);
    }
    g.strokeStyle = GLASS; g.lineWidth = 2; g.strokeRect(sx, sy, sw, 22);
    for (i = 0; i <= 14; i++) text(g, i, sx + sw * i / 14, sy + 36, 11, DIM, 'center');
    text(g, 'acid', sx, sy - 34, 11, '#ff8a65', 'left'); text(g, 'base', sx + sw, sy - 34, 11, '#82b1ff', 'right');
    var px = sx + sw * ph / 14;
    g.fillStyle = INK; g.beginPath(); g.moveTo(px, sy - 2); g.lineTo(px - 8, sy - 16); g.lineTo(px + 8, sy - 16); g.closePath(); g.fill();
    text(g, 'pH ' + fx(ph, 1), px, sy - 28, 14, ACCENT, 'center', true);
    // board and instructions
    U.board(g, 520, 120, 110, 0, O);
    if (p.source === 'buttons') {
      text(g, 'Button 1: add acid', 520, 200, 13, '#ff8a65', 'center');
      text(g, 'Button 2: add base', 520, 220, 13, '#82b1ff', 'center');
      text(g, 'Knob press: start again', 520, 240, 13, DIM, 'center');
    } else {
      text(g, 'Turn the knob to change the pH', 520, 205, 13, INK, 'center');
      text(g, fx(num(p.step, 0.5), 1) + ' pH per click', 520, 225, 12, DIM, 'center');
    }
    U.hint(g, W, H, p.source === 'buttons' ? 'Press button 1 to add acid, button 2 to add base: watch the colour' :
                                              'Turn the knob and watch the colour follow the pH');
  };

  // --------------------------------------------------------------- titration
  function titrationPh(p, v) {                          // same formula as the engine
    var nA = p.analyte_molar * p.analyte_ml, nT = p.titrant_molar * v, total = p.analyte_ml + v;
    var ex = (nA - nT) / total, ph;
    if (Math.abs(ex) < 1e-7) ph = 7;
    else if (ex > 0) ph = -Math.log(ex) / Math.LN10;
    else ph = 14 + Math.log(-ex) / Math.LN10;
    if (p.analyte === 'base') ph = 14 - ph;
    return clamp(ph, 0, 14);
  }
  K.titration = function (g, W, H, s, t, O) {
    var p = s.p || {}, st = s.st || {}, i;
    var mlc = num(p.ml_per_click, 1), v = Math.max(0, num(st.max, 0) * mlc);
    var veq = num(p.analyte_molar, 0.1) * num(p.analyte_ml, 25) / Math.max(1e-6, num(p.titrant_molar, 0.1));
    var ph = titrationPh(p, v), col = indCol(p.indicator || 'universal', ph);
    var bx = 210, bt = 44, bl = 170, full = 50;               // burette: 50 mL
    // burette
    var surf = bt + bl * clamp(v / full, 0, 1);
    g.fillStyle = 'rgba(190,225,255,0.55)'; g.fillRect(bx - 11, surf, 22, bt + bl - surf);
    g.strokeStyle = GLASS; g.lineWidth = 3; g.strokeRect(bx - 12, bt, 24, bl);
    for (i = 0; i <= 5; i++) {
      line(g, bx + 12, bt + bl * i / 5, bx + 20, bt + bl * i / 5, DIM, 1.5);
      text(g, i * 10, bx + 24, bt + bl * i / 5, 10, DIM, 'left');
    }
    text(g, 'mL', bx - 22, bt - 10, 10, DIM, 'right');
    text(g, 'BURETTE', bx, bt - 22, 12, DIM, 'center', true);
    line(g, bx, bt + bl, bx, bt + bl + 12, GLASS, 3);
    line(g, bx - 14, bt + bl + 6, bx + 14, bt + bl + 6, ACCENT, 4);          // tap
    line(g, bx, bt + bl + 12, bx, bt + bl + 34, GLASS, 2);
    text(g, 'NaOH', bx - 34, bt + 40, 11, DIM, 'right');
    // a drop falls while titrant is being added (more often early on)
    if (v > 0 && v < veq * 1.5) {
      var dp = (t * 1.2) % 1;
      g.fillStyle = 'rgba(190,225,255,0.9)'; g.beginPath(); g.arc(bx, bt + bl + 36 + dp * 40, 3, 0, 2 * Math.PI); g.fill();
    }
    // flask
    var fy = 290, fb = 366;
    g.fillStyle = rgb(col, 0.9);
    g.beginPath(); g.moveTo(bx - 34, 325); g.lineTo(bx + 34, 325); g.lineTo(bx + 62, fb - 2); g.lineTo(bx - 62, fb - 2); g.closePath(); g.fill();
    g.strokeStyle = GLASS; g.lineWidth = 3;
    g.beginPath(); g.moveTo(bx - 14, fy - 14); g.lineTo(bx - 14, fy + 12); g.lineTo(bx - 66, fb); g.lineTo(bx + 66, fb);
    g.lineTo(bx + 14, fy + 12); g.lineTo(bx + 14, fy - 14); g.stroke();
    text(g, 'FLASK: ' + fx(num(p.analyte_ml, 25), 0) + ' mL ' + (p.analyte === 'base' ? 'base' : 'acid'), bx + 80, 350, 12, DIM, 'left', true);
    // the board and its knob
    U.board(g, 70, 150, 80, 0, O);
    text(g, 'turn the knob', 70, 206, 12, INK, 'center');
    text(g, 'to add titrant', 70, 222, 12, DIM, 'center');
    text(g, '+' + fx(mlc, mlc < 1 ? 2 : 1) + ' mL per click', 70, 240, 11, DIM, 'center');
    // pH curve so far
    var gx = 400, gy = 58, gw = 270, gh = 220, xmax = Math.max(2 * veq, 1), n = 80, x0, y0;
    axes(g, gx, gy, gw, gh, xmax, 14, 'titrant added (mL)', 'pH', 4, 7);
    var ex = gx + gw * clamp(veq / xmax, 0, 1);
    for (i = 0; i < gh; i += 8) line(g, ex, gy + i, ex, gy + i + 4, DIM, 1.5);
    text(g, 'endpoint', ex, gy - 10, 11, DIM, 'center');
    g.strokeStyle = ACCENT; g.lineWidth = 3; g.beginPath();
    var vmax = Math.min(v, xmax);
    for (i = 0; i <= n; i++) {
      var vv = vmax * i / n, xx = gx + gw * vv / xmax, yy = gy + gh - gh * titrationPh(p, vv) / 14;
      if (i === 0) g.moveTo(xx, yy); else g.lineTo(xx, yy);
    }
    g.stroke();
    x0 = gx + gw * clamp(v / xmax, 0, 1); y0 = gy + gh - gh * ph / 14;
    g.fillStyle = INK; g.beginPath(); g.arc(x0, y0, 5, 0, 2 * Math.PI); g.fill();
    text(g, fx(v, 2) + ' mL added   pH ' + fx(ph, 2), gx + gw / 2, gy + gh + 46, 14, INK, 'center', true);
    text(g, 'expected endpoint: ' + fx(veq, 1) + ' mL', gx + gw / 2, gy + gh + 66, 12, DIM, 'center');
    U.hint(g, W, H, v >= veq ? 'Endpoint reached: press the knob to start again' :
                              'Turn the knob a click at a time and watch the flask colour and the pH curve');
  };

  // ---------------------------------------------------------- thermo_reaction
  K.thermo_reaction = function (g, W, H, s, t, O) {
    var p = s.p || {}, d = num(p.delta_c, 25), T = num(rd(O, 'Temperature (simulated)'), num(p.start_c, 25));
    var lo = Math.min(num(p.start_c, 25), num(p.start_c, 25) + d) - 10, hi = Math.max(num(p.start_c, 25), num(p.start_c, 25) + d) + 10;
    var k = clamp(Math.abs(T - num(p.start_c, 25)) / Math.max(1, Math.abs(d)), 0, 1), exo = d >= 0, i;
    var base = exo ? mix([70, 100, 150], [255, 80, 20], k) : mix([140, 110, 90], [60, 150, 255], k);
    text(g, exo ? 'EXOTHERMIC REACTION' : 'ENDOTHERMIC REACTION', 250, 30, 12, DIM, 'center', true);
    var bx = 170, by = 80, bw = 160, bh = 200;
    U.beaker(g, bx, by, bw, bh, { color: base, level: 0.62, t: t, bubbles: s.on ? 0.15 + 0.5 * k : 0 });
    if (!exo && k > 0.2) {                              // frost on the glass
      g.fillStyle = 'rgba(220,240,255,' + (0.5 * k).toFixed(2) + ')';
      for (i = 0; i < 14; i++) g.fillRect(bx + (i % 2 ? bw - 6 : 0) + 1, by + 30 + i * 11, 5, 5);
    }
    // heat arrows: out of the beaker (exo) or into it (endo)
    for (i = 0; i < 3; i++) {
      var ay = by + 60 + i * 50, len = 14 + 34 * k, a = 0.4 + 0.6 * k;
      var c = exo ? 'rgba(255,138,101,' + a.toFixed(2) + ')' : 'rgba(100,181,246,' + a.toFixed(2) + ')';
      if (exo) U.arrow(g, bx + bw + 8, ay, bx + bw + 8 + len, ay, c, 3);
      else U.arrow(g, bx + bw + 8 + len, ay, bx + bw + 8, ay, c, 3);
    }
    text(g, exo ? 'heat out' : 'heat in', bx + bw + 52, by + 20, 13, exo ? '#ff8a65' : '#64b5f6', 'center');
    // thermometer in the beaker
    var th = 190, tx = bx + bw / 2;
    thermometer(g, tx, by - 20, th, (T - lo) / (hi - lo), heatCol(0.5 + (T - num(p.start_c, 25)) / (2 * Math.max(1, Math.abs(d))) * (exo ? 1 : 1)), lo, hi, '');
    text(g, fx(T, 1) + ' °C', tx, by + bh + 22, 18, INK, 'center', true);
    text(g, 'temperature (simulated)', tx, by + bh + 42, 11, DIM, 'center');
    U.board(g, 580, 130, 110, 0, O);
    text(g, 'start ' + fx(num(p.start_c, 25), 0) + ' °C, peak ' + fx(num(p.start_c, 25) + d, 0) + ' °C', 580, 205, 12, DIM, 'center');
    text(g, s.on ? 'reaction running' : 'waiting', 580, 228, 14, s.on ? ACCENT : DIM, 'center', true);
    U.hint(g, W, H, s.on ? (exo ? 'The mixture warms up: the reaction gives out heat' : 'The mixture gets colder: the reaction takes in heat') :
                           'Start the reaction (turn the gate on) and watch the thermometer');
  };

  // ----------------------------------------------------------- reaction_rate
  K.reaction_rate = function (g, W, H, s, t, O) {
    var p = s.p || {}, st = s.st || {}, T = num(rd(O, 'Temperature'), num(p.base_temp_c, 25));
    var rate = num(rd(O, 'Reaction rate'), 0), cat = !!st.cat, col = hx(p.color), i;
    text(g, 'REACTION RATE', 250, 30, 12, DIM, 'center', true);
    var bx = 170, bw = 160, bh = 170, by = 70;
    burner(g, 250, 372, clamp(T / 100, 0.05, 1) * 0.45, t, [255, 90, 20], [255, 200, 60], 16);
    line(g, 190, by + bh + 12, 310, by + bh + 12, GLASS, 3);                 // gauze
    U.beaker(g, bx, by, bw, bh, { color: col, level: 0.65, t: t });
    bubblesAt(g, bx + 3, by + bh - 8, bw - 6, bh * 0.62, Math.round(clamp(rate / 2, 0, 40)), 0.5 + 0.03 * Math.min(rate, 60), t, 3);
    if (cat) {
      g.fillStyle = '#ffd54f';
      for (i = 0; i < 9; i++) g.fillRect(bx + 20 + rnd(i + 90) * (bw - 40), by + bh - 12 - rnd(i + 70) * 5, 4, 3);
      text(g, 'catalyst added', bx + bw + 14, by + 40, 13, '#ffd54f', 'left', true);
    }
    thermometer(g, bx + bw + 40, by + 70, 90, clamp(T / 100, 0, 1), [255, 60, 40], 0, 100, '');
    text(g, fx(T, 0) + ' °C', bx + bw + 40, by + bh + 22, 16, INK, 'center', true);
    // rate bar
    var rx = 450, ry = 240, rw = 220, frac = clamp(rate / 100, 0, 1);
    text(g, 'bubbles per second', rx, ry - 14, 12, DIM, 'left');
    g.fillStyle = '#0b0d10'; g.fillRect(rx, ry, rw, 18);
    g.fillStyle = cat ? '#ffd54f' : '#80d8ff'; g.fillRect(rx, ry, rw * frac, 18);
    g.strokeStyle = GLASS; g.lineWidth = 2; g.strokeRect(rx, ry, rw, 18);
    text(g, fx(rate, 1) + ' /s', rx + rw + 8, ry + 9, 14, INK, 'left', true);
    text(g, 'doubles every 10 °C', rx, ry + 38, 12, DIM, 'left');
    U.board(g, 540, 120, 100, 0, O);
    U.hint(g, W, H, (p.temp_source === 'fixed' ? '' : 'Turn the knob to heat the flask: more bubbles. ') +
                    (p.catalyst_button >= 1 ? 'Press button ' + p.catalyst_button + ' to add or remove the catalyst' : 'Watch the bubble rate'));
  };

  // --------------------------------------------------------------- explosion
  K.explosion = function (g, W, H, s, t, O) {
    var p = s.p || {}, st = s.st || {}, col = hx(p.color), pw = clamp(num(p.power, 1), 0.1, 1), i;
    var age = st.t0 != null ? t - st.t0 : -1;
    if (!(age >= 0 && age < 5)) age = -1;
    var gx = 250, gy = 330;
    U.ground(g, 40, gy, 420);
    // a flask on the ground
    var intact = age < 0 || age < 0.12;
    if (intact) {
      g.strokeStyle = GLASS; g.lineWidth = 3;
      g.beginPath(); g.moveTo(gx - 12, gy - 90); g.lineTo(gx - 12, gy - 66); g.lineTo(gx - 44, gy - 6); g.lineTo(gx + 44, gy - 6);
      g.lineTo(gx + 12, gy - 66); g.lineTo(gx + 12, gy - 90); g.stroke();
      g.fillStyle = 'rgba(200,225,255,0.5)';
      g.beginPath(); g.moveTo(gx - 28, gy - 36); g.lineTo(gx + 28, gy - 36); g.lineTo(gx + 43, gy - 8); g.lineTo(gx - 43, gy - 8); g.closePath(); g.fill();
      text(g, 'mixture', gx, gy + 24, 12, DIM, 'center');
    }
    if (age >= 0 && age < 1.2) {
      var a = (1 - age / 1.2) * pw, r = (25 + 90 * pw) * (0.25 + 0.75 * Math.min(1, age / 0.5));
      if (age < 0.15) { g.fillStyle = 'rgba(255,255,255,0.95)'; g.beginPath(); g.arc(gx, gy - 60, r * 0.8, 0, 2 * Math.PI); g.fill(); }
      g.fillStyle = rgb(col, 0.8 * a); g.beginPath(); g.arc(gx, gy - 60, r, 0, 2 * Math.PI); g.fill();
      g.fillStyle = rgb(mix(col, WHITE, 0.6), 0.9 * a); g.beginPath(); g.arc(gx, gy - 60, r * 0.55, 0, 2 * Math.PI); g.fill();
      g.strokeStyle = rgb(mix(col, WHITE, 0.4), a); g.lineWidth = 3;
      for (i = 0; i < 14; i++) {
        var an = i * 2 * Math.PI / 14 + rnd(i) * 0.3;
        line(g, gx + Math.cos(an) * r, gy - 60 + Math.sin(an) * r, gx + Math.cos(an) * r * 1.35, gy - 60 + Math.sin(an) * r * 1.35, rgb(col, a), 3);
      }
      text(g, 'BANG!', gx, 60, 30, ACCENT, 'center', true);
    } else if (age >= 1.2 && p.smoke !== false) {
      var f = clamp(1 - (age - 1.2) / 3.3, 0, 1);
      for (i = 0; i < 8; i++) {
        var up = clamp((age - 1.2) * 0.25 + rnd(i + 2) * 0.15, 0, 1);
        g.fillStyle = 'rgba(140,140,140,' + (0.4 * f).toFixed(3) + ')';
        g.beginPath(); g.arc(gx + (rnd(i + 9) - 0.5) * 70 + 14 * Math.sin(t + i), gy - 40 - up * 200, 18 + 26 * up, 0, 2 * Math.PI); g.fill();
      }
      text(g, 'smoke', gx + 90, 120, 12, DIM, 'left');
    }
    U.board(g, 580, 140, 110, 0, O);
    text(g, age < 0 ? 'ready' : age < 1.2 ? 'bang, buzz, flash' : 'smoke clears', 580, 215, 14, age < 0 ? DIM : ACCENT, 'center', true);
    text(g, 'power ' + fx(pw * 100, 0) + ' %', 580, 238, 12, DIM, 'center');
    U.hint(g, W, H, age < 0 ? 'Set it off (pulse the gate) and hold the board: it buzzes with the bang' : 'The board flashes and buzzes with the explosion');
  };

  // -------------------------------------------------------------------- fizz
  K.fizz = function (g, W, H, s, t, O) {
    var p = s.p || {}, rate = clamp(num(p.rate, 12), 1, 60), on = !!s.on, col = hx(p.color), i;
    var bx = 190, by = 80, bw = 170, bh = 210;
    text(g, 'GAS BEING PRODUCED', 275, 30, 12, DIM, 'center', true);
    U.beaker(g, bx, by, bw, bh, { color: col, level: 0.66, t: t });
    if (on) {
      bubblesAt(g, bx + 3, by + bh - 8, bw - 6, bh * 0.66, Math.round(4 + rate * 0.6), 0.5 + rate / 50, t, 5);
      for (i = 0; i < 7; i++) {                          // bubbles popping at the surface
        var ph = (t * 2.5 + rnd(i + 20)) % 1;
        g.strokeStyle = 'rgba(255,255,255,' + (0.8 * (1 - ph)).toFixed(2) + ')'; g.lineWidth = 1.5;
        g.beginPath(); g.arc(bx + 14 + rnd(i + 30) * (bw - 28), by + bh - (bh - 8) * 0.66 - 4, 3 + 5 * ph, Math.PI, 2 * Math.PI); g.stroke();
      }
    }
    text(g, on ? fx(rate, 0) + ' bubbles per second' : 'no reaction yet', bx + bw / 2, by + bh + 24, 15, on ? INK : DIM, 'center', true);
    U.board(g, 560, 130, 110, 0, O);
    text(g, on ? 'sparkles and clicks' : 'dark', 560, 205, 13, on ? ACCENT : DIM, 'center');
    U.hint(g, W, H, on ? 'The liquid fizzes: feel the clicks and the sparkle on the board' : 'Start the reaction (turn the gate on) to make it fizz');
  };

  // ------------------------------------------------------------ color_change
  K.color_change = function (g, W, H, s, t, O) {
    var p = s.p || {}, on = !!s.on, sudden = p.mode === 'sudden', from = hx(p.color_from), to = hx(p.color_to);
    var tm = num(rd(O, 'Reaction time'), 0);
    var total = sudden ? num(p.delay_s, 5) : num(p.seconds, 6), k = on ? clamp(tm / Math.max(0.1, total), 0, 1) : 0, i;
    var col = sudden ? (k >= 1 ? to : from) : mix(from, to, k);
    var bx = 170, by = 80, bw = 150, bh = 200;
    text(g, sudden ? 'CLOCK REACTION' : 'GRADUAL COLOUR CHANGE', bx + bw / 2, 30, 12, DIM, 'center', true);
    U.beaker(g, bx, by, bw, bh, { color: col, level: 0.68, t: t });
    if (on) {                                           // gentle swirl
      g.strokeStyle = 'rgba(255,255,255,0.25)'; g.lineWidth = 2;
      for (i = 0; i < 3; i++) {
        g.beginPath(); g.arc(bx + bw / 2, by + bh * 0.62, 20 + i * 14, t * 2 + i, t * 2 + i + 2); g.stroke();
      }
    }
    if (sudden && on && k >= 1) text(g, 'SUDDEN!', bx + bw / 2, 56, 18, ACCENT, 'center', true);
    swatch(g, 400, 100, from, 'start');
    swatch(g, 400, 126, to, 'end');
    // progress toward the change
    var px = 400, py = 190, pw = 260;
    text(g, sudden ? 'waiting for the colour to flip' : 'how far the change has gone', px, py - 14, 12, DIM, 'left');
    g.fillStyle = '#0b0d10'; g.fillRect(px, py, pw, 16);
    g.fillStyle = rgb(col); g.fillRect(px, py, pw * k, 16);
    g.strokeStyle = GLASS; g.lineWidth = 2; g.strokeRect(px, py, pw, 16);
    text(g, on ? fx(tm, 1) + ' s of ' + fx(total, 1) + ' s' : 'gate is off: colour reset', px, py + 34, 14, on ? INK : DIM, 'left', true);
    U.board(g, 530, 290, 70, 0, O);
    U.hint(g, W, H, on ? (sudden ? 'Watch the clock: nothing happens, then the colour flips at once' : 'Watch the colour slowly change') :
                         'Start the reaction (turn the gate on) and watch the colour');
  };

  // ------------------------------------------------------------- equilibrium
  K.equilibrium = function (g, W, H, s, t, O) {
    var p = s.p || {}, T = num(rd(O, 'Temperature'), 25), pos = clamp(num(rd(O, 'Equilibrium position'), 0), 0, 100) / 100;
    var col = mix(hx(p.color_cold), hx(p.color_hot), pos), i;
    var bathCol = mix([60, 130, 220], [255, 110, 40], pos);
    text(g, 'WATER BATH', 215, 30, 12, DIM, 'center', true);
    U.beaker(g, 90, 80, 250, 210, { color: bathCol, level: 0.6, t: t, bubbles: pos > 0.7 ? 0.4 : 0 });
    // sealed tube in the bath
    var tx = 180, ty = 60, tw = 70, th = 190;
    g.fillStyle = rgb(col, 0.95); g.fillRect(tx + 2, ty + 20, tw - 4, th - 22);
    g.strokeStyle = GLASS; g.lineWidth = 3;
    g.beginPath(); g.moveTo(tx, ty); g.lineTo(tx, ty + th - 20); g.quadraticCurveTo(tx, ty + th, tx + tw / 2, ty + th);
    g.quadraticCurveTo(tx + tw, ty + th, tx + tw, ty + th - 20); g.lineTo(tx + tw, ty); g.stroke();
    thermometer(g, 305, 70, 130, clamp((T - num(p.t_low, 0) + 20) / ((num(p.t_high, 60) - num(p.t_low, 0)) + 40), 0, 1), [255, 60, 40], null, null);
    text(g, fx(T, 0) + ' °C', 215, 318, 18, INK, 'center', true);
    // molecules: pairs on the cold side, singles on the hot side
    var N = 10, nHot = Math.round(pos * N), mx = 450, my = 90, mw = 220, mh = 150;
    g.fillStyle = 'rgba(255,255,255,0.03)'; g.fillRect(mx, my, mw, mh);
    g.strokeStyle = LINE; g.lineWidth = 1.5; g.strokeRect(mx, my, mw, mh);
    for (i = 0; i < N; i++) {
      var cx = mx + 25 + (i % 5) * 42 + 6 * Math.sin(t * 2 + i), cy = my + 38 + Math.floor(i / 5) * 70 + 6 * Math.cos(t * 2.3 + i);
      if (i < nHot) {
        g.fillStyle = rgb(hx(p.color_hot)); g.beginPath(); g.arc(cx - 7, cy, 8, 0, 2 * Math.PI); g.fill();
        g.beginPath(); g.arc(cx + 9, cy + 5, 8, 0, 2 * Math.PI); g.fill();
      } else {
        g.fillStyle = rgb(hx(p.color_cold)); g.beginPath(); g.arc(cx - 6, cy, 8, 0, 2 * Math.PI); g.fill();
        g.beginPath(); g.arc(cx + 6, cy, 8, 0, 2 * Math.PI); g.fill();
        line(g, cx - 6, cy, cx + 6, cy, '#10141a', 3);
      }
    }
    swatch(g, mx, my + mh + 22, hx(p.color_cold), 'cold form (joined)');
    swatch(g, mx + 130, my + mh + 22, hx(p.color_hot), 'hot form (split)');
    text(g, fx(pos * 100, 0) + '% toward the hot form', mx + mw / 2, my + mh + 52, 14, INK, 'center', true);
    U.board(g, 560, 340, 56, 0, O);
    U.hint(g, W, H, 'Turn the knob: hotter shifts the colour toward the hot form, colder shifts it back');
  };

  // --------------------------------------------------------- state_of_matter
  K.state_of_matter = function (g, W, H, s, t, O) {
    var p = s.p || {}, T = num(rd(O, 'Temperature'), num(p.start_c, -20)), phase = rd(O, 'State') || 'solid';
    var col = hx(p.color), i;
    var lo = Math.min(num(p.start_c, -20), num(p.melt_c, 0) - 30), hi = Math.max(num(p.boil_c, 100) + 40, lo + 50);
    var bx = 130, by = 66, bw = 190, bh = 186, ph = phase === 'solid' ? 0 : phase === 'liquid' ? 1 : 2;
    text(g, 'PARTICLES IN THE BEAKER', bx + bw / 2, 30, 12, DIM, 'center', true);
    burner(g, bx + bw / 2, 372, clamp((T - lo) / (hi - lo), 0.04, 1) * 0.35, t, [255, 90, 20], [255, 200, 60], 16);
    line(g, bx - 10, by + bh + 12, bx + bw + 10, by + bh + 12, GLASS, 3);
    U.beaker(g, bx, by, bw, bh, { color: ph === 1 ? mix([20, 30, 45], col, 0.18) : null, level: 0.62, t: t, glow: 0 });
    var n = 30, heat = clamp((T - lo) / (hi - lo), 0, 1);
    g.fillStyle = rgb(col);
    for (i = 0; i < n; i++) {
      var x, y;
      if (ph === 0) {                                   // lattice, vibrating in place
        x = bx + 30 + (i % 6) * 26 + 2.5 * heat * Math.sin(t * 20 + i * 2); y = by + bh - 24 - Math.floor(i / 6) * 24 + 2.5 * heat * Math.cos(t * 17 + i);
      } else if (ph === 1) {                            // close together, sliding past
        x = bx + 30 + (i % 6) * 26 + 10 * Math.sin(t * 2.2 + i * 1.7) + 6 * Math.sin(t * 5 + i);
        y = by + bh - 20 - Math.floor(i / 6) * 22 - 4 * Math.abs(Math.sin(t * 1.5 + i)) + 4 * Math.cos(t * 3 + i * 2);
      } else {                                          // far apart, fast, bouncing off the walls
        var sx = 1.4 + rnd(i) * 1.2, sy = 1.2 + rnd(i + 50) * 1.4;
        var u = (rnd(i + 9) * 2 + t * sx * 0.55) % 2, v = (rnd(i + 19) * 2 + t * sy * 0.5) % 2;
        x = bx + 10 + (u > 1 ? 2 - u : u) * (bw - 20); y = by + 14 + (v > 1 ? 2 - v : v) * (bh - 28);
      }
      g.beginPath(); g.arc(x, y, 7, 0, 2 * Math.PI); g.fill();
    }
    text(g, phase.toUpperCase(), bx + bw / 2, 48, 20, ACCENT, 'center', true);
    // thermometer with the melting and boiling points
    var tx = 400, tt = 60, thh = 230;
    thermometer(g, tx, tt, thh, (T - lo) / (hi - lo), [255, 60, 40], null, null);
    function mark(v, label) {
      var yy = tt + thh - thh * clamp((v - lo) / (hi - lo), 0, 1);
      line(g, tx - 14, yy, tx + 14, yy, DIM, 2);
      text(g, label + ' ' + fx(v, 0) + ' °C', tx + 20, yy, 12, DIM, 'left');
    }
    mark(num(p.melt_c, 0), 'melts'); mark(num(p.boil_c, 100), 'boils');
    var ty = tt + thh - thh * clamp((T - lo) / (hi - lo), 0, 1);
    g.fillStyle = ACCENT; g.beginPath(); g.moveTo(tx - 8, ty); g.lineTo(tx - 22, ty - 7); g.lineTo(tx - 22, ty + 7); g.closePath(); g.fill();
    text(g, fx(T, 0) + ' °C', tx, tt + thh + 36, 18, INK, 'center', true);
    U.board(g, 600, 120, 100, 0, O);
    text(g, ph === 0 ? 'fixed in place' : ph === 1 ? 'sliding past each other' : 'flying apart', 600, 190, 13, DIM, 'center');
    U.hint(g, W, H, 'Turn the knob to turn the burner up or down: watch the particles change state');
  };

  // --------------------------------------------------------------- diffusion
  K.diffusion = function (g, W, H, s, t, O) {
    var p = s.p || {}, st = s.st || {}, x = clamp(num(st.x, 0), 0, 1.6), on = !!s.on, col = hx(p.color), i;
    var bx = 70, by = 70, bw = 330, bh = 230, pct = clamp(num(rd(O, 'Spread'), x * 100), 0, 100);
    text(g, 'DIFFUSION IN WATER', bx + bw / 2, 30, 12, DIM, 'center', true);
    U.beaker(g, bx, by, bw, bh, { color: [150, 200, 235], level: 0.92, t: t });
    var ox = bx + 14, oy = by + bh - 14, reach = x * 1.6 * Math.sqrt(bw * bw + bh * bh) * 0.5 + 3;
    if (on || x > 0) {
      for (i = 0; i < 70; i++) {                         // particles scattered within the reach
        var rr = Math.sqrt(rnd(i + 1)) * reach, an = rnd(i + 80) * Math.PI / 2;
        var px = ox + Math.cos(an) * rr + 4 * Math.sin(t * 3 + i), py = oy - Math.sin(an) * rr + 4 * Math.cos(t * 2.6 + i * 1.3);
        px = clamp(px, bx + 6, bx + bw - 6); py = clamp(py, by + 20, by + bh - 6);
        g.fillStyle = rgb(col, 0.55); g.beginPath(); g.arc(px, py, 8, 0, 2 * Math.PI); g.fill();
      }
    }
    g.fillStyle = rgb(col); g.fillRect(ox - 8, oy - 8, 16, 16);                       // the crystal
    text(g, 'crystal', ox + 14, oy - 22, 11, INK, 'left');
    text(g, 'spread ' + fx(pct, 0) + ' %', bx + bw / 2, by + bh + 28, 18, INK, 'center', true);
    g.fillStyle = '#0b0d10'; g.fillRect(bx, by + bh + 42, bw, 10);
    g.fillStyle = rgb(col); g.fillRect(bx, by + bh + 42, bw * pct / 100, 10);
    U.board(g, 560, 120, 110, 0, O);
    text(g, 'colour spreads from one corner', 560, 190, 12, DIM, 'center');
    if (p.temp_source === 'knob') text(g, fx(num(rd(O, 'Temperature'), 25), 0) + ' °C: hotter spreads faster', 560, 210, 12, INK, 'center');
    U.hint(g, W, H, !on ? 'Start the diffusion (turn the gate on)' : p.temp_source === 'knob' ? 'Turn the knob to warm the water: it spreads faster' : 'Watch the particles spread out from the crystal');
  };

  // ------------------------------------------------------------ gas_pressure
  K.gas_pressure = function (g, W, H, s, t, O) {
    var p = s.p || {}, v = clamp(num(rd(O, 'Volume'), 100) / 100, 0.2, 1), P = num(rd(O, 'Pressure'), 1 / v), i;
    var cx0 = 70, cy = 150, ch = 110, cl = 360, col = hx(p.color);
    var px = cx0 + cl * v;                               // the piston
    text(g, 'CYLINDER AND PISTON', cx0 + cl / 2, 30, 12, DIM, 'center', true);
    g.fillStyle = 'rgba(255,255,255,0.04)'; g.fillRect(cx0, cy, cl, ch);
    g.strokeStyle = GLASS; g.lineWidth = 4;
    g.beginPath(); g.moveTo(cx0 + cl + 20, cy); g.lineTo(cx0, cy); g.lineTo(cx0, cy + ch); g.lineTo(cx0 + cl + 20, cy + ch); g.stroke();
    g.fillStyle = '#556070'; g.fillRect(px - 8, cy + 3, 12, ch - 6);
    line(g, px + 4, cy + ch / 2, px + 70, cy + ch / 2, GLASS, 5);
    g.fillStyle = '#3a4350'; g.fillRect(px + 70, cy + 20, 14, ch - 40);                // the hand or book
    text(g, 'hand', px + 77, cy + ch + 12, 11, DIM, 'center');
    // particles bouncing inside the volume; faster hits as it shrinks
    var n = 18, hit = 0;
    for (i = 0; i < n; i++) {
      var sx = 1.1 + rnd(i) * 1.0, sy = 0.9 + rnd(i + 40) * 1.2, width = px - 8 - cx0 - 14, hh = ch - 20;
      var u = (rnd(i + 9) * 2 + t * sx * 0.9) % 2, w = (rnd(i + 19) * 2 + t * sy * 0.8) % 2;
      var xx = cx0 + 8 + (u > 1 ? 2 - u : u) * width, yy = cy + 10 + (w > 1 ? 2 - w : w) * hh;
      g.fillStyle = rgb(col); g.beginPath(); g.arc(xx, yy, 5, 0, 2 * Math.PI); g.fill();
      if (xx > px - 8 - 16) hit++;
    }
    // volume dimension line
    var dy = cy + ch + 34;
    line(g, cx0, dy, px - 8, dy, DIM, 2); line(g, cx0, dy - 6, cx0, dy + 6, DIM, 2); line(g, px - 8, dy - 6, px - 8, dy + 6, DIM, 2);
    text(g, 'volume V = ' + fx(v * 100, 0) + ' %', (cx0 + px - 8) / 2, dy + 16, 13, INK, 'center', true);
    // pressure gauge on the end wall
    U.gauge(g, 160, 100, 36, clamp((P - 3) / 2, -1, 1), 'P = ' + fx(P, 2) + ' atm', ACCENT);
    line(g, 160, 100, 160, cy, GLASS, 3);
    // the board looks at the hand through the distance sensor
    U.board(g, 560, 200, 100, 0, O);
    var dm = I_dist(s);
    text(g, dm == null ? 'nothing in front' : 'hand ' + fx(dm / 10, 0) + ' cm away', 560, 268, 13, dm == null ? DIM : INK, 'center');
    if (p.volume_source !== 'knob') U.arrow(g, 500, 200, px + 90, 200, 'rgba(255,179,0,0.5)', 2);
    text(g, 'P x V = ' + fx(num(rd(O, 'P x V'), P * v), 2), 560, 100, 14, INK, 'center', true);
    text(g, 'smaller volume: more hits, higher pressure', 560, 124, 11, DIM, 'center');
    U.hint(g, W, H, p.volume_source === 'knob' ? 'Turn the knob to push the piston in' : 'Move your hand toward the board to push the piston in; pull away to let it out');
  };
  function I_dist(s) { return s && s.I && s.I.dist != null && isFinite(s.I.dist) ? s.I.dist : null; }

  // ---------------------------------------------------------------- half_life
  var HIST = { st: null, pts: [], last: -1 };
  K.half_life = function (g, W, H, s, t, O) {
    var p = s.p || {}, st = s.st || {}, alive = st.alive || [1, 1, 1, 1, 1, 1, 1, 1, 1], col = hx(p.color), i;
    var T = Math.max(0.5, num(p.half_life_s, 5)), tm = num(rd(O, 'Time'), 0), n = num(rd(O, 'Nuclei left'), 9);
    if (HIST.st !== st || tm < HIST.last) { HIST.st = st; HIST.pts = []; HIST.last = -1; }
    if (tm - HIST.last >= 0.1 || HIST.last < 0) { HIST.pts.push([tm, n]); HIST.last = tm; if (HIST.pts.length > 1500) HIST.pts.shift(); }
    text(g, 'NINE NUCLEI', 140, 30, 12, DIM, 'center', true);
    for (i = 0; i < 9; i++) {
      var cx = 60 + (i % 3) * 80, cy = 80 + Math.floor(i / 3) * 70, on = alive[i];
      if (on) {
        g.fillStyle = rgb(col, 0.2 + 0.1 * Math.sin(t * 4 + i)); g.beginPath(); g.arc(cx, cy, 30, 0, 2 * Math.PI); g.fill();
        g.fillStyle = rgb(col); g.beginPath(); g.arc(cx, cy, 22, 0, 2 * Math.PI); g.fill();
        text(g, '+', cx, cy, 20, '#10141a', 'center', true);
      } else {
        g.fillStyle = '#242a33'; g.beginPath(); g.arc(cx, cy, 22, 0, 2 * Math.PI); g.fill();
        g.strokeStyle = LINE; g.lineWidth = 2; g.stroke();
        text(g, 'x', cx, cy, 16, LINE, 'center', true);
      }
    }
    U.board(g, 140, 322, 56, 0, O);
    text(g, 'same nine on the board', 230, 322, 11, DIM, 'left');
    // N against time
    var gx = 360, gy = 56, gw = 320, gh = 220, tmax = Math.max(4 * T, tm * 1.1, 4);
    axes(g, gx, gy, gw, gh, tmax, 9, 'time (s)', 'nuclei left, N', 4, 9);
    g.strokeStyle = 'rgba(255,179,0,0.5)'; g.lineWidth = 2; g.beginPath();                    // the expected curve
    for (i = 0; i <= 60; i++) {
      var tt = tmax * i / 60, xx = gx + gw * i / 60, yy = gy + gh - gh * 9 * Math.pow(0.5, tt / T) / 9;
      if (i === 0) g.moveTo(xx, yy); else g.lineTo(xx, yy);
    }
    g.stroke();
    g.strokeStyle = rgb(col); g.lineWidth = 3; g.beginPath();
    var pts = HIST.pts;
    for (i = 0; i < pts.length; i++) {
      var px = gx + gw * clamp(pts[i][0] / tmax, 0, 1), py = gy + gh - gh * pts[i][1] / 9;
      if (i === 0) g.moveTo(px, py); else g.lineTo(px, py);
    }
    g.stroke();
    if (pts.length) { var lp = pts[pts.length - 1]; g.fillStyle = INK; g.beginPath(); g.arc(gx + gw * clamp(lp[0] / tmax, 0, 1), gy + gh - gh * lp[1] / 9, 5, 0, 2 * Math.PI); g.fill(); }
    var hx2 = gx + gw * clamp(T / tmax, 0, 1);
    line(g, hx2, gy + gh, hx2, gy + gh - gh * 4.5 / 9, DIM, 1.5);
    text(g, 'half-life ' + fx(T, 1) + ' s', hx2 + 6, gy + gh - 12, 11, DIM, 'left');
    text(g, 'N = ' + fx(n, 0) + ' of 9     t = ' + fx(tm, 1) + ' s', gx + gw / 2, gy + gh + 46, 15, INK, 'center', true);
    text(g, 'orange line: expected 9 x (1/2)^(t / half-life)', gx + gw / 2, gy + gh + 66, 11, DIM, 'center');
    U.hint(g, W, H, n <= 0 ? 'All decayed: press button ' + num(p.restart_button, 1) + ' to start again' : 'Listen for the clicks: each one is a nucleus decaying. Button ' + num(p.restart_button, 1) + ' restarts');
  };

  // ------------------------------------------------------------ specific_heat
  var HEAT = {
    water: ['Water', 4200, 100, [90, 160, 230]], oil: ['Oil', 2000, 300, [215, 175, 60]], sand: ['Sand', 800, 300, [215, 185, 115]],
    alcohol: ['Alcohol', 2400, 78, [190, 215, 225]], iron: ['Iron', 450, 300, [140, 146, 156]], copper: ['Copper', 390, 300, [205, 125, 75]]
  };
  K.specific_heat = function (g, W, H, s, t, O) {
    var p = s.p || {}, st = s.st || {}, on = !!s.on, i, j;
    var sub = [HEAT[p.substance_a] || HEAT.water, HEAT[p.substance_b] || HEAT.oil], names = [sub[0][0], sub[1][0]];
    if (names[0] === names[1]) { names[0] += ' A'; names[1] += ' B'; }
    var T = st.T || [num(p.start_c, 20), num(p.start_c, 20)], boil = st.boil || [false, false];
    var cxs = [130, 330], by = 90, bw = 120, bh = 150, lo = 0, hi = 110;
    text(g, 'TWO IDENTICAL HEATERS', 230, 28, 12, DIM, 'center', true);
    for (j = 0; j < 2; j++) {
      var cx = cxs[j], base = sub[j][3], tc = mix(base, heatCol(T[j] / 100), 0.35);
      burner(g, cx, 372, on ? 0.35 : 0, t, [255, 90, 20], [255, 200, 60], 16);
      line(g, cx - 70, by + bh + 12, cx + 70, by + bh + 12, GLASS, 3);
      U.beaker(g, cx - bw / 2, by, bw, bh, { color: tc, level: 0.6, t: t, bubbles: boil[j] ? 1 : 0 });
      text(g, names[j], cx, by - 18, 15, INK, 'center', true);
      text(g, 'c = ' + sub[j][1] + ' J/(kg K)', cx, by - 2, 11, DIM, 'center');
      thermometer(g, cx + bw / 2 + 28, by + 20, 120, (T[j] - lo) / (hi - lo), heatCol(T[j] / 100), null, null);
      text(g, fx(T[j], 1) + ' °C', cx + bw / 2 + 28, by + bh + 36, 14, INK, 'center', true);
      if (boil[j]) text(g, 'boiling: stays at ' + sub[j][2] + ' °C', cx, by + bh + 58, 12, '#ff8a65', 'center');
    }
    // the board's left and right columns show the two temperatures
    U.board(g, 580, 120, 100, 0, O);
    text(g, 'left column: ' + names[0], 580, 186, 11, DIM, 'center');
    text(g, 'right column: ' + names[1], 580, 202, 11, DIM, 'center');
    text(g, 'heaters ' + (on ? 'on' : 'off'), 580, 236, 15, on ? ACCENT : DIM, 'center', true);
    text(g, fx(num(rd(O, 'Heating time'), 0), 1) + ' s', 580, 262, 14, INK, 'center');
    text(g, 'Q = Pt = ' + fx(num(rd(O, 'Heat given to each Q = Pt'), 0), 0) + ' J each', 580, 284, 12, DIM, 'center');
    text(g, fx(num(p.mass_g, 100), 0) + ' g each, ' + fx(num(p.power_w, 100), 0) + ' W', 580, 304, 12, DIM, 'center');
    U.hint(g, W, H, on ? 'Same heat, same mass: the smaller specific heat warms faster. Press button ' + num(p.reset_button, 3) + ' to cool both' :
                         'Press button 1 to switch the heaters on');
  };
})(typeof window !== 'undefined' ? window : globalThis);
