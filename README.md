Let me explain what is built so far:

## Game Structure

The code is organized into several interconnected systems:

1. **Main Game Module**: Integrates all the systems and handles the game loop
2. **Character System**: Manages player and NPC characters, their stats, and inventories
3. **Map System**: Handles level layouts and navigation
4. **Dialogue and Quest System**: Manages conversations and mission tracking
5. **Item and Inventory System**: Tracks items, equipment, and currency
6. **Space Travel System**: Facilitates travel between different locations

## Key Features Implemented

- **Character Progression System**: Characters have stats, skills, and can level up
- **Robust Dialogue System**: NPCs can have branching conversations with the player
- **Quest Management**: Complete with objectives, rewards, and reputation impacts
- **Inventory Management**: Item categorization, usage, and stacking
- **Space Travel System**: Travel between locations with random encounters
- **Solar System Map**: Visual representation of the Asteroid Frontier universe

## Game World

The game includes locations from your Asteroid Frontier universe:
- **Psyche Township**: Main hub with characters like Stella, Gus, and #27
- **The Rusty Rocket**: Bar on Ceres with Ruby and CV
- **Other Locations**: Pallas, Vesta, Luna, and Mars

## How to Run the Game

From the repository root, install Pygame and start the game:

```sh
python -m pip install pygame
python AsteroidFroniter_MainGame.py
```

The game creates its `assets` subdirectories and `saves/` directory when it starts. Use Python 3.

Run the playthrough tests with:

```sh
python tests/run_all.py
```

Run one test file with `python tests/run_all.py test_upgrades.py`.

## Pygame and VR

The Pygame application in `AsteroidFroniter_MainGame.py` remains the runnable RPG. The VR/browser side is a
separate client: this repository supplies game state and JSON-ready adapters for it, but it does not currently contain
the VR client implementation.

The main integration points are:

- `surface.Surface.tell()` / `hear()` for rover and surface state
- `gun_range.GunRange` for gun ownership, range data, scores and events
- `space_view_state()` for ships, rocks, ore, shots and nearby objects in space
- `game.music.now` for the active song, beat and playback position

VR-focused code must preserve Pygame behavior and keep shared state separate from rendering. The playthrough tests use
the Pygame dummy display and deliberately check that VR state reads do not change the simulation.

## Next Steps for Development

The main development priorities implied by the current codebase are:

1. **Document the VR protocol**: define the transport and lifecycle around the existing JSON state and event
   adapters, since those adapters are currently explained mainly in code comments and tests.
2. **Test VR and Pygame together**: keep each Pygame playthrough test paired with a VR-state invariant so rendering
   changes cannot alter shared game behavior.
3. **Keep shared systems deterministic**: preserve stable object IDs, fixed state reads and validated `hear()` events
   as the VR client grows.

Note:
requires Pygame