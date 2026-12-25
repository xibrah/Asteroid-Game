"""Lark sings at the Rusty Rocket: only there, quieter while you talk, and without any sound device too."""
from driver import *
import art
import music


def at_the_rocket():
    working_ship("rusty_rocket")
    quiet(frames, 2)


def test_lark_is_on_the_stage():
    at_the_rocket()
    lark = npc("Lark")
    spot = (lark.rect.x // TILE, lark.rect.y // TILE)
    check("Lark stands on the map's 4", spot == (21, 9), spot)
    floor = [tile for tile in g.current_level["all_sprites"] if tile.rect.topleft == lark.rect.topleft]
    check("the stage has no hole", floor and all(tile.look == "floor_plate" for tile in floor))
    check("Lark has pictures", art.picture("characters", "lark") and art.picture("characters", "lark_singing"))


def test_the_song_plays_only_there():
    working_ship()
    quiet(frames, 2)
    check("the township is quiet", g.music.now is None and g.music.playing is None)
    go_to("rusty_rocket")
    quiet(frames, 60)
    now = g.music.now
    check("Lark's song plays", now["track"] == "lark_song.ogg" and now["who"] == "lark", now)
    check("VR gets the beat", now["bpm"] == 66 and now["first_beat"] == 0, now)
    beats = g.music.length("lark_song.ogg") * now["bpm"] / 60
    check("a whole number of beats, so the loop keeps time", abs(beats - round(beats)) < .01, beats)
    check("time runs", .9 < now["time"] < 1.1, now)
    check("the speakers play it", pygame.mixer.music.get_busy())
    quiet(g.enter_ship_cabin)
    quiet(frames, 1)
    check("it stops when you leave", g.music.now is None and g.music.playing is None)


def test_it_loops():
    at_the_rocket()
    length = g.music.length("lark_song.ogg")
    check("the file's length is read", 60 < length < 180, length)
    check("the band is as long", abs(g.music.length("lark_band.ogg") - length) < .01)
    g.music.now["time"] = length - .01
    quiet(frames, 3)
    check("back to the start", g.music.now["time"] < .1, g.music.now)


def test_talking_to_lark():
    at_the_rocket()
    lark = npc("Lark")
    check("singing", lark.singing)
    before = g.music.now["time"]
    check("you can reach Lark", talk("Lark"))
    quiet(frames, 2)
    check("only the band plays", g.music.now["track"] == "lark_band.ogg" and not lark.singing)
    check("it keeps its place", g.music.now["time"] > before)
    check("Lark introduces themself", "Lark" in g.dialogue_manager.active_dialogue.text)
    answer_all(last)
    check("the song comes back", g.music.now["track"] == "lark_song.ogg" and lark.singing)


def test_talking_to_somebody_else():
    at_the_rocket()
    check("you can reach CV", talk("CV"))
    quiet(frames, 2)
    check("Lark sings on", g.music.now["track"] == "lark_song.ogg" and npc("Lark").singing)


def test_ruby_knows():
    at_the_rocket()
    ruby = npc("Ruby")
    g.scenes.scenes = []
    g.dialogue_manager.start_dialogue(ruby, g.player)
    answers = [text for text, _ in g.dialogue_manager.active_dialogue.responses]
    check("Ruby can tell you about Lark", "Tell me about Lark." in answers, answers)
    g.dialogue_manager.end_dialogue()


def test_louder_up_close():
    at_the_rocket()
    lark = npc("Lark")
    g.player.rect.center = lark.rect.center
    near = g.music.loudness(lark)
    g.player.rect.center = (lark.rect.centerx, lark.rect.centery + music.FAR + 100)
    far = g.music.loudness(lark)
    check("louder up close", near == music.VOLUME and 0 < far < near, (near, far))


def test_without_sound():
    at_the_rocket()
    pygame.mixer.quit()
    try:
        quiet(frames, 30)
        check("the song's place is still kept", g.music.now["time"] > .4)
        go_to("ceres_port")
        go_to("rusty_rocket")
        quiet(frames, 5)
        check("and starts again", g.music.now["track"] == "lark_song.ogg")
    finally:
        pygame.mixer.init()


def test_a_missing_file():
    at_the_rocket()
    npc("Lark").song = "nothing.ogg"
    quiet(frames, 5)
    check("the game carries on", g.music.now["track"] == "nothing.ogg")


BAND = {"Keys": "band_piano", "Haul": "band_bass", "Steady": "band_drums"}


def test_the_band_is_on_the_stage():
    at_the_rocket()
    stage = set(marker("F") + marker("4"))
    for name, person_id in BAND.items():
        robot = npc(name)
        spot = (robot.rect.centerx // TILE, robot.rect.centery // TILE)
        check(f"{name} is on the stage", robot.id == person_id and spot in stage, spot)
        check(f"{name} plays", robot.singing)
        check(f"{name} has pictures", art.picture("characters", person_id) and art.picture("characters", person_id + "_singing"))
    ids = [prop["id"] for prop, *_ in g.props.placed]
    for instrument in ("stage_piano", "stage_bass", "stage_drums"):
        check(f"{instrument} is there", instrument in ids and art.picture("props", instrument))


def test_talking_to_the_band():
    for name in BAND:
        at_the_rocket()
        check(f"you can reach {name}", walk_to(npc(name).rect.center, 8))     # Close: they stand shoulder to shoulder
        key(pygame.K_e)
        check(f"it's {name} who answers", g.dialogue_manager.current_npc is npc(name), g.dialogue_manager.current_npc.name)
        quiet(frames, 2)
        check("everybody plays on", g.music.now["track"] == "lark_song.ogg" and npc(name).singing and npc("Lark").singing)
        answer_all(last)


def test_the_band_plays_while_lark_talks():
    at_the_rocket()
    check("you can still reach Lark", talk("Lark") and g.dialogue_manager.current_npc is npc("Lark"))
    quiet(frames, 2)
    check("the band plays on", all(npc(name).singing for name in BAND) and not npc("Lark").singing)
