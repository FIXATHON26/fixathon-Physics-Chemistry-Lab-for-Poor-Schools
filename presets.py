"""Ready-made experiments.

Three jobs: the experiment list on the page, the answer when no Claude credentials
are configured (matched on `keys`, which hold English and Chinese words), and
tests. Same shape as a plan from Claude after server.normalize_plan().
"""

from __future__ import annotations


def _plan(id, keys, title, subject, summary, honesty, setup, controls, effects, steps, explanation,
          questions, spoken, reagents=(), reactions=(), pitfalls=()):
    return {
        "id": id, "keys": keys, "title": title, "subject": subject, "summary": summary,
        "honesty": honesty, "setup": setup,
        "controls": [{"control": c, "role": r} for c, r in controls],
        "reagents": [dict(zip(("button", "name", "color", "flame_color", "form"), tuple(r) + ("liquid",) * (5 - len(r))))
                     for r in reagents],
        "reactions": [dict(zip(("needs", "color", "fx", "note"), r)) for r in reactions],
        "effects": [{"effect": e, "gate": g, "params": p, "why": w} for e, g, p, w in effects],
        "steps": steps, "explanation": explanation, "questions": questions, "pitfalls": list(pitfalls),
        "spoken_reply": spoken,
    }


PRESETS = [
    _plan(
        "flame_test", ["flame", "burn", "combustion", "焰色", "火焰", "燃烧"],
        "Flame test", "chemistry",
        "The light grid is a burner flame. The two buttons and the knob press are wires dipped in three "
        "metal salts: each turns the flame the colour of its metal.",
        "All simulated: there is no real flame. The colours are those of the real flame tests.",
        ["Lay the board flat with the light grid facing the class.",
         "Label the two buttons and the knob: sodium chloride, copper sulfate, potassium chloride.",
         "To blow the flame out, tick \"Use laptop microphone\" under Sensors."],
        [("button1", "Sodium chloride, NaCl → yellow"), ("button2", "Copper sulfate, CuSO₄ → green"),
         ("button3", "Knob press: potassium chloride, KCl → lilac"),
         ("mic", "Blow at the laptop's microphone to put the flame out; any button relights it")],
        [("flame", "always", {"blow_out": True}, "a red and yellow flame that the buttons recolour")],
        ["Look at the flame with no sample in it.", "Guess each salt's colour, then press its button to check.",
         "After 8 seconds the flame goes back: the sample on the wire has burnt away.",
         "Now explain why fireworks come in different colours."],
        "Heat lifts electrons in the metal ions to higher energy levels. Falling back, they give out light of "
        "set wavelengths: sodium at 589 nm (yellow), copper green, potassium lilac (seen best through blue cobalt glass).",
        ["Why is potassium's flame viewed through blue cobalt glass?", "Is a flame test a physical or a chemical change?"],
        "The flame test is ready. The two buttons and the knob press are sodium, copper and potassium.",
        reagents=[(1, "Sodium chloride", "#ffc400", "#ffc400"), (2, "Copper sulfate", "#1de9b6", "#1de9b6"),
                  (3, "Potassium chloride", "#c58cff", "#c58cff")],
    ),
    _plan(
        "magnet", ["magnet", "repel", "attract", "coulomb", "gravitation", "磁", "斥力", "引力", "库仑", "万有引力"],
        "Two magnets: force and distance", "physics",
        "Two students each hold a board as a magnet and point them at each other. Walk together: the nearer "
        "the two boards, the harder they buzz and the brighter they glow.",
        "The gap is a real measurement, made by the distance sensor. The magnetic force is simulated from it "
        "with an inverse-square law.",
        ["The second board needs no laptop, only a power bank: hold its knob down for 2 seconds until the grid "
         "turns red. It is now a magnet pole (2 more seconds turns it blue, once more turns it off).",
         "The board on the laptop is run by this page.",
         "Stand a metre apart and point the distance sensors of the two boards at each other.",
         "With only one board: point it at a wall or at a friend's hand."],
        [("distance", "The gap between the two magnets")],
        [("force_field", "always", {"kind": "magnet_repel", "law": "inverse_square", "near_mm": 100, "far_mm": 600},
          "the nearer, the stronger the push")],
        ["Walk slowly together from a metre apart and feel the buzz change in your hand.",
         "Stop at 40 cm, 20 cm and 10 cm. Read the force each time.",
         "When the gap halves, about how many times bigger is the force?",
         "Look at the chart: the force does not grow evenly as you come nearer."],
        "The force between magnetic poles falls off quickly with distance. Here it follows an inverse-square "
        "law: halve the distance and the force is four times as large.",
        ["How would the chart differ if the force were inversely proportional to distance, not to its square?",
         "Which other forces follow an inverse-square law?"],
        "The magnet experiment is ready. Hold the other board's knob for two seconds to make it a magnet, "
        "then point the two boards at each other and walk together.",
    ),
    _plan(
        "third_law", ["reaction force", "third law", "反作用", "牛顿第三", "作用力"],
        "Action and reaction", "physics",
        "Push the board toward a wall: the faster you push and the nearer you get, the harder the board kicks back.",
        "Distance and approach speed are real measurements. The kick is simulated.",
        ["Point the distance sensor at a wall.", "Push the board at the wall as if pushing the wall, stopping within 10 cm."],
        [("distance", "The gap between hand and wall; how fast it shrinks is how hard you push")],
        [("reaction_force", "always", {"contact_mm": 100}, "a faster hit kicks back harder")],
        ["Push slowly at the wall: a faint buzz.", "Push fast: a much stronger one.",
         "Compare the two \"last impact speed\" readings.", "Feel it in your hand: you push the wall, and the wall pushes you."],
        "Newton's third law: when two bodies interact, the forces on them are equal in size, opposite in "
        "direction, and act along the same line.",
        ["Why does a person pushing a wall move back while the wall stays put?", "Which pair of forces lifts a rocket?"],
        "The reaction force experiment is ready. Push the board toward a wall: the faster, the harder the kick.",
    ),
    _plan(
        "titration", ["titration", "titrate", "neutrali", "burette", "滴定", "中和"],
        "Acid-base titration: find the endpoint", "chemistry",
        "The board is the burette, full of sodium hydroxide. Tilt it to open the tap: a little for single drops, "
        "more for a stream. The flask on the page holds 25 mL of hydrochloric acid with phenolphthalein. Where "
        "the drops land a pink cloud appears; shake the board to swirl the flask and it disappears, until one "
        "drop makes the pink stay. That drop is the endpoint. Get as close as you can.",
        "Your tilting and swirling are real. The chemistry is simulated with the real equations: the pH, the "
        "colours and the volume at the endpoint are what a real titration would give.",
        ["Hold the board level: the tap is closed.",
         "Tip it right over for a stream, just past level for single drops. Each drop clicks.",
         "Shake the board gently to swirl the flask."],
        [("tilt", "The burette tap: how far you tip the board"), ("shake", "Swirl the flask"),
         ("knob", "Add exactly 1 mL per click"), ("button3", "Knob press: refill and start again")],
        [("titration", "always", {"analyte": "acid", "analyte_ml": 25, "analyte_molar": 0.1, "titrant_molar": 0.1,
                                  "ml_per_click": 1, "tilt_ml_per_s": 1.5, "indicator": "phenolphthalein"},
          "a real pH curve, a real burette technique")],
        ["Predict: the acid and the base have the same concentration. How many mL of base will neutralise 25 mL of acid?",
         "Run in about 20 mL quickly. Watch the ions on the page: every OH⁻ that goes in meets an H⁺ and makes water.",
         "Look at the pH graph: after 20 mL, has the pH changed much? Why not?",
         "Now go drop by drop. After each drop, swirl. Stop at the first drop that leaves the flask pink.",
         "Read your volume and the verdict. Press the knob and try to beat your score.",
         "Look at the graph again: near 25 mL, how much does a single drop change the pH?"],
        "H⁺ + OH⁻ → H₂O. Every hydroxide ion that goes in removes one hydrogen ion, so the pH hardly moves while "
        "plenty of H⁺ is left. At the equivalence point the moles of base equal the moles of acid "
        "(25 mL × 0.1 mol/L = 2.5 mmol). Almost no H⁺ is left, so one drop of base jumps the pH from about 4 to "
        "about 10. Phenolphthalein changes colour inside that jump, at pH 8.2 to 10.",
        ["Why does the pH change so little at first and so suddenly at the end?",
         "If the base were twice as concentrated, at what volume would the endpoint be?",
         "Why must you swirl after every drop near the end?"],
        "The titration is ready. Tip the board to open the burette, and shake it to swirl the flask.",
        pitfalls=[
            "Pink that vanishes after a swirl is not the endpoint. A drop makes a pink cloud where it lands; the endpoint is the first drop whose pink stays after you swirl. If you stop at the first flash of pink, your volume reads too low.",
            "Tipping too far near the end. A stream adds many drops at once, and the whole jump in pH is less than one drop wide. When the volume is close to what you predicted, go back to just past level and one drop at a time; if the pink suddenly stays and deepens, you overshot.",
            "Not holding the board level at the start. The tap opens as soon as the board tips, so volume is added before you mean to. Lay it level before you start and tip it on purpose.",
        ],
    ),
    _plan(
        "indicator", ["indicator", "phenolphthalein", "litmus", "acid", "base", "alkali",
                      "指示剂", "酚酞", "酸碱", "石蕊"],
        "Acids, bases and an indicator", "chemistry",
        "The board is a small beaker in your hand. A button fills it with hydrochloric acid, sodium hydroxide "
        "or phenolphthalein; tilt the board to pour it into the big beaker on the page and watch the colour.",
        "Your pouring is real. The chemicals are simulated, with the colours of the real experiment.",
        ["Label the two buttons and the knob: hydrochloric acid, sodium hydroxide, phenolphthalein.",
         "Hold the board flat, like a beaker you do not want to spill."],
        [("button1", "Pick up hydrochloric acid"), ("button2", "Pick up sodium hydroxide"),
         ("button3", "Knob press: pick up phenolphthalein"), ("tilt", "Tilt the board: pour into the big beaker"),
         ("shake", "Shake hard with an empty hand: wash the big beaker out")],
        [("reagents", "always", {"base_color": "#cfe8ff", "mix_time_s": 1.2}, "pick, then pour")],
        ["Pick up sodium hydroxide and pour it in. Then pour in phenolphthalein: the solution turns pink.",
         "Now pour in hydrochloric acid: the pink fades and heat is given out.",
         "Wash the big beaker out. Pour in only acid and phenolphthalein: no colour.",
         "Predict what a different order would give, then try it."],
        "Phenolphthalein is pink in a basic solution (pH above 8.2) and colourless in acidic and neutral ones. "
        "An acid and a base neutralise to a salt and water, giving out heat.",
        ["Why can't phenolphthalein tell an acidic solution from a neutral one?", "What happens to the ions in neutralisation?"],
        "The indicator experiment is ready. Press a button to pick a liquid up, then tilt the board to pour it.",
        reagents=[(1, "Hydrochloric acid", "#e8f4ff", ""), (2, "Sodium hydroxide", "#e8f4ff", ""),
                  (3, "Phenolphthalein", "#f2f2f2", "")],
        reactions=[([2, 3], "#ff2d95", "glow", "A basic solution turns phenolphthalein pink"),
                   ([1, 2], "#e8f4ff", "heat", "Acid and base neutralise and give out heat"),
                   ([1, 2, 3], "#eef3f7", "heat", "The acid has neutralised the base: the pink is gone")],
    ),
    _plan(
        "hydrogen", ["hydrogen", "explosion", "explode", "pop test", "zinc", "氢气", "爆鸣", "爆炸", "锌"],
        "Making hydrogen and the pop test", "chemistry",
        "Button 1 puts zinc pieces in your small beaker: tip them into the big beaker. Button 2 fills it with "
        "dilute sulfuric acid: pour that in and hydrogen bubbles off. The knob press is a lit match: pop!",
        "Your tipping and pouring are real. The chemicals are simulated: real hydrogen explosions are "
        "dangerous, and this one can be repeated safely.",
        ["Label the two buttons and the knob: zinc, dilute sulfuric acid, match.",
         "Hold the board flat; rest your other hand on it to feel the bang."],
        [("button1", "Pick up zinc pieces"), ("button2", "Pick up dilute sulfuric acid"),
         ("tilt", "Tilt the board: tip or pour into the big beaker"),
         ("button3", "Knob press: light a match"), ("shake", "Shake hard with an empty hand: start again")],
        [("reagents", "always", {"base_color": "#dfefff"}, "tip in, pour, light")],
        ["Tip in the zinc alone: nothing happens.", "Pour in the acid: a stream of bubbles.", "Light it: a pop.",
         "Start again, and light it before adding the acid: what happens?"],
        "Zn + H₂SO₄ → ZnSO₄ + H₂↑. Mixed with air and lit, hydrogen burns at once: 2H₂ + O₂ → 2H₂O, "
        "releasing a great deal of heat in an instant.",
        ["Why must hydrogen be tested for purity before it is lit?", "What type of reaction makes the hydrogen?"],
        "The hydrogen experiment is ready. Pick up the zinc and tip it in, pour in the acid, then press the knob to light it.",
        reagents=[(1, "Zinc", "#b0b8c0", "", "lumps"), (2, "Dilute sulfuric acid", "#e8f4ff", ""),
                  (3, "Match", "#ff6d00", "", "flame")],
        reactions=[([1, 2], "#dfefff", "fizz", "Zinc reacts with the acid: hydrogen bubbles off"),
                   ([1, 2, 3], "#ffd9b0", "explode", "The hydrogen is lit: pop!")],
    ),
    _plan(
        "permanganate", ["permanganate", "kmno4", "peroxide", "purple", "decolour", "高锰酸钾", "双氧水", "过氧化氢", "褪色"],
        "Potassium permanganate: purple, then gone", "chemistry",
        "Pick up potassium permanganate crystals, shake the board to dissolve them, and tilt it to pour the "
        "purple solution into the big beaker. Then add acid and hydrogen peroxide and watch the purple vanish.",
        "Your shaking and pouring are real. The chemicals are simulated, with the colours of the real experiment.",
        ["Label the two buttons and the knob: potassium permanganate, dilute sulfuric acid, hydrogen peroxide.",
         "Hold the board flat, like a small beaker."],
        [("button1", "Pick up potassium permanganate crystals"), ("shake", "Shake the board: dissolve the crystals"),
         ("tilt", "Tilt the board: pour into the big beaker"), ("button2", "Pick up dilute sulfuric acid"),
         ("button3", "Knob press: pick up hydrogen peroxide")],
        [("reagents", "always", {"base_color": "#cfe8ff", "mix_time_s": 2}, "pick, shake, pour")],
        ["Press button 1, then tilt at once: do the crystals pour? Now shake until they dissolve.",
         "Pour the purple solution into the big beaker.",
         "Pour in the sulfuric acid: does anything change?",
         "Pour in the hydrogen peroxide: watch the colour and the bubbles.",
         "Wash the beaker out and try peroxide without the acid: the result is brown, not colourless."],
        "In acid, permanganate (purple, MnO₄⁻) is reduced by hydrogen peroxide to almost colourless Mn²⁺, and "
        "oxygen bubbles off: 2KMnO₄ + 5H₂O₂ + 3H₂SO₄ → K₂SO₄ + 2MnSO₄ + 8H₂O + 5O₂↑. Without acid it only "
        "gets as far as brown manganese dioxide, MnO₂.",
        ["Which substance is oxidised and which is reduced?", "Why does shaking help the crystals dissolve?"],
        "The permanganate experiment is ready. Press button one for the crystals, shake to dissolve them, then tilt to pour.",
        reagents=[(1, "Potassium permanganate", "#8e24aa", "", "powder"), (2, "Dilute sulfuric acid", "#e8f4ff", ""),
                  (3, "Hydrogen peroxide", "#eaf6ff", "")],
        reactions=[([1], "#8e24aa", "none", "A purple solution of potassium permanganate"),
                   ([1, 2], "#8e24aa", "none", "Acidified: still purple"),
                   ([1, 3], "#6d4c41", "fizz", "Without acid: brown manganese dioxide, and oxygen bubbles"),
                   ([1, 2, 3], "#f3f6f8", "fizz", "The purple is gone, and oxygen bubbles off")],
    ),
    _plan(
        "limewater", ["limewater", "carbon dioxide", "co2", "marble", "calcium carbonate",
                      "石灰水", "二氧化碳", "大理石", "碳酸钙"],
        "Carbon dioxide and limewater", "chemistry",
        "Button 1 puts marble chips in your small beaker: tip them into the big beaker, the flask. Button 2 "
        "is dilute hydrochloric acid: pour it in and carbon dioxide fizzes off. The knob press leads the gas "
        "through a tube into limewater: watch the limewater turn milky.",
        "Your tipping and pouring are real. Everything chemical is simulated: the fizzing, the gas and the "
        "milky limewater are drawn with the colours of the real experiment. Once you press the knob, the big "
        "beaker shows the limewater the gas bubbles through.",
        ["Label the two buttons and the knob: marble chips, dilute hydrochloric acid, limewater test.",
         "Hold the board flat, like a flask you do not want to spill.",
         "In a real lab: wear goggles. Dilute acid and limewater both sting eyes and skin; never taste anything. "
         "Limewater is made by shaking builders' lime (calcium hydroxide) with water, letting it settle and "
         "pouring off the clear liquid. No marble or acid? Crushed eggshell or limestone with vinegar also "
         "gives carbon dioxide, and breathing out gently through a straw into limewater turns it milky too."],
        [("button1", "Pick up marble chips"), ("button2", "Pick up dilute hydrochloric acid"),
         ("tilt", "Tilt the board: tip or pour into the big beaker"),
         ("button3", "Knob press: lead the gas into limewater"), ("shake", "Shake hard with an empty hand: start again")],
        [("reagents", "always", {"base_color": "#dfefff"}, "tip in, pour, test the gas")],
        ["Tip in the marble chips alone: nothing happens.", "Pour in the acid: a stream of bubbles.",
         "Press the knob to lead the gas into limewater: it turns milky.",
         "Start again, and lead the gas into limewater before you pour in the acid: what does the limewater show "
         "until the acid goes in?"],
        "CaCO₃ + 2HCl → CaCl₂ + H₂O + CO₂↑. The carbon dioxide reacts with limewater, a solution of calcium "
        "hydroxide: Ca(OH)₂ + CO₂ → CaCO₃↓ + H₂O. Tiny white grains of calcium carbonate make it milky. This is "
        "the test for carbon dioxide. With much more gas the milkiness clears again, because soluble calcium "
        "hydrogencarbonate forms: CaCO₃ + H₂O + CO₂ → Ca(HCO₃)₂ (not shown here).",
        ["Why does the limewater stay clear until the acid is poured in?",
         "Hydrogen and oxygen do not turn limewater milky. How would you test for each of them?",
         "Limestone buildings are slowly worn away by acid rain. Why?"],
        "The carbon dioxide experiment is ready. Tip in the marble chips, pour in the acid, then press the knob "
        "to lead the gas into limewater.",
        reagents=[(1, "Marble chips", "#ece9e2", "", "lumps"), (2, "Dilute hydrochloric acid", "#e8f4ff", ""),
                  (3, "Limewater test", "#dfefff", "", "flame")],
        reactions=[([1, 2], "#e3eef6", "fizz", "Marble reacts with the acid: carbon dioxide bubbles off"),
                   ([3], "#dfefff", "none", "No gas is coming: the limewater stays clear"),
                   ([1, 3], "#dfefff", "none", "Marble without acid gives no gas: the limewater stays clear"),
                   ([2, 3], "#dfefff", "none", "Acid without marble gives no gas: the limewater stays clear"),
                   ([1, 2, 3], "#f2f2ee", "precipitate", "The gas turns the limewater milky: it is carbon dioxide")],
    ),
    _plan(
        "copper_hydroxide", ["copper sulfate", "copper hydroxide", "sodium hydroxide", "blue precipitate", "precipitate",
                             "硫酸铜", "氢氧化铜", "氢氧化钠", "沉淀"],
        "Copper sulfate and sodium hydroxide: a blue precipitate", "chemistry",
        "Pick up copper sulfate crystals, shake the board to dissolve them and pour the blue solution into the "
        "big beaker. Pour in sodium hydroxide: a pale blue solid appears. Dilute sulfuric acid dissolves it again.",
        "Your shaking and pouring are real. Everything chemical is simulated, with the colours of the real experiment.",
        ["Label the two buttons and the knob: copper sulfate, sodium hydroxide, dilute sulfuric acid.",
         "Hold the board flat, like a small beaker.",
         "In a real lab: wear goggles. Sodium hydroxide is corrosive even when dilute and can blind, so an adult "
         "pours it, and any splash is washed off at once with plenty of water. Copper sulfate is harmful if "
         "swallowed: never taste, and wash your hands. Collect the copper waste in a jar; do not pour it down the drain."],
        [("button1", "Pick up copper sulfate crystals"), ("shake", "Shake the board: dissolve the crystals"),
         ("tilt", "Tilt the board: pour into the big beaker"), ("button2", "Pick up sodium hydroxide solution"),
         ("button3", "Knob press: pick up dilute sulfuric acid")],
        [("reagents", "always", {"base_color": "#dfefff", "mix_time_s": 2}, "pick, shake, pour")],
        ["Press button 1 and shake until the crystals dissolve, then pour the blue solution into the big beaker.",
         "Pour in the sodium hydroxide: a pale blue solid forms and sinks.",
         "Pour in the sulfuric acid: what happens to the solid?",
         "Wash the beaker out. Pour in the acid first, then the copper sulfate, then the sodium hydroxide: "
         "does a solid form now?"],
        "CuSO₄ + 2NaOH → Cu(OH)₂↓ + Na₂SO₄. Copper(II) ions meet hydroxide ions and make copper(II) hydroxide, "
        "which does not dissolve in water: a pale blue precipitate. The sodium sulfate stays dissolved and is "
        "colourless. Copper hydroxide is a base, so acid dissolves it and the blue solution comes back: "
        "Cu(OH)₂ + H₂SO₄ → CuSO₄ + 2H₂O. If the acid is there first, it uses up the hydroxide ions and no "
        "precipitate forms. The colour of a hydroxide precipitate tells chemists which metal ion is in a "
        "solution: blue for copper(II).",
        ["Which ions are left in the solution after the precipitate forms?",
         "Why does no precipitate form when the acid is in the beaker first?",
         "Iron(III) ions give a red-brown precipitate with sodium hydroxide. How could you use that?"],
        "The copper sulfate experiment is ready. Press button one for the crystals, shake to dissolve them, then tilt to pour.",
        reagents=[(1, "Copper sulfate", "#2b8fd6", "", "powder"), (2, "Sodium hydroxide", "#e8f4ff", ""),
                  (3, "Dilute sulfuric acid", "#e8f4ff", "")],
        reactions=[([1], "#2b8fd6", "none", "A blue solution of copper sulfate"),
                   ([1, 2], "#7cc4ea", "precipitate", "A pale blue precipitate of copper(II) hydroxide"),
                   ([1, 3], "#2b8fd6", "none", "Acidified copper sulfate: still blue"),
                   ([2, 3], "#e8f4ff", "heat", "Acid and alkali neutralise: a little warmer"),
                   ([1, 2, 3], "#2b8fd6", "none", "The acid dissolves the precipitate: blue copper sulfate again")],
    ),
    _plan(
        "catalyst", ["catalyst", "hydrogen peroxide", "peroxide", "manganese dioxide", "manganese(iv) oxide",
                     "oxygen", "glowing splint", "催化剂", "二氧化锰", "过氧化氢", "氧气", "带火星"],
        "Hydrogen peroxide and a catalyst: oxygen", "chemistry",
        "Pour hydrogen peroxide into the big beaker: almost nothing happens. Tip in a little black manganese(IV) "
        "oxide: oxygen fizzes off fast. The knob press puts a glowing splint in: it bursts into flame.",
        "Your pouring and tipping are real. Everything chemical is simulated: the fizzing, the oxygen and the "
        "splint lighting up are drawn as in the real experiment.",
        ["Label the two buttons and the knob: hydrogen peroxide, manganese(IV) oxide, glowing splint.",
         "Hold the board flat, like a small beaker.",
         "In a real lab: wear goggles. Use dilute hydrogen peroxide, 3 to 6 % as sold in pharmacies: stronger "
         "peroxide burns skin. The mixture froths and gets hot, so use a tall container and only a pinch of "
         "catalyst, and stand back. An adult lights the splint and blows it out, away from hair and paper. "
         "Never taste. No manganese(IV) oxide? A slice of raw potato or a little dried yeast works too: both "
         "contain catalase, a catalyst made by living things."],
        [("button1", "Pick up hydrogen peroxide"), ("button2", "Pick up manganese(IV) oxide powder"),
         ("tilt", "Tilt the board: pour or tip into the big beaker"),
         ("button3", "Knob press: put in a glowing splint"), ("shake", "Shake hard with an empty hand: start again")],
        [("reagents", "always", {"base_color": "#dfefff"}, "pour, tip in, test with a splint")],
        ["Pour in the hydrogen peroxide. Look closely: hardly any bubbles.",
         "Tip in the manganese(IV) oxide: a rush of bubbles, and the beaker gets warm.",
         "Press the knob: the glowing splint bursts into flame.",
         "Start again and put the splint in before the catalyst: does it light up?"],
        "2H₂O₂ → 2H₂O + O₂↑. Hydrogen peroxide breaks down into water and oxygen by itself, but very slowly. "
        "Manganese(IV) oxide, MnO₂, is a catalyst: it makes the reaction much faster and is not used up. Filter "
        "it off and dry it at the end and it has the same mass, ready to be used again. The reaction gives out "
        "heat. Oxygen makes a glowing splint burst into flame: that is the test for oxygen.",
        ["How would you show that the catalyst is not used up?",
         "Why does the splint burst into flame in the gas but only glow in air?",
         "Why do the bubbles slow down and stop after a while?"],
        "The catalyst experiment is ready. Pour in the hydrogen peroxide, tip in the black powder, then press the "
        "knob to put in a glowing splint.",
        reagents=[(1, "Hydrogen peroxide", "#eaf6ff", ""), (2, "Manganese(IV) oxide", "#2b2724", "", "lumps"),
                  (3, "Glowing splint", "#ff7a1a", "", "flame")],
        reactions=[([1], "#e4f1fb", "none", "Hydrogen peroxide on its own: only a few tiny bubbles"),
                   ([2], "#4a4440", "none", "The black powder sits in the water: nothing happens"),
                   ([1, 2], "#3e3833", "fizz", "With the catalyst, oxygen fizzes off fast, and the beaker gets warm"),
                   ([1, 3], "#e4f1fb", "none", "Too little oxygen: the splint only glows"),
                   ([2, 3], "#4a4440", "none", "No oxygen is made: the splint only glows"),
                   ([1, 2, 3], "#3e3833", "flash", "The glowing splint bursts into flame: the gas is oxygen")],
    ),
    _plan(
        "starch_iodine", ["starch", "iodine", "vitamin c", "淀粉", "碘", "维生素c"],
        "Starch and iodine: blue-black", "chemistry",
        "Pour starch solution into the big beaker, then iodine solution: the brown iodine turns blue-black. "
        "Then pick up a crushed vitamin C tablet, shake the board to dissolve it and pour it in: the colour goes.",
        "Your shaking and pouring are real. Everything chemical is simulated, with the colours of the real experiment.",
        ["Label the two buttons and the knob: starch solution, iodine solution, vitamin C tablet.",
         "Hold the board flat, like a small beaker.",
         "In a real lab: wear goggles. Iodine stains skin and clothes and is harmful if swallowed: use a few drops "
         "of pharmacy iodine in a cup of water, and never taste. For the starch solution an adult boils a pinch "
         "of cornflour, cassava or rice starch in water and lets it cool. A slice of potato or bread turns "
         "blue-black with iodine too."],
        [("button1", "Pick up starch solution"), ("button2", "Pick up iodine solution"),
         ("button3", "Knob press: pick up a crushed vitamin C tablet"), ("shake", "Shake the board: dissolve the tablet"),
         ("tilt", "Tilt the board: pour into the big beaker")],
        [("reagents", "always", {"base_color": "#dfefff", "mix_time_s": 1.5}, "pour, pour, shake, pour")],
        ["Pour in the starch solution: cloudy, almost colourless.",
         "Pour in the iodine solution: watch the colour.",
         "Press the knob, shake until the vitamin C dissolves, and pour it in: watch the blue-black.",
         "Wash the beaker out and pour in iodine without starch: what colour is it?"],
        "Iodine fits inside the coiled starch molecule (amylose), and together they absorb almost all visible "
        "light: a blue-black colour. This is the test for starch. Vitamin C (ascorbic acid) is a reducing agent: "
        "it turns iodine into colourless iodide ions, C₆H₈O₆ + I₂ → C₆H₆O₆ + 2HI, so the blue-black goes, "
        "as long as there is enough vitamin C. The board always gives enough; in a real beaker, once the "
        "vitamin C is used up, the next drops of iodine turn the starch blue-black again. Counting those drops "
        "is how the vitamin C in fruit juice is measured.",
        ["Which foods contain starch? How would you test a slice of potato?",
         "Why does vitamin C take the blue-black colour away?",
         "If you pour in more iodine than the vitamin C can use up, what will you see?"],
        "The starch experiment is ready. Pour in the starch, then the iodine, then dissolve the vitamin C by shaking.",
        reagents=[(1, "Starch solution", "#eef0ec", ""), (2, "Iodine solution", "#c47f2a", ""),
                  (3, "Vitamin C tablet", "#f7f3e6", "", "powder")],
        reactions=[([1], "#e9ece8", "none", "Starch in water: cloudy, almost colourless"),
                   ([2], "#d9a65a", "none", "Iodine in water: yellow-brown"),
                   ([1, 2], "#1b1e4b", "none", "Starch turns iodine blue-black"),
                   ([1, 3], "#e9ece8", "none", "Starch and vitamin C: no colour"),
                   ([2, 3], "#eef2f0", "none", "Vitamin C turns the iodine colourless"),
                   ([1, 2, 3], "#e9ece8", "none", "Enough vitamin C uses up the iodine: the blue-black is gone")],
    ),
    _plan(
        "cabbage", ["red cabbage", "cabbage", "anthocyanin", "natural indicator",
                    "紫甘蓝", "红甘蓝", "花青素", "天然指示剂"],
        "Red cabbage indicator", "chemistry",
        "Red cabbage juice is purple. Pour it into the big beaker, then vinegar: it turns red-pink. Wash out and "
        "start again with baking soda solution: blue-green. Vinegar and baking soda together fizz.",
        "Your pouring is real. Everything chemical is simulated, with the colours of real red cabbage juice.",
        ["Label the two buttons and the knob: red cabbage juice, vinegar, baking soda solution.",
         "Hold the board flat, like a small beaker.",
         "To make the juice: chop red cabbage, cover it with hot water, wait until the water is purple and pour it "
         "off. An adult handles the hot water. Everything comes from the kitchen, but in the lab it is not food: "
         "goggles if you have them (vinegar stings the eyes), never taste, and wash your hands."],
        [("button1", "Pick up red cabbage juice"), ("button2", "Pick up vinegar"),
         ("button3", "Knob press: pick up baking soda solution"), ("tilt", "Tilt the board: pour into the big beaker"),
         ("shake", "Shake hard with an empty hand: wash the big beaker out")],
        [("reagents", "always", {"base_color": "#dfefff"}, "pour, compare")],
        ["Pour in the cabbage juice: purple.", "Pour in vinegar: red-pink.",
         "Shake to wash the beaker out. Pour in juice, then baking soda solution: blue-green.",
         "Now pour in vinegar too: it fizzes, and the colour goes back toward red-violet.",
         "Predict: what colour would soap (pH 9 to 10) or washing soda (pH 11) give?"],
        "The colour comes from anthocyanins, pigments whose shape, and so their colour, changes with the pH: red "
        "in strong acid (pH 1 to 2), red-pink in vinegar (pH about 3), purple when neutral (pH 7), blue to "
        "blue-green in baking soda (pH about 8.3), green in stronger bases (pH 10 to 11) and yellow above pH 12. "
        "Vinegar (acetic acid) and baking soda (sodium hydrogencarbonate) neutralise each other: "
        "CH₃COOH + NaHCO₃ → CH₃COONa + H₂O + CO₂↑. Household vinegar holds more acid than a baking soda "
        "solution holds base, so the mixture ends slightly acidic: red-violet.",
        ["Why is cabbage juice called a natural indicator?",
         "Lemon juice, soap, toothpaste: which colour does each give? Try it at home.",
         "Why does the colour go back toward red-violet when vinegar and baking soda are mixed?"],
        "The red cabbage experiment is ready. Pour in the juice, then vinegar or baking soda, and watch the colour.",
        reagents=[(1, "Red cabbage juice", "#6b3fa0", ""), (2, "Vinegar", "#f3f1e8", ""),
                  (3, "Baking soda solution", "#eef3f6", "")],
        reactions=[([1], "#6b3fa0", "none", "Red cabbage juice: purple"),
                   ([1, 2], "#d6336c", "none", "Vinegar is an acid: the juice turns red-pink"),
                   ([1, 3], "#2a8c96", "none", "Baking soda is a weak base: the juice turns blue-green"),
                   ([2, 3], "#eef1ee", "fizz", "Vinegar and baking soda fizz: carbon dioxide"),
                   ([1, 2, 3], "#9c3f8f", "fizz", "They neutralise with a fizz: the colour goes back toward red-violet")],
    ),
    _plan(
        "baking_soda", ["baking soda", "bicarbonate", "hydrogencarbonate", "vinegar", "endothermic",
                        "小苏打", "碳酸氢钠", "醋", "吸热"],
        "Baking soda and vinegar: fizzing and cold", "chemistry",
        "Tip baking soda into the big beaker, then pour in vinegar: carbon dioxide fizzes up. The knob press puts "
        "a thermometer in: the mixture has got colder. This reaction takes heat in.",
        "Your tipping and pouring are real. Everything chemical is simulated, the temperature included.",
        ["Label the two buttons and the knob: baking soda, vinegar, thermometer.",
         "Hold the board flat, like a small beaker.",
         "In a real lab: use a big cup, the foam can spill over. Goggles if you have them (vinegar stings the "
         "eyes), and never taste. No thermometer? Hold the bottom of the cup in your palm before and after."],
        [("button1", "Pick up baking soda"), ("button2", "Pick up vinegar"),
         ("tilt", "Tilt the board: tip or pour into the big beaker"),
         ("button3", "Knob press: put in the thermometer"), ("shake", "Shake hard with an empty hand: start again")],
        [("reagents", "always", {"base_color": "#dfefff"}, "tip in, pour, read the thermometer")],
        ["Tip in the baking soda.", "Pour in the vinegar: it fizzes.",
         "Press the knob: is the mixture colder or warmer than the room?",
         "Start again with baking soda in plain water and press the knob: read the note. The board shows no "
         "numbers, so compare for real: two cups, one with each, felt with your palm. Which is colder?"],
        "NaHCO₃ + CH₃COOH → CH₃COONa + H₂O + CO₂↑. This reaction takes in more energy than it gives out, so it "
        "takes heat from the water around it: it is endothermic, and the temperature falls by a few degrees. "
        "Baking soda dissolving in plain water takes in a little heat too, but less. Burning, and neutralising "
        "an acid with an alkali, are the opposite: exothermic, they give heat out.",
        ["Is the fizzing reaction exothermic or endothermic? How do you know?",
         "Why compare with baking soda in plain water?",
         "Where does the heat the reaction takes in come from?"],
        "The baking soda experiment is ready. Tip in the baking soda, pour in the vinegar, then press the knob "
        "to read the thermometer.",
        reagents=[(1, "Baking soda", "#f7f7f5", "", "lumps"), (2, "Vinegar", "#f3f1e8", ""),
                  (3, "Thermometer", "#b0bec5", "", "flame")],
        reactions=[([1, 2], "#eef1ee", "fizz", "Baking soda and vinegar fizz: carbon dioxide"),
                   ([3], "#dfefff", "none", "The thermometer reads room temperature"),
                   ([1, 3], "#e8eef2", "cool", "Baking soda dissolving in water: a little colder"),
                   ([2, 3], "#e8ecee", "none", "Vinegar in water: room temperature"),
                   ([1, 2, 3], "#eef1ee", "cool", "The thermometer falls: the reaction takes heat in from the water")],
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
        "circuit", ["circuit", "series", "ohm", "resistance", "switch",
                    "电路", "串联", "欧姆", "电阻", "开关"],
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
    # ------------------------------------------------ physics, second batch
    _plan(
        "hooke", ["hooke", "spring", "elastic", "胡克", "弹簧", "弹力"],
        "Hooke's law: an invisible spring", "physics",
        "The gap between the board and a wall is a spring 25 cm long. Push in or pull out: the force grows "
        "in step with how far the spring is squeezed or stretched.",
        "The distance is a real measurement. The spring and its force are simulated.",
        ["Point the distance sensor at a wall.", "Hold the board 25 cm from the wall: the spring is at rest."],
        [("distance", "The length of the spring")],
        [("spring", "always", {"rest_mm": 250, "k_n_per_m": 20, "max_mm": 200}, "F = k x")],
        ["Squeeze the spring by 5 cm and read the force.", "Squeeze it by 10 cm: what is the force now?",
         "Pull back past 25 cm to stretch it: the force changes direction.",
         "Fill a table of x and F and work out F / x each time."],
        "Hooke's law: within its elastic limit, the force of a spring is proportional to how far it is "
        "stretched or squeezed, F = k x. The constant k says how stiff the spring is.",
        ["If k were twice as large, how would the table change?", "How does a spring balance use this law?"],
        "Hooke's law is ready. Hold the board 25 centimetres from a wall, then push in.",
    ),
    _plan(
        "motion", ["motion graph", "velocity", "uniform motion", "distance-time", "how fast",
                   "匀速", "运动图像", "位移"],
        "Motion graphs: walk the line", "physics",
        "Walk toward a wall and away from it with the board in your hands. The page draws your distance and "
        "your speed against time as you move.",
        "A real measurement.",
        ["Point the distance sensor at a wall from about 1.5 m away.", "Hold the board steady at chest height."],
        [("distance", "Your distance from the wall")],
        [("motion_graph", "always", {"show": "both"}, "distance and speed against time")],
        ["Stand still: what do the two lines look like?", "Walk slowly and steadily toward the wall: the distance line is straight.",
         "Walk faster: the line is steeper.", "Challenge: walk so that the distance line makes a letter V."],
        "On a distance-time graph the steepness of the line is the speed. Steady motion gives a straight "
        "line, standing still a flat one. Speed = distance ÷ time.",
        ["What does a curved distance line tell you?", "How would the speed line look if you sped up steadily?"],
        "Motion graphs are ready. Point the board at a wall and walk.",
    ),
    _plan(
        "depth", ["depth picture", "64 pixels", "time of flight", "lidar", "3d camera", "how sensors see",
                  "深度", "激光雷达"],
        "Seeing with 64 pixels", "physics",
        "The distance sensor measures 64 distances at once, in an 8 x 8 square: a picture made of distances "
        "instead of colours. Hold hands, books and shapes in front of it and find out what it can and cannot see.",
        "A real measurement: each of the 64 numbers is a distance the sensor measured with infrared light, 15 times "
        "a second. With no board connected the page makes up a picture (a wall and a ball moved by the sliders) "
        "and says so.",
        ["Stand the board on a table about 60 cm from a plain wall, distance sensor facing the wall; prop it on "
         "books so it stays still.",
         "Have ready: a ruler or tape measure, a book, a small object (an eraser, a cup), a dark cloth and a "
         "small mirror if you have one.",
         "One student works in front of the sensor; the others watch the picture on the page."],
        [("distance", "The 64 distances of the depth picture")],
        [("depth_image", "always", {}, "the 8 x 8 picture with the mm in each zone, nearer = brighter")],
        ["Measure from the sensor to the wall with the ruler. Find the zone in the middle of the picture: does it "
         "agree? Do the zones at the corners read the same as the middle?",
         "Hold a flat hand 20 cm in front of the sensor, then a fist, then two fingers. Which zones change each "
         "time? Count the zones in front of the wall.",
         "Stand a book 30 cm in front of the sensor and put the eraser behind it. Can the sensor see the eraser? "
         "Move the eraser out from behind the book.",
         "Hold the dark cloth in front of the sensor, then the mirror tilted at an angle. Does the picture "
         "change? Do any zones show no reading (grey with a cross)?",
         "Guessing game: one student holds a shape the group cannot see (a cup, a box, a hand making a letter). "
         "The others look only at the picture and guess what it is."],
        "The sensor sends out pulses of invisible infrared light and times how long they take to come back: "
        "distance = speed of light × time ÷ 2. It has 64 small receivers in an 8 × 8 square, each looking in a "
        "slightly different direction, so it measures 64 distances at once. Each zone reports only the nearest "
        "surface in its direction, so whatever is hidden behind that surface is not in the picture. When too "
        "little light comes back (a surface too far, too dark, or shiny and tilted so it sends the light "
        "elsewhere) the zone has no reading. Robot vacuum cleaners and some phone cameras use the same idea.",
        ["Why does your hand cover more zones at 10 cm than at 50 cm?",
         "Why can a picture of distances not show what is behind the book?",
         "Would a sensor with more zones have helped in the guessing game? Why?"],
        "Seeing with 64 pixels is ready. Point the board at a wall and put your hand in front of it.",
    ),
    _plan(
        "friction", ["friction", "coefficient", "摩擦"],
        "Friction on a slope", "physics",
        "Put the board on a book with an eraser beside it and slowly lift one end of the book. At the angle "
        "where the eraser starts to slide, press button 1: the tangent of that angle is the friction coefficient.",
        "A real measurement.",
        ["Lay the board flat on a hardback book or a plank.", "Put a small object on the same surface: an eraser, a coin, a matchbox."],
        [("tilt", "The angle of the slope"), ("button1", "Press when the object starts to slide")],
        [("inclinometer", "always", {"record_button": 1}, "μ = tan θ at the moment of sliding")],
        ["Lift one end slowly and watch the angle.", "Press button 1 the moment the object slides.",
         "Repeat three times and average.", "Try a different object or a different surface: paper, cloth, plastic."],
        "On a slope gravity pulls an object along it with m g sin θ, and friction can hold back at most "
        "μ m g cos θ. Sliding starts when the two are equal, so μ = tan θ: the mass cancels out.",
        ["Why does a heavier eraser slide at the same angle?", "Why are icy roads on hills dangerous?"],
        "The friction experiment is ready. Tilt the book slowly and press button one when the object slides.",
    ),
    _plan(
        "slope", ["slope", "incline", "ramp", "galileo", "斜面", "小球"],
        "A ball on a slope", "physics",
        "A ball of light rolls across the grid as you tilt the board, the way a real ball rolls down a ramp: "
        "the steeper the tilt, the faster it picks up speed.",
        "The tilt is a real measurement. The ball is simulated.",
        ["Hold the board flat with the light grid facing up."],
        [("tilt", "The slope the ball rolls on")],
        [("tilt_ball", "always", {"friction": 0.3}, "a = g sin θ")],
        ["Hold the board level: the ball stays where it is.", "Tilt it a little: the ball rolls slowly.",
         "Tilt it more: it gets across faster.", "Try to balance the ball in the middle of the grid."],
        "On a slope only part of gravity pulls a ball along it, so its acceleration is a = g sin θ. A steeper "
        "slope means more acceleration; on a level surface there is none.",
        ["What is the acceleration when the slope is vertical?", "How did Galileo use ramps to study falling?"],
        "The slope is ready. Tilt the board and the ball rolls.",
    ),
    _plan(
        "circular", ["circular", "centripetal", "turntable", "圆周", "向心"],
        "Circular motion", "physics",
        "Sit on a swivel chair holding the board at arm's length and turn. The board measures how fast it goes "
        "round and works out its centripetal acceleration.",
        "A real measurement. You tell me the radius: here half a metre, an arm's length.",
        ["Sit on a swivel chair and hold the board about 50 cm from your body.",
         "Turn two turns one way, then two back, so the USB cable does not wind up."],
        [("shake", "The board itself goes round the circle")],
        [("centripetal", "always", {"radius_cm": 50}, "a = ω² r")],
        ["Turn slowly and read the acceleration.", "Turn twice as fast: how many times larger is it?",
         "Pull the board in close to your chest (a smaller radius) at the same turning rate and compare."],
        "Anything moving in a circle is always changing direction, so it is accelerating toward the centre: "
        "a = ω² r. Twice the turning rate needs four times the pull toward the centre.",
        ["What provides the pull toward the centre for a car on a bend?", "Why do you feel thrown outward on a roundabout?"],
        "Circular motion is ready. Hold the board at arm's length on a swivel chair and turn.",
    ),
    _plan(
        "energy", ["energy", "kinetic", "potential", "机械能", "动能", "势能"],
        "Potential and kinetic energy", "physics",
        "Point the board at the floor and lift it: blue pixels show its potential energy. Move it down fast: "
        "red pixels show the kinetic energy it gains.",
        "A real measurement: height from the distance sensor, speed from how fast the height changes.",
        ["Hold the board flat with the distance sensor pointing down at the floor.", "Start at knee height."],
        [("distance", "Height above the floor")],
        [("energy", "always", {"mass_kg": 0.2, "max_height_cm": 100}, "m g h and ½ m v²")],
        ["Lift the board slowly to shoulder height: potential energy rises.", "Hold it still: there is no kinetic energy.",
         "Lower it quickly: blue turns to red on the way down.", "Compare the potential energy at 50 cm and at 100 cm."],
        "Potential energy is E = m g h: it grows with height. Kinetic energy is E = ½ m v²: it grows with "
        "the square of the speed. As something falls, one turns into the other.",
        ["At which point of a swing is the kinetic energy largest?", "If the speed doubles, what happens to the kinetic energy?"],
        "The energy experiment is ready. Point the board at the floor and lift it.",
    ),
    _plan(
        "collision", ["collision", "collide", "impact", "momentum", "impulse", "crash", "碰撞", "动量", "冲量"],
        "Collisions: hard and soft", "physics",
        "Slide the board into a hard book, then into a folded jumper. The board measures the peak of each hit: "
        "a soft stop takes longer, so the force is smaller.",
        "A real measurement.",
        ["Put a heavy book at the end of a desk as a wall.", "Slide the board gently into it from a hand's width away."],
        [("shake", "The jolt the board feels when it stops")],
        [("impact", "always", {"mass_kg": 0.2}, "peak acceleration and F = m a")],
        ["Slide the board into the book and read the peak force.", "Put a folded jumper in front of the book and repeat at the same speed.",
         "Compare the two peaks.", "Try a faster slide into the jumper."],
        "Stopping takes a fixed change of momentum, and force × time equals that change. Spread the stop over "
        "a longer time and the force is smaller: that is how seat belts, airbags and helmets work.",
        ["Why do you bend your knees when you land from a jump?", "Why is a phone more likely to crack on tiles than on carpet?"],
        "The collision experiment is ready. Slide the board into something hard, then something soft.",
    ),
    _plan(
        "pitch", ["pitch", "loudness", "loud", "音调", "响度", "声音的"],
        "Sound: pitch and loudness", "physics",
        "The knob changes the pitch of a tone one note at a time and shows its frequency. The microphone shows "
        "how loud the room is: clap, whisper, shout.",
        "The tone and the loudness reading are real (the laptop's microphone does the listening). The loudness scale is not calibrated in decibels.",
        ["Turn the laptop sound on and tick \"Use laptop microphone\" under Sensors.", "Keep the room quiet at the start."],
        [("knob", "Pitch: one note up or down per click"), ("mic", "Loudness of the room, heard by the laptop")],
        [("tone_generator", "always", {"base_hz": 220, "step": "semitone"}, "frequency sets the pitch"),
         ("sound_meter", "always", {"threshold": 70}, "amplitude sets the loudness")],
        ["Turn the knob up 12 clicks: the note is an octave higher. What happened to the frequency?",
         "Whisper, talk and clap: watch the loudness bar.", "Sing the note the board is playing.",
         "Find the lowest and highest notes you can hear."],
        "Pitch depends on frequency: more vibrations a second sound higher, and an octave up is twice the "
        "frequency. Loudness depends on amplitude: bigger vibrations sound louder.",
        ["Can a sound be high and quiet at the same time?", "Why does a short ruler twanged on a desk sound higher than a long one?"],
        "The sound experiment is ready. Turn the knob to change the pitch, and make some noise for the loudness bar.",
    ),
    _plan(
        "beats", ["beat", "interference", "拍频", "拍"],
        "Beats: two notes almost the same", "physics",
        "Two tones a few hertz apart play together, and the sound swells and fades. The light pulses with it. "
        "The knob moves the second tone closer or further.",
        "Real sound: both tones come from the laptop.",
        ["Turn the laptop sound on."],
        [("knob", "Second tone: 1 Hz per click")],
        [("beats", "always", {"f1_hz": 440, "start_diff_hz": 4}, "beat frequency = |f1 − f2|")],
        ["Listen: how many swells a second?", "Turn the knob to bring the tones closer: the beats slow down.",
         "Make the two tones the same: the beats stop.", "Go past and out the other side."],
        "Two waves of nearly the same frequency drift in and out of step. In step they add, out of step "
        "they cancel, and that happens |f1 − f2| times a second.",
        ["How do musicians use beats to tune an instrument?", "Tones of 440 Hz and 446 Hz: how many beats a second?"],
        "Beats are ready. Listen to the sound swell and fade, and turn the knob.",
    ),
    _plan(
        "doppler", ["doppler", "siren", "多普勒"],
        "The Doppler effect", "physics",
        "The board plays a steady tone. Move it quickly toward a wall and the pitch rises; pull it away and "
        "the pitch falls, like a passing siren.",
        "Your hand's speed is a real measurement. The pitch change is exaggerated so that you can hear it.",
        ["Point the distance sensor at a wall from about half a metre.", "Turn the laptop sound on."],
        [("distance", "How fast the board nears the wall")],
        [("doppler", "always", {"base_hz": 440, "exaggeration": 40}, "pitch follows approach speed")],
        ["Hold still and listen to the note.", "Push toward the wall: higher.", "Pull away: lower.",
         "Move back and forth to play a siren."],
        "When a source of sound moves toward you the waves bunch up, so more arrive each second and the "
        "pitch is higher. Moving away stretches them out and the pitch drops.",
        ["Does the driver of an ambulance hear the siren change?", "How do astronomers use this effect on light from stars?"],
        "The Doppler effect is ready. Move the board toward a wall and away again.",
    ),
    _plan(
        "echo", ["echo", "sonar", "ultrasound", "bat", "回声", "声呐", "超声"],
        "Echo ranging", "physics",
        "The board finds the distance to whatever is in front of it and beeps faster as it gets nearer, like "
        "a parking sensor. The page shows how long an echo would take to come back.",
        "The distance is a real measurement, made with light. It is shown as sound, which is how bats and sonar do it.",
        ["Point the distance sensor at a wall or a hand."],
        [("distance", "Distance to the target")],
        [("sonar", "always", {"max_mm": 1500}, "echo time = 2 d ÷ 343 m/s")],
        ["Walk toward the wall: the beeps speed up.", "Stop at 1 m and read the echo time.",
         "Halve the distance: what is the echo time now?", "Close your eyes and stop 20 cm from the wall by ear."],
        "An echo travels to the target and back, so distance = speed × time ÷ 2. Sound moves at about "
        "343 m/s in air, so 1 m gives an echo after about 6 thousandths of a second.",
        ["Why must you stand at least 17 m from a cliff to hear a separate echo?", "How does a ship find the depth of the sea?"],
        "Echo ranging is ready. Point the board at a wall and walk toward it.",
    ),
    _plan(
        "thunder", ["thunder", "lightning", "speed of sound", "storm", "雷", "闪电", "声速"],
        "Lightning and thunder", "physics",
        "Button 1 makes a lightning flash, and the thunder follows after the time sound takes to arrive. "
        "The knob moves the storm nearer or further.",
        "All simulated, with the real speed of sound.",
        ["Turn the laptop sound on.", "Dim the lights if you can."],
        [("button1", "Lightning"), ("knob", "Distance of the storm, 0.5 km per click")],
        [("lightning", "pulse:1:1", {"start_km": 1, "km_per_click": 0.5}, "delay = distance ÷ 343 m/s")],
        ["Press the button and count the seconds until the thunder.", "Work out the distance: seconds × 343 m.",
         "Move the storm to 3 km and count again.", "A student sets the distance in secret; the class works it out."],
        "Light arrives almost at once, but sound takes about 3 seconds for each kilometre. Count the "
        "seconds between flash and thunder, multiply by 343 m, and you have the distance of the storm.",
        ["Why do we see the flash first?", "The gap is 6 seconds: how far away is the storm?"],
        "The storm is ready. Press button one for lightning and count until the thunder.",
    ),
    _plan(
        "colors", ["colour", "color", "primary", "rgb", "三原色", "色光", "颜色"],
        "Mixing coloured light", "physics",
        "The two buttons and the knob press switch red, green and blue light on and off. Any two make a new "
        "colour, and all three make white.",
        "Real light.",
        ["Point the light grid at a sheet of white paper, or at the ceiling in a dim room."],
        [("button1", "Red light"), ("button2", "Green light"), ("button3", "Knob press: blue light")],
        [("color_mixing", "always", {"mode": "additive"}, "red, green and blue light add")],
        ["Switch on red alone, then green alone.", "Predict red plus green, then try it.",
         "Find the pairs that give cyan and magenta.", "Switch on all three."],
        "Red, green and blue are the primary colours of light. Red and green make yellow, green and blue make "
        "cyan, red and blue make magenta, and all three make white. Screens make every colour this way.",
        ["Why does mixing paints give a different result from mixing lights?", "Look at a phone screen through a drop of water: what do you see?"],
        "Colour mixing is ready. The buttons are red and green, and the knob press is blue.",
    ),
    _plan(
        "reaction", ["reaction time", "reflex", "反应时间", "反应速度"],
        "Reaction time", "physics",
        "Press button 1 and wait. When the grid turns green, press again as fast as you can. The page shows "
        "your time, and how far a dropped ruler would have fallen in it.",
        "A real measurement.",
        ["One student at a time, finger resting on button 1."],
        [("button1", "Start, then press again on green")],
        [("reaction_time", "always", {}, "time between the light and the press")],
        ["Try five times and write down each time.", "Work out your average.",
         "Try with your other hand.", "Compare with the ruler-drop distance the page shows."],
        "A reaction takes time: the eye sees, the brain decides, the muscle moves, about 0.2 s in all. In "
        "that time a falling ruler drops h = ½ g t², about 20 cm.",
        ["How far does a car at 20 m/s travel during a 0.2 s reaction?", "Why does tiredness make driving dangerous?"],
        "Reaction time is ready. Press button one, then press again when the light turns green.",
    ),
    _plan(
        "boyle", ["boyle", "gas pressure", "pressure and volume", "piston", "syringe", "玻意耳", "波义耳", "气体压强"],
        "Boyle's law: squeezing a gas", "physics",
        "Your hand in front of the board is a piston. Move it closer to squeeze the gas: the particles hit the "
        "walls more often and the pressure goes up.",
        "The distance is a real measurement. The gas is simulated.",
        ["Lay the board flat and hold a hand or a book 40 cm in front of the distance sensor."],
        [("distance", "The piston: the volume of the gas")],
        [("gas_pressure", "always", {"volume_source": "distance", "near_mm": 50, "far_mm": 400}, "P = k / V")],
        ["Read the pressure with the piston at 40 cm.", "Halve the volume: what happens to the pressure?",
         "Fill a table of volume and pressure and multiply them.", "Listen to the pitch as you squeeze."],
        "At a fixed temperature the pressure of a gas is inversely proportional to its volume, P V = constant. "
        "In half the space the particles hit the walls twice as often.",
        ["Why does a bicycle pump get harder to push as you go?", "What happens to a balloon carried up a mountain?"],
        "Boyle's law is ready. Move your hand toward the board to squeeze the gas.",
    ),
    _plan(
        "parallel", ["parallel circuit", "parallel", "branch", "并联电路", "并联", "支路"],
        "A parallel circuit", "physics",
        "Buttons 1 and 2 are switches on two separate branches. Either one alone lights the bulb. The knob "
        "is a variable resistor.",
        "All simulated: the board cannot measure real voltage or current.",
        ["Think of the two buttons as switches on two side-by-side wires."],
        [("button1", "Switch on branch 1"), ("button2", "Switch on branch 2"), ("knob", "Variable resistor, 5 Ω per click")],
        [("circuit", "always", {"mode": "parallel", "voltage": 3, "r_bulb": 10, "r_per_click": 5, "load": "bulb"},
          "either branch completes the circuit")],
        ["Close switch 1 alone: the bulb lights.", "Open it and close switch 2 alone.",
         "Close both and read the current.", "Compare with the series circuit: there, one open switch stops everything."],
        "A parallel circuit has more than one path. Each branch works on its own, so opening one switch does "
        "not stop the others. That is why the lights in a house are wired in parallel.",
        ["Why are the lamps in a house not wired in series?", "What happens to the total current when a second branch is closed?"],
        "The parallel circuit is ready. Either button alone lights the bulb.",
    ),
    _plan(
        "quake", ["earthquake", "seismo", "tremor", "地震", "振动"],
        "A seismograph", "physics",
        "Rest the board on a desk and it draws every tremor. Tap the desk near it and far from it, and watch "
        "the waves arrive.",
        "A real measurement.",
        ["Put the board flat on a desk and take your hands off.", "Wait for the line to settle."],
        [("shake", "Vibration of the desk")],
        [("seismograph", "always", {"threshold_g": 0.15}, "acceleration of the desk")],
        ["Tap the desk beside the board.", "Tap with the same strength at the far end of the desk.",
         "Stamp on the floor: does the wave reach the desk?", "Put the board on a folded jumper and tap again."],
        "A tap sends a wave through the desk. The wave spreads out and loses energy as it travels, so a "
        "distant tap gives a smaller trace. Seismographs record earthquakes the same way.",
        ["How can three seismographs locate an earthquake?", "Why did the jumper make the trace smaller?"],
        "The seismograph is ready. Put the board on a desk and tap the desk.",
    ),
    _plan(
        "waves", ["wave", "wavelength", "波长", "波动", "波"],
        "Waves: frequency and wavelength", "physics",
        "A wave travels across the light grid. Turn the knob to change its frequency and watch what happens "
        "to the wavelength.",
        "All simulated.",
        ["Hold the board so that the grid faces you."],
        [("knob", "Frequency of the wave")],
        [("wave", "always", {"start_hz": 1}, "v = f λ")],
        ["Count how many crests pass the middle of the grid in 10 seconds.", "Turn the frequency up: are the crests closer or further apart?",
         "Read the frequency and wavelength and multiply them.", "Change the frequency and multiply again."],
        "For any wave, speed = frequency × wavelength, v = f λ. In the same material the speed stays the "
        "same, so a higher frequency means a shorter wavelength.",
        ["Radio waves all travel at the same speed: which has the longer wavelength, 100 MHz or 1 MHz?",
         "What carries the energy in a water wave: the water or the wave?"],
        "The wave is ready. Turn the knob to change its frequency.",
    ),
    # ------------------------------------- physics that needed new effects
    _plan(
        "lever", ["lever", "moments", "torque", "seesaw", "balance beam", "杠杆", "力矩", "跷跷板"],
        "Balancing a lever", "physics",
        "A beam on a pivot. Button 1 hangs a weight on the left, button 2 hangs one on the right, and the "
        "knob slides the right-hand weights along the beam. Make it balance.",
        "All simulated.",
        ["The left weights hang 20 cm from the pivot. The right weights start at 10 cm."],
        [("button1", "Hang a weight on the left, 20 cm out"), ("button2", "Hang a weight on the right"),
         ("knob", "Slide the right weights, 5 cm per click"), ("button3", "Knob press: clear the beam")],
        [("lever", "always", {"left_arm_cm": 20, "right_arm_cm": 10, "cm_per_click": 5, "weight_n": 0.5},
          "balanced when F1 L1 = F2 L2")],
        ["Hang one weight on the left. How many on the right at 10 cm will balance it?",
         "Clear the beam. Hang two on the left and one on the right, then slide the right one until it balances.",
         "Write down force × arm for each side every time it balances.", "Find three different ways to balance three weights on the left."],
        "A lever balances when the turning effects on the two sides are equal: F1 × L1 = F2 × L2. A small "
        "force far from the pivot can balance a large force close to it.",
        ["Why is a door handle put far from the hinge?", "How can a child balance an adult on a seesaw?"],
        "The lever is ready. Buttons one and two hang weights, and the knob slides the right-hand ones.",
    ),
    _plan(
        "buoyancy", ["buoyan", "archimedes", "float", "sink", "upthrust", "浮力", "阿基米德"],
        "Buoyancy: Archimedes' principle", "physics",
        "The desk is a tank of water and the board is a block on a spring balance. Lower the board: the "
        "balance reading falls as the block goes under, then stops changing once it is fully under.",
        "The depth is a real measurement. The water and the balance are simulated.",
        ["Hold the board flat with the distance sensor pointing down at a desk, 40 cm above it.",
         "The block touches the water when the board is 30 cm above the desk."],
        [("distance", "How far the block has been lowered")],
        [("buoyancy", "always", {"depth_source": "distance", "surface_mm": 300, "block_height_cm": 10,
                                "block_volume_cm3": 200, "block_weight_n": 5, "liquid": "water"}, "F = ρ g V")],
        ["Read the balance with the block in air.", "Lower it until half is under: how much has the reading dropped?",
         "Lower it until all of it is under and read again.", "Keep lowering: does the reading still change?"],
        "A liquid pushes up on anything in it with a force equal to the weight of the liquid pushed aside: "
        "F = ρ g V. The force grows as more of the block goes under, and stays the same once all of it is under.",
        ["Why does depth make no difference once the block is fully under?", "Would the reading drop more in salt water?"],
        "The buoyancy experiment is ready. Point the board down at a desk and lower it slowly.",
    ),
    _plan(
        "induction", ["induction", "induce", "faraday", "lenz", "generator", "dynamo", "electromagnetic",
                      "电磁感应", "感应", "发电机", "楞次"],
        "Electromagnetic induction: make electricity with a magnet", "physics",
        "The board is a bar magnet and a book on the desk is a coil of wire. The page draws the magnet's field "
        "lines and counts how many pass through the coil. Push the magnet in and pull it out: current flows only "
        "while that number changes. Feel the coil push back against your hand.",
        "Your movement is a real measurement. The field, the coil and the current are simulated with the real law: "
        "current = number of turns × how fast the flux changes.",
        ["Stand a thick book upright on the desk: it is the coil.",
         "Hold the board 40 cm away with the distance sensor pointing at the book. The red end of the magnet on "
         "the page (N) points at the coil.",
         "Make sure nothing else is in front of the sensor."],
        [("distance", "The magnet moving toward and away from the coil"), ("knob", "Coil turns: 50 more per click"),
         ("button1", "Turn the magnet round (N or S toward the coil)")],
        [("induction", "always", {"motion": "distance", "turns": 100, "turns_per_click": 50, "flip_button": 1,
                                  "sensitivity": 1}, "current = turns × rate of change of flux")],
        ["Predict: if you hold a strong magnet still, right next to the coil, does a current flow? Try it.",
         "Push the magnet in slowly, then quickly. Which gives more current? Watch the flux graph: the current "
         "follows its steepness, not its height.",
         "Pull it out. Which way does the light run round the board now? What does the galvanometer do?",
         "Feel the board buzz as you push in and as you pull out: the coil fights you both ways. Read which pole its "
         "near face becomes.",
         "Make the same movement far from the coil and close to it. Where is the current bigger, and why?",
         "Press button 1 to turn the magnet round, and push in again. Add turns with the knob."],
        "A current flows in a coil only while the magnetic flux through it changes (Faraday's law): current ∝ "
        "turns × rate of change of flux. Moving in increases the flux, moving out decreases it, so the current "
        "reverses. The induced current always opposes the change that made it (Lenz's law): pushing in, the coil's "
        "near face becomes the same pole as the magnet and repels it; pulling out, it becomes the opposite pole and "
        "attracts it. That is why you must do work to make electricity: generators in power stations do this.",
        ["Why is no current made when the magnet is still, however strong it is?",
         "Where does the energy of the current come from?",
         "How would you get more current from the same magnet?"],
        "Induction is ready. Point the board at a book and push it in and pull it out.",
        pitfalls=[
            "Something other than the book is in front of the distance sensor. The sensor reports the nearest thing in its view, so a hand, a leg or the table edge gives a wrong distance. You can spot it when the distance on the page does not change smoothly as you move the board; clear the line and push straight at the book.",
            "Expecting current from a magnet that is held still, or moved very slowly. The current follows how fast the flux changes, so a held magnet gives none and a slow push gives a small one. If the current graph is flat, look at the flux graph: if that is flat too, the magnet is not moving.",
            "Starting too far away. Far from the coil the flux hardly changes as the magnet moves, so the current and the buzz in your hand are tiny, and it can look as if the experiment does not work. Start near the book and compare near and far on purpose.",
        ],
    ),
    _plan(
        "generator", ["alternating current", "ac generator", "alternator", "交流电", "交流发电机", "交流"],
        "A generator: alternating current", "physics",
        "Spin the board flat on the desk like a turntable: it is a magnet turning next to a coil. Watch the current "
        "on the chart swing one way, then the other, twice every turn.",
        "The spinning is a real measurement. The coil and the current are simulated.",
        ["Lay the board flat on a smooth desk or a plate.", "Spin it by hand, about one turn a second."],
        [("spin", "The magnet turning"), ("knob", "Coil turns: 50 more per click")],
        [("induction", "always", {"motion": "spin", "turns": 100, "turns_per_click": 50, "flip_button": 0},
          "flux ∝ cos θ, current ∝ sin θ")],
        ["Spin slowly and watch the chart. How many times does the current change direction each turn?",
         "Spin faster: what happens to the height of the wave, and to how close together the peaks are?",
         "Compare the flux line and the current line: where is the current biggest?"],
        "As the magnet turns, the flux through the coil rises and falls like cos θ. The current follows its rate "
        "of change, like sin θ: it reverses twice a turn. That is alternating current. Spinning faster makes the "
        "flux change faster, so the current is larger and its frequency higher. Mains electricity is made this "
        "way, 50 or 60 turns a second.",
        ["Why is the current largest when the flux is zero?", "What sets the frequency of mains electricity?"],
        "The generator is ready. Spin the board on the desk.",
    ),
    _plan(
        "electromagnet", ["electromagnet", "electro", "coil", "iron core", "电磁铁", "电磁", "线圈", "铁芯"],
        "An electromagnet", "physics",
        "The knob sets the current, button 1 winds more turns on the coil, button 2 unwinds them, and the knob "
        "press puts the iron core in or out. Each lit pixel is a paper clip picked up.",
        "All simulated.",
        ["Hold the board to feel how hard the electromagnet pulls."],
        [("knob", "Current: 0.2 A per click"), ("button1", "Wind 10 more turns"), ("button2", "Take 10 turns off"),
         ("button3", "Knob press: iron core in or out")],
        [("electromagnet", "always", {"start_turns": 20, "amps_per_click": 0.2, "core_factor": 5},
          "strength follows turns × current")],
        ["Turn the current up from zero and count the paper clips.", "Keep the current fixed and add turns.",
         "Put the iron core in: what changes?", "Turn the current to zero: the clips drop."],
        "A current in a coil makes a magnetic field. The field is stronger with more current, more turns, "
        "and an iron core. Switch the current off and the magnetism goes: that is what makes it useful.",
        ["Why can a scrapyard crane drop a car when it wants to?", "How would you reverse the poles of an electromagnet?"],
        "The electromagnet is ready. Turn the knob for more current and press button one for more turns.",
    ),
    _plan(
        "lens", ["lens", "image", "focal", "magnif", "projector", "凸透镜", "成像", "透镜", "焦距"],
        "Convex lens: focus a candle on a screen", "physics",
        "The wall is a candle and the board is a lens with a focal length of 10 cm. There is a screen 45 cm from "
        "the candle. Slide the lens between them until the candle's image on the screen is sharp: the board beeps "
        "and buzzes. There are exactly two such places. Find both.",
        "The distance to the wall is a real measurement. The rays and the image are worked out with the lens "
        "equation, the same as a real lens.",
        ["Point the distance sensor at a wall, from about 40 cm away.",
         "Put a pencil on the floor at 45 cm from the wall: that is the screen. The lens must stay between.",
         "The light grid on the board shows what the screen shows: a sharp candle, or a blurred smear."],
        [("distance", "Object distance u, from the candle to the lens")],
        [("lens", "always", {"u_source": "distance", "focal_cm": 10, "screen_cm": 45, "aperture_cm": 4},
          "1/u + 1/v = 1/f; sharp when u + v = the screen distance")],
        ["Start near the screen and move the lens slowly toward the candle until the board beeps. Is the image "
         "bigger or smaller than the candle? Which way up?",
         "Keep going toward the candle until it beeps again. What changed?",
         "Write down u and v for both places. What do you notice? (Hint: swap them.)",
         "Move the lens inside 10 cm of the candle: why can the screen catch nothing now?",
         "Look at the rays on the page: the ray through the centre goes straight on, the ray parallel to the "
         "axis bends through F."],
        "A convex lens bends light from each point of the candle back to one point: the image, at a distance v "
        "with 1/u + 1/v = 1/f. On a screen at the wrong place the light of each point is still spread out: a "
        "blur. With the screen 45 cm away, u + v = 45 has two answers, u = 15 and u = 30: the two positions swap "
        "u and v, one enlarged (×2, a projector) and one reduced (×0.5, a camera or the eye). Closer than f the "
        "rays never meet: the image is virtual and only seen by looking through the lens (a magnifying glass).",
        ["Why are there two sharp positions and not one?",
         "What happens if the screen is closer than 4f (40 cm)?",
         "Which position does your eye use, and which a projector?"],
        "The lens is ready. Slide the board between the wall and the screen until it beeps.",
        pitfalls=[
            "Sliding the lens too fast. The image is sharp only over a short stretch, so a quick slide passes through both sharp places and you miss the beep. Move a few millimetres at a time and listen.",
            "Measuring the wrong distance. The sensor must see only the wall (the candle): a leg or a hand in front of it gives a wrong u, and the image distance then does not add up to the screen distance. Check that u + v equals the screen distance at each sharp place.",
            "Looking for a sharp image inside the focal length, or with the screen too near. There the rays never meet on the screen, so it stays blurred and the board stays silent however you slide: that is the physics, not a fault.",
        ],
    ),
    _plan(
        "refraction", ["refraction", "refract", "reflection", "reflect", "snell", "mirror", "折射", "反射", "全反射"],
        "Refraction: light entering water", "physics",
        "Tilt the board to set the angle at which a ray of light meets water. The page shows the angle of "
        "refraction: the ray bends toward the normal as it goes in.",
        "The angle is a real measurement. The ray is worked out with Snell's law.",
        ["Hold the board flat: the ray goes straight down into the water.", "Tilt it to one side to change the angle of incidence."],
        [("tilt", "Angle of incidence")],
        [("refraction", "always", {"angle_source": "tilt", "medium": "water", "direction": "into"},
          "sin i = n sin r")],
        ["Hold the board flat: the ray does not bend.", "Tilt to 30°: read the angle of refraction.",
         "Tilt to 60°: is the angle of refraction more or less than the angle of incidence?",
         "Ask for glass, a mirror, or light coming out of water to see total internal reflection."],
        "Light slows down when it enters water, so it bends toward the normal: sin i = n sin r, with n = 1.33 "
        "for water. The angle of refraction is always smaller than the angle of incidence.",
        ["Why does a straw in a glass of water look bent?", "Why does a pool look shallower than it is?"],
        "Refraction is ready. Tilt the board to change the angle of the ray.",
    ),
    _plan(
        "projectile", ["projectile", "launch", "throw", "trajectory", "cannon", "抛体", "平抛", "斜抛", "抛物"],
        "Projectile motion", "physics",
        "Tilt the board to aim a launcher, turn the knob to set the speed, and press button 1 to fire. The "
        "ball flies across the grid and the page shows how far it went.",
        "The launch angle is a real measurement. The flight is worked out, with no air resistance.",
        ["Hold the board flat, then tilt it to aim: the page shows the launch angle."],
        [("tilt", "Launch angle"), ("knob", "Launch speed: 1 m/s per click"), ("button1", "Fire")],
        [("projectile", "always", {"angle_source": "tilt", "start_speed": 5, "speed_per_click": 1,
                                  "fire_button": 1, "g": 9.8}, "range = v² sin 2θ ÷ g")],
        ["Fire at 30°, 45° and 60° with the same speed. Which goes furthest?", "Compare the ranges at 30° and 60°.",
         "Double the speed at 45°: how many times further does it go?", "Find the angle that keeps the ball in the air longest."],
        "A projectile moves sideways at a steady speed while gravity pulls it down. With no air resistance "
        "the range is v² sin 2θ ÷ g: greatest at 45°, and the same for 30° and 60°.",
        ["Why do 30° and 60° give the same range?", "How would the flight change on the Moon?"],
        "The launcher is ready. Tilt the board to aim, turn the knob for speed, and press button one to fire.",
    ),
    _plan(
        "newton2", ["second law", "f = ma", "f=ma", "acceleration and", "牛顿第二", "加速度"],
        "Newton's second law", "physics",
        "A cart on a track. The knob sets the pull, the buttons add and remove masses, and the knob press "
        "lets the cart go. Watch how force and mass change its acceleration.",
        "All simulated.",
        ["The empty cart is 0.5 kg, each added mass is 0.5 kg, and the track is 1 m long."],
        [("knob", "Pulling force: 0.5 N per click"), ("button1", "Add a mass to the cart"),
         ("button2", "Take a mass off"), ("button3", "Knob press: let the cart go")],
        [("newton2", "always", {"start_force_n": 1, "force_per_click": 0.5, "cart_kg": 0.5, "add_kg": 0.5,
                               "track_m": 1}, "a = F ÷ m")],
        ["Let the empty cart go with a 1 N pull and note the acceleration.", "Double the force: what happens to the acceleration?",
         "Go back to 1 N and add one mass, doubling the total: what now?", "Fill a table and check a = F ÷ m each time."],
        "Newton's second law: acceleration is proportional to the force and inversely proportional to the "
        "mass, a = F ÷ m. Twice the force gives twice the acceleration; twice the mass gives half.",
        ["Why does a loaded lorry take longer to get up to speed?", "What force gives a 2 kg cart an acceleration of 3 m/s²?"],
        "Newton's second law is ready. Set the force with the knob, then press the knob to let the cart go.",
    ),
    _plan(
        "spring_mass", ["oscillat", "harmonic", "on a spring", "mass on a spring", "bounce", "rubber band",
                        "弹簧振子", "简谐", "振子"],
        "A mass bouncing on a spring", "physics",
        "Hang the board from a rubber band or a soft spring and set it bouncing. The motion sensor times the "
        "bounces and works out how stiff the spring is.",
        "A real measurement. The board with its parts weighs about 150 g: weigh yours if you can.",
        ["Loop two or three rubber bands together and hang the board from a desk edge, with slack in the USB cable.",
         "Pull it down 2 cm and let go."],
        [("shake", "The board itself is the bouncing mass")],
        [("oscillation", "always", {"mass_kg": 0.15}, "T = 2π√(m ÷ k)")],
        ["Let it bounce at least five times and read the period.", "Pull it down further: does the period change?",
         "Use two bands side by side (a stiffer spring) and measure again.", "Tape a few coins to the board and measure again."],
        "A mass on a spring bounces with period T = 2π√(m ÷ k). A heavier mass bounces more slowly, a stiffer "
        "spring more quickly, and the size of the bounce makes no difference.",
        ["If the mass is four times as large, how many times as long is the period?", "Would the period change on the Moon?"],
        "The spring experiment is ready. Hang the board on a rubber band and let it bounce.",
    ),
    _plan(
        "specific_heat", ["specific heat", "heat capacity", "heating", "warms faster", "比热", "吸热"],
        "Heating water and oil", "physics",
        "Two beakers, one of water and one of oil, sit on identical heaters. Button 1 switches the heaters on "
        "and off. Watch which one warms faster.",
        "All simulated: the board's ports are full, so the kit's temperature sensor is not plugged in.",
        ["The left column of the grid is water and the right column is oil: blue is cold, red is hot.",
         "Each beaker holds 100 g and each heater gives 500 W."],
        [("button1", "Heaters on and off"), ("button3", "Knob press: start again")],
        [("specific_heat", "toggle:1", {"substance_a": "water", "substance_b": "oil", "mass_g": 100,
                                       "power_w": 500, "start_c": 20, "reset_button": 3}, "ΔT = P t ÷ (m c)")],
        ["Switch the heaters on for 20 seconds and read both temperatures.", "Which rose more, and by how many times?",
         "Carry on until the water reaches 100 °C: what happens to its line on the chart?",
         "Ask for sand and water to see why a beach gets hot while the sea stays cool."],
        "The specific heat capacity c is the energy needed to warm 1 kg by 1 °C: Q = c m ΔT. Water's is "
        "about 4200 J/(kg·°C), twice that of oil, so on the same heater it warms half as fast.",
        ["Why is water used in radiators and car cooling systems?", "Why is the seaside cooler than inland on a hot day?"],
        "The heating experiment is ready. Press button one to switch the heaters on.",
    ),
]

BY_ID = {p["id"]: p for p in PRESETS}

# Shown first on the page: the experiments a blackboard explains worst, made with the most care.
FEATURED = ["induction", "lens", "titration"]

# What a student's hands do in each experiment: shown under its title in the page's list.
HANDS = {
    "flame_test": "press, blow", "magnet": "two boards: walk together", "third_law": "push at a wall",
    "titration": "tip to pour, shake to swirl", "indicator": "pick, pour", "hydrogen": "tip in, pour, light",
    "permanganate": "pick, shake, pour", "limewater": "tip in, pour, test the gas",
    "copper_hydroxide": "pick, shake, pour", "catalyst": "pour, tip in, test with a splint",
    "starch_iodine": "pour, shake, pour", "cabbage": "pour, compare", "baking_soda": "tip in, pour, read the thermometer",
    "pendulum": "swing", "free_fall": "drop", "geiger": "move, press", "circuit": "press, turn",
    "states": "turn up the heat", "resonance": "turn, feel", "hooke": "push, pull", "motion": "walk",
    "friction": "tilt, press", "slope": "tilt", "circular": "spin", "energy": "lift, lower",
    "collision": "slide, bump", "pitch": "turn, clap", "beats": "turn, listen", "doppler": "move fast",
    "echo": "walk", "thunder": "press, count", "colors": "press", "reaction": "press fast",
    "boyle": "squeeze", "parallel": "press, turn", "quake": "tap",
    "waves": "turn", "lever": "press, slide", "buoyancy": "lower", "induction": "push in, pull out, feel it push back", "generator": "spin",
    "electromagnet": "turn, press, feel", "lens": "slide to focus", "refraction": "tilt", "projectile": "aim, fire",
    "newton2": "turn, press", "spring_mass": "bounce", "specific_heat": "press, watch",
    "depth": "point, hold shapes, guess",
}


def match(text: str) -> dict | None:
    """The preset whose keywords appear most in `text`, or None."""
    text = (text or "").lower()
    best, score = None, 0
    for p in PRESETS:
        s = sum(1 for k in p["keys"] if k.lower() in text)
        if s > score:
            best, score = p, s
    return best


# Predict first, then measure: the student writes down a number before doing the experiment,
# then records each trial beside it (an idea from TOGETHER Science). `read` is the label of
# the readout the trial records, so the prediction is compared with what was measured.
PREDICT = {
    "pendulum": {"ask": "The string is 50 cm long. Predict the period T: the time for one swing there and back.",
                 "read": "Period T", "unit": "s"},
    "free_fall": {"ask": "Predict how long the board takes to fall 30 cm, in milliseconds (1 s = 1000 ms).",
                  "read": "Fall time t", "unit": "ms"},
    "friction": {"ask": "Predict the friction coefficient μ of your object on the book (between 0 and 1).",
                 "read": "Recorded μ", "unit": ""},
    "titration": {"ask": "The acid and the base have the same concentration. How many mL of base will "
                         "neutralise the 25 mL of acid?", "read": "Titrant added", "unit": "mL"},
    "lens": {"ask": "f = 10 cm and the screen is 45 cm from the candle. How far from the candle is the lens "
                    "at the nearer sharp place?", "read": "Object distance u", "unit": "cm"},
}
for _id, _p in PREDICT.items():
    BY_ID[_id]["predict"] = _p

# For the teachers' "Make" panel: how each featured experiment was designed. `real_lab` is
# the experiment in a school with a lab, `board_is` what the board stands for, and `steps`
# pairs every step (same order as the preset's steps) with what happens in a real lab and
# what the class gets instead: (channel, what it shows), channel one of lights, motor,
# speaker, screen, page.
CHANNELS = ["lights", "motor", "speaker", "screen", "page"]
DESIGNS = {
    "induction": {
        "goal": "A current flows in a coil only while the magnetic flux through it is changing.",
        "real_lab": "A bar magnet is pushed in and out of a coil of wire joined to a galvanometer; "
                    "the needle swings one way going in, the other way coming out.",
        "board_is": "The magnet. A book stands in for the coil.",
        "steps": [
            ("The magnet rests in the coil: the needle stays on zero.",
             [("page", "galvanometer at 0, flux high but flat on the graph"), ("screen", "Coil current 0 mA")]),
            ("Pushing in makes the needle swing; faster gives a bigger swing.",
             [("page", "needle swings, current graph follows the slope of the flux"),
              ("screen", "current in mA"), ("lights", "light runs round the edge the way the current flows")]),
            ("Pulling out swings the needle the other way.",
             [("page", "needle and current graph go negative"), ("lights", "the light runs the other way round")]),
            ("Lenz's law: the coil's current makes a pole that opposes the motion; you feel the extra work.",
             [("motor", "the board buzzes harder the bigger the current"), ("page", "the coil's near pole drawn N or S")]),
            ("The field is stronger near the magnet: the same movement close up gives more current.",
             [("page", "field lines crowd near the magnet, more lines cross the coil"), ("screen", "bigger mA close up")]),
            ("A reversed magnet or more turns of wire change the direction and size of the current.",
             [("page", "red/blue ends swap; turn count on the coil"), ("screen", "sign and size of the current")]),
        ],
    },
    "lens": {
        "goal": "A convex lens makes a sharp real image only at certain distances, given by 1/f = 1/u + 1/v.",
        "real_lab": "A candle, a convex lens and a white screen on a metre rule; the lens is slid until "
                    "the candle's image on the screen is sharp.",
        "board_is": "The lens. A wall is the candle, a pencil on the floor marks the screen.",
        "steps": [
            ("Sliding the lens, the image on the screen comes into focus: enlarged and upside down.",
             [("speaker", "beep at the sharp place"), ("motor", "a short buzz there"),
              ("page", "the rays meet on the screen, the image is drawn inverted"), ("screen", "SHARP and the magnification")]),
            ("A second sharp place nearer the candle gives a smaller image.",
             [("speaker", "second beep"), ("page", "smaller inverted image, both places marked")]),
            ("u and v are measured with a ruler; the two places swap them.",
             [("page", "u and v written for both places")]),
            ("Inside the focal length no image falls on the screen (a magnifying glass).",
             [("page", "rays spread; the virtual image is drawn behind the lens"), ("lights", "a dim blur")]),
            ("Ray diagram drawn in the exercise book.",
             [("page", "the three principal rays drawn live as the lens moves")]),
        ],
    },
    "titration": {
        "goal": "At the endpoint the acid is exactly neutralised; near it, one drop changes the pH a lot.",
        "real_lab": "Sodium hydroxide runs from a burette into hydrochloric acid with phenolphthalein, "
                    "swirling the flask, until one drop leaves it permanently pink.",
        "board_is": "The burette and its tap: tipping it opens the tap; shaking swirls the flask.",
        "steps": [
            ("The pupil predicts the endpoint volume from the concentrations.",
             [("page", "burette full at 0.00 mL")]),
            ("Base runs in quickly; the solution stays colourless.",
             [("page", "the stream and the ions: each OH- meets an H+"), ("screen", "volume in mL"),
              ("lights", "the flask's colour")]),
            ("The pH barely changes far from the endpoint.",
             [("page", "the pH curve stays flat")]),
            ("Drop by drop with swirling: a pink cloud forms where each drop lands and fades, until one stays.",
             [("speaker", "a click for each drop"), ("motor", "a small buzz as you swirl"),
              ("page", "pink clouds that swirl away"), ("lights", "the flask turns pink at the end")]),
            ("The burette is read and the result compared with the expected volume.",
             [("page", "the verdict: how far past the endpoint"), ("speaker", "a tone at the endpoint")]),
            ("Near 25 mL a single drop moves the pH by several units.",
             [("page", "the steep part of the curve and the last drop's pH change")]),
        ],
    },
}
for _id, _d in DESIGNS.items():
    assert len(_d["steps"]) == len(BY_ID[_id]["steps"]), _id
    assert all(c in CHANNELS for _, fb in _d["steps"] for c, _ in fb), _id
