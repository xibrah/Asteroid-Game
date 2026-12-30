"""Pirates coming aboard: they want the hold, not a fight. The 3D client does the walking and shooting, so here we say what it would."""
import json

from driver import check, frames, g, quiet, seconds
from kriegsspiel import boarding_leader
from test_pirates import bring, fly, ore, setup


def board(ore_aboard=20, credits=100):
    """Shot to pieces by a pirate, in a game that can show what comes next."""
    space, fleet, band = setup(ore_aboard)
    bring(space, band)
    g.player.credits = credits
    g.player.health = 100
    g.boarding.client = True
    band.go("fight")
    space.ship.shield_strength, space.ship.hull_strength = 0, 1
    ship = band.ships()[0]
    fleet.pick.random = lambda: 0            # It can't miss
    fleet.fire(ship, fleet.player)
    del fleet.pick.random
    quiet(frames, 2)
    return g.boarding, space, band


def says(boarding, **news):
    return boarding.hear(dict(news, boarding="event"))


def aboard(**how):
    """Past the airlock, and talking."""
    boarding, space, band = board(**how)
    quiet(seconds, boarding.rules["clamp_seconds"] + .2)
    check("they're in, and talking", boarding.step == "talk" and all(one["state"] == "in" for one in boarding.party), boarding.step)
    return boarding, space, band


def everybody_out(boarding):
    says(boarding, gone=[one["id"] for one in boarding.party])
    quiet(seconds, .1)


def test_they_come_aboard():
    boarding, space, band = board()
    check("you're in your cabin, not towed", g.current_level["name"] == "ship_cabin" and not g.docked_location and not g.awakening.story)
    check("they're locking on", boarding.step == "clamp" and g.awakening.notice == boarding.words["clamp"], boarding.step)
    check("three or four of them", 3 <= len(boarding.party) <= 4, boarding.party)
    check("the ship is still in one piece", space.ship.hull_strength > 0)
    check("nothing's been taken yet", ore(space) == 20)
    check("their ships leave you alone", band.state == "done")
    check("there's no way out", g.get_available_destinations() == [])
    quiet(g.process_helm_interaction)
    check("nor any flying off", g.boarding.active and g.awakening.notice == boarding.words["held"])
    check("no saves with them aboard", g.save_system.in_danger())
    json.dumps(boarding.tell())


def test_gun_away_and_they_only_take_the_hold():
    boarding, space, band = aboard()
    says(boarding, gun=False)
    quiet(seconds, boarding.rules["answer_seconds"] + .2)
    check("they get on with it", boarding.step == "load", boarding.step)
    check("they can't hurt you while they do", says(boarding, hurt=[boarding.party[0]["id"]]) and g.player.health == 100)
    quiet(seconds, boarding.rules["load_seconds"] + .2)
    check("and take all of it", boarding.step == "leave" and ore(space) == 0, (boarding.step, ore(space)))
    check("it's in their ship", sum(boarding.by.hold.values()) == 20)
    everybody_out(boarding)
    check("then they're gone, and it cost no credits", not boarding.active and g.player.credits == 100 and g.player.health == 100)
    check("and you can leave", g.get_available_destinations() == ["eva"])
    quiet(g.enter_space)
    check("back at the helm, they don't start again", band.state == "done", band.state)


def test_fight_them_off():
    boarding, space, band = aboard()
    says(boarding, gun=True)
    quiet(seconds, boarding.rules["answer_seconds"] + .2)
    check("a gun in your hand means a fight", boarding.step == "fight", boarding.step)
    first, second = [one["id"] for one in boarding.party][:2]
    says(boarding, shots=1, hits=[[first, 10]])
    check("one shot isn't enough", boarding.find(first)["state"] == "in")
    says(boarding, shots=5, hits=[[first, 200]])
    check("then one gives up", boarding.find(first)["state"] == "given up")
    says(boarding, gone=[first, second])
    check("and only that one may go", boarding.find(first)["state"] == "gone" and boarding.find(second)["state"] == "in")
    quiet(seconds, .1)
    check("the rest go on", boarding.step == "fight")
    for one in boarding.party[1:]:
        says(boarding, shots=1, hits=[[one["id"], 200]])
        quiet(seconds, .05)
        if boarding.step == "leave":
            break
    beaten = sum(one["health"] <= 0 for one in boarding.party)
    check("until too many have had enough", boarding.step == "leave" and beaten >= 2, beaten)
    everybody_out(boarding)
    check("you keep your ore", ore(space) == 20 and not boarding.active)
    check("and what they dropped", g.player.credits == 100 + 30 * beaten, g.player.credits)
    check("their captain hears, and they lie low", any(report["what"] == "lost" for report in band.umpire.pirates.reports)
          and all(ship.path[0] == "hide" for ship in band.ships()))


