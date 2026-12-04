"""The effect catalogue: every building block the planner may put in an experiment.

One source of truth. The server shows it to Claude and checks plans against it;
the browser gets it from /api/catalog and pairs each id with its implementation
in web/engine.js (tests/test_engine.py fails if one is missing).
"""

from __future__ import annotations

# What the firmware in firmware/project.yaml gives the website.
HARDWARE = """\
Inputs
- distance: time-of-flight sensor, 20 mm to about 4000 mm, 15 readings a second. A REAL measurement \
of how far the nearest thing in front of the board is (a wall, a hand, a book).
- tilt / shake / spin: 6-axis motion sensor (acceleration in g, rotation in deg/s). REAL.
- mic: microphone, loudness of the room. REAL but uncalibrated.
- beacon: how loudly the microphone hears the quiet fixed tone of a SECOND board (or of the laptop). \
The nearer the other board, the louder: this is how two boards sense each other. REAL, relative (0-100 %).
- knob: endless rotary knob, counts clicks up and down, starts at 0, with a light ring.
- button 1, button 2: push buttons, each with its own coloured light.
- button 3: pressing the knob down. Use it as the third button.
Outputs
- LED grid: 3 x 3 coloured pixels.
- motor: one small DC motor with an off-centre weight on its shaft: spinning makes the board buzz \
(vibration), harder the faster it spins.
- speaker: tones. The laptop also plays the sounds, including clicks and noise.
- the web page: big readouts, a live chart, a status line, and a coloured "beaker".
Not available: temperature, voltage, current, light, pressure, magnetic-field or pH sensors, a camera, a heater.
Two boards: a class may have several boards. A second board needs no laptop: holding its knob for \
2 s makes it a "pole" that hums the beacon tone and buzzes harder as the first board comes near.
"""

SOURCES = ["knob", "distance", "beacon", "tilt", "mic", "shake", "spin", "time"]
INDICATORS = ["universal", "litmus", "phenolphthalein", "methyl_orange", "bromothymol_blue", "red_cabbage"]
ELEMENTS = ["none", "Na", "K", "Cu", "Li", "Ca", "Sr", "Ba", "B"]
FX = ["none", "fizz", "precipitate", "flash", "explode", "heat", "cool", "smoke", "glow"]


def N(default, lo, hi, desc):
    return {"type": "num", "def": default, "min": lo, "max": hi, "desc": desc}


def E(options, default, desc):
    return {"type": "enum", "options": list(options), "def": default, "desc": desc}


def C(default, desc):
    return {"type": "color", "def": default, "desc": desc}


def B(default, desc):
    return {"type": "bool", "def": default, "desc": desc}


def T(default, desc):
    return {"type": "text", "def": default, "desc": desc}


def fx(id, cat, name, desc, real, **params):
    return {"id": id, "cat": cat, "name": name, "desc": desc, "real": real, "params": params}


