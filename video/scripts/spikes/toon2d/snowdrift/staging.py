"""What happens on screen while each line of the Snowdrift case is spoken (spike, ADR 0029).

A case fact shown on screen comes from the pack or the owner's case notes. The snowman and the biscuit
are decoration and state no fact. A gag must not hint at an answer before
its puzzle: nobody holds one of the five objects in the introduction, and no room or suspect is singled out.
"""

from dataclasses import dataclass, field

SEARCH_S = 10.0
FOUND_S = 1.5
SNOW = {"fx": "snow", "z": 3.0, "n": 170, "size": 7}
LAMPS = (-130, 520, 1170)
TABLE_X, TABLE_Y = 830, 1470  # dining car: the table and its top
SNOWMAN_X = 556  # behind the window beside the grid card, seen from the puzzle camera
BOUNDS = [
    -504,
    -378,
    2424,
    2298,
]  # the train sets are painted this wide, more than the portrait sets

# toon2d cast made by the character generator: the detective's spec in scripts/figgen/specs/ and one
# spec per suspect beside this file. The extra pieces are the features named in the case notes.
CAST = {
    "detective": {"type": "fg-auburn-curls-gen"},
    "Conductor": {
        "type": "fg-snowdrift-conductor",
        "hat": "peaked",
        "accent": "#e6c25a",
        "parts": ["fg_coat", "watch_chain"],
    },
    "Cook": {
        "type": "fg-snowdrift-cook",
        "hat": "toque",
        "hair": "fg_short",
        "parts": ["fg_dress", "floured_apron"],
    },
    "Violinist": {"type": "fg-snowdrift-violinist"},
    "Colonel": {"type": "fg-snowdrift-colonel", "overlay": ["medals"]},
    "Porter": {"type": "fg-snowdrift-porter", "hair": "fg_curly_pillbox"},
}


def actor(role: str, x: float, y: float = 1740, **fields) -> dict:
    entry = {"id": role.lower(), "x": x, "y": y, "scale": 1.0, "expr": "neutral", "pose": "stand"}
    return {**entry, **CAST[role], **fields}


@dataclass(frozen=True)
class Line:
    """One spoken line: where its words are in the script and when each starts."""

    first: int
    slots: list[dict]

    @property
    def start(self) -> float:
        return self.slots[0]["start"]

    @property
    def end(self) -> float:
        return self.slots[-1]["end"]

    def word(self, text: str) -> int:
        """The script index of the first word that starts with `text`."""
        for i, slot in enumerate(self.slots):
            if slot["word"].lower().startswith(text.lower()):
                return self.first + i
        raise ValueError(f"no word {text!r} in: {' '.join(slot['word'] for slot in self.slots)}")

    def at(self, text: str) -> float:
        return self.slots[self.word(text) - self.first]["start"]


@dataclass
class Scene:
    """A storyboard scene under construction. Times are seconds of the video."""

    name: str
    start_word: int
    set_name: str
    mood: str
    timings: list[dict]
    set_args: dict = field(default_factory=dict)
    cast: list[dict] = field(default_factory=list)
    keys: list[dict] = field(default_factory=list)
    acts: list[dict] = field(default_factory=list)
    live: list[dict] = field(default_factory=list)
    shakes: list[dict] = field(default_factory=list)
    cues: list[tuple[float, str]] = field(default_factory=list)

    def act(self, at: float, who: str, **change) -> None:
        """A change of an actor at a time. The engine counts from words, so it becomes word plus delay."""
        word = max((i for i, slot in enumerate(self.timings) if slot["start"] <= at), default=0)
        delay = round(at - self.timings[word]["start"], 3)
        self.acts.append({"w": word, "delay": max(0.0, delay), "who": who.lower(), **change})

    def says(self, line: Line, who: str = "detective") -> None:
        self.act(line.start, who, talk=True)
        self.act(line.end, who, talk=False)

    def look(self, word: int, frame) -> None:
        self.keys.append({"w": word, "frame": frame})

    def fx(self, name: str, **settings) -> None:
        self.live.append({"fx": name, **settings})

    def sound(self, at: float, name: str) -> None:
        self.cues.append((round(at, 3), name))

    def impact(self, at: float, amp: float = 14) -> None:
        self.shakes.append({"at": round(at, 3), "amp": amp})

    def carriage(self, **lamp) -> None:
        self.live.append(dict(SNOW))
        for x in LAMPS:
            self.fx("lamp", z=1.05, x=x, **lamp)

    def data(self, **extra) -> dict:
        return {
            "id": self.name,
            "start_word": self.start_word,
            "set": self.set_name,
            "set_args": self.set_args,
            "mood": self.mood,
            "bloom": 0.15,
            "bounds": BOUNDS,
            "cast": self.cast,
            "keys": self.keys,
            "acts": self.acts,
            "live": self.live,
            "shakes": self.shakes,
            **extra,
        }


