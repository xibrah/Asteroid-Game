"""The settings page: save, load and quit."""
from driver import *
import json
import settings_page

page = lambda: g.settings.page()
acts = lambda: [row["act"] for row in page()["rows"]]
file = lambda name: pathlib.Path(SAVES, name + ".json")


def clean():
    """Only what this test saves."""
    held.clear()
    for one in pathlib.Path(SAVES).glob("*.json"):
        one.unlink()


def open_settings():
    if g.menu_showing():
        key(pygame.K_q)
    key(pygame.K_q)
    key(pygame.K_5)
    check("the page is open", g.show_settings and g.active_tab == 4)


def pick(act):
    """With the arrows and Enter, as a player does."""
    for _ in range(20):
        key(pygame.K_UP, 0)
    for _ in range(acts().index(act)):
        key(pygame.K_DOWN, 0)
    key(pygame.K_RETURN)


def save(number=1):
    open_settings()
    pick("save")
    pick(f"save:Save {number}")
    if page()["asking"]:
        pick(f"yes:save:Save {number}")
    check("it says so", f"Saved as Save {number}, today at" in page()["said"], page()["said"])
    key(pygame.K_q)


def load_it(name="Save 1"):
    open_settings()
    pick("load")
    pick(f"load:{name}")
    check("it asks first", page()["asking"] == f"load:{name}")
    pick(f"yes:load:{name}")


def test_saving_over_and_loading():
    clean()
    working_ship()
    g.player.credits = 111
    open_settings()
    check("nothing saved yet", page()["rows"][0]["note"] == "Not saved yet")
    pick("load")
    check("nothing to load", acts() == ["back"])
    key(pygame.K_ESCAPE)
    key(pygame.K_ESCAPE)
    check("Esc goes back, then closes it", not g.menu_showing() and g.game_state == S.OVERWORLD)
    save()
    g.player.credits = 222
    open_settings()
    pick("save")
    note = page()["rows"][0]["note"]
    check("place, chapter, credits and time", note.startswith("Psyche Township, chapter 2, 111 credits\ntoday at "), note)
    key(pygame.K_RETURN)
    check("it asks before saving over one, and No is first", acts() == ["no", "yes:save:Save 1"] and g.settings.chosen == 0)
    key(pygame.K_RETURN)
    check("No leaves it", json.loads(file("Save 1").read_text())["player"]["credits"] == 111)
    save()
    check("Yes saves over it", json.loads(file("Save 1").read_text())["player"]["credits"] == 222)
    save(2)
    g.player.credits = 333
    go_to("township_bar")
    load_it()
    check("it's loaded, and you're playing", g.player.credits == 222 and g.current_level["name"] == "psyche_township"
          and not g.menu_showing() and g.awakening.notice == "Loaded Save 1.", g.awakening.notice)
    load_it("The game you left")
    check("a wrong load can be undone", g.player.credits == 333 and g.current_level["name"] == "township_bar")
    load_it("The game you left")
    check("and that too", g.player.credits == 222 and g.current_level["name"] == "psyche_township")


def test_loading_from_everywhere():
    clean()
    working_ship()
    g.player.credits = 77
    save()
    for place in ("rusty_rocket", "home", "gun_shop", "psyche_surface", "ship_cabin"):
        for _ in range(2):
            go_to(place)
            g.player.credits = 5
            load_it()
            check("loaded from " + place, g.player.credits == 77 and g.current_level["name"] == "psyche_township" and g.game_state == S.OVERWORLD)
            seconds(1)
    launch()
    top_up()
    seconds(2)
    save(2)
    where = list(g.space_travel.ship_pos)
    load_it()
    check("loaded in flight", g.game_state == S.OVERWORLD and g.player.credits == 77)
    load_it("Save 2")
    check("a save from a flight has you in the cabin", g.current_level["name"] == "ship_cabin" and math.dist(g.nav.ship_pos, where) < 60)
    quiet(g.perform_eva)
    check("outside", g.current_level["name"] == "ship_eva")
    save(3)
    load_it("Save 3")
    check("a save from a spacewalk has you in the cabin", g.current_level["name"] == "ship_cabin")


