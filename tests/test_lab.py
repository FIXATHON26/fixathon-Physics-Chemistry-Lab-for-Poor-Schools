"""Runs web/engine.js in a JS interpreter (pip install quickjs) against the catalogue.

    python -m pytest lab/tests        # or: python lab/tests/test_lab.py
"""

from __future__ import annotations

import asyncio
import json
import math
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import quickjs

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

import catalog  # noqa: E402
import presets  # noqa: E402
import server  # noqa: E402

REAGENTS = [{"button": 1, "name": "A", "color": "#ff0000", "flame_color": "#00ff00", "form": "liquid"},
            {"button": 2, "name": "B", "color": "#0000ff", "flame_color": "", "form": "powder"}]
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
                     reads: O.reads, tone: O.tone, scene: O.scene && O.scene.kind === 'pour' ? O.scene : null, lcd: O.lcd, grid: O.px, plots: O.plots, msg: O.msg, ring: O.ring, btn: O.btn,
                     pic: O.pic, events: O.events});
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
          down: [k % 40 < 10, k % 50 < 10, k % 60 < 10], presses: presses};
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


def bare(effect: str, gate: str = "always", **params) -> dict:
    """One effect and no reagents (a reagent with a flame colour lights its button on its own)."""
    return {"effects": [{"effect": effect, "gate": gate, "params": params}], "reagents": [], "reactions": []}


def at(frames: list, t: float) -> dict:
    """The first frame at or after time t."""
    return next(f for f in frames if f["t"] >= t)


def val(frame: dict, label: str):
    """The value of the readout with this label in a frame, or None if it is not shown."""
    return next((r["value"] for r in frame["reads"] if r["label"] == label), None)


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
        return run(one("force_field"), 1, STILL % (mm, 0, 0))["frames"][-1]["vib"]
    assert vib(60) > vib(120) > vib(300) > 0
    # Beyond far_mm the inverse square goes on (D6: one pole model, no cutoff); it was 0 there before.
    assert abs(vib(600) - (40 / 600) ** 2) < 1e-9
    assert abs(vib(80) / vib(160) - 4) < 0.01          # inverse square


def test_a_real_board_recording_covered_sensor_is_no_reading():
    """Replays real readings (tests/fixtures): a covered sensor's 1-4 mm must not count as a
    wall right in front of the board, so a force effect must not buzz at full strength."""
    rows = [json.loads(line) for line in (LAB / "tests" / "fixtures" / "2026-12-04-distance-min-static.ndjson").open()]
    rows = [(r["host_t"], r["packet"]["payload"]["value"]) for r in rows]
    assert any(v < 20 for _, v in rows) and any(v >= 20 for _, v in rows)
    script = "function (t) { var R = %s, v = R[0][1]; for (var i = 0; i < R.length && R[i][0] <= t; i++) v = R[i][1];" \
             " return {dist: v, az: 1, presses: [0, 0, 0]}; }" % json.dumps(rows)
    frames = run(one("force_field"), rows[-1][0], script)["frames"]
    covered = 0
    for f in frames:
        held = [v for t, v in rows if t <= f["t"]]
        if held and held[-1] < 20:
            covered += 1
            assert f["vib"] == 0, (f["t"], held[-1])
    assert covered > len(frames) / 2                  # most of this recording is a covered sensor


def test_a_second_board_pointed_at_this_one_is_a_magnet():
    # Two students walk together with their boards pointed at each other: 1 m to 5 cm and back.
    script = """function (t) {
      var mm = t < 6 ? 1000 - t / 6 * 950 : 50 + (t - 6) / 6 * 950;
      return {az: 1, dist: mm, presses: [0, 0, 0]};
    }"""
    f = run(presets.BY_ID["magnet"] and server.normalize_plan(presets.BY_ID["magnet"]), 12, script)["frames"]
    at = lambda t: next(x for x in f if x["t"] >= t)
    # Far apart the force is small, not nothing: the pole model's 1/d^2 has no end at far_mm (D6; this
    # asserted 0 beyond far_mm before).
    mm = lambda t: 1000 - t / 6 * 950 if t < 6 else 50 + (t - 6) / 6 * 950
    assert abs(at(1)["vib"] - (100 / mm(at(1)["t"])) ** 2) < 0.002
    assert 0 < at(4.5)["vib"] < at(5.2)["vib"] < at(5.9)["vib"]  # nearer and nearer
    assert at(5.9)["vib"] > 0.5 and at(11.5)["vib"] < at(1)["vib"]


def test_flame_default_is_red_and_yellow_and_reagent_recolours_it():
    plan = {"effects": [{"effect": "flame", "gate": "always", "params": {}}], "reagents": REAGENTS, "reactions": []}
    r = run(plan, 2, STILL % (500, 0, 0))
    px = r["frames"][-1]["px"]
    assert px[0] > 80 and px[2] == 0                    # red + yellow: no blue at all
    pressed = "function (t) { return {az: 1, presses: [t > 1 ? 1 : 0, 0, 0]}; }"
    px = run(plan, 3, pressed)["frames"][-1]["px"]
    assert px[1] > px[0]                                # reagent 1 burns green


# Raw inputs: a button picks a reagent up, shaking dissolves, tilting pours.
POUR = """function (t) {
  var tilt = %s, shake = %s;
  var a = tilt * Math.PI / 180;
  return {az: shake ? 1 + 1.2 * Math.sin(t * 40) : Math.cos(a), ay: shake ? 0 : Math.sin(a), ax: shake ? Math.sin(t * 37) : 0,
          presses: [%s, %s, 0], down: [false, false, false]};
}"""


def test_reagents_pick_shake_and_pour():
    # A (liquid) at 0.5 s, poured 1-4 s; B (crystals) at 5 s, tilted at once 5.5-6.5 s (nothing
    # pours), shaken 7-9 s, poured 9.5-12.5 s; then hands empty and a hard shake 14-15 s.
    # Tipped past level (100 degrees): the pour follows the beaker's shape, and below 90 degrees a
    # real beaker keeps what is under its lip (test_reagents_a_tipped_beaker_keeps_what_is_below_the_lip).
    tilt = "(t > 1 && t < 4) || (t > 5.5 && t < 6.5) || (t > 9.5 && t < 12.5) ? 100 : 0"
    shake = "(t > 7 && t < 9) || (t > 14 && t < 15)"
    r = run(one("reagents"), 16, POUR % (tilt, shake, "t > 0.5 ? 1 : 0", "t > 5 ? 1 : 0"))
    at = lambda t: next(f for f in r["frames"] if f["t"] >= t)
    val = lambda fr, label: next(x["value"] for x in fr["reads"] if x["label"] == label)
    assert val(at(0.8), "In your hand") == "A" and val(at(0.8), "In the big beaker") == "(empty)"
    assert at(0.8)["scene"]["hand"]["level"] == 1                     # picked up, nothing poured yet
    assert val(at(3.9), "In the big beaker") == "A"                     # tilting poured it
    assert at(2)["scene"]["pouring"] > 0.9 and at(3.9)["scene"]["hand"]["level"] == 0
    assert at(6.4)["scene"]["hand"]["level"] == 1                     # crystals do not pour
    assert at(6.4)["lcd"]["big"] == "SHAKE"
    assert at(9.2)["scene"]["hand"]["mixed"] == 1                     # shaking dissolved them
    assert val(at(12.4), "In the big beaker") == "A + B"
    assert "mixed" in r["msgs"] and r["clicks"] > 0                     # the reaction's note and its fizz
    assert min(at(13.5)["scene"]["beaker"]["color"]) > 200              # turned white, the reaction colour
    assert val(at(15.5), "In the big beaker") == "(empty)"              # a hard shake washed it out


# Colour checks for test_school_chemistry_*: each compares the beaker with itself or with the step
# before, so it says what the real colour is (blue, darker, whiter...) without a tuned number.
def _biggest(*chans):
    return lambda prev, c: all(c[i] > c[j] for i in chans for j in range(3) if j not in chans)


def _darker(prev, c):
    return sum(c) < sum(prev)


def _lighter(prev, c):
    return sum(c) > sum(prev)


def _whiter(prev, c):                 # milky: brighter and less tinted than the clear liquid before
    return sum(c) > sum(prev) and max(c) - min(c) < max(prev) - min(prev)


def _both(*checks):
    return lambda prev, c: all(k(prev, c) for k in checks)


# Each new chemistry preset, worked in the order its steps give: (button or "wash", the beaker's
# effect after it, a colour check or None).
SCHOOL_CHEMISTRY = {
    "limewater": [(1, "none", None), (2, "fizz", None), (3, "precipitate", _whiter)],
    "copper_hydroxide": [(1, "none", _biggest(2)), (2, "precipitate", _both(_biggest(2), _lighter)),
                         (3, "none", _both(_biggest(2), _darker))],
    "catalyst": [(1, "none", None), (2, "fizz", _darker), (3, "flash", None)],
    "starch_iodine": [(1, "none", None), (2, "none", _both(_darker, _biggest(2))), (3, "none", _lighter)],
    "cabbage": [(1, "none", _biggest(0, 2)), (2, "none", _biggest(0)), ("wash", "none", None),
                (1, "none", _biggest(0, 2)), (3, "none", _biggest(1, 2)), (2, "fizz", _biggest(0, 2))],
    "baking_soda": [(1, "none", None), (2, "fizz", None), (3, "cool", None),
                    ("wash", "none", None), (1, "none", None), (3, "cool", None)],
}


def _work(plan: dict, steps: list) -> list:
    """Press, dissolve and pour each step's reagent (or wash the beaker out); the beaker after each step."""
    form = {r["button"]: r["form"] for r in plan["reagents"]}
    default = next(e for e in catalog.EFFECTS if e["id"] == "reagents")["params"]["mix_time_s"]["def"]
    mix = next(e["params"].get("mix_time_s", default) for e in plan["effects"] if e["effect"] == "reagents")
    # The engine moves the colour toward its target as exp(-3t / mix_time_s): wait until less than
    # half a colour step (of 255) is left.
    settle = mix / 3 * math.log(2 * 255)
    presses, tilts, shakes, checks, t = [[], [], []], [], [], [], 0.0
    for b, _, _ in steps:
        if b == "wash":
            shakes.append((t + 0.5, t + 2))
            t += 3
        else:
            presses[b - 1].append(t + 0.2)
            if form[b] == "powder":
                shakes.append((t + 0.5, t + 2.5))
                t += 3.5
            if form[b] != "flame":
                tilts.append((t + 0.5, t + 4))                  # longer than a full small beaker takes
                t += 6                                          # and the empty hand is put down
            t += 0.5
        t += settle
        checks.append(t)
    script = """function (t) {
      var P = %s, T = %s, S = %s, inn = function (w) { return w.some(function (x) { return t > x[0] && t < x[1]; }); };
      var tilt = inn(T) ? 100 : 0, shake = inn(S), a = tilt * Math.PI / 180;   // past level: it all pours
      return {az: shake ? 1 + 1.2 * Math.sin(t * 40) : Math.cos(a), ay: shake ? 0 : Math.sin(a),
              ax: shake ? Math.sin(t * 37) : 0, down: [false, false, false],
              presses: P.map(function (q) { return q.filter(function (x) { return x <= t; }).length; })};
    }""" % (json.dumps(presses), json.dumps(tilts), json.dumps(shakes))
    r = run(plan, t + 0.5, script)
    assert not r["errors"], r["errors"]
    return [at(r["frames"], c)["scene"]["beaker"] for c in checks]


def test_school_chemistry_presets_give_the_real_colours_and_effects_in_order():
    for pid, steps in SCHOOL_CHEMISTRY.items():
        assert pid in presets.BY_ID, pid
        plan = server.normalize_plan(presets.BY_ID[pid])
        prev = None
        beakers = _work(plan, steps)
        for i, ((b, fx, check), bk) in enumerate(zip(steps, beakers)):
            assert bk["fx"] == fx, (pid, i, b, bk["fx"], fx)
            if check:
                assert check(prev, bk["color"]), (pid, i, b, prev, bk["color"])
            prev = bk["color"]


def test_titration_endpoint():
    knob = "function (t) { return {az: 1, knob: Math.floor(t * 4), presses: [0, 0, 0]}; }"
    r = run(one("titration"), 10, knob)
    ph = lambda t: next(x["value"] for x in next(f for f in r["frames"] if f["t"] >= t)["reads"] if x["label"] == "pH")
    assert ph(1) < 2 and ph(9) > 11                     # 4 mL in, then 36 mL in, of 25 mL to the endpoint
    assert any("Endpoint" in m for m in r["msgs"])



def test_titration_by_tilting_the_burette_drops_swirl_and_a_verdict():
    import math
    # Tip right over for 10 s (1.5 mL/s: 15 mL), swirl, then a slight tilt: drop by drop just past the endpoint.
    script = """function (t) {
      var a = %s, sh = %s;
      a = a * Math.PI / 180;
      return {ay: sh ? 0 : Math.sin(a), az: sh ? 1 + 1.2 * Math.sin(t * 40) : Math.cos(a), ax: sh ? Math.sin(t * 37) : 0,
              knob: 0, presses: [0, 0, 0]};
    }"""
    tilt = "t < 10 ? 80 : t < 11 ? 0 : t < 39 ? 50 : 0"                 # 15 + 28 x 0.375 = 25.5 mL
    r = run(one("titration"), 46, script % (tilt, "t > 10 && t < 11"))
    f = r["frames"]
    v = lambda t: val(at(f, t), "Titrant added")
    assert abs(v(9.99) - 15) < 0.2                                     # full tilt: 1.5 mL/s
    # Full tilt, 1.5 mL/s, is past the tip's jet onset (0.5 mL/s for the default tip: test_titration_tap_
    # jets_once_the_weber_number_passes_its_critical_value); 50 degrees, 0.375 mL/s, still drips.
    assert val(at(f, 5), "Tap") == "stream" and val(at(f, 20), "Tap") == "drop by drop"
    slow = (v(30) - v(20)) / 10
    assert 0.2 < slow < 0.5                                            # 50 degrees: (30/60)^2 x 1.5 = 0.375 mL/s
    assert r["clicks"] > 100                                           # every drop clicks
    assert any("Endpoint reached" in m for m in r["msgs"])
    assert any(m.startswith(("Excellent", "Good", "Overshot")) for m in r["msgs"])
    # Before the endpoint the patch where the drops land is pink, and a swirl clears it.
    patchy = run(one("titration"), 4, script % ("t < 2 ? 60 : 0", "t > 2.5"))["frames"]
    assert at(patchy, 1.9)["grid"][4][0] > at(patchy, 1.9)["grid"][4][1] + 40      # pink spot (phenolphthalein in base)
    assert max(at(patchy, 3.9)["grid"][4]) - min(at(patchy, 3.9)["grid"][4]) < 30   # swirled: colourless again
    # 50 mL is all the burette holds; a knob press refills it and clears the verdict.
    empty = run(one("titration"), 45, script % ("80", "false"))["frames"]
    assert abs(val(empty[-1], "Titrant added") - 50) < 1e-6
    refill = script.replace("presses: [0, 0, 0]", "presses: [0, 0, t > 46 ? 1 : 0]")
    again = run(one("titration"), 47, refill % ("t < 39 ? 80 : 0", "false"))["frames"]
    assert val(at(again, 45), "Result") and val(again[-1], "Result") is None and val(again[-1], "Titrant added") == 0
    # A burette cannot take titrant back, and the knob still adds measured amounts.
    knob = "function (t) { return {az: 1, knob: t < 2 ? Math.floor(t * 5) : 0, presses: [0, 0, 0]}; }"
    k = run(one("titration"), 3, knob)["frames"]
    assert val(at(k, 2.9), "Titrant added") == 9


# The board tipped by `tilt` degrees and the knob at `knob` clicks (JS expressions of t).
TI_SCRIPT = """function (t) {
  var a = (%s) * Math.PI / 180;
  return {ay: Math.sin(a), az: Math.cos(a), knob: %s, presses: [0, 0, 0]};
}"""
TI_TO_25 = "Math.min(25, Math.floor(t * 10))"                             # 1 mL a click: exactly equivalence


def _titration(secs: float, tilt: str = "0", knob: str = "0", **params) -> dict:
    """Runs titration for `secs` and draws the last frame. Returns every frame's message, readings,
    volume and pH; the last state; the drawing's ops and texts; and the model
    (LabEngine.titrationPh) for these parameters."""
    c = _scenes()
    c.eval("""function tiRun(planJson, secs, scriptSrc) {
      var eng = LabEngine.create(CATALOG), script = eval('(' + scriptSrc + ')'), O, t, frames = [];
      eng.load(JSON.parse(planJson));
      for (t = 0; t < secs; t += 1 / 30) {
        O = eng.tick(script(t), t);
        frames.push({t: t, msg: O.msg, reads: O.reads, v: O.scene.st.v, ph: O.scene.st.ph});
      }
      var g = RecordingContext(720, 400);
      LabScenes.draw(g, 720, 400, O, t);
      return JSON.stringify({frames: frames, st: O.scene.st, p: O.scene.p, ops: g.ops});
    }""")
    r = json.loads(c.eval("tiRun")(json.dumps(one("titration", **params)), secs, TI_SCRIPT % (tilt, knob)))
    r["texts"] = [o["text"] for o in r["ops"] if o["op"] == "text"]
    r["model"] = lambda v: c.eval("LabEngine.titrationPh(%s, %r)" % (json.dumps(r["p"]), v))
    return r


def _endpoint_frame(r: dict) -> int:
    return next(i for i, f in enumerate(r["frames"]) if f["msg"] and "Endpoint" in f["msg"])


def test_titration_endpoint_waits_for_the_indicator_to_change_colour():
    # Phenolphthalein in acid: exactly 25.00 mL, the equivalence point, is pH 7 and still colourless.
    exact = _titration(8, knob=TI_TO_25)
    assert abs(exact["st"]["v"] - 25) < 1e-9 and abs(exact["st"]["ph"] - 7) < 1e-9
    assert not [f for f in exact["frames"] if f["msg"] and "Endpoint" in f["msg"]]
    assert not exact["st"]["done"]
    # Then a slight tilt: the endpoint is the first frame past phenolphthalein's 8.2 stop: the first pink.
    acid = _titration(10, tilt="t > 8 ? 30 : 0", knob=TI_TO_25)
    f, i = acid["frames"], _endpoint_frame(acid)
    assert f[i]["ph"] > 8.2 >= f[i - 1]["ph"]
    # Base in the flask, a steady trickle through pH 10 to 8.2: the endpoint is the pink gone, not fading.
    base = _titration(10, tilt="t > 4 ? 50 : 0", knob="Math.min(24, Math.floor(t * 10))", analyte="base")
    f, i = base["frames"], _endpoint_frame(base)
    assert f[i]["ph"] <= 8.2 < f[i - 1]["ph"]
    # Universal indicator changes colour all along: the endpoint is the first titrant past equivalence.
    assert not _titration(8, knob=TI_TO_25, indicator="universal")["st"]["done"]
    assert _titration(8, knob="Math.min(26, Math.floor(t * 10))", indicator="universal")["st"]["done"]


def test_titration_endpoint_words_follow_the_colour_change():
    acid = _titration(10, tilt="t > 8 ? 30 : 0", knob=TI_TO_25)
    base = _titration(10, tilt="t > 8 ? 30 : 0", knob=TI_TO_25, analyte="base")
    said = lambda r: r["frames"][_endpoint_frame(r)]["msg"]
    assert "stays" in said(acid) and "gone" in said(base)                  # pink appears / pink disappears
    assert any("stays" in s for s in acid["texts"]) and any("gone" in s for s in base["texts"])
    assert not any("stays" in s for s in base["texts"])


def test_titration_verdict_is_worked_out_again_after_more_titrant():
    # A stream to 25.5 mL and a verdict; then tipped again, to 30 mL, and held still.
    r = _titration(40, tilt="t < 17 || (t > 27 && t < 30) ? 80 : 0")
    f = r["frames"]
    assert val(at(f, 26), "Result").startswith("Good") and abs(at(f, 26)["v"] - 25.5) < 0.05
    assert val(at(f, 29), "Result") is None                                 # titrant going in: no verdict yet
    assert val(f[-1], "Result").startswith("Overshot") and abs(r["st"]["v"] - 30) < 0.1


def test_titration_last_drop_and_curve_are_the_model_s():
    r = _titration(4, knob=TI_TO_25)
    assert r["st"]["phDrop"] == r["model"](25 - 0.05)                       # the pH one drop (0.05 mL) earlier
    assert "pH +" + "%.2f" % (r["st"]["ph"] - r["model"](25 - 0.05)) in r["texts"]
    # The whole burette in one frame: the curve still follows the model, not a straight chord.
    far = _titration(2, knob="t > 1 ? 50 : 0")
    gx, gy, gw, gh = 530, 42, 176, 192                                      # the graph box in K.titration
    curve = max((o for o in far["ops"] if o["op"] == "stroke" and o["color"] == "#ffb300" and o["width"] == 3),
                key=lambda o: sum(len(p) for p in o["paths"]))
    pts = sorted(pt for p in curve["paths"] for pt in p)
    for v in (10, 20, 40):
        x = gx + gw * v / 50
        a, b = max(p for p in pts if p[0] <= x), min(p for p in pts if p[0] >= x)
        y = a[1] if b[0] == a[0] else a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])
        assert abs(y - (gy + gh - gh * far["model"](v) / 14)) < 1, (v, y)    # within a pixel


def test_titration_tap_is_closed_only_when_nothing_flows():
    r = _titration(20, tilt="21.5")
    assert r["st"]["flow"] > 0 and r["st"]["v"] > 0
    assert val(r["frames"][-1], "Tap") == "drop by drop" and "drop by drop" in r["texts"]
    level = _titration(3)
    assert level["st"]["flow"] == 0 and val(level["frames"][-1], "Tap") == "closed" and "tap closed" in level["texts"]


def test_titration_keeps_the_equivalence_hidden_until_the_endpoint():
    before = _titration(3, knob="Math.min(20, Math.floor(t * 10))")
    assert val(before["frames"][-1], "Expected endpoint") is None
    assert not [s for s in before["texts"] if "equivalence" in s]
    after = _titration(4, knob="Math.min(27, Math.floor(t * 10))")
    assert val(after["frames"][-1], "Expected endpoint") == 25
    assert [s for s in after["texts"] if "equivalence" in s]


def test_titration_counts_only_the_water_the_reaction_made():
    texts = _titration(2)["texts"]
    assert "H2O made 0" in texts and "H2O 0" not in texts


def test_titration_upside_down_shows_the_angle_it_draws():
    texts = _titration(2, tilt="180")["texts"]
    assert "tilt 90°" in texts and "tilt 180°" not in texts


def test_titration_magnified_particles_do_not_cover_each_other():
    # The whole burette in: the most particles there will ever be, held still so none is flying in.
    r = _titration(5, knob="t > 1 ? 50 : 0")
    cx, cy, rr = 362, 150, 104                                              # the magnified circle in K.titration
    names = {"H+", "OH-", "H2O", "Na+", "Cl-"}
    parts, discs = [], []                                                   # a particle: the discs filled before its label
    for o in r["ops"]:
        if o["op"] == "fill" and o["paths"]:
            pts = [pt for p in o["paths"] for pt in p]
            mx, my = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            discs.append((mx, my, max(((p[0] - mx) ** 2 + (p[1] - my) ** 2) ** 0.5 for p in pts)))
        elif o["op"] == "text":
            if o["text"] in names and (o["at"][0] - cx) ** 2 + (o["at"][1] - cy) ** 2 < rr * rr:
                parts.append(discs)
            discs = []
    made = next(int(s.split()[-1]) for s in r["texts"] if s.startswith("H2O ") and s.split()[-1].isdigit())
    assert len(parts) == 5 * made                                           # spectators, 2x titrant's, water, excess
    for i in range(len(parts)):
        for j in range(i):
            for a in parts[i]:
                for b in parts[j]:
                    d = ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
                    assert d >= a[2] + b[2], (i, j, round(d, 2), round(a[2] + b[2], 2))


# ---- pouring from the beaker's shape (D3) and the board's picture of it ----
# The small beaker in the hand is a 100 mL low-form beaker, 50 mm across and 70 mm high (ISO 3819);
# full is its 100 mL. In the side view the liquid's area is conserved as it tips: it reaches the lip at
# tan = 2 h (1 - l) / w while the surface meets both walls (l >= 1/2), at tan = h / (2 l w) once it
# meets the base.
BEAKER_W, BEAKER_H, BEAKER_ML = 50, 70, 100
BEAKER_FULL = BEAKER_ML * 1000 / (math.pi * BEAKER_W ** 2 / 4 * BEAKER_H)


def _onset(l: float, aspect: float = BEAKER_W / BEAKER_H) -> float:
    """The tilt in degrees at which a straight-walled vessel filled to l of its height starts to pour."""
    t = 2 * (1 - l) / aspect if l >= 0.5 else 1 / (2 * l * aspect)
    return math.degrees(math.atan(t))


def _kept(deg: float) -> float:
    """What stays in the hand's beaker tipped by deg, in full beakers."""
    t, a = math.tan(math.radians(deg)), BEAKER_W / BEAKER_H
    return (1 - t * a / 2 if t * a <= 1 else 1 / (2 * a * t)) / BEAKER_FULL


def test_reagents_pour_starts_where_the_surface_reaches_the_lip():
    full = _onset(BEAKER_FULL)                                   # 37.3 degrees for a full beaker
    for tilt, pours in ((full - 1, False), (full + 1, True)):
        r = run(one("reagents"), 3, POUR % ("t > 0.5 ? %r : 0" % tilt, "false", "t > 0.2 ? 1 : 0", "0"))
        level = r["frames"][-1]["scene"]["hand"]["level"]
        assert (level < 1) == pours, (tilt, level)
        assert (r["frames"][-1]["pic"]["fields"]["sg"]) is True     # the board's stream gate is open either way


def test_reagents_a_tipped_beaker_keeps_what_is_below_the_lip():
    for tilt in (45, 60):                                        # the surface meets the far wall / the base
        r = run(one("reagents"), 16, POUR % ("t > 0.5 ? %d : 0" % tilt, "false", "t > 0.2 ? 1 : 0", "0"))
        levels = [f["scene"]["hand"]["level"] for f in r["frames"] if f["scene"]["hand"]]
        assert min(levels) >= _kept(tilt) - 1e-9 and levels[-1] < 1, (tilt, levels[-1], _kept(tilt))


def test_reagents_pour_over_the_lip_follows_the_weir_law():
    # Flow over a lip goes as the head to the power 1.5, the head as the share A over the lip: dA/dt =
    # -A^1.5 / POUR_SECS, so A^(-1/2) grows by dt / (2 POUR_SECS). Past level it all falls out at the full rate.
    secs = ctx().eval("LabEngine.POUR_SECS")
    for tilt in (45, 60):
        r = run(one("reagents"), 12, POUR % ("t > 0.5 ? %d : 0" % tilt, "false", "t > 0.2 ? 1 : 0", "0"))
        f = [(fr["t"], fr["scene"]["hand"]["level"] - _kept(tilt)) for fr in r["frames"] if fr["scene"]["hand"] and fr["t"] > 2]
        (t1, a1), (t2, a2) = f[0], f[-1]
        want = (a1 ** -0.5 + (t2 - t1) / (2 * secs)) ** -2
        assert abs(a2 - want) <= 0.02 * want, (tilt, a2, want)
    c = ctx()
    for level, deg in ((1, 100), (0.3, 90), (0.05, 180)):
        assert c.eval("LabEngine.pourShare(%r, %r)" % (level, deg)) == 1
    above = lambda level, deg: level - _kept(deg)
    k = c.eval("LabEngine.pourShare(1, 60)") / c.eval("LabEngine.pourShare(0.9, 60)")
    assert abs(k - (above(1, 60) / above(0.9, 60)) ** 1.5) < 1e-9