def opening(lines: list[Line], timings: list[dict]) -> list[Scene]:
    question, promise, persona, contract, clues = lines

    # The train from outside. Every lamp goes out at once after the question, so no car is singled out.
    train = Scene("train", question.first, "snow_train", "night", timings)
    dark = [question.end - 0.1, promise.start - 0.1]
    train.fx("snow", z=8.0, n=160, size=4)
    train.fx("train_windows", z=0.99, off=[dark])
    train.fx("snow", z=0.8, n=110, size=8, speed=190, slant=-120, seed=4)
    train.look(question.first, [540, 1010, 1000])
    train.look(question.word("dead"), [540, 1040, 760])
    train.sound(0.0, "wind")
    train.sound(dark[0], "hit")
    train.impact(dark[0], 12)

    # Inside: a looming shadow, and then the one who cast it.
    lounge = Scene("lounge", promise.first, "train_car", "night", timings, {"room": "lounge"})
    arrive = promise.start + 2.1
    heap, fib = persona.at("snow"), persona.at("fib")
    lounge.cast = [actor("detective", -560, face=0.4, dir=1, offcam=True, hold="magnifier")]
    lounge.carriage(kick=dark[1])
    lounge.fx("wall_shadow", z=1.1, at=promise.start - 0.3, until=arrive - 0.35, x0=1150, x1=330)
    lounge.act(promise.start + 0.7, "detective", x=430, dur=1.4)
    lounge.act(arrive, "detective", offcam=False, expr="smug")
    lounge.sound(promise.start + 0.1, "creak")
    lounge.says(promise)
    lounge.look(promise.first, [540, 1320, 1000])
    lounge.look(promise.word("you'll"), [520, 1400, 800])

    lounge.says(persona)
    lounge.fx("glow", z=0.96, x=430, y=1420, r=520, at=arrive - 0.8)
    lounge.look(persona.first, [430, 1470, 660])
    lounge.act(persona.start, "detective", pose="hips", expr="happy", hold="")
    lounge.fx("snow_heap", z=0.965, x=430, y=1300, at=heap, until=fib - 0.15)
    lounge.fx("puff", z=0.96, x=430, y=1290, at=heap, r=190, col="#eef4ff")
    lounge.act(heap, "detective", expr="shocked", pose="shrug")
    lounge.act(heap + 0.6, "detective", expr="deadpan")
    lounge.sound(heap, "flump")
    lounge.impact(heap, 10)
    lounge.act(fib, "detective", pose="point", expr="angry", hop=36)
    lounge.sound(fib, "thud")
    lounge.look(persona.word("fib"), [430, 1410, 640])

    items = {"Ten": "10 puzzles", "answer": "the answer"}
    lounge.says(contract)
    lounge.act(contract.start, "detective", pose="point", expr="happy")
    lounge.fx(
        "notice",
        z=1.02,
        x=880,
        y=1130,
        w=460,
        at=contract.start - 0.35,
        lines=[[contract.at(word), text] for word, text in items.items()],
    )
    lounge.sound(contract.start - 0.35, "whoosh")
    for word in items:
        lounge.sound(contract.at(word), "tick")
        lounge.act(contract.at(word), "detective", hop=16)
    lounge.look(contract.first, [720, 1380, 860])

    lounge.says(clues)
    lounge.act(clues.start, "detective", pose="hold", expr="sly", hold="magnifier")
    lounge.fx("lens_eye", z=0.95, x=450, y=1370, at=clues.at("will"))
    lounge.sound(clues.at("will"), "pop")
    lounge.look(clues.word("clue"), [620, 1400, 800])
    return [train, lounge]


