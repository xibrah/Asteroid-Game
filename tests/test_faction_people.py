"""Earth's people at Ceres Port, and Pallas's at the Wardenhouse and the Core Museum:
each is on their own map number, and you can walk up to them from where you arrive."""
from driver import *
from test_maps import reachable, beside

WHO = {
    "ceres_port": {"commander_davis": 1, "major_butler": 2, "ceres_port_admin": 3, "agent_lao": 4,
                   "ceres_navy_rating": 5, "ceres_stallholder": 6},
    "pallas_wardenhouse": {"volger": 1, "pallas_robot_guard": 2, "pallas_clerk": 3},
    "the_core_museum": {"core_curator": 1, "core_visitor": 3, "museum_shopkeeper": 4},
}
LANDING = {"ceres": "ceres_port", "pallas": "pallas_wardenhouse"}
LOOKS = {"commander_davis": "clothes_navy", "major_butler": "clothes_navy", "ceres_navy_rating": "clothes_navy",
         "agent_lao": "clothes_plain", "volger": "clothes_pallas", "pallas_clerk": "clothes_pallas"}
UNIFORMS = ("customs", "pallas", "plain", "navy")     # Only the named people wear these


def test_you_can_get_there():
    working_ship()
    for place, port in LANDING.items():
        quiet(g.dock_at_location, place)
        check(f"docking at {place} lets you out at {port}", g.docked_location == port, g.docked_location)
        quiet(g.travel_to_location, port)
        check(f"and you step out there", g.current_level["name"] == port)
    check("the museum is next door to the Wardenhouse", "the_core_museum" in quiet(g.get_available_destinations))


def test_everybody_is_there_and_reachable():
    working_ship()
    for place, people in WHO.items():
        go_to(place)
        seen = reachable()
        spots = g.current_level["npc_positions"]
        here = {person.id: person for person in g.npcs}
        for person_id, number in people.items():
            check(f"{place}: {person_id} is here", person_id in here, sorted(here))
            person = here[person_id]
            spot = (person.rect.x // TILE, person.rect.y // TILE)
            check(f"{person_id} stands on map number {number}", spot == tuple(v // TILE for v in spots[number]), spot)
            check(f"you can walk up to {person_id}", spot in seen or beside(spot) & seen, spot)
            check(f"{person_id} has something to say", person.dialogue and person.dialogue[0])
            if person.human:
                check(f"{person_id} is drawn from the neighbours' pictures", person.sheet is not None, person.layers)


def test_talking():
    working_ship()
    for place, name in (("ceres_port", "Commander Davis"), ("pallas_wardenhouse", "Volger"),
                        ("the_core_museum", "Museum Visitor")):
        go_to(place)
        check(f"you can talk to {name}", talk(name), g.game_state)
        g.game_state = S.OVERWORLD


def test_looks():
    working_ship()
    dressed = {}
    for place in WHO:
        go_to(place)
        dressed.update({person.id: getattr(person, "layers", []) for person in g.npcs})
    for person_id, clothes in LOOKS.items():
        check(f"{person_id} wears {clothes}", clothes in dressed[person_id], dressed[person_id])
    jobs = g.residents.lists["jobs"]
    for uniform in UNIFORMS:
        check(f"no neighbour's job dresses them in {uniform}", uniform not in jobs, sorted(jobs))
    go_to("pallas_wardenhouse")
    guard = [person for person in g.npcs if person.id == "pallas_robot_guard"][0]
    check("the robot guard has its own picture", guard.picture == "robot_guard" and guard.sheet is not None)
