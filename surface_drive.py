# Asteroid Frontier RPG
# Surface driving: how the rover and your feet move. Nothing is drawn here.
#
# Metres and seconds. x is east, z is south, y is up. Heading 0 is north, and it turns clockwise.
# This is drive.js from the rover test drive, line for line, so it feels the same in both. It always moves in steps of
# STEP seconds. If you change a number here, change it there too: tests/test_surface.py compares them.

import math

STEP = 1 / 60

# ---- Magnets: the quick switch ----
MAGNETS = True             # False takes the magnets off every rover, on every world.

# ---- Things to tune: each world ----
# Psyche's real gravity is about .14, which would leave you in the air for minutes, so it borrows Luna's and adds
# magnets, which only hold on a metal world. Luna's and Mars's are their real gravity.
WORLDS = {
    "psyche": {"gravity": 1.6, "magnets": 5},
    "luna": {"gravity": 1.62, "magnets": 0},
    "mars": {"gravity": 3.71, "magnets": 0},
}
TUNE = {
    "grip": .9,            # Tyres on bare metal
    "power": 1,            # Times what the motors give
    "top": 1,              # Times what the power cells give
    "steer": 1,            # How sharply it turns
    "springs": 1,          # Stiffer above 1, softer below
    "load": 0,             # How full the cargo rack is, 0 to 1
}

# What the ground does: grip and magnets are times the usual, drag slows you.
GROUNDS = {
    "metal": {"grip": 1, "magnets": 1, "drag": 0},
    "dust": {"grip": .8, "magnets": .55, "drag": .12},
    "salt": {"grip": .32, "magnets": .3, "drag": 0},
}

MAGNET_REACH = .5          # How far off the ground the magnets still hold
DROOP, SQUASH = .1, .38    # How far the wheels hang down, and how far they push up before it's a thump
LEAN, SQUAT = .011, .013
REVERSE, BRAKES = 5, .85
BUMP = .3                  # How much of your speed a rock gives back
WALL = 1.15                # Steeper than this (1 is 45 degrees) is a wall
LOST = -14                 # Fallen this far below level ground: towed out
CARGO_WEIGHT = 130         # Kilos for each rack letter, full

WALK, RUN, HOP = 2.8, 5.5, 2.1

# What each letter of assets/rovers/*.csv weighs, in kilos
WEIGHTS = {"W": 45, "M": 70, "P": 90, "C": 60, "O": 25, "H": 40, "L": 15, "G": 55}


def tune_for(world):
    """Every number drive() needs on this world."""
    tune = dict(TUNE, **WORLDS[world])
    if not MAGNETS:
        tune["magnets"] = 0
    return tune


def clamp(value, low, high):
    return min(high, max(low, value))


class Rover:
    """What a rover's letters add up to, as ship.py does for a ship."""
    def __init__(self, rows, cell=.6):
        self.rows, self.cell = rows, cell
        self.wide, self.long = max(map(len, rows)), len(rows)
        count, self.wheels, seen = {}, [], set()
        self.mounts = []         # Where a gun can go: metres to the right of the middle, and ahead of it. Nothing fires yet
        self.mass = 0
        for j, row in enumerate(rows):
            for i, letter in enumerate(row):
                if letter not in WEIGHTS:
                    continue
                count[letter] = count.get(letter, 0) + 1
                self.mass += WEIGHTS[letter]
                if letter == "G":
                    self.mounts.append(((i + .5 - self.wide / 2) * cell, (self.long / 2 - j - .5) * cell))
                if letter != "W" or (i, j) in seen:
                    continue
                end = j          # Letters in a column are one wheel
                while end < self.long and i < len(rows[end]) and rows[end][i] == "W":
                    seen.add((i, end))
                    end += 1
                self.wheels.append(((i + .5 - self.wide / 2) * cell, (self.long / 2 - (j + end) / 2) * cell))
        fronts = [front for _, front in self.wheels]
        self.push = count.get("M", 0) * 2200                # Newtons
        self.top = 9 + count.get("P", 0) * 3.75             # Metres a second
        self.rack = count.get("O", 0) * CARGO_WEIGHT
        self.grip = .7 + len(self.wheels) * .05             # Times the tyres' own
        self.base = max(1.5, max(fronts) - min(fronts))
        self.track = max(1.2, max(side for side, _ in self.wheels) * 2)


