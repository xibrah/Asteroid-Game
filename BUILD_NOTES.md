# Build notes

## How to run the tests

In the game's folder:

    python -m pip install pygame
    python tests/run_all.py

It plays the game without a window, by pressing keys, and takes a few minutes. To run one file:
`python tests/run_all.py test_upgrades.py`. Pygame is required because the test runner imports the game.
Your saves are safe: the tests save to a temporary folder, and check at the end that `saves/` didn't change.

- `tests/driver.py`: the robot player. Walking, talking, buying, flying.
- `tests/test_*.py`: one file for each part of the game.
- `tests/fixtures/`: copies of two old saves, to check that old saves still load.

## 2027-01-01: Choosing your own name

- `naming.py`: whoever first needs it in writing asks: Gus for the claim form, or CV for a byline if you sign the big story first. You write
  one, take one of three suggestions (and three others, as often as you like), keep New_Droid, or leave it blank. Gus changes it any time.
- The names to suggest, and most of the words, are in `assets/data/names.json`. Leo asks first, in chapter two, and you haven't got one.
- To use it in a line: `{you}`. Beside a usual line, one with `_named` after its key is for when you have a name (`naming.pick()`).
  A blank name keeps the usual lines. Neighbours, news, a signed story, the claim page and the Self page use it so far.
- To have somebody else ask, `naming.offer()` adds the writing and the suggestions to any talk.
- Names have at most 16 letters, digits, spaces and ' - _ . and nothing else, whoever sends them: `clean()`.
- For the 3D game: `naming.tell()` is the name being written, or None, and `hear({"name": "the whole name so far"})` replaces it.
- Saved under `naming`. Older saves have New_Droid or a blank, whichever they signed.
- Tests: `tests/test_naming.py`.

## 2027-01-01: Freelancing for CV

- `freelance.py`: small reporter jobs for `CV` at the Rusty Rocket, from the end of chapter two (`opens_after`). Four so far, in order, with no
  hurry: a photo, two quotes, the docking log, and the old quest `the_truth_behind_news`, which uses all three and gives the press pass.
- The jobs and every word are in `assets/data/freelance.json`. A new job of the same three kinds needs only an entry and words there, and a
  step in `story_quests.json`.
- Photo: you have CV's old camera (C). You have to be near enough, face it, and have no wall between: `in_picture()`.
- Quote: people say it bluntly first. Print that, and CV pays more. Let them put it their own way, and it earns points (`fair_quote:...`).
- The docking log is live: what's ordered and hasn't left, and what's under way, from `trade.py`.
- The last story can have your name under it. Signed, its points (Pallas up, Earth down) arrive once they've read it, and Earth knows your
  pass: the `earth_flagged_pass` story fact. Unsigned, nobody hears. That quest no longer gives XP.
- The press pass is the `press_pass` story fact (`freelance.has_pass()`), and an item. With it a few people talk on the record: `press`.
- Whatever is printed is news, kind `printed`: the neighbours bring it up.
- For the 3D game: `freelance.tell()` says what's wanted here and where it is, and `hear({"photo": [x, z]})` takes a picture that way.
- Saved under `freelance`. Finished jobs are story facts.
- Tests: `tests/test_freelance.py`.

## 2027-01-01: Who saw that

- Shooting a faction's ship in space only counts once that faction knows. A ship of its own within sensor range saw it, or a port of its
  own within `port_sees`: at once. Only somebody else saw it: `word_travels` seconds later (`factions.hear_later()`). Nobody: never.
  A ship you hit that still flies has seen you. Pirates don't tell. The same goes for the points its enemies give you.
- When you shoot one down you read "Somebody saw that" or "Nobody saw that", unless everybody it matters to was there.
- A pirate nobody saw you get earns nothing, until you tell `CV` "That was me." when the story comes up.
  After that Gus, Ruby and the Deck Chief know it was you, and say so once (`claimed`).
- Shooting in towns stays as it was: everybody there hears it. So does everything you do face to face.
- Gus, Ruby and the Deck Chief tell news too: `tellers` in `assets/data/news.json` says where each lives and how soon they hear, and each
  only tells the kinds they have words for. Gus only tells what touches the township.
- Saved as `word` under `factions`, and `told` under `news` (which replaces `printed`).
- Tests: `tests/test_faction_ships.py`, `tests/test_news.py`.

## 2027-01-01: The public record

- `news.py`: one more side in the war game, which gives no orders and only gets reports. A freighter's crew, a patrol or an empty shelf
  tells it what really happened. `CV` at the Rusty Rocket tells you, three stories a visit, each once: "What's the news?"
- Nobody hears of anything before it could have reached them: soon if it happened where they live, later if it didn't. CV asks around
  first, so CV is later still. After three days it isn't news.
- Neighbours pass the same stories on, without the details. The one who lives closest to your front door (`residents.closest()`) hears
  first, then the chatty ones, and only those bother with small news. This replaces `trade.gossip()`.
- If you held up the freighter, or shot the pirate, the record only knows that nobody knows who did.
- Only the kinds in `assets/data/news.json` are ever told. What's reported to one faction never gets here.
- To have people talk about something new, give its kind a `weight` and words there, and call `game.news.tell()`. The heaviest comes first.
- Saved under `news`. Older saves start with nothing to tell.
- Tests: `tests/test_news.py`.

## 2026-12-30: You bring furniture home yourself

- Furniture bought or found away from home goes into your ship's hold: `home.aboard`, 5 of the hold a piece (`PIECE_ROOM`). At home, with your
  ship docked on Psyche, take it out at the locker. Then it's ready to put down. From the township store it's still carried round to your home.
- No room, or your ship isn't docked on the world you're on: you're told, and it isn't sold. A find with no room for it stays in its heap.
- `game.cargo_used` is ore, furniture and freighters' crates (`trade.hold`) together. The tug brings all of it in. Pirates who
  take the whole hold take all three. Half your ore is still only ore. Shoot them down and it spills, to be picked up. Shops only
  offer to take the crates off you, never your own furniture.
- What an older save has waiting at home stays there.
- Tests: `tests/test_bringing_home.py`.

## 2026-12-30: Factions on orders, and goods that come from somewhere

The four factions now play the war game too, and what they mostly fight over is freight.
- `kriegsspiel.py`: a commander each for Earth, Mars, Pallas and Psyche. They get reports and choices, never the game. Earth
  and Mars send freighters, and hold them back from a route after a raid, for up to a day. Earth's yacht from Luna patrols
  the worst route. Pallas sends a privateer after Earth's goods when somebody on the dock talks. Psyche's miners stay close
  to home while there's trouble nearby. News takes 45 seconds to reach them.
- The umpire's turns (90 seconds) now go by while you walk about too, not only when you launch. Not while your ship is adrift.
- `trade.py`: each port wants some of what the others make (`assets/data/trade.json`). When it runs low it orders more, a
  freighter brings it, and it's on the shelf when it lands. A haul's place in space comes from the clock.