EFFECTS = [
    # ------------------------------------------------------------ chemistry
    fx("flame", "chemistry", "Flame / flame test",
       "LED grid flickers like a flame, red and yellow by default. Set `element` for a flame-test colour. "
       "A reagent with a flame_color recolours it for 8 s when its button is pressed.",
       "simulated",
       element=E(ELEMENTS, "none", "flame-test element; none = use color1/color2"),
       color1=C("#ff3d00", "first flame colour"),
       color2=C("#ffc400", "second flame colour"),
       intensity_source=E(["fixed"] + SOURCES, "fixed", "what sets the flame size (knob = fuel/oxygen valve)"),
       blow_out=B(False, "a blow at the microphone puts it out; any button relights"),
       crackle=B(True, "crackling sound")),
    fx("reagents", "chemistry", "Reagents (a button pours one)",
       "The beaker. Each entry of the plan's `reagents` is poured in by its button; the plan's `reactions` say "
       "which mixtures give which colour and effect. Use it for any 'add A, then B' experiment. Needs `reagents`.",
       "simulated",
       base_color=C("#9fd8ff", "colour of the empty/starting solution"),
       mix_time_s=N(1.5, 0.1, 10, "seconds a colour change takes"),
       reset_by=E(["shake", "none"], "shake", "shaking the board pours the beaker out")),
    fx("ph_indicator", "chemistry", "Acid-base indicator",
       "LED shows the colour of an indicator at the current pH. Knob moves the pH, or button 1 adds acid, "
       "button 2 adds base, button 3 (knob press) goes back to the start.",
       "simulated",
       indicator=E(INDICATORS, "universal", "which indicator"),
       source=E(["knob", "buttons"], "knob", "how the pH is changed"),
       start_ph=N(7, 0, 14, "pH at the start"),
       step=N(0.5, 0.1, 3, "pH change per knob click or button press")),
    fx("titration", "chemistry", "Titration",
       "Strong acid / strong base titration with a real pH curve. Each knob click adds titrant; the colour turns "
       "at the endpoint with a beep. Button 3 (knob press) starts again.",
       "simulated",
       analyte=E(["acid", "base"], "acid", "what is in the flask"),
       analyte_ml=N(25, 1, 100, "volume in the flask, mL"),
       analyte_molar=N(0.1, 0.001, 2, "its concentration, mol/L"),
       titrant_molar=N(0.1, 0.001, 2, "titrant concentration, mol/L"),
       ml_per_click=N(1, 0.05, 5, "mL added per knob click"),
       indicator=E(INDICATORS, "phenolphthalein", "indicator in the flask")),
    fx("thermo_reaction", "chemistry", "Exothermic / endothermic reaction",
       "While its gate is on, a simulated temperature rises (or falls) and relaxes back: colour goes blue to red, "
       "the chart shows the curve. Gate it with latch or pulse.",
       "simulated",
       delta_c=N(25, -40, 120, "peak temperature change, negative = endothermic"),
       start_c=N(25, -20, 100, "starting temperature"),
       rise_s=N(3, 0.2, 60, "seconds to reach the peak"),
       decay_s=N(20, 1, 300, "seconds to relax back")),
    fx("reaction_rate", "chemistry", "Reaction rate (temperature, catalyst)",
       "Bubbles and clicks at a rate that doubles every 10 C. A catalyst button multiplies it.",
       "simulated",
       temp_source=E(["knob", "fixed"], "knob", "knob = 5 C per click from base_temp_c"),
       base_temp_c=N(25, 0, 100, "temperature at knob 0"),
       base_rate=N(2, 0.1, 30, "bubbles per second at 25 C"),
       catalyst_button=N(0, 0, 3, "button that adds the catalyst (toggle), 0 = none"),
       catalyst_factor=N(5, 1, 50, "how many times faster with the catalyst"),
       color=C("#80d8ff", "solution colour")),
    fx("explosion", "chemistry", "Explosion / pop",
       "On its gate: white flash, bang, strong vibration, then smoke. Gate it with pulse.",
       "simulated",
       color=C("#ff6d00", "fireball colour"),
       power=N(1, 0.1, 1, "strength"),
       smoke=B(True, "smoke afterwards")),
    fx("fizz", "chemistry", "Fizzing",
       "Sparkling pixels and popping clicks while the gate is on (gas being produced).",
       "simulated",
       color=C("#b3e5fc", "liquid colour"),
       rate=N(12, 1, 60, "bubbles per second")),
    fx("color_change", "chemistry", "Colour change / clock reaction",
       "While the gate is on the colour goes from one to the other: gradually (rusting, oxidation) or suddenly "
       "after a delay (clock reaction). Gate off resets.",
       "simulated",
       color_from=C("#e3f2fd", "starting colour"),
       color_to=C("#1a237e", "final colour"),
       mode=E(["gradual", "sudden"], "gradual", "sudden = wait delay_s, then switch at once"),
       seconds=N(6, 0.2, 120, "duration of a gradual change"),
       delay_s=N(5, 0, 120, "wait before a sudden change")),
    fx("equilibrium", "chemistry", "Shifting equilibrium",
       "Colour slides between two species as the knob changes the temperature, 5 C per click from 25 C "
       "(Le Chatelier), e.g. NO2/N2O4 or CoCl2.",
       "simulated",
       color_cold=C("#f5f5f5", "colour at t_low"),
       color_hot=C("#8d3b00", "colour at t_high"),
       t_low=N(0, -50, 100, "temperature of the cold end"),
       t_high=N(60, -50, 200, "temperature of the hot end")),
    fx("state_of_matter", "chemistry", "States of matter",
       "Particles on the grid: fixed lattice (solid), slow flow (liquid), fast random jumps (gas). "
       "The knob is the burner.",
       "simulated",
       start_c=N(-20, -273, 1000, "temperature at knob 0"),
       step_c=N(10, 1, 200, "C per knob click"),
       melt_c=N(0, -273, 3000, "melting point"),
       boil_c=N(100, -273, 5000, "boiling point"),
       color=C("#40c4ff", "particle colour")),
    fx("diffusion", "chemistry", "Diffusion",
       "While the gate is on a colour spreads from one corner over the whole grid; hotter = faster.",
       "simulated",
       color=C("#aa00ff", "colour of the substance"),
       temp_source=E(["fixed", "knob"], "fixed", "knob = 5 C per click from 25 C; hotter spreads faster"),
       seconds=N(10, 1, 120, "time to fill the grid at 25 C")),
    fx("gas_pressure", "chemistry", "Gas pressure (Boyle's law)",
       "A hand or a book in front of the distance sensor is the piston: smaller volume, more particle hits, "
       "higher pressure (P = k/V).",
       "simulated",
       volume_source=E(["distance", "knob"], "distance", "what is the piston"),
       near_mm=N(50, 20, 1000, "distance for the smallest volume"),
       far_mm=N(400, 50, 3000, "distance for the largest volume"),
       color=C("#69f0ae", "particle colour"),
       sound=B(True, "pitch follows pressure")),
    fx("half_life", "chemistry", "Half-life / decay",
       "Nine nuclei decay at random with the given half-life; a click per decay; the chart shows N against time.",
       "simulated",
       half_life_s=N(5, 0.5, 120, "half-life in seconds"),
       restart_button=N(1, 1, 3, "button that starts again"),
       color=C("#76ff03", "colour of an undecayed nucleus")),
    # -------------------------------------------------------------- physics
    fx("force_field", "physics", "Magnetic, gravitational or electric force (stronger when nearer)",
       "A force that grows as two things near each other: stronger vibration, brighter light, higher tone. "
       "Use for magnets, gravity, Coulomb force. proximity=sound: two students each hold a board and bring "
       "them together (the second board is a pole, see Two boards). proximity=distance: one board and a wall or hand.",
       "the nearness is real, the force is simulated",
       kind=E(["magnet_repel", "magnet_attract", "gravity", "electric", "generic"], "magnet_repel", "sets the readout label"),
       proximity=E(["sound", "distance"], "sound", "sound = another board's beacon tone; distance = the distance sensor"),
       law=E(["inverse_square", "inverse", "linear"], "inverse_square", "how force depends on distance"),
       near_mm=N(40, 20, 1000, "distance of full force (proximity=distance only)"),
       far_mm=N(500, 50, 4000, "distance where the force is gone (proximity=distance only)"),
       color=C("#ff1744", "light colour"),
       vibrate=B(True, "vibration follows the force"),
       sound=B(False, "pitch follows the force (laptop speaker only when proximity=sound)")),
    fx("reaction_force", "physics", "Reaction force (Newton's third law)",
       "Push the board toward a wall: the faster the approach and the nearer the wall, the harder it kicks back "
       "(vibration and flash).",
       "distance and speed are real, the kick is simulated",
       contact_mm=N(100, 20, 1000, "distance that counts as touching the wall"),
       sensitivity=N(1, 0.1, 5, "kick per unit of approach speed"),
       color=C("#ffab00", "flash colour")),
    fx("spring", "physics", "Spring (Hooke's law)",
       "The gap to a wall is a spring: F = k x from the rest length. Bar, tone and vibration follow F.",
       "distance is real, the spring is simulated",
       rest_mm=N(250, 50, 2000, "rest length"),
       k_n_per_m=N(20, 1, 500, "spring constant, N/m"),
       max_mm=N(200, 20, 1000, "largest compression or stretch shown")),
    fx("geiger", "physics", "Geiger counter / radiation",
       "Random clicks whose rate follows the inverse-square law with distance from the 'source'. Holding "
       "button 1 / 2 / 3 (3 = knob press) puts paper / aluminium / lead in the way.",
       "distance is real, the radiation is simulated",
       strength=N(20, 1, 200, "counts per second at 10 cm"),
       background=N(0.5, 0, 5, "background counts per second"),
       shields=B(True, "buttons act as shielding")),
    fx("doppler", "physics", "Doppler effect",
       "A steady tone whose pitch rises while the board approaches a wall and falls while it moves away.",
       "speed is real, the pitch shift is exaggerated",
       base_hz=N(440, 100, 2000, "tone at rest"),
       exaggeration=N(40, 1, 300, "how much the hand speed is multiplied")),
    fx("sonar", "physics", "Sonar / echo ranging",
       "Beeps faster as the target gets nearer; shows the distance and the echo time 2d / 343 m/s.",
       "real measurement (by light, shown as sound)",
       max_mm=N(1500, 100, 4000, "longest range")),
    fx("motion_graph", "physics", "Motion graphs (distance, speed)",
       "Plots distance and speed against time: walk in front of the sensor, or let a cart roll.",
       "real measurement",
       show=E(["both", "distance", "velocity"], "both", "what to plot")),
    fx("tilt_ball", "physics", "Ball on a slope",
       "A ball of light rolls over the grid as the board is tilted (a = g sin θ) and clicks off the walls.",
       "tilt is real, the ball is simulated",
       friction=N(0.3, 0, 2, "rolling friction"),
       color=C("#ffffff", "ball colour")),
    fx("inclinometer", "physics", "Slope angle / friction coefficient",
       "Shows the slope angle, g sin θ and tan θ. Press the record button when an object starts to slide: μ = tan θ.",
       "real measurement",
       record_button=N(1, 1, 3, "button that records μ")),
    fx("free_fall", "physics", "Free fall / weightlessness",
       "Detects weightlessness when the board is dropped or tossed (onto something soft), times it and "
       "computes h = ½ g t².",
       "real measurement",
       min_ms=N(80, 30, 500, "shortest fall that counts")),
    fx("impact", "physics", "Collision / impact",
       "A knock or a collision flashes the grid in proportion to the peak acceleration and reports F = m a.",
       "real measurement",
       mass_kg=N(0.2, 0.01, 50, "mass used for F = m a"),
       color=C("#ffffff", "flash colour")),
    fx("pendulum", "physics", "Pendulum",
       "Hang the board on a string: times the swings, shows the period T, and g = 4π²L/T² if the length is given.",
       "real measurement",
       length_cm=N(0, 0, 500, "string length; 0 = compute the length from T instead")),
    fx("centripetal", "physics", "Circular motion / centripetal acceleration",
       "On a turntable or a salad spinner: a = ω² r from the measured rotation.",
       "real measurement",
       radius_cm=N(10, 1, 200, "distance from the axis")),
    fx("seismograph", "physics", "Seismograph / vibration",
       "Plots vibration of the table; beeps over the threshold.",
       "real measurement",
       threshold_g=N(0.15, 0.02, 2, "alarm level in g")),
    fx("energy", "physics", "Mechanical energy (potential, kinetic)",
       "Sensor pointing at the floor: height gives m g h, speed gives ½ m v². Blue pixels = potential, red = kinetic.",
       "real measurement",
       mass_kg=N(0.2, 0.01, 50, "mass"),
       max_height_cm=N(100, 10, 400, "height for a full bar")),
    fx("sound_meter", "physics", "Loudness",
       "Loudness at the microphone as a bar, with a warning level.",
       "real measurement (uncalibrated)",
       threshold=N(70, 5, 100, "warning level, %")),
    fx("tone_generator", "physics", "Pitch and frequency",
       "Knob changes the frequency of a tone; shows f, period and wavelength (v = f λ).",
       "real sound",
       base_hz=N(220, 50, 2000, "frequency at knob 0"),
       step=E(["semitone", "10hz", "octave"], "semitone", "change per knob click")),
    fx("resonance", "physics", "Resonance",
       "Knob sets a driving frequency; amplitude (vibration, brightness) peaks at the natural frequency.",
       "simulated",
       natural_hz=N(440, 50, 2000, "natural frequency"),
       start_hz=N(300, 20, 2000, "driving frequency at knob 0"),
       hz_per_click=N(10, 1, 100, "change per knob click"),
       q=N(8, 1, 50, "sharpness of the peak")),
    fx("beats", "physics", "Beats",
       "Two close tones; the light pulses at the beat frequency |f1 − f2|. Knob changes f2 by 1 Hz per click.",
       "real sound (both tones on the laptop, one on the board)",
       f1_hz=N(440, 100, 1500, "first tone"),
       start_diff_hz=N(4, 0, 30, "f2 − f1 at knob 0")),
    fx("wave", "physics", "Waves (v = f λ)",
       "A wave travels across the grid; knob changes its frequency.",
       "simulated",
       start_hz=N(1, 0.2, 5, "frequency at knob 0"),
       color=C("#00b0ff", "wave colour")),
    fx("color_mixing", "physics", "Mixing primary colours",
       "Buttons 1 / 2 / 3 (3 = knob press) switch red / green / blue light on and off (additive), or cyan / magenta / yellow "
       "filters (subtractive).",
       "real light",
       mode=E(["additive", "subtractive"], "additive", "light or pigment")),
    fx("circuit", "physics", "Circuit (switches, Ohm's law)",
       "Buttons 1 and 2 are switches, the grid is the bulb, the knob is a variable resistor: I = V / R.",
       "simulated",
       mode=E(["single", "series", "parallel"], "single", "how the switches are wired"),
       voltage=N(3, 0.5, 24, "battery voltage"),
       r_bulb=N(10, 1, 200, "bulb resistance, ohm"),
       r_per_click=N(5, 0, 100, "rheostat ohm per knob click"),
       load=E(["bulb", "motor", "both"], "bulb", "what the circuit drives")),
    fx("reaction_time", "physics", "Reaction time",
       "Button 1 arms it; after a random wait the grid turns green; press again. Shows the time and how far "
       "a ruler would have fallen.",
       "real measurement"),
    fx("lightning", "physics", "Lightning and thunder (speed of sound)",
       "On its gate: a flash, then thunder after distance / 343 m/s. Knob sets how far the storm is. Gate with pulse.",
       "simulated",
       km_per_click=N(0.5, 0.1, 5, "km per knob click"),
       start_km=N(1, 0.1, 20, "distance at knob 0")),
    # -------------------------------------------------------------- general
    fx("stopwatch", "general", "Stopwatch",
       "A button starts and stops it; button 3 (knob press) resets.",
       "real measurement",
       button=N(1, 1, 2, "start / stop button")),
    fx("motor_drive", "general", "Motor",
       "Spins the motor while the gate is on (fan, energy conversion, stirring).",
       "real",
       source=E(["fixed"] + SOURCES, "fixed", "what sets the speed"),
       max=N(1, 0.1, 1, "top speed, 0 to 1")),
    fx("map", "general", "Custom mapping (sensor → output)",
       "Generic: any input drives any output between two limits. Use it when no other effect fits.",
       "depends on the source",
       source=E(SOURCES, "distance", "input"),
       in_min=N(0, -1000, 5000, "input value that gives 0"),
       in_max=N(100, -1000, 5000, "input value that gives full (may be below in_min to invert)"),
       target=E(["led_brightness", "led_hue", "led_bar", "vibration", "motor", "tone"], "led_bar", "output"),
       color=C("#00e5ff", "colour for the LED targets"),
       label=T("", "readout label"),
       unit=T("", "readout unit")),
    fx("alarm", "general", "Threshold alarm",
       "Flashes, beeps or vibrates while an input is above (or below) a threshold.",
       "depends on the source",
       source=E(SOURCES, "mic", "input"),
       threshold=N(70, -1000, 5000, "trigger level"),
       direction=E(["above", "below"], "above", "which side triggers"),
       color=C("#ff1744", "flash colour"),
       sound=B(True, "beep"),
       vibrate=B(False, "vibrate"),
       label=T("", "message shown while triggered")),
    fx("light", "general", "Light",
       "Plain LED pattern while the gate is on.",
       "real light",
       mode=E(["solid", "blink", "pulse", "rainbow", "sparkle"], "solid", "pattern"),
       color=C("#ffffff", "colour"),
       hz=N(1, 0.1, 20, "speed of blink / pulse")),
    fx("sound", "general", "Sound cue",
       "Plays a sound when the gate turns on.",
       "real sound",
       mode=E(["beep", "rising", "falling", "buzz", "alarm"], "beep", "which sound"),
       hz=N(660, 80, 3000, "pitch")),
]

BY_ID = {e["id"]: e for e in EFFECTS}

CATALOG = {"effects": EFFECTS, "fx": FX, "elements": ELEMENTS, "indicators": INDICATORS}


def render_for_prompt() -> str:
    """The catalogue as text for the system prompt (stable: no timestamps)."""
    out = []
    for cat in ("chemistry", "physics", "general"):
        out.append(f"## {cat}")
        for e in EFFECTS:
            if e["cat"] != cat:
                continue
            out.append(f"- `{e['id']}` ({e['name']}) [{e['real']}]: {e['desc']}")
            for name, p in e["params"].items():
                if p["type"] == "num":
                    spec = f"number {p['min']}..{p['max']}, default {p['def']}"
                elif p["type"] == "enum":
                    spec = "one of " + "|".join(p["options"]) + f", default {p['def']}"
                elif p["type"] == "bool":
                    spec = f"true|false, default {'true' if p['def'] else 'false'}"
                elif p["type"] == "color":
                    spec = f"#rrggbb, default {p['def']}"
                else:
                    spec = "short text"
                out.append(f"    - {name}: {spec}. {p['desc']}")
    return "\n".join(out)