class Moving:
    """Where a rover is, and how it's moving."""
    def __init__(self, x, z, heading, ground):
        self.heading = heading
        self.towed = 0
        self.safe = (x, z, heading)
        self.stop_at(x, z, heading, ground)

    def stop_at(self, x, z, heading, ground):
        self.x, self.y, self.z, self.heading = x, ground.high(x, z), z, heading
        self.vx = self.vy = self.vz = self.pitch = self.roll = self.pitching = self.rolling = self.turning = 0
        self.steer = self.speed = self.slip = self.air = self.thump = self.safely = 0
        self.kind, self.held = "metal", True


def drive(r, go, steer, release, rover, ground, tune, dt=STEP):
    """Move the rover one step. go and steer are -1 to 1. release lets the magnets go."""
    sin, cos = math.sin(r.heading), math.cos(r.heading)
    mass = rover.mass + rover.rack * tune["load"]
    # The ground under the wheels: how high, and how it slopes ahead (up is +) and to the right
    half, side = rover.base / 2, rover.track / 2
    fl, fr, bl, br = (ground.high(r.x + sin * f + cos * s, r.z - cos * f + sin * s)
                      for f, s in ((half, -side), (half, side), (-half, -side), (-half, side)))
    front, back, left, right = (fl + fr) / 2, (bl + br) / 2, (fl + bl) / 2, (fr + br) / 2
    under = (front + back) / 2
    high = r.y - under > 1.2
    ahead = 0 if high else (front - back) / (2 * half)
    across = 0 if high else (right - left) / (2 * side)
    # Too steep to be ground: it's a wall. You bump into it, and drop back off it
    steep = math.hypot(ahead, across)
    wall, hit = steep > WALL, 0
    if wall:
        nx, nz = (-ahead * sin - across * cos) / steep, (ahead * cos - across * sin) / steep
        into = r.vx * nx + r.vz * nz
        if into < 1.5:
            r.vx += nx * (1.5 - into)
            r.vz += nz * (1.5 - into)
        if into < -1.5:
            hit = -into
            r.vy *= .3
        ahead = across = 0
    size = math.sqrt(ahead * ahead + across * across + 1)
    n = ((-ahead * sin - across * cos) / size, 1 / size, (ahead * cos - across * sin) / size)
    r.kind = ground.kind(r.x, r.z)
    soil = GROUNDS[r.kind]

    def dot(v):
        return r.vx * v[0] + r.vy * v[1] + r.vz * v[2]

    def add(v, amount):
        r.vx += v[0] * amount
        r.vy += v[1] * amount
        r.vz += v[2] * amount

    # Springs, magnets and weight
    stiff, damp = 66 * tune["springs"], 5.7 * math.sqrt(tune["springs"])
    squash, push = -9 if wall else (under - r.y) * n[1], 0
    r.thump = hit
    if squash > SQUASH:
        into = dot(n)
        r.y += (squash - SQUASH) / n[1]
        squash = SQUASH
        if into < 0:
            add(n, -into)
            r.thump = -into
    if squash > -DROOP:
        push = max(0, stiff * (squash + DROOP) - damp * dot(n))
    touching, close = push > 0, clamp(1 + (squash + DROOP) / MAGNET_REACH, 0, 1)
    magnets = 0 if release else tune["magnets"] * soil["magnets"] * close
    r.held = magnets > .3
    add(n, (push - magnets) * dt)
    r.vy -= tune["gravity"] * dt
    r.air = 0 if touching else r.air + dt

    # Tyres: they can only give so much, shared between going, stopping and not sliding sideways
    tf = (sin * n[1], ahead / size, -cos * n[1])
    long = math.sqrt(tf[0] ** 2 + tf[1] ** 2 + tf[2] ** 2)
    tf = (tf[0] / long, tf[1] / long, tf[2] / long)
    ts = (tf[1] * n[2] - tf[2] * n[1], tf[2] * n[0] - tf[0] * n[2], tf[0] * n[1] - tf[1] * n[0])     # To the right
    vf, vs, top = dot(tf), dot(ts), rover.top * tune["top"]
    budget = min(push, 14) * tune["grip"] * rover.grip * soil["grip"]
    motors = rover.push * tune["power"] / mass
    if go > 0:
        along = 12 if vf < -.3 else motors * go * clamp((top - vf) / 2.5, 0, 1)
    elif go < 0:
        along = -budget * BRAKES * -go if vf > .4 else motors * go * clamp((REVERSE + vf) / 1.5, 0, 1)
    else:
        along = -vf * .16
    along -= vf * soil["drag"]
    aside = -vs * 12
    wanted = math.hypot(along, aside)
    sliding = touching and wanted > budget and abs(vs) > .6
    r.slip = clamp(max(abs(vs) / 4, .35 if wanted > budget and go else 0), 0, 1) if touching else 0
    if touching:
        share = budget * (.85 if sliding else 1) / wanted if wanted > budget else 1
        add(tf, along * share * dt)
        add(ts, aside * share * dt)
        # Parked on a slope, the brakes hold it
        if not go and abs(vf) < .25 and abs(vs) < .25 and tune["gravity"] * math.hypot(ahead, across) / size < budget:
            r.vx = r.vz = 0

    # Turning
    r.steer += clamp(steer - r.steer, -dt * 5, dt * 5)
    if touching:
        angle = r.steer * .62 * tune["steer"] / (1 + (vf / 11) ** 2)
        most = max(1.25 * budget / max(1, abs(vf)), .9 if release else .15)
        want = clamp(vf * math.tan(angle) / (rover.base * .8), -most, most)
        r.turning += (want - r.turning) * min(1, dt * 7)
    else:
        r.turning += r.steer * .5 * dt      # A little, from the wheels spinning
    r.heading += r.turning * dt

    # The body tips with the ground, and leans with what you do. In the air it slowly follows the way it's falling
    if touching:
        nose = math.atan(ahead) + clamp(along, -6, 6) * SQUAT
        tilt = math.atan(across) + clamp(vf * r.turning, -8, 8) * LEAN
    else:
        nose = clamp(math.atan(r.vy / max(4, math.hypot(r.vx, r.vz))) * .6, -.4, .4)
        tilt = r.roll * .6
    firm, calm = (90, 13) if touching else (3, 2.5)
    r.pitching += ((nose - r.pitch) * firm - r.pitching * calm) * dt
    r.rolling += ((tilt - r.roll) * firm - r.rolling * calm) * dt
    r.pitch = clamp(r.pitch + r.pitching * dt, -.9, .9)
    r.roll = clamp(r.roll + r.rolling * dt, -.9, .9)

    r.x += r.vx * dt
    r.y += r.vy * dt
    r.z += r.vz * dt
    for rock in ground.rocks_near(r.x, r.z):
        dx, dz = r.x - rock.x, r.z - rock.z
        far, room = math.hypot(dx, dz) or .01, rock.r + rover.track * .55
        if far > room or r.y > rock.top:
            continue
        nx, nz = dx / far, dz / far
        into = r.vx * nx + r.vz * nz
        r.x, r.z = rock.x + nx * room, rock.z + nz * room
        if into < 0:
            r.vx -= nx * into * (1 + BUMP)
            r.vz -= nz * into * (1 + BUMP)
            r.thump = max(r.thump, -into)
    r.speed = vf

    # Where to be towed back to, if you fall down the crack
    r.safely = r.safely + dt if touching and math.hypot(ahead, across) < .25 and ground.level(r.x, r.z) else 0
    if r.safely > .5:
        r.safe, r.safely = (r.x, r.z, r.heading), 0
    r.towed = max(0, r.towed - dt)
    if r.y < LOST or not math.isfinite(r.x + r.y + r.z):
        r.stop_at(*r.safe, ground)
        r.towed = 4