def test_reagents_lights_show_the_hand_below_and_the_big_beaker_on_top():
    grid = run(one("reagents"), 1, POUR % ("0", "false", "t > 0.2 ? 1 : 0", "0"))["frames"][-1]["grid"]
    assert all(grid[i][0] > grid[i][2] for i in range(3, 9))     # A (red) in hand: the bottom two rows
    assert all(grid[i][2] > grid[i][0] for i in range(3))        # the big beaker's light-blue water on top


def _jet_flow_ml_s(di_mm: float, do_mm: float) -> float:
    """Clanet & Lasheras (1999): the flow at which water from a tube of these diameters stops dripping."""
    rho, sigma, g, k = 998, 0.0728, 9.81, 0.37
    di, do = di_mm / 1000, do_mm / 1000
    bo, boo = di * math.sqrt(rho * g / (2 * sigma)), do * math.sqrt(rho * g / (2 * sigma))
    x = k * bo * boo
    wec = 4 * boo / bo * (1 + x - math.sqrt((1 + x) ** 2 - 1)) ** 2
    return math.sqrt(wec * sigma / (rho * di)) * math.pi * di * di / 4 * 1e6


def test_titration_tap_jets_once_the_weber_number_passes_its_critical_value():
    # The tap gives tilt_ml_per_s k^2 mL/s with k = (tilt - 20) / 60; the tip jets from the critical Weber
    # number's flow. With the catalogue's tip and with a wider one, just short of that tilt it drips, just
    # past it, a stream (and the board is told so).
    tip = catalog.BY_ID["titration"]["params"]
    for params in ({}, {"tip_inner_mm": 2, "tip_outer_mm": 4}):
        di = params.get("tip_inner_mm", tip["tip_inner_mm"]["def"])
        do = params.get("tip_outer_mm", tip["tip_outer_mm"]["def"])
        edge = 20 + 60 * math.sqrt(_jet_flow_ml_s(di, do) / 3)
        for tilt, tap in ((edge - 1, "drop by drop"), (edge + 1, "stream")):
            f = run(one("titration", tilt_ml_per_s=3, **params), 1, TI_SCRIPT % (tilt, 0))["frames"][-1]
            assert val(f, "Tap") == tap, (params, tilt, val(f, "Tap"))
            assert f["pic"]["fields"]["sw"] == (tap == "stream")
    # The shipped preset reaches a stream: tipped right over it pours past the onset, and near the
    # endpoint the page tells the student to slow down.
    plan = server.normalize_plan(presets.BY_ID["titration"])
    assert val(run(plan, 1, TI_SCRIPT % (90, 0))["frames"][-1], "Tap") == "stream"
    late = _titration(15, "90")                                  # 1.5 mL/s for 15 s: past 25 - 4 mL
    assert late["st"]["tap"] == "stream" and any(t.startswith("Slow down!") for t in late["texts"]), late["texts"]
    # A knob burst leaves the tap as fast as the tip still drips.
    f = run(one("titration"), 1, TI_SCRIPT % (0, "t > 0.5 ? 1 : 0"))["frames"]
    ev = next(e for fr in f for e in fr["events"] if e["name"] == "drop")
    assert abs(ev["fields"]["r"] - _jet_flow_ml_s(tip["tip_inner_mm"]["def"], tip["tip_outer_mm"]["def"]) / 0.05) < 1e-6, ev


def test_titration_spot_shows_the_titrant_s_own_ph():
    c = ctx()
    color = lambda ph: json.loads(c.eval("JSON.stringify(LabEngine.indicatorColor('universal', %r))" % ph))
    for analyte, molar, ph in (("acid", 0.1, 13), ("base", 0.01, 2)):   # a strong base 14 + log10 c, an acid -log10 c
        f = run(one("titration", indicator="universal", analyte=analyte, titrant_molar=molar), 1, TI_SCRIPT % (0, 0))
        cc = f["frames"][-1]["pic"]["fields"]["cc"]
        assert cc == color(ph) and cc != color(12.5 if analyte == "acid" else 1.5), (analyte, cc)


def test_titration_burette_is_drawn_in_the_titrant_s_colour_and_the_flask_lights_round_the_spot():
    past = run(one("titration"), 4, TI_SCRIPT % (0, "Math.min(27, Math.floor(t * 10))"))["frames"][-1]
    pic = past["pic"]["fields"]
    assert pic["bc"][0] > pic["bc"][1] + 40                      # past the endpoint the flask is pink ...
    assert pic["tc"] == [85, 96, 106]                            # ... the titrant (NaOH) stays colourless
    # The patch where drops land is pink in the middle light; the flask all round is not.
    patchy = run(one("titration"), 2, TI_SCRIPT % ("60", 0))["frames"][-1]["grid"]
    assert patchy[4][0] > patchy[4][1] + 40
    assert all(max(patchy[i]) - min(patchy[i]) < 30 for i in (0, 2, 6, 8))


# The board's screen drawn by web/boardscreen.js into a 160 x 80 RGB565 canvas, as the page's copy does.
SCREEN = """
function screenShot(g, samplesJson, now) {
  var st = LabBoardScreen.newState(), r = new LabBoardScreen.Raster(), samples = JSON.parse(samplesJson);
  LabBoardScreen.take(st, 'g', g.slice(1), 0);
  samples.forEach(function (a) { LabBoardScreen.sense(st, a[0], a[1], a[2]); });
  LabBoardScreen.frame(st, now, r);
  return JSON.stringify({buf: Array.from(r.buf), geo: LabBoardScreen.geometry, side: st.side});
}
"""


def _screen_ctx() -> quickjs.Context:
    c = quickjs.Context()
    c.eval((LAB / "web" / "boardscreen.js").read_text())
    c.eval(SCREEN)
    return c


def _shot(c, g: str, tilt: float = 0, samples=None, now: int = 1000):
    """The screen for picture token g with the board tipped by tilt along the long axis: pixel(x, y) as 8-bit RGB."""
    a = math.radians(tilt)
    samples = samples or [[0, round(1000 * math.sin(a)), round(1000 * math.cos(a))]]
    r = json.loads(c.eval("screenShot")(g, json.dumps(samples), now))

    def px(x, y):
        v = r["buf"][y * 160 + x]
        return ((v >> 11) << 3 | (v >> 13), ((v >> 5) & 63) << 2 | ((v >> 9) & 3), (v & 31) << 3 | ((v & 31) >> 2))
    return px, r["geo"], r["side"]


def _tint(rgb: str):
    """A liquid's fill on the screen: its colour with the grey taken out, at RGB565 (boardscreen.js lab_tint)."""
    c = [int(rgb[i:i + 2], 16) for i in (0, 2, 4)]
    mx, s = max(c), max(c) - min(c)
    r, g, b = (v * s // mx for v in c)
    r, g, b = r >> 3, g >> 2, b >> 3
    return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)


HAND_PIC = "gV,m=r,ha=0.714,hl=%s,hc=%s,hm=liquid,sg=%d,bc=2962ff,bl=%s,fx=none|uA"


def test_board_screen_liquid_fills_each_beaker_up_to_its_level_in_its_colour():
    c = _screen_ctx()
    for level in (0.25, 0.5, 0.75):
        px, geo, _ = _shot(c, HAND_PIC % (level, "ff2d95", 0, level))
        x = geo["lipX"] - round(geo["handH"] * 0.714) // 2                # down the middle of the hand's beaker
        surface = geo["lipY"] + geo["handH"] - round(level * geo["handH"])
        rows = [y for y in range(80) if px(x, y) == _tint("ff2d95")]
        assert rows and abs(min(rows) - 1 - surface) <= 1 and rows == list(range(min(rows), max(rows) + 1)), (level, rows)
        assert px(x, min(rows) - 1) != (0, 0, 0) and px(x, min(rows) - 3) == (0, 0, 0)   # the surface's highlight, air above
        bx = (geo["bx0"] + geo["bx1"]) // 2                                # and the big beaker, filled over 24 px
        big = [y for y in range(80) if px(bx, y) == _tint("2962ff")]
        assert abs(len(big) + 1 - round(level * (geo["bbot"] - geo["btop"] - 1))) <= 1, (level, len(big))


def test_board_screen_streams_only_while_the_surface_is_over_the_lip():
    c = _screen_ctx()

    def stream(level, tilt, gate=1):
        px, geo, _ = _shot(c, HAND_PIC % (level, "ff2d95", gate, 0.3), tilt)
        # between the lip and the big beaker's wall nothing but a stream is ever drawn
        return any(px(x, y) != (0, 0, 0) for x in range(geo["lipX"] + 1, geo["bx0"]) for y in range(geo["lipY"] - 4, geo["btop"]))
    for level in (0.3, 0.5, BEAKER_FULL, 0.9):
        edge = _onset(level, 0.714)
        for tilt in range(0, 90, 2):
            if abs(tilt - edge) >= 1.5:                                    # the board's tilt is in whole degrees
                assert stream(level, tilt) == (tilt > edge), (level, tilt, edge)
    assert not stream(0.95, 0)                                             # a flat board never pours, however full
    assert not stream(0.9, 80, gate=0)                                     # nor while the page's gate is shut (shaking)


def test_board_screen_draws_a_colourless_liquid_as_an_outline_not_a_grey_fill():
    c = _screen_ctx()
    px, geo, _ = _shot(c, HAND_PIC % (0.6, "e8f4ff", 0, 0.5))           # the presets' clear acid
    w = round(geo["handH"] * 0.714)
    x, y = geo["lipX"] - w // 2, geo["lipY"] + geo["handH"] - 4          # inside the liquid
    clear = (0x55, 0x60, 0x6a)                                           # engine.js CLEAR: "colourless" on an LED
    assert px(x, y) == _tint("e8f4ff") and sum(px(x, y)) < sum(clear)   # its faint tint only: no grey fill
    surface = geo["lipY"] + geo["handH"] - round(0.6 * geo["handH"])
    assert any(sum(px(x, s)) > sum(clear) for s in range(surface - 1, surface + 2))   # the surface's highlight
    assert sum(px(geo["lipX"] - w, y)) > sum(clear) and sum(px(geo["lipX"], y)) > sum(clear)   # and the glass round it


def test_board_screen_tips_to_the_side_gravity_shows_beyond_the_scatter_at_rest():
    c = _screen_ctx()
    still = [[0, (-2, 2)[i % 2], 1000] for i in range(48)]               # at rest: +-2 mg of scatter
    g = HAND_PIC % (0.5, "ff2d95", 1, 0.3)
    assert _shot(c, g, samples=still)[2] == 1
    assert _shot(c, g, samples=still + [[0, -5, 1000]])[2] == 1          # within the scatter: the side is held
    assert _shot(c, g, samples=still + [[0, -60, 1000]])[2] == -1        # beyond it: it tips the other way
    assert _shot(c, g, samples=still + [[0, -60, 1000], [0, 0, 1000]])[2] == -1   # and stays there when flat



def test_board_screen_side_does_not_flicker_on_noise_about_level_and_follows_a_real_tilt():
    # Seeded white noise on the long axis about level (and 1 mg off it): the side may change only as often
    # as a 3-standard-error excursion of the mean happens by chance (0.27 % of samples, two-sided), and
    # in fact the mean of a window moves slowly, so far less. The old rule (one sample against 3 times the
    # stillest window's scatter) flipped about 2 % of samples.
    c = _screen_ctx()
    c.eval("""function sides(samplesJson) {
      var B = LabBoardScreen, st = B.newState(), out = [];
      JSON.parse(samplesJson).forEach(function (a) { B.sense(st, a[0], a[1], a[2]); out.push(st.side); });
      return JSON.stringify(out);
    }""")
    rnd = random.Random(20261205)
    n = 3000
    for sigma, offset in ((3, 0), (10, 0), (3, 1)):
        samples = [[0, round(offset + rnd.gauss(0, sigma)), 1000] for _ in range(n)]
        got = json.loads(c.eval("sides")(json.dumps(samples)))
        flips = sum(1 for x, y in zip(got, got[1:]) if x != y)
        assert flips <= 0.0027 * n, (sigma, offset, flips)
    # A real tilt the other way, well beyond the noise (30 mg, under 2 degrees): the side turns within a window.
    still = [[0, round(rnd.gauss(0, 3)), 1000] for _ in range(200)]
    tipped = [[0, round(-30 + rnd.gauss(0, 3)), 1000] for _ in range(16)]
    got = json.loads(c.eval("sides")(json.dumps(still + tipped)))
    assert got[199] == 1 and got[-1] == -1, got[195:]


# ---- the F and P pictures mean what the engine says (D5, D6, D7) ----
DRAW_PIC = """
function drawPic(picJson, mm, nowsJson) {
  var B = LabBoardScreen, st = B.newState(), rec = null, nows = JSON.parse(nowsJson);
  B.take(st, 'g', B.encode(JSON.parse(picJson)).slice(1), nows[0]);
  B.sense(st, 0, 0, 1000); B.range(st, mm);
  nows.forEach(function (t) { rec = new B.Recorder(); B.frame(st, t, rec); });
  return JSON.stringify({ops: rec.ops, hits: st.gasHits, geo: B.geometry});
}
"""


def _draw_pic(pic: dict, mm: int, nows=(0,)) -> dict:
    """The display list of the last frame the page's copy of the board draws for the engine's picture."""
    assert pic, "the engine gave no picture"
    c = _screen_ctx()
    c.eval(DRAW_PIC)
    return json.loads(c.eval("drawPic")(json.dumps(pic), mm, json.dumps(list(nows))))


def _net_crossings(ops, colours, x, y0, y1) -> int:
    """Field-line segments in these colours crossing the vertical x between y0 and y1, + left to right."""
    n = 0
    for op in ops:
        if op[0] != "line" or op[5] not in colours or (op[1] < x) == (op[3] < x):
            continue
        y = op[2] + (op[4] - op[2]) * (x - op[1]) / (op[3] - op[1])
        if y0 < y < y1:
            n += 1 if op[3] > op[1] else -1
    return n


def test_induction_board_screen_lines_through_the_coil_follow_the_engine_s_flux():
    plan = server.normalize_plan(presets.BY_ID["induction"])
    flip = "function (t) { return {az: 1, dist: %d, knob: 0, presses: [t > 1 ? 1 : 0, 0, 0]}; }"
    seen = set()
    for mm, script in ((25, STILL % (25, 0, 0)), (40, STILL % (40, 0, 0)), (60, STILL % (60, 0, 0)), (110, STILL % (110, 0, 0)),
                       (35, flip % 35), (400, STILL % (400, 0, 0))):
        f = run(plan, 2.5, script)["frames"][-1]
        phi = abs(val(f, "Flux through the coil") / val(f, "Coil turns"))              # the engine's flux per turn
        d = _draw_pic(f["pic"], mm)
        geo, K = d["geo"], d["geo"]["fluxK"]
        assert min(abs(phi * 2 * K - (2 * k + 1)) for k in range(K)) > 0.05, (mm, phi)   # not at a line's edge
        want = 2 * sum(1 for k in range(K) if (2 * k + 1) / (2 * K) < phi)            # lines at equal steps of flux
        cx = geo["mxc"] + mm * geo["crad"] / 40                                       # the coil's plane, its radius 40 mm
        y0, y1 = geo["caxy"] - geo["crad"], geo["caxy"] + geo["crad"]
        drawn = _net_crossings(d["ops"], (geo["field"], geo["yellow"]), cx, y0, y1)
        lit = _net_crossings(d["ops"], (geo["yellow"],), cx, y0, y1)
        # every line leaves the magnet once: those lit yellow are exactly the ones through the coil
        yellow = sum(1 for op in d["ops"] if op[0] == "line" and op[5] == geo["yellow"] and op[1:3] == [geo["mxc"], geo["caxy"]]
                     and op[3:5] != op[1:3])
        assert drawn == want == lit == yellow, (mm, phi, want, drawn, lit, yellow)
        seen.add(want)
    assert len(seen) >= 3 and 0 in seen                                               # none far away, more and more near


def test_boyle_board_screen_piston_follows_the_board_s_own_distance():
    plan = server.normalize_plan(presets.BY_ID["boyle"])
    pic = run(plan, 0.5, STILL % (300, 0, 0))["frames"][-1]["pic"]
    far = pic["fields"]["fr"]
    for mm in (400, 300, 200, 100, 50):
        d = _draw_pic(pic, mm)
        geo = d["geo"]
        piston = [op for op in d["ops"] if op[0] == "fill" and op[3:5] == [2, geo["gy1"] - geo["gy0"] - 1]]
        assert len(piston) == 1 and piston[0][5] == geo["measured"], piston                 # measured: the board's own reading
        assert piston[0][1] == geo["gx0"] + int(geo["gl"] * mm / far), (mm, piston[0][1])   # V = d / far of the cylinder
        assert any(op[0] == "text" and op[5] == "hand %d mm" % mm for op in d["ops"])


