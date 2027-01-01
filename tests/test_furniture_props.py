"""A map's props list can stand home furniture as fixed props: {"furniture": "chair", "x": 5, "y": 3}."""
import json
import os
import shutil
import tempfile

import pygame

from driver import *
import art
import props

TOWN = "psyche_township"
ROW = 52                 # Open floor along the township's top street


def test_furniture_as_props():
    real_maps = props.MAPS
    folder = tempfile.mkdtemp(prefix="asteroid_frontier_furniture_")
    try:
        entries = [{"furniture": "chair", "x": 20, "y": ROW},
                   {"furniture": "table", "x": 22, "y": ROW, "flip": True},
                   {"furniture": "bed", "x": 25, "y": ROW},
                   {"furniture": "rug", "x": 27, "y": ROW},
                   {"furniture": "shelf", "x": 33, "y": ROW, "facing": 90},
                   {"furniture": "no_such_thing", "x": 30, "y": ROW},
                   {"id": "headgear", "x": 31, "y": ROW + 3}]          # An ordinary prop still works beside them
        props.MAPS = folder
        with open(os.path.join(folder, TOWN + "_props.json"), "w", encoding="utf-8") as file:
            json.dump({"props": entries}, file)
        working_ship()
        go_to(TOWN)
        placed = {prop["id"]: (prop, image) for prop, line, place, image, _ in g.props.placed}
        check("each is a prop called furniture:<name>",
              {"furniture:chair", "furniture:table", "furniture:bed", "furniture:rug", "headgear"} <= set(placed),
              sorted(placed))
        check("an unknown name is left out, without a crash", not any("no_such_thing" in name for name in placed))

        tiles = lambda name: sorted(xy for xy, letter in g.props.tiles(placed[name][0]))
        check("a chair stands on its one tile", tiles("furniture:chair") == [(20, ROW)])
        check("a table on two", tiles("furniture:table") == [(22, ROW), (23, ROW)])
        check("a bed on two, going up from its bottom row", tiles("furniture:bed") == [(25, ROW - 1), (25, ROW)])

        check("a shelf turned stands on two the other way", tiles("furniture:shelf") == [(33, ROW - 1), (33, ROW)])

        solid = {(wall.rect.x // TILE, wall.rect.y // TILE) for wall in g.current_level["walls"]}
        check("solid furniture blocks", {(22, ROW), (23, ROW), (25, ROW - 1), (25, ROW)} <= solid)
        check("a chair and a rug don't", not {(20, ROW), (27, ROW), (28, ROW), (29, ROW)} & solid)

        table, image = placed["furniture:table"]
        piece = g.home.pieces["table"]
        check("it looks as it does at home, flipped",
              pygame.image.tostring(image, "RGBA") == pygame.image.tostring(art.furniture(piece, True), "RGBA"))
        chair, image = placed["furniture:chair"]
        check("and unflipped when it says nothing",
              pygame.image.tostring(image, "RGBA") == pygame.image.tostring(art.furniture(g.home.pieces["chair"]), "RGBA"))
        check("a rug is flat, under everybody", placed["furniture:rug"][0].get("flat")
              and all(line == 0 for prop, line, *_ in g.props.placed if prop["id"] == "furniture:rug"))
        check("home still knows nothing of it", all(spot["id"] != "furniture:chair" for spot in g.home.placed))
    finally:
        props.MAPS = real_maps
        shutil.rmtree(folder, ignore_errors=True)
