/* A stand-in for a 2D canvas context that records what is drawn, in device pixels.
 *
 * Used where there is no browser: tools/preview.py replays the record with Pillow to
 * make a PNG, and the tests use it to check that every scene draws without throwing.
 * Transforms are applied here and curves are flattened to line segments, so the
 * record is only polygons, polylines and text.
 */
function RecordingContext(W, H) {
  var ops = [], m = [1, 0, 0, 1, 0, 0], stack = [], path = [], sub = null;
  var g = { fillStyle: '#000', strokeStyle: '#000', lineWidth: 1, globalAlpha: 1, font: '10px sans-serif',
            textAlign: 'start', textBaseline: 'alphabetic', lineCap: 'butt', lineJoin: 'miter',
            canvas: { width: W, height: H }, ops: ops };
  var STATE = ['fillStyle', 'strokeStyle', 'lineWidth', 'globalAlpha', 'font', 'textAlign', 'textBaseline', 'lineCap', 'lineJoin'];
  function P(x, y) { return [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]]; }
  function unit() { return Math.sqrt(Math.abs(m[0] * m[3] - m[1] * m[2])); }
  function color(s) {                                 // a gradient is recorded as its middle stop
    if (s && s.stops) return s.stops.length ? String(s.stops[Math.floor(s.stops.length / 2)][1]) : '#000';
    return String(s);
  }
  function paths() { return path.filter(function (p) { return p.length > 1; }).map(function (p) { return p.slice(); }); }
  function mul(a, b, c, d, e, f) {
    m = [m[0] * a + m[2] * b, m[1] * a + m[3] * b, m[0] * c + m[2] * d, m[1] * c + m[3] * d,
         m[0] * e + m[2] * f + m[4], m[1] * e + m[3] * f + m[5]];
  }
  var last = [0, 0];
  g.save = function () { var s = { m: m.slice() }; STATE.forEach(function (k) { s[k] = g[k]; }); stack.push(s); };
  g.restore = function () { var s = stack.pop(); if (!s) return; m = s.m; STATE.forEach(function (k) { g[k] = s[k]; }); };
  g.translate = function (x, y) { mul(1, 0, 0, 1, x, y); };
  g.rotate = function (a) { var c = Math.cos(a), s = Math.sin(a); mul(c, s, -s, c, 0, 0); };
  g.scale = function (x, y) { mul(x, 0, 0, y, 0, 0); };
  g.transform = mul;
  g.setTransform = function (a, b, c, d, e, f) { m = a == null ? [1, 0, 0, 1, 0, 0] : [a, b, c, d, e, f]; };
  g.resetTransform = function () { m = [1, 0, 0, 1, 0, 0]; };
  g.beginPath = function () { path = []; sub = null; };
  g.moveTo = function (x, y) { sub = [P(x, y)]; path.push(sub); last = [x, y]; };
  g.lineTo = function (x, y) { if (!sub) { g.moveTo(x, y); return; } sub.push(P(x, y)); last = [x, y]; };
  g.closePath = function () { if (sub && sub.length > 1) { sub.push(sub[0].slice()); } };
  g.rect = function (x, y, w, h) { g.moveTo(x, y); g.lineTo(x + w, y); g.lineTo(x + w, y + h); g.lineTo(x, y + h); g.closePath(); };
  g.roundRect = function (x, y, w, h) { g.rect(x, y, w, h); };
  g.ellipse = function (cx, cy, rx, ry, rot, a0, a1, ccw) {
    var d = a1 - a0;
    if (ccw) { if (d > 0) d -= 2 * Math.PI; if (d < -2 * Math.PI) d = -2 * Math.PI; }
    else { if (d < 0) d += 2 * Math.PI; if (d > 2 * Math.PI) d = 2 * Math.PI; }
    var n = Math.max(6, Math.ceil(Math.abs(d) / (Math.PI / 18))), c = Math.cos(rot || 0), s = Math.sin(rot || 0);
    for (var i = 0; i <= n; i++) {
      var a = a0 + d * i / n, ex = rx * Math.cos(a), ey = ry * Math.sin(a);
      var x = cx + ex * c - ey * s, y = cy + ex * s + ey * c;
      if (i === 0 && !sub) g.moveTo(x, y); else g.lineTo(x, y);
    }
  };
  g.arc = function (cx, cy, r, a0, a1, ccw) { g.ellipse(cx, cy, r, r, 0, a0, a1, ccw); };
  g.arcTo = function (x1, y1, x2, y2) { g.lineTo(x1, y1); g.lineTo(x2, y2); };
  g.quadraticCurveTo = function (cx, cy, x, y) {
    var x0 = last[0], y0 = last[1];
    for (var i = 1; i <= 12; i++) {
      var t = i / 12, u = 1 - t;
      g.lineTo(u * u * x0 + 2 * u * t * cx + t * t * x, u * u * y0 + 2 * u * t * cy + t * t * y);
    }
  };
  g.bezierCurveTo = function (c1x, c1y, c2x, c2y, x, y) {
    var x0 = last[0], y0 = last[1];
    for (var i = 1; i <= 16; i++) {
      var t = i / 16, u = 1 - t;
      g.lineTo(u * u * u * x0 + 3 * u * u * t * c1x + 3 * u * t * t * c2x + t * t * t * x,
               u * u * u * y0 + 3 * u * u * t * c1y + 3 * u * t * t * c2y + t * t * t * y);
    }
  };
  g.fill = function () { ops.push({ op: 'fill', paths: paths(), color: color(g.fillStyle), alpha: g.globalAlpha }); };
  g.stroke = function () {
    ops.push({ op: 'stroke', paths: paths(), color: color(g.strokeStyle), alpha: g.globalAlpha, width: g.lineWidth * unit() });
  };
  function box(x, y, w, h) { return [[P(x, y), P(x + w, y), P(x + w, y + h), P(x, y + h), P(x, y)]]; }
  g.fillRect = function (x, y, w, h) { ops.push({ op: 'fill', paths: box(x, y, w, h), color: color(g.fillStyle), alpha: g.globalAlpha }); };
  g.strokeRect = function (x, y, w, h) {
    ops.push({ op: 'stroke', paths: box(x, y, w, h), color: color(g.strokeStyle), alpha: g.globalAlpha, width: g.lineWidth * unit() });
  };
  g.clearRect = function (x, y, w, h) { ops.push({ op: 'fill', paths: box(x, y, w, h), color: '#000000', alpha: 1 }); };
  function px() { var q = /(\d+(?:\.\d+)?)px/.exec(g.font); return q ? +q[1] : 10; }
  g.fillText = function (s, x, y) {
    ops.push({ op: 'text', text: String(s), at: P(x, y), size: px() * unit(), align: g.textAlign, baseline: g.textBaseline,
               color: color(g.fillStyle), alpha: g.globalAlpha, bold: /bold|[6-9]00/.test(g.font),
               angle: Math.atan2(m[1], m[0]) });
  };
  g.strokeText = function () {};
  g.measureText = function (s) { return { width: String(s).length * px() * 0.55 }; };
  function gradient() { return { stops: [], addColorStop: function (o, c) { this.stops.push([o, c]); this.stops.sort(function (a, b) { return a[0] - b[0]; }); } }; }
  g.createLinearGradient = gradient; g.createRadialGradient = gradient;
  g.setLineDash = function () {}; g.clip = function () {}; g.drawImage = function () {};
  return g;
}
