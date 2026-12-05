"""Hands-on Lab server: the page, the built-in experiments, the effect catalogue,
and (a small extra for teachers) the Claude planner.

    python lab/server.py            # http://localhost:8000

Students pick a built-in experiment and do it with the board in their hands. A
teacher may also ask for one that is not in the list; Claude answers with a plan
built from the effects in catalog.py, and the page runs it on the board (Web
Serial) or in the on-screen simulator. Without Claude credentials the nearest ready-made
experiment from presets.py is returned instead, and the page says so.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from types import SimpleNamespace

import anthropic
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

import catalog
import presets

HERE = Path(__file__).parent
MODEL = os.environ.get("LAB_MODEL", "claude-opus-5-5")
# A spoken request should be answered in seconds: low effort is enough to pick
# and tune a few effects. Raise it with LAB_EFFORT=medium for more careful plans.
EFFORT = os.environ.get("LAB_EFFORT", "low")
MAX_EFFECTS = 5

CONTROLS = ["button1", "button2", "button3", "knob", "distance", "tilt", "shake", "spin", "mic"]
FORMS = ["liquid", "powder", "lumps", "flame"]
GATE = re.compile(r"^(always|(hold|toggle|latch):[1-3]|pulse:[1-3]:\d+(\.\d+)?)$")
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

SYSTEM = f"""\
You plan hands-on science experiments for children in schools that have no lab equipment. \
All they have is one small electronics board with a few sensors, lights, a motor and a speaker, \
plugged into a laptop. A teacher says or types what the class should try (physics or chemistry, \
middle or high school); you answer with a plan, and the web page starts running it on the board at once.

The point is that the students do the experiment with their own hands, not watch it. Choose the \
version of the experiment where a student's body is the apparatus: walking toward a wall, tilting, \
swinging, dropping, squeezing a gap, turning the knob as a tap or a burner, pressing a button to \
pour a reagent. Prefer effects driven by distance, tilt, shake, a second board or the knob over \
ones that just play by themselves, and write `steps` as things for a student to do and find out.