class Feet:
    """Somebody on foot."""
    def __init__(self, x, z, ground):
        self.x, self.y, self.z = x, ground.high(x, z), z
        self.vx = self.vy = self.vz = 0


def step(p, x, z, run, hop, ground, blocked, tune, dt=STEP):
    """Walk one step. x and z are which way, -1 to 1. blocked(x, z) says where buildings are."""
    under = ground.high(p.x, p.z)
    standing = p.y <= under + .04
    pace, quick = RUN if run else WALK, 9 if standing else 1.2
    p.vx += (x * pace - p.vx) * min(1, quick * dt)
    p.vz += (z * pace - p.vz) * min(1, quick * dt)
    if standing and hop:
        p.vy = HOP
    else:
        p.vy -= tune["gravity"] * dt
    nx, nz = p.x + p.vx * dt, p.z + p.vz * dt
    ahead = ground.high(nx, nz)
    if ahead - max(p.y, under) > .09 * max(1, pace / 3) or ahead < LOST / 2 or blocked(nx, nz):
        p.vx = p.vz = 0
    else:
        p.x, p.z = nx, nz
    for rock in ground.rocks_near(p.x, p.z):
        dx, dz = p.x - rock.x, p.z - rock.z
        far, room = math.hypot(dx, dz) or .01, rock.r + .35
        if far < room and p.y < rock.top:
            p.x, p.z = rock.x + dx / far * room, rock.z + dz / far * room
    p.y += p.vy * dt
    floor = ground.high(p.x, p.z)
    if p.y <= floor or (standing and p.vy <= 0 and p.y - floor < .12):
        p.y, p.vy = floor, max(0, p.vy)