def suspects(lines: list[Line], timings: list[dict]) -> list[Scene]:
    names, cars, objects = lines

    # Each does something of their own until "not one of them looks guilty" catches all five.
    lineup = Scene("suspects", names.first, "train_car", "interior", timings, {"room": "lounge"})
    lineup.carriage()
    places = {"Conductor": 30, "Cook": 265, "Violinist": 500, "Colonel": 815, "Porter": 1050}
    idle = {
        "Conductor": {"pose": "think", "expr": "deadpan", "look": [0.8, 0.6]},
        "Cook": {"pose": "wave", "expr": "happy"},
        "Violinist": {"pose": "stand", "hold": "violin_case", "expr": "sad"},
        "Colonel": {"pose": "arms_crossed", "expr": "angry"},
        "Porter": {"pose": "cheer", "expr": "happy"},
    }
    caught = names.at("Not")
    for name, x in places.items():
        lineup.cast.append(actor(name, x, 1690, face=0.35 if x < 600 else -0.35))
        lineup.act(names.at(name), name, **idle[name], y=1740, dur=0.25, hop=70)
        lineup.sound(names.at(name), "pop")
        # All five react alike, so no face gives the answer away.
        lineup.act(caught, name, pose="stand", expr="scared", face=0.0, look=[0, 0], hop=34)
        lineup.act(names.at("guilty"), name, expr="happy")
    lineup.fx("prop", z=0.98, prop="luggage_cart", x=1270, y=1735)
    lineup.sound(caught, "thud")
    lineup.impact(caught, 9)
    lineup.look(names.first, [540, 1420, 880])
    lineup.look(names.word("Not"), [540, 1430, 760])

    outside = Scene("cars", cars.first, "snow_train", "night", timings)
    outside.fx("snow", z=8.0, n=160, size=4)
    outside.fx("train_windows", z=0.99)
    outside.fx("snow", z=0.8, n=90, size=8, speed=150, slant=-90, seed=4)
    for i, word in enumerate(("Engine", "Dining", "Lounge", "Sleeper", "Baggage")):
        label = "ENGINE CAB" if i == 0 else f"{word.upper()} CAR"
        y = 850 if i % 2 else 780
        outside.fx("sign", z=0.98, x=-144 + i * 335, y=y, at=cars.at(word), text=label, size=36)
        outside.sound(cars.at(word), "pop")
    outside.look(cars.first, [540, 1010, 1000])
    outside.look(cars.word("Dining"), [540, 1000, 1010])

    # The five objects land side by side, with nobody near them.
    table = Scene("objects", objects.first, "train_car", "golden", timings, {"room": "objects"})
    table.carriage()
    names_of = {
        "Lantern": "lantern",
        "Scarf": "scarf",
        "Poker": "poker",
        "Cane": "cane",
        "Tea": "tea_tray",
    }
    for i, (word, name) in enumerate(names_of.items()):
        at = objects.at(word)
        table.fx(
            "prop",
            z=0.98,
            prop=name,
            x=60 + i * 240,
            y=1500,
            s=1.05,
            at=at - 0.15,
            label=name.replace("_", " ").upper(),
            label_dy=90,
        )
        table.sound(at + 0.07, "clink" if name in ("lantern", "poker", "tea_tray") else "thud")
        table.impact(at + 0.07, 5)
    table.look(objects.first, [540, 1380, 820])
    table.look(objects.word("Lantern"), [540, 1400, 760])
    return [lineup, outside, table]