def test_upstairs():
    clean()
    working_ship()
    go_to("rusty_rocket")
    quiet(g.floors.go_to, 1)
    g.player.rect.topleft = 240, 448
    save()
    go_to("psyche_township")
    load_it()
    check("on the same floor", g.current_level["name"] == "rusty_rocket" and g.floors.now == 1, g.floors.now)


def test_damaged_and_missing():
    clean()
    working_ship()
    g.player.credits = 50
    save()
    good = file("Save 1").read_text()
    for number, text in enumerate(["", good[:len(good) // 2], "[1, 2]", "{}", '{"player": 3, "current_location": {"id": "home"}}']):
        file("Save 2").write_text(text)
        open_settings()
        pick("load")
        row = [row for row in page()["rows"] if row["act"] == "load:Save 2"][0]
        check("a damaged one can't be picked", row["off"] and "damaged" in row["note"], number)
        pick("load:Save 2")
        check("nothing happens", not page()["asking"])
        check("it's last", acts()[-2] == "load:Save 2")
    broken = json.loads(good)                     # It reads well, and goes wrong halfway
    broken["residents"] = 5
    broken["awakening"]["battery"] = 1
    file("Save 2").write_text(json.dumps(broken))
    load_it("Save 2")
    check("you keep the game you were in", g.player.credits == 50 and g.awakening.battery > 50 and "still in the game" in page()["said"], page())
    broken = json.loads(good)
    broken["current_location"]["id"] = "a_place_from_next_year"
    file("Save 2").write_text(json.dumps(broken))
    open_settings()
    pick("load")
    check("a place there isn't", [row["off"] for row in page()["rows"]] == [False, False, True, False], page()["rows"])
    pick("load:Save 1")
    file("Save 1").unlink()
    pick("yes:load:Save 1")
    check("gone while it asked", "still in the game" in page()["said"])
    save(2)
    check("you can save over a damaged one", json.loads(file("Save 2").read_text())["player"]["credits"] == 50)


def test_old_saves():
    for name in ("old_save", "old_save_in_space", "finished_chapter_three"):
        clean()
        shutil.copy(str(REPO / "tests" / "fixtures" / (name + ".json")), SAVES)
        working_ship()
        load_it(name)
        check("an old save loads", not g.menu_showing() and g.game_state == S.OVERWORLD, name)


def test_when_you_cannot_save():
    clean()
    new_game()
    key(pygame.K_q)
    key(pygame.K_5)
    first = page()["rows"][0]
    check("not while reading", first["off"] and first["note"] == "Finish reading first, then save")
    pick("save")
    check("and it doesn't", acts()[0] == "save" and not list(pathlib.Path(SAVES).glob("*.json")))
    working_ship()
    talk("Leo")
    quiet(g.open_tab, 4)                          # VR opens it over a talk
    check("nor while talking", page()["rows"][0]["note"] == "Finish talking first, then save")
    key(pygame.K_q)
    check("the talk goes on", g.dialogue_manager.is_dialogue_active() and g.game_state == S.DIALOGUE)
    working_ship()
    real, g.save_system.save_folder = g.save_system.save_folder, os.path.join(SAVES, "nowhere")
    open_settings()
    pick("save")
    pick("save:Save 1")
    check("a full disk, say", page()["said"] == "The game could not be saved.")
    g.save_system.save_folder = real
    check("nothing half written", not list(pathlib.Path(SAVES).glob("*.tmp")))


def test_dying_goes_back_to_the_newest():
    clean()
    working_ship()
    check("nowhere to go back to", g.settings.come_back() is None)
    g.player.credits = 10
    g.save_system.save_game("Save 1")
    g.player.credits = 20
    g.save_system.save_game("vr")
    g.save_system.began = "another game"
    g.save_system.save_game("Save 3")           # Newer, but from another game
    g.save_system.began = None
    g.save_system.save_game(settings_page.LEFT)
    g.save_system.danger(60)
    check("no saving in danger", g.settings.why_not() == g.settings.words["danger"])
    g.player.credits = 0
    check("the newest of this game", g.settings.come_back("Back again.") == "vr" and g.player.credits == 20)
    check("and the danger is over", not g.save_system.in_danger() and not g.settings.why_not())
    g.save_system.danger(60)
    g.save_system.save_game("vr")
    check("so is one made in danger", g.settings.come_back() == "Save 1" and g.player.credits == 10)
    file("vr").write_text("{", encoding="utf-8")
    check("a damaged one is passed over", g.settings.come_back() == "Save 1" and g.player.credits == 10)


def test_a_nights_rest():
    working_ship("rusty_rocket")
    quiet(g.save_system.save_game, "inn")
    check("it's called after where you slept", g.settings.called("inn") == "The Rusty Rocket", g.settings.called("inn"))
    with open(os.path.join(g.save_system.save_folder, "inn.json"), "w") as file:
        file.write("{")
    check("a damaged one can't say where", g.settings.called("inn") == "A night's rest", g.settings.called("inn"))


def test_a_late_press_answers_nothing():
    clean()
    working_ship()
    save()
    open_settings()
    quiet(g.settings.press, "yes:load:Save 1")
    check("nothing was asked", g.menu_showing() and not page()["asking"])
    pick("quit")
    quiet(g.settings.press, "yes:load:Save 1")
    check("that was another question", page()["asking"] == "quit" and g.game_state == S.OVERWORLD)
    key(pygame.K_1)
    key(pygame.K_5)
    check("turning away takes the question back", not page()["asking"])


def test_quitting():
    clean()
    working_ship()
    open_settings()
    pick("quit")
    check("No is first", acts() == ["no", "yes:quit"])
    key(pygame.K_RETURN)
    check("No stays", g.menu_showing())
    pick("quit")
    pick("yes:quit")
    check("the start screen", g.game_state == S.MAIN_MENU and not g.menu_showing())
    key(pygame.K_RETURN)
    check("Enter carries on", g.game_state == S.OVERWORLD and g.current_level["name"] == "psyche_township")
    launch()
    key(pygame.K_q)
    key(pygame.K_5)
    pick("quit")
    pick("yes:quit")
    check("from a flight as well", g.game_state == S.MAIN_MENU)
    key(pygame.K_RETURN)
    check("you're in the cabin", g.current_level["name"] == "ship_cabin" and g.game_state == S.OVERWORLD)


def test_it_fits():
    clean()
    working_ship()
    for number in range(9):
        quiet(g.save_system.save_game, f"A long name for a save, number {number}")
    quiet(g.save_system.save_game, "vr")
    file("broken").write_text("no")
    file("vr_body").write_text("{}")
    save()
    area = pygame.Rect(50, 110, main.SCREEN_WIDTH - 100, main.SCREEN_HEIGHT - 170)

    def look(what):
        screen = pygame.Surface((main.SCREEN_WIDTH, main.SCREEN_HEIGHT))
        g.settings.draw(screen, area)
        outside = screen.copy()
        outside.fill((0, 0, 0), area)
        check("inside the tab: " + what, not pygame.transform.average_color(outside)[0], what)
        if os.environ.get("SETTINGS_PICTURES"):
            quiet(frames, 1)
            pygame.image.save(pygame.display.get_surface(), os.path.join(os.environ["SETTINGS_PICTURES"], what + ".png"))
    open_settings()
    look("first")
    pick("save")
    look("slots")
    pick("save:Save 1")
    look("over")
    pick("no")
    key(pygame.K_ESCAPE)
    pick("load")
    check("the automatic one is listed, what you wear isn't", "load:vr" in acts() and "load:vr_body" not in acts())
    look("list")
    for _ in range(11):
        key(pygame.K_DOWN)
    look("list_end")
    pick("load:Save 1")
    look("ask_load")
    pick("no")
    key(pygame.K_ESCAPE)
    pick("quit")
    look("ask_quit")
