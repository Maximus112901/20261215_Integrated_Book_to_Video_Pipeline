"""One puzzle round of the Marigold video, read from its data file, and the timing of its drawings.

A round file is untrusted input: strict JSON, and an unknown key, an unknown drawing or a point off
the paper is an error. It has no drawing code, so tests can run it without the engine.
"""

import math
from dataclasses import dataclass

from pack_contract.errors import PackError
from pack_contract.strict_json import ObjectReader, loads_strict

PAPER_W, PAPER_H = 1140, 692  # keep equal to PAPER_SIZE in engine/toon2d/overlays.py
PAUSE_S = 20.0
# Hint 1 is drawn from 8 s and hint 2 from 14 s. Each ends early, so it can be read before the next.
HINT_WINDOWS = ((8.0, 13.6), (14.0, 18.6))
LETTERS = ("A", "B", "C", "D")
ROOMS = ("saloon", "infirmary", "boiler", "pilot")  # keep equal to ROOMS in steamer.py
SPOTS = ("left", "mid", "right")  # keep equal to SPOTS in steamer.py
THINGS = ("clock", "watch", "prints", "door", "handle", "log", "shout")  # drawn by steamer.py
CHOICES = {  # the keys of an action that take one of a fixed list
    "who": LETTERS,
    "room": ROOMS,
    "spot": SPOTS,
    "what": THINGS,
    "shoe": ("flat", "heel"),
    "ink": ("blue", "brown"),
    "act": ("wave", "stand", "think", "point", "shrug", "mirror", "sleep"),
}
ACTIONS = {  # what can be acted out in the cutaway steamer: the keys needed, and the keys allowed
    "light": (("room",), ()),
    "absent": (("who", "room"), ()),
    "sneeze": (("room",), ()),
    "ask": ((), ("room",)),
    "person": (("who", "room", "spot"), ("says", "shoe", "ink", "act")),
    "thing": (("what", "room"), ()),
    "tag": (("room", "text"), ()),
    "keys": ((), ()),
}
MARK_COST, BADGE_COST, LETTER_COST = 190.0, 90.0, 22.0  # drawing time, as pixels of line


@dataclass(frozen=True)
class Step:
    """One spoken line, with its card line and what is acted out, or its strokes."""

    say: str
    card: str = ""
    draw: tuple[dict, ...] = ()
    acted: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Round:
    number: int
    technique: str
    formal: str
    lead_in: str
    premise: tuple[Step, ...]
    send_off: str
    note: str
    hints: tuple[tuple[dict, ...], tuple[dict, ...]]
    reveal: tuple[Step, ...]
    ask: str
    answer: str  # the row of the case board


def plain(word: str) -> str:
    return word.strip(".,?!'\"").lower()


def _acted(reader: ObjectReader, value: dict, say: str) -> dict:
    do = reader.choice("do", tuple(ACTIONS))
    action = {"do": do, "on": reader.text("on")}
    if action["on"] not in map(plain, say.split()):
        raise PackError(f"{reader.path}.on", "is not a word of the spoken line")
    needed, allowed = ACTIONS[do]
    for key in (*needed, *(key for key in allowed if key in value)):
        action[key] = reader.choice(key, CHOICES[key]) if key in CHOICES else reader.text(key)
    reader.finish()
    return action


def _point(value: object, path: str) -> list[float]:
    good = isinstance(value, list) and len(value) == 2
    for number in value if good else ():
        good = good and isinstance(number, int | float) and not isinstance(number, bool)
    if not good:
        raise PackError(path, "expected [x, y]")
    if not (0 <= value[0] <= PAPER_W and 0 <= value[1] <= PAPER_H):
        raise PackError(path, f"is off the {PAPER_W}x{PAPER_H} paper")
    return value


def _drawing(value: dict, path: str) -> dict:
    keys = set(value)
    if keys == {"line"}:
        points = value["line"]
        if not isinstance(points, list) or len(points) < 2:
            raise PackError(f"{path}.line", "needs at least two points")
        for i, point in enumerate(points):
            _point(point, f"{path}.line[{i}]")
    elif keys in ({"cross"}, {"tick"}):
        (kind,) = keys
        _point(value[kind], f"{path}.{kind}")
    elif keys == {"text", "x", "y", "size"}:
        reader = ObjectReader(value, path)
        reader.text("text")
        reader.number("size", minimum=20, maximum=120)
        _point([value["x"], value["y"]], path)
    elif keys == {"badge", "x", "y"}:
        ObjectReader(value, path).choice("badge", LETTERS)
        _point([value["x"], value["y"]], path)
    else:
        raise PackError(path, f"is not a known drawing: {sorted(keys)}")
    return value


def _some(reader: ObjectReader, key: str) -> list[ObjectReader]:
    items = reader.objects(key)
    if not items:
        raise PackError(f"{reader.path}.{key}", "needs at least one item")
    return items


def _drawings(reader: ObjectReader, data: dict, key: str) -> tuple[dict, ...]:
    readers = _some(reader, key)
    return tuple(_drawing(v, item.path) for v, item in zip(data[key], readers, strict=True))


def parse_round(text: str) -> Round:
    data = loads_strict(text)
    root = ObjectReader(data, "$")
    technique = root.object("technique")
    bubble = root.object("bubble")
    premise, reveal = [], []
    for i, reader in enumerate(_some(root, "premise")):
        say = reader.text("say")
        readers = _some(reader, "acted")
        values = data["premise"][i]["acted"]
        acted = tuple(_acted(item, v, say) for v, item in zip(values, readers, strict=True))
        premise.append(Step(say, card=reader.text("card"), acted=acted))
        reader.finish()
    for i, reader in enumerate(_some(root, "reveal")):
        draw = _drawings(reader, data["reveal"][i], "draw")
        reveal.append(Step(reader.text("say"), draw=draw))
        reader.finish()
    result = Round(
        number=root.integer("round", minimum=1, maximum=6),
        technique=technique.text("name"),
        formal=technique.text("formal", allow_empty=True),  # round 1 has none
        lead_in=root.text("lead_in"),
        premise=tuple(premise),
        send_off=root.text("send_off"),
        note=bubble.text("note"),
        hints=(
            _drawings(bubble, data["bubble"], "hint1"),
            _drawings(bubble, data["bubble"], "hint2"),
        ),
        reveal=tuple(reveal),
        ask=root.text("ask") if "ask" in data else "",
        answer=root.text("answer"),
    )
    for reader in (root, technique, bubble):
        reader.finish()
    return result


def _cost(item: dict) -> float:
    if "line" in item:
        return sum(math.dist(a, b) for a, b in zip(item["line"], item["line"][1:], strict=False))
    if "text" in item:
        return LETTER_COST * len(item["text"])
    return BADGE_COST if "badge" in item else MARK_COST


def scheduled(items: tuple[dict, ...], start: float, end: float) -> list[dict]:
    """The items one after another between two times, each for its share of the pencil's work."""
    unit = (end - start) / sum(_cost(item) for item in items)
    out, cursor = [], start
    for item in items:
        length = _cost(item) * unit
        out.append({**item, "at": round(cursor, 3), "dur": round(length * 0.9, 3)})
        cursor += length
    return out


def hint_schedule(round_: Round, pause_at: float) -> list[dict]:
    """Both hints, at their places in the 20 s pause."""
    out = []
    for items, (start, end) in zip(round_.hints, HINT_WINDOWS, strict=True):
        out.extend(scheduled(items, pause_at + start, pause_at + end))
    return out
