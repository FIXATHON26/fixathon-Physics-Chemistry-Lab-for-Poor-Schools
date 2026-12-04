"""Ready-made experiments.

Three jobs: one-click chips on the page, the answer when no Claude credentials
are configured (matched on `keys`, which hold English and Chinese words), and
tests. Same shape as a plan from Claude after server.normalize_plan().
"""

from __future__ import annotations


def _plan(id, keys, title, subject, summary, honesty, setup, controls, effects, steps, explanation,
          questions, spoken, reagents=(), reactions=()):
    return {
        "id": id, "keys": keys, "title": title, "subject": subject, "summary": summary,
        "honesty": honesty, "setup": setup,
        "controls": [{"control": c, "role": r} for c, r in controls],
        "reagents": [dict(zip(("button", "name", "color", "flame_color"), r)) for r in reagents],
        "reactions": [dict(zip(("needs", "color", "fx", "note"), r)) for r in reactions],
        "effects": [{"effect": e, "gate": g, "params": p, "why": w} for e, g, p, w in effects],
        "steps": steps, "explanation": explanation, "questions": questions, "spoken_reply": spoken,
    }


PRESETS = [
    _plan(
        "flame_test", ["flame", "burn", "combustion", "焰色", "火焰", "燃烧"],
        "Flame test", "chemistry",
        "The light grid is a burner flame. The two buttons and the knob press are wires dipped in three "
        "metal salts: each turns the flame the colour of its metal.",
        "All simulated: there is no real flame. The colours are those of the real flame tests.",
        ["Lay the board flat with the light grid facing the class.",
         "Label the two buttons and the knob: sodium chloride, copper sulfate, potassium chloride."],
        [("button1", "Sodium chloride, NaCl → yellow"), ("button2", "Copper sulfate, CuSO₄ → green"),
         ("button3", "Knob press: potassium chloride, KCl → lilac"),
         ("mic", "Blow at the microphone to put the flame out; any button relights it")],
        [("flame", "always", {"blow_out": True}, "a red and yellow flame that the buttons recolour")],
        ["Look at the flame with no sample in it.", "Have the class guess each salt's colour, then press its button.",
         "After 8 seconds the flame goes back: the sample on the wire has burnt away.",
         "Ask: why do fireworks come in different colours?"],
        "Heat lifts electrons in the metal ions to higher energy levels. Falling back, they give out light of "
        "set wavelengths: sodium at 589 nm (yellow), copper green, potassium lilac (seen best through blue cobalt glass).",
        ["Why is potassium's flame viewed through blue cobalt glass?", "Is a flame test a physical or a chemical change?"],
        "The flame test is ready. The two buttons and the knob press are sodium, copper and potassium.",
        reagents=[(1, "Sodium chloride", "#ffc400", "#ffc400"), (2, "Copper sulfate", "#1de9b6", "#1de9b6"),
                  (3, "Potassium chloride", "#c58cff", "#c58cff")],
    ),
    _plan(
        "magnet", ["magnet", "repel", "attract", "coulomb", "gravity", "磁", "斥力", "引力", "库仑", "万有引力"],
        "Two magnets: force and distance", "physics",
        "Two students each hold a board as a magnet. One hums a quiet fixed tone and the other listens for just "
        "that tone: the nearer they are, the louder it hears it, the harder it buzzes and the brighter it glows.",
        "The nearness is a real measurement (how loudly one board hears the other). The magnetic force is "
        "simulated from it with an inverse-square law.",
        ["The second board needs no laptop, only a power bank: hold its knob down for 2 seconds until the grid "
         "turns red. It is now a pole (2 more seconds turns it blue, once more turns it off).",
         "The board on the laptop is run by this page.",
         "Stand the two students a metre apart and keep quiet for a few seconds, so the boards learn the room's noise.",
         "With only one board: tick \"Laptop plays the other board's tone\" and bring the board to the laptop speaker."],
        [("beacon", "The gap between the two magnets (the other board sounds louder = nearer)")],
        [("force_field", "always", {"kind": "magnet_repel", "proximity": "sound", "law": "inverse_square"},
          "the nearer, the stronger the push")],
        ["Walk slowly together from a metre apart and feel the buzz change in your hand.",
         "Stop at arm's length, half an arm, and almost touching. Read the force each time.",
         "When the gap halves, about how many times bigger is the force?",
         "Look at the chart: the force does not grow evenly with nearness."],
        "The force between magnetic poles falls off quickly with distance. Here it follows an inverse-square "
        "law: halve the distance and the force is four times as large.",
        ["How would the chart differ if the force were inversely proportional to distance, not to its square?",
         "Which other forces follow an inverse-square law?"],
        "The magnet experiment is ready. Hold the other board's knob for two seconds to make it a pole, "
        "then bring the two boards together.",
    ),
    _plan(
        "third_law", ["reaction force", "third law", "newton", "反作用", "牛顿第三", "作用力"],
        "Action and reaction", "physics",
        "Push the board toward a wall: the faster you push and the nearer you get, the harder the board kicks back.",
        "Distance and approach speed are real measurements. The kick is simulated.",
        ["Point the distance sensor at a wall.", "Push the board at the wall as if pushing the wall, stopping within 10 cm."],
        [("distance", "The gap between hand and wall; how fast it shrinks is how hard you push")],
        [("reaction_force", "always", {"contact_mm": 100}, "a faster hit kicks back harder")],
        ["Push slowly at the wall: a faint buzz.", "Push fast: a much stronger one.",
         "Compare the two \"last impact speed\" readings.", "Discuss: you push the wall, and the wall pushes you."],
        "Newton's third law: when two bodies interact, the forces on them are equal in size, opposite in "
        "direction, and act along the same line.",
        ["Why does a person pushing a wall move back while the wall stays put?", "Which pair of forces lifts a rocket?"],
        "The reaction force experiment is ready. Push the board toward a wall: the faster, the harder the kick.",
    ),
    _plan(
        "titration", ["titration", "titrate", "neutrali", "滴定", "中和"],
        "Acid-base titration", "chemistry",
        "The knob is the burette tap: each click adds 1 mL of sodium hydroxide to hydrochloric acid with "
        "phenolphthalein in it. At the endpoint the colour jumps.",
        "All simulated. The pH curve is calculated with the real formula for a strong acid and a strong base.",
        ["The light grid is the solution in the flask.", "Turn the knob clockwise to add titrant; press it to start again."],
        [("knob", "Burette: 1 mL of 0.1 mol/L NaOH per click"), ("button3", "Knob press: refill and start again")],
        [("titration", "always", {"analyte": "acid", "analyte_ml": 25, "analyte_molar": 0.1, "titrant_molar": 0.1,
                                  "ml_per_click": 1, "indicator": "phenolphthalein"}, "a real pH curve")],
        ["Add 20 mL quickly and watch how slowly the pH moves.", "Near 25 mL, go one click at a time.",
         "Read the volume when the colour turns pink and the board beeps.", "Find the jump on the pH chart."],
        "H⁺ + OH⁻ → H₂O. At the equivalence point the moles of acid and base are equal. Near it, a single "
        "drop of base takes the pH from about 4 to about 10, and phenolphthalein goes from colourless to pink.",
        ["Why add the titrant drop by drop near the endpoint?",
         "If the acid's concentration were unknown, how would the endpoint volume give it?"],
        "The titration is ready. Turn the knob to add sodium hydroxide; the colour change is the endpoint.",
    ),
    _plan(
        "indicator", ["indicator", "phenolphthalein", "litmus", "acid", "base", "alkali",
                      "指示剂", "酚酞", "酸碱", "石蕊"],
        "Acids, bases and an indicator", "chemistry",
        "The two buttons and the knob press are three reagents: hydrochloric acid, sodium hydroxide and "
        "phenolphthalein. A press pours one into the beaker, and the light grid shows the solution's colour.",
        "All simulated. The colours match the real experiment.",
        ["Label the two buttons and the knob: hydrochloric acid, sodium hydroxide, phenolphthalein.",
         "Shake the board to pour the solution away and start again."],
        [("button1", "Add hydrochloric acid"), ("button2", "Add sodium hydroxide"),
         ("button3", "Knob press: add phenolphthalein"), ("shake", "Shake the board: empty the beaker")],
        [("reagents", "always", {"base_color": "#cfe8ff", "mix_time_s": 1.2}, "a button is a reagent")],
        ["Add sodium hydroxide, then phenolphthalein: the solution turns pink.",
         "Add hydrochloric acid: the pink fades and heat is given out.",
         "Empty the beaker; add only acid and phenolphthalein: no colour.",
         "Have the class predict what a different order would give."],
        "Phenolphthalein is pink in a basic solution (pH above 8.2) and colourless in acidic and neutral ones. "
        "An acid and a base neutralise to a salt and water, giving out heat.",
        ["Why can't phenolphthalein tell an acidic solution from a neutral one?", "What happens to the ions in neutralisation?"],
        "The indicator experiment is ready. The two buttons are acid and base; press the knob for phenolphthalein.",
        reagents=[(1, "Hydrochloric acid", "#e8f4ff", ""), (2, "Sodium hydroxide", "#e8f4ff", ""),
                  (3, "Phenolphthalein", "#f2f2f2", "")],
        reactions=[([2, 3], "#ff2d95", "glow", "A basic solution turns phenolphthalein pink"),
                   ([1, 2], "#e8f4ff", "heat", "Acid and base neutralise and give out heat"),
                   ([1, 2, 3], "#eef3f7", "heat", "The acid has neutralised the base: the pink is gone")],
    ),
    _plan(
        "hydrogen", ["hydrogen", "explosion", "explode", "pop test", "zinc", "氢气", "爆鸣", "爆炸", "锌"],
        "Making hydrogen and the pop test", "chemistry",
        "Button 1 drops in zinc, button 2 pours in dilute sulfuric acid, and hydrogen bubbles off. "
        "The knob press is a lit match: the hydrogen pops.",
        "All simulated. Real hydrogen explosions are dangerous; this one can be repeated safely.",
        ["Label the two buttons and the knob: zinc, dilute sulfuric acid, match.",
         "Put the board on a desk; students can rest a hand beside it to feel the bang."],
        [("button1", "Add zinc"), ("button2", "Pour in dilute sulfuric acid"),
         ("button3", "Knob press: light it"), ("shake", "Shake the board: start again")],
        [("reagents", "always", {"base_color": "#dfefff"}, "three steps, three buttons")],
        ["Zinc alone: nothing happens.", "Add the acid: a stream of bubbles.", "Light it: a pop.",
         "Discuss: what if you lit it before any hydrogen had collected?"],
        "Zn + H₂SO₄ → ZnSO₄ + H₂↑. Mixed with air and lit, hydrogen burns at once: 2H₂ + O₂ → 2H₂O, "
        "releasing a great deal of heat in an instant.",
        ["Why must hydrogen be tested for purity before it is lit?", "What type of reaction makes the hydrogen?"],
        "The hydrogen experiment is ready. Press zinc, then acid, then press the knob to light it.",
        reagents=[(1, "Zinc", "#b0b8c0", ""), (2, "Dilute sulfuric acid", "#e8f4ff", ""), (3, "Match", "#ff6d00", "")],
        reactions=[([1, 2], "#dfefff", "fizz", "Zinc reacts with the acid: hydrogen bubbles off"),
                   ([1, 2, 3], "#ffd9b0", "explode", "The hydrogen is lit: pop!")],
    ),
    _plan(
        "pendulum", ["pendulum", "period", "swing", "单摆", "摆", "周期"],
        "Measuring g with a pendulum", "physics",
        "Hang the board on a string as the bob. The motion sensor times the swings and works out g.",
        "A real measurement: the period comes from the rotation sensor. You measure the string and tell me its length.",
        ["Hang the board on about 50 cm of string from a desk edge or a door frame, with slack in the USB cable.",
         "Measure from the pivot to the middle of the board.", "Pull it aside no more than 10° and let go."],
        [("shake", "The board itself is the bob")],
        [("pendulum", "always", {"length_cm": 50}, "times the period and computes g")],
        ["Let it swing at least five times and read the period.", "Halve the string and measure again: what is the period now?",
         "Try a wider swing: does the period change?", "Compare with the textbook's 9.8 m/s²."],
        "For small swings the period is T = 2π√(L/g): it depends only on the length and on gravity, "
        "not on the mass or the size of the swing.",
        ["If the length is four times as long, how many times as long is the period?",
         "Would the same pendulum swing faster or slower on the Moon?"],
        "The pendulum is ready. Hang the board and let it swing; I will time it.",
    ),
    _plan(
        "free_fall", ["free fall", "falling", "weightless", "drop", "自由落体", "下落", "失重", "重力加速度"],
        "Free fall", "physics",
        "Drop the board from a known height onto something soft. The sensor times how long it is weightless, "
        "and h = ½gt² gives the height it fell.",
        "A real measurement. It must land on a pillow or thick clothing, and the USB cable must be long "
        "enough (or run the board from a power bank).",
        ["Put a pillow on the floor.", "Hold the board flat, about 50 cm up, and let go."],
        [("shake", "In free fall the total acceleration reads close to 0")],
        [("free_fall", "always", {}, "times the fall")],
        ["Drop it from 30 cm; read the time and the height worked out from it.",
         "Drop it from 60 cm: did the time double?", "Toss it gently up and catch it: how long was it weightless?"],
        "A freely falling body feels only gravity, so the accelerometer reads close to 0 (weightlessness). "
        "The height fallen is h = ½gt²: the time goes as the square root of the height.",
        ["Why does the accelerometer read 0 while falling, and not 9.8?",
         "If the height is four times as great, how many times as long is the fall?"],
        "Free fall is ready. Put a pillow underneath before you let go.",
    ),
    _plan(
        "geiger", ["radiation", "radioactiv", "geiger", "shield", "辐射", "放射", "盖革", "射线"],
        "Radioactivity and shielding", "physics",
        "Imagine a radioactive source on the wall. The board is a Geiger counter: the nearer it is, the faster it "
        "clicks. Holding a button puts paper, aluminium or lead in the way.",
        "Distance is a real measurement. The counts are simulated with an inverse-square law and random (Poisson) timing.",
        ["Stick a \"source\" mark on the wall and point the sensor at it.", "Label the two buttons and the knob: paper, aluminium, lead."],
        [("distance", "Distance to the source"), ("button1", "Hold = a sheet of paper"),
         ("button2", "Hold = aluminium"), ("button3", "Hold the knob = lead")],
        [("geiger", "always", {"strength": 20, "shields": True}, "count rate falls with the square of distance")],
        ["Note the count rate at 10 cm and at 20 cm.", "Double the distance: what fraction of the rate is left?",
         "Hold each shield in turn and compare.", "Walk right away: a few clicks remain. That is background radiation."],
        "Radiation from a point source falls with the square of the distance. Paper stops alpha particles, a few "
        "millimetres of aluminium stop beta particles, and gamma rays need thick lead.",
        ["Why are the counts random and not evenly spaced?", "Why is there lead in the door of a hospital X-ray room?"],
        "The Geiger counter is ready. Move toward the wall and the clicks come faster.",
    ),
    _plan(
        "circuit", ["circuit", "series", "parallel", "ohm", "resistance", "switch",
                    "电路", "串联", "并联", "欧姆", "电阻", "开关"],
        "A series circuit and Ohm's law", "physics",
        "Buttons 1 and 2 are two switches in series, the light grid is the bulb, and the knob is a variable resistor.",
        "All simulated: the board cannot measure real voltage or current.",
        ["Think of buttons 1 and 2 as two switches on the same wire.", "Clockwise on the knob = more resistance in the circuit."],
        [("button1", "Switch S₁"), ("button2", "Switch S₂"), ("knob", "Variable resistor, 5 Ω per click")],
        [("circuit", "always", {"mode": "series", "voltage": 3, "r_bulb": 10, "r_per_click": 5, "load": "bulb"}, "I = V / R")],
        ["Close one switch: the bulb stays off.", "Close both: it lights.",
         "Turn the knob to add resistance and watch the brightness and the current.",
         "Write down three pairs of R and I and check I = V / R."],
        "A series circuit has one path, so a break anywhere stops the current everywhere. "
        "At a fixed voltage the current is inversely proportional to the resistance.",
        ["In parallel, would one closed switch light the bulb?", "If the resistance doubles, what happens to the current?"],
        "The circuit is ready. The two buttons are switches in series and the knob is the resistor.",
    ),
    _plan(
        "states", ["state of matter", "states of matter", "melt", "boil", "freez", "evaporat",
                   "物态", "熔化", "沸腾", "三态", "融化"],
        "The three states of water", "chemistry",
        "The knob is a burner: each click is 10 °C. The particles on the grid go from a fixed pattern (ice) "
        "to flowing (water) to flying about (steam).",
        "All simulated.",
        ["Start at −20 °C and turn the knob clockwise to heat."],
        [("knob", "Heat or cool, 10 °C per click")],
        [("state_of_matter", "always", {"start_c": -20, "step_c": 10, "melt_c": 0, "boil_c": 100}, "particle motion follows temperature")],
        ["Look at how the particles sit at −20 °C.", "Heat past 0 °C: they start to flow.",
         "Heat past 100 °C: they fly apart.", "Turn the knob back and watch condensing and freezing."],
        "The hotter a substance, the faster its molecules move. In a solid they vibrate in place, in a liquid "
        "they flow past each other, and in a gas they move freely and far apart.",
        ["Do the molecules themselves change when the state changes?", "Why does steam take up so much more room than water?"],
        "The states of matter are ready. Turn the knob to heat the ice.",
    ),
    _plan(
        "resonance", ["resonance", "resonant", "natural frequency", "共振", "共鸣", "固有频率"],
        "Resonance", "physics",
        "The knob sets a driving frequency. As it nears the natural frequency of 440 Hz, the buzz and the "
        "brightness shoot up.",
        "All simulated. The amplitude follows the formula for a driven, damped oscillator.",
        ["Hold the board to feel it.", "Start at 300 Hz and turn the knob clockwise, 10 Hz per click."],
        [("knob", "Driving frequency, 10 Hz per click")],
        [("resonance", "always", {"natural_hz": 440, "start_hz": 300, "hz_per_click": 10, "q": 8}, "the resonance curve")],
        ["Raise the frequency slowly and trace the amplitude curve on the chart.",
         "Find the frequency of the biggest amplitude.", "Keep going: the amplitude drops again."],
        "When the driving frequency equals a system's natural frequency, the driven vibration is at its "
        "largest. That is resonance.",
        ["Why do soldiers break step on a bridge?", "What does more damping do to the resonance peak?"],
        "Resonance is ready. Turn the knob to find the frequency with the strongest buzz.",
    ),
]

BY_ID = {p["id"]: p for p in PRESETS}


def match(text: str) -> dict | None:
    """The preset whose keywords appear most in `text`, or None."""
    text = (text or "").lower()
    best, score = None, 0
    for p in PRESETS:
        s = sum(1 for k in p["keys"] if k.lower() in text)
        if s > score:
            best, score = p, s
    return best
