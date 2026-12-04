# Voice Lab: physics and chemistry experiments for schools with no lab

A teacher says what they want to show the class. Claude plans the experiment. One
small electronics board (an [Atech](https://atech.dev) Big Kit) acts it
out with lights, vibration and sound, or measures it for real.

> "Show a flame test" → the light grid becomes a flame; two buttons and the knob are
> three metal salts; each turns the flame its real colour.
>
> "Two magnets that push harder as they get closer" → two students hold a board each; the nearer the boards,
> the harder they buzz.

The page is in English; pick the speech language in the page, and Claude answers in whatever language the teacher speaks.

## How it works

```
 teacher's voice ──► browser (speech to text) ──► server.py ──► Claude
                                                                  │ plan: which effects, with what
                                                                  ▼ settings, plus the lesson steps
 board ◄── USB (Web Serial) ──► browser: effect engine, 30 frames a second
 sensors in, lights / motor / speaker out      readouts, live chart, on-screen simulator
```

- **Effects** are the building blocks: 44 of them in [catalog.py](catalog.py), such as
  `flame`, `reagents` (a button pours a reagent), `titration`, `force_field`, `pendulum`,
  `free_fall`, `geiger`, `circuit`. Claude picks a few and sets their parameters; it
  cannot run anything that is not in the catalogue.
- **Real or simulated**: every plan says which. A pendulum's period, a fall time and
  distance against time are measured. A flame, a magnet and every chemical are props
  that follow the real colours, numbers and laws.
- **The firmware is flashed once.** After that the page drives the board, so a new
  experiment starts in seconds and never needs a re-flash.
- **No board?** The page simulates one: sliders for the sensors, keys 1 / 2 / 3 for
  the buttons, arrow keys for the knob.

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

Chrome or Edge on a computer is required: the page uses Web Serial for the board and
the browser's speech recognition for the voice (which sends the audio to the browser
vendor's service). Without Claude credentials the page still works with the twelve
built-in experiments.

Settings: `LAB_MODEL` (default `claude-opus-5-5`), `LAB_EFFORT` (default `low`, for a
quick answer to a spoken request), `LAB_PORT`.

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
- **In a real browser.** Layout, voice recognition and Web Serial.
- **A live Claude request.** The request code follows the SDK's documented shapes and
  its fallback path is tested, but no plan has come back from the API yet.

## Files

| | |
|---|---|
| [server.py](server.py) | The page, the catalogue, and the Claude planner with its prompt |
| [catalog.py](catalog.py) | Every effect and its parameters: the one source of truth |
| [presets.py](presets.py) | Twelve built-in experiments |
| [web/engine.js](web/engine.js) | The effects: inputs in, one output frame out |
| [web/app.js](web/app.js) | Voice, board connection, simulator, drawing |
| [firmware/project.yaml](firmware/project.yaml) | The board firmware, for the [Atech SDK](https://pypi.org/project/atech/) |
