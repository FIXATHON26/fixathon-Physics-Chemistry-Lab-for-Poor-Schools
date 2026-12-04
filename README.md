# Hands-on Lab: physics and chemistry experiments for schools with no lab

Children in schools with no lab equipment learn physics and chemistry from pictures in a
book. Hands-on Lab lets them do the experiments with their own hands, on one small
electronics board (an [Atech](https://atech.dev) Big Kit) and a laptop:

- walk toward a wall and watch your own distance-time graph being drawn;
- swing the board on a string and measure g; drop it on a pillow and time the fall;
- tilt a book until an eraser slides, press a button, and read the friction coefficient;
- hold a board each and walk together: two "magnets" that push harder the nearer they get;
- press a button to pour a reagent into the beaker, turn the knob as a burette tap,
  blow the flame out.

41 experiments are built in (36 physics, 5 chemistry). Each one opens with what to do,
what to look for, the science behind it and questions to think about.

A smaller feature, for teachers: say or type an experiment that is not in the list
("show a flame test with copper") and Claude sets it up from the same building blocks.

## What the student's hands do

| The student… | Sensed by | Experiments |
|---|---|---|
| walks, pushes, lifts, lowers, squeezes a gap | Distance sensor | Motion graphs, Hooke's law, Newton's third law, potential and kinetic energy, Boyle's law, buoyancy, convex lens, electromagnetic induction, Doppler effect, echo ranging, Geiger counter |
| swings, drops, spins, bounces, slides, taps | Motion sensor (acceleration, rotation) | Pendulum, free fall, circular motion, mass on a spring, collisions, seismograph |
| tilts | Motion sensor (tilt) | Friction on a slope, ball on a slope, refraction, projectile launcher |
| brings two boards together or apart | Microphone, hearing the other board's quiet tone | Two magnets, sound fades with distance |
| claps, sings, blows | Microphone | Pitch and loudness, blowing out the flame |
| turns | Knob | Titration, states of matter, resonance, beats, waves, electromagnet, lever, Newton's second law |
| presses | 2 buttons and the knob press | Reagents, flame test, hydrogen pop test, circuits, colour mixing, reaction time, lightning and thunder, specific heat |

What comes back to the student: a 3 × 3 light grid, a motor that makes the board buzz
in the hand, tones, and on the laptop big readouts and a live chart.

## How it works

```
 student picks an experiment ─────────────┐        (teacher asks for a new one ──► server.py ──► Claude)
                                          ▼                                              │ plan
 board ◄── USB (Web Serial) ──► browser: effect engine, 30 frames a second ◄─────────────┘
 sensors in, lights / motor / speaker out      readouts, live chart, steps, on-screen simulator
```

- **Effects** are the building blocks: 54 of them in [catalog.py](catalog.py), such as
  `pendulum`, `free_fall`, `motion_graph`, `force_field`, `lever`, `buoyancy`, `lens`,
  `flame`, `reagents` (a button pours a reagent), `titration`. An experiment is a few
  effects with their settings plus the steps for the student. Claude can only pick
  from this catalogue.
- **Real or simulated**: every experiment says which. A pendulum's period, a fall time,
  a slope angle and distance against time are measured. A flame, a magnet and every
  chemical are props that follow the real colours, numbers and laws, driven by what
  the student's hands really do.
- **The firmware is flashed once.** After that the page drives the board, so a new
  experiment starts in seconds and never needs a re-flash.
- **No board?** The page simulates one: sliders for the sensors, keys 1 / 2 / 3 for
  the buttons, arrow keys for the knob.

The page is in English. A teacher's request can be spoken in several languages, and
Claude answers in the language it was asked in.

## The board

All 12 ports of the Big Kit's 14-port board ([firmware/project.yaml](firmware/project.yaml)):

| Ports | Module | Used for |
|---|---|---|
| 1, 2 | Knob | The adjustable quantity (burette, burner, resistor); pressing it is "button 3" |
| 3, 4 | Microphone | Loudness; hearing a second board's tone |
| 5 | Distance sensor | Distance to a wall or hand, 2 cm to 4 m |
| 6 | Motion sensor | Tilt, shake, free fall, swing, spin |
| 7 | Light grid | 3 × 3 colour pixels: flame, beaker, bar, particles |
| 9 | DC motor | With an off-centre weight on its shaft it buzzes: the "force" you can feel |
| 10, 11 | Button × 2 | Reagents, switches |
| 13, 14 | Speaker | Tones |

Left in the box: the screen and the temperature sensor (no ports left), the third
button, three motors, two light grids.

### Two boards as two magnets

Hold the knob down for 2 seconds and a board becomes a "pole": it hums a quiet fixed
tone (3000 Hz, red) and listens for the other pole's tone (3750 Hz, blue). The louder
it hears it, the nearer the other board, the harder it buzzes. The firmware filters
for that one frequency, so talking in the room does not set it off. This works with
no laptop at all, on two power banks: make one board red and the other blue (hold
the knob a second time). With one board on the laptop, the page shows
the force and the chart. With only one board, tick "Laptop plays the other board's tone" and the laptop
plays the other pole.

## Run it

```bash
pip install -r requirements.txt

# once per board, with the board on a USB data cable (first build downloads 2.4 GB)
atech upload firmware

# Claude credentials: either of
ant auth login                 # browser sign-in
export ANTHROPIC_API_KEY=...   # or an API key

python server.py               # then open http://localhost:8000 in Chrome or Edge
```

Chrome or Edge on a computer is required: the page uses Web Serial for the board.
Claude credentials are only needed for the teachers' "design a new experiment" box
(its voice input uses the browser's speech recognition, which sends the audio to the
browser vendor's service). Without them all 41 built-in experiments still work.

Settings: `LAB_MODEL` (default `claude-opus-5-5`), `LAB_EFFORT` (default `low`, for a
quick answer to a teacher's request), `LAB_PORT`.

## Tests

```bash
python tests/test_lab.py
```

They run the page's JavaScript in an embedded interpreter: every effect with every
option, the gates, the chemistry, the two-board force curve, every built-in
experiment through the page script with a stand-in DOM, and the exact bytes the page
writes to the serial port against the firmware's grammar.

## What has and has not been tried

Tried here: the firmware compiles; all tests pass; the server serves the page, the
catalogue and the built-in experiments.

Not yet tried, because this was built without a board, a browser or Claude
credentials at hand:

- **On a real board.** In particular the two-board sensing: the tone volume, how far
  apart the boards still hear each other, and how strong the buzz is. The motor needs
  an off-centre weight on its shaft (a blob of hot glue, a bent paperclip): add one.
- **In a real browser.** Layout, Web Serial and voice recognition.
- **A live Claude request.** The request code follows the SDK's documented shapes and
  its fallback path is tested, but no plan has come back from the API yet.

## Files

| | |
|---|---|
| [server.py](server.py) | The page, the catalogue, and the Claude planner with its prompt |
| [catalog.py](catalog.py) | Every effect and its parameters: the one source of truth |
| [presets.py](presets.py) | The 41 built-in experiments |
| [web/engine.js](web/engine.js) | The effects: inputs in, one output frame out |
| [web/app.js](web/app.js) | Experiment list, board connection, simulator, drawing, the teachers' box |
| [firmware/project.yaml](firmware/project.yaml) | The board firmware, for the [Atech SDK](https://pypi.org/project/atech/) |
