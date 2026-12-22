"""Puzzles 2 to 10 and the closing scene, acted (spike, ADR 0029). Puzzle 1 is in staging.py.

Spoiler rules of render_plan.md hold: an object of a grid word appears only when the grid shows it,
no suspect holds one of the five items before the evidence line that proves it, and the Violinist
and the Porter never hold one. The gags state no case fact.
"""

from staging import SEARCH_S, TABLE_X, TABLE_Y, Line, Scene, actor

ROOMS = {2: "dining", 3: "lounge", 4: "sleeper", 5: "lounge", 6: "lounge", 7: "engine",
         8: "dining", 9: "baggage", 10: "engine"}  # fmt: skip
FLOOR = 1740
TABLETOP = TABLE_Y + 6
# Where each found word turns up: word -> (prop, x, y, size). A word with no object is acted.
# The grid panel covers the stage right of about x 900.
FINDS = {
    "FLUE": ("flue", 590, 1452, 1.0),
    "KINDLING": ("kindling", 730, TABLETOP, 1.2),
    "SHOVEL": ("shovel", 860, TABLETOP, 1.1),
    "BRACKET": ("bracket", 660, 1250, 1.2),
    "GASLIGHT": ("gaslight", 850, 1240, 1.2),
    "LAMPLIGHT": ("lamplight", 900, FLOOR, 1.1),
    "FLANNEL": ("flannel", 590, FLOOR, 1.4),
    "GLOVES": ("gloves", 730, FLOOR, 1.4),
    "SCARF": ("scarf", 860, FLOOR, 1.1),
    "BUGLE": ("bugle", 690, 1600, 1.3),
    "CANE": ("cane", 870, FLOOR, 1.3),
    "IRONWORK": ("ironwork", 850, FLOOR, 1.2),
    "BRAKE": ("brake", 580, FLOOR, 1.2),
    "COUPLING": ("coupling", 720, FLOOR, 1.2),
    "PISTON": ("piston", 870, FLOOR, 1.1),
    "CRUMPET": ("crumpet", 600, TABLETOP, 1.2),
    "SANDWICH": ("sandwich", 740, TABLETOP, 1.2),
    "SAUCER": ("saucer", 870, TABLETOP, 1.1),
    "BUNDLE": ("bundle", 580, FLOOR, 1.1),
    "CRATE": ("crate", 725, FLOOR, 1.1),
    "HOLDALL": ("holdall", 870, FLOOR, 1.0),
    "FLAG": ("flag", 580, FLOOR, 1.3),
    "PUNCH": ("punch", 720, 1600, 1.3),
    "SEMAPHORE": ("semaphore", 870, FLOOR, 1.0),
}
HOME = 320  # where the detective starts her search, left of everything she can find
WANDER = (470, 180, 430, 250, 500, 200)


def _wander(scene: Scene, number: int, prompts: list[tuple[str, Line]]) -> None:
    """While each timer runs she moves, peers, ponders and gives up for a moment."""
    for index, (_word, line) in enumerate(prompts):
        here, there = WANDER[(number + index * 2) % 6], WANDER[(number + index * 2 + 1) % 6]
        start = line.end
        scene.act(line.start, "detective", pose="point", expr="neutral", hold="", look=[0.8, 0])
        scene.act(start + 0.3, "detective", x=here, dur=1.3)
        scene.act(
            start + 1.7, "detective", pose="hold", hold="magnifier", expr="sly", look=[0.6, 0.5]
        )
        scene.act(start + 3.6, "detective", x=there, dur=1.4, hold="", look=[0, 0])
        scene.act(start + 5.1, "detective", pose="think", expr="sly", look=[0.7, -0.5])
        pose = ("shrug", "hips", "arms_crossed")[(number + index) % 3]
        scene.act(start + 7.4, "detective", pose=pose, expr="deadpan", look=[-0.8, 0.1])
        scene.act(start + 8.8, "detective", pose="hold", expr="shocked", hop=26, look=[0.9, 0.2])


def _find(scene: Scene, word: str, at: float) -> None:
    if word in FINDS:
        prop, x, y, size = FINDS[word]
        scene.fx("prop", z=0.985, prop=prop, x=x, y=y, s=size, at=at, entry="pop")
        scene.fx("puff", z=0.99, x=x, y=y - 90, at=at, r=130, n=10, sparks=True)
    scene.act(at, "detective", pose="cheer", expr="happy", hop=50, look=[0, 0], hold="")
    scene.act(at + 1.0, "detective", pose="hips", expr="happy")