def test_change_your_mind():
    boarding, space, band = aboard()
    says(boarding, gun=True, shots=1)
    quiet(seconds, .1)
    check("shoot while they talk, and it's a fight", boarding.step == "fight", boarding.step)
    says(boarding, gun=False)
    quiet(seconds, 2)
    check("put it away, and they load", boarding.step == "load", boarding.step)
    says(boarding, gun=True, shots=1)
    quiet(seconds, .1)
    check("shoot them while they load, and it's a fight again", boarding.step == "fight", boarding.step)


def test_nearly_done_for():
    boarding, space, band = aboard()
    says(boarding, gun=True, shots=1)
    quiet(seconds, 1)
    shooter = boarding.party[0]["id"]
    check("a fight", boarding.step == "fight", boarding.step)
    for _ in range(100):
        if g.player.health > 35:
            says(boarding, hurt=[shooter], shots=1)
    says(boarding, hurt=[shooter])
    quiet(seconds, .1)
    check("they ask again", boarding.step == "offer", boarding.step)
    quiet(seconds, .3)
    check("a shot you'd already fired doesn't count", boarding.step == "offer")
    before = g.player.health
    says(boarding, hurt=[shooter])
    check("they hold fire", g.player.health == before)
    quiet(seconds, 7)
    check("but not for ever", boarding.step == "fight", boarding.step)
    for _ in range(20):
        says(boarding, hurt=[shooter])
    check("fight to the end, and that's the end", g.awakening.dying.dead and boarding.words and not boarding.active)
    check("which says why", "pirates" in g.awakening.story[0].lower(), g.awakening.story)


def test_the_same_crew_comes_back():
    boarding, space, band = board()
    crew, first = set(boarding.crew), {one["id"] for one in boarding.party}
    boarding.over()
    boarding.load(json.loads(json.dumps(boarding.save())))
    boarding.begin(band.ships()[0])
    second = {one["id"] for one in boarding.party}
    check("the same crew", set(boarding.crew) == crew and len(crew) == boarding.rules["crew"])
    check("others of them first", first != second, (first, second))
    for ship in band.ships():
        ship.alive = False
        band.lost(ship)
    check("a new one once their ships are gone", boarding.crew == [])


def test_without_the_3d_game_it_is_still_the_tug():
    space, fleet, band = setup(ore=20)
    g.boarding.client = False
    check("no boarding", band.beat_you(band.ships()[0]) == "pirates" and ore(space) == 0)


def test_nonsense_is_ignored():
    boarding, space, band = aboard()
    for news in ({"hits": "all"}, {"hurt": 3}, {"gone": ["x"] * 500}):
        check("not a list", says(boarding, **news) is False, news)
    says(boarding, hits=[["nobody", 50], [boarding.party[0]["id"], float("nan")], 7], hurt=["nobody"], gone=["nobody"])
    check("nothing came of it", all(one["state"] == "in" for one in boarding.party) and g.player.health == 100)
    boarding.over()
    check("nobody aboard, nothing to hear", says(boarding, shots=1) is False and boarding.tell() is None)


def test_the_leader_only_gets_a_report():
    boarding, space, band = aboard()
    report = boarding.report()
    check("plain data", json.loads(json.dumps(report)).keys() == report.keys())
    check("nothing about your hold or your health", not {"ore", "cargo", "health"} & set(report), report)
    check("and answers with one word", boarding_leader(report, boarding.rules) == "talk")


def test_everybody_has_a_picture_and_a_weapon():
    import os
    for n, does in enumerate(g.boarding.people):
        check("a picture", os.path.exists(f"assets/art/characters/pirate_{n}.png"), n)
        check("a weapon", does in g.boarding.arms, does)
