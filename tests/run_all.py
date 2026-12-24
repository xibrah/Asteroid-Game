"""Run every playthrough test:    python tests/run_all.py
Run one file:                     python tests/run_all.py test_upgrades.py

Each file plays in its own hidden copy of the game, a few at a time. Speed is measured last, alone.
Nothing here touches your saves, and this checks that at the end.
"""
import hashlib
import importlib
import os
import pathlib
import re
import subprocess
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
SAVES = HERE.parent / "saves"
ALONE = ["test_speed.py"]
LONGEST = ["test_space_screen.py", "test_navigation.py"]     # These start first, so the whole run ends sooner


def run_file(name):
    """Run the tests in one file, in this process. Returns True if they all passed."""
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(HERE))
    module = importlib.import_module(pathlib.Path(name).stem)
    import driver
    failed = 0
    for test in [key for key in vars(module) if key.startswith("test_")]:
        started = time.time()
        try:
            getattr(module, test)()
            print(f"  pass  {test}  ({time.time() - started:.0f}s)", flush=True)
        except Exception:
            failed += 1
            print(f"  FAIL  {test}\n{traceback.format_exc()}", flush=True)
    print(f"{name}: {failed} failed, {driver.checks[0]} checks passed")
    return not failed


def start(name):
    done = subprocess.run([sys.executable, __file__, "--here", name], stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                          env=dict(os.environ, PYTHONIOENCODING="utf-8", PYGAME_HIDE_SUPPORT_PROMPT="1"))
    print(done.stdout, flush=True)
    return done.stdout, done.returncode


def fingerprint():
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in SAVES.glob("*")}


def main():
    names = sys.argv[1:] or sorted(path.name for path in HERE.glob("test_*.py"))
    names.sort(key=lambda name: name not in LONGEST)
    before, started = fingerprint(), time.time()
    with ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 2) - 2))) as pool:
        results = list(pool.map(start, [name for name in names if name not in ALONE]))
    results += [start(name) for name in names if name in ALONE]

    output = "\n".join(text for text, _ in results)
    passed, failed = (len(re.findall(f"^  {word}  ", output, re.MULTILINE)) for word in ("pass", "FAIL"))
    # A file that stopped before saying how it went
    crashed = sum("checks passed" not in text for text, _ in results)
    safe = fingerprint() == before
    print(f"{passed} tests passed, {failed} failed, {crashed} files crashed, in {time.time() - started:.0f}s")
    print("Your saves were not touched." if safe else "WARNING: the saves folder changed while the tests ran!")
    sys.exit(bool(failed or crashed or not safe))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--here"]:
        sys.exit(not run_file(sys.argv[2]))
    main()