def _puffs(scene: Scene, at: float, x: float, y: float, colour: str, sound: str = "flump") -> None:
    scene.fx("puff", z=0.99, x=x, y=y, at=at, r=230, n=20, col=colour)
    scene.sound(at, sound)
    scene.impact(at, 8)


def _antic(scene: Scene, number: int, prompts: list[tuple[str, Line]]) -> None:
    """One piece of business of its own for each car."""
    one, two, three = (line.end for _, line in prompts)
    if number == 2:  # the stove spits, and she jumps back
        scene.fx("prop", z=0.983, prop="stove", x=590, y=1726, s=1.0)
        _puffs(scene, two + 4.0, 590, 1560, "#5a5060")
        scene.act(two + 4.0, "detective", pose="shrug", expr="shocked", hop=70)
    elif number == 3:  # every lamp goes out and comes back
        for lamp in scene.live:
            if lamp["fx"] == "lamp":
                lamp["off"] = [[two + 3.0, two + 4.6]]
        scene.sound(two + 3.0, "creak")
        scene.act(two + 3.0, "detective", pose="hold", expr="scared", hop=36)
    elif number == 4:  # a sleepy snow lump lands on her
        scene.fx("snow_heap", z=0.99, x=HOME + 100, y=1330, at=two + 4.0, until=two + 6.0)
        _puffs(scene, two + 4.0, HOME + 100, 1330, "#eef4ff")
        scene.act(two + 4.0, "detective", x=HOME + 100, dur=0.1, pose="shrug", expr="deadpan")
    elif number == 5:  # MARCHING has no object: she marches
        for step, x in enumerate((180, 500, 180, 500)):
            scene.act(three + SEARCH_S + 0.1 + step * 0.9, "detective", x=x, dur=0.85)
            scene.sound(three + SEARCH_S + 0.1 + step * 0.9, "thud")
    elif number == 6:  # ASHES and SOOT puff out of nowhere, and one gets on her nose
        for (word, line), x in zip(prompts, (720, 0, 940), strict=True):
            if word in ("ASHES", "SOOT"):
                _puffs(scene, line.end + SEARCH_S, x, 1640, "#6a5a6a")
        scene.act(one + 6.0, "detective", pose="shrug", expr="deadpan", hop=44)
        scene.sound(one + 6.0, "pop")
    elif number == 7:  # steam blows across the cab
        for start in (one + 5.0, three + 4.0):
            _puffs(scene, start, 520, 1520, "#eef4ff", "whoosh")
            scene.act(start, "detective", pose="shrug", expr="shocked", hop=56)
    elif number == 8:  # she helps herself to the tea things
        scene.act(one + SEARCH_S + 1.2, "detective", x=500, dur=0.7)
        scene.act(two + 2.0, "detective", pose="hold", expr="happy", hold="biscuit")
        scene.sound(two + 2.0, "pop")
        scene.act(two + 6.5, "detective", hold="")
    elif number == 9:  # a suitcase drops off the rack
        scene.fx(
            "prop", z=0.99, prop="holdall", x=130, y=FLOOR, s=0.7, at=two + 4.0, until=two + 8.5
        )
        scene.sound(two + 4.2, "thud")
        scene.impact(two + 4.2, 16)
        scene.act(two + 4.2, "detective", x=430, dur=0.4, pose="shrug", expr="scared", hop=80)
    elif number == 10:  # a whistle blows and she waves the train on
        scene.sound(one + 4.0, "squeak")
        scene.sound(one + 4.35, "squeak")
        scene.act(one + 4.0, "detective", pose="wave", expr="happy")
        _puffs(scene, three + 3.0, 200, 1420, "#eef4ff", "whoosh")


def search_scene(
    number: int, intro: Line, prompts: list[tuple[str, Line]], reading: Line, timings: list[dict]
) -> tuple[Scene, list[dict]]:
    """A puzzle beside its grid: she walks in, searches the car and finds what the grid finds."""
    room = ROOMS[number]
    scene = Scene(f"puzzle{number}", intro.first, "train_car", "interior", timings, {"room": room})
    scene.carriage()
    scene.cast = [actor("detective", -420, face=0.4, offcam=True)]
    scene.act(intro.start - 0.1, "detective", offcam=False, x=HOME, dur=1.5, expr="happy")
    scene.act(intro.start + 1.55, "detective", pose="hips")
    scene.look(intro.first, [540, 1440, 1000])
    _wander(scene, number, prompts)
    found = []
    for index, (word, line) in enumerate(prompts):
        at = round(line.end + SEARCH_S, 3)
        found.append({"word": word, "at": at})
        scene.look(line.first, [540, 1450, 930 if index % 2 else 1000])
        _find(scene, word, at)
    _antic(scene, number, prompts)
    scene.act(reading.start, "detective", x=HOME, dur=0.6, pose="think", expr="sly", hold="")
    scene.look(reading.first, [540, 1440, 1000])
    return scene, found