Two kinds of experiment, and the class must always know which one it is watching:
- A real measurement: the sensors truly measure the thing (a pendulum's period, a fall time, \
distance against time, loudness). Prefer this whenever the hardware can do it.
- A simulation: the board is a prop that behaves like the real thing (a flame, a magnet, a reagent, \
a circuit). Chemistry is always this. The colours, numbers and laws must be the real ones, so that \
what the class sees is what the real experiment would show.
Say which it is in `honesty`, in a sentence a teacher can read to the class.

# The board
{catalog.HARDWARE}
# How a plan runs
`effects` is a short list of building blocks from the catalogue below, all running at once. \
Their light adds up on the one LED grid, so one effect is usually right and three is a lot; \
do not stack two that both fill the grid unless one is gated.

Each effect has a `gate`:
- `always`: runs all the time (the default).
- `hold:N`: only while button N is held.
- `toggle:N`: button N switches it on and off.
- `latch:N`: starts when button N is first pressed and stays on.
- `pulse:N:S`: runs for S seconds after each press of button N.
N is 1 or 2 for the buttons and 3 for a press of the knob. Give each button one job: \
if an effect already uses a button (its description says so), do not gate another effect on it.

`params` lists only the parameters you want to change from their defaults, as name and value \
(the value written as text: "40", "true", "#ff0000", "Cu").

Chemistry with reagents: the board is a small beaker in the student's hand, and the page draws \
the bench with a big beaker. A button fills the small beaker with that button's reagent, shaking \
the board dissolves crystals, and tilting the board pours it into the big beaker. \
Fill `reagents` (which button picks what, its colour and its `form`) and `reactions` \
(which combination of buttons gives which colour, visual effect and one-line observation), and \
include the `reagents` effect, which is the beaker that shows them. A reaction applies when all \
the buttons in `needs` have been pressed; the largest matching one wins, so list the full \
combination as well as its parts. Visual effects: {", ".join(catalog.FX)}. \
For a flame test, use the `flame` effect and give each reagent a `flame_color`; leave out \
the `reagents` effect and `reactions`. Otherwise leave `flame_color` empty. `form` is `liquid` \
(tilt to pour), `powder` (crystals: shake to dissolve, then tilt to pour), `lumps` (solid pieces: \
tilt to tip them in) or `flame` (not poured but applied with a press, such as a lit match, a glowing splint or a thermometer: \
pressing the button applies it at once). \
There are three buttons, so at most three reagents; shaking hard with nothing in hand washes \
the big beaker out.

If nothing in the catalogue fits, build the nearest thing from `map`, `alarm`, `light` and `sound`, \
and say plainly in `summary` what is approximate. If the request needs a sensor the board does not \
have, plan the closest experiment it can do and say so.

# The catalogue
{catalog.render_for_prompt()}

# Writing the plan
Write every text field in the language the teacher spoke. The readers are a teacher in front of \
a class and the students: short, concrete sentences.
- `setup`: how to place and hold the board, and what to label the buttons. Two to four steps.
- `controls`: what each input the experiment uses stands for.
- `steps`: what a student does, in order, as predict-then-try where it fits. Three to six.
- `explanation`: the science, with the equation if there is one.
- `questions`: two or three discussion questions.
- `spoken_reply`: one or two sentences, read aloud to the teacher as soon as the plan is ready: \
what is set up and the first thing to do.
- `design`: for the teacher, how this experiment stands in for the real one. `goal`: what the \
children learn today. `real_lab`: what a school with a lab would do. `board_is`: what the board \
stands for. `pairs`: one entry per step, in the same order as `steps`: `real` is what happens at \
that moment in a real lab, and `feedback` is what the class gets instead, each on one channel \
({", ".join(presets.CHANNELS)}; `page` is the drawing on the laptop) with what it shows.

The message may include the plan now running on the board. If the teacher is asking to change \
it ("make the flame green", "slower"), keep everything they did not ask to change. If they are \
asking for a different experiment, start afresh.
"""

_PARAM = {
    "type": "object",
    "properties": {"name": {"type": "string"}, "value": {"type": "string"}},
    "required": ["name", "value"],
    "additionalProperties": False,
}
SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "subject": {"type": "string", "enum": ["physics", "chemistry", "both"]},
        "summary": {"type": "string"},
        "honesty": {"type": "string"},
        "setup": {"type": "array", "items": {"type": "string"}},
        "controls": {"type": "array", "items": {
            "type": "object",
            "properties": {"control": {"type": "string", "enum": CONTROLS}, "role": {"type": "string"}},
            "required": ["control", "role"], "additionalProperties": False}},
        "reagents": {"type": "array", "items": {
            "type": "object",
            "properties": {"button": {"type": "integer", "enum": [1, 2, 3]}, "name": {"type": "string"},
                           "color": {"type": "string"}, "flame_color": {"type": "string"},
                           "form": {"type": "string", "enum": FORMS}},
            "required": ["button", "name", "color", "flame_color", "form"], "additionalProperties": False}},
        "reactions": {"type": "array", "items": {
            "type": "object",
            "properties": {"needs": {"type": "array", "items": {"type": "integer", "enum": [1, 2, 3]}},
                           "color": {"type": "string"}, "fx": {"type": "string", "enum": catalog.FX},
                           "note": {"type": "string"}},
            "required": ["needs", "color", "fx", "note"], "additionalProperties": False}},
        "effects": {"type": "array", "items": {
            "type": "object",
            "properties": {"effect": {"type": "string", "enum": [e["id"] for e in catalog.EFFECTS]},
                           "gate": {"type": "string"},
                           "params": {"type": "array", "items": _PARAM},
                           "why": {"type": "string"}},
            "required": ["effect", "gate", "params", "why"], "additionalProperties": False}},
        "steps": {"type": "array", "items": {"type": "string"}},
        "explanation": {"type": "string"},
        "questions": {"type": "array", "items": {"type": "string"}},
        "spoken_reply": {"type": "string"},
        "design": {
            "type": "object",
            "properties": {
                "goal": {"type": "string"}, "real_lab": {"type": "string"}, "board_is": {"type": "string"},
                "pairs": {"type": "array", "items": {
                    "type": "object",
                    "properties": {"real": {"type": "string"}, "feedback": {"type": "array", "items": {
                        "type": "object",
                        "properties": {"channel": {"type": "string", "enum": presets.CHANNELS},
                                       "show": {"type": "string"}},
                        "required": ["channel", "show"], "additionalProperties": False}}},
                    "required": ["real", "feedback"], "additionalProperties": False}},
            },
            "required": ["goal", "real_lab", "board_is", "pairs"], "additionalProperties": False},
    },
    "required": ["title", "subject", "summary", "honesty", "setup", "controls", "reagents", "reactions",
                 "effects", "steps", "explanation", "questions", "spoken_reply", "design"],
    "additionalProperties": False,
}


def _coerce(spec: dict, value):
    """One parameter value, forced into what the catalogue allows (else the default)."""
    kind = spec["type"]
    if kind == "num":
        try:
            v = float(value)
        except (TypeError, ValueError):
            return spec["def"]
        if v != v:  # NaN
            return spec["def"]
        return min(max(v, spec["min"]), spec["max"])
    if kind == "bool":
        return value is True or str(value).strip().lower() in ("true", "1", "yes")
    if kind == "enum":
        return value if value in spec["options"] else spec["def"]
    if kind == "color":
        return value if isinstance(value, str) and HEX.match(value) else spec["def"]
    return str(value)[:60]


def _strings(items, limit=8) -> list[str]:
    return [str(s) for s in (items or []) if str(s).strip()][:limit]


def normalize_plan(raw: dict) -> dict:
    """A plan the engine can run, whatever came in: unknown effects, parameters,
    gates and colours are dropped or replaced by defaults, never passed through."""
    effects = []
    for e in (raw.get("effects") or [])[:MAX_EFFECTS]:
        spec = catalog.BY_ID.get(e.get("effect"))
        if not spec:
            continue
        given = e.get("params") or {}
        if isinstance(given, list):  # Claude's [{name, value}] form
            given = {p.get("name"): p.get("value") for p in given if isinstance(p, dict)}
        params = {k: _coerce(s, given[k]) for k, s in spec["params"].items() if k in given}
        gate = e.get("gate") if isinstance(e.get("gate"), str) and GATE.match(e["gate"]) else "always"
        effects.append({"effect": spec["id"], "gate": gate, "params": params, "why": str(e.get("why") or "")})

    reagents, seen = [], set()
    for r in raw.get("reagents") or []:
        b = r.get("button")
        if b not in (1, 2, 3) or b in seen:
            continue
        seen.add(b)
        flame = r.get("flame_color") or ""
        reagents.append({
            "button": b, "name": str(r.get("name") or f"Reagent {b}")[:30],
            "color": r["color"] if HEX.match(str(r.get("color") or "")) else "#ffffff",
            "flame_color": flame if HEX.match(str(flame)) else "",
            "form": r.get("form") if r.get("form") in FORMS else "liquid",
        })
    reactions = []
    for q in raw.get("reactions") or []:
        needs = sorted({n for n in (q.get("needs") or []) if n in seen})
        if not needs or len(needs) != len(set(q.get("needs") or [])):
            continue  # it names a button that pours nothing: it could never, or wrongly, fire
        reactions.append({
            "needs": needs,
            "color": q["color"] if HEX.match(str(q.get("color") or "")) else "#ffffff",
            "fx": q.get("fx") if q.get("fx") in catalog.FX else "none",
            "note": str(q.get("note") or "")[:120],
        })
    # Reactions need the beaker to be seen at all.
    if reactions and not any(e["effect"] == "reagents" for e in effects):
        effects.insert(0, {"effect": "reagents", "gate": "always", "params": {}, "why": ""})

    controls = [{"control": c["control"], "role": str(c.get("role") or "")}
                for c in raw.get("controls") or [] if c.get("control") in CONTROLS]
    return {
        "title": str(raw.get("title") or "Experiment"),
        "subject": raw.get("subject") if raw.get("subject") in ("physics", "chemistry", "both") else "physics",
        "summary": str(raw.get("summary") or ""),
        "honesty": str(raw.get("honesty") or ""),
        "setup": _strings(raw.get("setup")),
        "controls": controls,
        "reagents": reagents,
        "reactions": reactions,
        "effects": effects,
        "steps": _strings(raw.get("steps")),
        "explanation": str(raw.get("explanation") or ""),
        "questions": _strings(raw.get("questions"), 4),
        "predict": _predict(raw.get("predict")),
        "pitfalls": _strings(raw.get("pitfalls"), 4),
        "spoken_reply": str(raw.get("spoken_reply") or ""),
    }


def _predict(q) -> dict | None:
    """A predict-first question tied to one readout, or None."""
    if not isinstance(q, dict) or not str(q.get("ask") or "").strip() or not str(q.get("read") or "").strip():
        return None
    return {"ask": str(q["ask"]), "read": str(q["read"]), "unit": str(q.get("unit") or "")}


def offline_plan(text: str) -> tuple[dict | None, str]:
    p = presets.match(text)
    if p:
        return normalize_plan(p), f"Showing the nearest built-in experiment: {p['title']}."
    return None, "No built-in experiment matches; try other words, or pick one from the list."


class NoCredentials(Exception):
    """No Claude API key, token or signed-in profile on this machine."""


_client: anthropic.AsyncAnthropic | None = None


def client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic()
    return _client


async def claude_plan(text: str, current: dict | None) -> dict:
    """Ask Claude for a plan. Raises anthropic errors, or ValueError with a reason to show."""
    content = f"The teacher said: {text}"
    if current:
        slim = {k: current[k] for k in ("title", "reagents", "reactions", "effects") if k in current}
        content = (f"The plan now running on the board:\n{json.dumps(slim, ensure_ascii=False)}\n\n"
                   f"The teacher now says: {text}")
    try:
        response = await _ask(content)
    except TypeError as e:
        # How the SDK reports "no API key, token or profile found": not an API error.
        if "authentication" in str(e).lower():
            raise NoCredentials() from e
        raise
    if response.stop_reason == "refusal":
        raise ValueError("Claude declined this request. Try putting it another way.")
    if response.stop_reason == "max_tokens":
        raise ValueError("The plan was cut off for length. Ask for something simpler.")
    body = next((b.text for b in response.content if b.type == "text"), "")
    try:
        return json.loads(body)
    except json.JSONDecodeError as e:
        raise ValueError("Claude did not return a valid plan. Try again.") from e


async def _ask(content: str):
    return await client().beta.messages.create(
        model=MODEL,
        max_tokens=8000,
        # If a safety classifier declines (chemistry wording can trip one), the API
        # re-runs the request on a fallback model inside the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": content}],
    )


def claude_design(raw, plan: dict) -> dict:
    """Claude's design, in the shape of presets.DESIGNS: one row per step of the normalised plan
    (rows past the steps are dropped, missing ones left empty), unknown channels dropped."""
    raw = raw if isinstance(raw, dict) else {}
    pairs = raw.get("pairs") if isinstance(raw.get("pairs"), list) else []
    rows = []
    for i in range(len(plan["steps"])):
        q = pairs[i] if i < len(pairs) and isinstance(pairs[i], dict) else {}
        fb = [(f.get("channel"), str(f.get("show") or "")) for f in (q.get("feedback") or [])
              if isinstance(f, dict) and f.get("channel") in presets.CHANNELS and str(f.get("show") or "").strip()]
        rows.append((str(q.get("real") or ""), fb))
    return {"goal": str(raw.get("goal") or ""), "real_lab": str(raw.get("real_lab") or ""),
            "board_is": str(raw.get("board_is") or ""), "steps": rows}


async def try_claude(text: str, current: dict | None) -> tuple[dict | None, dict | None, str | None]:
    """(raw answer, normalised plan, None) from Claude, or (None, None, the reason it failed)."""
    try:
        raw = await claude_plan(text[:2000], current)
        plan = normalize_plan(raw)
        if plan["effects"]:
            return raw, plan, None
        return None, None, "Claude's plan had no effect that can run."
    except ValueError as e:
        return None, None, str(e)
    except anthropic.AuthenticationError:
        return None, None, "The Claude credentials are not valid."
    except anthropic.PermissionDeniedError:
        return None, None, "These Claude credentials may not use this model."
    except anthropic.RateLimitError:
        return None, None, "Too many Claude requests. Try again in a moment."
    except anthropic.APIStatusError as e:
        return None, None, f"The Claude service returned an error ({e.status_code})."
    except anthropic.APIConnectionError:
        return None, None, "Cannot reach the Claude service. Check the network."
    except NoCredentials:
        return None, None, ("Claude is not set up yet: run \"ant auth login\" in a terminal, or set "
                            "ANTHROPIC_API_KEY, then restart the server.")


async def api_plan(request: Request) -> JSONResponse:
    try:
        body = await request.json()
    except json.JSONDecodeError:
        return JSONResponse({"error": "The request is not JSON"}, status_code=400)
    text = str(body.get("text") or "").strip()
    if not text:
        return JSONResponse({"error": "Nothing was heard"}, status_code=400)
    current = body.get("current") if isinstance(body.get("current"), dict) else None

    _, plan, problem = await try_claude(text, current)
    if plan:
        return JSONResponse({"plan": plan, "source": "claude", "model": MODEL})
    plan, note = offline_plan(text)
    return JSONResponse({"plan": plan, "source": "offline", "notice": f"{problem} {note}"})


async def api_catalog(_: Request) -> JSONResponse:
    chips = [{"id": p["id"], "title": p["title"], "subject": p["subject"], "hands": presets.HANDS.get(p["id"], ""),
              "featured": p["id"] in presets.FEATURED}
             for p in presets.PRESETS]
    return JSONResponse({"catalog": catalog.CATALOG, "presets": chips, "model": MODEL})


async def api_preset(request: Request) -> JSONResponse:
    p = presets.BY_ID.get(request.path_params["id"])
    if not p:
        return JSONResponse({"error": "No such built-in experiment"}, status_code=404)
    return JSONResponse({"plan": normalize_plan(p), "source": "preset"})


def design_of(p: dict, d: dict | None = None, hands: str | None = None) -> dict:
    """How an experiment was designed, for the teachers' Make panel: each step beside what
    happens in a real lab and what the class gets instead. `d` is the design (a built-in
    one from presets.DESIGNS, or Claude's after claude_design); a built-in is looked up by id."""
    plan = normalize_plan(p)
    if d is None:
        d = presets.DESIGNS.get(p.get("id"), {})
    rows = d.get("steps") or [("", [])] * len(plan["steps"])
    return {
        "title": plan["title"], "subject": plan["subject"],
        "goal": d.get("goal") or plan["summary"], "real_lab": d.get("real_lab", ""),
        "board_is": d.get("board_is", ""),
        "hands": presets.HANDS.get(p.get("id"), "") if hands is None else hands,
        "setup": plan["setup"], "honesty": plan["honesty"],
        "effects": [{"effect": e["effect"], "name": catalog.BY_ID[e["effect"]]["name"]} for e in plan["effects"]],
        "steps": [{"step": s, "real": real, "feedback": [{"channel": c, "show": w} for c, w in fb]}
                  for s, (real, fb) in zip(plan["steps"], rows)],
    }


async def api_make(request: Request) -> JSONResponse:
    """The teachers' Make panel. Claude designs the experiment from what the teacher said (and,
    when the teacher is changing a design, the plan shown now); if Claude cannot be reached the
    nearest built-in experiment is shown instead, with the reason. The page builds it on OK."""
    try:
        body = await request.json()
    except json.JSONDecodeError:
        return JSONResponse({"error": "The request is not JSON"}, status_code=400)
    text = str(body.get("text") or "").strip()
    if not text:
        return JSONResponse({"error": "Nothing was heard"}, status_code=400)
    current = body.get("current") if isinstance(body.get("current"), dict) else None

    raw, plan, problem = await try_claude(text, current)
    if plan:
        hands = "; ".join(f'{c["control"]}: {c["role"]}' for c in plan["controls"] if c["role"])
        return JSONResponse({"design": design_of(plan, claude_design(raw.get("design"), plan), hands),
                             "plan": plan, "source": "claude", "model": MODEL})
    p = presets.match(text)
    if not p:
        return JSONResponse({"error": f"{problem} No built-in experiment matches that either. Name the "
                                      "topic, for example \"refraction\", \"titration\" or \"induction\"."})
    return JSONResponse({"design": design_of(p), "plan": normalize_plan(p), "source": "offline",
                         "notice": f"{problem} Showing the nearest built-in experiment: {p['title']}."})


async def api_sw(_: Request) -> Response:
    """The service worker (lab/sw.js), with its cache version and precache list in front.
    The list is every file under web/ plus the page's own API reads (the catalogue and each
    built-in experiment), and the version is a hash of their contents: it changes exactly when
    something the page needs offline changes, and nothing is kept by hand. Served from the
    root so that its scope covers the page."""
    web = HERE / "web"
    cached = {"/": (web / "index.html").read_bytes()}
    for f in sorted(web.rglob("*")):
        if f.is_file():
            cached["/" + f.relative_to(web).as_posix()] = f.read_bytes()
    cached["/api/catalog"] = (await api_catalog(None)).body
    for p in presets.PRESETS:
        cached["/api/preset/" + p["id"]] = (await api_preset(SimpleNamespace(path_params={"id": p["id"]}))).body
    digest = hashlib.sha256()
    for url, body in cached.items():
        digest.update(url.encode() + b"\0" + body + b"\0")
    head = f"const VERSION = {json.dumps(digest.hexdigest()[:16])};\nconst PRECACHE = {json.dumps(list(cached))};\n"
    return Response(head + (HERE / "sw.js").read_text(), media_type="text/javascript",
                    headers={"Cache-Control": "no-cache"})


app = Starlette(routes=[
    Route("/sw.js", api_sw),
    Route("/api/make", api_make, methods=["POST"]),
    Route("/api/plan", api_plan, methods=["POST"]),
    Route("/api/catalog", api_catalog),
    Route("/api/preset/{id}", api_preset),
    Mount("/", StaticFiles(directory=HERE / "web", html=True)),
])

if __name__ == "__main__":
    # localhost only: Web Serial and the microphone need a secure context, and
    # http://localhost counts as one. Forward this port from a dev container.
    uvicorn.run(app, host=os.environ.get("LAB_HOST", "127.0.0.1"), port=int(os.environ.get("LAB_PORT", "8000")))
