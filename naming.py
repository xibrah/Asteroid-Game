# Asteroid Frontier RPG
# Your name. You wake up as New_Droid, and whoever first needs something to write down asks what to call you:
# Gus, for the claim form, or CV, for a byline. You write one, take one of three suggestions, or keep what you have.
# Blank is an answer too. Gus will change it later, any time.
#
# The words and the names to suggest are in assets/data/names.json. Lines elsewhere can have {you} in them: call
# with_name(). A line for when you have a name goes beside the usual one, with _named after its key: call pick().
#
# While you're writing, this file holds the text. The 3D client sends it all at once: see tell() and hear().

import json
import os
import random
import unicodedata

import pygame

DATA = os.path.join("assets", "data", "names.json")
MARKS = " '-_."
WRITE, WRITTEN = "name:write", "name:written"


class Naming:
    def __init__(self, game):
        self.game = game
        with open(DATA, encoding="utf-8") as file:
            self.words = json.load(file)
        self.load(None)

    # ---- What it is ----

    def chosen(self):
        """Have you picked one yourself? New_Droid is only what you woke up with."""
        return self.name not in ("", self.words["maker"])

    def clean(self, text):
        """What can be shown of this anywhere: Latin letters, digits and MARKS, not too long, and starting with a letter or digit."""
        text = "".join(one for one in unicodedata.normalize("NFC", text)
                       if one in MARKS or ord(one) < 0x180 and (one.isalpha() or one.isdecimal()))
        while text and not text[0].isalnum():
            text = text[1:]
        while "  " in text:
            text = text.replace("  ", " ")
        return text[:self.words["most_letters"]]

    def take(self, name):
        self.name = self.clean(name).strip()

    def with_name(self, text, name=None):
        """Not str.format: these lines may have other {words} in them still to fill in."""
        return text.replace("{you}", name or self.name)

    def pick(self, words, key):
        """The line for somebody with a name, if you have one and there is one. Otherwise the usual one."""
        return words[key + "_named"] if self.name and key + "_named" in words else words[key]

    # ---- Choosing ----

    def answers(self):
        """The ways to get a new one, for whoever is asking. Needs offer() for the same talk."""
        words = self.words["asking"]
        return [(words["write"], WRITE), (words["suggest"], "name:0")]

    def offer(self, tree, who, back, text, answers, then=None, flags=None):
        """Add the writing and the suggestions to a talk. who: whose words in names.json. back: the node that asked.
        text and answers are what's said once you've chosen, {you} and all, and then() is called."""
        words, said = self.words["asking"], self.words["asking"][who]

        def settle(node, name):
            def choose():
                self.take(name)
                if then:
                    then()
            actions = {"call": choose}
            if flags:
                actions["set_flag"] = flags
            tree.add_node(node, self.with_name(text, name), answers, actions)

        def write(typed):
            name = self.clean(typed)
            tree.add_node(WRITE, f'{said["write"]}  "{name}"',
                          [(words["done"], WRITTEN if name.strip() else WRITE), (words["back"], back)])
            tree.typed, tree.write = name, write
            settle(WRITTEN, name.strip())

        write("")
        neighbours = {person["name"] for person in self.game.residents.people}
        names = [name for name in self.words["pool"] if name not in neighbours and name != self.name]
        random.shuffle(names)
        threes = [names[i:i + 3] for i in range(0, len(names) - 2, 3)]
        for n, three in enumerate(threes):
            line = said["suggest"][n % len(said["suggest"])]
            more = [(words["more"], f"name:{(n + 1) % len(threes)}"), (words["write"], WRITE), (words["back"], back)]
            tree.add_node(f"name:{n}", line.format(a=three[0], b=three[1], c=three[2]),
                          [(f"{name}.", f"name:is:{name}") for name in three] + more)
            for name in three:
                settle(f"name:is:{name}", name)

    def add_to(self, npc, tree):
        """Everyday talk: Gus can change the form, and some people notice you have a name now."""
        start, words = tree.get_node("start"), self.words["change"]
        line = self.words["notices"].get(npc.id)
        if line and self.chosen() and npc.id not in self.noticed:
            self.noticed.append(npc.id)
            start.text = self.with_name(line)
        if npc.id == "gus" and self.game.scenes.happened("gus_offered_claim"):
            start.responses.insert(-1, (words["ask"], "name"))
            tree.add_node("name", self.with_name(words["named" if self.name else "blank"]),
                          self.answers() + [(words["keep"], None)])
            self.offer(tree, "gus", "name", words["done"], [(words["thanks"], None)])

    # ---- Writing it ----

    def tree(self):
        """The talk you're writing your name in, or None."""
        talk = self.game.dialogue_manager
        if talk.active_dialogue and getattr(talk, "dialogue_tree", None) and \
                talk.active_dialogue is talk.dialogue_tree.get_node(WRITE):
            return talk.dialogue_tree
        return None

    def put(self, text):
        """This is the name so far."""
        tree = self.tree()
        if self.clean(text) != tree.typed:
            tree.write(text)
            self.game.dialogue_manager.active_dialogue = tree.get_node(WRITE)

    def key(self, event):
        """A key was pressed. Returns True if it went into the name: then it does nothing else."""
        tree = self.tree()
        if not tree or pygame.K_F1 <= event.key <= pygame.K_F12:
            return False
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.game.dialogue_manager.choose_response(0)
        elif event.key == pygame.K_ESCAPE:
            self.game.dialogue_manager.choose_response(1)
        elif event.key == pygame.K_BACKSPACE:
            self.put(tree.typed[:-1])
        else:
            self.put(tree.typed + event.unicode)
        return True

    def tell(self):
        """For the 3D client: the name so far and how long it can be, or None when you aren't writing one."""
        tree = self.tree()
        return {"text": tree.typed, "max": self.words["most_letters"]} if tree else None

    def hear(self, message):
        """{"name": "the whole name so far"}. Returns False if it made no sense, or you aren't writing one."""
        if not self.tree() or not isinstance(message.get("name"), str):
            return False
        self.put(message["name"][:200])
        return True

    # ---- Saving ----

    def save(self):
        return {"name": self.name, "noticed": self.noticed}

    def load(self, data, flags=None):
        """Older saves signed the form with New_Droid, or left it blank."""
        data = data or {"name": self.words["maker"] if (flags or {}).get("signed_new_droid") else ""}
        self.take(data["name"])                 # Blank, or none yet: ""
        self.noticed = list(data.get("noticed", []))      # Who has said something about it
