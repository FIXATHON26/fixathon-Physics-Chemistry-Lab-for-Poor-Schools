"""Render what the page would draw to a PNG, with no browser.

    python tools/preview.py flame_test out.png                 # a built-in experiment, 4 s in
    python tools/preview.py lever out.png --t 8 --script "function (t) { return {az: 1, knob: 2, presses: [2, 4, 0]}; }"
    python tools/preview.py effect:spring out.png --param rest_mm=200

Runs web/engine.js and web/scenes*.js in an embedded JS interpreter (pip install
quickjs) with tools/fakecanvas.js as the canvas, then replays the recorded drawing
with Pillow (pip install pillow). `--script` is a JS function of time giving the raw
sensor inputs, as in tests/test_lab.py: {dist (mm), ax, ay, az (g), gx, gy, gz (deg/s),
knob, mic, down: [b1, b2, knob], presses: [n1, n2, n3]}.

A preview, not a browser: gradients are flat, fonts differ, clipping and dashes are
ignored. It shows layout, colour and whether the physics on screen is right.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

import quickjs
from PIL import Image, ImageColor, ImageDraw, ImageFont

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

import catalog  # noqa: E402
import presets  # noqa: E402
import server  # noqa: E402

W, H, SS = 720, 400, 2          # logical size of the page's canvas; supersampling
STILL = "function (t) { return {dist: 300, az: 1, knob: 0, presses: [0, 0, 0], down: [false, false, false]}; }"

DRIVER = """
function preview(planJson, secs, scriptSrc) {
  var plan = JSON.parse(planJson), eng = LabEngine.create(CATALOG), script = eval('(' + scriptSrc + ')'), O = null;
  eng.load(plan);
  for (var t = 0; t <= secs; t += 1 / 30) O = eng.tick(script(t), t);
  var g = RecordingContext(%d, %d);
  LabScenes.draw(g, %d, %d, O, secs);
  return JSON.stringify({ops: g.ops, scene: O.scene, lcd: O.lcd, msg: O.msg, errors: O.errors,
                         reads: O.reads.map(function (r) { return r.label + ': ' + (typeof r.value === 'number' ? r.value.toFixed(r.digits) : r.value) + ' ' + r.unit; })});
}
""" % (W, H, W, H)


def context() -> quickjs.Context:
    c = quickjs.Context()
    c.eval((LAB / "web" / "engine.js").read_text())
    for f in [LAB / "web" / "scenes.js", *sorted((LAB / "web").glob("scenes-*.js"))]:
        c.eval(f.read_text())
    c.eval((LAB / "tools" / "fakecanvas.js").read_text())
    c.eval("var CATALOG = " + json.dumps(catalog.CATALOG))
    c.eval(DRIVER)
    return c


def _rgba(color: str, alpha: float) -> tuple[int, int, int, int]:
    s = re.sub(r"\d+\.\d+(?=\s*[,)])", lambda m: m.group(0), color.strip())
    m = re.fullmatch(r"rgba?\(([^)]+)\)", s)
    if m:
        parts = [p.strip() for p in m.group(1).split(",")]
        r, g, b = (int(round(float(p))) for p in parts[:3])
        a = float(parts[3]) if len(parts) > 3 else 1.0
    else:
        try:
            got = ImageColor.getrgb(s)
        except ValueError:
            got = (255, 0, 255)                       # unknown colour: loud, so it is noticed
        r, g, b = got[:3]
        a = got[3] / 255 if len(got) > 3 else 1.0
    return r, g, b, int(round(255 * max(0.0, min(1.0, a * alpha))))


def _font(size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(max(6, size))


def paint(ops: list) -> Image.Image:
    img = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 255))
    for op in ops:
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        col = _rgba(op["color"], op.get("alpha", 1))
        if op["op"] == "fill":
            for p in op["paths"]:
                if len(p) >= 3:
                    d.polygon([(x * SS, y * SS) for x, y in p], fill=col)
        elif op["op"] == "stroke":
            w = max(1, int(round(op["width"] * SS)))
            for p in op["paths"]:
                d.line([(x * SS, y * SS) for x, y in p], fill=col, width=w, joint="curve")
        elif op["op"] == "text":
            font = _font(op["size"] * SS)
            x, y = op["at"][0] * SS, op["at"][1] * SS
            anchor = {"center": "m", "right": "r", "end": "r"}.get(op["align"], "l") + \
                     {"middle": "m", "top": "a", "hanging": "a", "bottom": "d"}.get(op["baseline"], "s")
            if abs(op.get("angle", 0)) > 0.01:
                box = d.textbbox((0, 0), op["text"], font=font)
                tw, th = box[2] - box[0] + 8, box[3] - box[1] + 8
                tile = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
                ImageDraw.Draw(tile).text((tw / 2, th / 2), op["text"], font=font, fill=col, anchor="mm")
                tile = tile.rotate(-math.degrees(op["angle"]), expand=True, resample=Image.BICUBIC)
                layer.alpha_composite(tile, (max(0, int(x - tile.width / 2)), max(0, int(y - tile.height / 2))))
            else:
                d.text((x, y), op["text"], font=font, fill=col, anchor=anchor)
        img = Image.alpha_composite(img, layer)
    return img.resize((W, H), Image.LANCZOS).convert("RGB")


def plan_for(what: str, params: dict) -> dict:
    if what.startswith("effect:"):
        return {"title": what, "effects": [{"effect": what[7:], "gate": "always", "params": params}],
                "reagents": [], "reactions": []}
    plan = server.normalize_plan(presets.BY_ID[what])
    for k, v in params.items():
        plan["effects"][0]["params"][k] = v
    return plan


def render(what: str, out: str, t: float = 4, script: str = STILL, params: dict | None = None) -> dict:
    info = json.loads(context().eval("preview")(json.dumps(plan_for(what, params or {})), t, script))
    paint(info.pop("ops")).save(out)
    return info


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", help="a built-in experiment id, or effect:<effect id>")
    ap.add_argument("out", help="PNG to write")
    ap.add_argument("--t", type=float, default=4, help="seconds to run before the picture is taken")
    ap.add_argument("--script", default=STILL, help="JS function (t) returning the raw inputs")
    ap.add_argument("--param", action="append", default=[], help="name=value, overrides a parameter of the first effect")
    a = ap.parse_args()
    info = render(a.what, a.out, a.t, a.script, dict(p.split("=", 1) for p in a.param))
    print(json.dumps({k: info[k] for k in ("scene", "lcd", "msg", "reads", "errors")}, ensure_ascii=False)[:1500])
