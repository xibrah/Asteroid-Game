# Asteroid Frontier RPG
# The red patches on your hull on a spacewalk come from the hull you've really lost.
#
# One patch for each tenth of your hull that's gone (rounded up). Mending one gives back its share of what was
# lost. The patches are kept on the ship (ship.hull_patches), so going out again shows the same ones, and the
# hull mended stays mended. Take more damage and more patches appear. A tow patches the hull, and they're gone.

import math
import random

PER_PATCH = .10            # One patch for each tenth of the hull that's missing
MOST = 10                  # Never more than this on the hull at once


def missing(ship):
    return max(0, ship.max_hull - ship.hull_strength)


def patches(ship):
    if not hasattr(ship, "hull_patches"):
        ship.hull_patches = []
    return ship.hull_patches


def sync(ship, spots):
    """Make the patches match the damage. spots are the (x, y) hull tiles a patch can go on. Returns the patches:
    dicts with the "tile" it's on and the "share" of hull mending it gives back."""
    have = patches(ship)
    lost = missing(ship)
    if lost <= 0:
        have.clear()
        return have
    shown = sum(patch["share"] for patch in have)
    if shown > lost:                       # Mended some other way: each patch gives back less
        for patch in have:
            patch["share"] *= lost / shown
        return have
    new = lost - shown
    if new <= 1e-9:
        return have
    want = min(MOST, len(spots), math.ceil(lost / (PER_PATCH * ship.max_hull) - 1e-9))
    free = [spot for spot in spots if spot not in {tuple(patch["tile"]) for patch in have}]
    adding = min(max(0, want - len(have)), len(free))
    if adding:
        for spot in random.sample(free, adding):
            have.append({"tile": list(spot), "share": new / adding})
    elif have:                             # No room for more patches: the ones there give back more
        for patch in have:
            patch["share"] += new / len(have)
    return have


def mend(ship, patch):
    """You've mended this patch: its share of the hull comes back. Returns how much."""
    have = patches(ship)
    if patch not in have:
        return 0
    have.remove(patch)
    before = ship.hull_strength
    ship.hull_strength = ship.max_hull if not have else min(ship.max_hull, ship.hull_strength + patch["share"])
    return ship.hull_strength - before
