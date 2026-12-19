# Build notes

## 2026-12-19: Chapter two, "What am I?"

### What you do
1. Once you've bought the navigation core, talk to Leo. He tells you that you're a perpetual.
2. Leo sends you to Stella, and Stella sends you to CV.
3. Fix the ship, fly to the Rusty Rocket and talk to CV, then Ruby. She asks what you want.

### Where things are
- `assets/dialogues/chapter_two.json`: every word, and the order of the scenes. **Placeholders, for Max to rewrite.**
- `chapter_two.py`: decides whose turn it is to talk.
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
- Ship upgrades bought from a merchant still aren't saved.
- Mars, Luna, Vesta and the other planets still land in a blank room with no charger.
- Loading a save puts you at the map's starting point, not where you stood.
- Nothing uses Ruby's answer or the witness yet.
- Undecided: how Dex's case ended, and where Zack is now.
