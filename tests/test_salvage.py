"""Salvage: the junkyard on Luna, its heaps, and the furniture nobody sells."""
from driver import *
import salvage
import test_chapter_four as chapter_four
from test_maps import beside, reachable, tiles

YARD = "luna_junkyard"


def heaps():
    return [tile for tile in g.current_level["objects"] if tile.tile_type == salvage.HEAP]


def go_there():
    chapter_four.settled()
    quiet(g.load_location, YARD)
    top_up()
    g.docked_location = "luna_spaceport"
    g.collected_resources.clear()


def junk():
    return {name for name, piece in g.home.pieces.items() if piece.get("salvage")}


def test_the_way_there():
    chapter_four.settled()
    quiet(g.load_location, "luna_spaceport")
    top_up()
    door = g.buildings.entrance(YARD)
    check("the gate is marked on the map", {tuple(spot) for spot in door} == set(tiles("a")), door)
    x, y = next(iter(beside(tuple(door[0])) & reachable()))
    g.player.rect.topleft = (x * TILE, y * TILE)
    quiet(frames, 1)
    check("the hint", g.buildings.prompt() == "Press E to go into the junkyard", g.buildings.prompt())
    key(pygame.K_e)
    check("inside", g.current_level["name"] == YARD)
    open_tiles = reachable()
    check("a way out and a charger", set(tiles("exit")) <= open_tiles and all(beside(spot) & open_tiles for spot in tiles("z")) and tiles("z"))
    check("the keeper is there", [npc.id for npc in g.npcs] == ["luna_junkkeeper"])
    for heap in heaps():
        spot = (heap.rect.x // TILE, heap.rect.y // TILE)
        check(f"you can get to the heap at {spot}", beside(spot) & open_tiles)
    g.player.rect.topleft = (tiles("exit")[0][0] * TILE, tiles("exit")[0][1] * TILE)
    quiet(frames, 1)
    key(pygame.K_e)
    check("and back on the apron", g.current_level["name"] == "luna_spaceport")


def test_digging():
    go_there()
    heap = heaps()[0]
    g.player.rect.topleft = heap.rect.move(-TILE, 0).topleft
    quiet(frames, 1)
    check("the hint", g.awakening.prompt() == "Press E to dig through the heap", g.awakening.prompt())
    battery = g.awakening.battery
    key(pygame.K_e)
    check("it takes some battery", battery - 4 < g.awakening.battery <= battery - salvage.DIG_BATTERY, g.awakening.battery)
    check("you got something", g.collected_resources or set(g.home.aboard) & junk(), g.awakening.notice)
    check("it looks gone through", heap.look == "scrap_heap_picked" and "nothing new" in g.awakening.prompt())
    had = (dict(g.collected_resources), dict(g.home.aboard), g.salvage.digs)
    key(pygame.K_e)
    check("and there's no more today", had == (dict(g.collected_resources), dict(g.home.aboard), g.salvage.digs))
    g.nav.clock += salvage.REST + 1
    quiet(g.load_location, YARD)
    check("tomorrow there is", not g.salvage.picked(heaps()[0]) and heaps()[0].look == "scrap_heap")


def test_everything_turns_up():
    go_there()
    found, digs = [], 0
    while len(set(found)) < len(junk()) and digs < 200:
        for heap in heaps():
            quiet(g.salvage.dig, heap)
            digs += 1
            g.collected_resources.clear()
            found += list(g.home.aboard)
            for name in g.home.aboard:           # Home it goes, and there's room for more
                g.home.owned[name] = g.home.owned.get(name, 0) + 1
            g.home.aboard.clear()
        g.nav.clock += salvage.REST + 1
        top_up()
    check("every odd piece turns up", set(found) == junk(), junk() - set(found))
    check("each of them before any comes twice", len(set(found[:len(junk())])) == len(junk()), found)
    check("not too fast, and not too slow", 40 <= digs <= 140, digs)


def test_a_full_hold():
    go_there()
    g.salvage.dry = 0
    g.collected_resources["iron"] = g.cargo_limit
    for heap in heaps():
        digs = g.salvage.digs
        quiet(g.salvage.dig, heap)
        if g.salvage.digs == digs:
            check("a heap you had no room for can wait", not g.salvage.picked(heap) and "carry" in g.awakening.notice)
            return
    check("some heap had scrap in it", False)


def test_no_room_for_a_find():
    go_there()
    g.salvage.dry = salvage.DRY_SPELL            # So the next heap has a piece for certain
    g.collected_resources["iron"] = g.cargo_limit - 4
    heap = heaps()[0]
    quiet(g.salvage.dig, heap)
    check("it goes back on the heap", "No room aboard" in g.awakening.notice and not g.home.aboard and not g.salvage.picked(heap), g.awakening.notice)
    there = g.awakening.notice.split(".")[0]
    g.collected_resources["iron"] -= 1
    quiet(g.salvage.dig, heap)
    check("and it's still there when you have room", g.awakening.notice.startswith(there) and sum(g.home.aboard.values()) == 1, g.awakening.notice)
    check("which fills the hold", g.cargo_used == g.cargo_limit)


def test_before_you_have_a_home():
    working_ship()
    quiet(g.load_location, YARD)
    top_up()
    g.collected_resources.clear()
    for heap in heaps()[:15]:
        quiet(g.salvage.dig, heap)
        g.collected_resources.clear()
    check("only scrap, with nowhere to send anything", not (set(g.home.owned) | set(g.home.aboard)) & junk() and g.salvage.digs == 15)


def test_saving():
    go_there()
    quiet(g.salvage.dig, heaps()[0])
    kept = g.salvage.save()
    quiet(g.save_system.save_game, "salvage")
    quiet(g.salvage.dig, heaps()[1])
    quiet(g.save_system.load_game, "salvage.json")
    check("the heaps are saved", g.salvage.save() == kept, g.salvage.save())
    quiet(g.save_system.load_game, "finished_chapter_three.json")
    check("an older save has been through none", g.salvage.save() == {"dug": {}, "digs": 0, "dry": 0})
