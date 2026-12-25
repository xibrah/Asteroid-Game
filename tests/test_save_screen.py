"""The save screen: a long name stays inside its box, and nothing is drawn on top of anything else."""
from driver import *
import save_system

LONG = "Before the big fight at the Core Museum"


def lines_drawn(action):
    """Where each line of words lands while the save screen is drawn."""
    placed = []
    real_blit = pygame.Surface.blit

    class Watching(pygame.Surface):
        def blit(self, image, place, *more):
            if image.get_height() < 40 and image.get_width() > 6:     # Words, not the dark overlay or boxes
                placed.append(pygame.Rect(place, image.get_size()))
            return real_blit(self, image, place, *more)

    screen = Watching((main.SCREEN_WIDTH, main.SCREEN_HEIGHT))
    action(screen)
    return screen, placed


def test_naming_a_save():
    working_ship()
    for number in range(12):
        quiet(g.save_system.save_game, f"older save {number}")
    key(pygame.K_F6)
    check("the save screen is open", g.game_state == S.SAVE_MENU)
    menu = g.save_menu if hasattr(g, "save_menu") else g.save_load_menu
    key(pygame.K_RETURN)
    for letter in LONG + "/:":
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=0, unicode=letter, mod=0))
        quiet(frames, 1)
    check("only letters a file name can have", menu.input_text == LONG, menu.input_text)
    screen, placed = lines_drawn(lambda screen: menu.draw(screen, g))
    if os.environ.get("SAVE_SCREEN_PICTURE"):
        pygame.image.save(screen, os.environ["SAVE_SCREEN_PICTURE"])
    panel = pygame.Rect(100, 75, main.SCREEN_WIDTH - 200, main.SCREEN_HEIGHT - 150)
    for i, one in enumerate(placed):
        check("inside the panel", panel.contains(one), one)
        for other in placed[i + 1:]:
            check("no words on top of other words", not one.colliderect(other), (one, other))
    key(pygame.K_RETURN)
    check("saved under the long name", any(save["save_name"] == LONG for save in g.save_system.get_available_saves()))
    check("the box is gone after saving", not menu.input_active)
    key(pygame.K_RETURN)
    key(pygame.K_ESCAPE)
    check("Esc while typing only stops typing", g.game_state == S.SAVE_MENU and not menu.input_active)
    key(pygame.K_ESCAPE)
    check("and Esc again closes it", g.game_state != S.SAVE_MENU)
    menu.selected_index = 0
    key(pygame.K_F6)
    for _ in range(14):
        key(pygame.K_DOWN)
    screen, placed = lines_drawn(lambda screen: menu.draw(screen, g))
    for i, one in enumerate(placed):
        check("scrolled: inside the panel", panel.contains(one), one)
        for other in placed[i + 1:]:
            check("scrolled: nothing on top", not one.colliderect(other), (one, other))
    key(pygame.K_ESCAPE)
