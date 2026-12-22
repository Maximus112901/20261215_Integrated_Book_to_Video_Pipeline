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
LETTERS = ("A", "B", "C", "D")
ROOMS = ("saloon", "infirmary", "boiler", "pilot")  # keep equal to ROOMS in steamer.py
SPOTS = ("left", "mid", "right")  # keep equal to SPOTS in steamer.py
EXTRAS = ("pike", "captain")  # keep equal to EXTRAS in steamer.py
PROPS = ("clock", "watch", "lid", "log", "river", "stair", "tin", "print", "soles", "jar", "paper")
SOLES = ("print", "ship", "frost")  # keep equal to SOLES in engine/toon2d/strokes.py
CHOICES = {  # the keys of an action that take one of a fixed list
    "who": LETTERS,
    "room": ROOMS,
    "spot": SPOTS,
    "what": PROPS,
}
ACTIONS = {  # what can be acted out in the cutaway steamer: the keys needed, and the keys allowed
    "light": (("room",), ()),
    "ask": ((), ("room",)),
    "person": (("who", "room", "spot"), ("says",)),
    "extra": (("who", "room", "spot"), ("says",)),
    "show": (("what",), ("text",)),  # a large picture of one thing, over the ship
}
MARK_COST, BADGE_COST, LETTER_COST = 190.0, 90.0, 22.0  # drawing time, as pixels of line


@dataclass(frozen=True)
class Step:
    """One spoken line, with its clue line and what is acted out, or its strokes."""

    say: str
    card: str = ""
    draw: tuple[dict, ...] = ()
    acted: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Board:
    """The case board after a round: the time, who is cleared, who is placed, a note in a room."""

    time: str
    cleared: tuple[str, ...]
    placed: dict[str, str]
    notes: dict[str, str]


@dataclass(frozen=True)
class Round:
    number: int
    lead_in: str  # empty when the first clue asks the question itself
    premise: tuple[Step, ...]
    send_off: str
    picture: tuple[dict, ...]  # drawn under the clues in the pause, when a clue is a picture
    reveal: tuple[Step, ...]
    bridge: str  # the line over the board that leads to the next round; none in the last
    board: Board


def plain(word: str) -> str:
    return word.strip(".,?!'\"").lower()


def _acted(reader: ObjectReader, value: dict, say: str) -> dict:
    do = reader.choice("do", tuple(ACTIONS))
    action = {"do": do, "on": reader.text("on")}
    if action["on"] not in map(plain, say.split()):
        raise PackError(f"{reader.path}.on", "is not a word of the spoken line")
    needed, allowed = ACTIONS[do]
    for key in (*needed, *(key for key in allowed if key in value)):
        if key == "who" and do == "extra":
            action[key] = reader.choice(key, EXTRAS)
        else:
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
    elif keys - {"start", "flip"} == {"sole", "x", "y"}:
        ObjectReader(value, path).choice("sole", SOLES)
        _point([value["x"], value["y"]], path)
        if "start" in value:
            _point(value["start"], f"{path}.start")
        if not isinstance(value.get("flip", False), bool):
            raise PackError(f"{path}.flip", "expected true or false")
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
    """A list of drawings, which may be left out or empty: a line can be spoken with no stroke."""
    if key not in data:
        return ()
    readers = reader.objects(key)
    return tuple(_drawing(v, item.path) for v, item in zip(data[key], readers, strict=True))


def _keyed(reader: ObjectReader, data: dict, key: str, names: tuple, values: tuple | None) -> dict:
    """An object whose keys come from `names`, each with a text, or with one of `values`."""
    inner = reader.object(key)
    out = {}
    for name in names:
        if name in data[key]:
            out[name] = inner.choice(name, values) if values else inner.text(name)
    inner.finish()
    return out


def parse_round(text: str) -> Round:
    data = loads_strict(text)
    root = ObjectReader(data, "$")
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
    board = root.object("board")
    state = data["board"]
    cleared = state.get("cleared") if isinstance(state, dict) else None
    if not isinstance(cleared, list) or any(who not in LETTERS for who in cleared):
        raise PackError("$.board.cleared", "expected a list of suspect letters")
    board.texts("cleared")
    result = Round(
        number=root.integer("round", minimum=1, maximum=6),
        lead_in=root.text("lead_in") if "lead_in" in data else "",
        premise=tuple(premise),
        send_off=root.text("send_off"),
        picture=_drawings(root, data, "picture"),
        reveal=tuple(reveal),
        bridge=root.text("bridge") if "bridge" in data else "",
        board=Board(
            time=board.text("time"),
            cleared=tuple(cleared),
            placed=_keyed(board, state, "placed", LETTERS, (*ROOMS, "bank")),
            notes=_keyed(board, state, "notes", ROOMS, None),
        ),
    )
    board.finish()
    root.finish()
    return result


def _cost(item: dict) -> float:
    if "line" in item:
        return sum(math.dist(a, b) for a, b in zip(item["line"], item["line"][1:], strict=False))
    if "text" in item:
        return LETTER_COST * len(item["text"])
    if "sole" in item:
        return 4 * MARK_COST
    return BADGE_COST if "badge" in item else MARK_COST


def scheduled(items: tuple[dict, ...], start: float, end: float) -> list[dict]:
    """The items one after another between two times, each for its share of the pencil's work."""
    if not items:
        return []
    unit = (end - start) / sum(_cost(item) for item in items)
    out, cursor = [], start
    for item in items:
        length = _cost(item) * unit
        out.append({**item, "at": round(cursor, 3), "dur": round(length * 0.9, 3)})
        cursor += length
    return out
