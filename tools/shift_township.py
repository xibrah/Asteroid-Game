"""Move every fixed township position in the game's data down by N rows, after rows are added at the top of
assets/maps/psyche_township.csv. Run it once, after the new map is in place:

    python tools/shift_township.py 40          shows what would change
    python tools/shift_township.py 40 --write  changes the files

It does not touch the map or its props file: whoever draws the map moves those. Things the game finds on the
map by itself need nothing: the arrival point @, exits, chargers, the home plot (K, L, O), people standing on
their map number, and the home's entrance (the L tiles). Saves need nothing either: the home plot is saved
counted from its own corner, and you always arrive at @.

What it moves:
- assets/maps/locations.json: entrances of buildings inside the township, given as tiles, and the township's
  points of interest
- assets/dialogues/residents.json: where the neighbours work, relax and live
- assets/dialogues/npcs.json: township people without a map number (their y is in pixels)
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOWN = "psyche_township"
TILE = 32


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8", newline="") as file:
        return file.read()


def write(path, text):
    with open(os.path.join(ROOT, path), "w", encoding="utf-8", newline="") as file:
        file.write(text)


def replace_once(text, old, new, changes, what):
    """Swap one exact piece of text, so the file keeps its layout, spacing and line endings."""
    if text.count(old) != 1:
        raise SystemExit(f"Can't find exactly one {old!r} ({what}). Nothing was changed.")
    changes.append(f"{what}: {old} -> {new}")
    return text.replace(old, new)


def tiles_text(spots):
    return "[" + ", ".join(f"[{x}, {y}]" for x, y in spots) + "]"


def shift_locations(text, rows, changes):
    data = json.loads(text)
    for place in data["locations"]:
        entrance = place.get("entrance")
        if place.get("inside") == TOWN and isinstance(entrance, list):
            text = replace_once(text, f'"entrance": {tiles_text(entrance)}',
                                f'"entrance": {tiles_text([[x, y + rows] for x, y in entrance])}',
                                changes, f"{place['id']} entrance")
        if place["id"] == TOWN:
            # Points of interest: each "y" inside the township's own block
            start = text.index(f'"id": "{TOWN}"')
            end = text.index('"points_of_interest"', start)
            end = text.index("]", end)
            block = text[start:end]
            moved = re.sub(r'"y": (\d+)', lambda found: f'"y": {int(found.group(1)) + rows}', block)
            changes += [f"township point of interest: y {a} -> {int(a) + rows}" for a in re.findall(r'"y": (\d+)', block)]
            text = text[:start] + moved + text[end:]
    return text


def shift_residents(text, rows, changes):
    data = json.loads(text)
    for where, spots in data["places"].items():
        text = replace_once(text, f'"{where}": {tiles_text(spots)}',
                            f'"{where}": {tiles_text([[x, y + rows] for x, y in spots])}', changes, f"neighbours' {where}")
    return text


def shift_people(text, rows, changes):
    data = json.loads(text)
    for person in data["npcs"]:
        place = person.get("position", {})
        if place.get("location") == TOWN and "map_number" not in place:
            old = f'"x": {place["x"]},'
            start = text.index(f'"id": "{person["id"]}"')
            at = text.index('"y": ', text.index(old, start))
            end = text.index("\n", at)
            line = text[at:end]
            new = re.sub(r"\d+", str(place["y"] + rows * TILE), line, count=1)
            changes.append(f"{person['name']}: {line.strip()} -> {new.strip()}")
            text = text[:at] + new + text[end:]
    return text


def main():
    if len(sys.argv) < 2 or not sys.argv[1].lstrip("-").isdigit():
        raise SystemExit(__doc__)
    rows, writing = int(sys.argv[1]), "--write" in sys.argv
    files = {"assets/maps/locations.json": shift_locations, "assets/dialogues/residents.json": shift_residents,
             "assets/dialogues/npcs.json": shift_people}
    results, changes = {}, []
    for path, shift in files.items():
        results[path] = shift(read(path), rows, changes)
        json.loads(results[path])     # Still a good file
    print("\n".join(changes) or "Nothing to move.")
    if writing:
        for path, text in results.items():
            write(path, text)
        print(f"Moved {len(changes)} things down {rows} rows.")
    else:
        print("Nothing written yet. Add --write to change the files.")


if __name__ == "__main__":
    main()