- Two Earth freighters are new. Earth flies any trip to or from its own ports (Ceres and Luna), and the Rodgers freighter, with
  its cutters, the rest. Pirates rob anybody. Pallas only takes what Earth made, off Earth's ships, and leaves Mars's alone.
- Robbed while you watch: a freighter under half its hull lets the cargo go. Shoot the pirate down and the crates spill. Fly
  over them to pick them up; each takes 5 of your hold. Shooting the freighter down yourself works too, and costs you.
- Crates: hand them over at a shop whose port wants them (half the price, and 2 points), or put them in your locker at home
  and they're yours. Pirates who beat you take them, as they take everything.
- Shops: goods shipped in cost 1.3 times the price where they're made, and the last one 1.2 times that. An empty shelf says
  why. What Pallas took is for sale at the Core Museum, cheaper. Everything not listed in `trade.json` never runs out.
- Neighbours mention a raid, once each, for a day.
- For the 3D client: crates come in `space_view_state()["ore"]`, with the piece's name as the resource and its id as "crate". Rows of
  `home.catalogue()` can have `sold_out`, and `pays` on a row that hands something over (its price is 0).
- Saved under `trade`, and the factions' reports under `pirates`. Older saves start with full shelves.
- Tests: `tests/test_trade.py`.

## 2026-12-29: Pirates, and the war game behind them

Pirates in space, commanded the way the old Kriegsspiel was played: a captain gives orders knowing only what's in the
reports, and an umpire that knows the truth carries them out. The four factions came after: see the section above.
- `kriegsspiel.py`: the umpire, a side's reports and orders, and `pirate_captain()`. A turn is 90 seconds of `nav.clock`. The
  captain picks a route to ambush: sightings of prey draw them, patrols put them off, and both fade as they get older. After
  losing a ship, or getting loot to sell, they lie low. Commanders are only ever given reports and choices, never the game.
- Come into port with 10 ore or more aboard, and 45 seconds later the pirates know which port. They wait just outside it.
- Turns that go by while you're on foot are settled as they come, with dice for raids and losses. Traffic control warns you
  of the last raid it heard of, for a day.
- `pirates.py`: two ships. Within 700 steps they ask for half your ore. Stop your engines and they take it without firing.
  Keep going or shoot, and they circle you and fire. Below 35% hull they ask once more: stop, and they take everything but
  leave you flying. Fight to the end and it's the usual tug, with your hold empty.
- They leave you alone near ports, until your home has power, and if you have 25 points with whoever backs them. Each crew
  has its own backer, mostly themselves. Nothing in the game says who.
- Shoot one down and its hold spills, with what it took from you if it hasn't sold it. It earns 4 points with Mars, 3 with
  Earth and 3 with Psyche. Martian cutters and Earth yachts shoot at pirates too. A new crew comes after 720 seconds.
- A pirate that a patrol has shot to half its hull runs. If you can see it, the patrol says so over the radio (`Band.running()`).
- Numbers and words: `assets/data/pirates.json`. The ship is `pirate` in `space_factions.json`; it flies the privateer's hull
  for now.
- `space_view_state()` has no new keys. Pirates are ships of kind `pirate`, and what you're told comes in `words`.
- What the pirates know and hold is saved under `pirates`. Older saves start without it.
- Tests: `tests/test_pirates.py`.

### They come aboard

When pirates shoot your hull away, the 3D game doesn't call the tug. They lock on, and three or four of them come into your cabin.
- `boarding.py` decides what they want and how it ends, and `boarding_leader()` in `kriegsspiel.py` what they do next, going by what
  somebody standing there could see. Numbers and words: `assets/data/boarding.json`.
- Your gun away, or no gun: they empty the hold in 14 seconds and go. A gun in your hand, or a shot, and it's a fight. Put it away
  at any time and they stop. When you're down to 35% health they ask once more.
- Nobody bleeds. One who has had enough gives up and runs for the airlock. When 60% have, the rest go too: you keep your ore, and
  each one who gave up drops 30 credits. Fight until your health is gone and that's a game over, as for anything else (`dying.py`).
- You can't fly, leave or save while they're aboard. Your hull is left at 10%, with the patches to mend outside.
- Each crew is seven people, the same ones until both their ships are lost. The ones who stayed behind come next time.
- For the 3D client: set `game.boarding.client = True`, or none of this happens. `boarding.tell()` is who's aboard and how far it has
  gone, or None. `boarding.hear({"boarding": "event", ...})` takes who you hit, who hit you, and who is back out.
- Their pictures are `pirate_0.png` to `pirate_11.png`.
- Tests: `tests/test_boarding.py`.

## 2026-12-30: The junkyard on Luna

Through a gate at the east edge of the spaceport's apron. It's free: dig through the heaps with E.
- A heap is `&` on any map, and `salvage.py` looks after it. It costs 3% of battery, and gives scrap metal or, now and then, one of the
  `"salvage"` pieces in `furniture.json`, which goes into your ship's hold. You get each of them once before any comes twice.
- A heap has something new after a day (`REST`). What's in it is settled by when your game began, so loading again changes nothing.
- Before your home has power there's only scrap. The chances are at the top of `salvage.py`, the words in `assets/data/salvage.json`.
- Tests: `tests/test_salvage.py`.

## 2026-12-30: Turning furniture, local shops, and gun shops on Ceres and Pallas

Furniture at home turns: R turns the ghost a quarter, F flips it.
- A piece that's been put down has `"facing"`: 0 is front towards you, 90 right, 180 away, 270 left, the same as the 3D game's. Older saves
  have none, which means 0. `home.size(placed)` is its size the way it stands. Things on a wall only flip.
- Entries in `_props.json` can say `"facing"` too: `{"furniture": "shelf", "x": 5, "y": 3, "facing": 90}`.
- The pictures of the sides and backs come from the 3D game's models: `tools/make_turned.py`.

Most props from around the worlds are furniture you can own: if it exists and fits in a home, somebody sells it. Buildings, ships, people's own things and parts of the story aren't for sale. They have the same id as the prop, use the same picture, and block the same tiles.
- `"sold_at"` in `assets/data/furniture.json` is the one place that sells a piece. Without it, that's the township store.
- Everything comes from somewhere: `"made"` is who made it, and the shop says so. `"trade"` marks goods worth shipping between
  factions, for the faction trade to use. `"salvage"` pieces are in no shop: they turn up in the junkyard.
- Ceres Port has a stall, the Core Museum a table of copies, Luna the duty-free counter, and at the Rusty Rocket you ask Ruby.

Two more gun shops, each with its own stock, range and best score.
- Port Arms, off the main hall of Ceres Port: the pistol and the rifle, and the longest range.
- The Commons Armory, at the east end of the Pallas Wardenhouse: the mining laser and Ruckus, and a short, busy range.
- `"counters"` in `guns.json` lists the shops. `gun_range.py` says how to add one. `gun_range.best` is the shop you're in.
- Tests: `tests/test_local_shops.py`, `tests/test_home.py`.

