# Art guide

Put PNG files in `assets/art/`. The game finds them by name. Anything missing is drawn as a coloured shape,
so pictures can be added one at a time. Restart the game to see new ones. The code is in `art.py`.

- One tile is **32 x 32 pixels**, drawn at its real size. Everything is seen from above, a little from the front.
- Transparent PNGs. File names are lower case, exactly as below.

    assets/art/
        tiles/          floors, walls, and things that are part of a map
        tiles/<place>/  the same names, but only for one place, such as tiles/rusty_rocket/wall.png
        furniture/      things you put in your home
        characters/     people with a name
        residents/      layers that make up the neighbours

## Tiles: assets/art/tiles/<name>.png

A tile's picture can be one of three sizes:
- **32 x 32**: one picture, used everywhere.
- **Any other multiple of 32**, such as 128 x 32: several versions, mixed over the map. Good for floors.
- **128 x 128**: 16 pictures, 4 across and 4 down, that join up with their neighbours. Good for walls and tables.
  Add up the sides where the neighbour is the same kind of tile: up 1, right 2, down 4, left 8.
  That's the picture's number, counting from 0, left to right and then down. A wall with floor below it has no 4
  in its number, so that's where its front shows.

These fill the whole tile: `floor`, `floor_plate`, `floor_carved`, `wall`, `wall_bare_patch`, `claim_rock`.
All the others are drawn on top of `floor` (or `floor_plate`, in a metal part of a room), so leave their background transparent.

| Name | What it is |
|---|---|
| floor | Plain floor, carved rock |
| floor_plate | Metal floor |
| floor_carved | Where you've carved your home, before it's finished |
| wall | Rock or wall |
| wall_bare_patch | The bare patch of wall in your home, the size of a picture frame |
| claim_rock | Raw metal you can carve |
| door | Door, always two or more side by side |
| entrance | Green door into a building, two side by side |
| exit | Way out, two side by side |
| table, chair, counter, bed, storage, machinery | Fittings |
| glass, cell, window, exhibit, worker_robot, hangar | Fittings in other places |
| charger | The old flat charging station. The game now draws `props/charging_kiosk` instead, but VR still uses this one |
| power_meter | The meter on your plot |
| vein_iron, vein_copper, vein_titanium, vein_empty | Ore, and ore you just dug |
| helm, helm_fixed | The ship's helm |
| hull_breach, hull_fixed | Damage on the wreck, and the same spot repaired |
| power_coupling, power_fixed | The same, for the power |

Places, for `tiles/<place>/`: crash_site, psyche_township, home, township_store, township_bar, mining_office,
shipyard_station, high_bay, ship_cabin, ceres_port, rusty_rocket, pallas_wardenhouse, the_core_museum.

The Shipyard's pictures have their own tools: `python tools/make_plaza.py assets/art` and
`python tools/make_high_bay.py assets/art`.

## Furniture: assets/art/furniture/<name>.png

As wide as the floor it covers. It can be taller than the floor it covers: it stands on the bottom edge, and you can
walk behind the rest. Leave the background transparent. The player can flip it left to right, and turn it.

Its other sides are `<name>_90.png` (its front faces right), `<name>_180.png` (away from you) and `<name>_270.png` (left).
A piece that covers 2 x 1 covers 1 x 2 from the side, so those pictures are 32 wide. `tools/make_turned.py` draws them from the
3D game's models. Flat pieces, things on a wall and anything `"round"` in `furniture.json` don't need them, and a missing one
uses the front.

A piece that's also a prop out in the world uses the prop's picture, `assets/art/props/<name>.png`, if it has none here.

| Name | Floor it covers | Picture size |
|---|---|---|
| locker | 1 x 1 | 32 x 32, up to about 32 x 56 |
| charging_dock | 1 x 1 | 32 x 32, up to about 32 x 56 |
| table | 2 x 1 | 64 x 32, up to about 64 x 48 |
| chair | 1 x 1 | 32 x 32, up to about 32 x 48 |
| shelf | 2 x 1 | 64 x 32, up to about 64 x 56 |
| lamp | 1 x 1 | 32 x 32, up to about 32 x 56 |
| rug | 3 x 2 | 96 x 64 |
| wall_frame | 1 x 1, on a wall | 32 x 32 |
| plant | 1 x 1 | 32 x 32, up to about 32 x 48 |
| bed | 1 x 2 | 32 x 64 |

New pieces go in `assets/data/furniture.json`.

## Characters: assets/art/characters/<name>.png

4 pictures across and 4 down. Each is 32 wide and 32 to 48 tall, so the whole file is 128 wide and 128 to 192 tall.
Feet touch the bottom edge.

- Down: **row 1** facing down, **row 2** facing left, **row 3** facing right, **row 4** facing up.
- Across: **1** standing, **2** left foot forward, **3** standing, **4** right foot forward.
  Walking plays all four. Standing still swaps between 1 and 3, so make 3 a little different, like a breath.

A 128 x 32 file (one row) is used for every direction. A 32 x 32 file is used for everything.
The first picture is also the face in conversations, at three times the size.

