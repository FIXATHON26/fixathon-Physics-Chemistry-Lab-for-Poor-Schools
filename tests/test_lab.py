"""Runs web/engine.js in a JS interpreter (pip install quickjs) against the catalogue.

    python -m pytest lab/tests        # or: python lab/tests/test_lab.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import quickjs

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

import catalog  # noqa: E402
import presets  # noqa: E402
import server  # noqa: E402

REAGENTS = [{"button": 1, "name": "A", "color": "#ff0000", "flame_color": "#00ff00"},
            {"button": 2, "name": "B", "color": "#0000ff", "flame_color": ""}]
REACTIONS = [{"needs": [1, 2], "color": "#ffffff", "fx": "fizz", "note": "mixed"}]

# Drives the engine for `secs` seconds. `script(t)` returns the raw inputs at time t,
# the way the board or the simulator would. Returns a summary of every frame.
HARNESS = """
function run(planJson, secs, scriptSrc) {
  var plan = JSON.parse(planJson), eng = LabEngine.create(CATALOG), script = eval('(' + scriptSrc + ')');
  eng.load(plan);
  var out = {errors: [], maxPx: 0, maxVib: 0, maxSpin: 0, bad: 0, frames: [], msgs: [], clicks: 0, beeps: 0, tones: 0};
  for (var t = 0; t < secs; t += 1 / 30) {
    var O = eng.tick(script(t), t);
    O.errors.forEach(function (e) { if (out.errors.indexOf(e) < 0) out.errors.push(e); });
    for (var i = 0; i < 9; i++) for (var c = 0; c < 3; c++) {
      var v = O.px[i][c];
      if (!(v >= 0 && v <= 255) || v !== Math.round(v)) out.bad++;
      if (v > out.maxPx) out.maxPx = v;
    }
    if (!(O.vib >= 0 && O.vib <= 1) || !(O.spin >= -1 && O.spin <= 1)) out.bad++;
    O.reads.forEach(function (r) { if (typeof r.value === 'number' && !isFinite(r.value)) out.bad++; });
    out.maxVib = Math.max(out.maxVib, O.vib); out.maxSpin = Math.max(out.maxSpin, O.spin);
    out.clicks += O.clicks; out.beeps += O.beeps.length; if (O.tone) out.tones++;
    if (O.msg && out.msgs.indexOf(O.msg) < 0) out.msgs.push(O.msg);
    out.frames.push({t: t, vib: O.vib, px: O.px[4].slice(), sum: O.px.reduce(function (a, p) { return a + p[0] + p[1] + p[2]; }, 0),
                     reads: O.reads, tone: O.tone, beaker: O.beaker});
  }
  return JSON.stringify(out);
}
"""

# Everything moves: a hand sweeping in and out, the board tilting and shaking,
# the knob climbing, every button pressed and held in turn.
BUSY = """function (t) {
  var k = Math.floor(t * 30), presses = [Math.floor(t / 1.3), Math.floor(t / 2.1), Math.floor(t / 3.7)];
  return {dist: 300 + 280 * Math.sin(t * 1.7), ax: 0.5 * Math.sin(t * 3), ay: 0.3 * Math.cos(t * 2), az: (k % 97 < 6) ? 0.05 : 0.9,
          gx: 80 * Math.sin(t * 4), gy: 20, gz: 5, knob: Math.floor(t * 1.5) - 3, mic: 0.5 + 0.5 * Math.sin(t),
          beacon: 400 + 380 * Math.sin(t * 0.9), down: [k % 40 < 10, k % 50 < 10, k % 60 < 10], presses: presses};
}"""
STILL = "function (t) { return {dist: %s, az: 1, knob: %s, presses: [%s, 0, 0], down: [false, false, false]}; }"


def ctx() -> quickjs.Context:
    c = quickjs.Context()
    c.eval((LAB / "web" / "engine.js").read_text())
    c.eval("var CATALOG = " + json.dumps(catalog.CATALOG))
    c.eval(HARNESS)
    return c


def run(plan: dict, secs: float = 12, script: str = BUSY) -> dict:
    return json.loads(ctx().eval("run")(json.dumps(plan), secs, script))


def one(effect: str, gate: str = "always", **params) -> dict:
    return {"effects": [{"effect": effect, "gate": gate, "params": params}], "reagents": REAGENTS, "reactions": REACTIONS}


def test_every_effect_is_implemented():
    names = json.loads(ctx().eval("JSON.stringify(Object.keys(LabEngine.impl))"))
    assert sorted(names) == sorted(catalog.BY_ID)


def test_every_effect_runs_clean_and_does_something():
    for e in catalog.EFFECTS:
        for gate in ("always", "pulse:1:2", "toggle:2"):
            r = run(one(e["id"], gate))
            assert r["errors"] == [], (e["id"], gate, r["errors"])
            assert r["bad"] == 0, (e["id"], gate, "value out of range or not finite")
        r = run(one(e["id"]), 20)
        seen = r["maxPx"] > 0 or r["maxVib"] > 0 or r["maxSpin"] > 0 or r["tones"] or r["beeps"] or r["clicks"]
        has_reads = any(f["reads"] for f in r["frames"])
        assert seen or has_reads, f"{e['id']} gave no light, motion, sound or readout"


def test_every_enum_option_runs():
    for e in catalog.EFFECTS:
        for name, spec in e["params"].items():
            if spec["type"] != "enum":
                continue
            for option in spec["options"]:
                r = run(one(e["id"], **{name: option}), 6)
                assert r["errors"] == [] and r["bad"] == 0, (e["id"], name, option, r["errors"])


def test_force_grows_as_the_wall_gets_nearer():
    def vib(mm):
        return run(one("force_field", proximity="distance"), 1, STILL % (mm, 0, 0))["frames"][-1]["vib"]
    assert vib(60) > vib(120) > vib(300) > 0
    assert vib(600) == 0
    assert abs(vib(80) / vib(160) - 4) < 0.01          # inverse square


def test_two_boards_buzz_harder_as_the_other_tone_gets_louder():
    # Quiet room for 3 s (level 40), then the other board's tone rises to 2000 and falls away again.
    script = """function (t) {
      var lv = t < 3 ? 40 : t < 9 ? 40 + (t - 3) / 6 * 1960 : t < 12 ? 2000 - (t - 9) / 3 * 1960 : 40;
      return {az: 1, beacon: lv, presses: [0, 0, 0]};
    }"""
    f = run(one("force_field"), 14, script)["frames"]         # proximity defaults to sound
    at = lambda t: next(x for x in f if x["t"] >= t)
    assert at(2.5)["vib"] == 0                                 # nothing near: no force
    assert 0 < at(5)["vib"] < at(7)["vib"] < at(8.9)["vib"]    # nearer and nearer
    assert at(8.9)["vib"] > 0.9
    assert at(13.5)["vib"] < 0.05                              # gone again
    # The level is ranged on what was heard, so a board twice as loud gives the same curve.
    loud = run(one("force_field"), 14, script.replace("return {az: 1, beacon: lv", "return {az: 1, beacon: lv * 2"))["frames"]
    assert abs(next(x for x in loud if x["t"] >= 7)["vib"] - at(7)["vib"]) < 0.02


def test_flame_default_is_red_and_yellow_and_reagent_recolours_it():
    plan = {"effects": [{"effect": "flame", "gate": "always", "params": {}}], "reagents": REAGENTS, "reactions": []}
    r = run(plan, 2, STILL % (500, 0, 0))
    px = r["frames"][-1]["px"]
    assert px[0] > 80 and px[2] == 0                    # red + yellow: no blue at all
    pressed = "function (t) { return {az: 1, presses: [t > 1 ? 1 : 0, 0, 0]}; }"
    px = run(plan, 3, pressed)["frames"][-1]["px"]
    assert px[1] > px[0]                                # reagent 1 burns green


def test_reagents_mix_and_react():
    both = "function (t) { return {az: t > 6 && t < 6.2 ? 2.5 : 1, presses: [t > 1 ? 1 : 0, t > 2 ? 1 : 0, 0]}; }"
    r = run(one("reagents"), 8, both)
    assert "mixed" in r["msgs"] and r["clicks"] > 0     # the reaction's note and its fizz
    at = lambda t: next(f for f in r["frames"] if f["t"] >= t)
    assert at(1.9)["reads"][0]["value"] == "A"
    assert at(5)["reads"][0]["value"] == "A + B"
    assert min(at(5)["beaker"]) > 200                   # turned white, the reaction colour
    assert at(7)["reads"][0]["value"] == "(empty)"        # a shake poured it out


def test_titration_endpoint():
    knob = "function (t) { return {az: 1, knob: Math.floor(t * 4), presses: [0, 0, 0]}; }"
    r = run(one("titration"), 10, knob)
    ph = lambda t: next(x["value"] for x in next(f for f in r["frames"] if f["t"] >= t)["reads"] if x["label"] == "pH")
    assert ph(1) < 2 and ph(9) > 11                     # 4 mL in, then 36 mL in, of 25 mL to the endpoint
    assert any("Endpoint" in m for m in r["msgs"])


def test_gates():
    hold = "function (t) { return {az: 1, presses: [0, 0, 0], down: [t > 1 && t < 2, false, false]}; }"
    f = run(one("light", "hold:1"), 3, hold)["frames"]
    lit = [x["t"] for x in f if x["sum"] > 0]
    assert lit and min(lit) > 1 and max(lit) < 2.1
    press = "function (t) { return {az: 1, presses: [t > 1 ? 1 : 0, 0, 0]}; }"
    f = run(one("light", "pulse:1:1"), 4, press)["frames"]
    lit = [x["t"] for x in f if x["sum"] > 0]
    assert lit and min(lit) > 1 and max(lit) < 2.2
    f = run(one("light", "latch:1"), 4, press)["frames"]
    assert f[10]["sum"] == 0 and f[-1]["sum"] > 0


def test_presets_are_valid_and_run():
    for p in presets.PRESETS:
        plan = server.normalize_plan(p)
        assert len(plan["effects"]) == len(p["effects"]), p["id"]
        assert plan["reagents"] == p["reagents"] and plan["reactions"] == p["reactions"], p["id"]
        r = run(plan)
        assert r["errors"] == [] and r["bad"] == 0, (p["id"], r["errors"])


def test_normalize_drops_what_the_engine_cannot_run():
    plan = server.normalize_plan({
        "effects": [
            {"effect": "no_such_effect", "gate": "always", "params": []},
            {"effect": "flame", "gate": "rm -rf", "params": [
                {"name": "element", "value": "Unobtainium"}, {"name": "color1", "value": "red"},
                {"name": "blow_out", "value": "true"}, {"name": "bogus", "value": "1"}]},
            {"effect": "force_field", "gate": "pulse:2:1.5", "params": [{"name": "near_mm", "value": "99999"}]},
        ],
        "reagents": [{"button": 1, "name": "x", "color": "nope", "flame_color": "#12"},
                     {"button": 1, "name": "dup", "color": "#000000", "flame_color": ""},
                     {"button": 9, "name": "y", "color": "#000000", "flame_color": ""}],
        "reactions": [{"needs": [1, 3], "color": "#fff", "fx": "boom", "note": ""},
                      {"needs": [1], "color": "#00ff00", "fx": "boom", "note": "ok"}],
    })
    ids = [e["effect"] for e in plan["effects"]]
    assert ids == ["reagents", "flame", "force_field"]     # beaker added for the reaction
    flame, force = plan["effects"][1], plan["effects"][2]
    assert flame["gate"] == "always"
    assert flame["params"] == {"element": "none", "color1": "#ff3d00", "blow_out": True}
    assert force["gate"] == "pulse:2:1.5" and force["params"]["near_mm"] == 1000
    assert server.normalize_plan({"effects": [{"effect": "light", "gate": "hold:4", "params": []}]})["effects"][0]["gate"] == "always"
    assert plan["reagents"] == [{"button": 1, "name": "x", "color": "#ffffff", "flame_color": ""}]
    assert plan["reactions"] == [{"needs": [1], "color": "#00ff00", "fx": "none", "note": "ok"}]


def test_schema_and_prompt_cover_the_catalogue():
    ids = server.SCHEMA["properties"]["effects"]["items"]["properties"]["effect"]["enum"]
    assert ids == [e["id"] for e in catalog.EFFECTS]
    for e in catalog.EFFECTS:
        assert f"`{e['id']}`" in server.SYSTEM
        for name in e["params"]:
            assert f"- {name}:" in server.SYSTEM


# A stand-in for the browser: just enough DOM for web/app.js to start, load an
# experiment and draw frames. It catches a missing element id or a runtime error
# in the page script; it cannot tell whether the page looks right.
FAKE_PAGE = """
var T = 0, FRAME = null, RESP = {}, els = {}, SENT = [];
function mkEl() {
  var e = {style: {}, dataset: {}, children: [], value: '0', checked: false, hidden: false, textContent: '',
           className: '', tagName: 'DIV', width: 640, height: 170, _l: {},
           classList: {toggle: function () {}, add: function () {}, remove: function () {}},
           appendChild: function (c) { this.children.push(c); return c; },
           addEventListener: function (ev, fn) { (this._l[ev] = this._l[ev] || []).push(fn); },
           setAttribute: function () {},
           getContext: function () { return new Proxy({}, {get: function () { return function () {}; }}); }};
  e.parentNode = {classList: e.classList};
  return e;
}
var document = {
  getElementById: function (id) {
    if (IDS.indexOf(id) < 0) throw new Error('index.html has no element #' + id);
    return els[id] || (els[id] = mkEl());
  },
  createElement: mkEl, createTextNode: function () { return {}; }, addEventListener: function () {}
};
// Web Audio stand-in: any property is itself, any call returns itself, as a number it is 0.
var ANY = new Proxy(function () {}, {
  get: function (t, k) { return k === Symbol.toPrimitive ? function () { return 0; } : ANY; },
  apply: function () { return ANY; }, construct: function () { return ANY; }, set: function () { return true; }
});
var AudioContext = ANY;
var navigator = {mediaDevices: {getUserMedia: function () { return Promise.resolve({getTracks: function () { return []; }}); }}};
var window = globalThis, performance = {now: function () { return T; }};
function setInterval(fn) { FRAME = fn; }
function setTimeout() {}
function fetch(url) { return Promise.resolve({json: function () { return Promise.resolve(RESP[url]); }}); }
function TextEncoder() { this.encode = function (s) { return s; }; }
function Float32Array(n) { return []; }
// A board on Web Serial: feed() is what the board sends; every write is recorded and acknowledged.
var QUEUE = [], WAIT = null;
function feed(s) { if (WAIT) { var w = WAIT; WAIT = null; w({value: s, done: false}); } else QUEUE.push(s); }
function TextDecoder() { this.decode = function (s) { return s; }; }
var PORT = {
  open: function () { return Promise.resolve(); }, close: function () { return Promise.resolve(); },
  setSignals: function () { return Promise.resolve(); },
  readable: {getReader: function () { return {
    read: function () { return QUEUE.length ? Promise.resolve({value: QUEUE.shift(), done: false}) : new Promise(function (r) { WAIT = r; }); },
    cancel: function () { return Promise.resolve(); }, releaseLock: function () {}}; }},
  writable: {getWriter: function () { return {
    write: function (s) { SENT.push(s); feed('{"type":"ack","payload":{"action":"fx","ok":true}}\\n'); return Promise.resolve(); },
    releaseLock: function () {}}; }}
};
navigator.serial = {addEventListener: function () {}, requestPort: function () { return Promise.resolve(PORT); }};
function fire(id, ev, arg) { els[id]._l[ev].forEach(function (fn) { fn.call(els[id], arg || {preventDefault: function () {}}); }); }
function frames(n) { for (var i = 0; i < n; i++) { T += 33; FRAME(); } }
"""


def _page():
    """The page script started in the fake browser, with every preset as a chip."""
    html = (LAB / "web" / "index.html").read_text()
    ids = re.findall(r'id="([^"]+)"', html)
    assert len(ids) == len(set(ids)), "duplicate id in index.html"
    c = quickjs.Context()
    c.eval((LAB / "web" / "engine.js").read_text())
    c.eval("var IDS = " + json.dumps(ids))
    c.eval(FAKE_PAGE)
    chips = [{"id": p["id"], "title": p["title"], "subject": p["subject"]} for p in presets.PRESETS]
    resp = {"/api/catalog": {"catalog": catalog.CATALOG, "presets": chips}}
    for p in presets.PRESETS:
        resp["/api/preset/" + p["id"]] = {"plan": server.normalize_plan(p), "source": "preset"}
    c.eval("RESP = " + json.dumps(resp))
    c.eval((LAB / "web" / "app.js").read_text())

    def pump():
        while c.execute_pending_job():
            pass

    def load(preset_id):
        i = [p["id"] for p in presets.PRESETS].index(preset_id)
        c.eval(f"els.chips.children[{i}]._l.click[0]()")
        pump()

    pump()
    assert c.eval("typeof FRAME") == "function", "the page never started its frame loop"
    return c, pump, load


def test_page_script_starts_and_runs_every_preset():
    c, pump, load = _page()
    c.eval("frames(5)")
    assert c.eval("els.chips.children.length") == len(presets.PRESETS)
    for p in presets.PRESETS:
        load(p["id"])
        assert c.eval("els.notice.textContent") == "", (p["id"], c.eval("els.notice.textContent"))
        # Use every control while it runs: both buttons, the knob, a shake, a fall.
        c.eval("fire('b1', 'pointerdown'); frames(10); fire('b1', 'pointerup'); fire('b2', 'pointerdown'); frames(10);"
               "fire('b2', 'pointerup'); fire('kpress', 'pointerdown'); frames(5); fire('kpress', 'pointerup');"
               "fire('kup', 'click'); fire('kup', 'click'); fire('doShake', 'click'); frames(20);"
               "fire('doFall', 'click'); frames(60);")
        banner = c.eval("els.banner.textContent")
        assert "Effect error" not in banner, (p["id"], banner)
        assert c.eval("els.planBody.children.length") > 3, p["id"]


def test_page_drives_a_board_in_the_firmware_s_own_words():
    """What the page writes to the serial port must be what firmware/project.yaml parses."""
    token = re.compile(r"^(p[0-9a-f]{54}|t\d+,\d+|m-?\d+|r[0-9a-f]{6}|b[12][0-9a-f]{6}|k[012])$")
    c, pump, load = _page()
    c.eval("fire('connect', 'click')")
    pump()
    assert c.eval("els.boardState.textContent") == "Board connected"

    def step(tone_a=30, pole=0, dist=300, presses=(0, 0, 0)):
        value = [dist, 0, 0, 1, 0, 0, 0, 7, 0, *presses, 150, tone_a, 30, pole]
        line = {"type": "event", "payload": {"event_type": "sensor", "key": "s", "value": value}}
        c.eval("feed(%s)" % json.dumps(json.dumps(line) + "\n"))
        pump()
        c.eval("frames(1)")
        pump()

    def sent():
        toks = []
        for line in json.loads(c.eval("JSON.stringify(SENT)")):
            msg = json.loads(line)
            assert msg["action"] == "fx" and line.endswith("\n") and len(line) < 4096
            for tok in msg["value"].split(";"):
                assert token.match(tok), tok
                toks.append(tok)
        return toks

    # Two boards: the page makes this one a pole, then buzzes it as the other tone grows.
    load("magnet")
    for _ in range(60):
        step(tone_a=30, pole=2)                       # quiet room
    quiet = sent()
    assert "k2" in quiet and not any(t.startswith("t") for t in quiet)   # a pole's speaker is left alone
    assert not any(t.startswith("m") and t != "m0" for t in quiet)       # nothing near: no buzz
    c.eval("SENT = []")
    for i in range(60):
        step(tone_a=30 + i * 40, pole=2)              # the other board comes closer
    near = [int(t[1:]) for t in sent() if t.startswith("m")]
    assert near and max(near) > 200 and min(near) >= 0 and near == sorted(near)      # spins faster and faster, one way

    # One board and a flame test: pixels, button lights, crackle; the pole is switched off.
    c.eval("SENT = []")
    load("flame_test")
    for i in range(40):
        step(presses=(1 if i > 10 else 0, 0, 0))      # button 1 on the board: sodium
    flame = sent()
    assert "k0" in flame and any(t.startswith("p") for t in flame) and any(t.startswith("b1") for t in flame)
    last = [t for t in flame if t.startswith("p")][-1][1:]
    rgb = [[int(last[i + j:i + j + 2], 16) for j in (0, 2, 4)] for i in range(0, 54, 6)]
    assert all(r > g > b for r, g, b in rgb)          # sodium: yellow-orange in every pixel
    assert "Into the flame" in c.eval("els.banner.textContent")
    assert c.eval("els.notice.textContent") == ""


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok  ", name)
            except AssertionError as e:
                failed += 1
                print("FAIL", name, e)
    sys.exit(1 if failed else 0)
