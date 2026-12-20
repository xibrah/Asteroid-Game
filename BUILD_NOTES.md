# Build notes

## 2026-12-19: Chapter three, a home of your own

### What you do
1. After Ruby's question, ask Mayor Gus for a plot. He treats you the same as everybody.
2. Earn 300 credits: shoot asteroids, sell the ore to Leo. Stake the claim at the south end of the township.
3. Carve it out (26 pieces), make a door from the iron, and pay 150 credits to join the power.
4. The lights come on, and what you told Ruby comes back to you. Charging at home is nearly free.

### Where things are
- `homestead.py`: claiming, carving, the door and the power. Prices are at the top.
- `assets/dialogues/chapter_three.json`: every word. **Placeholders, for Max to rewrite.**
- `assets/maps/psyche_township.csv`: the plot is `K` (rock), `L` (doorway) and `O` (meter). Draw it bigger and it still works.
- `chapter_two.py` is now `story_scenes.py`, and runs the conversations for every chapter. Add new chapter files to `CHAPTERS` at the top.
- New facts remembered: `gus_offered_claim`, `signed_new_droid` or `signed_blank`, and `has_home`.

### Also changed
- The ship's laser hits the first asteroid it touches. Before, it only hit at its far end.

### Quest log (after Max's review)
- One list: each chapter is a quest, with its steps ticked off underneath. Finished quests stay, ticked. Up / Down chooses one, and the pane on the right explains it.
- `quest_log.py` works out every tick from the game itself. Nothing new is saved, so older saves work.
- `assets/quests/story_quests.json`: titles, explanations and step names. **Placeholders, for Max to rewrite.** A new step needs a story fact as its `id`, or a line in `step_done`.
- The banner is now just the current step. It fades 10 seconds after the step arrives (walking, standing or flying; menus and talking don't count), and comes back for the next one.
- Low battery (15% or less) always shows its own banner, in every chapter, until you charge. The longer hint is in the quest log, under "Next".
- People no longer hand out "Help with an important task", which could never be finished. `quests.json` is untouched, for when those quests are real.

### Space screen
- The battery meter shows at the top right.
- The cargo total and the ore list no longer share a line.
- The destination arrow's label is two short lines, so it stays clear of the banners and the ore list.

### Power in space
- Flying uses as much battery as standing still. Run out, and a tug tows the ship to the nearest dock with a charger, for 10 times the on-foot fee.
- The Onboard Charger is sold with the other ship upgrades. With it, being aboard (flying or in the cabin) slowly charges you.
- `SPACE_RESCUE_MULTIPLIER`, `CHARGER_PRICE` and `CHARGER_SECONDS` are at the top of `awakening.py`.
- Ship upgrades are now saved.

### Left hanging on purpose
- The bare patch of wall by the door, and the name on the form. Nothing uses either yet.

## 2026-12-19: Chapter two, "What am I?"

### What you do
1. Once you've bought the navigation core, talk to Leo. He tells you that you're a perpetual.
2. Leo sends you to Stella, and Stella sends you to CV.
3. Fix the ship, fly to the Rusty Rocket and talk to CV, then Ruby. She asks what you want.

### Where things are
- `assets/dialogues/chapter_two.json`: every word, and the order of the scenes. **Placeholders, for Max to rewrite.**
- `story_scenes.py`: decides whose turn it is to talk.
- Facts the game remembers (saved): `leo_looked`, `stella_sent_you`, `cv_took_the_case`, `ruby_asked`,
  one of `want_past` / `want_lights` / `want_home` / `want_unsure`, and `miner_saw_wreck`.
- `miner_saw_wreck`: you ran out of power at the crash site before the ship was fixed, so a miner saw the wreck. Nothing uses it yet.

### Rule for writing
Fog of war: people only know what they could have seen or been told. Leo has no idea which ship you were fixing.

### Also changed
- The conversation box grows to fit its text.

## 2026-12-19: Doors

Rule for maps: doors and corridors are at least two tiles wide. You are one tile wide, so a one-tile gap needs pixel-perfect steering.
Widened every single door (`D`) and single exit (`E`), plus the corridor to the Pallas guard rooms.

## 2026-12-19: Awakening (chapter one)

Set after Book 3. New_Droid is a perpetual who wakes blank in a wreck near Psyche Township.

### What you do
1. Wake at the crash site with 40% battery, no credits and no memory.
2. Dig iron and copper. Patch the hull, rewire the power coupling.
3. Dig more ore, walk to the township, sell it to Leo, and buy a navigation core.
4. Charge up, if you can afford it. Fit the core at the helm. Fly.

If the battery runs out, somebody carries you to power and leaves a bill. Credits can go below zero.

### Where things are
- `awakening.py`: battery, charging, digging, repairs. Numbers to tune are at the top.
- `assets/dialogues/awakening.json`: every word of the story. **Placeholders, for Max to rewrite.**
- `assets/maps/crash_site.csv`: the opening map. Edit it like the others.
- New map letters: `Z` charger, `I` iron, `U` copper, `N` titanium, `J` hull breach, `Q` power coupling.

### Also changed
- Docking at Psyche, Ceres or Pallas now lands on its real map, not a blank room.
- Ore can be sold, and upgrades work, before your first flight. There is one pile of ore, not two.
- "Press E" hints show when you get close, not after you press E.
- Pallas Wardenhouse: added a door and widened the exit, which couldn't be reached on foot.
- Saves keep the battery and repairs. Older saves load with a working ship and a full battery.

### Not done
- The Cargo Holds upgrade is sold, but the ship's real cargo limit never changes.
- Mars, Luna, Vesta and the other planets still land in a blank room with no charger.
- Loading a save puts you at the map's starting point, not where you stood.
- Nothing uses the witness yet.
- Undecided: how Dex's case ended, and where Zack is now.