| Name | Who |
|---|---|
| new_droid | You. Until it exists, the game uses `assets/images/Player-idle.png` |
| stella_vega | Stella Vega, governor |
| gus | Mayor Gus, former union leader |
| robot_27 | #27, an old soldier robot |
| leo | Leo, robot mechanic |
| ruby | Ruby, a robot who runs the Rusty Rocket |
| cv | CV, a robot journalist |
| lark | Lark, the singer at the Rusty Rocket |
| band_piano, band_bass, band_drums | Lark's band: Keys, Haul and Steady. Each has a _singing sheet for playing |
| lark_singing | Lark singing. All four pictures play in turn; the first is the same calm pose |
| rocket_bouncer | The Rusty Rocket's bouncer, whose forearms are guns |
| rocket_dot, rocket_velvet, rocket_duchess | Ruby's robot companions: small, medium and large |
| rocket_marisol, rocket_theo | Guests at the Rusty Rocket |
| rocket_zach | Zach, the barback |
| rocket_mop | The Rocket's janitor robot |
| asul | Asul, who runs the Shipyard Station's operations. tools/make_asul.py makes her sheet |
| storekeeper | Lars |
| bartender | Jess |
| coordinator | Bob |

## Neighbours: assets/art/residents/<layer>.png

Same size and layout as characters. Three layers on top of each other: a body, then clothes, then hair.
All the files must be the same size. A neighbour stays a coloured shape until all three of their layers exist.

- Bodies: body_1, body_2, body_3, body_4
- Clothes, one for each job: clothes_driller, clothes_hauler, clothes_pipe_fitter, clothes_ore_sorter, clothes_cook
- Hair: hair_short, hair_long, hair_curly, hair_bun, hair_shaved, hair_braids

More can be added in `assets/dialogues/residents.json`.

## Props: assets/art/props/<id>.png

Big pictures that stand on a map: building fronts, door frames, boulder homes, machines, trees, signs,
bridges. Bigger than one tile, and drawn in with the people, so you walk behind tall ones and in front of low ones.

**The picture**
- Any width that is a multiple of 32. Any height, such as 144 for 4.5 tiles. At least up to 7 x 5 tiles.
- Its bottom-left corner stands on the prop's tile (`x`, `y` below). Everything else reaches up and right from there.
- Draw it at the same scale as the people: a person is 32 wide and 44 tall, and a door is about 32 x 48.
- Leave the background see-through. The game adds a soft shadow under the solid part of its bottom row.
- Optional `<id>_over.png`: a second picture with the same corner, drawn **over** everybody, such as
  a rooftop garden, string lights or an arch you walk under. Leave everything else in it see-through.
- No picture yet: the game shows a box with the prop's name, so it can be placed first and drawn later.
- A prop can have **only** `<id>_over.png`, with no `<id>.png`, such as string lights over a street. Then nothing
  is drawn under the people: no shadow and no box. Give it a footprint of `.` so it blocks nothing.

**Chargers.** `props/charging_kiosk.png` (32 x 60) stands wherever a map has a `Z`, and blocks that tile. No props file
has to list it.

**Where they go: assets/maps/<place>_props.json**, next to the map:

```
{
  "props": [
    {"id": "boulder_home_1", "x": 3, "y": 8, "footprint": ["####", "##.#"]},
    {"id": "chasm_bridge", "x": 20, "y": 12, "footprint": ["_", "_", "_"], "flat": true},
    {"id": "park_tree", "x": 15, "y": 16, "footprint": [".#"], "flip": true},
    {"id": "city_hall_front", "x": 10, "y": 8, "size": [7, 4], "footprint": ["#######"]},
    {"id": "street_lights", "x": 1, "y": 8, "footprint": ["......"]}
  ],
  "backdrop": {"speed": 0.3}
}
```

- `id`: the picture's name. The same picture can be used many times.
- `x`, `y`: the tile the prop's bottom-left corner stands on. Counted across and down from 0, like the map.
- `footprint`: which tiles it takes up, as rows from top to bottom. The last row is on row `y`, and the rows
  start at column `x`. Each letter is one tile:
  - `#` solid: nobody can walk here.
  - `_` walkable: anybody can walk here, even if the map says rock or chasm. Use it for a bridge.
  - `.` nothing: the map decides, as if the prop weren't there. Use it for a doorway, and for the parts that
    only overhang.
  Without a footprint, the prop's whole bottom row is solid. The picture can be bigger than its footprint:
  the part above just overhangs.
- `flat` (optional): it lies on the ground, so everybody is drawn over it. For bridges, rugs and painted lines.
- `flip` (optional): mirror it, so one picture can face either way.
- `shadow` (optional): `false` for no shadow.
- `size` (optional): its size in tiles, across and down, for the box shown until the picture exists.

**Doors in a prop.** The map still decides where you can go in. Put the map's `A` (entrance) or `E` (exit)
where the door is drawn, and give that tile `.` in the footprint. Entrances are at least two tiles wide.

## The ceiling's edge: assets/art/tiles/<place>/overhang.png

Optional, for one place at a time. It hangs down from every wall that has open floor below it, and is drawn
**over** you, like the lip of a cave ceiling. It is 32 wide, or a strip of several 32-wide versions mixed over
the map, and as tall as you like (8 to 24 looks right). Its top lines up with the bottom of the wall.

## Far behind: assets/art/backdrops/<place>.png

Optional, and only shown if that place's props file asks for it with `"backdrop": {"speed": 0.3}`. It is drawn
behind the whole map and moves slower than the map does (0.3 means a third as fast), so it looks far away.
It shows through the map's void tiles, marked `~`. They are solid, and black without a backdrop. Any size,
and it repeats in every direction, so make the edges join up.

## Space: assets/art/backdrops/space.png

Optional. The farthest layer of the sky in space, behind two layers of stars that the game draws, each
moving faster than the one behind. Without it, the game makes a soft nebula. It repeats in every direction,
so make the edges join up. At least 1024 x 1024. Planets and dust clouds belong here.

## Not part of this yet

The ship, asteroids and planets in space, and the menus, are still drawn by their own code.