def _suspect(scene: Scene, name: str, at: float, x: float, **held) -> None:
    """A suspect pops up at `at`, in a puff: behind the table in the dining car."""
    depth = 1.02 if scene.set_args["room"] == "dining" else 0.975
    scene.cast.append(actor(name, x, 2160, z=depth, face=-0.3, offcam=True, **held))
    scene.act(at, name, y=FLOOR, dur=0.3, offcam=False, pose="stand", expr="scared")
    _puffs(scene, at, x, 1420, "#ffffff")
    scene.act(at + 1.4, name, expr="neutral", pose="shrug")


def evidence_scene(number: int, line: Line, timings: list[dict]) -> Scene:
    """The proof, acted: she inspects, then the word of the clue lands."""
    room = ROOMS[number]
    mood = "golden" if number in (2, 5, 8) else "interior"
    scene = Scene(f"evidence{number}", line.first, "train_car", mood, timings, {"room": room})
    scene.carriage()
    scene.cast = [actor("detective", 40, face=0.5, pose="hold", hold="magnifier", expr="sly")]
    scene.act(line.start, "detective", x=380, dur=1.1)
    third = line.start + (line.end - line.start) / 3
    key = line.start + (line.end - line.start) * 0.62

    def show(prop: str, x: float, y: float, size: float = 1.3, at: float = third) -> None:
        scene.fx("prop", z=0.985, prop=prop, x=x, y=y, s=size, at=at, entry="pop")
        scene.sound(at, "tick")

    def point(at: float, expr: str = "smug") -> None:
        scene.act(at, "detective", pose="point", expr=expr, hold="", hop=34)

    if number == 2:  # the Cook carried the Poker
        scene.fx("prop", z=0.983, prop="stove", x=1060, y=1726)
        _suspect(scene, "Cook", key, 700, hold="poker")
        point(key + 0.2)
    elif number == 3:  # the Conductor carried the Lantern
        for lamp in scene.live:
            if lamp["fx"] == "lamp":
                lamp["off"] = [[line.start + 0.4, key]]
        scene.fx("glow", z=0.96, x=720, y=1500, r=560, at=key - 0.2)
        _suspect(scene, "Conductor", key, 720, hold="lantern")
        scene.act(line.start + 0.5, "detective", expr="scared")
        point(key + 0.3)
    elif number == 4:  # the Scarf is clean
        show("scarf", 720, FLOOR, 1.8)
        scene.act(third, "detective", x=500, dur=0.7, pose="hold", expr="sly")
        scene.fx("puff", z=0.99, x=720, y=1620, at=key, r=170, n=16, sparks=True)
        scene.sound(key, "clink")
        scene.act(key, "detective", pose="shrug", expr="happy", hold="")
    elif number == 5:  # the Colonel carried the Cane
        _suspect(scene, "Colonel", key, 700, hold="cane")
        scene.act(third, "detective", pose="think", expr="sly", hold="")
        scene.act(key + 0.9, "Colonel", pose="stand", expr="angry", hop=30)
        point(key + 0.3)
    elif number == 6:  # the fire iron is cold, in its stand
        show("fire_stand", 700, FLOOR)
        scene.act(third, "detective", x=520, dur=0.7, pose="point", expr="scared", hold="")
        scene.act(key, "detective", pose="shrug", expr="happy", hop=30)
        scene.fx("puff", z=0.99, x=650, y=1560, at=key, r=120, n=12, col="#bfe0ff")
        scene.sound(key, "clink")
    elif number == 7:  # nothing happened in the Engine Cab
        show("brake", 680, FLOOR)
        show("coupling", 940, FLOOR, 1.2, third + 0.3)
        scene.act(line.start + 1.2, "detective", x=520, dur=0.7, look=[-0.9, 0.2])
        scene.act(third + 0.6, "detective", look=[0.9, 0.4], expr="sly")
        scene.fx("sign", z=1.03, x=720, y=1180, at=key, text="NOTHING HERE", size=52)
        scene.sound(key, "thud")
        scene.act(key, "detective", pose="shrug", expr="neutral", hold="")
    elif number == 8:  # the Tea Tray is untouched
        show("tea_tray", TABLE_X - 60, TABLETOP, 1.3, line.start + 0.3)
        scene.fx("puff", z=0.99, x=TABLE_X - 60, y=1320, at=third, r=90, n=8)
        scene.act(third, "detective", x=470, dur=0.7, pose="think", expr="happy", hold="")
        scene.act(key, "detective", pose="cheer", expr="happy", hop=40)
        scene.sound(key, "clink")
    elif number == 9:  # a chalk mark, and the Colonel was in the Baggage Car
        show("trunk", 760, FLOOR, 1.2, line.start + 0.3)
        show("chalk_mark", 800, 1710, 1.0, third)
        scene.act(third, "detective", x=480, dur=0.7, pose="hold", expr="shocked")
        _suspect(scene, "Colonel", key, 1060)
        point(key + 0.3)
    else:  # 10: the Conductor was in the Engine Cab
        show("flag", 920, FLOOR, 1.3, line.start + 0.3)
        _suspect(scene, "Conductor", key, 700)
        scene.act(third, "detective", pose="think", expr="sly", hold="")
        scene.act(key + 0.3, "detective", pose="shrug", expr="deadpan", hop=40)
    scene.look(line.first, [560, 1500, 880])
    scene.look(line.first + len(line.slots) // 2, [600, 1500, 800])
    return scene


def closing_scenes(verdict: Line, teaser: Line, outro: Line, timings: list[dict]) -> list[Scene]:
    """After the solving: the Colonel is caught out, and the train gets away at dawn."""
    caught = Scene("caught", verdict.first, "train_car", "golden", timings, {"room": "baggage"})
    caught.carriage()
    caught.cast = [
        actor("detective", 260, face=0.5, pose="stand", expr="sly"),
        actor("Colonel", 700, face=-0.3, hold="cane", expr="angry", pose="stand"),
        actor("Violinist", 1010, face=-0.4, hold="violin_case", expr="scared"),
        actor("Porter", 1230, face=-0.4, expr="neutral"),
    ]
    wrong, strike = verdict.at("wrong"), verdict.at("Strike")
    caught.act(wrong, "detective", pose="shrug", expr="deadpan", hop=24)
    caught.act(wrong + 0.3, "Violinist", expr="happy", hop=50)
    caught.sound(wrong + 0.3, "pop")
    caught.act(strike, "detective", x=380, dur=0.6, pose="point", expr="smug")
    caught.act(strike + 0.4, "Colonel", expr="scared", pose="shrug", hop=44)
    caught.sound(strike + 0.4, "thud")
    caught.impact(strike + 0.4, 12)
    caught.act(strike + 1.6, "Colonel", expr="sad", pose="stand")
    caught.act(strike + 1.2, "Porter", pose="cheer", expr="happy")
    caught.look(verdict.first, [620, 1500, 920])
    caught.look(verdict.word("Strike"), [640, 1490, 820])

    away = Scene("departure", teaser.first, "snow_train", "golden", timings)
    away.fx("snow", z=8.0, n=60, size=3)
    away.fx("train_windows", z=0.99)
    away.cast = [
        actor("detective", -150, 1600, z=0.9, face=0.3, expr="happy", pose="hips"),
        actor("Conductor", 620, 1600, z=0.9, face=-0.3, hold="lantern", expr="happy"),
        actor("Cook", 860, 1600, z=0.9, face=-0.3, expr="happy"),
    ]
    away.act(teaser.start, "detective", x=150, dur=1.6)
    away.act(teaser.start + 1.8, "detective", pose="think", expr="sly")
    away.act(teaser.end, "Conductor", pose="wave", hold="")
    away.act(outro.start, "detective", pose="wave", expr="happy", hop=36)
    away.act(outro.start + 0.4, "Cook", pose="cheer", hop=40)
    for k in range(3):
        at = outro.start + 0.6 + k * 0.7
        away.fx("puff", z=0.99, x=-240, y=880, at=at, r=200, n=16, col="#eef1ff")
        away.sound(at, "whoosh")
    away.look(teaser.first, [430, 1240, 900])
    away.look(outro.first, [540, 1100, 1120])
    return [caught, away]
