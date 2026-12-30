# What moved out of the main file

`AsteroidFroniter_MainGame.py` is being taken apart, one step at a time. Each step only moves code: it does the same as before.
This lists where everything went, for whoever has the old place in mind, such as the 3D game.

Rules that hold until the last step:

- Everything can still be asked of the game itself: `game.draw()` and `game.perform_eva()` work as they did, wherever they live.
- `main.screen`, `main.SCREEN_WIDTH`, `main.SCREEN_HEIGHT`, `main.TILE_SIZE`, `main.FPS`, `main.GameState` and `main.AsteroidFrontier` stay.
- `game.current_level`, `game.player`, `game.npcs`, `game.game_state` and `game.floors` stay.
- Nothing has been renamed so far. New: `game.screen`, the window.

## Cleared out

| Gone | Why |
|---|---|
| `camera.py`, `space-travel-mvp.py`, `main_game.py.old` | Nothing used them. The camera is in `map_system.py` |
| `create_locations`, `load_quests`, `update_merchant_menu`, `game.menu_open` | Nothing used them |
| The end of `end_eva`, after its `return` | It could never run |
| `add_save_system`, `handle_save_load_events` in `save_system.py` | Copies of what the main file does |
| `main.WHITE` and the other colours, `main.random`, `main.factions` | The main file doesn't need them. `WHITE` is in `screens.py` |

## Drawing, now in screens.py

`draw`, `draw_world`, `tile_rows`, `draw_main_menu`, `draw_ui`, `draw_menu_screen`, `draw_items_tab`, `draw_self_tab`, `draw_map_tab`,
`draw_quests_tab`, `draw_travel_menu`. Also the window's size, the tile size and the frame rate, which the main file takes from there.

## Spacewalks, now in spacewalk.py

`perform_eva`, `end_eva`, `check_repair_interaction`, `perform_repair`.

## Places and travel, now in places.py

`load_location`, `load_locations`, `load_npcs`, `load_npcs_from_json`, `is_away`, `furnish`, `create_default_level`, `check_exit_collision`,
`show_travel_options`, `get_available_destinations`, `body_of`, `travel_to_location`, `process_ship_cabin_exit`, `enter_ship_cabin`,
`update_hints`, `check_ship_interactions`, `process_helm_interaction`.

The main file no longer imports `surface` or `gun_range`, so it's `import surface`, not `main.surface`.

## Keys, and what they do, now in controls.py

`handle_events`, `menu_showing`, `open_tab`, `close_menu`, `talk_to_someone`, `talk_across_counter`, `nearest_merchant`, `check_merchant_interaction`,
`enter_merchant_mode`, `initialize_merchant_system`, `handle_merchant_events`, `close_shop`.

`TALK_RANGE` and `COUNTER_RANGE` went along. `main.COUNTER_RANGE` still works.

## Flying, now in flight.py

`create_system_map`, `get_faction_color`, `create_space_travel`, `enter_space`, `check_docking_proximity`, `dock_at_location`, `fire_ship_weapon`.

New: `fly(dt)`. It was the space part of `update`, which calls it now. The rest of `update` stays in the main file.
