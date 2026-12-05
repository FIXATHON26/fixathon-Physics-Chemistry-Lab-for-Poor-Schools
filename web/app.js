/* The page: pick an experiment (or a teacher asks for a new one), engine tick, board or simulator out. */
(function () {
  'use strict';

  var $ = function (id) { return document.getElementById(id); };
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;       // model text never goes in as HTML
    return n;
  }
  function clamp(x, a, b) { return x < a ? a : x > b ? b : x; }
  function hex2(v) { v = Math.round(clamp(v, 0, 255)); return (v < 16 ? '0' : '') + v.toString(16); }
  function hexOf(c) { return hex2(c[0]) + hex2(c[1]) + hex2(c[2]); }
  // An LED at 30 % drive still looks bright; a screen pixel at 30 % looks dark.
  function screenColor(c) {
    function g(v) { return Math.round(255 * Math.pow(clamp(v, 0, 255) / 255, 0.55)); }
    return 'rgb(' + g(c[0]) + ',' + g(c[1]) + ',' + g(c[2]) + ')';
  }

  var eng = null, plan = null, zoneEffects = {}, wantZones = false;

  // Words for the printed sheet and for sharing boards between groups. (The rest of the page's
  // words are where they were written; this is the place to translate for these parts.)
  var TEXT = {
    sheetSetup: 'Setting up the board',
    sheetDo: 'Do it',
    sheetHonesty: 'Real or simulated',
    sheetScience: 'The science',
    sheetThink: 'Think about it',
    sheetPitfalls: 'What can go wrong, and how to spot it',
    sheetPredict: 'Predict first, then measure',
    sheetMine: function (unit) { return 'My prediction' + (unit ? ' (' + unit + ')' : '') + ': ______________'; },
    sheetMeasured: function (unit) { return 'The board measured' + (unit ? ' (' + unit + ')' : '') + ': ______________'; },
    sheetReadout: function (unit) { return 'The readout shows' + (unit ? ' (' + unit + ')' : '') + ': ______________'; },
    sheetShown: function (unit) { return 'The page shows' + (unit ? ' (' + unit + ')' : '') + ': ______________'; },
    sheetWhy: 'Why they differ: ____________________________________________',
    sheetRotation: 'Who measures when',
    pitfalls: 'What can go wrong',
    group: function (n) { return 'Group ' + n; },
    board: function (n) { return 'Board ' + n; },
    round: function (n) { return 'Round ' + n; },
    measures: function (board) { return 'Measures on ' + board; },
    predicts: 'Predicts: writes a prediction for the next turn',
    rotationSummary: function (groups, boards, rounds, minutes) {
      return groups + (groups === 1 ? ' group, ' : ' groups, ') + boards + (boards === 1 ? ' board: ' : ' boards: ') +
        rounds + (rounds === 1 ? ' round' : ' rounds') + (minutes > 0 ? ', about ' + Math.round(rounds * minutes * 10) / 10 + ' minutes in all' : '') + '.';
    }
  };

  // ------------------------------------------------------------- notices
  function notice(text) {
    var n = $('notice');
    n.hidden = !text;
    n.textContent = text || '';
  }

  // ------------------------------------------------------- simulated inputs
  // Index 0, 1 = buttons 1 and 2; index 2 = the knob's push, which is "button 3".
  var sim = { knob: 0, down: [false, false, false], presses: [0, 0, 0], shakeUntil: 0, fallUntil: 0, shaking: false, pouring: false };
  function press(i) { if (!sim.down[i]) { sim.down[i] = true; sim.presses[i]++; } audioInit(); }
  function release(i) { sim.down[i] = false; }

  function simInputs(now) {
    var roll = (sim.pouring ? 85 : +$('sRoll').value) * Math.PI / 180, pitch = +$('sPitch').value * Math.PI / 180;
    var ay = Math.sin(roll), ax = Math.sin(pitch) * Math.cos(roll), az = Math.cos(roll) * Math.cos(pitch);
    var gx = 0, gz = +$('sSpin').value;
    if ($('doSwing').checked) gx = 70 * Math.sin(2 * Math.PI * now / 1.42);       // a 50 cm pendulum
    if (now < sim.fallUntil) { ax = 0; ay = 0; az = 0.03; }
    else if (sim.shaking || now < sim.shakeUntil) { ax += Math.random() * 2 - 1; az += 1.6; }
    var d = +$('sDist').value;
    return { dist: d >= 1500 ? null : d, ax: ax, ay: ay, az: az, gx: gx, gy: 0, gz: gz };
  }

  // A made-up depth picture for the simulator, marked zones_sim so the drawing says so: a flat
  // wall at the Distance slider (none at its far end, as for the distance) and a ball half as
  // far away, which the two Tilt sliders move across the 8 x 8 zones.
  function simZones() {
    var d = +$('sDist').value, wallMm = d >= 1500 ? 0 : d, z = [];
    var cx = 3.5 + 3.5 * Math.sin(+$('sRoll').value * Math.PI / 180), cy = 3.5 + 3.5 * Math.sin(+$('sPitch').value * Math.PI / 180);
    for (var i = 0; i < 64; i++) {
      var dx = i % 8 - cx, dy = Math.floor(i / 8) - cy;
      z.push(dx * dx + dy * dy <= 4 ? Math.round((wallMm || 1500) / 2) : wallMm);
    }
    return z;
  }

  // --------------------------------------------------------------- board
  var board = { port: null, reader: null, writer: null, connected: false, last: null, knob0: 0,
                busy: false, busyAt: 0, sent: {}, warned: false, link: null, zones: null, events: [] };
  var enc = new TextEncoder();

  // What the page knows about the line from the board: its clock, when lines arrived, and whether
  // the lines are live yet (see onLine). `raw` is the board's last millis(), `dev` the same time in
  // seconds counted on from the first line, `host` when the last line arrived.
  var UINT32 = 4294967296;
  function newLink() { return { raw: null, dev: 0, host: 0, live: false, hostGaps: [], devGaps: [], silent: false }; }
  var GAP_HISTORY = 64;                                  // intervals kept to learn the usual one
  // How long a wait must be before it is not an ordinary interval: longer than the longest recent one
  // by a whole median interval, i.e. at least one more line than usual is missing.
  function silentAfter(gaps) { return Math.max.apply(null, gaps) + window.LabEngine.median(gaps); }
  function remember(gaps, g) { gaps.push(g); if (gaps.length > GAP_HISTORY) gaps.shift(); }
  function boardLive() { return board.connected && !!board.last && !board.link.silent; }

  function setBoardUi() {
    var silent = board.connected && board.link && board.link.silent;
    $('boardState').textContent = silent ? 'Board silent' : board.connected ? 'Board connected' : 'Simulator';
    $('boardState').className = 'pill' + (board.connected && !silent ? ' on' : '');
    $('connect').textContent = board.connected ? 'Disconnect board' : 'Connect board';
    $('sensorMode').textContent = boardLive() ? '(from the board)' : '(simulated: drag the sliders)';
    ['sDist', 'sRoll', 'sPitch', 'sSpin'].forEach(function (id) {
      $(id).parentNode.classList.toggle('live', boardLive());
    });
  }

  async function connect() {
    if (board.connected) { await disconnect(); return; }
    if (!navigator.serial) {
      notice('This browser has no Web Serial. Open http://localhost:8000 in Chrome or Edge on a computer.');
      return;
    }
    try {
      var port = await navigator.serial.requestPort();
      await port.open({ baudRate: 115200 });
      try { await port.setSignals({ dataTerminalReady: true, requestToSend: false }); } catch (e) { /* not all ports have the lines */ }
      board.port = port;
      board.writer = port.writable.getWriter();
      board.connected = true; board.last = null; board.sent = {}; board.busy = false; board.warned = false; board.zones = null;
      board.events = [];
      board.link = newLink(); eng.restartTiming();
      setBoardUi(); notice('');
      readLoop(port);
      setTimeout(function () {
        if (board.connected && !board.last) {
          notice('The board is sending nothing. Flash the firmware first (atech upload firmware) and close any other program using the serial port.');
        }
      }, 3000);
    } catch (e) {
      if (e && e.name !== 'NotFoundError') notice('Could not connect to the board: ' + (e.message || e));
    }
  }

  async function disconnect() {
    var was = board.connected;
    board.connected = false;
    try { if (board.reader) await board.reader.cancel(); } catch (e) { /* already closed */ }
    try { if (board.writer) board.writer.releaseLock(); } catch (e) { /* already released */ }
    try { if (board.port) await board.port.close(); } catch (e) { /* unplugged */ }
    board.port = board.reader = board.writer = null; board.last = null; board.events = [];
    eng.restartTiming();
    if (was) setBoardUi();
  }

  async function readLoop(port) {
    var dec = new TextDecoder(), buf = '', reader = port.readable.getReader();
    board.reader = reader;
    try {
      for (;;) {
        var r = await reader.read();
        if (r.done) break;
        buf += dec.decode(r.value, { stream: true });
        var i;
        while ((i = buf.indexOf('\n')) >= 0) { onLine(buf.slice(0, i)); buf = buf.slice(i + 1); }
        if (buf.length > 20000) buf = '';
      }
    } catch (e) { /* unplugged mid-read */ }
    try { reader.releaseLock(); } catch (e) { /* ignore */ }
    if (board.connected) { await disconnect(); notice('The board was disconnected.'); }
  }

  function onLine(line) {
    line = line.trim();
    if (line.charAt(0) !== '{') return;
    var m;
    try { m = JSON.parse(line); } catch (e) { return; }
    var p = m.payload || {};
    if (m.type === 'ack') {
      board.busy = false;
      if (p.ok === false && !board.warned) {
        board.warned = true;
        notice('The board does not know the lab commands (' + (p.error || '') + '). Flash the firmware first: atech upload firmware.');
      }
    } else if (m.type === 'event' && p.key === 's' && Array.isArray(p.value) && p.value.length >= 12) {
      var v = p.value;
      if (v.length < 14) {
        if (!board.warned) { board.warned = true; notice('The board runs older firmware that sends no clock. Flash the firmware again: atech upload firmware.'); }
        return;
      }
      var L = board.link, at = performance.now() / 1000;
      var step = L.raw == null ? 0 : (v[13] - L.raw + UINT32) % UINT32;     // forward, across a wrap of the 32-bit clock
      if (L.raw != null && step === 0) return;                              // the same line twice
      if (step >= UINT32 / 2) {                                             // the clock went backwards: the board restarted
        L = board.link = newLink(); board.last = null; eng.restartTiming(); step = 0;
        board.sent = {}; board.zones = null;                                // it forgot the lights, the motor, the depth picture
        board.events = [];                                                  // and an event for before is stale
      }
      var first = L.raw == null, devGap = step / 1000, hostGap = first ? 0 : at - L.host;
      L.raw = v[13]; L.dev += devGap; L.host = at;
      if (!L.live) {
        // Opening the port replays the lines the board buffered meanwhile, all at once. They arrive
        // faster than the board sent them; the first line that had to wait for the board is live.
        if (first || hostGap < devGap) return;
        L.live = true; eng.restartTiming();
      } else {
        if (L.devGaps.length && devGap > silentAfter(L.devGaps)) eng.restartTiming();    // lines were lost
        if (L.silent) { L.silent = false; eng.restartTiming(); setBoardUi(); notice(''); }
      }
      if (!L.hostGaps.length || hostGap <= silentAfter(L.hostGaps)) remember(L.hostGaps, hostGap);
      if (!L.devGaps.length || devGap <= silentAfter(L.devGaps)) remember(L.devGaps, devGap);
      var firstLive = !board.last;
      board.last = { dist: v[0], ax: v[1], ay: v[2], az: v[3], gx: v[4], gy: v[5], gz: v[6], knob: v[7],
                     mask: v[8], presses: [v[9], v[10], v[11]], dev: L.dev };
      if (firstLive) board.knob0 = v[7];
    } else if (m.type === 'event' && p.key === 'z' && Array.isArray(p.value) && p.value.length === 64) {
      board.zones = p.value;               // the depth picture, 0 = no reading; the board sends it only when it changes
    }
  }

  // No line for longer than any recent interval allows: the last reading is old, not live.
  function watchBoard(now) {
    var L = board.link;
    if (!board.connected || !L || !L.live || !L.hostGaps.length || L.silent) return;
    if (now - L.host > silentAfter(L.hostGaps)) {
      L.silent = true; eng.restartTiming(); setBoardUi();
      notice('Board silent: no data from the board. The page is using the simulator until it speaks again. Check the cable.');
    }
  }

  // Text for the board's screen: its font is plain ASCII, and ; and | are the wire's separators.
  var PLAIN = { '₀': '0', '₁': '1', '₂': '2', '₃': '3', '₄': '4', '₅': '5', '₆': '6', '₇': '7', '₈': '8', '₉': '9',
                '²': '2', '³': '3', '°': ' deg', '→': '->', '×': 'x', '÷': '/', '−': '-', '–': '-', '—': '-', '…': '...',
                'μ': 'u', 'θ': 'angle', 'λ': 'wavelength', 'ω': 'w', 'ρ': 'rho', 'π': 'pi', 'Ω': 'ohm', 'Δ': 'd', '½': '1/2',
                '↑': '', '⁺': '+', '⁻': '-', '’': "'", '±': '+-' };
  function plain(text, max) {
    var out = '';
    String(text == null ? '' : text).split('').forEach(function (ch) {
      if (PLAIN[ch] != null) out += PLAIN[ch];
      else if (ch >= ' ' && ch <= '~' && ch !== ';' && ch !== '|' && ch !== '"' && ch !== '\\') out += ch;
    });
    return out.slice(0, max);
  }

  function fxLine(value) { return JSON.stringify({ action: 'fx', value: value }) + '\n'; }
  function sendLine(value) {
    if (!board.connected || !board.writer) return;
    board.busy = true; board.busyAt = performance.now() / 1000;
    board.writer.write(enc.encode(fxLine(value))).catch(function () { disconnect(); });
  }
  // The firmware reads a line of at most this many characters (main.cpp, atechPollAction) and cuts the rest.
  var LINE_MAX = 4096;
  // The firmware takes the page as gone after this long without a line (project.yaml, `hosted`).
  var HOST_QUIET = 1.5;

  // What the board's small screen is sent: the picture (g), its text fallback (d) and the one-shot events
  // (e), all in the firmware's own words. The page's copy of the screen draws from the same strings.
  // A picture or an event that cannot be written (a value that is not a number, or more than the board
  // holds) must not stop the frame: the screen falls back to the text (g0 and d), the event is left out,
  // and a notice says so (once, until it is fixed).
  var screenTrouble = '', SCREEN_TEXT = 'The board screen shows text instead of the picture';
  function screenTokens(O) {
    var BS = window.LabBoardScreen, L = O.lcd, d = null, g = 'g0', e = [], trouble = '';
    if (L) d = 'd' + hexOf(L.color) + ('0' + Math.round(clamp(L.level, 0, 1) * 99)).slice(-2) +
               '|' + plain(L.title, 20) + '|' + plain(L.big, 10) + '|' + plain(L.note, 20);
    try { g = BS.encode(O.pic, plain); } catch (err) { trouble = err.message || String(err); }
    O.events.forEach(function (ev) {
      try { e.push(BS.encodeEvent(ev)); } catch (err) { trouble = trouble || err.message || String(err); }
    });
    if (trouble !== screenTrouble) {
      if (trouble) notice(SCREEN_TEXT + ' (' + trouble + ').');
      else if ($('notice').textContent.indexOf(SCREEN_TEXT) === 0) notice('');
      screenTrouble = trouble;
    }
    return { g: g, d: d, e: e };
  }

  // The speaker module's default volume (1.0 clips the amplifier), and the laptop's gains for a sustained tone and a beep.
  var BOARD_VOLUME = 0.4, LAPTOP_TONE_GAIN = 0.5, LAPTOP_BEEP_GAIN = 0.3;

  // One action per frame at most, carrying only what changed, and only once the
  // board has acknowledged the previous one: a flood overflows its buffer.
  function writeFrame(O, now, scr) {
    if (!board.connected) return;
    // Events wait in order for the next line that goes out; the busy gate never drops them. The queue
    // holds at most one line's worth: anything older than that is dropped first.
    scr.e.forEach(function (e) { board.events.push(e); });
    var queued = board.events.reduce(function (a, e) { return a + e.length + 1; }, 0);
    while (board.events.length && queued > LINE_MAX) queued -= board.events.shift().length + 1;
    if (board.busy && now - board.busyAt < 0.3) return;
    var s = board.sent, tok = [], i;

    // The depth picture only while the experiment needs it: it halves the sensor's rate.
    var z = wantZones ? 'z1' : 'z0';
    if (z !== s.z) { tok.push(z); s.z = z; if (!wantZones) board.zones = null; }

    var px = O.px.map(hexOf).join('');
    if (px !== s.px) { tok.push('p' + px); s.px = px; }

    // The speaker's volume follows the sustained tone's loudness the way the laptop's does (a tone plays at LAPTOP_TONE_GAIN
    // times its volume, a beep at LAPTOP_BEEP_GAIN, the board's beeps at BOARD_VOLUME), and never above that safe default.
    var vol = O.tone && !O.beeps.length ? Math.min(BOARD_VOLUME, BOARD_VOLUME * O.tone.vol * LAPTOP_TONE_GAIN / LAPTOP_BEEP_GAIN) : BOARD_VOLUME;
    if (vol.toFixed(2) !== (s.vol || BOARD_VOLUME.toFixed(2))) { s.vol = vol.toFixed(2); tok.push('v' + s.vol); }

    var m = 0;
    if (Math.abs(O.spin) > 0.02) m = Math.round(O.spin * 255);
    else if (O.vib > 0.03) m = Math.round(90 + 165 * O.vib);   // an off-centre weight on the shaft turns spin into buzz
    if (m !== s.m) { tok.push('m' + m); s.m = m; }

    if (O.beeps.length) {
      tok.push('t' + Math.round(O.beeps[0].f) + ',' + Math.round(O.beeps[0].ms)); s.tone = -1; s.toneAt = now;
    } else if (O.tone) {
      var f = Math.round(O.tone.f);
      if (f !== s.tone || now - s.toneAt > 0.15) { tok.push('t' + f + ',250'); s.tone = f; s.toneAt = now; }
    } else if (O.noise > 0.1) {
      if (now - (s.toneAt || 0) > 0.05) { tok.push('t' + Math.round(70 + Math.random() * 260) + ',60'); s.tone = -1; s.toneAt = now; }
    } else if (O.clicks) {
      tok.push('t2400,8'); s.tone = -1; s.toneAt = now;
    } else if (s.tone > 0) { tok.push('t0,0'); s.tone = 0; }

    var ring = O.ring ? hexOf(O.ring) : null;
    if (ring && ring !== s.ring) { tok.push('r' + ring); s.ring = ring; }
    for (i = 0; i < 2; i++) {
      var b = O.btn[i] ? hexOf(O.btn[i]) : '000000';
      if (b !== (s.btn || [])[i]) { tok.push('b' + (i + 1) + b); s.btn = s.btn || []; s.btn[i] = b; }
    }
    // The picture, only when it changes (its values are rounded to what a pixel can show, so a change
    // too small to see is no change). g0 puts the text screen back: the text is then sent again.
    if (scr.g !== s.g) {
      tok.push(scr.g); s.g = scr.g;
      if (scr.g === 'g0') { s.lcd = null; s.lcdAt = 0; }
    }
    // The text screen, still sent under a picture for firmware that has no pictures: redrawing it takes
    // the board a moment, so at most four times a second.
    if (scr.d && now - (s.lcdAt || 0) > 0.25 && scr.d !== s.lcd) { tok.push(scr.d); s.lcd = scr.d; s.lcdAt = now; }
    while (board.events.length && fxLine(tok.concat(board.events[0]).join(';')).length < LINE_MAX) tok.push(board.events.shift());
    // The board drops a held picture once no line has come for HOST_QUIET s (it takes that as the page
    // gone). A still scene sends nothing, so the picture is sent again a third of that after the last
    // line: two lines lost in a row still do not look like silence.
    if (!tok.length && s.g && s.g !== 'g0' && now - board.busyAt > HOST_QUIET / 3) tok.push(s.g);
    if (tok.length) sendLine(tok.join(';'));
  }

  // ----------------------------------------------------------- laptop sound
  var audio = { ctx: null }, micOn = false, micLevel = 0;

  function audioInit() {
    if (audio.ctx) { if (audio.ctx.state === 'suspended') audio.ctx.resume(); return; }
    var AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    var ctx = audio.ctx = new AC();
    audio.master = ctx.createGain(); audio.master.gain.value = 0.5; audio.master.connect(ctx.destination);
    function voice() {
      var o = ctx.createOscillator(), g = ctx.createGain();
      o.type = 'sine'; g.gain.value = 0; o.connect(g); g.connect(audio.master); o.start();
      return { o: o, g: g };
    }
    audio.v1 = voice(); audio.v2 = voice();
    var buf = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate), data = buf.getChannelData(0);
    for (var i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
    var src = ctx.createBufferSource(), lp = ctx.createBiquadFilter();
    src.buffer = buf; src.loop = true; lp.type = 'lowpass'; lp.frequency.value = 900;
    audio.ng = ctx.createGain(); audio.ng.gain.value = 0;
    src.connect(lp); lp.connect(audio.ng); audio.ng.connect(audio.master); src.start();
  }

  function blip(f, ms, vol, type) {
    var ctx = audio.ctx, t = ctx.currentTime, o = ctx.createOscillator(), g = ctx.createGain();
    o.type = type || 'sine'; o.frequency.value = clamp(f, 30, 8000);
    g.gain.setValueAtTime(vol, t);
    g.gain.exponentialRampToValueAtTime(0.0001, t + ms / 1000);
    o.connect(g); g.connect(audio.master); o.start(t); o.stop(t + ms / 1000 + 0.02);
  }

  function audioFrame(O) {
    if (!audio.ctx) return;
    var t = audio.ctx.currentTime, on = $('soundOn').checked, i;
    function set(v, tone) {
      v.g.gain.setTargetAtTime(on && tone ? tone.vol * LAPTOP_TONE_GAIN : 0, t, 0.02);
      if (tone) v.o.frequency.setTargetAtTime(clamp(tone.f, 30, 8000), t, 0.015);
    }
    set(audio.v1, O.tone); set(audio.v2, O.tone2);
    audio.ng.gain.setTargetAtTime(on ? O.noise * 0.9 : 0, t, 0.03);
    if (!on) return;
    for (i = 0; i < O.beeps.length; i++) blip(O.beeps[i].f, O.beeps[i].ms, LAPTOP_BEEP_GAIN);
    for (i = 0; i < Math.min(O.clicks, 3); i++) blip(1700 + Math.random() * 500, 14, 0.25, 'square');
  }

  async function micStart() {
    if (micOn) return;
    try {
      var stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      audioInit();
      audio.an = audio.ctx.createAnalyser(); audio.an.fftSize = 1024;
      audio.ctx.createMediaStreamSource(stream).connect(audio.an);
      audio.micBuf = new Float32Array(1024);
      audio.stream = stream; micOn = true;
    } catch (e) {
      $('useMic').checked = false;
      notice('Cannot use the laptop microphone (' + (e.name || e) + '). Use the Sound slider instead.');
    }
  }
  function micStop() {
    if (audio.stream) audio.stream.getTracks().forEach(function (tr) { tr.stop(); });
    audio.stream = null; audio.an = null; micOn = false; micLevel = 0;
  }
  function micRead() {
    if (!micOn || !audio.an) return;
    audio.an.getFloatTimeDomainData(audio.micBuf);
    var s = 0;
    for (var i = 0; i < audio.micBuf.length; i++) s += audio.micBuf[i] * audio.micBuf[i];
    var lv = clamp(Math.sqrt(s / audio.micBuf.length) * 5, 0, 1);
    micLevel = lv > micLevel ? lv : micLevel * 0.85 + lv * 0.15;
  }

  // -------------------------------------------------------------- inputs
  function rawInputs(now) {
    var r, L = boardLive() ? board.last : null;
    if (L) {
      r = { dist: L.dist, ax: L.ax, ay: L.ay, az: L.az, gx: L.gx, gy: L.gy, gz: L.gz, dev: L.dev };
      r.knob = L.knob - board.knob0 + sim.knob;
      r.down = sim.down.map(function (d, i) { return d || !!(L.mask & (1 << i)); });
      r.presses = sim.presses.map(function (n, i) { return n + L.presses[i]; });
      if (board.zones) r.zones = board.zones;
    } else {
      r = simInputs(now);
      r.knob = sim.knob; r.down = sim.down.slice(); r.presses = sim.presses.slice();
      if (wantZones) { r.zones = simZones(); r.zones_sim = true; }
    }
    r.mic = micOn ? micLevel : +$('sMic').value / 100;   // the board has no microphone: the laptop listens
    return r;
  }

  // -------------------------------------------------------------- render
  var cells = [], readNodes = [], readKey = '';
  var COLORS = ['#ffb300', '#4fc3f7', '#ff6e6e', '#7ee081', '#c58cff'];
  var chart = { series: {}, order: [], n: 0 };

  function fmt(r) {
    if (typeof r.value !== 'number') return String(r.value);
    if (!isFinite(r.value)) return '—';
    return r.value.toFixed(r.digits) + (r.err != null ? ' ± ' + r.err.toFixed(r.digits) : '');
  }

  // The page's copy of the board's small screen, 160 x 80 (shown 2x, pixelated), drawn by the board's
  // drawer from the same strings the board is sent, with the inputs the board would use itself: its
  // accelerometer and clock from the board, or from the simulator with no board.
  var mock = null, lcdCtx = null;
  function drawScreen(scr, raw, now) {
    if (!mock) { mock = new window.LabBoardScreen.Mock(); lcdCtx = $('lcd').getContext('2d'); }
    mock.update(scr.g, scr.d, scr.e, raw, (raw.dev != null ? raw.dev : now) * 1000);
    mock.blit(lcdCtx);
  }

  function render(O, raw, now, scr) {
    var i, I = O.inputs;
    for (i = 0; i < 9; i++) {
      var c = O.px[i], lum = Math.max(c[0], c[1], c[2]);
      cells[i].style.background = lum > 0 ? screenColor(c) : '#0b0d10';
      cells[i].style.boxShadow = lum > 12 ? '0 0 ' + Math.round(8 + lum / 9) + 'px ' + screenColor(c) : 'none';
    }
    var j = O.vib > 0.03 ? O.vib * 7 : 0;
    $('grid').style.transform = j ? 'translate(' + ((Math.random() * 2 - 1) * j).toFixed(1) + 'px,' + ((Math.random() * 2 - 1) * j).toFixed(1) + 'px)' : '';
    $('banner').textContent = O.msg || (O.errors.length ? 'Effect error: ' + O.errors[0] : '');

    if (window.LabScenes) {                             // the whole experiment
      var cv = $('scene');
      window.LabScenes.draw(cv.getContext('2d'), cv.width, cv.height, O, now);
    }
    drawScreen(scr, raw, now);                          // the board's small screen

    var spinning = Math.abs(O.spin) > 0.02, mv = spinning ? Math.abs(O.spin) : O.vib;
    $('motorBar').style.width = Math.round(mv * 100) + '%';
    $('motorTxt').textContent = mv < 0.03 ? 'off' : (spinning ? 'spin ' : 'buzz ') + Math.round(mv * 100) + '%';
    $('toneBar').style.width = Math.round((O.tone ? O.tone.vol : O.noise) * 100) + '%';
    $('toneTxt').textContent = O.tone ? Math.round(O.tone.f) + ' Hz' : O.noise > 0.05 ? 'noise' : 'silent';

    for (i = 0; i < 2; i++) {
      var b = $('b' + (i + 1));
      b.style.borderColor = O.btn[i] ? screenColor(O.btn[i]) : '';
      b.classList.toggle('down', !!I.down[i + 1]);
    }
    $('kpress').style.borderColor = O.ring ? screenColor(O.ring) : '';
    $('kpress').classList.toggle('down', !!I.down[3]);
    $('kval').textContent = I.knob;

    var key = O.reads.map(function (r) { return r.label + '/' + r.kind; }).join('|');
    if (key !== readKey) {
      readKey = key; readNodes = [];
      var box = $('reads'); box.textContent = '';
      O.reads.forEach(function (r) {
        var d = el('div', 'read'), v = el('b'), u = el('small');
        d.appendChild(el('span', null, r.label));
        d.appendChild(el('small', 'kind kind-' + r.kind, r.kind));
        d.appendChild(v); d.appendChild(u);
        box.appendChild(d); readNodes.push([v, u]);
      });
    }
    O.reads.forEach(function (r, k) { readNodes[k][0].textContent = fmt(r); readNodes[k][1].textContent = r.unit; });
    var kindBefore = predictKind();
    lastReads = O.reads;
    O.reads.forEach(function (r) { readKinds[r.label] = r.kind; });
    if (predictKind() !== kindBefore) buildSheet();       // the sheet says where the predicted number comes from

    $('oDist').textContent = I.dist == null ? 'no target' : Math.round(I.dist) + ' mm';
    $('oRoll').textContent = I.roll.toFixed(0) + '°';
    $('oPitch').textContent = I.pitch.toFixed(0) + '°';
    $('oSpin').textContent = I.gyro.toFixed(0) + ' °/s';
    $('oMic').textContent = Math.round(I.mic * 100) + ' %';
    if (boardLive()) {                // sliders follow the real sensors
      $('sDist').value = I.dist == null ? 1500 : I.dist;
      $('sRoll').value = I.roll; $('sPitch').value = I.pitch; $('sSpin').value = I.gyro;
    }
    if (micOn) $('sMic').value = Math.round(I.mic * 100);

    chart.n++;
    if (chart.n % 3 === 0) {                            // 10 points a second
      Object.keys(O.plots).forEach(function (name) {
        if (!chart.series[name]) { chart.series[name] = []; chart.order.push(name); }
        chart.series[name].push([now, O.plots[name]]);
      });
      drawChart(now);
    }
  }

  function drawChart(now) {
    var cv = $('chart'), g = cv.getContext('2d'), W = cv.width, H = cv.height, span = 20, legend = [];
    g.clearRect(0, 0, W, H);
    g.strokeStyle = '#2a303a'; g.lineWidth = 1;
    for (var k = 1; k < 4; k++) { g.beginPath(); g.moveTo(0, H * k / 4); g.lineTo(W, H * k / 4); g.stroke(); }
    chart.order.forEach(function (name, idx) {
      var pts = chart.series[name];
      while (pts.length && pts[0][0] < now - span) pts.shift();
      if (!pts.length) return;
      var lo = Infinity, hi = -Infinity, i;
      for (i = 0; i < pts.length; i++) { lo = Math.min(lo, pts[i][1]); hi = Math.max(hi, pts[i][1]); }
      if (hi - lo < 1e-9) { hi += 1; lo -= 1; }
      var pad = (hi - lo) * 0.1, color = COLORS[idx % COLORS.length];
      g.strokeStyle = color; g.lineWidth = 2; g.beginPath();
      for (i = 0; i < pts.length; i++) {
        var x = W - (now - pts[i][0]) / span * W, y = H - (pts[i][1] - lo + pad) / (hi - lo + 2 * pad) * H;
        if (i) g.lineTo(x, y); else g.moveTo(x, y);
      }
      g.stroke();
      legend.push([color, name + ': ' + pts[pts.length - 1][1].toFixed(2) + ' (' + lo.toFixed(2) + ' to ' + hi.toFixed(2) + ')']);
    });
    var lg = $('legend'), keyNow = legend.map(function (l) { return l[1]; }).join('|');
    if (lg.dataset.key !== keyNow) {
      lg.dataset.key = keyNow; lg.textContent = '';
      legend.forEach(function (l) {
        var s = el('span'), sw = el('i'); sw.style.background = l[0];
        s.appendChild(sw); s.appendChild(document.createTextNode(l[1])); lg.appendChild(s);
      });
      if (!legend.length) lg.textContent = 'This experiment has no chart';
    }
  }

  // ---------------------------------------------------------------- plan
  var CONTROL = { button1: 'Button 1', button2: 'Button 2', button3: 'Knob press', knob: 'Knob turn',
                  distance: 'Distance', tilt: 'Tilt', shake: 'Shake', spin: 'Spin', mic: 'Sound' };
  var SUBJECT = { physics: 'Physics', chemistry: 'Chemistry', both: 'Physics + chemistry' };
  var SOURCE = { claude: 'Planned by Claude', offline: 'Built-in (Claude not connected)', preset: 'Built-in' };

  function list(parent, title, items, ordered) {
    if (!items || !items.length) return;
    parent.appendChild(el('h3', null, title));
    var l = el(ordered ? 'ol' : 'ul');
    items.forEach(function (s) { l.appendChild(el('li', null, s)); });
    parent.appendChild(l);
  }

  function planUsesMic(p) {
    return (p.effects || []).some(function (e) {
      var q = e.params || {};
      return e.effect === 'sound_meter' || q.blow_out === true ||
        Object.keys(q).some(function (k) { return q[k] === 'mic'; });
    });
  }

  function renderPlan(p, source) {
    var box = $('planBody');
    box.className = ''; box.textContent = '';
    box.appendChild(el('h2', 'title', p.title));
    var tags = el('div', 'tags');
    tags.appendChild(el('span', null, SUBJECT[p.subject] || p.subject));
    tags.appendChild(el('span', null, SOURCE[source] || source));
    box.appendChild(tags);
    if (p.summary) box.appendChild(el('p', null, p.summary));
    if (p.honesty) box.appendChild(el('p', 'honesty', p.honesty));
    list(box, 'Set-up', p.setup, true);

    var roles = (p.controls || []).slice();
    if (roles.length || (p.reagents || []).length) {
      box.appendChild(el('h3', null, 'Controls'));
      var dl = el('dl', 'controls');
      (p.reagents || []).forEach(function (r) {
        var dd = el('dd'), sw = el('i', 'swatch');
        sw.style.background = r.flame_color || r.color;
        dd.appendChild(sw); dd.appendChild(document.createTextNode(r.name));
        dl.appendChild(el('dt', null, CONTROL['button' + r.button])); dl.appendChild(dd);
      });
      var taken = (p.reagents || []).map(function (r) { return 'button' + r.button; });
      roles.forEach(function (c) {
        if (taken.indexOf(c.control) >= 0) return;
        dl.appendChild(el('dt', null, CONTROL[c.control] || c.control)); dl.appendChild(el('dd', null, c.role));
      });
      box.appendChild(dl);
    }
    list(box, 'Do it', p.steps, true);
    if (p.explanation) { box.appendChild(el('h3', null, 'The science')); box.appendChild(el('p', null, p.explanation)); }
    list(box, 'Think about it', p.questions, false);
    list(box, TEXT.pitfalls, p.pitfalls, false);

    var det = el('details');
    det.appendChild(el('summary', null, 'Technical: effects in use'));
    (p.effects || []).forEach(function (e) {
      var line = el('p');
      line.appendChild(el('b', null, e.effect));
      line.appendChild(document.createTextNode(e.gate && e.gate !== 'always' ? ' (' + e.gate + ')' : ''));
      if (e.why) line.appendChild(document.createTextNode(' ' + e.why));
      line.appendChild(el('br'));
      line.appendChild(el('code', null, JSON.stringify(e.params || {})));
      det.appendChild(line);
    });
    box.appendChild(det);

    // Labels under the on-screen buttons.
    for (var i = 1; i <= 3; i++) {
      var text = '';
      (p.reagents || []).forEach(function (r) { if (r.button === i) text = r.name; });
      if (!text) roles.forEach(function (c) { if (c.control === 'button' + i) text = c.role; });
      if (!text && i === 3) roles.forEach(function (c) { if (c.control === 'knob') text = c.role; });
      $('l' + i).textContent = text || (i === 3 ? 'Knob (press = button 3)' : '');
    }
  }

  // ------------------------------------------------------ who does what
  // One board per group: the jobs move round every turn (and every recorded trial), so
  // every child gets their hands on the experiment, not only the boldest one.
  var ROLES = [['Hands', 'does the experiment with the board'], ['Reader', 'calls out the numbers'],
               ['Scribe', 'writes the notebook'], ['Checker', 'compares with the prediction']];
  var group = { names: [], turn: 0 };

  function who(j) { return group.names.length ? group.names[(j + group.turn) % group.names.length] : ''; }

  function showRoles() {
    var list = $('roleList');
    list.textContent = '';
    if (!group.names.length) { $('rolesNow').textContent = ''; return; }
    ROLES.forEach(function (r, j) {
      var li = el('li');
      li.appendChild(el('b', null, who(j)));
      li.appendChild(document.createTextNode(' ' + r[0] + ': ' + r[1]));
      list.appendChild(li);
    });
    $('rolesNow').textContent = '(turn ' + (group.turn + 1) + ': ' + who(0) + ' has the board)';
  }

  function setNames(text) {
    group.names = String(text || '').split(/[,，、;]/).map(function (x) { return x.trim(); }).filter(Boolean);
    group.turn = 0;
    try { localStorage.setItem('labNames', group.names.join(', ')); } catch (e) { /* private mode */ }
    showRoles();
  }

  function nextTurn() { if (group.names.length) { group.turn++; showRoles(); } }

  // ------------------------------------------------------ predict first
  // The student writes a number down before doing the experiment, then records each trial
  // beside it: the readout named in plan.predict.read, at the moment they press Record.
  var lastReads = [], readKinds = {}, pred = null;

  function setupPredict(q) {
    readKinds = {};                                        // a new plan: no readout seen yet
    pred = q ? { q: q, value: null, trials: 0 } : null;
    $('predict').hidden = !q;
    $('predRows').textContent = ''; $('predBook').hidden = true;
    if (!q) return;
    $('predAsk').textContent = q.ask;
    $('predUnit').textContent = q.unit;
    lockPrediction(false);
  }

  function lockPrediction(on) {
    $('predIn').hidden = on; $('predUnit').hidden = on; $('predLock').hidden = on;
    $('predLocked').hidden = !on; $('predRecord').disabled = !on; $('predAgain').hidden = !on;
    $('predMsg').textContent = on ? 'Now do the experiment, then press Record this trial.' : '';
    if (!on) { $('predIn').value = ''; pred.value = null; }
  }

  function lockIn() {
    var v = parseFloat($('predIn').value);
    if (!pred || !isFinite(v)) { $('predMsg').textContent = 'Write a number first.'; return; }
    pred.value = v;
    $('predLocked').textContent = 'You predicted: ' + v + (pred.q.unit ? ' ' + pred.q.unit : '');
    lockPrediction(true);
  }

  function recordTrial() {
    if (!pred || pred.value == null) return;
    var r = lastReads.filter(function (x) { return x.label === pred.q.read; })[0];
    if (!r || typeof r.value !== 'number' || !isFinite(r.value)) {
      $('predMsg').textContent = 'No measurement yet: do the experiment first.'; return;
    }
    var m = r.value, d = m - pred.value, u = pred.q.unit ? ' ' + pred.q.unit : '';
    var tr = el('tr');
    [String(++pred.trials), pred.value + u, fmt(r) + (r.unit ? ' ' + r.unit : ''),
     (d >= 0 ? '+' : '') + d.toFixed(r.digits) + u + (m !== 0 ? ' (' + (d / Math.abs(m) * 100 >= 0 ? '+' : '') + (d / Math.abs(m) * 100).toFixed(0) + '%)' : '')
    , who(0) || '—'].forEach(function (c) { tr.appendChild(el('td', null, c)); });
    $('predRows').appendChild(tr); $('predBook').hidden = false;
    nextTurn();
    $('predMsg').textContent = 'Recorded. Why might the measurement differ from your prediction? Do another trial, or make a new prediction.';
  }

  // ------------------------------------- a sheet to print and to copy on the blackboard
  // Built from the loaded experiment (and the rotation, if the teacher made one); the style
  // sheet shows only this when printing. The prediction is the notebook's own (plan.predict).
  var lastRotation = null;

  function predictKind() {
    return plan && plan.predict ? readKinds[plan.predict.read] || null : null;     // null until the readout has appeared
  }

  function buildSheet() {
    var s = $('sheet');
    s.textContent = '';
    if (!plan) return;
    s.appendChild(el('h1', null, plan.title));
    if (plan.summary) s.appendChild(el('p', null, plan.summary));
    list(s, TEXT.sheetSetup, plan.setup, true);
    list(s, TEXT.sheetDo, plan.steps, true);
    if (plan.honesty) { s.appendChild(el('h3', null, TEXT.sheetHonesty)); s.appendChild(el('p', null, plan.honesty)); }
    if (plan.explanation) { s.appendChild(el('h3', null, TEXT.sheetScience)); s.appendChild(el('p', null, plan.explanation)); }
    list(s, TEXT.sheetThink, plan.questions, false);
    list(s, TEXT.sheetPitfalls, plan.pitfalls, false);
    if (plan.predict) {
      s.appendChild(el('h3', null, TEXT.sheetPredict));
      s.appendChild(el('p', null, plan.predict.ask));
      s.appendChild(el('p', 'blank', TEXT.sheetMine(plan.predict.unit)));
      var kind = predictKind();         // only a measured or calculated number came from the board
      s.appendChild(el('p', 'blank', (kind === 'measured' || kind === 'calculated' ? TEXT.sheetMeasured : kind ? TEXT.sheetShown : TEXT.sheetReadout)(plan.predict.unit)));
      s.appendChild(el('p', 'blank', TEXT.sheetWhy));
    }
    if (lastRotation) {
      s.appendChild(el('h3', null, TEXT.sheetRotation));
      showRotation(s, lastRotation);
    }
  }

  // ------------------------------------------ few boards, many groups (teachers)
  function showRotation(box, info) {
    box.appendChild(el('p', null, TEXT.rotationSummary(info.groups.length, info.boards.length, info.rounds.length, info.minutes)));
    var table = el('table', 'rotation'), head = el('tr');
    head.appendChild(el('th'));
    info.rounds.forEach(function (r) { head.appendChild(el('th', null, TEXT.round(r.round))); });
    table.appendChild(head);
    info.groups.forEach(function (g, i) {
      var row = el('tr');
      row.appendChild(el('th', null, g));
      info.rounds.forEach(function (r) {
        var b = r.slots[i].board;
        row.appendChild(el('td', b ? 'measures' : 'predicts', b ? TEXT.measures(b) : TEXT.predicts));
      });
      table.appendChild(row);
    });
    box.appendChild(table);
  }

  function updateRotation() {
    var box = $('rotation'), size = +$('rSize').value, boards = Math.floor(+$('rBoards').value);
    var count = window.LabClassroom.groupCount(+$('rChildren').value, size);
    box.textContent = '';
    lastRotation = null;
    if (count && boards >= 1) {
      var names = function (n, label) { var l = []; for (var i = 1; i <= n; i++) l.push(label(i)); return l; };
      var groups = names(count, TEXT.group), bs = names(boards, TEXT.board);
      lastRotation = { groups: groups, boards: bs, rounds: window.LabClassroom.rotation(groups, bs), minutes: +$('rMinutes').value };
      showRotation(box, lastRotation);
    }
    buildSheet();
  }

  function loadPlan(p, source) {
    plan = p;
    eng.load(p);
    wantZones = (p.effects || []).some(function (e) { return zoneEffects[e.effect]; });
    sim.knob = 0;
    if (board.last) board.knob0 = board.last.knob;
    lastReads = []; readKinds = {}; chart.series = {}; chart.order = []; readKey = ''; $('reads').textContent = '';
    renderPlan(p, source);
    setupPredict(p.predict);
    $('print').disabled = false;
    buildSheet();
    if (planUsesMic(p) && !micOn) { $('useMic').checked = true; micStart(); }
  }

  // ------------------------------------------------ the teachers' Make panel
  // A demo: what the teacher says picks the nearest built-in experiment (no Claude call).
  // Left: its design, re-done each time the teacher says more. OK: it is made, and on the
  // right every step stands beside what happens in a real lab and what the class gets instead.
  var CHANNEL = { lights: 'Light grid', motor: 'Buzz', speaker: 'Sound', screen: 'Small screen', page: 'Drawing' };
  var made = null, said = [];

  function wsNotice(text) { var n = $('wsNotice'); n.hidden = !text; n.textContent = text || ''; }

  function say(text) {
    if (!$('speak').checked || !text || !window.speechSynthesis) return;
    var u = new SpeechSynthesisUtterance(text);
    u.lang = $('lang').value;
    window.speechSynthesis.cancel(); window.speechSynthesis.speak(u);
  }

  function openWorkshop(open) {
    $('workshop').hidden = !open;
    if (open) audioInit();
  }

  // Items appear one after another, as if being written out.
  function reveal(node, i) { node.className = (node.className ? node.className + ' ' : '') + 'appear'; node.style.animationDelay = (0.12 * i) + 's'; return node; }

  function renderDesign(d) {
    var box = $('design'), i = 0;
    box.className = ''; box.textContent = '';
    box.appendChild(reveal(el('h4', 'title', d.title), i++));
    var tags = el('div', 'tags');
    tags.appendChild(el('span', null, SUBJECT[d.subject] || d.subject));
    if (made && SOURCE[made.source]) tags.appendChild(el('span', null, SOURCE[made.source]));
    box.appendChild(reveal(tags, i++));
    function part(label, text) {
      if (!text) return;
      var p = el('p'); p.appendChild(el('b', null, label + ' ')); p.appendChild(document.createTextNode(text));
      box.appendChild(reveal(p, i++));
    }
    part('Today they learn:', d.goal);
    part('In a school with a lab:', d.real_lab);
    part('The board is:', d.board_is);
    part('Their hands:', d.hands);
    if (d.setup && d.setup.length) {
      box.appendChild(reveal(el('h4', null, 'Setting up'), i++));
      var ol = el('ol'); d.setup.forEach(function (s) { ol.appendChild(el('li', null, s)); });
      box.appendChild(reveal(ol, i++));
    }
    if (d.honesty) box.appendChild(reveal(el('p', 'honesty', d.honesty), i++));
    part('Built from:', (d.effects || []).map(function (e) { return e.name; }).join(', '));
    $('ok').disabled = false;
  }

  function renderBuild(d) {
    var box = $('build');
    box.className = ''; box.textContent = '';
    var head = el('div', 'fbrow fbhead');
    ['Step: the children do', 'In a real lab', 'Here they get'].forEach(function (t) { head.appendChild(el('b', null, t)); });
    box.appendChild(head);
    d.steps.forEach(function (s, i) {
      var row = reveal(el('div', 'fbrow'), i);
      var step = el('div', 'fbstep'); step.appendChild(el('i', null, String(i + 1))); step.appendChild(document.createTextNode(s.step));
      row.appendChild(step);
      row.appendChild(el('div', 'fbreal', s.real || '—'));
      var here = el('div', 'fbhere');
      if (!s.feedback.length) here.appendChild(el('span', 'muted', '—'));
      s.feedback.forEach(function (f) {
        var line = el('p');
        line.appendChild(el('span', 'ch ch-' + f.channel, CHANNEL[f.channel] || f.channel));
        line.appendChild(document.createTextNode(' ' + f.show));
        here.appendChild(line);
      });
      row.appendChild(here);
      box.appendChild(row);
    });
    $('toBench').hidden = false;
  }

  async function submit() {
    var text = $('text').value.trim();
    if (!text) return;
    audioInit(); wsNotice('');
    said.push(text);
    $('said').appendChild(el('li', null, text));
    $('text').value = '';
    wsNotice('Designing the experiment…');     // Claude takes some seconds
    try {
      var data = await (await fetch('/api/make', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        // the design shown now, so "make it green" changes it instead of starting again
        body: JSON.stringify({ text: text, current: made ? made.plan : null })
      })).json();
      if (data.error) { wsNotice(data.error); return; }
      made = data;
      renderDesign(data.design);
      wsNotice(data.notice || '');
      // A new design: what was made from the old one no longer applies.
      $('build').className = 'empty'; $('build').textContent = 'Press OK to make it.'; $('toBench').hidden = true;
      say('Here is a design: ' + data.design.title + '. Say what to change, or press OK.');
    } catch (e) {
      wsNotice('Request failed: ' + (e.message || e) + '. Is the server still running?');
    }
  }

  function makeIt() {
    if (!made) return;
    loadPlan(made.plan, made.source);
    renderBuild(made.design);
    say('Made. Every step is on the right, with what the board does for it.');
  }

  async function loadPreset(id) {
    audioInit(); notice('');
    try {
      var data = await (await fetch('/api/preset/' + encodeURIComponent(id))).json();
      if (data.plan) loadPlan(data.plan, data.source); else notice(data.error || 'Could not load it');
    } catch (e) { notice('Could not load it: ' + (e.message || e)); }
  }

  // --------------------------------------------------------------- voice
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition, rec = null, listening = false, heard = '';

  function setListening(on) {
    listening = on;
    $('mic').setAttribute('aria-pressed', on ? 'true' : 'false');
    $('micLabel').textContent = on ? 'Listening… press again when done' : 'Press and speak';
  }

  function toggleListen() {
    audioInit();
    if (!SR) { wsNotice('This browser has no speech recognition. Use Chrome or Edge, or type below.'); return; }
    if (listening) { rec.stop(); return; }
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    rec = new SR();
    rec.lang = $('lang').value; rec.interimResults = true; rec.continuous = false;
    heard = '';
    rec.onresult = function (ev) {
      var s = '';
      for (var i = 0; i < ev.results.length; i++) s += ev.results[i][0].transcript;
      heard = s; $('text').value = s;
    };
    rec.onerror = function (ev) {
      if (ev.error === 'not-allowed' || ev.error === 'service-not-allowed') wsNotice('No microphone permission: allow the microphone in the address bar.');
      else if (ev.error === 'network') wsNotice('Speech recognition needs the internet (the browser sends the audio to its own service). You can type instead.');
      else if (ev.error !== 'no-speech' && ev.error !== 'aborted') wsNotice('Speech recognition error: ' + ev.error);
    };
    rec.onend = function () { setListening(false); if (heard.trim()) submit(); };
    try { rec.start(); setListening(true); } catch (e) { wsNotice('Could not start speech recognition: ' + (e.message || e)); }
  }

  // ---------------------------------------------------------------- loop
  function frame() {
    var now = performance.now() / 1000;
    micRead();
    watchBoard(now);
    var raw = rawInputs(now), O = eng.tick(raw, now), scr = screenTokens(O);
    render(O, raw, now, scr);
    audioFrame(O);
    writeFrame(O, now, scr);
  }

  // ---------------------------------------------------------------- wire
  function hold(node, i) {
    node.addEventListener('pointerdown', function (e) { e.preventDefault(); press(i); });
    ['pointerup', 'pointerleave', 'pointercancel'].forEach(function (ev) { node.addEventListener(ev, function () { release(i); }); });
  }

  async function start() {
    var grid = $('grid');
    for (var i = 0; i < 9; i++) { var c = el('i'); grid.appendChild(c); cells.push(c); }
    hold($('b1'), 0); hold($('b2'), 1); hold($('kpress'), 2);
    $('kup').addEventListener('click', function () { sim.knob++; audioInit(); });
    $('kdown').addEventListener('click', function () { sim.knob--; audioInit(); });
    $('doShake').addEventListener('click', function () { sim.shakeUntil = performance.now() / 1000 + 0.25; });
    $('doShake').addEventListener('pointerdown', function () { sim.shaking = true; });
    ['pointerup', 'pointerleave', 'pointercancel'].forEach(function (ev) {
      $('doShake').addEventListener(ev, function () { sim.shaking = false; });
    });
    $('doFall').addEventListener('click', function () { sim.fallUntil = performance.now() / 1000 + 0.3; });
    $('useMic').addEventListener('change', function () { if (this.checked) micStart(); else micStop(); });
    $('empty').addEventListener('click', function () { eng.resetLab(); });
    $('mic').addEventListener('click', toggleListen);
    $('go').addEventListener('click', submit);
    $('predLock').addEventListener('click', lockIn);
    $('names').addEventListener('change', function () { setNames(this.value); });
    $('nextTurn').addEventListener('click', nextTurn);
    try { var saved = localStorage.getItem('labNames'); if (saved) { $('names').value = saved; setNames(saved); } } catch (e) { /* none */ }
    $('projector').addEventListener('click', function () {
      var on = !/\bprojector\b/.test($('app').className);
      $('app').className = on ? 'projector' : '';
      this.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    $('predRecord').addEventListener('click', recordTrial);
    $('predAgain').addEventListener('click', function () { lockPrediction(false); });
    $('predIn').addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); lockIn(); } });
    $('print').addEventListener('click', function () { window.print(); });
    ['rChildren', 'rSize', 'rBoards', 'rMinutes'].forEach(function (id) { $(id).addEventListener('input', updateRotation); });
    $('make').addEventListener('click', function () { openWorkshop(true); });
    $('wsClose').addEventListener('click', function () { openWorkshop(false); });
    $('ok').addEventListener('click', makeIt);
    $('toBench').addEventListener('click', function () { openWorkshop(false); });
    $('connect').addEventListener('click', connect);
    $('text').addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); submit(); }
    });
    if (navigator.serial) navigator.serial.addEventListener('disconnect', function (e) {
      if (board.port && e.target === board.port) { disconnect(); notice('The board was disconnected.'); }
    });

    var KEYS = { '1': 0, '2': 1, '3': 2, ' ': 2 };
    function typing(e) { return /^(TEXTAREA|INPUT|SELECT)$/.test(e.target.tagName); }
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !$('workshop').hidden) { openWorkshop(false); return; }
      if (typing(e) || e.ctrlKey || e.metaKey || e.altKey || !$('workshop').hidden) return;
      if (e.key in KEYS) { e.preventDefault(); if (!e.repeat) press(KEYS[e.key]); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); sim.knob++; }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); sim.knob--; }
      else if (e.key === 's' || e.key === 'S') sim.shaking = true;
      else if (e.key === 'p' || e.key === 'P') sim.pouring = true;
    });
    document.addEventListener('keyup', function (e) {
      if (e.key in KEYS) release(KEYS[e.key]);
      else if (e.key === 's' || e.key === 'S') sim.shaking = false;
      else if (e.key === 'p' || e.key === 'P') sim.pouring = false;
    });

    if (!SR) $('micLabel').textContent = 'No voice in this browser: type instead';
    function showSubject(subject) {
      $('chips').className = 'library only-' + subject;
      $('tabPhysics').setAttribute('aria-pressed', subject === 'physics' ? 'true' : 'false');
      $('tabChemistry').setAttribute('aria-pressed', subject === 'chemistry' ? 'true' : 'false');
    }
    $('tabPhysics').addEventListener('click', function () { showSubject('physics'); });
    $('tabChemistry').addEventListener('click', function () { showSubject('chemistry'); });
    setBoardUi();

    var catalog = { effects: [] };
    try {
      var data = await (await fetch('/api/catalog')).json();
      catalog = data.catalog;
      catalog.effects.forEach(function (e) { if (e.needs_zones) zoneEffects[e.id] = true; });
      var count = { physics: 0, chemistry: 0 };
      data.presets.forEach(function (p) {
        var b = el('button', p.subject);
        b.type = 'button';
        b.appendChild(el('b', null, p.title));
        if (p.hands) b.appendChild(el('small', null, p.hands));   // what your hands do
        b.addEventListener('click', function () { loadPreset(p.id); });
        $('chips').appendChild(b);
        if (p.featured) {                              // the same experiment, also at the top
          var f = el('button', p.subject + ' star');
          f.type = 'button';
          f.appendChild(el('b', null, p.title));
          if (p.hands) f.appendChild(el('small', null, p.hands));
          f.addEventListener('click', function () { loadPreset(p.id); });
          $('featured').appendChild(f);
        }
        count[p.subject] = (count[p.subject] || 0) + 1;
      });
      $('tabPhysics').textContent = 'Physics (' + count.physics + ')';
      $('tabChemistry').textContent = 'Chemistry (' + count.chemistry + ')';
    } catch (e) { notice('Could not read the effect catalogue. Is the server running?'); }
    eng = window.LabEngine.create(catalog);
    setInterval(frame, 33);
  }

  start();
})();
