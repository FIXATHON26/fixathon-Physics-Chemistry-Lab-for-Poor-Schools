# Hands-on Lab: children do the experiments with their own hands

In many poor schools, in Africa, South-East Asia and elsewhere, a science
lesson is a teacher drawing on the blackboard. There is no lab, no equipment, and the
children never touch an experiment: they copy a diagram of a pendulum, a lens or a
titration and try to imagine it. Some things a chalk drawing cannot explain at all,
and what a child has not done with their own hands they rarely understand.

Hands-on Lab puts the experiment in the child's hands. One small electronics board (an
[Atech](https://atech.dev) Big Kit) is the pendulum bob, the magnet, the lens, the small
beaker, the burette; a laptop draws the whole experiment and moves it with what the
child's hands do. The children take part in every step of the lesson:

- walk toward a wall and watch your own distance-time graph being drawn;
- swing the board on a string and measure g; drop it on a pillow and time the fall;
- tilt a book until an eraser slides, press a button, and read the friction coefficient;
- hold a board each and walk together: two "magnets" that push harder the nearer they get;
- hold a hand, a fist or a book in front of the board and see the 8 × 8 depth picture its
  distance sensor takes ("Seeing with 64 pixels"); guess a hidden shape from it;
- press a button to pick up potassium permanganate, shake the board to dissolve it,
  tilt it to pour into the big beaker; tip the board as a burette, drop by drop;
  blow the flame out.

The board answers in the hand: it lights up, buzzes, beeps, and its small screen
shows what you are holding and the reading. One board and one laptop serve a group;
the children take turns, and the rest of the class watches the drawing.

49 experiments are built in (37 physics, 12 chemistry). Each one opens with what to do,
what to look for, the science behind it and questions to think about.

### Start here: three experiments a blackboard cannot show

Chosen because they are the hardest to explain with chalk, and made with the most care:

- **Electromagnetic induction.** The board is a magnet; a book is the coil. The page
  draws the field lines and counts those through the coil, with a graph of that flux
  and the current side by side: current flows only while the flux *changes*. Pushing
  in and pulling out, the board buzzes against your hand: the coil pushes back
  (Lenz's law). A button turns the magnet round; spinning the board flat makes
  alternating current.
- **Convex lens.** The wall is a candle, the board is the lens, and there is a screen.
  Slide the lens until the board beeps: the image is sharp. The page shows the rays,
  why the picture is blurred anywhere else, and that there are exactly two sharp
  places, which swap u and v.
- **Titration.** The board is the burette: tip it for single drops or a stream, shake
  it to swirl the flask. Pink clouds appear where drops land and swirl away, until
  one stays. A magnified view shows the ions: every OH⁻ meets an H⁺, which is why one
  drop at the end changes the pH so much. You get a verdict on how close you stopped.

### For teachers: make an experiment

The **For teachers: make an experiment** button (top right) opens the Make panel. The
teacher presses the microphone and says briefly what the class learns today ("make me an
experiment, the children learn titration today"); the speech is turned into text.

- **Left: the design.** What the class should understand, what the experiment looks like
  in a school with a lab, what the board stands for, what the children do with their
  hands, how to set up. Saying more changes the design.
- **OK, make it.** The experiment is made and starts on the bench.
- **Right: steps and feedback.** Every step beside what happens at that moment in a real
  lab and what the class gets instead: the light grid, the buzz, a sound, the small
  screen, the drawing on the page.

Claude designs it ([server.py](server.py), `/api/make`): from what the teacher said it builds
a new experiment out of the same building blocks as the built-in ones, with the design and
one real-lab and feedback pair per step. The server checks the answer before the page sees
it: unknown effects, settings, colours and feedback channels are dropped or replaced by
defaults. Saying more sends the design shown now, so "make it green" changes it rather than
starting again. If Claude cannot be reached (no credentials, no internet, a refusal), the
nearest built-in experiment is shown instead and the panel says why; the three featured
ones carry the full step-by-step pairing ([presets.py](presets.py), `DESIGNS`).
Everything else works offline from the built-in list.

## What the student's hands do

| The student… | Sensed by | Experiments |
|---|---|---|
| walks, pushes, lifts, lowers, squeezes a gap | Distance sensor | Motion graphs, Hooke's law, Newton's third law, potential and kinetic energy, Boyle's law, buoyancy, convex lens, electromagnetic induction, Doppler effect, echo ranging, Geiger counter |
| swings, drops, spins, bounces, slides, taps | Motion sensor (acceleration, rotation) | Pendulum, free fall, circular motion, mass on a spring, collisions, seismograph |
| tilts | Motion sensor (tilt) | Titration (the burette tap), friction on a slope, ball on a slope, refraction, projectile launcher |
| brings two boards together | Distance sensors pointed at each other | Two magnets |
| holds hands, books and shapes in front of the board | Distance sensor, all 8 × 8 zones | Seeing with 64 pixels |
| shakes, tilts to pour | Motion sensor | Dissolving crystals and pouring reagents in every chemistry experiment |
| claps, sings, blows | The laptop's microphone | Pitch and loudness, blowing out the flame |
| turns | Knob | States of matter, resonance, beats, waves, electromagnet, lever, Newton's second law |
| presses | 2 buttons and the knob press | Reagents, flame test, hydrogen pop test, limewater test, glowing splint, thermometer, circuits, colour mixing, reaction time, lightning and thunder, specific heat |

What comes back to the student, on the board: a 3 × 3 light grid, a motor that makes it
buzz in the hand, tones, and a small screen. On the laptop: a drawing of the whole
experiment that moves with the student's hands, big readouts and a live chart.

## How it works

```
 student picks an experiment ─────────────┐        (teacher's Make panel ──► server.py: nearest built-in)
                                          ▼                                              │ plan
 board ◄── USB (Web Serial) ──► browser: effect engine, 30 frames a second ◄─────────────┘
 sensors in, lights / motor / speaker out      readouts, live chart, steps, on-screen simulator
```

- **Effects** are the building blocks: 55 of them in [catalog.py](catalog.py), such as
  `pendulum`, `free_fall`, `motion_graph`, `force_field`, `lever`, `buoyancy`, `lens`,
  `flame`, `reagents` (a button pours a reagent), `titration`. An experiment is a few
  effects with their settings plus the steps for the student. Claude can only pick
  from this catalogue.
- **Real or simulated**: every experiment says which. A pendulum's period, a fall time,
  a slope angle and distance against time are measured. A flame, a magnet and every
  chemical are props that follow the real colours, numbers and laws, driven by what
  the student's hands really do. Every readout carries a tag: **measured** (straight
  from a sensor), **calculated** (worked out from measured values), **simulated** (from
  the model of a virtual object) or **set** (chosen with the knob or by the plan).
- **Predict first.** Pendulum, free fall, friction, titration and the lens ask the
  student to write down a number before starting. Each trial is then recorded in a
  notebook beside the prediction, with the difference, and the class discusses why
  they differ. (The predict / record / compare loop and the per-readout tags are ideas
  from [TOGETHER Science](https://github.com/FIXATHON26/TOGETHER-Science).)
- **The board's own clock.** Each telemetry line carries the board's `millis()`. A
  period or a fall time is timed with it, not with when the line reached the laptop. The
  lines the board buffered before the port opened arrive all at once; the page drops
  them (lines arriving faster than the board sent them), tells a restart (clock goes
  backwards) from a wrap of the 32-bit counter, and shows "Board silent" when no line comes
  for longer than any recent interval allows. A period is shown as mean ± uncertainty
  (standard error of the cycles, one significant figure), after at least three cycles; a
  cycle far from the others (more than 3 robust standard deviations from the median) is
  dropped. The motion sensor's scale ends at ±2 g and ±250 °/s (SDK documentation): a
  reading at the end is shown as "clipped", not as a measurement.
- **Everyone gets a turn.** One board serves a group, so the jobs rotate: type the group's
  names once under "Who does what" and every turn (and every recorded trial) moves the
  board to the next child: hands, reader, scribe, checker. The notebook notes whose
  hands did each trial. **Projector** (top right) hides the list and the sliders and
  makes the drawing, readouts and steps big enough for the back of the room.
- **The firmware is flashed once.** After that the page drives the board, so a new
  experiment starts in seconds and never needs a re-flash.
- **No board?** The page simulates one: sliders for the sensors, keys 1 / 2 / 3 for
  the buttons, arrow keys for the knob.

The page is in English.

## The board

All 12 ports of the Big Kit's 14-port board ([firmware/project.yaml](firmware/project.yaml)):

| Ports | Module | Used for |
|---|---|---|
| 1, 2 | Knob | The adjustable quantity (burette, burner, resistor); pressing it is "button 3" |
| 3, 4 | Small screen (160 × 80) | What you are holding and the main reading |
| 5 | Distance sensor | Distance to a wall, a hand or another board, 2 cm to 4 m, 30 times a second (4 × 4 zones; a covered sensor gives no reading); for Seeing with 64 pixels, the whole 8 × 8 depth picture 15 times a second |
| 6 | Motion sensor | Tilt, pour, shake, free fall, swing, spin |
| 7 | Light grid | 3 × 3 colour pixels: flame, the liquid in your beaker, bar, particles |
| 9 | DC motor | With an off-centre weight on its shaft it buzzes: the "force" you can feel |
| 10, 11 | Button × 2 | Pick up a reagent, switches |
| 13, 14 | Speaker | Tones |

The depth picture is asked for, not always sent: while an experiment needs it the page sends
the token `z1` and the board switches its sensor to 8 × 8 zones and adds a second telemetry line,
key `z`, with the 64 distances in mm (0 = no reading); `z0` (also sent when the board connects)
goes back to 4 × 4 at 30 Hz. The page's `fx` tokens are listed in
[firmware/project.yaml](firmware/project.yaml).

**Measure the board's real rate.** The 30 Hz is the SDK's figure until it is measured with
[tools/board_rate.py](tools/board_rate.py): `python tools/board_rate.py record --port
/dev/ttyACM0 --seconds 20 -o run.ndjson` (or `atech monitor --json | python tools/board_rate.py
record --seconds 20 -o run.ndjson`), then `python tools/board_rate.py check run.ndjson`. It
times the `s` lines by the board's own clock and prints the rate with a 95% interval, jitter,
gaps, lines lost, duplicates, and how often the distance value really changes.

Left in the box: the microphone and the temperature sensor (no ports left), the third
button, three motors, two light grids. Loudness and blowing out the flame use the
laptop's microphone. With an expansion board the microphone and temperature sensor
could come back, but the SDK (`atech` 1.0.0a16) has no expansion board in its
catalogue yet, so the firmware cannot address one. The temperature sensor also cannot be
used for another reason: the distance sensor and the motion sensor already take the
ESP32-S3's two hardware I2C controllers (source: TOGETHER Science,
`firmware/stream-tof/modules/distance_sensor/module.yaml`; documented, not measured here).

### Chemistry: pick, shake, pour

The board is a small beaker in your hand; the page draws the bench and a big beaker.
Press a button to fill the small beaker with that reagent (its light grid shows the
liquid, the screen shows its name). Crystals such as potassium permanganate have to
be dissolved first: shake the board. Then tip the board until the liquid reaches the lip
(about 37° for a full 100 mL beaker, further as it empties) to pour into the big beaker,
where the reaction happens. Shake hard with an empty hand to wash the
big beaker out. A match, a glowing splint, a thermometer or a limewater test is used at
once, with a press.

The chemistry experiments (in brackets: what button 1, button 2 and the knob press pick up):

- Flame test (sodium chloride, copper sulfate, potassium chloride).
- Acid-base titration: the board is the burette, tip it to add drop by drop.
- Acids, bases and an indicator (hydrochloric acid, sodium hydroxide, phenolphthalein).
- Making hydrogen and the pop test (zinc, dilute sulfuric acid, a match).
- Potassium permanganate: purple, then gone (permanganate, dilute sulfuric acid, hydrogen peroxide).
- Carbon dioxide and limewater (marble chips, dilute hydrochloric acid, the gas led into
  limewater): fizzing, then milky limewater.
- Copper sulfate and sodium hydroxide (copper sulfate crystals, sodium hydroxide, dilute
  sulfuric acid): a pale blue precipitate of copper(II) hydroxide that acid dissolves again.
- Hydrogen peroxide and a catalyst (hydrogen peroxide, manganese(IV) oxide, a glowing
  splint): oxygen fizzes off and relights the splint; the catalyst is not used up.
- Starch and iodine (starch solution, iodine solution, a vitamin C tablet): blue-black,
  then colourless again.
- Red cabbage indicator (cabbage juice, vinegar, baking soda solution): purple, red-pink
  in acid, blue-green in base, all from the kitchen.
- Baking soda and vinegar (baking soda, vinegar, a thermometer): fizzing carbon dioxide,
  and the mixture gets colder (endothermic).
- The three states of water: the knob turns up the heat.

### Two boards as two magnets

Hold the knob down for 2 seconds and a board becomes a magnet pole (red; 2 more
seconds, blue; once more, off). Two students point their boards' distance sensors at
each other and walk together: the nearer the other board, the harder each buzzes and
the brighter it glows, by an inverse-square law. This works with no laptop at all, on
two power banks. With one board on the laptop, the page draws both magnets with the
force arrows and the chart. With only one board, point it at a wall or a hand.

On the page (effect `force_field`) the force follows its law at every distance the sensor
reads: it no longer drops to nothing at `far_mm`, for magnets, gravity and electric force
alike, since an inverse-square or inverse law has no end (a linear law still reaches nothing
at `far_mm`). A magnet's lights are the north pole's red whatever `color` says; `color` still
sets the lights of the gravity, electric and generic kinds.

## What it costs, and what else exists

One station is one board and a laptop the school already has; a group of students shares it.
Atech's published prices, as collected on 2026-12-04 by
[TOGETHER Science](https://github.com/FIXATHON26/TOGETHER-Science) (`docs/partner/kit-bom.md`),
in USD:

| | USD |
|---|---|
| Big Kit, 20 modules (sale price; list price 159) | 111 |
| The nine modules this lab uses, at single-module prices: knob 19, screen 19, distance 19, motion 19, light grid 12, motor 19, two buttons 24, speaker 25 | 156 |
| The 14-port board on its own | not published |

The chemistry needs no chemicals, glassware or fume cupboard: the reagents are on the page,
the pouring and shaking are done with the board.

Other tools, from the same comparison (`docs/research/competitors.md` there, vendor pages read
on 2026-12-04):

| Tool | What it is | Cost stated |
|---|---|---|
| Vernier Go Direct + Graphical Analysis | Lab sensors and analysis software | software from 149 a year per site, sensors extra |
| PASCO SPARKvue | Lab sensors and analysis software | software free, sensors priced on request |
| phyphox | Measures with a phone's own sensors | free app; needs a smartphone per group |
| PhET | Simulations on screen, no sensors | free |

What none of them does that this lab does: the student's own hands drive every experiment,
chemistry included, and the board answers in the hand (light, buzz, sound, a small screen),
with no lab, no chemicals and no internet.

## Run it

```bash
pip install -r requirements.txt

# once per board, with the board on a USB data cable (first build downloads 2.4 GB)
atech upload firmware

python server.py               # then open http://localhost:8000 in Chrome or Edge
```

Chrome or Edge on a computer is required: the page uses Web Serial for the board.
The Make panel's speech input uses the browser's speech recognition, which sends the
audio to the browser vendor's service, so it needs the internet; typing works offline.
The Make panel uses Claude when the server finds credentials: run `ant auth login` once, or set
`ANTHROPIC_API_KEY`, then start the server. Without them everything works, and the Make panel
shows the nearest built-in experiment.

Each design is one request to `claude-opus-5-5` at effort `low`. Estimated, not measured
(tokens counted as characters / 4): the instructions and answer format are about 9,000 input
tokens, cached between requests, and a design is about 2,000 to 3,000 output tokens. At
$4 per million input and $20 per million output tokens that is about $0.10 for the first
request and about $0.05 for each one within the next five minutes.

Settings: `LAB_PORT`, `LAB_MODEL` (default `claude-opus-5-5`), `LAB_EFFORT` (default `low`).

## Tests

```bash
python tests/test_lab.py
```

They run the page's JavaScript in an embedded interpreter: every effect with every
option, the gates, the chemistry, the two-board magnet, picking up, shaking and pouring reagents, every drawing, every built-in
experiment through the page script with a stand-in DOM, and the exact bytes the page
writes to the serial port against the firmware's grammar. The board's drawer for its small
screen is compiled with g++ and must draw exactly what the page's copy draws (the test is
skipped, and says "g++ not found", where there is no g++).

## What has and has not been tried

Tried here: the firmware compiles; all tests pass; the server serves the page, the
catalogue and the built-in experiments; every scene renders to a PNG with
`tools/preview.py` (no browser needed), and the drawings were looked at that way; the
page was opened in headless Chromium for the teachers' Make panel and the
predict-first notebook. Real readings from a board (recorded by TOGETHER Science,
`tests/fixtures/`) are replayed in the tests: a covered sensor reports 1-4 mm, which
the page now treats as no reading.

Not yet tried, because this was built without a board, a browser or Claude
credentials at hand:

- **On a real board.** In particular: whether two distance sensors pointed at each
  other read each other cleanly (both send infrared pulses); the tilt angle that
  starts a pour and how a real shake reads; how fast the small screen redraws over
  the serial link; how strong the buzz is. The motor needs an off-centre weight on
  its shaft (a blob of hot glue, a bent paperclip): add one.
- **The motor shaking the sensor.** The impact experiment does not buzz, because the motor would shake the
  accelerometer it is measuring. The ball-on-a-slope experiment does buzz on wall hits, while its tilt (from the same
  sensor) steers the ball: a buzz strong enough to move the tilt reading would feed back into the ball. Not checked on
  a board.
- **The speaker volume.** The page now sends `v` with a sustained tone so a quiet tone (resonance far from its peak) is
  quieter than a loud one, on the laptop's own ratio and never above the speaker module's 0.4 default (1.0 clips the
  amplifier). Whether that is audible and not too faint in a classroom has not been heard on a board.
- **Which way the small screen's beaker tips.** The page's copy of the screen
  (`web/boardscreen.js`, `LAB_LONG_AXIS` and `LAB_LONG_SIGN`) takes the motion sensor's
  y axis, positive, as the screen's long side. The firmware makes no `setMountRotation`
  call, so this is a guess until a board is tipped to the left and the drawn surface
  tips to the left too.
- **The board drawing the pictures itself.** The firmware draws them with its own copy of
  the drawer (`lab_draw` in firmware/project.yaml), which compiles and which a test checks
  against the page's copy operation for operation; it has not run on a board. How long one
  drawing takes there is measured by the board and sent as the last telemetry field
  (microseconds); if it takes longer than a telemetry tick, the board draws less often.
  The two magnets' field lines are traced step by step in whole numbers and are likely the
  slowest picture to draw; that time has not been seen.
- **Which side the other magnet, the coil and the piston come from.** The small screen draws
  them to the right of the board's own magnet or cylinder, as if the distance sensor faced the
  screen's right edge. Which edge it really faces has not been checked.
- **The bar magnet's length in the pole model.** 75 mm, a common school pair, is from memory
  of suppliers' lists, not checked against a catalogue (`magnet_mm`, catalog.py).
- **Where the burette's drops turn into a stream.** The tap reads "stream" from the dripping-to-jetting
  criterion of Clanet & Lasheras (J. Fluid Mech. 383, 1999), as later papers quote it; the paper itself
  was not read. The tip's diameters (1 mm inside, 3 mm outside: `tip_inner_mm`, `tip_outer_mm`,
  catalog.py) are typical values, not measured; with them the stream starts at 0.5 mL/s.
- **How fast the small beaker pours.** Over the lip it follows the weir law (flow as the head to the
  power 1.5); the full rate, a full beaker in 2.5 s (`POUR_SECS`, engine.js), is a model value.
- **The distance sensor's real update rate.** 30 Hz at 4 × 4 is the SDK's documented
  figure, not measured here (tools/board_rate.py is the way to measure it); TOGETHER Science measured the stock firmware at 2 Hz on a
  10-port board.
- **The connect backlog on Web Serial.** The burst of buffered lines was seen in a
  recording made over an HTTP recorder (TOGETHER Science), not yet over Web Serial; the
  page's way of detecting it, the board clock against arrival times, is tested on
  made-up lines only.
- **The depth picture on a real board.** It compiles and the page is tested with made-up lines in the firmware's format,
  but no 8 × 8 picture has come from a board yet: whether zone 0 is the top-left as seen
  from behind the board or the picture is mirrored, and whether every `z` line arrives whole.
  The board sends a picture only when it differs from the last one sent, because the sensor's
  driver gives no frame number; that a real sensor's noise changes every new frame is assumed,
  not measured.
- **In a real browser.** Layout, Web Serial, and the teachers' speech input.
- **A live Claude request.** The request code follows the SDK's documented shapes and
  the tests feed it made-up answers and failures, but no design has come back from the API
  yet, so neither its quality nor its real cost and time are known.

## Files

| | |
|---|---|
| [server.py](server.py) | The page, the catalogue, the Make panel's designs, and the Claude planner |
| [catalog.py](catalog.py) | Every effect and its parameters: the one source of truth |
| [presets.py](presets.py) | The 49 built-in experiments |
| [web/engine.js](web/engine.js) | The effects: inputs in, one output frame out |
| [web/scenes.js](web/scenes.js), `web/scenes-*.js` | The drawing of each experiment on the page |
| [tools/preview.py](tools/preview.py) | Renders any experiment's drawing to a PNG, without a browser |
| [tools/board_rate.py](tools/board_rate.py) | Records the board's telemetry and measures its real rate, gaps and update rate |
| [web/app.js](web/app.js) | Experiment list, board connection, simulator, drawing, the Make panel |
| [firmware/project.yaml](firmware/project.yaml) | The board firmware, for the [Atech SDK](https://pypi.org/project/atech/) |
