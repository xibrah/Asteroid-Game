#!/usr/bin/env python3
"""Asteroid Frontier: pictures of furniture from its sides and its back, made from the 3D game's models.

    python tools/make_turned.py <web folder of the 3D game> assets/art

The front of a piece is its ordinary picture. This draws the other three: assets/art/furniture/<id>_90.png (its front
faces right), _180 (away from you) and _270 (left). A flat piece, like a rug, needs none: art.py turns its picture. Nor
does anything that looks the same all round, which says "round": true. A piece with no picture at all gets its front too.
Run it again after changing a model. It replaces the sides you may have drawn yourself, so then list what you want
made after the two folders: python tools/make_turned.py web assets/art chair table

Needs Pillow.
"""
import json
import os
import struct
import sys

from PIL import Image

from make_art import outline, rgba, shade, to_palette

T = 32
LEAN = .5            # How much of its depth you see from above, as in the other pictures


def read_vox(path):
    """A MagicaVoxel file: its size, its voxels as (x, y, z, colour number), and its colours. y = 0 is the front, z is up."""
    with open(path, "rb") as file:
        data = file.read()
    size, voxels, colors, at = None, None, [(200, 200, 200)] * 256, 20
    while at < len(data):
        kind, length = data[at:at + 4], struct.unpack_from("<I", data, at + 4)[0]
        body = at + 12
        if kind == b"SIZE" and size is None:
            size = struct.unpack_from("<3I", data, body)
        elif kind == b"XYZI" and voxels is None:
            count = struct.unpack_from("<I", data, body)[0]
            voxels = [tuple(data[body + 4 + i * 4:body + 8 + i * 4]) for i in range(count)]
        elif kind == b"RGBA":
            for i in range(255):
                colors[i + 1] = tuple(data[body + i * 4:body + i * 4 + 3])
        at = body + length
    return size, voxels, colors


def view(vox, size, facing):
    """The model on its tiles, turned. Something shallow stays against whatever is behind it."""
    (wide, deep, high), voxels, colors = vox
    across, down = (size[1] * T, size[0] * T) if facing % 180 else (size[0] * T, size[1] * T)
    tall = max(down, high + 1 + int(down * LEAN))
    image = Image.new("RGBA", (across, tall), (0, 0, 0, 0))
    turned = []
    for x, y, z, color in voxels:
        if facing == 90:
            left, away = deep - 1 - y, x
        elif facing == 270:
            left, away = across - deep + y, wide - 1 - x
        elif facing == 180:
            left, away = across - 1 - x, deep - 1 - y
        else:
            left, away = x, y
        turned.append((-away, z, left, color))
    for away, z, left, color in sorted(turned):       # From the back to the front, and from the floor up
        row = tall - 1 - z - int(-away * LEAN)
        for y, light in ((row - 1, 1.12), (row, .92)):
            if 0 <= left < across and 0 <= y < tall:
                image.putpixel((left, y), rgba(shade(colors[color], light)))
    return outline(to_palette(image))


def main():
    web, art, wanted = sys.argv[1], sys.argv[2], sys.argv[3:]
    with open(os.path.join(art, "..", "data", "furniture.json"), encoding="utf-8") as file:
        pieces = json.load(file)["pieces"]
    for piece in pieces:
        name = piece["id"]
        front = not any(os.path.exists(os.path.join(art, folder, name + ".png")) for folder in ("furniture", "props"))
        sides = () if piece["on"] == "wall" or piece.get("flat") or piece.get("round") else (90, 180, 270)
        if wanted and name not in wanted or not front and not sides:
            continue
        found = [path for path in (os.path.join(web, folder, name + ".vox") for folder in ("furniture", "props"))
                 if os.path.exists(path)]
        if not found:
            print(f"No model of {name}")
            continue
        vox = read_vox(found[0])
        for facing in ((0,) if front else ()) + sides:
            file = f"{name}_{facing}.png" if facing else f"{name}.png"
            view(vox, piece["size"], facing).save(os.path.join(art, "furniture", file), optimize=True)


if __name__ == "__main__":
    main()