def dining_search(
    intro: Line, prompts: list[tuple[str, Line]], timings: list[dict]
) -> tuple[Scene, list[dict]]:
    """Puzzle 1 beside its grid: she snoops at the table while a snowman outside comes closer."""
    scene = Scene("puzzle1", intro.first, "train_car", "interior", timings, {"room": "dining"})
    scene.carriage()
    scene.cast = [actor("detective", -420, face=0.4, offcam=True)]
    scene.act(intro.start, "detective", x=390, dur=1.5)
    scene.act(intro.start + 1.55, "detective", offcam=False, expr="happy", pose="hips")
    scene.says(intro)
    scene.look(intro.first, [540, 1360, 1000])
    found, places = [], {"DECANTER": 690, "NAPKIN": 780, "PLATE": 1010}
    for word, line in prompts:
        at = round(line.end + SEARCH_S, 3)
        found.append({"word": word, "at": at})
        scene.says(line)
        scene.act(line.start, "detective", pose="point", expr="neutral")
        scene.act(line.end + 0.5, "detective", pose="think", look=[0.8, -0.3])
        scene.look(line.first, [540, 1360, 960 if word == "NAPKIN" else 1000])
        # The answer turns up on the table only when the grid shows it.
        scene.fx(
            "prop", z=0.985, prop=word.lower(), x=places[word], y=TABLE_Y + 6, at=at, entry="pop"
        )
        scene.act(at, "detective", pose="cheer", expr="happy", hop=44)
        scene.act(at + 1.0, "detective", pose="hips", expr="happy", look=[0, 0])

    one, two, three = (line.end for _, line in prompts)
    scene.act(one + 4, "detective", look=[-0.9, 0.2], expr="deadpan")
    scene.act(one + 7.5, "detective", look=[0.9, 0.4], pose="shrug")
    scene.act(one + 9.5, "detective", pose="think", expr="neutral")

    # A silver dome lifts by itself: one biscuit, then no biscuit.
    scene.fx("prop", z=0.984, prop="biscuit", x=905, y=TABLE_Y + 8, until=two + 6.2)
    scene.fx("prop", z=0.983, prop="cloche", x=905, y=TABLE_Y + 8, lift=[two + 3, two + 6.8])
    scene.sound(two + 3, "clink")
    scene.act(two + 3, "detective", expr="shocked", pose="stand", hop=20)
    scene.act(two + 4.6, "detective", x=640, dur=0.9)
    scene.act(two + 6.2, "detective", expr="sly", pose="hold", hold="biscuit")
    scene.sound(two + 6.2, "pop")
    scene.sound(two + 7.05, "clink")
    scene.act(two + 7.2, "detective", x=390, dur=0.9)
    scene.act(two + 8.4, "detective", expr="happy", pose="hips", hold="", dir=1)

    # The snowman is far off, then nearer each time she looks away, then at the glass.
    steps = [(0.0, 0.28, 1136), (one + 6, 0.5, 1155), (two + 9, 0.8, 1185), (three + 5, 1.25, 1250)]
    ends = [step[0] for step in steps[1:]] + [1e4]
    for (begin, size, y), end in zip(steps, ends, strict=True):
        extra = {"at": begin, "entry": "pop"} if begin else {}
        scene.fx("prop", z=2.0, prop="snowman", x=SNOWMAN_X, y=y, s=size, until=end, **extra)
    scene.sound(three + 5, "squeak")
    scene.sound(three + 5.4, "squeak")
    scene.act(three + 5.8, "detective", expr="shocked", pose="shrug", look=[0.9, -0.6], hop=60)
    scene.sound(three + 5.8, "thud")
    scene.act(three + 8, "detective", expr="happy", pose="wave", look=[0.9, -0.6])
    return scene, found


def dining_evidence(line: Line, timings: list[dict]) -> Scene:
    """The proof, acted: flour on the cloth, and the Cook (flour on the sleeves) behind the table."""
    scene = Scene("evidence1", line.first, "train_car", "golden", timings, {"room": "dining"})
    scene.carriage()
    prints, proof, cook = line.at("there's"), line.at("proof"), line.at("Cook")
    scene.cast = [
        actor("detective", 330, face=0.5, pose="hold", hold="magnifier", expr="sly"),
        actor("Cook", TABLE_X + 90, 2120, z=1.02, face=-0.3, offcam=True, shadow=False),
    ]
    for word, x in (("decanter", 640), ("napkin", 735)):
        scene.fx("prop", z=0.985, prop=word, x=x, y=TABLE_Y + 6)
    scene.act(line.start + 0.1, "detective", x=470, dur=0.9)
    scene.says(line)
    scene.fx("hand_prints", z=0.984, at=prints, x=690, y=TABLE_Y + 120, step=0.22)
    for i in range(4):
        scene.sound(prints + i * 0.22, "tick")
    scene.act(proof, "detective", expr="shocked", pose="hold")
    scene.act(cook, "Cook", y=1700, dur=0.3, pose="cheer", expr="shocked", offcam=False)
    scene.fx("puff", z=0.99, x=TABLE_X + 90, y=1400, at=cook, r=260, n=22)
    scene.sound(cook, "flump")
    scene.impact(cook, 12)
    scene.act(cook + 0.15, "detective", pose="point", expr="smug", hold="", hop=30)
    scene.act(cook + 1.1, "Cook", pose="shrug", expr="happy")
    scene.look(line.first, [600, 1420, 860])
    scene.look(line.word("there's"), [760, 1500, 640])
    scene.look(line.word("The"), [690, 1370, 820])
    return scene
