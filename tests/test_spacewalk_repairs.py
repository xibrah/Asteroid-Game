"""Spacewalk repairs: the red patches come from the hull you've really lost, and mending them gives it back."""
from driver import *


def walk_out():
    quiet(g.enter_ship_cabin)
    quiet(g.perform_eva)
    return [obj for obj in g.current_level["objects"] if getattr(obj, "is_repair_point", False)]


def ship():
    return g.space_travel.ship


def hurt(fraction):
    ship().hull_strength = ship().max_hull * (1 - fraction)


def test_no_damage_no_patches():
    working_ship()
    ship().hull_strength = ship().max_hull
    check("a whole hull has no patches", walk_out() == [])


def test_patches_match_the_damage():
    working_ship()
    for fraction, want in ((.05, 1), (.10, 1), (.25, 3), (.5, 5), (1, 10)):
        ship().hull_patches = []
        hurt(fraction)
        points = walk_out()
        check(f"{int(fraction * 100)}% lost, {want} patches", len(points) == want, len(points))
        quiet(g.end_eva)


def test_mending_them_all_restores_the_hull():
    working_ship()
    hurt(.37)
    points = walk_out()
    for point in points:
        quiet(g.perform_repair, point)
    check("every patch mended", walk_out() == [])
    check("and the hull whole", ship().hull_strength == ship().max_hull, (ship().hull_strength, ship().max_hull))


def test_going_out_again_adds_none():
    working_ship()
    hurt(.3)
    first = sorted(p.rect.topleft for p in walk_out())
    quiet(g.end_eva)
    again = sorted(p.rect.topleft for p in walk_out())
    check("the same patches, in the same places", first == again and len(first) == 3, (first, again))


def test_leaving_halfway_keeps_the_progress():
    working_ship()
    hurt(.4)
    points = walk_out()
    lost = ship().max_hull - ship().hull_strength
    for point in points[:2]:
        quiet(g.perform_repair, point)
    mended = ship().hull_strength
    check("two of four mended give back half", abs((ship().max_hull - mended) - lost / 2) < 1e-6, (mended, lost))
    quiet(g.end_eva)
    check("going in keeps the hull", ship().hull_strength == mended)
    check("and out again, two are left", len(walk_out()) == 2)
    check("never past full", ship().hull_strength <= ship().max_hull)


def test_new_damage_adds_patches():
    working_ship()
    hurt(.2)
    check("two to start", len(walk_out()) == 2)
    quiet(g.end_eva)
    before = [dict(p) for p in ship().hull_patches]
    ship().apply_damage(ship().max_hull * .3 + ship().shield_strength)
    points = walk_out()
    check("more damage, more patches", len(points) == 5, len(points))
    check("the first two stay as they were", all(p in ship().hull_patches for p in before))
    for point in points:
        quiet(g.perform_repair, point)
    check("and mending them all still makes it whole", ship().hull_strength == ship().max_hull)


def test_a_tow_clears_them():
    working_ship()
    hurt(.5)
    walk_out()
    quiet(g.end_eva)
    ship().hull_strength = ship().max_hull     # What the tug does
    check("no patches after a tow", walk_out() == [])
