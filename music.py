# Asteroid Frontier RPG
# Music: somebody on a stage sings, and you hear them while you're in the same place.
#
# Who sings is in assets/dialogues/npcs.json: "song", and "song_while_talking" for when you talk to them.
# The band is there too: "plays_along". They move with the music, and their sound is in the singer's files.
# The files are in assets/sounds. Both of one singer's files are the same length, so the band never loses its place.
#
# VR plays the sound itself, from where the singer stands. It reads "now", which works without any sound device.

import math
import os
import struct

import pygame

from game_structure import GameState

# ---- Things to tune ----
VOLUME = .8                # How loud a song is, from 0 to 1.
NEAR, FAR = 96, 720        # In pixels: full volume this close to the singer, and quietest this far away.
QUIETEST = .3              # The part of the volume you still hear across the room.
FADE_MS = 600              # How long the song takes to fade when you leave.

FOLDER = os.path.join("assets", "sounds")


class Music:
    def __init__(self, game):
        self.game = game
        self.now = None        # Or {"track": file, "who": npc id, "time": seconds into it, "volume": 0 to 1,
                               # "bpm": beats a minute, "first_beat": seconds}
        self.playing = None    # The file the speakers are playing
        self.lengths = {}

    def singer(self):
        """Whoever sings here, or None."""
        if self.game.game_state in (GameState.MAIN_MENU, GameState.SPACE_TRAVEL):
            return None
        return next((person for person in self.game.floors.everybody() if getattr(person, "song", None)), None)

    def update(self, dt):
        singer = self.singer()
        if not singer:
            self.now = None
            self.stop()
            return
        talks = self.game.dialogue_manager
        talking = talks.is_dialogue_active() and talks.current_npc is singer
        singer.singing = not talking
        for person in self.game.floors.everybody():     # The band plays on, whoever is talking
            if getattr(person, "plays_along", False):
                person.singing = True
        track = singer.song_while_talking if talking and singer.song_while_talking else singer.song
        if not self.now or self.now["who"] != singer.id:
            self.now = {"track": track, "who": singer.id, "time": 0, "volume": VOLUME,
                        "bpm": singer.song_bpm, "first_beat": singer.song_first_beat}
        length = self.length(track)
        self.now["time"] = (self.now["time"] + dt) % length if length else self.now["time"] + dt
        self.now["track"] = track
        self.play(singer)

    def loudness(self, singer):
        """Louder as you walk up to the singer."""
        distance = math.dist(singer.rect.center, self.game.player.rect.center)
        far = min(1, max(0, (distance - NEAR) / (FAR - NEAR)))
        return self.now["volume"] * (1 - far * (1 - QUIETEST))

    # ---- The speakers. The game goes on without them if there's no sound device or no file. ----

    def length(self, track):
        """How long an Ogg Vorbis file is, in seconds, read without decoding it. 0 if it can't be read."""
        if track not in self.lengths:
            try:
                with open(os.path.join(FOLDER, track), "rb") as file:
                    data = file.read()
                rate, = struct.unpack_from("<I", data, data.index(b"\x01vorbis") + 12)
                samples, = struct.unpack_from("<q", data, data.rindex(b"OggS") + 6)     # Where the last page ends
                self.lengths[track] = samples / rate
            except (OSError, ValueError, struct.error, ZeroDivisionError):
                self.lengths[track] = 0
        return self.lengths[track]

    def play(self, singer):
        track = self.now["track"]
        try:
            if self.playing != track:
                self.playing = track       # Set first, so a missing file is only tried once
                pygame.mixer.music.load(os.path.join(FOLDER, track))
                pygame.mixer.music.play(-1, start=self.now["time"])
            pygame.mixer.music.set_volume(self.loudness(singer))
        except (pygame.error, OSError, NotImplementedError):
            pass

    def stop(self):
        if self.playing:
            self.playing = None
            try:
                pygame.mixer.music.fadeout(FADE_MS)
            except (pygame.error, NotImplementedError):
                pass
