"""Fast enough for 60 frames a second. run_all.py runs this by itself, so other tests don't slow it down."""
import time

from driver import check, frames, g, launch, new_game, quiet, read, working_ship


def milliseconds_per_frame():
    """The best of three goes, so something else using the computer for a moment doesn't count."""
    times = []
    for _ in range(3):
        started = time.perf_counter()
        quiet(frames, 300)
        times.append((time.perf_counter() - started) / 300 * 1000)
    return min(times)


def test_on_foot():
    new_game()
    read()
    speed = milliseconds_per_frame()
    check("fast enough on foot", speed < 12, f"{speed:.1f} ms")


def test_flying():
    working_ship()
    launch()
    g.nav.destination = "venus"
    speed = milliseconds_per_frame()
    check("fast enough flying", speed < 12, f"{speed:.1f} ms")