## 2026-12-30: A backpack with spare batteries

For the long walk to the old crash site: about 520 m from the township, or 90% of a battery, each way. The rover uses none of yours.
- Leo and the township store sell it for 150 credits, charged. It holds two batteries of 50%, which is enough to walk there, dig a little and walk back.
- When you're down to 15%, one is swapped in by itself, so the low battery warning only comes up when the backpack is empty.
- Every charger fills you first and then the backpack, at the same price. So do a rented room and the ship's own charger.
- `SPARE_BATTERY` and `SPARES` in `awakening.py`. The words are in `awakening.json` and `chapter_four.json`.
- Tests: `tests/test_backpack.py`.

## 2026-12-30: The Mining Laser digs ore

Only in the 3D game, like all shooting. The beam used to do nothing to a vein.
- The 3D game says which vein the beam is on, and for how long: `"ore": [[x, y, seconds], ...]` beside `"shots"`, to `gun_rules.hear()`. `awakening.burn()` adds it up. A second on a vein digs it, for the same ore and battery as digging by hand, and it rests just the same.
- `BURN_SECONDS` and `BURN_REACH` in `awakening.py`. How far the beam goes is the laser's range in `items.json`.
- A shot now goes over a vein that's dug out. That's in the 3D game (`site.js`): in here, you still walk round it.
- Tests: `test_the_mining_laser` in `tests/test_old_crash_site.py`.

## 2026-12-30: Neighbours and shops from the first visit

The township's people are there from chapter one, and its shops, the mining office and the gun shop are open. They used to wait for your home to have power.
- Until then everybody is a stranger (`residents.strangers()`): the label says "Stranger", or their job if they work a counter. They say one of their nature's "stranger" lines in `residents.json`, give no name, take no gifts, and don't count as met.
- When your home gets power, the same people become your neighbours, and everything about them works as before.
- They're made up the first time you come to town. A new game picks them by when it began, so in the 3D game each game has its own people. Older saves with a carved plot get the ones they always would have.
- Nobody walks across your plot, carved or not.
- Buildings are open unless `locations.json` gives them an "opens_after". Only your home has one. "always_open" is no longer read.
- Guns are for sale from the start, so #27 enforces the peace from the start too (`gun_rules.law`). Dying with no save to go back to, you get up again where you were.
- Things you did early (a job, a room, the store) are already ticked in chapter four's list.
- Tests: `tests/test_strangers.py`.

## 2026-12-25: The settings page

The last tab behind Q: Save, Load and Quit. VR shows the same page on its own panel.
- `settings_page.py`: `page()` says what's on it, and `press()` is told what you picked. Every word is in `assets/data/settings_page.json`.
- Three saves of your own, `saves/Save 1.json` to `Save 3.json`. Nothing else writes over them. Load lists every save in the
  folder, and F6 and F7 list these too.
- Loading keeps the game you leave as `The game you left.json`. A save that's damaged, or goes wrong halfway, leaves you
  in the game you were in.
- Quit goes where Esc goes: the start screen.
- `save_system.py`: a save is written beside the old one and then swapped in, so one cut short can't spoil it. A save made on a
  spacewalk has you back in the cabin, where it used to leave you in an empty room.
- The menu's open and shut in one place now: `open_tab()`, `close_menu()` and `menu_showing()` in the main game.
- Tests: `tests/test_settings_page.py`.

## 2026-12-25: The old crash site is part of the surface

You walk or drive in through a gap in the rock on its east side, and nothing loads. It isn't a place behind a door any more.
- `surface_site.py` lays a map on the surface. To add another: a letter on level ground in `assets/surface/psyche.csv`, and a line in `SITES`.
- `surface.leads_to()` in `load_location` turns the old way in into the new one. "Old Crash Site" in the travel menu puts you at the gap.
- A save made in the old site opens where you stood: `put_back()`, from `save_system.py`.
- The veins, crates and charger are ordinary tiles, at the surface's own metres. You can't dig from the driver's seat.
- Chapter one's `crash_site` is as it was.
- Tests: `tests/test_old_crash_site.py`, `tests/test_surface.py`, `tests/test_kiosks.py`.

## 2026-12-25: Shooting anywhere

Only in the 3D game. The flat one has nothing to shoot with. `gun_rules.py` decides what comes of it, and `assets/data/gun_rules.json` says which rule each place has, with the words, which have had their lore check.

- Home, both crash sites and Psyche's surface: free. At home there are cans on your shelf and locker, once you own a gun.
- Your ship: about one shot in three goes through the hull and costs 3% of it. That leaves a red patch to mend on a spacewalk. Shooting never takes the hull below 40%.
- Towns, shops, the Rocket and the stations: people duck. Shots within ten seconds of each other are one disturbance. Each costs 2 points with the faction that runs security there, and hitting somebody costs 5 more. Then security comes: see "Who runs security".
- People bring it up for two township days when you talk to them. Nobody can be killed or hurt.
- The Rocket costs no points, because Ruby runs her own security. The Shipyard costs Psyche points, because its security answers to #27.

## 2026-12-25: The sighted rifle, and a gun bench at home

- Longshot (`sighted_rifle` in the files), at The Loud End. In `guns.json`, `scope` and `fore` are what make it one you look through and hold with two hands.
- The gun bench is furniture, from the township store. `gun_bench.py` is all of it, and `home.py` opens and saves it. The words, prices and what each thing does are in `assets/data/gun_bench.json`.
- Your own rounds: a box costs ore, from what you carry and then from your locker. They go in first, the last made before the rest. Plain rounds stay free.
- Parts change how one of your guns handles, by multiplying what `guns.json` says. The guns on the shop's counter stay as they were.
- The flat game can buy and make everything, but still has nothing to shoot.
- Tests: `tests/test_gun_bench.py`.

## 2026-12-25: Dying, and #27

- `dying.py` is the one rule for getting hurt: `game.awakening.dying.hurt(how much, "what did it")`. At zero you read one page, and then `settings.come_back()` puts you in the newest save of this game. `back()` is what happens at zero, so a backup of yourself would go there. Health comes back by itself after 8 quiet seconds.
- `assets/data/dying.json` has a page for each cause, and `robots`: how many times harder a cause hits a robot, which you are. Nothing uses that yet. It's for explosives.
- In space only the Sun ends the game. "SUN AHEAD" comes up 5 seconds before you'd be in its heat. Everything else in space still gets you a tow.
- #27 is the only one who uses force on Psyche, the township and the Shipyard alike (`"does": "kill"` in `gun_rules.json`). The first time, people ask you kindly. Another shot 3 seconds later, or hitting somebody else, brings #27, who warns you once. A shot after that and #27 kills you in about 3 seconds. Putting your gun away ends it at any moment. After 5 minutes without a shot the warning is forgotten.
- #27 follows you through doors on Psyche, but never leaves the spot the story needs in here: only the 3D game's figure walks. Before your home has power, #27 doesn't come at all.
- Nothing is saved for 8 seconds after you're hurt, or while #27 is coming, warning you or has you (`save_system.danger()`). Putting your gun away ends that.
- Two more mods: a long scope for the Longshot, and a small scope for the pistol. A mod's `sets` puts values in `guns.json`'s place, where `times` multiplies them.
- Tests: `tests/test_gun_rules.py`, `tests/test_sun.py`, `tests/test_gun_bench.py`.

