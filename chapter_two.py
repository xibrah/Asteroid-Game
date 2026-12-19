# Asteroid Frontier RPG
# Chapter two: New_Droid meets the first people who can tell them what they are.
#
# A scene is a conversation that happens once, when the story is ready for it.
# When nobody has a scene for you, people go back to their everyday lines in npcs.json.
# Every word, and the order things happen in, is in assets/dialogues/chapter_two.json.
#
# What has happened so far is kept in the dialogue manager's game_flags, and is saved.

import json
import os

from dialogue_quest_system import DialogueTree


class ChapterTwo:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "dialogues", "chapter_two.json"), encoding="utf-8") as file:
            self.scenes = json.load(file)["scenes"]      # In story order.

    def happened(self, flag):
        return self.game.dialogue_manager.game_flags.get(flag, False)

    def next_scene(self):
        """The first scene that hasn't happened yet, or None."""
        for scene in self.scenes:
            if not self.happened(scene["done"]):
                return scene
        return None

    def goal(self):
        """Who to talk to next. Empty if you need a working ship to reach them."""
        scene = self.next_scene()
        if not scene or (scene["needs_ship"] and not self.game.awakening.ship_flies()):
            return ""
        return scene["goal"]

    def conversation(self, npc):
        """This person's scene, if it's their turn. Otherwise None."""
        # You have met anybody whose scene is over, even after the map reloads them
        for scene in self.scenes:
            if scene["who"] == npc.name and self.happened(scene["done"]):
                npc.met_player = True

        scene = self.next_scene()
        if not scene or scene["who"] != npc.name:
            return None
        tree = DialogueTree(npc.name)
        for node_id, node in scene["nodes"].items():
            flags = {"set_flag": node["remember"]} if "remember" in node else {}
            tree.add_node(node_id, node["text"], node["answers"], flags)
        return tree