def test_boyle_pressure_times_distance_stays_the_same():
    plan = server.normalize_plan(presets.BY_ID["boyle"])
    near, far = (plan["effects"][0]["params"][k] for k in ("near_mm", "far_mm"))
    for mm in range(int(near), int(far) + 1, 25):
        P = val(run(plan, 0.2, STILL % (mm, 0, 0))["frames"][-1], "Pressure")
        assert abs(P * mm - far) <= P * 1, (mm, P)                          # within one 1 mm step of the sensor
    assert val(run(plan, 0.2, STILL % (int(near) // 2, 0, 0))["frames"][-1], "Pressure") == far / near   # the piston stops at near


def test_boyle_board_screen_dots_hit_the_piston_as_often_as_the_volume_allows():
    plan = server.normalize_plan(presets.BY_ID["boyle"])
    pic = run(plan, 0.5, STILL % (300, 0, 0))["frames"][-1]["pic"]
    n, u, far = pic["fields"]["n"], pic["fields"]["u"], pic["fields"]["fr"]
    rate = u * sum(abs(math.cos(math.radians(int(360 * (2 * i + 1) / (2 * n))))) for i in range(n)) / 2   # at V = 1, a second
    secs = 30
    for mm in (400, 200, 100):
        hits = _draw_pic(pic, mm, range(0, secs * 1000 + 1, 33))["hits"]
        # Each dot's hits are its crossings, so the count can be off by one per dot, no more.
        assert abs(hits - rate * secs * far / mm) <= n, (mm, hits, rate * secs * far / mm)


SEEDED = "(function () { var s = 12345; Math.random = function () { s = (s * 1103515245 + 12345) %% 2147483648; return s / 2147483648; }; })();"


def test_boyle_clicks_come_as_often_as_the_drawn_dots_hit_the_piston():
    plan = server.normalize_plan(presets.BY_ID["boyle"])
    c = ctx()
    c.eval(SEEDED % ())
    secs = 120
    for mm in (400, 100):
        r = json.loads(c.eval("run")(json.dumps(plan), secs, STILL % (mm, 0, 0)))
        pic = r["frames"][-1]["pic"]["fields"]
        rate = pic["u"] * sum(abs(math.cos(math.radians(int(360 * (2 * i + 1) / (2 * pic["n"]))))) for i in range(pic["n"])) / 2
        want = rate * pic["fr"] / mm * secs                                  # the dots' hits on the piston (test above)
        assert abs(r["clicks"] - want) < 5 * math.sqrt(want), (mm, r["clicks"], want)   # a Poisson count: 5 sd


def test_boyle_lights_fill_from_one_atmosphere_to_the_highest_pressure():
    plan = server.normalize_plan(presets.BY_ID["boyle"])
    near, far = (plan["effects"][0]["params"][k] for k in ("near_mm", "far_mm"))
    lit = lambda mm: sum(1 for p in run(plan, 0.3, STILL % (mm, 0, 0))["frames"][-1]["grid"] if max(p) > 0)
    assert lit(far) == 0 and lit(near) == 9
    for mm in (300, 200, 100):
        k = (far / mm - 1) / (far / near - 1)                                # (P - 1) / (P at near - 1)
        assert lit(mm) == math.ceil(9 * k - 1e-9), (mm, lit(mm), 9 * k)


def test_magnet_board_screen_draws_the_measured_gap_and_the_pole_model_s_force():
    plan = server.normalize_plan(presets.BY_ID["magnet"])
    p = plan["effects"][0]["params"]
    for mm in (150, 300, 1000):
        f = run(plan, 0.5, STILL % (mm, 0, 0))["frames"][-1]
        force = val(f, "Magnetic repulsion") / 100
        assert abs(force - min(1, (p["near_mm"] / mm) ** 2)) < 1e-9, (mm, force)   # 1/d^2, no end at far_mm
        assert all(px[0] > 0 and px[1] == px[2] == 0 for px in f["grid"])         # our pole, north, in red
        d = _draw_pic(f["pic"], mm)
        ops, geo = d["ops"], d["geo"]
        scale = 152 / (2 * f["pic"]["fields"]["ml"] + p["far_mm"])                 # two magnets and far_mm across
        gap = [op for op in ops if op[0] == "line" and op[2] == op[4] and op[5] == geo["measured"]]
        assert len(gap) == 1 and abs(abs(gap[0][3] - gap[0][1]) - mm * scale) <= 1, (mm, gap)
        letters = [op[5] for op in ops if op[0] == "text" and op[5] in ("N", "S")]
        assert letters == ["S", "N", "N", "S"] or mm * scale > 160, letters        # like poles face each other
        assert any(op[0] == "text" and op[5] == "gap %d mm" % mm for op in ops)
        assert any(op[0] == "text" and op[5].startswith("pole model") for op in ops)



def test_magnet_board_screen_keeps_both_force_arrows_whole_on_the_screen():
    plan = server.normalize_plan(presets.BY_ID["magnet"])
    for mm in (20, 60, 150, 400):
        f = run(plan, 0.5, STILL % (mm, 0, 0))["frames"][-1]
        d = _draw_pic(f["pic"], mm)
        white = [op for op in d["ops"] if op[0] == "line" and op[5] == d["geo"]["white"]]
        assert white and all(0 <= x <= 159 for op in white for x in (op[1], op[3])), (mm, white)
        heights = {op[2] for op in white if op[2] == op[4]}           # the two shafts, at their two heights
        assert len(heights) == 2, (mm, white)

def test_induction_button_shows_the_pole_toward_the_coil():
    plan = server.normalize_plan(presets.BY_ID["induction"])
    script = "function (t) { return {az: 1, dist: 300, knob: 0, presses: [t > 1 ? 1 : 0, 0, 0]}; }"
    f = run(plan, 2, script)["frames"]
    assert at(f, 0.5)["pic"]["fields"]["an"] == 0 and at(f, 1.9)["pic"]["fields"]["an"] == 180
    btn = json.loads(ctx().eval("""(function () {
      var e = LabEngine.create(CATALOG), out = [];
      e.load(%s);
      for (var t = 0; t < 2; t += 1 / 30) out.push(e.tick({az: 1, dist: 300, presses: [t > 1 ? 1 : 0, 0, 0]}, t).btn[0]);
      return JSON.stringify(out); })()""" % json.dumps(plan)))
    assert btn[10][0] > btn[10][2] and btn[-1][2] > btn[-1][0]                  # N red, then S blue once turned round


# ---- the board draws what the page's copy draws (D8) ----
# The drawer is written twice: plain C between `// lab_draw begin` and `// lab_draw end` in
# firmware/project.yaml (the board), and web/boardscreen.js (the page's copy). Both are fed the same
# script, one command a line, and print the display list of every frame:
#   T <letter> <now> <payload>   a token as the fx line carries it (g picture, e event, d text)
#   S <ax> <ay> <az>             one accelerometer sample, in mg
#   D <mm>                       one distance reading, in mm (as the sensor gives it: 32767 for none)
#   F <now>                      draw a frame at board time now (ms, unsigned 32-bit)
#   P <us>                       the drawer draws every us microseconds while a picture moves (lab_pace)
PARITY_JS = """
function parityRun(script) {
  var B = LabBoardScreen, st = B.newState(), out = [];
  script.split('\\n').forEach(function (ln) {
    if (ln.charAt(0) === 'T') {
      var rest = ln.slice(4), sp = rest.indexOf(' ');
      B.take(st, ln.charAt(2), sp < 0 ? '' : rest.slice(sp + 1), (+rest.slice(0, sp < 0 ? rest.length : sp)) >>> 0);
    } else if (ln.charAt(0) === 'S') {
      var a = ln.split(' ');
      B.sense(st, +a[1], +a[2], +a[3]);
    } else if (ln.charAt(0) === 'D') {
      B.range(st, +ln.slice(2));
    } else if (ln.charAt(0) === 'P') {
      B.pace(st, +ln.slice(2));
    } else if (ln.charAt(0) === 'F') {
      var rec = new B.Recorder();
      out.push('frame ' + st.dirty);
      B.frame(st, (+ln.slice(2)) >>> 0, rec);
      rec.ops.forEach(function (op) { out.push(op.join(' ')); });
      out.push('after anim=' + st.anim + ' tilt=' + st.tilt + ' side=' + st.side);
    }
  });
  return out.join('\\n');
}
"""

# The recording LabGfx and the same script reader in C. Each token is handed over as the board's fx
# parser hands it: a pointer into the line and a length, with more of the line after it.
PARITY_C = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
%s
static void rec_fill(LabGfx *g, int x, int y, int w, int h, uint16_t c) { (void)g; printf("fill %%d %%d %%d %%d %%d\n", x, y, w, h, c); }
static void rec_line(LabGfx *g, int x0, int y0, int x1, int y1, uint16_t c) { (void)g; printf("line %%d %%d %%d %%d %%d\n", x0, y0, x1, y1, c); }
static void rec_tri(LabGfx *g, int x0, int y0, int x1, int y1, int x2, int y2, uint16_t c) {
  (void)g; printf("tri %%d %%d %%d %%d %%d %%d %%d\n", x0, y0, x1, y1, x2, y2, c);
}
static void rec_disc(LabGfx *g, int x, int y, int r, uint16_t c) { (void)g; printf("disc %%d %%d %%d %%d\n", x, y, r, c); }
static void rec_ring(LabGfx *g, int x, int y, int r, uint16_t c) { (void)g; printf("ring %%d %%d %%d %%d\n", x, y, r, c); }
static void rec_rrect(LabGfx *g, int x, int y, int w, int h, int r, uint16_t c) { (void)g; printf("rrect %%d %%d %%d %%d %%d %%d\n", x, y, w, h, r, c); }
static void rec_text(LabGfx *g, int x, int y, int size, uint16_t c, const char *s) { (void)g; printf("text %%d %%d %%d %%d %%s\n", x, y, size, c, s); }
static char line[8192], tok[8300];
int main(void) {
  LabGfx g = {rec_fill, rec_line, rec_tri, rec_disc, rec_ring, rec_rrect, rec_text};
  LabState st;
  int first = 1;
  lab_new(&st);
  while (fgets(line, sizeof line, stdin)) {
    size_t n = strlen(line);
    if (n && line[n - 1] == '\n') line[--n] = 0;
    if (line[0] == 'T' && n >= 4) {
      char *end;
      uint32_t now = (uint32_t)strtoul(line + 4, &end, 10);
      const char *p = *end == ' ' ? end + 1 : end;
      int len = (int)strlen(p);
      memcpy(tok, p, len);
      memcpy(tok + len, ";Zx,q=9|uMORE", 14);
      lab_take(&st, line[2], tok, len, now);
    } else if (line[0] == 'S') {
      int ax, ay, az;
      if (sscanf(line + 1, "%%d %%d %%d", &ax, &ay, &az) == 3) lab_sense(&st, ax, ay, az);
    } else if (line[0] == 'D') {
      lab_range(&st, atoi(line + 2));
    } else if (line[0] == 'P') {
      lab_pace(&st, (uint32_t)strtoul(line + 2, NULL, 10));
    } else if (line[0] == 'F') {
      uint32_t now = (uint32_t)strtoul(line + 2, NULL, 10);
      printf("%%sframe %%d\n", first ? "" : "\n", st.dirty);
      first = 0;
      lab_frame(&st, now, &g);
      printf("after anim=%%d tilt=%%d side=%%d", st.anim, st.tilt, st.side);
    }
  }
  return 0;
}
"""


class Skip(Exception):
    """A test that could not run here, with the reason (the runner below names it)."""


def _skip(reason: str):
    if "pytest" in sys.modules:
        sys.modules["pytest"].skip(reason)
    raise Skip(reason)


def _c_drawer() -> str:
    """The C drawer as the board compiles it: the lab_draw block of firmware/project.yaml."""
    text = (LAB / "firmware" / "project.yaml").read_text()
    m = re.search(r"^[ \t]*// lab_draw begin\n(.*?)^[ \t]*// lab_draw end", text, re.S | re.M)
    assert m, "firmware/project.yaml has no // lab_draw begin ... // lab_draw end block"
    return m.group(1)


def _c_parity_runner(drawer: str) -> Path:
    """Compiles the drawer with the recording LabGfx; returns the program."""
    gpp = shutil.which("g++")
    if not gpp:
        _skip("g++ not found")
    out = Path(tempfile.mkdtemp(prefix="lab_parity_"))
    (out / "parity.cpp").write_text(PARITY_C % drawer)
    r = subprocess.run([gpp, "-std=c++11", "-O1", "-Wall", "-Wextra", "-Werror", "-o", str(out / "parity"), str(out / "parity.cpp")],
                       capture_output=True, text=True)
    assert r.returncode == 0, "the lab_draw block does not compile:\n" + r.stderr[-3000:]
    return out / "parity"


def _tilted(deg: float, side: int = 1, wobble: int = 0) -> str:
    """One accelerometer sample with the board tipped by deg along the screen's long axis, to `side`."""
    a = math.radians(deg)
    return "S 0 %d %d" % (side * round(1000 * math.sin(a)) + wobble, round(1000 * math.cos(a)))


def _at_rest(n: int, deg: float = 0, side: int = 1) -> list:
    return [_tilted(deg, side, (-2, 2)[i % 2]) for i in range(n)]       # +-2 mg of scatter


REAGENT_PIC = "gV,m=r,ha=0.714,hl=%s,hc=%s,hm=%s,sg=%d,bc=cee7ff,bl=%s,fx=%s|u%s"
TITRATION_PIC = ("gV,m=t,tc=52616b,bc=%s,cc=ff2c94,cs=%s,fl=0.375,bu=%s,ta=20,tb=60,dr=%s,sw=%d,en=%d"
                 "|s2.00 mL  pH 1.1|uyour tilt turns the tap")
WRAP = 2 ** 32
PAIR_PIC = "gF,m=pair,lk=%d,ml=%d,fr=%d,f=%s|spole model  force 25%%|u100%% = force at 10 cm"
COIL_PIC = "gF,m=coil,an=%d,ca=40,nd=%s,fc=%d|scurrent +12 mA|uturns 100"
GAS_PIC = "gP,m=gas,n=%d,u=%d,nr=50,fr=400%s,c=69f0ae|sP 2.00 atm  V 50%%|sdots at the average speed"


def _parity_fixtures() -> dict:
    """Scripts for both drawers: tokens as the page sends them, accelerometer samples and the board's clock."""
    def T(now, token):                                                 # a whole token: its letter, then the rest
        return "T %s %d %s" % (token[0], now % WRAP, token[1:])

    def F(now):
        return "F %d" % (now % WRAP)
    fx = {}
    fx["text screen"] = [T(0, "dff2d9540|Hands-on Lab|Ready|Pick an experiment"), *_at_rest(3), F(10),
                         T(20, "d00ff0063|A title longer than twenty letters|Long big line|a note"), F(30),
                         T(40, "dzz12x9|a|b"), T(41, "d12"), T(42, "d123456789|||"), F(50)]
    fx["flat board: no stream"] = [T(0, REAGENT_PIC % (0.9, "ff2d95", "liquid", 1, 0.3, "none", "Sodium hydroxide")),
                                   *_at_rest(20), F(1000)]
    pour = [T(0, REAGENT_PIC % (0.727, "e7f3ff", "liquid", 1, 0.167, "none", "Hydrochloric acid")), *_at_rest(40)]
    for deg in (20, 37, 38, 45, 60, 75, 90, 100, 150, 180):
        pour += [_tilted(deg), F(1000 + deg)]
    # Past the scatter the other way: the mean of the last LAB_WIN samples turns over, then a flat board holds it.
    pour += [_tilted(60, -1), F(1990), *[_tilted(60, -1)] * 8, F(2000), _tilted(60, -1), _tilted(0), F(2100)]
    fx["tilted: pouring"] = pour
    low = [T(0, REAGENT_PIC % (0.2, "2962ff", "liquid", 1, 0.5, "none", "Copper sulfate")), *_at_rest(20)]
    for deg in (10, 30, 50, 63, 70, 85, 89):                           # the surface meets the base
        low += [_tilted(deg), F(500 + deg), _tilted(deg, -1), F(600 + deg)]
    fx["tilted: nearly empty"] = low
    effects = [*_at_rest(20, 30)]
    t0 = WRAP - 2500                                                   # the clock wraps during the effects
    for k, name in enumerate(("fizz", "explode", "precipitate", "flash", "heat", "cool", "smoke", "glow", "none")):
        at = t0 + k * 10000
        effects.append(T(at, REAGENT_PIC % (0.5, "ff2d95", "liquid", 0, 0.5, name, "Mix")))
        for age in (0, 150, 499, 500, 1199, 1200, 2500, 3999, 4000, 4199, 4200, 5999, 6000, 9000):
            effects.append(F(at + age))
    fx["effects over time"] = effects
    solids = [*_at_rest(20, 50, -1),
              T(0, "gV,m=r,ha=0.714,hl=0.727,hc=adb6bd,hm=lumps,hn=6,sg=1,bc=deefff,bl=0.167,fx=none|uZinc"), F(10),
              T(20, "gV,m=r,ha=0.714,hl=0.727,hc=b5bade,hm=powder,hg=1,gc=5a186b,sg=0,bc=cee7ff,bl=0.167,fx=none"
                         "|uPotassium permanganate"), F(30),
              T(40, "gV,m=r,ha=0.714,hl=0.727,hc=ada2d6,hm=powder,hg=0.4,sg=0,bc=cee7ff,bl=0,fx=none"), F(50),
              T(60, "gV,m=r,hl=0.5,hc=ff2d95,hm=liquid,sg=1,bc=cee7ff,bl=0.3,fx=glow|uno width"), F(70),
              T(80, "gV,m=r,ha=999999999999,hl=0.5,hc=ff2d95,sg=1|uvery wide"), F(90)]
    fx["lumps, grains, no width, huge width"] = solids
    ti = [*_at_rest(20, 30)]
    for k, (dr, sw, en) in enumerate((("0.97", 0, 0), ("6", 0, 0), ("30", 0, 0), ("0", 1, 0), ("0", 0, 1))):
        ti.append(T(k * 5000, TITRATION_PIC % ("52616b", 1, 0.966, dr, sw, en)))
        ti += [F(k * 5000 + ms) for ms in (0, 33, 97, 140, 333, 1000, 1031, 2222)]
    for deg in (0, 10, 20, 40, 60, 80, 120):                           # the tap follows the tilt
        ti += [_tilted(deg), F(30000 + deg)]
    ti.append(T(31000, "gV,m=t,bc=ff2c94,cs=0.667,fl=1,bu=0,ta=20,tb=0,dr=0.435|uno colours, tb 0"))
    ti.append(F(31010))
    fx["titration"] = ti
    wrap = WRAP - 300
    burst = [*_at_rest(20, 30), T(wrap - 100, TITRATION_PIC % ("ff2c94", 0, 0.5, "6", 0, 0)),
             T(wrap, "edrop,n=20,r=32.759")]
    burst += [F(wrap + ms) for ms in (0, 10, 31, 100, 299, 300, 301, 450, 700, 1000)]
    burst += [T(2000, "edrop,n=3"), F(2010), T(2100, "edrop,n=-3,r=5"), F(2110), T(2200, "edropx,n=3,r=5"),
              F(2210), T(2300, "edrop"), F(2310), T(2400, "efoo,n=3,r=5"), F(2410),
              T(2500, "edrop,n=2.9,r=0.5"), *[F(2500 + ms) for ms in (0, 1000, 1999, 2000, 2400)]]
    fx["drop events across the clock's wrap"] = burst
    # Drops or a stream by how often the drawer draws: the board's tick, a fast page, either side of two
    # frames a drop (30 drops a second: 33 333 us apart), none known, and the longest the clock can say.
    paced = [*_at_rest(20, 30), "P 33000", T(0, TITRATION_PIC % ("52616b", 1, 0.5, "30", 0, 0))]
    for k, us in enumerate((33000, 10000, 16667, 16666, 0, 4294967295)):
        paced += ["P %d" % us, F(10 * k), F(10 * k + 33)]
    paced += ["P 33000", T(1000, TITRATION_PIC % ("52616b", 1, 0.5, "6", 0, 0)), F(1000), F(1033)]
    paced += [T(2000, "edrop,n=20,r=32.759")] + [F(2000 + ms) for ms in (0, 31, 99, 200, 400, 600, 760, 1000)]
    paced += ["P 10000", T(3000, "edrop,n=3,r=32.759")] + [F(3000 + ms) for ms in (0, 31, 99, 200)]
    fx["titration: drops or a stream by the frame rate"] = paced
    # A second burst while the first still runs: the drops still to come are kept (merged, later start),
    # also across the clock's wrap and once the first has finished.
    w = WRAP - 120
    twice = [*_at_rest(20, 30), T(0, TITRATION_PIC % ("52616b", 1, 0.5, "0", 0, 0)),
             T(100, "edrop,n=5,r=10"), F(100), F(160), T(250, "edrop,n=4,r=20")]
    twice += [F(250 + ms) for ms in (0, 50, 100, 149, 150, 301, 310, 500, 800)]
    twice += [T(w, "edrop,n=6,r=25"), F(w), T(w + 70, "edrop,n=2,r=25"), *[F((w + ms) % WRAP) for ms in (70, 150, 230, 400)],
              T(5000, "edrop,n=2,r=40"), F(5000), F(5300), T(5400, "edrop,n=1,r=40"), F(5400), F(5410),
              T(5500, "edrop,n=3,r=0"), T(5501, "edrop,n=0,r=9"), F(5502)]
    fx["two drop bursts close together"] = twice
    # F pair: the gap from the board's own distance (none, covered, near, far, beyond the screen), like and
    # unlike poles, a force over its scale, and the numbers that make no picture.
    pair = [*_at_rest(5)]
    for k, (lk, f) in enumerate(((1, "0.25"), (0, "0.6"), (1, "1"), (0, "2"), (1, "0"))):
        pair.append(T(k * 1000, PAIR_PIC % (lk, 75, 600, f)))
        for mm in (32767, 10, 20, 100, 137, 250, 600, 1000, 3999, 4000):
            pair += ["D %d" % mm, F(k * 1000 + mm % 997)]
    pair += [T(9000, PAIR_PIC % (1, 10, 50, "0.5")), "D 3999", F(9001), "D 21", F(9002),
             T(9100, PAIR_PIC % (1, 300, 4000, "0.5")), "D 300", F(9101),
             T(9200, "gF,m=pair,lk=1,f=0.5|uno lengths"), F(9201), T(9300, "gF,m=pair,lk=1,ml=75,fr=0,f=0.5"), F(9301)]
    fx["field: two magnets"] = pair
    # F coil: the magnet turned through its angles, the coil from touching to off the screen, the needle
    # past its ends, the near face both ways and none.
    coil = [*_at_rest(5)]
    for k, (an, nd, fc) in enumerate(((0, "0.4", 1), (180, "-0.9", -1), (60, "-1", -1), (90, "0", 0), (135, "1.5", 1),
                                      (3, "-2", 0))):
        coil.append(T(k * 1000, COIL_PIC % (an, nd, fc)))
        for mm in (32767, 20, 23, 30, 47, 50, 100, 250, 520, 700, 3999):
            coil += ["D %d" % mm, F(k * 1000 + mm % 991)]
    coil += [T(7000, "gF,m=coil,an=0,nd=0.5,fc=1|uno coil radius"), "D 50", F(7001),
             T(7100, "gF,m=coil,an=0,ca=0.5,nd=0.5|ua tiny coil"), F(7101), T(7200, "gF,m=other|uno such field"), F(7201)]
    fx["field: magnet and coil"] = coil
    # P gas: fixed-dt steps on the board's clock, the piston moved by the board's distance (in, out, slammed
    # in, no reading), frames late and early, across the clock's wrap, a long pause, the knob as the piston,
    # the dot count changed and over its limit, and the gas started afresh only by a new kind of picture.
    t0 = WRAP - 1500
    gas = [*_at_rest(5), "D 400", T(t0, GAS_PIC % (12, 1, "")), F(t0)]
    for i in range(1, 60):
        gas.append(F(t0 + 33 * i + (7 if i % 5 == 0 else 0)))
        if i == 20: gas.append("D 200")
        if i == 30: gas.append("D 50")
        if i == 35: gas.append("D 10")
        if i == 40: gas.append("D 49")
        if i == 45: gas.append("D 32767")
        if i == 50: gas.append(T(t0 + 33 * i, (GAS_PIC % (12, 1, "")).replace("V 50%", "V 51%")))
    gas += [F(t0 + 2000), F(t0 + 1990), F(t0 + 9000), F(t0 + 9033),
            T(t0 + 9100, GAS_PIC % (12, 1, ",v=0.3")), *[F(t0 + 9100 + 33 * i) for i in range(6)],
            T(t0 + 9400, GAS_PIC % (5, 2, "")), *[F(t0 + 9400 + 33 * i) for i in range(6)],
            T(t0 + 9700, GAS_PIC % (40, 1, "")), F(t0 + 9700), F(t0 + 9733),
            T(t0 + 9800, GAS_PIC % (0, 1, "")), F(t0 + 9800),
            T(t0 + 9900, "gP,m=gas,n=6,c=zz|uno speed, no near or far"), F(t0 + 9900), F(t0 + 9933),
            T(t0 + 10000, REAGENT_PIC % (0.5, "ff2d95", "liquid", 0, 0.3, "none", "A")), F(t0 + 10000),
            T(t0 + 10100, GAS_PIC % (12, 1, "")), F(t0 + 10100), F(t0 + 10133)]
    fx["gas: fixed steps, the piston moving"] = gas
    many = ",".join("k%s=%d" % (chr(97 + i), i) for i in range(30))
    fx["picture off, malformed tokens"] = [
        T(0, "dff2d9540|Title|Big|Note"), *_at_rest(5, 40),
        T(10, REAGENT_PIC % (0.6, "ff2d95", "liquid", 1, 0.3, "none", "A")), F(20),
        T(30, "g0"), F(40),
        T(50, "gV,ha,=3,abc=1234567890123456,hl=abc,bl=-5,bc=zzzzzz,sg=1.5.5|uToo long a line of text for the screen|s2nd|3rd"),
        F(60), T(70, "gV," + many + ",hl=0.5|uthirty keys"), F(80),
        T(90, "gV,ha=0.714,hl=0.5555555555555,hc=12345,sg=-1,bl=0.9999|"), F(100),
        T(110, "gF,m=pair|cnot drawn yet"), F(120), T(130, "g"), F(140), T(150, "gV"), F(160),
        T(170, "xV,hl=1"), F(180)]
    return fx


def _parity_lists(drawer: str) -> tuple:
    """Every fixture's display lists from the C drawer and from the JS drawer."""
    prog = _c_parity_runner(drawer)
    js = quickjs.Context()
    js.eval((LAB / "web" / "boardscreen.js").read_text())
    js.eval(PARITY_JS)
    c_out, js_out = {}, {}
    for name, lines in _parity_fixtures().items():
        script = "\n".join(lines)
        c_out[name] = subprocess.run([str(prog)], input=script + "\n", capture_output=True, text=True, check=True).stdout
        js_out[name] = js.eval("parityRun")(script)
    return c_out, js_out


def _first_difference(a: str, b: str) -> str:
    la, lb = a.split("\n"), b.split("\n")
    for i in range(max(len(la), len(lb))):
        x, y = (la[i] if i < len(la) else "<none>"), (lb[i] if i < len(lb) else "<none>")
        if x != y:
            return "line %d: C %r, JS %r" % (i + 1, x, y)
    return ""


def test_board_and_page_draw_the_same_screen_operation_for_operation():
    c_out, js_out = _parity_lists(_c_drawer())
    for name in c_out:
        assert c_out[name] == js_out[name], "%s: %s" % (name, _first_difference(c_out[name], js_out[name]))
    # The fixtures do reach what they are named for: a stream (its first segment leaves the lip, in the
    # highlight colour) on the tipped board only, and drops on the titration's clock.
    shine, lip = 0xE75E, ("96 34", "63 34")

    def streams(out):
        return any(ln.startswith("line " + p + " ") and ln.endswith(" %d" % shine) for ln in out.split("\n") for p in lip)
    assert not streams(c_out["flat board: no stream"]) and streams(c_out["tilted: pouring"])
    assert "side=-1" in c_out["tilted: pouring"] and "side=1" in c_out["tilted: pouring"]
    assert c_out["titration"].count("fill 77 ") > 20 and "anim=1" in c_out["drop events across the clock's wrap"]
    paced = c_out["titration: drops or a stream by the frame rate"]
    assert "line 77 47 77 64 %d" % shine in paced and "fill 77 47 1 2 %d" % shine in paced     # a stream and drops
    assert "frame" in c_out["two drop bursts close together"]


DRAW_PACED = """
function drawPaced(us, scriptJson) {
  var B = LabBoardScreen, st = B.newState(), out = [];
  B.sense(st, 0, 0, 1000); B.pace(st, us);
  JSON.parse(scriptJson).forEach(function (s) {
    if (s[0] === 'F') { var rec = new B.Recorder(); B.frame(st, s[1], rec); out.push({ops: rec.ops, burst: st.burst, anim: st.anim}); }
    else B.take(st, s[0], s[2].slice(1), s[1]);
  });
  return JSON.stringify({frames: out, geo: B.geometry});
}
"""


def _paced(script: list, us: int) -> dict:
    """The page's copy of the board drawing a script of ['g' | 'e', now, token] and ['F', now], told it draws every us."""
    c = _screen_ctx()
    c.eval(DRAW_PACED)
    return json.loads(c.eval("drawPaced")(us, json.dumps(script)))


def _drop_ops(ops, geo):
    """The falling titrant on the titration picture: drops (1 x 2 fills) and stream segments, under the tap."""
    drops = [o for o in ops if o[0] == "fill" and o[1] == geo["tx"] and o[3:5] == [1, 2] and o[2] >= geo["tip"]]
    streams = [o for o in ops if o[0] == "line" and o[1] == o[3] == geo["tx"] and o[2] >= geo["tip"] and o[5] == geo["shine"]]
    return drops, streams


def test_titration_board_screen_draws_a_stream_once_drops_come_less_than_two_frames_apart():
    # Fewer than two frames between drops and they cannot be seen apart (sampling): the board draws a
    # stream even while the tap still drips. With the catalogue's tip the fastest dripping is 10 drops a
    # second, 100 ms apart, three frames of the board's tick (project.yaml lab_tick_ms): drops. A wider tip
    # drips faster: just below its jet onset, under two frames a drop, the board draws a stream while the
    # Tap readout still says "drop by drop".
    fw = (LAB / "firmware" / "project.yaml").read_text()
    tick_us = int(re.search(r"lab_tick_ms = (\d+);", fw).group(1)) * 1000
    c = _screen_ctx()
    e = ctx()
    for tip, drawn in (({}, "drops"), ({"tip_inner_mm": 2, "tip_outer_mm": 4}, "stream")):
        p = {"tip_inner_mm": 1, "tip_outer_mm": 3, **tip}
        jet = e.eval("LabEngine.jetFlow(%s)" % json.dumps(p))
        tilt = 20 + 60 * math.sqrt(0.97 * jet / 1.5)              # 97 % of the onset: still dripping
        f = run(one("titration", **tip), 1, TI_SCRIPT % (tilt, 0))["frames"][-1]
        assert val(f, "Tap") == "drop by drop" and f["pic"]["fields"]["sw"] is False
        period_us = 1e6 / f["pic"]["fields"]["dr"]
        assert (period_us < 2 * tick_us) == (drawn == "stream"), (tip, period_us)
        token = c.eval("LabBoardScreen.encode(%s)" % json.dumps(f["pic"]))
        script = [["g", 1000, token]] + [["F", 1000 + i * tick_us // 1000] for i in range(4)]
        board = _paced(script, tick_us)
        for fr in board["frames"][1:]:
            drops, streams = _drop_ops(fr["ops"], board["geo"])
            assert (bool(streams) and not drops) if drawn == "stream" else (bool(drops) and not streams), (tip, fr["ops"])
    # A burst of drops a tick apart, on the board's tick: one stream segment where they are.
    shut = TITRATION_PIC % ("52616b", 1, 0.5, "0", 0, 0)
    burst = _paced([["g", 0, shut], ["e", 0, "edrop,n=20,r=%.3f" % (1e6 / tick_us)], ["F", 100]], tick_us)
    drops, streams = _drop_ops(burst["frames"][0]["ops"], burst["geo"])
    assert len(streams) == 1 and not drops and streams[0][4] > streams[0][2], burst["frames"][0]["ops"]

def test_page_copy_of_the_screen_tells_its_drawer_how_often_it_draws_a_new_moment():
    c = _screen_ctx()
    c.eval("""function mockPace(nowsJson) {
      var m = new LabBoardScreen.Mock(), input = {ax: 0, ay: 0, az: 1, dist: null};
      JSON.parse(nowsJson).forEach(function (t) { m.update('gV,m=t,dr=30', '', [], input, t); });
      return m.st.frameUs;
    }""")
    pace = lambda nows: c.eval("mockPace")(json.dumps(nows))
    assert pace([1000 + 33 * i for i in range(20)]) == 33000                 # the board's clock, a line a tick
    # Page frames twice per clock reading draw the same moment; a hidden tab's pause is one gap of many.
    assert pace([1000 + 33 * (i // 2) for i in range(40)]) == 33000
    assert pace([1000 + 17 * i + (5000 if i > 10 else 0) for i in range(20)]) == 17000


def test_board_tells_its_drawer_how_often_it_draws_from_its_tick_and_its_drawing_time():
    fizz = REAGENT_PIC % (0.5, "ff2d95", "liquid", 0, 0.3, "fizz", "Fizz")
    got = _board_run(["T g 0 " + fizz[1:], "R", "K 33 1000", "R", "K 66 80000", "R", "K 99 1000", "K 132 1000", "K 165 1000", "R"])
    # Before any drawing: not known. A quick drawing: once a tick. An 80 ms one: its own 80 ms (the ticks it
    # held up come straight after it) and the 2 ticks it then waits.
    assert got == ["pace 0", "draw picture", "pace 33000", "draw picture", "pace %d" % (80000 + 2 * 33000),
                   "skip", "skip", "draw picture", "pace 33000"], got


def test_drop_rate_is_sent_only_when_a_drop_would_move_a_pixel():
    c = _screen_ctx()
    geo = json.loads(c.eval("JSON.stringify(LabBoardScreen.geometry)"))
    step = 1 / (2 * geo["fallPx"])                               # relative: under 1 px over the longest fall
    enc = lambda dr: c.eval("LabBoardScreen.encode({kind: 'V', fields: {m: 't', dr: %r}})" % dr)
    for k in (-60, 0, 75, 160):
        v = (1 + step) ** k
        same = {enc(v * (1 + j * step / 5)) for j in (-1, 0, 1)}
        assert len(same) == 1, (v, same)                         # a jittering tilt sends nothing new
        assert enc(v) != enc(v * (1 + 2 * step))                 # a real change does
    for v in (0.1234, 1, 6.02, 29.9, 30.1, 32.76):
        sent = float(enc(v).split("dr=")[1])
        assert abs(sent / v - 1) <= step / 2 + 1e-3 / v, (v, sent)   # within half a step (and the 3 decimals)
    assert enc(0).endswith("dr=0")


def test_board_screen_encoder_refuses_what_the_board_cannot_hold():
    c = _screen_ctx()
    src = (LAB / "web" / "boardscreen.js").read_text()
    vlen = int(re.search(r"LAB_VLEN = (\d+)", src).group(1))
    most = int(re.search(r"var LAB_NUM_MAX = (\d+)", src).group(1)) / 1000

    def enc(fields):
        try:
            return c.eval("LabBoardScreen.encode({kind: 'F', fields: %s})" % json.dumps(fields))
        except Exception as e:                                   # quickjs raises the page's Error
            return "refused: %s" % e
    assert enc({"x": most}) == "gF,x=%s" % ("%.3f" % most) and enc({"x": -most}).startswith("gF,x=-")
    for bad in ({"x": most + 0.001}, {"x": -most - 0.001}, {"x": 3e6}, {"x": 1e8}, {"m": "a" * (vlen + 1)}):
        assert enc(bad).startswith("refused"), bad
    assert not enc({"m": "a" * vlen}).startswith("refused")
    ev = lambda f: c.eval("try { LabBoardScreen.encodeEvent({name: 'drop', fields: %s}) } catch (e) { 'refused' }" % json.dumps(f))
    assert ev({"n": 3e6}) == "refused" and ev({"n": 20}) == "edrop,n=20"


def test_board_keeps_the_drops_still_to_come_when_a_second_burst_follows():
    # 5 drops at 10 a second from 100 ms; at 250 ms two have left the tap; 4 more at 20 a second: the 3 left
    # and the 4 new leave from 250 ms at the new rate, the last at 250 + 6 x 50 = 550 ms.
    pic = TITRATION_PIC % ("52616b", 1, 0.5, "0", 0, 0)
    r = _paced([["g", 0, pic], ["e", 100, "edrop,n=5,r=10"], ["F", 249], ["e", 250, "edrop,n=4,r=20"], ["F", 250],
                ["F", 552], ["F", 549]], 0)
    assert [fr["burst"] for fr in r["frames"]] == [5, 7, 7, 7]
    near_tap = [d for d in _drop_ops(r["frames"][2]["ops"], r["geo"])[0] if d[2] <= r["geo"]["tip"] + 1]
    assert near_tap and r["frames"][2]["anim"] == 1, r["frames"][2]["ops"]     # the 7th drop has just left
    # A malformed event (no rate, no drops) neither starts a burst nor stops the one running.
    r = _paced([["g", 0, pic], ["e", 0, "edrop,n=3,r=5"], ["e", 10, "edrop,n=3"], ["e", 11, "edrop,n=0,r=5"], ["F", 12]], 0)
    assert r["frames"][0]["burst"] == 3


def test_page_shows_the_text_when_the_board_screen_s_picture_cannot_be_written():
    c, pump, load = _page()
    c.eval("""PORT.writable.getWriter = function () { return {releaseLock: function () {},
        write: function (s) { SENT.push([T, s]); feed('{"type":"ack","payload":{"action":"fx","ok":true}}\\n'); return Promise.resolve(); }}; };""")
    load("titration")
    c.eval("fire('connect', 'click')")
    pump()
    c.eval("var REAL_ENCODE = LabBoardScreen.encode; LabBoardScreen.encode = function () { throw new Error('not a finite number: NaN'); }")
    c.eval("SENT.length = 0")
    for _ in range(30):                                  # a second: the text goes out within its 0.25 s
        c.eval("frames(1)")                                  # the frame goes on: no throw
        pump()
    sent = [json.loads(s)["value"] for _, s in json.loads(c.eval("JSON.stringify(SENT)"))]
    toks = ";".join(sent).split(";")
    assert "g0" in toks and any(t.startswith("d") for t in toks), sent
    assert c.eval("els.notice.textContent").startswith("The board screen shows text") and "NaN" in c.eval("els.notice.textContent")
    assert any(t.startswith("p") for t in toks)              # the lights still go out
    c.eval("LabBoardScreen.encode = REAL_ENCODE")
    c.eval("frames(2)")
    pump()
    assert c.eval("els.notice.textContent") == ""


# ---- the board's side of the screen, around the drawer ----
BOARD_C = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
%s
%s
static int ops, text_screen;
static void rec_fill(LabGfx *g, int x, int y, int w, int h, uint16_t c) { (void)g; (void)x; (void)y; (void)w; (void)h; (void)c; ops++; }
static void rec_line(LabGfx *g, int x0, int y0, int x1, int y1, uint16_t c) { (void)g; (void)x0; (void)y0; (void)x1; (void)y1; (void)c; ops++; }
static void rec_tri(LabGfx *g, int x0, int y0, int x1, int y1, int x2, int y2, uint16_t c) {
  (void)g; (void)x0; (void)y0; (void)x1; (void)y1; (void)x2; (void)y2; (void)c; ops++;
}
static void rec_disc(LabGfx *g, int x, int y, int r, uint16_t c) { (void)g; (void)x; (void)y; (void)r; (void)c; ops++; }
static void rec_ring(LabGfx *g, int x, int y, int r, uint16_t c) { (void)g; (void)x; (void)y; (void)r; (void)c; ops++; }
static void rec_rrect(LabGfx *g, int x, int y, int w, int h, int r, uint16_t c) { (void)g; (void)x; (void)y; (void)w; (void)h; (void)r; (void)c; ops++; text_screen = 1; }
static void rec_text(LabGfx *g, int x, int y, int size, uint16_t c, const char *s) { (void)g; (void)x; (void)y; (void)size; (void)c; (void)s; ops++; }
static char line[8192];
int main(void) {
  LabGfx g = {rec_fill, rec_line, rec_tri, rec_disc, rec_ring, rec_rrect, rec_text};
  LabState st;
  LabSched s = {0, 0};
  lab_new(&st);
  while (fgets(line, sizeof line, stdin)) {
    size_t n = strlen(line);
    if (n && line[n - 1] == '\n') line[--n] = 0;
    if (line[0] == 'T') {
      char *end;
      uint32_t now = (uint32_t)strtoul(line + 4, &end, 10);
      const char *p = *end == ' ' ? end + 1 : end;
      lab_take(&st, line[2], p, (int)strlen(p), now);
    } else if (line[0] == 'S') {
      int ax, ay, az;
      if (sscanf(line + 1, "%%d %%d %%d", &ax, &ay, &az) == 3) lab_sense(&st, ax, ay, az);
    } else if (line[0] == 'D') {
      lab_range(&st, atoi(line + 2));
    } else if (line[0] == 'H') {
      unsigned long now;
      int hosted;
      if (sscanf(line + 1, "%%d %%lu", &hosted, &now) == 2) lab_silence(&st, hosted, (uint32_t)now);
    } else if (line[0] == 'R') {                      /* R: how often the drawer was told it draws */
      printf("pace %%lu\n", (unsigned long)st.frameUs);
    } else if (line[0] == 'K') {                      /* K <now> <us>: one telemetry tick; a drawing takes us */
      unsigned long now, us;
      if (sscanf(line + 1, "%%lu %%lu", &now, &us) != 2) continue;
      if (lab_due(&s, &st)) {
        ops = 0; text_screen = 0;
        lab_frame(&st, (uint32_t)now, &g);
        lab_drawn(&s, &st, (uint32_t)us, 33000);
        printf("draw %%s\n", text_screen ? "text" : "picture");
      } else {
        printf("skip\n");
      }
    }
  }
  return 0;
}
"""


def _c_board_block() -> str:
    text = (LAB / "firmware" / "project.yaml").read_text()
    m = re.search(r"^[ \t]*// lab_board begin\n(.*?)^[ \t]*// lab_board end", text, re.S | re.M)
    assert m, "firmware/project.yaml has no // lab_board begin ... // lab_board end block"
    return m.group(1)


def _board_run(script: list) -> list:
    """The board's screen loop (drawer + scheduler + silence rule), compiled with g++, on a script."""
    gpp = shutil.which("g++")
    if not gpp:
        _skip("g++ not found")
    out = Path(tempfile.mkdtemp(prefix="lab_board_"))
    (out / "board.cpp").write_text(BOARD_C % (_c_drawer(), _c_board_block()))
    r = subprocess.run([gpp, "-std=c++11", "-O1", "-Wall", "-Wextra", "-Werror", "-o", str(out / "board"), str(out / "board.cpp")],
                       capture_output=True, text=True)
    assert r.returncode == 0, "the lab_board block does not compile:\n" + r.stderr[-3000:]
    res = subprocess.run([str(out / "board")], input="\n".join(script) + "\n", capture_output=True, text=True, check=True)
    return res.stdout.strip().split("\n")


def test_board_draws_its_screen_only_on_a_change_or_an_animation_and_slower_when_drawing_is_slow():
    tick = 33
    still = REAGENT_PIC % (0.5, "ff2d95", "liquid", 0, 0.3, "none", "Still")
    fizz = REAGENT_PIC % (0.5, "ff2d95", "liquid", 0, 0.3, "fizz", "Fizz")
    k = lambda i, us=1000: "K %d %d" % (i * tick, us)
    got = _board_run([k(1), k(2),                                      # the first text screen, then nothing new
                      "T g 100 " + still[1:], k(3), k(4),              # a still picture: drawn once
                      _tilted(30), k(5), _tilted(30), k(6),           # the board tipped: once more; held: no more
                      "T g 200 " + fizz[1:], k(7, 80000),              # fizz animates; this drawing took 80 ms
                      k(8), k(9), k(10), k(11), k(12)])
    assert got == ["draw text", "skip", "draw picture", "skip", "draw picture", "skip",
                   "draw picture", "skip", "skip", "draw picture", "draw picture", "draw picture"], got
    # 80 ms is ceil(80 / 33) = 3 ticks: drawn on the 7th, then not before the 10th.


def test_board_redraws_a_field_picture_when_its_own_distance_changes_and_only_then():
    pair = PAIR_PIC % (1, 75, 600, "0.25")
    still = REAGENT_PIC % (0.5, "ff2d95", "liquid", 0, 0.3, "none", "Still")
    k = lambda i: "K %d 1000" % (i * 33)
    got = _board_run(["T g 0 " + pair[1:], "D 300", k(1), "D 300", k(2),          # drawn once; the same reading: no more
                      "D 301", k(3), "D 32767", k(4), "D 5000", k(5),            # a new reading, then none (and none again)
                      "T g 200 " + still[1:], k(6), "D 250", k(7)])               # a vessel does not use the distance
    assert got == ["draw picture", "skip", "draw picture", "draw picture", "skip", "draw picture", "skip"], got
    fw = (LAB / "firmware" / "project.yaml").read_text()
    loop = fw[fw.index("  loop: |"):]
    assert loop.index("lab_range(&lab_st, mm)") < loop.index("lab_due(&lab_sched")   # the same tick's reading


def test_board_drops_the_page_s_picture_when_the_page_goes_quiet():
    pic = REAGENT_PIC % (0.5, "ff2d95", "liquid", 0, 0.3, "none", "Held")
    got = _board_run(["T d 0 dff2d9540|Hands-on Lab|Ready|Pick an experiment", "T g 0 " + pic[1:], "K 33 1000",
                      "H 1 40", "K 66 1000",                           # the page is there: the picture stays, unchanged
                      "H 0 1600", "K 1633 1000",                       # quiet: the text screen again
                      "H 0 1700", "K 1733 1000"])                      # and it is not drawn again and again
    assert got == ["draw picture", "skip", "draw text", "skip"], got
    fw = (LAB / "firmware" / "project.yaml").read_text()
    loop = fw[fw.index("  loop: |"):]
    handler = loop[loop.index('if (atech_action == "fx")'):]
    # d, g and e are read in place by the drawer's own parser; the fx handler never draws (that would
    # delay its acknowledgement); the drawing comes after the telemetry line, in the same tick.
    assert "lab_take(&lab_st, c, v.c_str() + i, j - i" in handler and "c == 'g' || c == 'e'" in handler
    assert "lab_frame(" not in handler and "display()" not in handler
    assert loop.index("Serial.printf(") < loop.index("lab_frame(&lab_st") < loop.index('if (atech_action == "fx")')
    assert "lab_silence(&lab_st, hosted" in loop


def test_board_reports_its_drawing_time_as_a_15th_telemetry_field_the_page_accepts():
    fw = (LAB / "firmware" / "project.yaml").read_text()
    fmt = re.search(r'"\[(%[^\]]*)\]\}\}\\n"', fw)
    assert fmt, "no telemetry format in firmware/project.yaml"
    fields = fmt.group(1).split(",")
    assert len(fields) == 15 and "lab_sched.drawUs" in fw[fmt.end():fmt.end() + 600], fields
    c, pump, line, send, live, clock = _board_page()
    for dist in (222, 222, 333, 333):
        clock["ms"] += 33
        send(json.dumps({"type": "event", "payload": {"event_type": "sensor", "key": "s",
                                                       "value": [dist, 0, 0, 1, 0, 0, 0, 7, 0, 0, 0, 0, 0, clock["ms"], 5120]}}) + "\n", 33)
        c.eval("frames(1)")
        pump()
    assert c.eval("els.oDist.textContent") == "333 mm" and c.eval("els.notice.textContent") == ""


def test_lens_with_a_screen_is_sharp_in_exactly_two_places():
    # Screen 45 cm from the candle, f = 10 cm: sharp at u = 15 (x2) and u = 30 (x0.5).
    sweep = "function (t) { return {az: 1, dist: 100 + 25 * t, presses: [0, 0, 0]}; }"        # 10 cm out to 42.5 cm
    r = run(one("lens", screen_cm=45), 13, sweep)
    f = r["frames"]
    sharp = [x["t"] for x in f if val(x, "Image on the screen") == "sharp"]
    us = sorted({round(10 + 2.5 * t) for t in sharp})
    assert us and min(us) in (14, 15, 16) and max(us) in (29, 30, 31)
    assert not [u for u in us if 17 < u < 28]                          # blurred in between
    assert r["beeps"] == 2                                              # one beep for each sharp place
    near, far = at(f, 2), at(f, 8)                                      # u = 15 and 30
    assert abs(val(near, "Magnification") - 2) < 0.05 and abs(val(far, "Magnification") - 0.5) < 0.02
    assert at(f, 2)["lcd"]["title"] == "SHARP" and at(f, 5)["lcd"]["title"] == "Blurred"
    # Sharp: a bright flame pixel (bottom middle, inverted); blurred: only a dim smear.
    assert max(near["grid"][7]) > 200 and max(max(px) for px in at(f, 5)["grid"]) < 120
    # A screen nearer than 4f: nowhere is sharp, and the page says why.
    close = run(one("lens", screen_cm=35), 13, sweep)
    assert not [x for x in close["frames"] if val(x, "Image on the screen") == "sharp"]
    assert any("4f" in m for m in close["msgs"])
    # Inside f the image is virtual: it cannot be caught on a screen.
    inside = run(one("lens", screen_cm=45), 1, STILL % (60, 0, 0))["frames"][-1]
    assert "virtual" in val(inside, "Image on the screen")

# ---- the ten physics simulations. Tilting the board by a degrees: ax = sin a, az = cos a.
TILTED = "function (t) { return {ax: %s, az: %s, knob: 0, presses: [0, 0, 0]}; }"


def test_lever_balances_when_the_moments_are_equal():
    # 0.5 N weights. Left: 2 at 20 cm (t = 1, 2). Right: 4 at 10 cm (t = 3..6). Then the right
    # weights slide out one click (t = 9), and the knob press clears the beam (t = 11).
    script = """function (t) {
      var s = Math.floor(t);
      return {az: 1, knob: t > 9 ? 1 : 0, presses: [Math.min(s, 2), Math.min(Math.max(s - 2, 0), 4), t > 11 ? 1 : 0]};
    }"""
    r = run(one("lever"), 12.5, script)
    f = r["frames"]
    assert val(at(f, 0.5), "Beam") == "empty"
    two = at(f, 2.5)                                    # only the left side loaded
    assert val(two, "Left moment F₁L₁") == 20 and val(two, "Right moment F₂L₂") == 0 and val(two, "Beam") == "tips left"
    assert sum(two["grid"][6]) > 0 and sum(two["grid"][2]) > 0 and sum(two["grid"][3]) == 0    # left end down, right end up
    three = at(f, 5.5)                                  # 3 weights at 10 cm: 15 N·cm against 20
    assert val(three, "Right moment F₂L₂") == 15 and val(three, "Beam") == "tips left"
    four = at(f, 6.5)                                   # 4 × 0.5 N × 10 cm = 2 × 0.5 N × 20 cm
    assert val(four, "Left force F₁") == 1 and val(four, "Right force F₂") == 2
    assert val(four, "Left moment F₁L₁") == val(four, "Right moment F₂L₂") == 20 and val(four, "Beam") == "balanced"
    assert four["grid"][3] == four["grid"][4] == four["grid"][5] == [0, 255, 60]               # level and green
    slid = at(f, 9.5)                                   # same weights, longer arm
    assert val(slid, "Right arm L₂") == 15 and val(slid, "Right moment F₂L₂") == 30 and val(slid, "Beam") == "tips right"
    assert sum(slid["grid"][8]) > 0 and sum(slid["grid"][0]) > 0
    assert val(at(f, 12), "Beam") == "empty"
    assert r["beeps"] == 1 and any("Balanced" in m for m in r["msgs"])                         # one beep, on reaching balance
    # The arm stays on the beam however far the knob is turned.
    far = run(one("lever"), 1, "function (t) { return {az: 1, knob: 99, presses: [0, 0, 0]}; }")["frames"][-1]
    assert val(far, "Right arm L₂") == 50


def test_buoyancy_reading_falls_with_depth_then_stays():
    # The sensor reading falls 20 mm a second; the 10 cm block touches the surface at 300 mm (t = 2.5)
    # and is fully under at 200 mm (t = 7.5).
    lower = "function (t) { return {az: 1, dist: 350 - 20 * t, presses: [0, 0, 0]}; }"
    f = run(one("buoyancy"), 10, lower)["frames"]
    reading = lambda t: val(at(f, t), "Balance reading")
    full = 1000 * 9.81 * 200e-6                         # ρ g V for 200 cm³ of water: 1.96 N
    assert reading(1) == 5 and val(at(f, 1), "Block") == "in air"
    assert reading(3.5) > reading(4.5) > reading(5.5) > reading(6.5) > reading(8)
    assert abs(reading(5) - (5 - full / 2)) < 0.03      # half under
    assert abs(reading(8) - (5 - full)) < 1e-6 and reading(8) == reading(9) == reading(9.9)
    under = at(f, 9)
    assert val(under, "Immersed volume V") == 200 and abs(val(under, "Buoyant force F = ρgV") - full) < 1e-6
    assert val(under, "Block") == "fully under" and "Balance reading N" in under["plots"]
    assert sum(at(f, 1)["grid"][7][:2]) > 0 and at(f, 1)["grid"][7][2] < 50                    # in air: no blue yet
    assert all(px[2] == 255 for px in under["grid"])                                            # all of it under: all blue
    # Denser liquid, larger force.
    force = lambda liquid: val(run(one("buoyancy", liquid=liquid), 1, STILL % (100, 0, 0))["frames"][-1], "Buoyant force F = ρgV")
    assert force("salt_water") > force("water") > force("oil") > force("alcohol") > 0
    assert abs(force("alcohol") / force("water") - 0.79) < 1e-6
    # The knob lowers the block 1 cm a click.
    f = run(one("buoyancy", depth_source="knob"), 1, STILL % (500, 4, 0))["frames"]
    assert val(f[-1], "Immersed volume V") == 80


def test_buoyancy_a_light_block_floats():
    lower = "function (t) { return {az: 1, dist: 350 - 20 * t, presses: [0, 0, 0]}; }"
    r = run(one("buoyancy", block_weight_n=1), 10, lower)       # 1 N, but water can push with 1.96 N
    f = r["frames"]
    assert val(at(f, 3), "Block") == "partly under" and val(at(f, 3), "Balance reading") > 0
    for t in (6, 8, 9.9):                               # it floats, and pushing the board lower changes nothing
        x = at(f, t)
        assert val(x, "Block") == "floating" and val(x, "Balance reading") == 0
        assert abs(val(x, "Buoyant force F = ρgV") - 1) < 1e-9
        assert abs(val(x, "Immersed volume V") - 1 / (1000 * 9.81) * 1e6) < 0.01     # V = W / ρg: 102 cm³
    assert any("floats" in m for m in r["msgs"]) and r["beeps"] == 1
    # A 5 N block of the same size sinks in every liquid.
    assert not any("floats" in m for m in run(one("buoyancy"), 10, lower)["msgs"])


def _flux_rate(d_cm, speed_cm_s, a=4.0):
    """d/dt of the flux through one turn, a^3 / (d^2 + a^2)^(3/2), approaching at speed."""
    return 3 * d_cm * a ** 3 / (d_cm ** 2 + a ** 2) ** 2.5 * speed_cm_s


EDGE = [0, 1, 2, 3, 5, 6, 7, 8]


def test_induction_current_is_turns_times_the_change_of_flux():
    # Still at 40 cm, toward the coil at 10 cm/s to 20 cm, still, away at 10 cm/s, still.
    move = """function (t) {
      var d = t < 2 ? 400 : t < 4 ? 400 - 100 * (t - 2) : t < 6 ? 200 : t < 8 ? 200 + 100 * (t - 6) : 400;
      return {az: 1, dist: d, knob: %d, presses: [%s, 0, 0]};
    }"""
    cur = lambda f, t: val(at(f, t), "Induced current (simulated)")
    f = run(one("induction"), 10, move % (0, "0"))["frames"]
    assert cur(f, 1.5) == 0 and cur(f, 5.5) == 0 and cur(f, 9.5) == 0           # still: none, however near
    d = 40 - 10 * 1.5                                                             # at t = 3.5 the magnet is 25 cm away
    expect = 10 * 100 * _flux_rate(d, 10)                                         # 10 mA per (turn x flux/s)
    assert abs(cur(f, 3.5) - expect) / expect < 0.15                              # turns x d(flux)/dt (speed is smoothed)
    out = 10 * 100 * _flux_rate(35, 10)                                           # at 7.5 s it is 35 cm away, leaving
    assert cur(f, 7.5) < 0 and abs(cur(f, 7.5) + out) / out < 0.15                 # out: reversed
    # The same speed nearer the coil changes the flux faster: more current.
    assert cur(f, 3.9) > 1.5 * cur(f, 3.1)
    # Flux grows as it comes in and stays high while it is still: the current is its slope, not its size.
    assert val(at(f, 5.5), "Flux through the coil") > 3 * val(at(f, 1.5), "Flux through the coil")
    toward, away, still = at(f, 3.5), at(f, 7.5), at(f, 5.5)
    assert toward["plots"]["Induced current mA"] > 0 > away["plots"]["Induced current mA"]
    assert sum(sum(still["grid"][i]) for i in EDGE) == 0                          # no current: the ring is dark
    assert toward["grid"][0][0] >= toward["grid"][0][2] and away["grid"][0][2] >= away["grid"][0][0]
    assert toward["vib"] > 0 and away["vib"] > 0 and still["vib"] == 0            # Lenz: it pushes back both ways
    assert toward["tone"] and not still["tone"]
    assert val(toward, "Motion") == "approaching" and val(still, "Motion").startswith("still")
    assert val(toward, "Coil's near face").startswith("N: pushes") and val(away, "Coil's near face").startswith("S: pulls")
    # Turn the magnet round (button 1): the current reverses.
    flipped = run(one("induction"), 10, move % (0, "t > 1 ? 1 : 0"))["frames"]
    assert abs(cur(flipped, 3.5) + cur(f, 3.5)) < 1e-6 and val(at(flipped, 3.5), "Magnet pole toward the coil") == "S"
    # Lenz with S toward the coil: pushing in, the near face becomes S and repels; pulling out, N and attracts.
    assert val(at(flipped, 3.5), "Coil's near face").startswith("S: pushes") and val(at(flipped, 7.5), "Coil's near face").startswith("N: pulls")
    assert val(at(flipped, 5.5), "Flux through the coil") < 0                     # S flux counts negative
    # More turns, more current: as a parameter, and from the knob (50 turns a click).
    more = run(one("induction", turns=300), 10, move % (0, "0"))["frames"]
    assert abs(cur(more, 3.5) / cur(f, 3.5) - 3) < 0.01
    knob = run(one("induction"), 10, move % (4, "0"))["frames"]
    assert val(at(knob, 3.5), "Coil turns") == 300 and abs(cur(knob, 3.5) / cur(f, 3.5) - 3) < 0.01
    assert run(one("induction", sound=False), 10, move % (0, "0"))["tones"] == 0



def test_the_three_featured_experiments_keep_the_state_their_drawings_read():
    """web/scenes-*.js draw from the engine's state: every field they read must be there and finite."""
    c = _scenes()
    cases = {
        "induction": ("function (t) { var d = t < 2 ? 400 : 400 - 100 * (t - 2); return {az: 1, dist: d, presses: [t > 1 ? 1 : 0, 0, 0]}; }",
                      ["pole", "turns", "phi", "rate", "cur", "face", "speed", "hist", "d"]),
        "generator": ("function (t) { return {az: 1, gz: 360, presses: [0, 0, 0]}; }",
                      ["pole", "turns", "phi", "rate", "cur", "face", "speed", "hist", "ang"]),
        "lens": ("function (t) { return {az: 1, dist: 150 + 10 * t, presses: [0, 0, 0]}; }",
                 ["u", "v", "m", "sharp", "isSharp", "blur", "screenGap", "canFocus", "focusAt", "merged"]),
        "titration": ("function (t) { var a = 70 * Math.PI / 180; return {ay: Math.sin(a), az: Math.cos(a), presses: [0, 0, 0]}; }",
                      ["v", "ph", "phDrop", "veq", "tap", "local", "swirl", "flow", "drops", "ions", "done"]),
    }
    c.eval("""function stateOf(planJson, secs, scriptSrc) {
      var eng = LabEngine.create(CATALOG), script = eval('(' + scriptSrc + ')'), O;
      eng.load(JSON.parse(planJson));
      for (var t = 0; t < secs; t += 1 / 30) O = eng.tick(script(t), t);
      return JSON.stringify(O.scene.st, function (k, v) { return typeof v === 'number' && !isFinite(v) ? 'NOT FINITE' : v; });
    }""")
    for pid, (script, fields) in cases.items():
        st = json.loads(c.eval("stateOf")(json.dumps(server.normalize_plan(presets.BY_ID[pid])), 3.5, script))
        missing = [k for k in fields if k not in st or st[k] is None or st[k] == "NOT FINITE"]
        assert not missing, (pid, missing)
    st = json.loads(c.eval("stateOf")(json.dumps(server.normalize_plan(presets.BY_ID["induction"])), 3.5, cases["induction"][0]))
    assert st["pole"] == -1 and st["cur"] < 0 and st["face"] == -1 and st["phi"] < 0     # S pushed in: S face, repels

def test_induction_ignores_a_reading_that_appears_or_jumps():
    # Nothing in view, then a wall at 30 cm, gone, back, a jump to 2 m and back: nothing has moved.
    script = """function (t) {
      var d = t < 1 ? null : t < 2 ? 300 : t < 3 ? 4000 : t < 4 ? 300 : t < 5 ? 2000 : 300;
      return {az: 1, dist: d, presses: [0, 0, 0]};
    }"""
    f = run(one("induction", turns=1000, sensitivity=10), 7, script)["frames"]
    assert all(val(x, "Induced current (simulated)") == 0 for x in f)
    assert all(sum(sum(x["grid"][i]) for i in EDGE) == 0 and x["vib"] == 0 for x in f)


def test_induction_a_spinning_magnet_makes_alternating_current():
    import math
    spin = "function (t) { return {az: 1, gz: t < 1 ? 0 : 240, presses: [0, 0, 0]}; }"     # 2/3 of a turn a second
    f = run(one("induction", motion="spin"), 5, spin)["frames"]
    assert val(at(f, 0.5), "Induced current (simulated)") == 0
    currents = [val(x, "Induced current (simulated)") for x in f if x["t"] > 1.2]
    peak = 100 * math.radians(240) * 0.1                                             # turns x omega x 0.1
    assert abs(max(currents) - peak) / peak < 0.05 and abs(min(currents) + peak) / peak < 0.05
    flips = sum(1 for a, b in zip(currents, currents[1:]) if (a > 0) != (b > 0))
    # Lenz at every instant: the near face is N exactly while the N flux through the coil is growing.
    for x in f:
        if x["t"] > 1.2 and abs(val(x, "Induced current (simulated)")) > 5:
            assert (val(x, "Induced current (simulated)") > 0) == (x["plots"]["Flux"] - prev > 0)
        prev = x["plots"].get("Flux", 0)
    assert 4 <= flips <= 6                                                           # two reversals a turn, ~2.5 turns
    shake = "function (t) { return {az: t < 2 ? 1 : 1.5, presses: [0, 0, 0]}; }"
    f = run(one("induction", motion="shake"), 4, shake)["frames"]
    assert val(at(f, 1), "Induced current (simulated)") == 0 and val(at(f, 3.9), "Induced current (simulated)") > 40


def _induction_drawn(c, plan: dict, secs: float, script: str) -> dict:
    """Runs the engine for secs, then draws the last frame: its readouts, state, drawing ops and texts."""
    c.eval("""function drawLast(planJson, secs, scriptSrc) {
      var eng = LabEngine.create(CATALOG), script = eval('(' + scriptSrc + ')'), O, t, last;
      eng.load(JSON.parse(planJson));
      for (t = 0; t < secs; t += 1 / 30) { O = eng.tick(script(t), t); last = t; }
      var g = RecordingContext(720, 400);
      LabScenes.draw(g, 720, 400, O, last);
      return JSON.stringify({reads: O.reads, st: O.scene.st, ops: g.ops});
    }""")
    out = json.loads(c.eval("drawLast")(json.dumps(plan), secs, script))
    out["texts"] = [o["text"] for o in out["ops"] if o["op"] == "text"]
    return out


def _drawn_number(texts: list, prefix: str) -> float:
    return next(float(re.match(r"[-+]?[\d.]+", t[len(prefix):]).group()) for t in texts if t.startswith(prefix))


# Still at 40 cm, toward the coil at 10 cm/s to 20 cm, still, away at 10 cm/s, still; button 1 from t > 1 (S faces).
INDUCTION_S = """function (t) {
  var d = t < 2 ? 400 : t < 4 ? 400 - 100 * (t - 2) : t < 6 ? 200 : t < 8 ? 200 + 100 * (t - 6) : 400;
  return {az: 1, dist: d, presses: [t > 1 ? 1 : 0, 0, 0]};
}"""


def test_induction_motion_readout_follows_the_movement_whichever_pole_faces():
    f = run(one("induction"), 10, INDUCTION_S)["frames"]
    assert val(at(f, 3.5), "Magnet pole toward the coil") == "S"
    assert val(at(f, 3.5), "Motion") == "approaching" and val(at(f, 7.5), "Motion").startswith("moving away")
    gone = run(one("induction"), 1, STILL % ("null", 0, 0))["frames"]
    assert val(gone[-1], "Motion") == "no reading"


def test_induction_hint_with_s_facing_asks_for_the_next_step():
    c = _scenes()
    pushing = _induction_drawn(c, one("induction"), 3.5, INDUCTION_S)
    assert pushing["st"]["pole"] == -1 and any("pull it out" in t for t in pushing["texts"])
    pulling = _induction_drawn(c, one("induction"), 7.5, INDUCTION_S)
    assert any(t.startswith("Press button 1 to turn the magnet round") for t in pulling["texts"])


def test_induction_turning_the_magnet_round_near_the_coil_makes_a_current_pulse():
    # Held still 3 cm from the coil; button 1 at t = 3 turns the magnet round.
    hold = "function (t) { return {az: 1, dist: 30, presses: [t > 3 ? 1 : 0, 0, 0]}; }"
    f = [x for x in run(one("induction"), 6, hold)["frames"] if x["t"] > 2]
    flux = [val(x, "Flux through the coil") for x in f]
    cur = [val(x, "Induced current (simulated)") for x in f]
    assert flux[0] > 0 > flux[-1] and abs(flux[0] + flux[-1]) < 1e-9 * abs(flux[0])
    # The flux turns over smoothly, not in one step, and the current is its rate of change (10 mA per unit/s):
    # the charge that flows is 10 x the change of flux (Faraday).
    assert max(abs(b - a) for a, b in zip(flux, flux[1:])) < abs(flux[-1] - flux[0]) / 2
    charge = sum(i * (b["t"] - a["t"]) for i, a, b in zip(cur[1:], f, f[1:]))
    assert abs(charge - 10 * (flux[-1] - flux[0])) < 0.05 * abs(10 * (flux[-1] - flux[0]))
    assert max(x["vib"] for x in f) > 0 and cur[-1] == 0 and cur[0] == 0


def test_induction_a_slow_push_makes_a_small_current_not_none():
    # 20 cm to 10 cm at 2.5 cm/s: the flux grows, so a current flows, however slowly.
    slow = "function (t) { var d = t < 2 ? 200 : t < 6 ? 200 - 25 * (t - 2) : 100; return {az: 1, dist: d, presses: [0, 0, 0]}; }"
    f = run(one("induction"), 7, slow)["frames"]
    expect = 10 * 100 * _flux_rate(15, 2.5)                                       # at t = 4 it is 15 cm away
    assert abs(val(at(f, 4), "Induced current (simulated)") - expect) / expect < 0.15
    assert val(at(f, 4), "Motion") == "approaching"
    # A sensor that jitters by a few mm while the board is held still is not motion; the same jitter on a
    # slow push still lets the push through.
    # Up to 3 mm either way, each frame on its own (a hash of the frame number, hashed again so that
    # neighbouring frames do not follow each other).
    noise = "Math.round(3 * ((Math.sin(((Math.sin(Math.round(t * 30) * 12.9898) * 43758.5453) % 1) * 78.233) * 43758.5453) % 1))"
    still = run(one("induction"), 8, "function (t) { return {az: 1, dist: 150 + %s, presses: [0, 0, 0]}; }" % noise)["frames"]
    moving = [val(x, "Induced current (simulated)") != 0 for x in still if x["t"] > 1]
    assert sum(moving) <= 0.01 * len(moving), sum(moving)
    f = run(one("induction"), 7, slow.replace("return {az: 1, dist: d", "return {az: 1, dist: d + " + noise))["frames"]
    pushed = [val(x, "Induced current (simulated)") > 0 for x in f if 3 < x["t"] < 6]
    assert sum(pushed) >= 0.9 * len(pushed), sum(pushed)


def test_induction_a_still_board_read_15_times_a_second_shows_no_current():
    """Gaussian sensor noise (2 mm), each reading seen on two frames as at 15 readings a second:
    the motion gate must not take the scatter for a slope (it did, in 5-8 % of frames, while a
    repeated reading counted twice and 3 standard errors stood in for few readings)."""
    gauss = ("(function (k) { function u(j) { var x = Math.sin(j * 12.9898 + 78.233) * 43758.5453; return x - Math.floor(x); }"
             " return Math.sqrt(-2 * Math.log(u(2 * k) + 1e-12)) * Math.cos(2 * Math.PI * u(2 * k + 1)); })")
    still = "function (t) { var k = Math.floor(t * 15); return {az: 1, dist: 200 + 2 * %s(k), presses: [0, 0, 0]}; }" % gauss
    f = run(one("induction"), 40, still)["frames"]
    moving = [val(x, "Induced current (simulated)") != 0 for x in f if x["t"] > 1]
    assert sum(moving) <= 0.01 * len(moving), (sum(moving), len(moving))


def test_induction_lines_through_the_coil_change_over_the_distances_taught():
    c = _scenes()
    held = lambda mm: _induction_drawn(c, one("induction"), 1, STILL % (mm, 0, 0))["texts"]
    counts = [_drawn_number(held(mm), "lines through the coil: ") for mm in (400, 300, 200, 100, 30)]
    assert counts[0] > 0 and all(a < b for a, b in zip(counts, counts[1:])), counts


def test_induction_spinning_line_count_follows_the_flux():
    c = _scenes()
    plan = server.normalize_plan(presets.BY_ID["generator"])
    for secs in (2.1, 2.17, 2.3, 2.45, 2.6, 2.9):
        d = _induction_drawn(c, plan, secs, "function (t) { return {az: 1, gz: 360, presses: [0, 0, 0]}; }")
        lines = _drawn_number(d["texts"], "lines through the coil: ")
        share = abs(d["st"]["phi"]) / d["st"]["turns"]
        assert abs(lines / 16 - share) <= 1 / 16, (secs, lines, share)


def test_induction_flux_graph_fills_its_panel_for_n_and_for_s():
    c = _scenes()

    def flux_trace_height(plan, secs, script):
        d = _induction_drawn(c, plan, secs, script)
        ys = [p[1] for o in d["ops"] if o["op"] == "stroke" and o["color"] == "#ffb300" and o["width"] == 3
              for path in o["paths"] for p in path if p[1] > 240]
        return max(ys) - min(ys)
    n = "function (t) { var d = t < 2 ? 400 : t < 4 ? 400 - 100 * (t - 2) : 200; return {az: 1, dist: d, presses: [0, 0, 0]}; }"
    s = "function (t) { var d = t < 10 ? 400 : t < 12 ? 400 - 100 * (t - 10) : 200; return {az: 1, dist: d, presses: [t > 0.5 ? 1 : 0, 0, 0]}; }"
    panel = 50                                                                    # the flux panel's height in indGraph
    assert flux_trace_height(one("induction"), 4.2, n) > panel / 2
    assert flux_trace_height(one("induction"), 12.2, s) > panel / 2


def test_induction_shaking_shows_no_flux_it_does_not_model():
    c = _scenes()
    shake = "function (t) { return {az: t < 1 ? 1 : 1.5, presses: [0, 0, 0]}; }"
    d = _induction_drawn(c, one("induction", motion="shake"), 2, shake)
    assert val(d, "Induced current (simulated)") > 0 and val(d, "Flux through the coil") is None
    assert not [t for t in d["texts"] if "flux" in t.lower() or t.startswith("lines through")], d["texts"]
    # No flux at all, shaken or out of range, draws no line through NaN (JSON writes NaN as null).
    gone = _induction_drawn(c, one("induction"), 2, STILL % ("null", 0, 0))
    assert "null" not in json.dumps(d["ops"]) and "null" not in json.dumps(gone["ops"])


def test_induction_knob_never_takes_the_coil_below_its_fewest_turns():
    fewest = catalog.BY_ID["induction"]["params"]["turns"]["min"]
    move = "function (t) { return {az: 1, dist: 400 - 100 * t, knob: -5, presses: [0, 0, 0]}; }"
    f = run(one("induction"), 2, move)["frames"]
    assert val(f[-1], "Coil turns") == fewest
    assert val(f[-1], "Induced current (simulated)") > 0 and val(f[-1], "Motion") == "approaching"



def test_lens_image_distance_and_kind():
    def lens(mm, **params):
        return run(one("lens", **params), 1, STILL % (mm, 0, 0))["frames"][-1]
    x = lens(300)                                       # u = 30 cm, f = 10 cm: beyond 2f
    assert abs(val(x, "Image distance v") - 15) < 1e-9 and abs(val(x, "Magnification") - 0.5) < 1e-9
    assert val(x, "Image") == "real, inverted, reduced"
    assert x["grid"][2] == [255, 150, 30] and sum(x["grid"][6]) == 0             # warm, small, hanging from the top
    x = lens(150)                                       # between f and 2f
    assert abs(val(x, "Image distance v") - 30) < 1e-9 and abs(val(x, "Magnification") - 2) < 1e-9
    assert val(x, "Image") == "real, inverted, enlarged"
    x = lens(200)                                       # at 2f: as far behind the lens, the same size
    assert abs(val(x, "Image distance v") - 20) < 1e-9 and val(x, "Image") == "real, inverted, same size"
    assert val(lens(202), "Image") == "real, inverted, same size"               # 2 mm off is as near as a hand holds it
    assert val(lens(205), "Image") == "real, inverted, reduced" and val(lens(195), "Image") == "real, inverted, enlarged"
    x = lens(50)                                        # inside f: a magnifying glass
    assert abs(val(x, "Image distance v") + 10) < 1e-9 and abs(val(x, "Magnification") - 2) < 1e-9
    assert val(x, "Image") == "virtual, upright, enlarged"
    assert x["grid"][6] == [50, 110, 255] and sum(x["grid"][0]) == 0             # blue, standing on the bottom
    x = lens(100)                                       # at f
    assert val(x, "Image") == "none (u = f)" and val(x, "Image distance v") is None and "no image" in x["msg"] and x["sum"] == 0
    for mm in (99, 101):                                # next to f the image is huge: it just fills the grid
        x = lens(mm)
        assert val(x, "Magnification") > 90 and all(max(px) > 0 for px in x["grid"])
    x = lens(250, focal_cm=25)
    assert val(x, "Image") == "none (u = f)"
    assert val(run(one("lens"), 1, "function (t) { return {az: 1, presses: [0, 0, 0]}; }")["frames"][-1], "Object distance u") == "out of range"
    # By the knob: 1 cm a click from start_cm.
    x = run(one("lens", u_source="knob", start_cm=25), 1, STILL % (900, 5, 0))["frames"][-1]
    assert val(x, "Object distance u") == 30 and abs(val(x, "Image distance v") - 15) < 1e-9


def test_lens_beeps_on_passing_2f():
    sweep = "function (t) { return {az: 1, dist: 300 - 30 * t, presses: [0, 0, 0]}; }"     # 30 cm in to 15 cm
    assert run(one("lens"), 5, sweep)["beeps"] == 1
    assert run(one("lens"), 5, STILL % (300, 0, 0))["beeps"] == 0
    assert run(one("lens"), 5, STILL % (200, 0, 0))["beeps"] == 0                           # sitting at 2f is not passing it


def _lens_frames(params: dict, secs: float, script: str, every: int = 1):
    """What the lens page draws, frame by frame: [{"texts": [...], "ops": [...]}], from the real engine and scenes."""
    c = _scenes()
    c.eval("""function lensFrames(planJson, secs, scriptSrc, every) {
      var plan = JSON.parse(planJson), eng = LabEngine.create(CATALOG), script = eval('(' + scriptSrc + ')'), out = [], k = 0;
      eng.load(plan);
      for (var t = 0; t < secs; t += 1 / 30, k++) {
        var O = eng.tick(script(t), t);
        if (k % every) continue;
        var g = RecordingContext(720, 400);
        LabScenes.draw(g, 720, 400, O, t);
        out.push({t: t, ops: g.ops, lcd: O.lcd, reads: O.reads,
                  texts: g.ops.filter(function (o) { return o.op === 'text'; }).map(function (o) { return o.text; })});
      }
      return JSON.stringify(out);
    }""")
    return json.loads(c.eval("lensFrames")(json.dumps(one("lens", **params)), secs, script, every))


def test_lens_a_screen_nearer_than_4f_is_never_sharp_anywhere():
    # Just under 4f the blur at the best place is small, but the page says no place is sharp: one verdict for both.
    sweep = "function (t) { return {az: 1, dist: 100 + 30 * t, presses: [0, 0, 0]}; }"        # u = 10 to 40 cm
    for screen in (37, 38.5, 39.5, 39.7, 39.99):
        r = run(one("lens", screen_cm=screen), 10, sweep)
        assert r["beeps"] == 0 and not [x for x in r["frames"] if val(x, "Image on the screen") == "sharp"], screen
        assert not [x for x in r["frames"] if x["lcd"]["title"] == "SHARP"], screen
    page = _lens_frames({"screen_cm": 39.7}, 1, STILL % (200, 0, 0), 10)[-1]["texts"]
    assert any("NO lens position is sharp" in t for t in page) and "sharp!" not in page


def test_lens_screen_at_exactly_4f_has_one_sharp_place_not_two():
    # S = 4f: u = v = 2f is the only place. The page must not ask for a second one.
    script = "function (t) { return {az: 1, dist: t < 1 ? 200 : 260, presses: [0, 0, 0]}; }"
    frames = _lens_frames({"screen_cm": 40}, 3, script, 3)
    texts = [t for fr in frames for t in fr["texts"]]
    assert any("one sharp place" in t for t in texts)
    assert not [t for t in texts if "second sharp place" in t or t == "?" or "swap" in t]
    assert any("Now bring the lens inside F" in t for t in frames[-1]["texts"])        # nothing left to find
    # Two places, as before, when the screen is clearly farther than 4f.
    first = "function (t) { return {az: 1, dist: t < 1 ? 150 : 200, presses: [0, 0, 0]}; }"        # the nearer of the two places
    two = [t for fr in _lens_frames({"screen_cm": 45}, 3, first, 3) for t in fr["texts"]]
    assert not [t for t in two if "one sharp place" in t] and any("second sharp place" in t for t in two)


def test_lens_screen_just_beyond_4f_still_has_two_places_of_different_size():
    # S = 41.5 cm, f = 10, narrow aperture: the places (16.8 and 24.7 cm) are sharp all the way between,
    # but the images are x1.47 and x0.68. The page must not call them one place where u = v.
    near = "function (t) { return {az: 1, dist: 168, presses: [0, 0, 0]}; }"
    texts = [t for fr in _lens_frames({"screen_cm": 41.5, "aperture_cm": 2}, 2, near, 2) for t in fr["texts"]]
    assert not [t for t in texts if "one sharp place" in t or "only sharp place" in t], texts


def test_lens_small_screen_note_is_a_whole_short_answer():
    note = lambda mm, **kw: run(one("lens", **kw), 1, STILL % (mm, 0, 0))["frames"][-1]["lcd"]["note"]
    assert note(300) == "inverted, smaller" and note(150) == "inverted, bigger" and note(200) == "inverted, same size"
    assert note(50) == "upright, bigger"
    assert note(300, screen_cm=45) == "inverted, smaller" and note(150, screen_cm=45) == "inverted, bigger"
    assert all(len(n) <= 20 for n in (note(300), note(150), note(200), note(50), note(150, screen_cm=45)))


def test_lens_beeps_once_while_held_at_the_edge_of_a_sharp_place():
    # The sharp window is a few mm wide and a hand reads +-1.5 mm: one beep per visit, not a rattle. Whatever the lens and the
    # screen are, the lens crossing one sharp place on the way out and again on the way back beeps twice.
    for f, S in ((10, 45), (20, 90), (5, 22)):
        place = (S - (S * S - 4 * S * f) ** 0.5) / 2 * 10         # mm, the nearer sharp place
        script = ("function (t) { var k = Math.floor(t * 30), c = %f, d = t < 4 ? -0.3 + 0.15 * t : t < 8 ? 0.3 : 0.3 - 0.15 * (t - 8);"
                  " return {az: 1, dist: c * (1 + d) + (k %% 2 ? 1.5 : -1.5), presses: [0, 0, 0]}; }") % place
        r = run(one("lens", focal_cm=f, screen_cm=S), 12, script)
        assert r["beeps"] == 2, (f, S, r["beeps"])


def test_lens_calls_the_focal_length_f_not_F():
    # F is a point on the axis, u is a length: the page says u = f and u = 2f, as the board does.
    atf = [t for fr in _lens_frames({"screen_cm": 45}, 0.5, STILL % (100, 0, 0), 5) for t in fr["texts"]]
    bare = [t for mm in (100, 200) for fr in _lens_frames({}, 0.5, STILL % (mm, 0, 0), 5) for t in fr["texts"]]
    assert any("u = f" in t for t in atf + bare) and any("u = 2f" in t for t in bare)
    assert not [t for t in atf + bare if re.search(r"u = 2?F", t)]


def _segments(ops, color, width):
    return [p for o in ops if o["op"] == "stroke" and o["color"] == color and o["width"] == width for p in o["paths"]]


def test_lens_all_three_rays_reach_the_lens_near_f():
    # The ray through F leaves the candle and meets the lens plane at a height that grows without bound as u -> f.
    # Every ray drawn must cross the lens: its piece before the lens ends exactly where its piece after the lens starts.
    for u in (6.5, 8, 9, 11, 12, 13, 14, 16, 25):
        ops = _lens_frames({}, 0.2, STILL % (u * 10, 0, 0), 100)[0]["ops"]
        pink = [p for p in _segments(ops, "#f48fb1", 2.5) if len(p) == 2]      # the rays, not the dashed back-extensions or the legend
        before = [p for p in pink if p[0][0] < 110]
        after = [p for p in pink if p[0][0] > 110]
        assert len(before) == 1 and len(after) == 1, (u, len(before), len(after))
        assert abs(before[0][1][0] - after[0][0][0]) < 1e-6 and abs(before[0][1][1] - after[0][0][1]) < 1e-6, u


def test_lens_candle_label_is_clear_of_the_rays_and_the_virtual_image():
    def crosses(path, box):                                    # a polyline or polygon touches the box [x0, x1, y0, y1]
        pts = []
        for a, b in zip(path, path[1:]):
            n = max(2, int(max(abs(b[0] - a[0]), abs(b[1] - a[1]))))
            pts += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)]
        return any(box[0] <= x <= box[1] and box[2] <= y <= box[3] for x, y in pts)
    for u in (3, 5, 6, 8, 12):
        ops = _lens_frames({}, 0.2, STILL % (u * 10, 0, 0), 100)[0]["ops"]
        label = next(o for o in ops if o["op"] == "text" and o["text"].startswith("CANDLE"))
        box = [label["at"][0], label["at"][0] + 0.55 * label["size"] * len(label["text"]), label["at"][1] - label["size"] / 2,
               label["at"][1] + label["size"] / 2]
        hit = [o["color"] for o in ops if o["op"] in ("stroke", "fill") and any(crosses(p, box) for p in o["paths"])]
        assert not hit, (u, hit)


def test_refraction_snell_and_total_internal_reflection():
    import math
    tilt = lambda a: TILTED % (math.sin(math.radians(a)), math.cos(math.radians(a)))
    x = run(one("refraction"), 1, tilt(30))["frames"][-1]                      # air into water
    assert abs(val(x, "Angle of incidence") - 30) < 0.01
    assert abs(val(x, "Angle of refraction") - 22.08) < 0.05                   # asin(sin 30° / 1.33)
    assert val(x, "Refractive index of water") == 1.33 and val(x, "Critical angle") is None
    assert "toward the normal" in val(x, "Ray")
    x = run(one("refraction", medium="glass", direction="out_of"), 1, tilt(30))["frames"][-1]
    assert abs(val(x, "Angle of refraction") - 48.59) < 0.05                   # asin(1.5 sin 30°): away from the normal
    assert abs(val(x, "Critical angle") - 41.81) < 0.05
    r = run(one("refraction", medium="glass", direction="out_of"), 1, tilt(45))
    x = r["frames"][-1]                                                        # past 41.8°: nothing gets out
    assert val(x, "Angle of refraction") is None and abs(val(x, "Angle of reflection") - 45) < 0.01
    assert val(x, "Ray") == "totally reflected" and x["msg"] == "Total internal reflection" and r["beeps"] == 1
    assert max(x["grid"][6:], key=sum)[0] > 150 and all(px[2] == 0 for px in x["grid"][6:])       # the outgoing ray is red
    # Into a medium there is never total reflection, and the critical angle falls as n grows.
    for medium, n in (("water", 1.33), ("glass", 1.5), ("diamond", 2.42)):
        r = run(one("refraction", medium=medium), 1, tilt(80))
        assert abs(val(r["frames"][-1], "Angle of refraction") - math.degrees(math.asin(math.sin(math.radians(80)) / n))) < 0.05
        assert r["beeps"] == 0
        x = run(one("refraction", medium=medium, direction="out_of"), 1, tilt(10))["frames"][-1]
        assert abs(val(x, "Critical angle") - math.degrees(math.asin(1 / n))) < 0.05
    x = run(one("refraction", medium="mirror"), 1, tilt(37))["frames"][-1]
    assert abs(val(x, "Angle of reflection") - 37) < 0.01 and val(x, "Angle of refraction") is None
    # By the knob: 5 degrees a click, never past 89.
    x = run(one("refraction", angle_source="knob"), 1, STILL % (500, 6, 0))["frames"][-1]
    assert val(x, "Angle of incidence") == 30 and abs(val(x, "Angle of refraction") - 22.08) < 0.05
    assert val(run(one("refraction", angle_source="knob"), 1, STILL % (500, 40, 0))["frames"][-1], "Angle of incidence") == 89


def test_projectile_range_height_and_time():
    fire = "function (t) { return {az: 1, knob: 0, presses: [t > 1 ? 1 : 0, 0, 0]}; }"
    r = run(one("projectile", angle_source="fixed", angle_deg=45, start_speed=10), 4, fire)
    f = r["frames"]
    assert val(at(f, 0.5), "Range R") is None and "fire" in at(f, 0.5)["msg"] and 0 < at(f, 0.5)["sum"]   # the aim, no result yet
    assert val(at(f, 2), "Range R") is None and val(at(f, 2), "In flight") > 0.9    # still in the air at 1 s of 1.44
    x = at(f, 3)
    assert abs(val(x, "Range R") - 10.2) < 0.01         # v² sin 2θ / g = 100 / 9.8
    assert abs(val(x, "Greatest height H") - 2.551) < 0.001 and abs(val(x, "Time of flight T") - 1.443) < 0.001
    assert r["clicks"] == 1 and any("Landed" in m for m in r["msgs"])
    # The ball crosses from the left column to the right, and is highest half way.
    col = lambda x: sum(c * sum(px) for i, px in enumerate(x["grid"]) for c in [i % 3]) / x["sum"]
    row = lambda x: sum(c * sum(px) for i, px in enumerate(x["grid"]) for c in [i // 3]) / x["sum"]
    start, mid, end = at(f, 1.1), at(f, 1.05 + 1.443 / 2), at(f, 2.4)
    assert col(start) < 0.3 and abs(col(mid) - 1) < 0.15 and col(end) > 1.7
    assert row(start) > 1.6 and abs(row(mid) - 1) < 0.15 and row(end) > 1.6          # row 2 is the ground
    assert at(f, 1.7)["plots"]["Height m"] > 2.4
    lands = [x["t"] for x in f if val(x, "Range R") is not None][0]
    assert abs(lands - (1 + 1.443)) < 0.1               # the flight on the grid takes the real time


def test_projectile_aim_speed_and_gravity():
    import math
    fire = "function (t) { return {ax: %s, az: %s, knob: %d, presses: [t > 1 ? 1 : 0, 0, 0]}; }"

    def shot(deg, knob=0, secs=4, **params):
        script = fire % (math.sin(math.radians(deg)), math.cos(math.radians(deg)), knob)
        return run(one("projectile", **params), secs, script)["frames"]
    r30, r45, r60 = (val(shot(a)[-1], "Range R") for a in (30, 45, 60))        # 5 m/s, aimed by tilting
    assert abs(r45 - 25 / 9.8) < 0.01 and abs(r30 - r60) < 0.01 and abs(r30 - 25 * math.sin(math.radians(60)) / 9.8) < 0.01
    up = shot(90)[-1]                                   # straight up: comes straight back down
    assert abs(val(up, "Range R")) < 1e-9 and abs(val(up, "Greatest height H") - 25 / 19.6) < 0.01
    x = shot(45, knob=5)[-1]                            # twice the speed: four times as far
    assert val(x, "Launch speed v") == 10 and abs(val(x, "Range R") - 4 * r45) < 0.01
    # On the Moon the flight is long: the grid shows it in 4 s, the readout gives the real time.
    f = shot(45, secs=7, start_speed=10, g=1.6)
    assert val(at(f, 4.5), "Time of flight T") is None
    assert abs(val(at(f, 5.5), "Time of flight T") - 2 * 10 * math.sin(math.radians(45)) / 1.6) < 0.01
    assert abs(val(f[-1], "Range R") - 62.5) < 0.01


def test_newton2_acceleration_and_time():
    # Button 1 adds a mass at t = 1, the knob press lets the cart go at t = 2; button 2 takes the mass
    # off at t = 5 and is pressed again at t = 6; the cart goes again at t = 7.
    script = """function (t) {
      return {az: 1, knob: %d, presses: [t > 1 ? 1 : 0, t > 6 ? 2 : t > 5 ? 1 : 0, t > 7 ? 2 : t > 2 ? 1 : 0]};
    }"""
    f = run(one("newton2"), 10, script % 0)["frames"]
    a = lambda t: val(at(f, t), "Acceleration a = F/m")
    assert val(at(f, 0.5), "Force F") == 1 and val(at(f, 0.5), "Mass m") == 0.5 and a(0.5) == 2
    assert val(at(f, 1.5), "Mass m") == 1 and a(1.5) == 1                      # twice the mass, half the acceleration
    assert val(at(f, 2.5), "Time for the track") is None                       # still rolling
    assert abs(val(at(f, 4), "Time for the track") - 2 ** 0.5) < 1e-9          # t = √(2 s / a), 1 m at 1 m/s²
    half = at(f, 2.05 + 0.707)                                                 # half the time: a quarter of the way
    assert half["grid"][3][1] > 100 and half["grid"][4][1] > 100 and half["grid"][5] == at(f, 0.5)["grid"][5]
    assert at(f, 3.6)["grid"][5][1] > 200                                      # arrived at the right
    assert 1.3 < at(f, 3.3)["plots"]["Cart speed m/s"] < 2 ** 0.5              # v = a t, up to √2 m/s
    assert val(at(f, 5.5), "Mass m") == 0.5 and val(at(f, 6.5), "Mass m") == 0.5         # never below the empty cart
    assert abs(val(at(f, 9), "Time for the track") - 1) < 1e-9                 # 2 m/s² again
    # Twice the force, twice the acceleration (the knob adds 0.5 N a click).
    f = run(one("newton2"), 2, script % 2)["frames"]
    assert val(f[10], "Force F") == 2 and val(f[10], "Acceleration a = F/m") == 4
    # No force, no motion (and nothing infinite on the page).
    r = run(one("newton2"), 4, "function (t) { return {az: 1, knob: -9, presses: [0, 0, t > 1 ? 1 : 0]}; }")
    assert r["bad"] == 0 and val(r["frames"][-1], "Acceleration a = F/m") == 0 and val(r["frames"][-1], "Time for the track") is None


def test_oscillation_reads_the_period_of_a_bounce():
    import math
    bounce = "function (t) { return {az: 1 + %s * Math.sin(2 * Math.PI * t / %s), presses: [0, 0, 0]}; }"
    f = run(one("oscillation"), 10, bounce % (0.3, 1))["frames"]               # 1 Hz
    assert val(f[5], "Period T") == "waiting for a steady bounce…"
    x = f[-1]
    assert abs(val(x, "Period T") - 1) < 0.02 and abs(val(x, "Frequency f") - 1) < 0.02
    assert abs(val(x, "Spring constant k = 4π²m/T²") - 4 * math.pi ** 2 * 0.15) < 0.3     # 5.9 N/m for 150 g
    assert "Bounce acceleration g" in x["plots"] and abs(x["plots"]["Period s"] - 1) < 0.02
    for period in (0.4, 0.77, 2.3):                     # not a whole number of frames
        x = run(one("oscillation"), 14, bounce % (0.2, period))["frames"][-1]
        assert abs(val(x, "Period T") - period) < 0.03, (period, val(x, "Period T"))
    heavy = run(one("oscillation", mass_kg=0.6), 10, bounce % (0.3, 1))["frames"][-1]
    assert abs(val(heavy, "Spring constant k = 4π²m/T²") / val(f[-1], "Spring constant k = 4π²m/T²") - 4) < 1e-6
    # A jittery sensor does not add bounces: ±0.04 g of noise from frame to frame on a 0.2 g bounce.
    noisy = "function (t) { return {az: 1 + 0.2 * Math.sin(2 * Math.PI * t / 1.07) + 0.04 * (Math.round(t * 30) % 2 * 2 - 1), presses: [0, 0, 0]}; }"
    f = run(one("oscillation"), 14, noisy)["frames"]
    assert all(abs(val(x, "Period T") - 1.07) < 0.03 for x in f if x["t"] > 5)
    # Lying still, sensor noise, or a single knock is not a bounce.
    for script in (STILL % (300, 0, 0),
                   "function (t) { return {az: 1 + 0.02 * Math.sin(t * 40), presses: [0, 0, 0]}; }",
                   "function (t) { return {az: t > 2 && t < 2.1 ? 2 : 1, presses: [0, 0, 0]}; }"):
        f = run(one("oscillation"), 8, script)["frames"]
        assert all(val(x, "Period T") == "waiting for a steady bounce…" for x in f)
    # When the bouncing stops, so does the reading.
    stops = "function (t) { return {az: 1 + (t < 6 ? 0.3 : 0) * Math.sin(2 * Math.PI * t), presses: [0, 0, 0]}; }"
    f = run(one("oscillation"), 14, stops)["frames"]
    assert abs(val(at(f, 5.9), "Period T") - 1) < 0.02 and val(f[-1], "Period T") == "waiting for a steady bounce…"


def test_electromagnet_turns_current_and_core():
    # 1 A from the start (5 clicks of 0.2 A); +10 turns at t = 1; 2 A at t = 2; the core goes in at t = 3 and out at t = 4.
    script = """function (t) {
      return {az: 1, knob: t > 2 ? 10 : 5, presses: [t > 1 ? 1 : 0, 0, t > 4 ? 2 : t > 3 ? 1 : 0]};
    }"""
    r = run(one("electromagnet"), 5, script)
    f = r["frames"]
    s = lambda t: val(at(f, t), "Strength")
    clips = lambda t: val(at(f, t), "Paper clips picked up")
    lit = lambda t: sum(1 for px in at(f, t)["grid"] if sum(px) > 0)
    assert abs(s(0.5) - 20) < 1e-9 and val(at(f, 0.5), "Turns N") == 20 and val(at(f, 0.5), "Current I") == 1
    assert abs(s(1.5) - 30) < 1e-9 and val(at(f, 1.5), "Turns N") == 30                  # more turns
    assert abs(s(2.5) - 60) < 1e-9 and val(at(f, 2.5), "Current I") == 2                 # more current
    assert abs(s(3.5) - 300) < 1e-9 and val(at(f, 3.5), "Iron core") == "in"             # the core: 5 times
    assert abs(s(4.5) - 60) < 1e-9 and val(at(f, 4.5), "Iron core") == "out"
    assert [clips(t) for t in (0.5, 1.5, 2.5, 3.5, 4.5)] == [1, 1, 3, 9, 3]              # one clip per 20, nine at most
    assert [lit(t) for t in (0.5, 2.5, 3.5)] == [1, 3, 9]                                # a pixel per clip
    assert at(f, 0.5)["vib"] < at(f, 1.5)["vib"] < at(f, 2.5)["vib"] < at(f, 3.5)["vib"] <= 1
    assert abs(val(run(one("electromagnet", core_factor=20), 5, script)["frames"][105], "Strength") - 1200) < 1e-9
    # Current and turns never go below zero.
    off = "function (t) { return {az: 1, knob: -4, presses: [0, Math.floor(t), 0]}; }"
    x = run(one("electromagnet"), 5, off)["frames"][-1]
    assert val(x, "Current I") == 0 and val(x, "Turns N") == 0 and val(x, "Strength") == 0 and x["sum"] == 0 and x["vib"] == 0
    x = run(one("electromagnet", start_turns=0), 1, STILL % (300, 10, 0))["frames"][-1]
    assert val(x, "Strength") == 0 and val(x, "Paper clips picked up") == 0


def test_specific_heat_oil_warms_twice_as_fast_as_water():
    f = run(one("specific_heat"), 10, STILL % (300, 0, 0))["frames"]           # 100 W into 100 g of each
    x = f[-1]
    dw, do = val(x, "Water") - 20, val(x, "Oil") - 20
    assert abs(dw - 100 * val(x, "Heating time") / (0.1 * 4200)) < 1e-6         # ΔT = P t / (m c)
    assert abs(val(x, "Heating time") - 10) < 0.05 and abs(dw - 2.38) < 0.02
    assert abs(do / dw - 4200 / 2000) < 1e-6                                    # 2.1 times
    assert x["plots"]["Water °C"] == val(x, "Water") and x["plots"]["Oil °C"] == val(x, "Oil")
    assert abs(val(x, "Heat given to each Q = Pt") - 1000) < 5
    # Every pair: the temperature rise goes as 1 / c.
    c = {"water": 4200, "oil": 2000, "sand": 800, "alcohol": 2400, "iron": 450, "copper": 390}
    for name, other in (("sand", "iron"), ("alcohol", "copper")):
        x = run(one("specific_heat", substance_a=name, substance_b=other), 3, STILL % (300, 0, 0))["frames"][-1]
        assert abs((val(x, other.capitalize()) - 20) / (val(x, name.capitalize()) - 20) - c[name] / c[other]) < 1e-6
    # The same substance twice still gives two readouts and two chart lines.
    x = run(one("specific_heat", substance_b="water"), 3, STILL % (300, 0, 0))["frames"][-1]
    assert val(x, "Water A") == val(x, "Water B") > 20 and set(x["plots"]) == {"Water A °C", "Water B °C"}
    # Left column = A, right column = B, each a bar on the one shared scale: the oil's is taller, the middle column is dark.
    x = f[-1]
    left, right = [x["grid"][i] for i in (0, 3, 6)], [x["grid"][i] for i in (2, 5, 8)]
    assert sum(map(sum, right)) > sum(map(sum, left)) > 0 and sum(x["grid"][1]) == 0


def test_specific_heat_boiling_gate_and_reset():
    r = run(one("specific_heat", power_w=2000, mass_g=10), 8, STILL % (300, 0, 0))       # 48 °C a second for water
    f = r["frames"]
    assert 20 < val(at(f, 1), "Water") < 100
    assert val(at(f, 3), "Water") == 100 and val(f[-1], "Water") == 100                  # it boils and gets no hotter
    assert any("Water boils" in m for m in r["msgs"])
    assert 100 < val(at(f, 2), "Oil") < 300 and val(f[-1], "Oil") == 300                  # the display maximum
    x = run(one("specific_heat", substance_a="alcohol", substance_b="iron", power_w=2000, mass_g=10), 8, STILL % (300, 0, 0))["frames"][-1]
    assert val(x, "Alcohol") == 78 and val(x, "Iron") == 300
    # Heating only while the gate is on; the temperatures hold when it goes off; the reset button starts again.
    script = "function (t) { return {az: 1, presses: [t > 5 ? 2 : t > 2 ? 1 : 0, 0, t > 9 ? 1 : 0]}; }"
    f = run(one("specific_heat", "toggle:1"), 10, script)["frames"]
    water = lambda t: val(at(f, t), "Water")
    assert water(1.9) == 20 and val(at(f, 1.9), "Heaters") == "off"
    assert 20 < water(3) < water(4) < water(5.5) and val(at(f, 4), "Heaters") == "on"
    assert water(6) == water(8) == water(8.9) and abs(water(8) - (20 + 3 * 100 / 420)) < 0.03
    assert abs(val(at(f, 8), "Heating time") - 3) < 0.05
    assert water(9.5) == 20 and val(at(f, 9.5), "Heating time") == 0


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


KINDS = ("measured", "calculated", "simulated", "set")


def kinds_seen(plan: dict, secs: float = 20) -> dict:
    """Every readout of a run, label -> the set of kinds it carried."""
    seen: dict = {}
    for f in run(plan, secs)["frames"]:
        for r in f["reads"]:
            seen.setdefault(r["label"], set()).add(r.get("kind"))
    return seen


def test_every_readout_says_where_its_number_comes_from():
    for e in catalog.EFFECTS:
        for label, ks in kinds_seen(one(e["id"])).items():
            assert ks <= set(KINDS), (e["id"], label, ks)
    for p in presets.PRESETS:
        for label, ks in kinds_seen(server.normalize_plan(p), 12).items():
            assert ks <= set(KINDS), (p["id"], label, ks)


def test_readout_kinds_spot_checks():
    expect = {"pendulum": {"Period T": "measured", "g = 4π²L/T²": "calculated"},
              "titration": {"pH": "simulated"},
              "induction": {"Induced current (simulated)": "simulated"},
              "lens": {"Object distance u": "measured", "Focal length f": "set"}}
    for effect, labels in expect.items():
        seen = kinds_seen(one(effect, length_cm=100) if effect == "pendulum" else one(effect))
        for label, kind in labels.items():
            assert seen.get(label) == {kind}, (effect, label, kind, seen.get(label))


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
    assert plan["reagents"] == [{"button": 1, "name": "x", "color": "#ffffff", "flame_color": "", "form": "liquid"}]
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
  var e = {style: {}, dataset: {}, children: [], value: '0', checked: false, hidden: false,
           className: '', tagName: 'DIV', width: 640, height: 170, _l: {},
           classList: {toggle: function () {}, add: function () {}, remove: function () {}},
           appendChild: function (c) { this.children.push(c); return c; },
           addEventListener: function (ev, fn) { (this._l[ev] = this._l[ev] || []).push(fn); },
           setAttribute: function () {},
           getContext: function () { return new Proxy({}, {get: function () { return function () {}; }}); }};
  var own = '';      // like a real node, setting the text drops the children
  Object.defineProperty(e, 'textContent', {get: function () { return own; }, set: function (s) { own = s; this.children = []; }});
  e.parentNode = {classList: e.classList};
  return e;
}
var document = {
  getElementById: function (id) {
    if (IDS.indexOf(id) < 0) throw new Error('index.html has no element #' + id);
    return els[id] || (els[id] = mkEl());
  },
  createElement: mkEl, createTextNode: function (s) { return {textContent: s, children: []}; }, addEventListener: function () {}
};
// Web Audio stand-in: any property is itself, any call returns itself, as a number it is 0.
var ANY = new Proxy(function () {}, {
  get: function (t, k) { return k === Symbol.toPrimitive ? function () { return 0; } : ANY; },
  apply: function () { return ANY; }, construct: function () { return ANY; }, set: function () { return true; }
});
var AudioContext = ANY;
var navigator = {mediaDevices: {getUserMedia: function () { return Promise.resolve({getTracks: function () { return []; }}); }}};
var PRINTS = 0, window = globalThis, performance = {now: function () { return T; }};
function print() { PRINTS++; }
function allText(n) { return [n.textContent].concat(n.children.map(allText)).join('\\n'); }
function setInterval(fn) { FRAME = fn; }
function setTimeout() {}
var POSTS = [];
function fetch(url, opt) { if (opt && opt.body) POSTS.push(JSON.parse(opt.body)); return Promise.resolve({json: function () { return Promise.resolve(RESP[url]); }}); }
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
    c.eval((LAB / "web" / "boardscreen.js").read_text())
    c.eval((LAB / "web" / "classroom.js").read_text())
    c.eval("var IDS = " + json.dumps(ids))
    c.eval(FAKE_PAGE)
    chips = [{"id": p["id"], "title": p["title"], "subject": p["subject"], "featured": p["id"] in presets.FEATURED}
             for p in presets.PRESETS]
    resp = {"/api/catalog": {"catalog": catalog.CATALOG, "presets": chips},
            "/api/make": {"design": server.design_of(presets.BY_ID[presets.FEATURED[0]]),
                          "plan": server.normalize_plan(presets.BY_ID[presets.FEATURED[0]]), "source": "preset"}}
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
    assert c.eval("els.featured.children.length") == len(presets.FEATURED) == 3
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
    token = re.compile(r"^(p[0-9a-f]{54}|t\d+,\d+|m-?\d+|r[0-9a-f]{6}|b[12][0-9a-f]{6}|z[01]|d[0-9a-f]{6}\d\d\|[ -:<-{}~]*\|[ -:<-{}~]*\|[ -:<-{}~]*|v[01]\.\d\d"
                       # the board's picture (g) and its one-shot events (e): values are decimals, RRGGBB or a-z words
                       r"|g(0|[VPFCMTWRZ](,[a-z]{1,2}=[-0-9a-z.:]+)*(\|[mcsu][ -:<-{}~]{0,26}){0,2})"
                       r"|e[a-z]+(,[a-z]{1,2}=[-0-9a-z.:]+)*)$")
    c, pump, load = _page()
    c.eval("fire('connect', 'click')")
    pump()
    assert c.eval("els.boardState.textContent") == "Board connected"

    clock = [5000]

    def step(dist=300, presses=(0, 0, 0), tilt=0, knob=7):
        clock[0] += 33                                  # the board's millis(); one frame is 33 ms on the page too
        a = math.radians(tilt)
        value = [dist, 0, round(math.sin(a), 3), round(math.cos(a), 3), 0, 0, 0, knob, 0, *presses, 0, clock[0]]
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

    # Two boards: the other board comes nearer, this one buzzes harder; the screen shows the force.
    load("magnet")
    for i in range(60):
        step(dist=600 - i * 9)
    toks = sent()
    near = [int(t[1:]) for t in toks if t.startswith("m")]
    assert near and max(near) > 200 and min(near) >= 0 and near == sorted(near)      # spins faster and faster, one way
    assert any(t.startswith("d") and "Distance" in t for t in toks)                    # the small screen is driven
    assert any(t.startswith("gF,m=pair,") and "|spole model" in t for t in toks)        # ... with the pole model's picture

    # One board and a flame test: pixels, button lights, crackle; the pole is switched off.
    c.eval("SENT = []")
    load("flame_test")
    for i in range(40):
        step(presses=(1 if i > 10 else 0, 0, 0))      # button 1 on the board: sodium
    flame = sent()
    assert any(t.startswith("p") for t in flame) and any(t.startswith("b1") for t in flame)
    last = [t for t in flame if t.startswith("p")][-1][1:]
    rgb = [[int(last[i + j:i + j + 2], 16) for j in (0, 2, 4)] for i in range(0, 54, 6)]
    assert all(r > g > b for r, g, b in rgb)          # sodium: yellow-orange in every pixel
    assert "Into the flame" in c.eval("els.banner.textContent")
    assert c.eval("els.notice.textContent") == ""

    # The depth picture: z1 while an experiment needs it, z0 after; the firmware parses both.
    fw = (LAB / "firmware" / "project.yaml").read_text()
    assert "c == 'z'" in fw and "GRID_8X8" in fw and "GRID_4X4" in fw and '\\"key\\":\\"z\\"' in fw
    c.eval("SENT = []")
    load("depth")
    step()
    step()
    load("motion")
    step()
    step()
    assert [t for t in sent() if t.startswith("z")] == ["z1", "z0"]       # once per change

    # The board's picture: a beaker picked up and tipped past level. A g token only when it changes.
    c.eval("SENT = []")
    load("indicator")
    for i in range(50):
        step(presses=(1 if i > 5 else 0, 0, 0), tilt=100 if i > 15 else 0)
    pics = [t for t in sent() if t.startswith("g")]
    assert any(t.startswith("gV,m=r,") and "|uHydrochloric acid" in t for t in pics), pics[:3]
    assert all(a != b for a, b in zip(pics, pics[1:]))                    # never the same picture twice in a row
    assert ",sg=0" in pics[0] and any(",sg=1" in t for t in pics)          # the gate opens once a liquid is held still
    # Titration: a knob click is a burst of drops, sent as an event (20 drops of 0.05 mL for 1 mL).
    c.eval("SENT = []")
    load("titration")
    for i in range(10):
        step(knob=7 if i < 5 else 8)
    toks = sent()
    assert any(t.startswith("gV,m=t,") for t in toks)
    # ... as fast as the tip still drips: its jet onset (Clanet & Lasheras) over the drop's 0.05 mL.
    tip = catalog.BY_ID["titration"]["params"]
    r = _jet_flow_ml_s(tip["tip_inner_mm"]["def"], tip["tip_outer_mm"]["def"]) / 0.05
    assert [t for t in toks if t.startswith("e")] == ["edrop,n=20,r=%s" % ("%.3f" % r).rstrip("0").rstrip(".")]
    # Back to an experiment with no picture: g0, and the text screen is sent again with it. (The magnet
    # now has a picture of its own, so the flame test is the one without.)
    c.eval("SENT = []")
    load("flame_test")
    step()
    first = json.loads(json.loads(c.eval("JSON.stringify(SENT)"))[0])["value"].split(";")
    assert "g0" in first and any(t.startswith("d") for t in first[first.index("g0"):])


def test_page_keeps_sending_a_held_picture_while_the_scene_is_still_so_the_board_keeps_it():
    # The board drops a held picture after this long without a line (project.yaml, `hosted`).
    fw = (LAB / "firmware" / "project.yaml").read_text()
    quiet = int(re.search(r"millis\(\) - lab_host_at < (\d+)", fw).group(1)) / 1000
    assert re.search(r"var HOST_QUIET = %s;" % re.escape(str(quiet)), (LAB / "web" / "app.js").read_text())
    c, pump, load = _page()
    c.eval("""PORT.writable.getWriter = function () { return {releaseLock: function () {},
        write: function (s) { SENT.push([T, s]); feed('{"type":"ack","payload":{"action":"fx","ok":true}}\\n'); return Promise.resolve(); }}; };""")
    load("indicator")
    c.eval("fire('connect', 'click')")
    pump()
    ms = 5000
    for _ in range(120):                                 # 4 s of a board lying still
        ms += 33
        value = [300, 0, 0, 1, 0, 0, 0, 7, 0, 0, 0, 0, 0, ms]
        c.eval("feed(%s)" % json.dumps(json.dumps({"type": "event", "payload": {"key": "s", "value": value}}) + "\n"))
        pump()
        c.eval("frames(1)")
        pump()
    sent = json.loads(c.eval("JSON.stringify(SENT)"))
    times = [at / 1000 for at, _ in sent]
    later = [s for at, s in sent if at / 1000 > times[0] + 1]
    assert later and all("gV," in json.loads(s)["value"] for s in later)            # the picture again
    gaps = [b - a for a, b in zip(times, times[1:])]
    assert max(gaps) <= quiet / 3 + 0.034, gaps                                     # well inside the board's patience


def test_page_keeps_board_events_in_order_while_the_board_is_busy_and_drops_them_when_it_restarts():
    c, pump, load = _page()
    # A board that acknowledges only when told to (HOLD = true: the line went out, no ack yet).
    c.eval("""var HOLD = false, ACK = '{"type":"ack","payload":{"action":"fx","ok":true}}\\n';
      PORT.writable.getWriter = function () { return {releaseLock: function () {},
        write: function (s) { SENT.push(s); if (!HOLD) feed(ACK); return Promise.resolve(); }}; };""")
    load("titration")
    c.eval("fire('connect', 'click')")
    pump()
    clock = [5000]

    def step(knob, ms=None):
        clock[0] = clock[0] + 33 if ms is None else ms
        value = [300, 0, 0, 1, 0, 0, 0, knob, 0, 0, 0, 0, 0, clock[0]]
        c.eval("feed(%s)" % json.dumps(json.dumps({"type": "event", "payload": {"key": "s", "value": value}}) + "\n"))
        pump()
        c.eval("frames(1)")
        pump()

    def lines():
        out = [[t for t in json.loads(s)["value"].split(";") if t.startswith("e")] for s in json.loads(c.eval("JSON.stringify(SENT)"))]
        c.eval("SENT = []")
        return out

    for _ in range(5):
        step(7)
    lines()
    c.eval("HOLD = true")
    step(8)                                              # a click: its drops go out, and the board is busy
    step(9)
    step(10)                                             # two more clicks while it is busy
    assert [len(x) for x in lines()] == [1]              # nothing more was written
    c.eval("HOLD = false; feed(ACK)")
    pump()
    step(10)
    sent = lines()
    assert len(sent[0]) == 2 and all(e.startswith("edrop,n=20,") for e in sent[0])   # both, in order, in one line
    c.eval("HOLD = true")
    step(11)
    step(12)                                             # queued behind a busy board ...
    lines()
    step(12, ms=40)                                      # ... which restarts (its clock goes back)
    c.eval("HOLD = false; feed(ACK)")
    pump()
    for _ in range(3):
        step(12)
    assert not [e for x in lines() for e in x]           # what was queued for before the restart is dropped


# A depth picture as the board sends it (key "z"): a wall at 600 mm, a 3 x 3 block at 200 mm in
# rows and columns 3-5, and two zones with no reading (0 from the board, 32767 from the driver).
def _depth_frame() -> list:
    z = [600] * 64
    for r in range(3, 6):
        for col in range(3, 6):
            z[r * 8 + col] = 200
    z[0], z[63] = 0, 32767
    return z


def _shown_reads(c) -> dict:
    """The readouts as the page shows them: label -> the number's text."""
    rows = c.eval("JSON.stringify(els.reads.children.map(function (d) { return [d.children[0].textContent, d.children[2].textContent]; }))")
    return dict(json.loads(rows))


def test_depth_image_readouts_on_a_wall_with_a_block_in_front():
    script = "function (t) { return {dist: 200, az: 1, presses: [0, 0, 0], zones: ZONES}; }".replace("ZONES", json.dumps(_depth_frame()))
    f = run(one("depth_image"), 1, script)["frames"][-1]
    kinds = {r["label"]: r["kind"] for r in f["reads"]}
    assert val(f, "Nearest zone") == 200 and kinds.get("Nearest zone") == "measured", f["reads"]
    assert val(f, "Zones with no reading") == 2 and kinds["Zones with no reading"] == "measured"
    assert val(f, "Zones nearer than the wall") == 9 and kinds["Zones nearer than the wall"] == "calculated"
    # The light grid is the picture shrunk to 3 x 3: the block is in the middle pixel, the brightest.
    lum = [sum(px) for px in f["grid"]]
    assert all(lum[4] > v for i, v in enumerate(lum) if i != 4), lum
    assert f["lcd"]["big"] == "200mm"


def test_depth_image_a_bare_wall_has_nothing_in_front_of_it():
    """A flat wall with noise, and a wall seen at a slant (distances rising steadily across the
    picture), have no gap wider than their own spread: nothing stands in front of them."""
    noisy = [600 + (i * 37) % 23 - 11 for i in range(64)]
    slant = [500 + 4 * i for i in range(64)]
    for zones in (noisy, slant):
        script = "function (t) { return {az: 1, presses: [0, 0, 0], zones: ZONES}; }".replace("ZONES", json.dumps(zones))
        f = run(one("depth_image"), 0.5, script)["frames"][-1]
        assert val(f, "Zones nearer than the wall") == 0, zones
        assert val(f, "Nearest zone") == min(zones) and val(f, "Zones with no reading") == 0
    # No picture at all (no board, or old firmware): it says so instead of showing numbers.
    f = run(one("depth_image"), 0.5, STILL % (300, 0, 0))["frames"][-1]
    assert val(f, "Nearest zone") == "no depth picture yet"


def test_page_reads_the_depth_picture_from_the_board():
    c, pump, load = _page()
    c.eval("fire('connect', 'click')")
    pump()
    load("depth")
    z_line = {"type": "event", "payload": {"event_type": "sensor", "key": "z", "value": _depth_frame()}}
    for k in range(5):
        s_line = {"type": "event", "payload": {"event_type": "sensor", "key": "s", "value": [200, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 5000 + 33 * k]}}
        c.eval("feed(%s); feed(%s)" % (json.dumps(json.dumps(s_line) + "\n"), json.dumps(json.dumps(z_line) + "\n")))
        pump()
        c.eval("frames(1)")
        pump()
    shown = _shown_reads(c)
    assert shown == {"Nearest zone": "200", "Zones with no reading": "2", "Zones nearer than the wall": "9"}, shown


def test_a_board_that_restarts_is_asked_for_the_depth_picture_again():
    """A restarted board is back in 4 x 4 with its lights off: the page sends z1 and the rest
    again, and does not keep showing the picture from before the restart."""
    c, pump, load = _page()
    c.eval("fire('connect', 'click')")
    pump()
    load("depth")
    z_line = json.dumps({"type": "event", "payload": {"event_type": "sensor", "key": "z", "value": _depth_frame()}}) + "\n"

    def s_line(ms):
        return json.dumps({"type": "event", "payload": {"event_type": "sensor", "key": "s",
                                                         "value": [200, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, ms]}}) + "\n"

    def z_sent():
        return sum(1 for line in json.loads(c.eval("JSON.stringify(SENT)")) for tok in json.loads(line)["value"].split(";") if tok == "z1")

    for k in range(5):
        c.eval("feed(%s); feed(%s)" % (json.dumps(s_line(5000 + 33 * k)), json.dumps(z_line)))
        pump()
        c.eval("frames(1)")
        pump()
    assert _shown_reads(c)["Nearest zone"] == "200" and z_sent() == 1
    for k in range(5):                                   # the board restarted: its clock starts again, no z lines
        c.eval("feed(%s)" % json.dumps(s_line(50 + 33 * k)))
        pump()
        c.eval("frames(1)")
        pump()
    assert z_sent() == 2
    assert _shown_reads(c).get("Nearest zone") != "200", _shown_reads(c)


def test_page_simulates_a_depth_picture_that_follows_the_sliders():
    c, pump, load = _page()
    load("depth")
    c.eval("els.sDist.value = '600'; els.sRoll.value = '0'; els.sPitch.value = '0'; frames(3)")
    middle = _shown_reads(c)
    assert middle["Nearest zone"] == "300" and int(middle["Zones nearer than the wall"]) > 0, middle
    c.eval("els.sRoll.value = '90'; frames(3)")
    side = _shown_reads(c)
    assert side["Nearest zone"] == "300" and side["Zones nearer than the wall"] != middle["Zones nearer than the wall"], side
    c.eval("els.sDist.value = '900'; frames(3)")
    assert _shown_reads(c)["Nearest zone"] == "450"


def test_depth_image_draws_every_state_cleanly():
    """The drawer with a picture, a bare wall, no reading anywhere, one reading, no picture at
    all, and a simulated picture: no error, no NaN, the mm in the zones, the marks explained."""
    c = _scenes()
    states = [_depth_frame(), [600] * 64, [0] * 64, [0] * 63 + [450], None]
    script = """function (t) { var S = STATES, k = Math.round(t * 2);
      return {dist: 300, az: 1, presses: [0, 0, 0], zones: S[k % S.length], zones_sim: k === 5}; }""".replace("STATES", json.dumps(states))
    frames = json.loads(c.eval("drawAll")(json.dumps(one("depth_image")), 2.9, script, 15))
    assert len(frames) == 6 and all(f["kind"] == "depth_image" for f in frames), [f["kind"] for f in frames]
    assert not [f for f in frames if f["err"]], [f["err"] for f in frames if f["err"]][:1]
    texts = [t for f in frames for t in f["texts"]]
    assert not [t for t in texts if "NaN" in t or "undefined" in t or "Infinity" in t], texts[:40]
    first = frames[0]["texts"]
    assert first.count("200") == 9 and first.count("600") == 53 and "200 mm" in first, first
    assert any("no reading" in t for t in first) and any("in front of the wall (600 mm)" in t for t in first)
    assert any("SIMULATED" in t for t in frames[5]["texts"]) and not any("SIMULATED" in t for t in first)
    assert any("Waiting for the depth picture" in t for t in frames[4]["texts"])


SCENE_KINDS = {"reagents": "pour"}                       # effects that name their picture something else


def _scenes() -> quickjs.Context:
    c = ctx()
    for f in [LAB / "web" / "scenes.js", *sorted((LAB / "web").glob("scenes-*.js"))]:
        c.eval(f.read_text())
    c.eval((LAB / "tools" / "fakecanvas.js").read_text())
    c.eval("""function drawAll(planJson, secs, scriptSrc, every) {
      var plan = JSON.parse(planJson), eng = LabEngine.create(CATALOG), script = eval('(' + scriptSrc + ')'), out = [];
      eng.load(plan);
      for (var t = 0; t < secs; t += 1 / 30) {
        var O = eng.tick(script(t), t);
        if (Math.round(t * 30) %% every) continue;
        var g = RecordingContext(720, 400), err = null;
        try { LabScenes.draw(g, 720, 400, O, t); } catch (e) { err = String(e && e.stack || e); }
        out.push({t: t, kind: O.scene && O.scene.kind, ops: g.ops.length, err: err,
                  texts: g.ops.filter(function (o) { return o.op === 'text'; }).map(function (o) { return o.text; })});
      }
      return JSON.stringify(out);
    }""".replace("%%", "%"))
    return c


def test_every_effect_has_a_picture_of_the_whole_experiment():
    c = _scenes()
    kinds = set(json.loads(c.eval("JSON.stringify(Object.keys(LabScenes.kinds))")))
    missing = [e["id"] for e in catalog.EFFECTS if SCENE_KINDS.get(e["id"], e["id"]) not in kinds]
    assert not missing, "no drawer in web/scenes*.js for: " + ", ".join(missing)


def test_every_scene_draws_cleanly_while_everything_moves():
    c = _scenes()
    for e in catalog.EFFECTS:
        frames = json.loads(c.eval("drawAll")(json.dumps(one(e["id"])), 8, BUSY, 20))
        assert all(f["kind"] == SCENE_KINDS.get(e["id"], e["id"]) for f in frames), e["id"]
        bad = [f for f in frames if f["err"]]
        assert not bad, (e["id"], bad[0]["t"], bad[0]["err"][:400])
        assert all(f["ops"] > 5 for f in frames), (e["id"], "draws almost nothing")
        texts = [t for f in frames for t in f["texts"]]
        assert not [t for t in texts if "NaN" in t or "undefined" in t or "Infinity" in t], (e["id"], texts[:20])
    for p in presets.PRESETS:
        frames = json.loads(c.eval("drawAll")(json.dumps(server.normalize_plan(p)), 6, BUSY, 30))
        assert not [f for f in frames if f["err"]], p["id"]


def _no_claude(content):
    """Stands in for server._ask on a machine with no Claude credentials (what the SDK raises)."""
    raise TypeError("Could not resolve authentication method")


def _fake_claude(answer: dict, seen: list | None = None):
    """Stands in for server._ask: Claude answers `answer`; the messages it was sent go to `seen`."""
    from types import SimpleNamespace

    async def ask(content):
        if seen is not None:
            seen.append(content)
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps(answer))])
    return ask


def _make(text: str, current=None, ask=_no_claude) -> dict:
    """POST /api/make, without a web server, and never a real (paid) Claude call."""
    import asyncio

    class Req:
        async def json(self):
            return {"text": text, "current": current}
    real = server._ask
    server._ask = ask
    try:
        return json.loads(asyncio.run(server.api_make(Req())).body)
    finally:
        server._ask = real


def test_make_picks_a_built_in_experiment_and_pairs_each_step_with_its_feedback():
    for pid in presets.FEATURED:
        p = presets.BY_ID[pid]
        out = _make("Make me an experiment, today the children learn " + p["keys"][0])
        d = out["design"]
        assert d["title"] == p["title"] and out["plan"]["effects"]
        assert [s["step"] for s in d["steps"]] == server.normalize_plan(p)["steps"]
        for s in d["steps"]:
            assert s["real"] and s["feedback"], (pid, s["step"])
            assert all(f["channel"] in presets.CHANNELS and f["show"] for f in s["feedback"]), pid
    assert "error" in _make("") and "error" in _make("zzzz qqqq")


def test_make_asks_claude_and_shows_its_design_step_by_step():
    """With Claude connected, the Make panel shows Claude's design: one row per step of the plan,
    channels the page cannot show dropped, and a follow-up sends the plan shown now."""
    plan = {k: v for k, v in presets.BY_ID["titration"].items() if k != "id"}
    plan = {**plan, "title": "Titration with a lemon", "design": {
        "goal": "neutralisation", "real_lab": "a burette and a flask", "board_is": "the burette tap",
        "pairs": [{"real": "fill the burette", "feedback": [{"channel": "screen", "show": "the level"},
                                                            {"channel": "smell", "show": "lemon"}]},
                  {"real": "add drops", "feedback": [{"channel": "lights", "show": "the flask colour"}]}]
                 + [{"real": "x", "feedback": []}] * 20}}
    seen = []
    out = _make("titration with lemon juice", ask=_fake_claude(plan, seen))
    assert out["source"] == "claude" and out["plan"]["title"] == "Titration with a lemon" and "notice" not in out
    d = out["design"]
    assert d["goal"] == "neutralisation" and d["real_lab"] and d["board_is"] == "the burette tap"
    assert len(d["steps"]) == len(out["plan"]["steps"])                   # one row per step, the rest dropped
    assert d["steps"][0]["real"] == "fill the burette"
    assert d["steps"][0]["feedback"] == [{"channel": "screen", "show": "the level"}]   # "smell" is no channel
    assert d["hands"]                                                     # from the plan's controls
    _make("make the pink stronger", current=out["plan"], ask=_fake_claude(plan, seen))
    assert "Titration with a lemon" in seen[-1] and "make the pink stronger" in seen[-1]


def test_make_without_claude_shows_the_nearest_built_in_and_says_why():
    out = _make("today they learn titration")
    assert out["source"] == "offline" and out["design"]["title"] == presets.BY_ID["titration"]["title"]
    assert "Claude is not set up" in out["notice"] and "nearest built-in" in out["notice"]
    bad = _make("zzzz qqqq")
    assert "error" in bad and "Claude is not set up" in bad["error"]


def test_every_prediction_names_a_readout_its_experiment_shows():
    assert presets.PREDICT
    for pid, q in presets.PREDICT.items():
        plan = server.normalize_plan(presets.BY_ID[pid])
        assert plan["predict"] == {"ask": q["ask"], "read": q["read"], "unit": q["unit"]}
        reads = [r for f in run(plan, 8)["frames"] for r in f["reads"]]
        assert q["read"] in {r["label"] for r in reads}, (pid, q["read"], sorted({r["label"] for r in reads}))
        # The prediction is written in the readout's own unit (a dimensionless one may carry a note instead).
        units = {r["unit"] for r in reads if r["label"] == q["read"] and isinstance(r["value"], (int, float))}
        assert not q["unit"] or units == {q["unit"]}, (pid, q["unit"], units)


def test_page_predict_first_then_record_trials_in_the_notebook():
    c, pump, load = _page()
    load("motion")
    assert c.eval("els.predict.hidden") is True                       # no question for this one
    load("free_fall")
    assert c.eval("els.predict.hidden") is False and c.eval("els.predAsk.textContent") == presets.PREDICT["free_fall"]["ask"]
    assert c.eval("els.predRecord.disabled") is True                  # nothing to record before a prediction
    c.eval("els.predIn.value = 'abc'; fire('predLock', 'click')")
    assert c.eval("els.predRecord.disabled") is True
    c.eval("els.predIn.value = '250'; fire('predLock', 'click')")
    assert c.eval("els.predRecord.disabled") is False and "250" in c.eval("els.predLocked.textContent")
    c.eval("frames(5); fire('predRecord', 'click')")
    assert c.eval("els.predRows.children.length") == 0                # no fall measured yet
    c.eval("fire('doFall', 'click'); frames(90); fire('predRecord', 'click'); fire('predRecord', 'click')")
    assert c.eval("els.predRows.children.length") == 2 and c.eval("els.predBook.hidden") is False
    row = c.eval("JSON.stringify(els.predRows.children[0].children.map(function (td) { return td.textContent; }))")
    trial, predicted, measured, diff, hands = json.loads(row)
    assert trial == "1" and predicted == "250 ms" and measured.endswith(" ms") and float(measured[:-3]) > 0
    c.eval("fire('predAgain', 'click')")
    assert c.eval("els.predRecord.disabled") is True and c.eval("els.predRows.children.length") == 2


def test_page_roles_rotate_every_turn_and_every_recorded_trial():
    c, pump, load = _page()
    assert c.eval("document.getElementById('roleList').children.length") == 0   # no names, no roles
    c.eval("els.names.value = 'Ama, Kofi，Linh'; fire('names', 'change')")   # a Chinese comma too
    assert c.eval("els.roleList.children.length") == 4
    # The stand-in DOM keeps old children when textContent is cleared: read the four drawn last.
    first = lambda: c.eval("els.roleList.children[els.roleList.children.length - 4].children[0].textContent")
    assert first() == "Ama" and "Ama has the board" in c.eval("els.rolesNow.textContent")
    c.eval("fire('nextTurn', 'click')")
    assert first() == "Kofi"
    # A recorded trial notes who had the board, then the board moves on.
    load("free_fall")
    c.eval("els.predIn.value = '250'; fire('predLock', 'click'); fire('doFall', 'click'); frames(90); fire('predRecord', 'click')")
    hands = c.eval("els.predRows.children[0].children[4].textContent")
    assert hands == "Kofi" and first() == "Linh"
    c.eval("fire('nextTurn', 'click')")
    assert first() == "Ama"                                             # round again


def test_page_projector_mode_toggles():
    c, pump, load = _page()
    c.eval("fire('projector', 'click')")
    assert "projector" in c.eval("els.app.className")
    c.eval("fire('projector', 'click')")
    assert "projector" not in c.eval("els.app.className")


def test_page_make_panel_designs_then_makes():
    c, pump, load = _page()
    c.eval("fire('make', 'click')")
    assert c.eval("els.workshop.hidden") is False
    c.eval("els.text.value = 'today the class learns induction'; fire('go', 'click')")
    pump()
    assert c.eval("els.wsNotice.textContent") == ""
    assert c.eval("els.said.children.length") == 1
    assert c.eval("els.design.children.length") > 4
    assert c.eval("els.ok.disabled") is False and c.eval("els.toBench.hidden") is True
    c.eval("fire('ok', 'click'); frames(5)")
    steps = presets.BY_ID[presets.FEATURED[0]]["steps"]
    assert c.eval("els.build.children.length") == 1 + len(steps)      # a heading row, then one per step
    assert c.eval("els.toBench.hidden") is False
    assert c.eval("els.planBody.children.length") > 3                 # it runs on the bench
    c.eval("fire('toBench', 'click')")
    assert c.eval("els.workshop.hidden") is True


def test_page_make_panel_sends_the_design_shown_and_says_when_claude_was_not_used():
    c, pump, load = _page()
    c.eval("fire('make', 'click')")
    c.eval("RESP['/api/make'].source = 'offline'; RESP['/api/make'].notice = 'Claude is not set up yet.'")
    c.eval("els.text.value = 'induction'; fire('go', 'click')")
    pump()
    assert c.eval("els.wsNotice.textContent") == "Claude is not set up yet."
    assert c.eval("POSTS[0].current") is None
    c.eval("RESP['/api/make'].source = 'claude'; delete RESP['/api/make'].notice")
    c.eval("els.text.value = 'make it faster'; fire('go', 'click')")
    pump()
    assert c.eval("els.wsNotice.textContent") == ""
    assert c.eval("POSTS[1].current.title") == presets.BY_ID[presets.FEATURED[0]]["title"]


# ------------------------------------------------------------------ offline (service worker)

def _sw() -> str:
    return asyncio.run(server.api_sw(None)).body.decode()


def _precache(sw: str) -> list[str]:
    return json.loads(re.search(r"^const PRECACHE = (\[.*\]);$", sw, re.M).group(1))


def _version(sw: str) -> str:
    return re.search(r"^const VERSION = (.*);$", sw, re.M).group(1)


def test_sw_precache_lists_every_web_file_and_every_api_read_the_page_makes():
    listed = set(_precache(_sw()))
    files = {"/" + p.relative_to(LAB / "web").as_posix() for p in (LAB / "web").rglob("*") if p.is_file()}
    assert files <= listed, sorted(files - listed)
    assert {"/", "/api/catalog"} | {"/api/preset/" + p["id"] for p in presets.PRESETS} <= listed
    assert '<script src="offline.js">' in (LAB / "web" / "index.html").read_text()


def test_sw_version_follows_the_contents_of_what_it_caches():
    with tempfile.TemporaryDirectory() as tmp:
        web = Path(tmp) / "web"
        shutil.copytree(LAB / "web", web)
        shutil.copy(LAB / "sw.js", tmp)
        real, server.HERE = server.HERE, Path(tmp)
        try:
            before = _sw()
            assert _sw() == before                              # same files, same worker
            (web / "style.css").write_text((web / "style.css").read_text() + "\n/* x */")
            assert _version(_sw()) != _version(before)
            (web / "new-file.js").write_text("1")
            assert "/new-file.js" in _precache(_sw())           # a new file needs no list edit
        finally:
            server.HERE = real


def test_sw_is_served_from_the_root_so_its_scope_covers_the_page():
    r = asyncio.run(server.api_sw(None))
    assert r.media_type == "text/javascript" and r.headers["cache-control"] == "no-cache"
    paths = [getattr(x, "path", None) for x in server.app.routes]
    assert "/sw.js" in paths and paths.index("/sw.js") < paths.index("")   # before the static mount


# Runs the generated worker in a fake worker scope where the network is down.
SW_HARNESS = """
var LISTEN = {}, STORE = {}, SKIPPED = false;
var self = {location: {href: 'http://lab/sw.js'}, addEventListener: function (t, f) { LISTEN[t] = f; },
            clients: {claim: function () {}}, skipWaiting: function () { SKIPPED = true; }};
function path(u) { return /^http:\\/\\/lab(\\/[^?]*)/.exec(u)[1]; }
function URL(u) { this.pathname = path(u); }
function Request(u) { this.url = 'http://lab' + u; this.method = 'GET'; }
function Response(body, o) { this.body = body; this.status = (o && o.status) || 200; }
var caches = {
  open: function (n) { var c = STORE[n] = STORE[n] || {}; return Promise.resolve({
    addAll: function (rs) { rs.forEach(function (r) { c[path(r.url)] = 'cached ' + path(r.url); }); return Promise.resolve(); },
    match: function (r) { var v = c[path(r.url)]; return Promise.resolve(v === undefined ? undefined : new Response(v)); }}); },
  keys: function () { return Promise.resolve(Object.keys(STORE)); },
  delete: function (n) { delete STORE[n]; return Promise.resolve(true); }
};
function fetch() { return Promise.reject(new Error('offline')); }
function ask(method, p) {
  var out = {}, req = {method: method, url: 'http://lab' + p};
  LISTEN.fetch({request: req, respondWith: function (x) { out.p = x; }});
  return out.p ? Promise.resolve(out.p) : Promise.resolve(null);
}
"""


def _settled(c: quickjs.Context, expr: str):
    c.eval(f"RESULT = undefined; Promise.resolve({expr}).then(function (r) {{ RESULT = r; }})")
    while c.execute_pending_job():
        pass
    return c.eval("RESULT")


def test_sw_runs_the_page_with_no_network_and_says_when_the_internet_is_needed():
    c = quickjs.Context()
    c.eval(SW_HARNESS)
    c.eval(_sw())
    _settled(c, "new Promise(function (ok) { LISTEN.install({waitUntil: ok}); })")
    first = presets.PRESETS[0]["id"]
    for p in ("/app.js", "/", "/api/catalog", "/api/preset/" + first):
        assert _settled(c, f"ask('GET', '{p}').then(function (r) {{ return r && r.body; }})") == "cached " + p
    assert _settled(c, "ask('GET', '/elsewhere')") is None   # not ours: left to the browser
    assert c.eval("SKIPPED") is False                         # installing never takes over a running lesson
    # A teacher's request with no network: an error the Make panel shows, not a silent failure.
    r = _settled(c, "ask('POST', '/api/make').then(function (r) { return r.status + ' ' + r.body; })")
    assert r.startswith("503 ") and "internet" in json.loads(r[4:])["error"].lower()
    c.eval("LISTEN.message({data: {type: 'SKIP_WAITING'}})")
    assert c.eval("SKIPPED") is True


# The page side: registers the worker, shows "ready offline", updates only on the button.
OFFLINE_HARNESS = """
var els = {}, REG = null, POSTED = [], CHANGE = null, RELOADED = 0;
function mk() { return {hidden: true, textContent: '', className: '', _l: {}, addEventListener: function (t, f) { this._l[t] = f; }}; }
var document = {getElementById: function (id) {
  if (IDS.indexOf(id) < 0) throw new Error('index.html has no element #' + id);
  return els[id] = els[id] || mk(); }};
var worker = {state: 'installed', addEventListener: function () {}, postMessage: function (m) { POSTED.push(m.type); }};
var navigator = {onLine: true, serviceWorker: {controller: {}, ready: Promise.resolve({}),
  addEventListener: function (t, f) { CHANGE = f; },
  register: function (url) { REG = {url: url, waiting: null, installing: null, _l: {}, update: function () {},
    addEventListener: function (t, f) { this._l[t] = f; }}; return Promise.resolve(REG); }}};
var window = {addEventListener: function () {}, location: {reload: function () { RELOADED++; }}};
"""


def test_page_shows_ready_offline_and_updates_only_when_the_teacher_presses_the_button():
    ids = re.findall(r'id="([^"]+)"', (LAB / "web" / "index.html").read_text())
    c = quickjs.Context()
    c.eval("var IDS = " + json.dumps(ids))
    c.eval(OFFLINE_HARNESS)
    c.eval((LAB / "web" / "offline.js").read_text())
    while c.execute_pending_job():
        pass
    assert c.eval("REG.url") == "/sw.js"
    assert c.eval("els.offlineState.hidden") is False and "ready offline" in c.eval("els.offlineState.textContent").lower()
    assert c.eval("els.offlineUpdate.hidden") is True
    c.eval("REG.installing = worker; REG._l.updatefound()")   # a new version installed in the background
    assert c.eval("els.offlineUpdate.hidden") is False
    c.eval("CHANGE()")
    assert c.eval("POSTED.length") == 0 and c.eval("RELOADED") == 0    # nothing happens by itself
    c.eval("els.offlineUpdate._l.click()")
    assert c.eval("POSTED.join()") == "SKIP_WAITING" and c.eval("RELOADED") == 0
    c.eval("CHANGE()")                                        # the new worker has taken over
    assert c.eval("RELOADED") == 1


def test_the_three_featured_experiments_carry_pitfalls():
    for pid in presets.FEATURED:
        pit = server.normalize_plan(presets.BY_ID[pid])["pitfalls"]
        assert len(pit) >= 2 and all(len(s) > 40 for s in pit), pid
    assert all(not server.normalize_plan(p)["pitfalls"] for p in presets.PRESETS if p["id"] not in presets.FEATURED)


def test_rotation_every_group_measures_once_and_no_more_than_the_boards():
    c = quickjs.Context()
    c.eval((LAB / "web" / "classroom.js").read_text())
    for groups, boards in [(1, 1), (5, 2), (7, 3), (3, 8), (6, 3)]:
        rounds = json.loads(c.eval(f"JSON.stringify(LabClassroom.rotation(Array.from({{length: {groups}}}, (_, i) => 'g' + i), "
                                   f"Array.from({{length: {boards}}}, (_, i) => 'b' + i)))"))
        assert len(rounds) == -(-groups // boards), (groups, boards)
        for r in rounds:
            used = [s["board"] for s in r["slots"] if s["board"]]
            assert 1 <= len(used) <= boards and len(set(used)) == len(used), (groups, boards, r["round"])
        for g in range(groups):
            assert sum(r["slots"][g]["board"] is not None for r in rounds) == 1, (groups, boards, g)
    assert c.eval("JSON.stringify(LabClassroom.rotation([], ['b']))") == "[]"
    assert c.eval("LabClassroom.groupCount(23, 4)") == 6 and c.eval("LabClassroom.groupCount(0, 4)") == 0 \
        and c.eval("LabClassroom.groupCount(8, 0)") == 0


def test_sheet_headings_say_what_the_text_is_and_the_blank_says_where_the_number_comes_from():
    c, pump, load = _page()
    load("titration")
    c.eval("frames(3)")
    sheet = c.eval("allText(els.sheet)")
    plan = presets.BY_ID["titration"]
    assert "What to look for" not in sheet and "What you need" not in sheet      # neither heading fits its text
    assert "Real or simulated" in sheet and sheet.index("Real or simulated") < sheet.index(plan["honesty"][:30])
    assert "Setting up the board" in sheet and sheet.index("Setting up the board") < sheet.index(plan["setup"][0])
    assert "The page shows (mL)" in sheet and "The board measured" not in sheet   # a simulated readout
    for pid in presets.PREDICT:                       # the wording follows the readout's own kind
        load(pid)
        c.eval("frames(3)")
        kind = kinds_seen(presets.BY_ID[pid], 5)[presets.PREDICT[pid]["read"]].pop()   # the engine's own tag
        sheet = c.eval("allText(els.sheet)")
        # never claims more than the engine's tag: the board only for measured and calculated numbers
        assert "The board measured" not in sheet or kind in ("measured", "calculated"), pid
        assert "The page shows" not in sheet or kind not in ("measured", "calculated"), pid


def test_page_prints_a_sheet_with_pitfalls_the_prediction_and_the_rotation():
    c, pump, load = _page()
    load("induction")
    assert c.eval("els.print.disabled") is False
    for s in presets.BY_ID["induction"]["pitfalls"]:
        assert s in c.eval("allText(els.planBody)") and s in c.eval("allText(els.sheet)")
    load("pendulum")
    sheet = c.eval("allText(els.sheet)")
    q = presets.PREDICT["pendulum"]
    assert presets.BY_ID["pendulum"]["title"] in sheet and q["ask"] in sheet and "______" in sheet
    assert "Who measures when" not in sheet                          # no rotation until the teacher gives numbers
    c.eval("els.rChildren.value = '23'; els.rSize.value = '4'; els.rBoards.value = '2'; els.rMinutes.value = '5';"
           "fire('rChildren', 'input')")
    assert "6 groups, 2 boards: 3 rounds, about 15 minutes" in c.eval("allText(els.rotation)")
    assert "Who measures when" in c.eval("allText(els.sheet)") and "Group 6" in c.eval("allText(els.sheet)")
    c.eval("els.rBoards.value = ''; fire('rBoards', 'input')")
    assert c.eval("allText(els.rotation).trim()") == "" and "Who measures when" not in c.eval("allText(els.sheet)")
    c.eval("fire('print', 'click')")
    assert c.eval("PRINTS") == 1


def _swing(period: float, extra: str = "", dev: str = "t") -> str:
    return ("function (t) { var u = t; %s return {az: 1, gx: 70 * Math.sin(2 * Math.PI * u / %s), presses: [0, 0, 0], dev: %s}; }"
            % (extra, period, dev))


def test_period_is_a_mean_with_a_spread_and_waits_for_one():
    f = run(one("pendulum", length_cm=50), 14, _swing(1.42))["frames"]
    period = lambda x: next(r for r in x["reads"] if r["label"] == "Period T")
    # Two cycles are not enough to tell a spread: no number yet.
    assert all(not isinstance(period(x)["value"], float) for x in f if x["t"] < 3.5)
    r = period(f[-1])
    assert abs(r["value"] - 1.42) < 0.02 and 0 < r["err"] < 0.05
    decimals = len(f"{r['err']:.10f}".rstrip("0").split(".")[1])
    assert r["err"] == float(f"{r['err']:.1g}") and r["digits"] == decimals
    g = next(x for x in f[-1]["reads"] if x["label"].startswith("g = "))
    assert abs(g["err"] / g["value"] - 2 * r["err"] / r["value"]) < 0.4 * g["err"] / g["value"]    # carried through T^-2
    assert r["kind"] == "measured" and g["kind"] == "calculated"


def test_one_odd_cycle_does_not_drag_the_period():
    # The swing stalls for 0.7 s once, so one cycle is far longer than the rest.
    bounce = "function (t) { var u = t > 5 ? t - 0.7 : t; return {az: 1 + 0.3 * Math.sin(2 * Math.PI * u / 1.42), presses: [0, 0, 0]}; }"
    for effect, params, sig in (("pendulum", {"length_cm": 50}, _swing(1.42, "if (t > 5) u = t - 0.7;")),
                                ("oscillation", {}, bounce)):
        f = run(one(effect, **params), 11, sig)["frames"]
        assert abs(val(f[-1], "Period T") - 1.42) < 0.03, (effect, val(f[-1], "Period T"))


def test_periods_run_on_the_boards_clock_when_it_sends_one():
    # The board's clock runs 5 % fast against the page's: the period is the board's.
    f = run(one("pendulum", length_cm=50), 14, _swing(1.42, dev="t * 1.05"))["frames"]
    assert abs(val(f[-1], "Period T") - 1.42 * 1.05) < 0.02
    f = run(one("pendulum", length_cm=50), 14, _swing(1.42))["frames"]
    assert abs(val(f[-1], "Period T") - 1.42) < 0.02


def test_the_motion_sensor_s_scale_ends_at_its_limits_and_says_so():
    one_g = lambda az: "function (t) { return {az: %s, presses: [0, 0, 0]}; }" % az
    for effect, label in (("free_fall", "Total acceleration"), ("impact", "Acceleration now")):
        ok = val(run(one(effect), 1, one_g(1.9))["frames"][-1], label)
        assert isinstance(ok, float) and abs(ok - 1.9) < 1e-9
        for az in (2, 3.5):                              # at the rail, and far beyond what the sensor can say
            clipped = val(run(one(effect), 1, one_g(az))["frames"][-1], label)
            assert isinstance(clipped, str) and "clipped" in clipped, (effect, az, clipped)
    knock = "function (t) { return {az: t > 0.5 && t < 0.6 ? 2 : 1, presses: [0, 0, 0]}; }"
    f = run(one("impact"), 2, knock)["frames"]
    assert "clipped" in val(f[-1], "Last impact peak") and val(f[-1], "Impact force F = ma") is None
    f = run(one("seismograph"), 2, one_g(2))["frames"]
    assert "clipped" in val(f[-1], "Vibration")
    spin = lambda dps: "function (t) { return {az: 1, gz: %s, presses: [0, 0, 0]}; }" % dps
    assert isinstance(val(run(one("centripetal"), 1, spin(200))["frames"][-1], "Spin"), float)
    assert "clipped" in val(run(one("centripetal"), 1, spin(250))["frames"][-1], "Spin")
    assert "clipped" in val(run(one("centripetal"), 1, spin(900))["frames"][-1], "Spin")


def _board_page():
    c, pump, load = _page()
    c.eval("fire('connect', 'click')")
    pump()
    clock = {"ms": 1000}

    def line(dist, ms=None, n=14):
        value = [dist, 0, 0, 1, 0, 0, 0, 7, 0, 0, 0, 0, 0, clock["ms"] if ms is None else ms][:n]
        return json.dumps({"type": "event", "payload": {"event_type": "sensor", "key": "s", "value": value}}) + "\n"

    def send(text, wait_ms=0):
        c.eval("T += %d" % wait_ms)
        c.eval("feed(%s)" % json.dumps(text))
        pump()

    def live(dist, gap=33):                              # a line that arrived as the board sent it
        clock["ms"] += gap
        send(line(dist), gap)
        c.eval("frames(1)")                              # (one frame is 33 ms)
        pump()
    return c, pump, line, send, live, clock


def test_the_backlog_replayed_on_connect_is_not_fed_to_the_engine():
    c, pump, line, send, live, clock = _board_page()
    burst = ""
    for i in range(40):                                  # buffered lines, all in one read
        clock["ms"] += 33
        burst += line(111)
    send(burst)
    c.eval("frames(1)")
    pump()
    assert c.eval("els.oDist.textContent") != "111 mm"   # none of it was used
    live(222)
    live(222)
    assert c.eval("els.oDist.textContent") == "222 mm"
    assert c.eval("els.boardState.textContent") == "Board connected"


def test_a_silent_board_is_not_read_as_live_and_comes_back_when_it_speaks():
    c, pump, line, send, live, clock = _board_page()
    for _ in range(12):
        live(222)
    assert c.eval("els.boardState.textContent") == "Board connected"
    c.eval("frames(3)")                                  # a few frames: still ordinary
    assert c.eval("els.boardState.textContent") == "Board connected"
    c.eval("frames(60)")                                 # two seconds of nothing
    assert c.eval("els.boardState.textContent") == "Board silent"
    assert "silent" in c.eval("els.notice.textContent").lower()
    assert c.eval("els.sensorMode.textContent").startswith("(simulated")     # the old reading is not used as live
    live(333, gap=2000)
    live(333)
    assert c.eval("els.boardState.textContent") == "Board connected" and c.eval("els.oDist.textContent") == "333 mm"


def test_the_boards_clock_going_backwards_is_a_reconnect_and_a_wrap_is_not():
    c, pump, line, send, live, clock = _board_page()
    for _ in range(12):
        live(222)
    clock["ms"] = 50                                     # the board restarted
    send(line(777), 33)
    c.eval("frames(1)")
    pump()
    assert c.eval("els.oDist.textContent") != "777 mm"   # starts over: this line only sets the clock
    live(777)
    assert c.eval("els.oDist.textContent") == "777 mm"
    clock["ms"] = 2 ** 32 - 20                           # 32-bit millis() about to wrap
    send(line(444), 33)
    live(444)
    clock["ms"] = 40                                     # ... and wrapped: 60 ms later, still the same run
    send(line(555), 60)
    c.eval("frames(1)")
    pump()
    assert c.eval("els.oDist.textContent") == "555 mm"


def test_a_board_without_a_clock_is_told_to_flash_again():
    c, pump, line, send, live, clock = _board_page()
    send(line(222, n=13), 33)
    c.eval("frames(1)")
    pump()
    assert "firmware" in c.eval("els.notice.textContent") and c.eval("els.oDist.textContent") != "222 mm"

# ---- LEDs: scales are published ranges or definitions, not the session's own largest value (physics.md 14).
def lit(frame: dict) -> int:
    """How many of the nine LEDs are on at full strength (the bar's whole segments)."""
    return sum(1 for px in frame["grid"] if max(px) >= 254)


def level(frame: dict, i: int) -> int:
    return max(frame["grid"][i])


def test_motion_bar_runs_over_the_sensor_s_whole_range_and_colours_by_direction():
    # 4 m is the sensor's published range (engine DIST_MAX_MM); the old bar ended at 1.5 m and was empty beyond.
    f = run(one("motion_graph"), 1, STILL % (3000, 0, 0))["frames"][-1]
    assert lit(f) == 2 and level(f, 8) > 0 and level(f, 3) == 0               # 1 - 3000/4000 = 0.25 of 9 LEDs
    f = run(one("motion_graph"), 1, STILL % (1000, 0, 0))["frames"][-1]
    assert lit(f) == 6                                                         # 0.75 of 9, not 0.33
    # Colour by direction: nearer is blue (as in the Doppler picture), farther is red, still is neither.
    coming = run(one("motion_graph"), 3, "function (t) { return {az: 1, dist: 3000 - 500 * t, presses: [0, 0, 0]}; }")["frames"][-1]
    going = run(one("motion_graph"), 3, "function (t) { return {az: 1, dist: 1000 + 500 * t, presses: [0, 0, 0]}; }")["frames"][-1]
    still = run(one("motion_graph"), 1, STILL % (2000, 0, 0))["frames"][-1]
    b, a, s = coming["grid"][6], going["grid"][6], still["grid"][6]
    assert b[2] > b[0] and a[0] > a[2] and a != b and s != a and s != b


def test_doppler_grid_colour_uses_the_engine_s_own_speed_limit():
    # The engine clamps the speed at 150 m/s; the colour now reaches full at that limit, not at 60.
    # 0.5 m/s toward the wall, exaggerated 150 times = 75 m/s: halfway.
    r = run(one("doppler", base_hz=440, exaggeration=150), 3, "function (t) { return {az: 1, dist: 3000 - 500 * t, presses: [0, 0, 0]}; }")
    px = r["frames"][-1]["grid"][0]
    want = [(120 + (40 - 120) * 0.5) * 0.8, (120 + (80 - 120) * 0.5) * 0.8, (120 + (255 - 120) * 0.5) * 0.8]
    assert all(abs(x - w) < 4 for x, w in zip(px, want)), (px, want)


def test_circular_centre_cell_is_a_over_the_gyro_s_own_limit_and_red_when_clipped():
    # a_lim = (250 deg/s in rad/s)^2 * r: the largest centripetal acceleration the gyroscope can show at this radius.
    spin = "function (t) { return {az: 1, gz: %s, presses: [0, 0, 0]}; }"
    w = 100 * math.pi / 180
    f = run(one("centripetal", radius_cm=50), 1, spin % 100)["frames"][-1]
    a_lim = (250 * math.pi / 180) ** 2 * 0.5
    assert abs(f["grid"][4][0] - 255 * w * w * 0.5 / a_lim) < 1.5 and f["grid"][4][0] == f["grid"][4][1]   # white, not /20
    f = run(one("centripetal", radius_cm=50), 1, spin % 300)["frames"][-1]                                # past the rail
    assert f["grid"][4][0] == 255 and f["grid"][4][1] == 0 and f["grid"][4][2] == 0


def test_slope_angle_bar_is_the_angle_over_90_and_after_a_record_over_the_recorded_angle():
    tilted = TILTED % (math.sin(math.radians(45)), math.cos(math.radians(45)))
    f = run(one("inclinometer"), 1, tilted)["frames"][-1]
    assert lit(f) == 4 and level(f, 3) > 0 and level(f, 0) == 0               # 45 / 90 of 9 LEDs; the old /60 gave 6
    # Record at 30 degrees (button 1 pressed once), then tilt back to 15: half the recorded angle.
    two = ("function (t) { var a = (t < 1 ? 30 : 15) * Math.PI / 180;"
           " return {ax: Math.sin(a), az: Math.cos(a), presses: [t > 0.5 ? 1 : 0, 0, 0]}; }")
    r = run(one("inclinometer", record_button=1), 3, two)["frames"]
    assert lit(at(r, 0.4)) == 3 and lit(r[-1]) == 4                            # 30/90 then 15/30 of 9 LEDs
    assert r[-1]["btn"][0] is not None                                         # the record button is lit


def test_seismograph_bar_is_logarithmic_between_the_sensor_s_step_and_its_rail():
    # 0.001 g is the telemetry step and 2 g the rail (engine IMU): a 0.04 g shake sits at ln(40)/ln(2000).
    f = run(one("seismograph", threshold_g=0.05), 1, "function (t) { return {az: 1.04, presses: [0, 0, 0]}; }")["frames"][-1]
    k = math.log(0.04 / 0.001) / math.log(2 / 0.001)
    assert lit(f) == int(k * 9) == 4                                           # the old 3 x threshold scale gave 2
    assert val(f, "Bar scale (log)") == "0.001 g to 2 g"


def test_states_leds_are_a_thermometer_with_the_melting_and_boiling_points_on_it():
    # The knob runs 0..20 clicks (RANGES.knob): the bar spans start_c .. start_c + 20 steps, -20 .. 180 here.
    def at_knob(k):
        return run(one("state_of_matter", start_c=-20, step_c=10, melt_c=0, boil_c=100), 1, STILL % (300, k, 0))["frames"][-1]
    cold, warm, hot = at_knob(0), at_knob(12), at_knob(20)
    assert sum(1 for px in cold["grid"] if max(px) > 0) == 1                   # only the bulb
    assert sum(1 for px in warm["grid"] if max(px) > 0) == 6                   # 100 C is 0.6 of the scale: 5.4 LEDs
    assert sum(1 for px in hot["grid"] if max(px) > 0) == 9
    assert warm["grid"][0] == [0, 0, 0] and warm["grid"][3] != [0, 0, 0]


def test_specific_heat_columns_are_bars_on_one_shared_scale_and_the_heater_button_lights():
    # Water stops at 100 C and oil is allowed 300: the shared scale is start .. 300, so the water column stops short.
    kw = dict(mass_g=10, power_w=2000, start_c=20)
    script = "function (t) { return {az: 1, presses: [t < 0.2 ? 0 : 1, 0, 0]}; }"            # button 1 toggles the heaters on
    f = run(bare("specific_heat", "toggle:1", **kw), 8, script)["frames"][-1]
    water, oil = [f["grid"][i] for i in (6, 3, 0)], [f["grid"][i + 2] for i in (6, 3, 0)]
    assert max(water[0]) > 0 and max(water[1]) == 0 and max(water[2]) == 0     # (100-20)/280 of 3 cells: the bottom one
    assert all(max(px) > 0 for px in oil)                                     # oil has reached its top: the whole column
    assert f["btn"][0] is not None                                            # button 1 shows the heaters are on
    off = run(bare("specific_heat", "toggle:1", **kw), 1, STILL % (300, 0, 0))["frames"][-1]
    assert off["btn"][0] is None


def test_pendulum_position_follows_the_swing_over_root_two_times_its_rms():
    # A sinusoid peaks at sqrt(2) times its rms (published); the bob sits at 1 + s / (sqrt(2) amp) of the 3 columns.
    # At s = A/2 that is column 1.5: columns 1 and 2 share it. The old three-way split lit only column 2.
    swing = "function (t) { return {az: 1, gx: 100 * Math.sin(2 * Math.PI * 2.5 * t), presses: [0, 0, 0]}; }"
    f = run(one("pendulum", length_cm=50), 30, swing)["frames"]
    x = f[13 + 12 * 60]                                                       # frame 1 + 12 m: s = A/2, rising
    assert abs(x["t"] * 30 % 12 - 1) < 1e-6
    mid, right = [x["grid"][i * 3 + 1][0] for i in range(3)], [x["grid"][i * 3 + 2][0] for i in range(3)]
    assert min(mid) > 40 and abs(mid[0] - right[0]) < 0.2 * right[0]


def test_geiger_flashes_one_pixel_per_count_not_the_whole_grid():
    r = run(one("geiger", strength=3, background=0), 10, STILL % (100, 0, 0))
    counts = [sum(1 for px in x["grid"] if max(px) > 0) for x in r["frames"]]
    assert max(counts) >= 1 and max(counts) < 9


def test_resonance_grid_is_a_bar_of_the_amplitude():
    kw = dict(natural_hz=440, start_hz=300, hz_per_click=10, q=8)
    far = run(one("resonance", **kw), 1, STILL % (300, 0, 0))["frames"][-1]       # 300 Hz, well off 440
    on = run(one("resonance", **kw), 1, STILL % (300, 14, 0))["frames"][-1]       # 440 Hz: amplitude 1
    assert lit(on) == 9 and far["grid"][0] == [0, 0, 0]                          # the old fill never went fully dark


def test_pitch_ring_carries_the_note_and_the_grid_is_left_to_the_loudness_bar():
    f = run(one("tone_generator", base_hz=220, step="semitone"), 1, STILL % (300, 3, 0))["frames"][-1]
    assert f["ring"] is not None and max(f["ring"]) - min(f["ring"]) > 100          # a colour on the ring
    assert all(px == [0, 0, 0] for px in f["grid"])                                # the note's hue is no longer on the grid
    both = {"effects": [{"effect": "tone_generator", "gate": "always", "params": {}},
                        {"effect": "sound_meter", "gate": "always", "params": {"threshold": 70}}], "reagents": [], "reactions": []}
    g = run(both, 1, "function (t) { return {az: 1, mic: 0.5, knob: 3, presses: [0, 0, 0]}; }")["frames"][-1]
    assert g["grid"][:3] == [[0, 0, 0]] * 3 and all(max(px) > 0 for px in g["grid"][6:])      # only the microphone's bar: no hue fill over the top


def test_lever_ring_is_green_when_balanced_and_amber_otherwise():
    # Equal arms (20 cm each: the knob adds 10 cm, so click it back): one weight each side balances.
    base = dict(left_arm_cm=20, right_arm_cm=20, cm_per_click=5, weight_n=0.5)
    both = "function (t) { return {az: 1, presses: [t > 0.5 ? 1 : 0, t > 1 ? 1 : 0, 0]}; }"
    one_side = "function (t) { return {az: 1, presses: [t > 0.5 ? 1 : 0, 0, 0]}; }"
    g = run(one("lever", **base), 2, both)["frames"][-1]["ring"]
    a = run(one("lever", **base), 2, one_side)["frames"][-1]["ring"]
    assert g[1] > g[0] and g[1] > g[2]                                           # green
    assert a[0] > a[2] and a[1] > a[2] and a[0] > a[1] * 0.9                     # amber


def test_lens_ring_is_green_only_while_the_image_is_sharp():
    sharp = run(one("lens", screen_cm=45), 1, STILL % (150, 0, 0))["frames"][-1]["ring"]      # u = 15: sharp
    blur = run(one("lens", screen_cm=45), 1, STILL % (200, 0, 0))["frames"][-1]["ring"]       # u = 20: blurred
    assert sharp is not None and sharp[1] > sharp[0] and sharp[1] > sharp[2]
    assert blur is not None and max(blur) == 0


def test_electromagnet_button_2_is_lit_only_while_there_are_turns_to_take_off():
    r = run(bare("electromagnet", start_turns=10), 3, "function (t) { return {az: 1, presses: [0, t > 1 ? 1 : 0, 0]}; }")["frames"]
    assert r[0]["btn"][1] is not None and max(r[0]["btn"][1]) > 0              # 10 turns: lit
    assert r[-1]["btn"][1] is None or max(r[-1]["btn"][1]) == 0                # 0 turns: dark


def test_free_fall_bar_shows_the_height_on_the_sensor_s_4_m():
    # Falls for 0.45 s: h = g t^2 / 2 = 0.99 m = 0.25 of 4 m: two and a bit LEDs of the bar over the dim ready colour.
    drop = "function (t) { return {az: t < 0.5 ? 0 : 1, presses: [0, 0, 0]}; }"
    f = run(one("free_fall"), 2, drop)["frames"][-1]
    assert level(f, 6) > 3 * level(f, 0) and level(f, 0) > 0
    assert val(f, "Bar full scale") == 4


def test_projectile_ring_is_the_speed_over_the_knob_s_whole_range():
    kw = dict(angle_source="tilt", start_speed=5, speed_per_click=1, fire_button=1, g=9.8)
    lo = run(bare("projectile", **kw), 1, STILL % (300, 0, 0))["frames"][-1]["ring"]
    hi = run(bare("projectile", **kw), 1, STILL % (300, 10, 0))["frames"][-1]["ring"]
    assert lo is not None and abs(lo[0] - 255 * 5 / 25) < 1.5 and abs(hi[0] - 255 * 15 / 25) < 1.5   # v / (5 + 20 clicks)


def test_newton2_ring_is_the_force_over_the_knob_s_whole_range():
    kw = dict(start_force_n=1, force_per_click=0.5)
    lo = run(bare("newton2", **kw), 1, STILL % (300, 0, 0))["frames"][-1]["ring"]
    hi = run(bare("newton2", **kw), 1, STILL % (300, 10, 0))["frames"][-1]["ring"]
    assert lo is not None and abs(lo[1] - 255 * 1 / 11) < 1.5 and abs(hi[1] - 255 * 6 / 11) < 1.5   # F / (1 + 20 clicks x 0.5), green ring


def test_collision_holds_the_last_peak_as_a_bar_and_does_not_buzz():
    hit = "function (t) { return {az: (t > 0.5 && t < 0.6) ? 1.8 : 1, presses: [0, 0, 0]}; }"
    r = run(one("impact", mass_kg=0.2), 5, hit)
    assert r["maxVib"] == 0                                                    # the motor shakes the sensor it is measuring
    f = r["frames"][-1]
    assert lit(f) == 3 and level(f, 3) > 0                                    # 0.8 g of 2 g = 3.6 LEDs, still there 4 s later


def test_slope_wall_hit_buzz_follows_the_speed_over_the_model_s_top_speed():
    # The ball's speed approaches 14 / (3 friction) (the model's own limit): a harder hit buzzes harder.
    def vib(deg):
        s = "function (t) { var a = %d * Math.PI / 180; return {ay: Math.sin(a), az: Math.cos(a), presses: [0, 0, 0]}; }" % deg
        return run(one("tilt_ball", friction=0.3), 4, s)["maxVib"]
    assert 0 < vib(20) < vib(60) < 1


def test_spring_mass_button_blinks_once_a_cycle():
    bounce = "function (t) { return {az: 1 + 0.4 * Math.sin(2 * Math.PI * t / 0.6), presses: [0, 0, 0]}; }"
    r = run(bare("oscillation", mass_kg=0.15), 10, bounce)["frames"]
    on = [f for f in r if f["btn"][0] is not None]
    assert 0 < len(on) < len(r) / 2


def test_buoyancy_ring_is_green_while_the_block_floats():
    lower = "function (t) { return {az: 1, dist: 350 - 20 * t, presses: [0, 0, 0]}; }"
    f = run(one("buoyancy", block_weight_n=1), 10, lower)["frames"]
    g = at(f, 8)["ring"]
    assert g is not None and g[1] > g[0] and g[1] > g[2]
    assert at(f, 1)["ring"] is None or max(at(f, 1)["ring"]) < max(g)


def test_reaction_button_light_is_red_while_waiting_and_green_at_go():
    r = run(bare("reaction_time"), 8, "function (t) { return {az: 1, presses: [t > 0.5 ? 1 : 0, 0, 0]}; }")["frames"]
    cols = [f["btn"][0] for f in r]
    assert any(c[0] > c[1] for c in cols) and any(c[1] > c[0] for c in cols)


def test_text_for_the_board_keeps_plus_minus_apart_from_the_number():
    c, pump, load = _page()
    c.eval("fire('connect', 'click')")
    pump()
    load("spring_mass")
    toks = []
    for i in range(400):
        t = 5000 + 33 * (i + 1)
        az = 1 + 0.4 * math.sin(2 * math.pi * (i * 0.033) / 0.6)
        line = {"type": "event", "payload": {"event_type": "sensor", "key": "s", "value": [300, 0, 0, az, 0, 0, 0, 7, 0, 0, 0, 0, 0, t]}}
        c.eval("feed(%s)" % json.dumps(json.dumps(line) + "\n"))
        pump()
        c.eval("frames(1)")
        pump()
    for line in json.loads(c.eval("JSON.stringify(SENT)")):
        toks += json.loads(line)["value"].split(";")
    big = [t for t in toks if t.startswith("d") and "Period" in t]
    assert big and any(" +- " in t for t in big), big[-1:]


def test_the_page_sends_the_speaker_volume_with_a_tone_and_restores_it_for_beeps():
    c, pump, load = _page()
    c.eval("fire('connect', 'click')")
    pump()
    load("resonance")
    n = [0]

    def step(knob):
        n[0] += 1
        line = {"type": "event", "payload": {"event_type": "sensor", "key": "s", "value": [300, 0, 0, 1, 0, 0, 0, knob, 0, 0, 0, 0, 0, 5000 + 33 * n[0]]}}
        c.eval("feed(%s)" % json.dumps(json.dumps(line) + "\n"))
        pump()
        c.eval("frames(1)")
        pump()

    def volumes():
        out = []
        for line in json.loads(c.eval("JSON.stringify(SENT)")):
            out += [float(t[1:]) for t in json.loads(line)["value"].split(";") if t.startswith("v")]
        return out
    for _ in range(30):
        step(0)                                           # far from resonance: a quiet tone
    quiet = volumes()
    for _ in range(30):
        step(14)                                          # on resonance: the loudest the effect asks for
    loud = volumes()
    assert quiet and loud[-1] > quiet[0] and max(loud) <= 0.4          # never above the speaker's safe default


# ---- tools/board_rate.py: measuring the board's real rate from a recording

def _rate_tool():
    sys.path.insert(0, str(LAB / "tools"))
    import board_rate
    return board_rate


def _s_line(ms, dist=100, seq=None):
    v = [dist, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, ms % 2 ** 32]
    pk = {"type": "event", "payload": {"event_type": "sensor", "key": "s", "value": v}}
    return {"host_t": 0.0, "seq": seq, "packet": pk}


def _write_recording(rows):
    d = Path(tempfile.mkdtemp())
    path = d / "rec.ndjson"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


def _check_s(rows):
    br = _rate_tool()
    reports, _ = br.check(_write_recording(rows))
    return {r["stream"]: r for r in reports}["s"]


def _steady(n=300, step=33, start=1000, varying=True):
    return [_s_line(start + i * step, dist=100 + (i if varying else 0), seq=i) for i in range(n)]


def test_rate_tool_measures_a_known_rate_with_an_interval_around_it():
    r = _check_s(_steady(step=50))                      # 20 Hz exactly
    lo, hi = r["rate_ci95_hz"]
    assert abs(r["rate_hz"] - 20) < 1e-9 and lo <= 20 <= hi
    assert r["gaps"] == 0 and r["lines_lost"] == 0 and r["duplicates"] == 0
    assert r["interval_median_ms"] == 50 and r["jitter_ms"] == 0


def test_rate_tool_finds_a_gap_and_counts_the_lines_lost():
    rows = _steady(step=33, n=200)
    rows = rows[:100] + [_s_line(r["packet"]["payload"]["value"][13] + 4 * 33) for r in rows[100:]]  # 4 lost
    r = _check_s(rows)
    assert r["gaps"] == 1 and r["lines_lost"] == 4, r


def test_rate_tool_survives_the_32_bit_clock_wrapping():
    rows = [_s_line(2 ** 32 - 500 + i * 33, seq=i) for i in range(40)]   # wraps mid-run
    r = _check_s(rows)
    assert r["clock_resets"] == 0 and r["gaps"] == 0 and abs(r["rate_hz"] - 1000 / 33) < 1e-6, r


def test_rate_tool_counts_duplicated_lines_and_a_board_restart():
    rows = _steady(n=100)
    rows = rows[:50] + [rows[49]] * 3 + rows[50:]       # the same line three more times
    r = _check_s(rows)
    assert r["duplicates"] == 3 and r["gaps"] == 0 and r["lines_lost"] == 0, r
    restart = _steady(n=50) + _steady(n=50, start=10)   # clock goes back to ~0
    assert _check_s(restart)["clock_resets"] == 1


def test_rate_tool_tells_the_sensors_update_rate_from_the_telemetry_rate():
    rows = [_s_line(1000 + i * 33, dist=100 + i // 3, seq=i) for i in range(300)]   # new value every 3rd line
    r = _check_s(rows)
    assert abs(r["value_changed_share"] - 1 / 3) < 0.01
    assert abs(r["value_changes_per_s"] - (1000 / 33) / 3) < 0.5


def test_rate_tool_on_the_recorded_fixture_is_honest_about_host_timing():
    br = _rate_tool()
    reports, bad = br.check(LAB / "tests" / "fixtures" / "2026-12-04-distance-min-static.ndjson")
    (r,) = reports
    assert bad == 0 and r["lines"] == 189 and "host arrival" in r["clock"]
    assert r["seq_missing"] == 0 and r["duplicates"] == 0
    assert 9 < r["rate_hz"] < 10                        # 188 intervals over 19.5 s of arrival time
    assert r["gaps"] is None and "bursts" in r["note"]  # arrival is batched: no per-line verdict


def test_rate_tool_record_wraps_packets_and_skips_noise():
    import io
    br = _rate_tool()
    lines = [json.dumps(_s_line(1000)["packet"]), "boot banner", "", json.dumps(_s_line(1033)["packet"])]
    out = io.StringIO()
    kept, skipped = br.record(lines, out, seconds=10)
    assert (kept, skipped) == (2, 1)
    assert [json.loads(x)["seq"] for x in out.getvalue().splitlines()] == [1, 2]


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok  ", name)
            except Skip as e:
                print("skip", name, "(%s)" % e)
            except AssertionError as e:
                failed += 1
                print("FAIL", name, e)
    sys.exit(1 if failed else 0)