## 2026-12-25: Who runs security

`"security"` in `assets/data/gun_rules.json` has one entry for each area, and every town place names one. Each says which faction runs it, who comes for you, whether they kill or take, and what they say.

| Where | Faction | Who | Does |
|---|---|---|---|
| Psyche Township, its shops, the Shipyard | Psyche Township | #27 | kill |
| Ceres Port | Earth | a sheriff | take |
| Luna Spaceport | Earth | port police | take |
| The Rusty Rocket | none, Ruby's own | the bouncer | take |
| Pallas Wardenhouse, the Core Museum | Pallas | a robot guard | take |

- `game.gun_rules.security(place)` returns `{id, faction, who: {id, name, kit}, does}` or None, for anything that wants to know whose place it is. Faction agents can read it.
- Take: you're asked once. Another shot 3 seconds later, or hitting somebody, and they walk over and take the guns in your hands. If you've put them away by then, nothing happens. Draw another gun and they show you out: to your ship if it's docked there, and otherwise next door.
- A gun they've taken never leaves your inventory. `gun_rules.kept` only keeps it out of your hands, and it isn't saved. Any other place, loading, dying or a tow ends it. So a gun can't be lost.
- The 3D game's figure walks over (`law.js`). Whoever isn't in `npcs.json` (the sheriff, the port police, the museum's robot guard) comes in by the door and leaves again when you aren't looking.
- Tests: `tests/test_gun_rules.py`.

## 2026-12-25: New_Droid's flag, the headgear and the landing zone

- The stake at the old crash site is New_Droid's own flag. Any prop on a site can have "says", in its `_props.json`: you read it when you stand by it. No fee, and nothing is saved.
- The surface's door to the township is "Old Main Headgear". `PADS` in `surface.py` marks ground for ships to land on, round one of the `BERTHS`.
- Tests: `tests/test_old_crash_site.py`, `tests/test_surface.py`.

## 2026-12-25: The surface of Psyche, and a rover to drive on it

Open ground between the township, the Shipyard's lift and the old crash site. It opens once your ship flies.
- `surface.py`: the doors, what stands on the surface, and the drawing. `surface_ground.py` makes the hills from the letters of
  `assets/surface/psyche.csv`. `surface_drive.py` does the driving, and the rover's parts in `assets/rovers/rover.csv` say how it handles.
- The 3D game drives by the same sums. `tests/data/test_drive.json` is what they must both come to.
- Tests: `tests/test_surface.py`.

## 2026-12-25: The gun shop

In the machine depths at the bottom of Psyche Township, through the east wall by the gear wheels. It has been open from the start since 2026-12-30.
It sells the Space Pistol, the Mining Laser and a new gun, Ruckus (`scattergun` in the files). The shop is The Loud End, and Tully runs it.
- The range runs north from the long counter. Only the 3D game can shoot there. The flat one shows its floor, and nobody can walk onto it.
- `gun_range.py`: which guns there are and which are yours, for the 3D game anywhere; the range's map; and your best score, which is saved.
- `assets/data/guns.json`: how each gun handles. Name, damage and range stay in `items.json`.
- `assets/maps/gun_shop.csv`: the shop and the range. Its small letters are listed at the top.
- Tests: `tests/test_gun_shop.py`.

## 2026-12-25: The Rusty Rocket stands on Ceres

You land at Ceres Port and walk over to the Rocket. It's no longer a stop of its own in space or on the map, and N doesn't offer it.
- From the Rocket the way out is the port. Your ship is boarded there.
- Older saves: a ship docked at the Rocket is at the port now, and a course to the Rocket is a course to Ceres. The oldest
  saves don't say where the ship is, so it's put on the world you're on.
- Stella and the quest list say so too (`assets/dialogues/chapter_two.json`).
- Tests: `tests/test_ceres_landing.py`.

## 2026-12-25: Places can have floors, and the Rusty Rocket has two decks

`floors.py` has the rules, and `stacked_places.py` puts them in the game. Its top comment says how to add a place.
Stairs, lifts, openings you look down through, crawlways and false walls are all letters on the maps.
- The Rocket's bar, stage and lounge are on the lower deck. Stairs on the right go up to a balcony that looks down on the stage,
  with the cabins along it: four to let, then Lark and Zach's. The captain's hatch is up there too, still locked.
- One map for each deck: `rusty_rocket.csv` and `rusty_rocket_balcony.csv`. A prop's "floor" says which.
- From a floor with an opening you see the people and furniture below, dimmer.
- A save made on a floor brings you back to your spot on it.
- Mop sweeps the balcony now. Everybody else is where they were.
- Tests: `tests/test_floors.py` on a made-up place, and `tests/test_rocket_decks.py`.

## 2026-12-25: Spacewalk repairs mend the hull

The red patches on a spacewalk come from the hull you've really lost: one for each tenth missing, rounded up, at most 10.
A whole hull has none. Mending one (E beside it) gives back its share of what was lost, and the last makes the hull
whole. The patches stay on the ship (`ship.hull_patches`), so going out again shows the same ones; more damage adds
more, and a tow clears them. After loading a save they're made again from the missing hull (`hull_patches.py`).
- Tests: `tests/test_spacewalk_repairs.py`.

## 2026-12-25: What space looks like, for VR

`game.space_travel.space_view_state()` (`space_view.py`) returns your ship, the faction ships, rocks, loose ore, shots,
floating words and the Sun within 1500 steps, as plain dicts and lists ready for JSON. It reads and changes nothing,
and draws nothing.
- Every asteroid and piece of loose ore has an `id` now, counted up as they're made (`asteroid.py`), so VR can follow
  one from frame to frame. A rock also keeps its colour. Neither draws a random number.
- `ship.max_shield_strength` is the full shield from the start, not only after a shield upgrade.
- Space can't be replayed from a seed alone: the first rocks and each faction ship's first cooldown are rolled when
  the game starts. The test re-rolls them after seeding.
- Tests: `tests/test_space_view.py`, including the same seeded flight with and without it, which must end the same.

## 2026-12-25: Home furniture as fixed props

A map's `_props.json` can stand a piece of home furniture, so a chair looks the same at home, in a bar and in VR:
`{"furniture": "chair", "x": 5, "y": 3, "flip": false}`. The name is an id in `assets/data/furniture.json`, which gives
its size, picture and whether it blocks; x and y are its bottom-left tile. You can't pick it up. An unknown name is left
out with a warning (`props.py`).
- Tests: `tests/test_furniture_props.py`.

## 2026-12-25: The Shipyard's flight deck, a second place to land at Psyche

`flight_deck` is the open deck beside High Bay Three, like an aircraft carrier's. It's Psyche Station's landing pad.
- Dock at Psyche and leave your ship: the list has the township first, then the flight deck. `ALSO_LANDS_AT` in
  `navigation.py` lists the extra places. Your ship is wherever you stepped out last.
- On pad B1, E takes you back to your ship or on to the plaza.
- The small airlock at the foot of High Bay Three's big door leads out to it. So a building can be inside another
  building now (`buildings.py`), and "step_in" says where you stand when you go in. The big door itself doesn't open yet.
- High Bay Three: four machines moved out from in front of the airlock, and the keel sits one row higher, because the
  way from the lift was only one tile wide.
- New people: the Deck Chief and the Launch Signaller, with one placeholder line each.
- Tests: `tests/test_flight_deck.py`.

## 2026-12-25: Real objects in the Wardenhouse, the Core Museum and Ceres Port

The rooms, doors and people are where they were. What used to be picture letters on the floor (guard posts, cells,
stores, monitors, glass cases, old robots, the memorial) are props now, in each map's `_props.json`.
- They block your way, the same in this game and in VR. In the Wardenhouse and Ceres Port the tables and chairs do too.
- Ceres Port has a navy shuttle, cargo, market stalls, lockers, and its worker robots, which are props too (no R on the map).
- The Wardenhouse's long desk stood across the control room's door, so it's two desks with the door between them.
- Tests: `tests/test_maps.py` checks that everything can be reached by a route two tiles wide.

## 2026-12-25: The Rusty Rocket, dressed up

The room is furnished with props now (`assets/maps/rusty_rocket_props.json`): booths, the bar and its back shelves, a round
stage, lamps, and things left from its days as a ship. Four cabins are Ruby's rooms to let. Lark and Zach share the last one. Simple things, like beds, are the same furniture you can have at home.
The rooms, doors and people are where they were.
- The bar is solid. E talks to whoever is behind a counter from the tile in front of it (`talk_across_counter`), as T already did.
- Tests: `tests/test_maps.py` checks the Rocket's routes too, and `tests/test_rocket_staff.py` talks across the bar.

## 2026-12-25: Ruby's staff at the Rusty Rocket

Seven people work the Rocket now, each with a hello, an everyday line and one thing to ask about.
- Companions: Dot (small), Velvet (medium) and Duchess (large), all robots. Marisol and Theo are guests. Humans take gifts.
- The Bouncer stands inside the airlock. The books say he shows off his guns, so his forearms are guns.
  He's the map's 5, where the R was. The others stand by x and y in `npcs.json`, like the band.
- Mop, the janitor robot, is in the hall outside the guest rooms.
- Everybody new is there by choice; only Lark has a debt. Names, looks and words are placeholders (Lore okayed the words).
- "size" on Dot and Duchess is for VR. This game ignores it, and their pictures are drawn at their real size.
  VR uses `rocket_dot_vr.png` and `rocket_duchess_vr.png` instead, and scales them.
- Zach the barback stands behind the bar, on the map's 3. He's gone once you have a home, which is when Ruby says he missed
  his shift, and back when `found_zack` happens (nothing sets that yet). "away" in `npcs.json` does this for anybody.
- Company for the night: ask Dot, Velvet or Duchess, and if she says yes, Ruby's room includes her (50 credits more) and the
  night has its own pages. One of the three has a night off each day, in turn, and says no. `company.py` has the rules and
  `assets/dialogues/company.json` the words. Without company, or at Jess's, a room is as before.
- It's spelled "Zach" wherever players see it. Ids like `find_zack` keep the old spelling, because saves use them.
- Tests: `tests/test_rocket_staff.py`.

## 2026-12-25: The Shipyard's new plaza, and High Bay Three

The Shipyard Station is now two levels, laid out from Books 1 and 2. The refinery, reactor, flight deck and headgear
levels come later.
- `shipyard_station` is the plaza, 64 x 44: Fountain Square, the cafe and shops, the Plaza Hotel and its ballroom, the
  Vega offices, housing on 3rd Street. The E at the bottom still goes to the township and your ship.
- `high_bay` is High Bay Three, with the half-built patrol yacht. The big door on the right doesn't open yet.
- The brass lift joins them. It's a building (`buildings.py`) inside the plaza, and works in every chapter. New optional
  settings in `locations.json`: "always_open", "way_in", "way_out" and "step_out".
- On these two maps the furniture blocks your way too (`SOLID_HERE` in `map_system.py`).
- The Mars bank is still the plaza's charger, under the south arches. High Bay's charger only charges.
- People, in `npcs.json`, one placeholder line each (Lore okayed them): Asul (3) and a Navy Acceptance Officer (5) on the
  plaza; Chief Engineer Rodrigues (1), Jack (2) and Priya (3) in High Bay. The books don't describe them, so their looks
  are guesses. Asul, Vega Industries' operations manager. Look: immaculate cream suit, dark chignon; see the art notes. The plaza's 1, 2 and 4 are empty.
- Pictures: `tools/make_plaza.py` and `tools/make_high_bay.py`.
- Tests: `tests/test_shipyard.py`.

## 2026-12-24: Lark sings at the Rusty Rocket

The game's first music. Lark stands on the Rocket's stage and sings, louder as you walk up. Talk to Lark (E) and the
singing stops while the band plays on. Ruby has a line about Lark. All the words, sung and spoken, are placeholders.
- `music.py`: who is singing, and the volume. With no sound device or no file, the game carries on silently.
- To give anybody a song: "song" and "song_while_talking" in `npcs.json`, files in `assets/sounds` (mono Ogg Vorbis, and
  both the same length). A `<id>_singing.png` sheet is used while they sing.
- The band is three old robots Ruby bought over the years: Keys (piano), Haul (bass) and Steady (drums). They're in
  `npcs.json` with "plays_along", and stand by x and y, so the stage's floor has no holes. Their instruments are props,
  in `rusty_rocket_props.json`. They're simple robots, not perpetuals and not #27's kind.
- `game.music.now` says what's playing, for VR, which plays the file itself.
- The crunchy voice is on purpose (the author): it's how New_Droid hears Lark, through its aural processor, and it fits the
  unreliable narrator theme. Don't smooth it out.
- Tests: `tests/test_music.py`.

## 2026-12-24: Chargers are kiosks

Public chargers stand up now, instead of lying on the floor. You walk up to one and press E from the tile beside it.
- Maps still use `Z`. `props.py` stands `assets/art/props/charging_kiosk.png` on each one and makes that tile solid, in
  every place, so no props file lists it.
- Prices, the prompt and paying the Mars bank are unchanged (`awakening.py`, `factions.py`).
- The charging dock at home is furniture, and is unchanged. `tiles/charger.png` stays because VR uses it.
- Tests: `tests/test_kiosks.py`.

## 2026-12-24: The old crash site is a mining area

Once the ship flies, the township's way out also offers the **Old Crash Site**: the same ground as chapter one, without
the ship. It has more ore veins (iron, copper, titanium), a public charger, and scraps of hull around the scar she left.
- `assets/maps/old_crash_site.csv` and `old_crash_site_props.json`: a new place. Chapter one's `crash_site` is unchanged.
- Rule for this map, for VR: everything solid is a `W`. A `W` on its own has a picture on it (hull scrap, floodlight, stake).
- `get_available_destinations` offers `crash_site` before the repair, and `old_crash_site` after it.
- Digging, resting veins and charging are the same code as chapter one (`awakening.py`).
- Tests: `tests/test_old_crash_site.py`.

## 2026-12-21: The Sun

- sun.py: the Sun is drawn in space at the middle of the system map (navigation.SUN times SPACE_SCALE, (6000, 6000)), which never moves while the planets go round it. It's art/space/sun.png stretched to 500 across, with a soft added glow. It isn't a place: you can't dock there. The system map already drew it.
- Heat (assets/data/space_hazards.json, "sun"): radius 250, heat out to 3 times that (750; Mercury goes round at 900). No harm at the edge of the heat, rising to 25 hull a second at the surface; touching it is 200 a second. The shield takes it first. In the heat the battery drains twice as fast, charger or not. The screen tints warmer the closer you are, and "HULL HEATING" flashes (placeholder).
- Hull gone in the heat: the same tug and bill as being shot down, with its own words ("burned").
- Asteroids that drift into the Sun burn up, so none is ever drawn inside it. Faction ships steer round the heat, with 150 to spare (Sun.avoid).
- tests/test_sun.py.

## 2026-12-21: Faction ships you can fight

- The ships in space are faction NPCs (space_npcs.py). Every number is in assets/data/space_factions.json: points, attitudes, each kind of ship, the fleet and its paths, fights, colours and the placeholder words. (This replaces TRAFFIC in space_travel.py.)
- Fleet: Earth patrol yachts round Earth, Luna and Ceres; a Martian cutter round Mars; a Rodgers freighter (flies for Mars) between Mars and Ceres with two cutters escorting it; Pallas privateers round Pallas and between Pallas and Ceres; three township miners at Psyche (psyche_miner.csv, township style), mining with a beam.
- Shooting ships: your shot stops at the first ship or asteroid. A hit costs 2 points with that ship's faction (at most once a second per faction); shooting one down costs 15. Hitting Earth pleases Pallas by 1 (5 for shooting one down); shooting down a privateer pleases Earth by 5. Nothing else in a fight earns points. "Earth -2" floats up where it happened.
- Attitudes: -10 points or more, neutral: they ignore you unless shot, then fire back (with friends within 700) until you're 900 away. Below -10, wary: they shadow you and hail you. -25 or less, hostile: they attack on sight. Labels over ships are in faction colours, red when they're after you.
- Miners never fight. Shot, they run and call for help; Mars cutters within 2500 answer.
- Miners mine real asteroids: each looks within 600 of its work area at Psyche for one no other miner has, flies beside it, keeps up with its drift, beams it and wears it down 8 health a second until it's gone (AsteroidField.mine: no ore is left floating for you). With none about, it waits at its work area. (Before, they only hovered at fixed spots and drew a beam at any rock within 300, which did nothing.)
- Pallas privateers mine too (a miners' union): between fights they mine asteroids within 500 of themselves and 700 of their route, beaming from the nose, at 6 health a second. An enemy within sensor range (an Earth yacht, a freighter, or you if Pallas is hostile) and they drop the rock to fight. Fight first, then mine, then patrol. Nobody, township or Pallas, ever takes a rock somebody else has claimed.
- Cutters escorting the freighter go after whoever shoots it, you or Pallas. Privateers fight Earth yachts and raid freighters; they usually break off at half hull, but about one fight in seven goes on until a ship is down. Ships mend on their paths, and come back home 120 seconds after being shot down.
- Your shield, then your hull, take their shots. With no hull left, the same tug as running out of power tows you (same bill, the Mars bank pays what you can't), and patches the hull. Words: "shot_down" in space_factions.json.
- Ship states aren't saved; points are.
- tests/test_faction_ships.py.

## 2026-12-21: Space overhaul: ships from tiles, planets, traffic

- Ships are still the author's letter grids in assets/ships/<ship>.csv. A "# Style: earth" line picks whose pictures they use (player if none).
- ship_art.py builds a ship from assets/art/ships/<style>/ (hull.png picked by neighbours, up 1 right 2 down 4 left 8; C P G O X part pictures on top; T S W picked the same way), as tools/make_ships.py describes. It's pixel for pixel what the art tool makes.
- Depth: shade_ship() lights the hull as if rounded, sun up and to the left (needs numpy; without it ships are flat). thickness() adds a darker side after turning, so the sun stays put. Every ship is built once and turned 72 ways (5 degrees each); nothing is turned while flying. All 5 ships take under a second, once.
- A missing picture means the old plain-colour ship.
- The spacewalk view uses the same picture.
- Places in space use assets/art/space/<place>.png, or the old circle. The far sky is backdrops/space.png.
- New ships: earth_patrol_yacht, mars_cutter, pallas_privateer, rodgers_freighter. TRAFFIC in space_travel.py lists who flies where (circling Earth, Luna, Ceres, Mars twice, Pallas; a freighter between Mars and Ceres). Just to look at: no fighting, no bumping.
- Firing no longer freezes the game for a moment: the shot is drawn with everything else for SHOT_SECONDS.
- The red dot in the middle of your ship is gone.
- tests/test_ships.py.

## 2026-12-21: Leaving a port by ship

- The travel menu (E at an exit) only takes you around the world you're on: Psyche's township and shipyard, Ceres Port and the Rusty Rocket, the Wardenhouse and the Core Museum. Anywhere else is by ship.
- Your ship is offered only where it's docked. Its world is worked out by `body_of()` in the main game, from navigation's PART_OF.
- The fallback that always offered Psyche's township, the one that let you walk from Luna to Psyche, now only works on Psyche.
- tests/test_luna.py: test_only_by_ship.

## 2026-12-21: People at Ceres Port and on Pallas

All placeholder: names from the books, and one line each for the author to rewrite. None of them knows you yet. They're in assets/dialogues/npcs.json, standing on the numbers on each map (the notes at the bottom of each map say who's who).

| Where | Who (map number) |
|---|---|
| Ceres Port | Commander Davis (1), Major Butler (2), Port Administrator (3, extra), Agent Lao (4, in the officers club), Navy Rating (5, extra, by the military doors) |
| Pallas Wardenhouse | Volger (1), Robot Guard (2, extra), Prison Administrator (3, extra) |
| The Core Museum | Museum Curator (1, extra), Museum Visitor (3, extra) |

- Their looks are the neighbours' pictures ("layers"), with their own clothes: Earth navy (Davis, Butler, the rating), Pallas (Volger, the prison administrator) and plain clothes (Lao). The robot guard has its own picture ("picture": "robot_guard"). No neighbour's job gives these clothes.
- tests/test_faction_people.py: you can get to each place, everybody is on their number, you can walk up to them, and talk.

## 2026-12-21: The Mars bank, and quest points

- When a tow costs more than you have, you pay what you can and the Mars bank pays the rest. You owe it that (player.mars_debt, saved with the faction points). Credits never go below zero, and money you earn doesn't pay the bank by itself.
- Mars knows you once you owe it 2500 credits: ten tows in space with no money. Points still count one faction at a time; they don't add up.
- Pay it back at the Shipyard Station charger: P pays 100 credits at a time, never more than you have or owe. There's no shop at the Shipyard, so the charger is the bank's counter for now. The words are placeholders, in assets/data/faction_points.json under "mars_bank".
- The debt shows beside your credits, and on the stats page.
- Older saves with credits below zero: that's owed to the Mars bank now, and credits start at zero.
- Quests: faction points in quests.json (rewards.reputation) now count when a quest is done. Points for people (Stella, Gus, Ruby, CV, Zack) are gone: only Earth, Mars, Pallas and Psyche get points.
- Stella belongs to Psyche now, not Mars.

## 2026-12-21: Luna Spaceport

- Dock at Luna from space and you step out on landing pad seven-delta (the map's @), at assets/maps/luna_spaceport.csv. The art thread drew the map, its props and the sky.
- Walk through the airlock to the suit lockers and the lounge, then customs and the concourse. The back room (P) is locked: nobody can get in.
- The way into Shackleton dome city (E) isn't open yet: it's a wall, and standing at it says "Shackleton dome city isn't open yet." That's "closed_exits" in locations.json (closed_ways.py): take the E out when the city is built.
- Press E on the pad to go back to your ship ("ship_pad" in locations.json).
- Two placeholder people, for the author to name and write: the duty-free clerk (1) and the customs officer (2), in npcs.json. They're drawn from the neighbours' pictures ("layers"), and know only what someone working at Luna would.
- tests/test_luna.py: landing, what you can walk to, the closed way, and back to the ship.

## 2026-12-20: Shopkeepers are neighbours, and work shifts

### Who works where
assets/dialogues/shifts.json says who works each counter, and when (24-hour clock; a new game starts at 08:00):

| Counter | Shifts |
|---|---|
| Township General Store | Lars 08-16, an evening clerk 16-24, closed 00-08 |
| Township Bar and Rooms | Jess 10-18, a night bartender 18-02, closed 02-10 |
| Mining office | Bob 06-14, closed the rest of the day |

The evening clerk and the night bartender get names from the neighbours' list, the same ones for the same save. The author named the others: Lars keeps the store, Jess the bar, and Bob the mining office. Change a name in shifts.json and saves follow.

### How it works
- Workers are neighbours: they have a name, a nature, a favourite gift, greetings that warm up, and friendship. They're in the neighbours quest step too.
- Off shift they're at the park or at home. About two and a half hours before a shift they walk to the building's door, and go in.
- Behind the counter, whoever is on shift sells what npcs.json says that counter sells, and the coordinator hands out jobs. Gifts given at the counter or in the street count for the same person.
- If nobody is on shift, the counter is empty and the hint says "Closed. Back at 10:00. It's 03:00 now."
- Ruby and the Rusty Rocket are unchanged.

### Saves
- Saves keep who works where ("worker" on each person). Older saves gain the workers the first time you're in town or in a shop; their neighbours stay the same.
- Gifts already given to the storekeeper, bartender or coordinator now count for that person (the bartender's go to Jess).

### Also
- Each place in residents.json now has 10 spots, one for everybody, so nobody shares a tile.
- In tests, at_hour(12) winds the clock to noon, when every counter is open.

## 2026-12-20: The tall Crevice

The township map is now 36 wide and 82 tall: the upper Crevice climbs in terraces and bridges to the lift at the top.

### Maps can change without code changes
- People stand on their number on the map (npcs.json "map_number"). Their x and y are only used if the number is missing.
- Your home's entrance is "L" in locations.json: wherever the L tiles are. Any building's entrance can be a letter.
- The home plot is saved counted from its own top-left corner. Older saves (counted from the map's corner) are converted when they load.
- The plot can be any shape, with its door on any side (v4 puts it in the west wall of the fourth terrace). Saves remember its shape: if the map's plot has another shape, the number of pieces you carved is carved again from the door inwards, and a finished home stays finished.
- Tests find places from the map's letters too (driver.py: marker, main_street, door_step).
- Every map keeps where each letter was, in current_level["markers"].

### When rows are added at the top of the township
Run `python tools/shift_township.py N` to see what would move, then add `--write`. It moves the shop, bar and mining office entrances, the township's points of interest and the neighbours' spots down N rows. It never touches the map or its props.

### Exits
Every E opens the same travel menu, so the township has three: the lift at the top, the lift's lower stop, and the old way out. Arriving always puts you at @.

### Speed
Only the rows of tiles on screen are drawn. That halves the time to draw a big map. A place with anything that isn't a plain grid tile (the ship's outside, repair points) still checks every sprite.

## 2026-12-20: A home you can furnish, and people you can tell apart

### Home
- When your home gets power, the plot becomes a green door in the street. Inside is a map of its own, `home.csv`.
  Saves with a finished home get the door when they load.
- It starts with a storage locker and a charging dock. The store sells more furniture, on its second page (Tab).
- B at home: move the furniture. Arrows or WASD move the ghost, E puts it down, X picks up, R turns, F flips, Tab changes piece.
- You can't block the door, wall yourself in, or cut off the locker or the dock.
- The locker holds 1,000 ore and any number of items. All lockers share what's inside.
- The bare patch of wall by the door is kept free. Nothing can hang there yet.
- Pieces and prices: `assets/data/furniture.json`. The rest: `home.py`.

### People
- Everybody has their own colour and something on their head, set by "color" and "marker" in `npcs.json`.
- Names show when you're close. Neighbours are "Neighbour" until they've told you their name.
- You see who you're talking to above the conversation.

### Pictures
- `art.py` looks for a picture in `assets/art` for every tile, piece of furniture and person, and draws a coloured shape
  if there isn't one. `ART_GUIDE.md` lists every name and size.
- The pictures are drawn by `tools/make_art.py`. Any of them can be replaced by hand.

### Not done
- Making the home bigger. The plan: carve more rock from the inside.
- You can walk over tables and shelves outside your home, as before.

## 2026-12-20: Chapter four, settling in

All the words and names are placeholders for the author to rewrite. Names in [square brackets] need a real one.

### What you do
- It starts when your home gets power. Saves with a finished home start it when they load.
- No goal and no banner. The quest log has six things to do in any order, and "Find Zack" once Ruby mentions him.
- The insurance man isn't here yet. He comes when you're known (chapter five).

### Buildings
You walk into these from the street with E. (Open from the start since 2026-12-30.)
- Township General Store and Township Bar and Rooms: east side of the big hall with Gus.
- Mining Office: west wall of the room above your home.
- To add one: draw its map, add it to `locations.json` with "inside" and "entrance", mark the entrance A on the
  town's map, at least two tiles wide. `buildings.py` does the rest. Your ship stays where it's docked.

### People and shops
- Lars: ration packs, the Basic Mining Tool (1 more ore each time you dig on foot), repair kits
  (nothing to use them on yet).
- Jess: ale, whiskey, and a room for 75. Ruby sells the same, on a new first page of her shop.
- A room fills the battery, passes a third of a day, and saves as "inn", so your F5 quicksave is left alone.
- Bob: one job a day. Bring ore, get 1.5 times Leo's price.
- Who sells what is in `npcs.json`. Prices are at the top of `shops.py`, jobs at the top of `jobs.py`.

### Gifts
- You can't eat or drink. Humans can: "I brought you something", when you talk to them. One gift a day each.
- 1 friendship, or 3 if it's what they like. Who likes what: "likes" in `npcs.json`, and the neighbours' lists.
- Ruby, CV and #27 aren't human, so they take no gifts.

### Neighbours
- Five of them, made up once from the lists in `assets/dialogues/residents.json`, then saved.
- They spend a third of the day at work, a third in the hall and a third at home. A day is 6 minutes.
- Nobody is solid, and nobody stands in a doorway. Talking and gifts both make their greeting warmer.

### Faction points
- `assets/data/faction_points.json` says what earns them. Only Psyche gives any so far.
- Buying, and selling to Leo, count once a day, or selling ore one piece at a time would make you known in minutes.

### Not done
- Find Zack is only an entry in the log. There is nothing to find yet.
- Nothing reacts to being known. For the neighbours, friendship only changes the greeting. For the others, nothing yet.
- Repair kits do nothing.

## 2026-12-20: Groundwork

### Ship upgrades
- Cargo Holds now raises the ship's real limit: 100 to start, then 200, 300, 400. There is one pile of ore,
  so digging and carving on foot use the same limit.
- Level 1 is now always better than the ship you start with. Weapons: 30 damage, then 45, 60, 75.
  Engines: +50%, +100%, +150% thrust and top speed. (Level 1 engines used to make the thrust weaker.)
- The amounts are at the top of `merchant_system.py`. Starting weapon damage is at the top of `space_travel.py`.
- Loading a save works out weapons, engines and cargo from the levels bought, so upgrades bought before this
  are put right too.

### Faction points and debt
- Faction points (Earth, Mars, Pallas, Psyche Township) are saved. Older saves start from zero.
- Credits below zero save and load as they are.
- `factions.py`: `known_by(player)` lists who knows you. `KNOWN_POINTS` is 50 points with any of them.
  Mars also knows you at `MARS_DEBT_KNOWN`, 2,500 credits of debt. That's 10 tows: it's a trap.
  Both numbers are to be adjusted after playing.
- Nothing reacts to being known yet, and nothing in the game gives points yet.

### The author's design, for when being known matters
- Earth: being known there exposes you to the insurance man. He is an Earth agent, sent from Luna.
- Pallas: they won't tell an insurance man anything. Being known there hides you.
- Mars: more interested in your credit. They care about debt.

### Found on the way
- Shields are sold, but nothing in the game damages the ship yet, so they have nothing to stop.

## 2026-12-19: Chapter three, a home of your own

### What you do
1. After Ruby's question, ask Mayor Gus for a plot. He treats you the same as everybody.
2. Earn 300 credits: shoot asteroids, sell the ore to Leo. Stake the claim at the south end of the township.
3. Carve it out (26 pieces), make a door from the iron, and pay 150 credits to join the power.
4. The lights come on, and what you told Ruby comes back to you. Charging at home is nearly free.

### Where things are
- `homestead.py`: claiming, carving, the door and the power. Prices are at the top.
- `assets/dialogues/chapter_three.json`: every word. **Placeholders, for the author to rewrite.**
- `assets/maps/psyche_township.csv`: the plot is `K` (rock), `L` (doorway) and `O` (meter). Draw it bigger and it still works.
- `chapter_two.py` is now `story_scenes.py`, and runs the conversations for every chapter. Add new chapter files to `CHAPTERS` at the top.
- New facts remembered: `gus_offered_claim`, `signed_new_droid` or `signed_blank`, and `has_home`.

### Also changed
- The ship's laser hits the first asteroid it touches. Before, it only hit at its far end.

### Quest log (after the author's review)
- One list: each chapter is a quest, with its steps ticked off underneath. Finished quests stay, ticked. Up / Down chooses one, and the pane on the right explains it.
- `quest_log.py` works out every tick from the game itself. Nothing new is saved, so older saves work.
- `assets/quests/story_quests.json`: titles, explanations and step names. **Placeholders, for the author to rewrite.** A new step needs a story fact as its `id`, or a line in `step_done`.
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
- `assets/dialogues/chapter_two.json`: every word, and the order of the scenes. **Placeholders, for the author to rewrite.**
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
- `assets/dialogues/awakening.json`: every word of the story. **Placeholders, for the author to rewrite.**
- `assets/maps/crash_site.csv`: the opening map. Edit it like the others.
- New map letters: `Z` charger (a kiosk), `I` iron, `U` copper, `N` titanium, `J` hull breach, `Q` power coupling.
- `props.py`: big pictures on a map, from `assets/maps/<place>_props.json`. Only their footprint changes where you walk. Also the ceiling's edge drawn over you, and a backdrop behind void tiles (`~`). ART_GUIDE.md has the rules.
- In space, the sky is a far picture and two layers of stars, each moving at its own speed (`space_travel.py`, top).
- `SOLID_HERE` in `map_system.py` says which picture letters block your way on which map. In the township: `P` front door, `V` window, `G` plant bed, `X` lamp post.

### Also changed
- Docking at Psyche, Ceres or Pallas now lands on its real map, not a blank room.
- Ore can be sold, and upgrades work, before your first flight. There is one pile of ore, not two.
- "Press E" hints show when you get close, not after you press E.
- Pallas Wardenhouse: added a door and widened the exit, which couldn't be reached on foot.
- Saves keep the battery and repairs. Older saves load with a working ship and a full battery.

### Not done
- Mars, Luna, Vesta and the other planets still land in a blank room with no charger.
- Nothing uses the witness yet.
- Undecided: how Dex's case ended, and where Zack is now.
