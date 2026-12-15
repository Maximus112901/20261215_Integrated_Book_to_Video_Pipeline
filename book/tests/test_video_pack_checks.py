"""The rules a video pack passes before it is written, and the shared case pack fixture
(ADR 0034, ADR 0038)."""

import copy
import hashlib
import tomllib
from pathlib import Path

import pytest

from puzzlebook.case_notes import CaseNotes, render_notes
from puzzlebook.config import load_config
from puzzlebook.core.build import generate_puzzles
from puzzlebook.core.models import BookSpec, PuzzleContent
from puzzlebook.core.story_shape import StoryMystery, StoryShape
from puzzlebook.design.rig import DOG_PARTS, DOG_SWAPS, LIMB_PARTS, POSABLE_SWAPS
from puzzlebook.story import Answer, Mystery, solve
from puzzlebook.video_case import case_document
from puzzlebook.video_pack import VIDEO_GRIDS, build_document, render_document
from puzzlebook.video_pack_checks import VIDEO_SIZES, document_problems

PACKS = Path(__file__).resolve().parents[2] / "contract" / "tests" / "fixtures" / "video_pack"
FIXTURE = PACKS / "story_v6.video_pack.json"
LICENCE = "assets/books/story_fixture/LICENCES.toml"


def _case(position, port, suspects, places, items, solution, clues, missing, opening, reveal):
    culprit, place, item = solution
    return {
        "position": position,
        "subtheme": port,
        "value": {
            "port": port,
            "suspects": suspects,
            "places": places,
            "items": items,
            "solution": {"culprit": culprit, "place": place, "item": item},
            "clues": [{"fact": fact, "names": names} for fact, names, _ in clues],
            "missing_words": missing,
            "hints": [
                "Look at who stayed indoors.",
                f"The {item} was moved.",
                f"The {culprit} did it in the {place} with the {item}.",
            ],
            "opening": opening,
            "beats": [f"{sentence} The search goes on." for _, _, sentence in clues],
            "reveal": reveal,
        },
    }


# Invented for the shared fixture. Each clue is (fact kind, names, printed sentence). The facts of
# a case leave exactly its solution, as a saved case's must (ADR 0019).
CLUES = [
    [
        ("at", ["Gardener", "Orchard"], "The Gardener was in the Orchard."),
        ("not_weapon", ["Brass Bell"], "The Brass Bell was not used."),
        ("not_weapon", ["Rope"], "The Rope was not used."),
        ("carried", ["Gardener", "Spade"], "The Gardener held the Spade."),
    ],
    [
        ("at", ["Porter", "Net Loft"], "The Porter was in the Net Loft."),
        ("not_weapon", ["Oar"], "The Oar was not used."),
        ("not_weapon", ["Lantern"], "The Lantern was not used."),
        ("carried", ["Porter", "Hook"], "The Porter held the Hook."),
    ],
]
CASES = [
    _case(
        1,
        "Elm Village",
        ["Gardener", "Baker", "Vicar"],
        ["Orchard", "Potting Shed", "Chapel"],
        ["Spade", "Brass Bell", "Rope"],
        ("Gardener", "Orchard", "Spade"),
        CLUES[0],
        ["POTTING SHED", "ROPE", "VICAR", "CHAPEL"],
        "A bell rang once in Elm Village.",
        "The Gardener hid the Spade under the leaves.",
    ),
    _case(
        2,
        "Grey Harbour",
        ["Sailor", "Porter", "Clerk"],
        ["Pier", "Net Loft", "Office"],
        ["Oar", "Lantern", "Hook"],
        ("Porter", "Net Loft", "Hook"),
        CLUES[1],
        ["LANTERN", "CLERK", "OFFICE", "SAILOR"],
        "The tide was out at Grey Harbour.",
        "The Porter left the Hook in the Net Loft.",
    ),
]
WORDS = [
    ["APPLE", "PEAR", "PLUM", "FIG TREE"],
    ["ROSE", "TULIP", "DAISY", "LILY"],
    ["ANCHOR", "SAIL", "MAST", "KEEL"],
    ["CRAB", "GULL", "SEAL", "WHALE"],
    ["BREAD", "FLOUR", "OVEN", "YEAST"],
    ["CANDLE", "ALTAR", "ORGAN", "SPIRE"],
    ["NET", "BUOY", "TIDE", "QUAY"],
    ["STAMP", "INK", "LEDGER", "DESK"],
]
PHRASE = "HOMEWARD"


def _story_book() -> BookSpec:
    puzzles, mysteries = [], []
    for number, case in enumerate(CASES):
        value = case["value"]
        for offset, (_, _, sentence) in enumerate(CLUES[number]):
            words = WORDS[number * len(CLUES[0]) + offset]
            puzzles.append(
                PuzzleContent(
                    subtheme=f"List {len(puzzles) + 1}",
                    words=words,
                    missing_word=value["missing_words"][offset],
                    clue=sentence,
                )
            )
        shared = ("port", "suspects", "places", "items", "hints", "opening", "beats", "reveal")
        mysteries.append(
            StoryMystery(
                first_puzzle=number * len(CLUES[0]),
                puzzle_count=len(CLUES[number]),
                **{key: value[key] for key in shared},
            )
        )
    shape = StoryShape(
        mysteries=mysteries,
        boxes=[(1, box) for box in range(1, len(PHRASE) + 1)],
        phrase=PHRASE,
        confession="It was me.",
    )
    return BookSpec(
        title="Story Fixture",
        author="Test Author",
        seed=7,
        page_count=32,
        type_id="casefile",
        params={"size": 10, "difficulty": "medium"},
        puzzles=puzzles,
        story=shape,
    )


def _asset(path: str, licence: str) -> dict:
    # Made-up hashes: each is of the path's own bytes, not of a real file.
    return {"licence": licence, "path": path, "sha256": hashlib.sha256(path.encode()).hexdigest()}


# The invented test figure: (part, parent, z, swap, rest, pivot). Circles and rectangles only.
FIGURE_PARTS = [
    ("torso", None, 20, None, True, [50, 100]),
    ("arm_left", "torso", 30, None, True, [30, 60]),
    ("arm_right", "torso", 30, None, True, [70, 60]),
    ("forearm_left", "arm_left", 31, None, True, [25, 85]),
    ("forearm_right", "arm_right", 31, None, True, [75, 85]),
    ("head", "torso", 40, None, True, [50, 40]),
    ("eyes_closed", "head", 50, "eyes", False, [50, 40]),
    ("eyes_open", "head", 50, "eyes", True, [50, 40]),
    ("mouth_closed", "head", 50, "mouth", True, [50, 40]),
    ("mouth_open", "head", 50, "mouth", False, [50, 40]),
    ("mouth_wide", "head", 50, "mouth", False, [50, 40]),
]
FIGURE_FOLDER = "assets/rigs/test-figure"


def figure_entry() -> dict:
    """Invented: made-up hashes, as for the other assets. Parts sort by z, then by name."""
    parts = [
        {
            "part": name,
            "path": f"{FIGURE_FOLDER}/{name}.svg",
            "sha256": hashlib.sha256(name.encode()).hexdigest(),
            "licence": f"{FIGURE_FOLDER}/LICENCES.toml",
            "pivot": pivot,
            "parent": parent,
            "z": z,
            "swap": swap,
            "rest": rest,
        }
        for name, parent, z, swap, rest, pivot in sorted(
            FIGURE_PARTS, key=lambda row: (row[2], row[0])
        )
    ]
    full = _asset(f"{FIGURE_FOLDER}/character_full.svg", f"{FIGURE_FOLDER}/LICENCES.toml")
    return {
        "role": "detective",
        "id": "test-figure",
        "name": "Test Figure",
        "name_source": "owner",
        "viewbox": [0, 0, 100, 150],
        "full": full,
        "parts": parts,
    }


def suspect_entry() -> dict:
    """An invented posable suspect: two kit figures, one pose, one expression and a sheet."""
    folder = "assets/rigs/kit"
    rows = [("torso", None, 20, None, True, "kit-one")]
    rows += [
        (name, "torso", 25, None, True, "kit-one")
        for name in ("arm_left", "arm_right", "forearm_left", "forearm_right", *LIMB_PARTS)
    ]
    rows.append(("head", "torso", 40, None, True, "kit-two"))
    for group, names in POSABLE_SWAPS.items():
        hand = group.startswith("hand")
        parent = group.replace("hand", "forearm") if hand else "head"
        rows += [
            (name, parent, 50, group, index == 0, "kit-one" if hand else "kit-two")
            for index, name in enumerate(names)
        ]
    parts = [
        {
            "part": name,
            "path": f"{folder}/{source}/{name}.svg",
            "sha256": hashlib.sha256(f"{source} {name}".encode()).hexdigest(),
            "licence": f"{folder}/{source}/LICENCES.toml",
            "pivot": [50, 40],
            "parent": parent,
            "z": z,
            "swap": swap,
            "rest": rest,
        }
        | ({"recolour": {"#84290A": "#112233"}} if name == "torso" else {})
        for name, parent, z, swap, rest, source in sorted(rows, key=lambda row: (row[2], row[0]))
    ]
    hands = {"hand_left": "hand_left_point", "hand_right": "hand_right_open"}
    sheet = "out/story_fixture/video_pack/case-001-suspect-1.png"
    return {
        "role": "suspect",
        "id": "suspect-1",
        "name": "Cook",
        "name_source": "case",
        "kit": {"body": "kit-one", "head": "kit-two", "colour": "blue"},
        "viewbox": [0, 0, 100, 150],
        "parts": parts,
        "poses": [{"name": "point", "turns": {"arm_left": -55}, "swaps": hands, "front": []}],
        "expressions": [
            {
                "name": "neutral",
                "swaps": {"eyes": "eyes_open", "brows": "brows_neutral", "mouth": "mouth_closed"},
            }
        ],
        "sheet": _asset(sheet, f"{folder}/kit-one/LICENCES.toml"),
    }


def dog_entry() -> dict:
    """An invented companion: the pack's shape for a dog rig (ADR 0042)."""
    folder = "assets/rigs/test-dog"
    licence = f"{folder}/LICENCES.toml"
    swaps = {name: group for group, names in DOG_SWAPS.items() for name in names}
    resting = {names[0] for names in DOG_SWAPS.values()}
    parts = [
        {
            "part": name,
            **_asset(f"{folder}/{name}.svg", licence),
            "pivot": [50, 60],
            "parent": None if name == "body" else "body",
            "z": 10,
            "swap": swaps.get(name),
            "rest": name not in swaps or name in resting,
        }
        for name in sorted(DOG_PARTS)
    ]
    hind = {"hind_far": "haunch_far", "hind_near": "haunch_near"}
    return {
        "role": "companion",
        "id": "test-dog",
        "name": "Test Dog",
        "name_source": "pack",
        "viewbox": [0, 0, 100, 150],
        "full": _asset(f"{folder}/character_full.svg", licence),
        "parts": parts,
        "poses": [{"name": "sit", "turns": {"head": -10}, "swaps": hind, "front": []}],
        "sheet": _asset("out/story_fixture/video_pack/case-001-test-dog.png", licence),
    }


def story_document() -> dict:
    config = load_config()
    book = _story_book()
    info = {
        "slug": "story_fixture",
        "title": "Story Fixture",
        "theme": "Fixture",
        "grid_size": 10,
        "difficulty": "medium",
        "seed": 7,
        "amazon_url": "https://www.amazon.com/dp/B000000000",  # invented
        "series_line": "A Test Figure Mystery",
        "puzzle_count": 8,
        "mystery_count": 2,
    }
    finale = {"position": 0, "subtheme": "Finale"}
    finale["value"] = {"phrase": PHRASE, "confession": "It was me."}
    finale["value"] |= {"detective": "Inspector Test", "prologue": "The test begins."}
    assets = {
        "cover_pdf": _asset("out/story_fixture/cover.pdf", LICENCE),
        "cover_art": _asset("assets/books/story_fixture/art.svg", LICENCE),
        "case_art": [
            _asset(
                f"assets/books/story_fixture/interior/case-{number}.svg",
                "assets/books/story_fixture/interior/LICENCES.toml",
            )
            | {"mystery": number}
            for number in (1, 2)
        ],
    }
    assets["characters"] = [figure_entry()]
    story = {"pack": "fixture.v1", "cases": copy.deepcopy(CASES), "finale": finale}
    document = build_document(book, config, info, generate_puzzles(book, config), story, assets)
    document["export"] = {
        key: hashlib.sha256(key.encode()).hexdigest()
        for key in ("book_json_sha256", "interior_sha256")
    }
    return document


def case_pack(book: dict) -> dict:
    """Case 1 of the story fixture, as `video-pack` writes it, with invented notes."""
    value = book["story"]["cases"][0]["value"]
    text = render_notes(1, value).replace('mood = ""', 'mood = "Quiet"')
    notes = CaseNotes.model_validate(tomllib.loads(text))
    pack = case_document(copy.deepcopy(book), 1, notes.filled(), 1)
    pack["export"] |= {"notes_sha256": hashlib.sha256(b"notes").hexdigest()}
    for entry in pack["assets"]["case_art"]:
        png = _asset("out/story_fixture/video_pack/case-001.png", entry["licence"])
        entry["png"] = png
        entry["video_use"] = True
    records = "assets/books/story_fixture/video/LICENCES.toml"
    pack["assets"]["backgrounds"] = [
        _asset("assets/books/story_fixture/video/background-1.svg", records)
        | {"mystery": 1, "video_use": True}
        | {"png": _asset("out/story_fixture/video_pack/case-001-background.png", records)}
    ]
    pack["assets"]["characters"] = [*pack["assets"]["characters"], dog_entry(), suspect_entry()]
    return pack


@pytest.fixture(scope="module")
def built() -> dict:
    return story_document()


@pytest.fixture
def document(built) -> dict:
    return copy.deepcopy(built)


def test_the_shared_case_pack_fixture_is_the_current_format(document):
    pack = case_pack(document)
    assert FIXTURE.read_bytes() == render_document(pack), (
        "video_pack.json changed: this is a contract change, so decide the format_version "
        "and then refresh contract/tests/fixtures/video_pack/ and the pack contract"
    )
    assert document_problems(pack, narrative=True) == []
    assert b"Grey Harbour" not in render_document(pack)  # the other case
    kinds = [entry["kind"] for entry in pack["case"]["chapters"]]
    assert kinds == ["opening", *["puzzle"] * 4, "reveal"]
    assert pack["story"]["finale"]["value"] == {
        "detective": "Inspector Test",
        "prologue": "The test begins.",
    }


CASE_BREAKS = {
    "another case's puzzle": (
        lambda pack: pack["puzzles"][0].update(mystery=2),
        "belongs to mystery 2",
    ),
    "another case": (lambda pack: pack["story"]["cases"][0].update(position=2), "holds case"),
    "finale spoils": (
        lambda pack: pack["story"]["finale"]["value"].update(confession="x"),
        "finale's confession",
    ),
    "art without a png": (lambda pack: pack["assets"]["case_art"][0].pop("png"), "needs a png"),
    "art not approved": (
        lambda pack: pack["assets"]["case_art"][0].pop("video_use"),
        "needs video_use",
    ),
    "another case's background": (
        lambda pack: pack["assets"]["backgrounds"][0].update(mystery=2),
        "background of another case",
    ),
    "background without video use": (
        lambda pack: pack["assets"]["backgrounds"][0].update(video_use=False),
        "a background needs",
    ),
    "dog without a haunch": (
        lambda pack: pack["assets"]["characters"][1]["parts"].pop(
            next(
                index
                for index, part in enumerate(pack["assets"]["characters"][1]["parts"])
                if part["part"] == "haunch_far"
            )
        ),
        "haunch_far is missing",
    ),
    "clues out of order": (lambda pack: pack["case"]["clues"].reverse(), "in order"),
    "nothing left for the book": (
        lambda pack: pack["case"].update(book_only_remaining=0),
        "at least 1",
    ),
    "no link": (lambda pack: pack["book"].update(amazon_url="https://example.com"), "amazon_url"),
    "blank series line": (lambda pack: pack["book"].update(series_line=" "), "series_line"),
    "count too small": (lambda pack: pack["book"].update(puzzle_count=1), "puzzle_count"),
    "no notes hash": (lambda pack: pack["export"].pop("notes_sha256"), "notes_sha256"),
}


@pytest.mark.parametrize("name", CASE_BREAKS)
def test_each_case_pack_rule_refuses_the_pack_that_breaks_it(document, name):
    pack = case_pack(document)
    damage, expected = CASE_BREAKS[name]
    damage(pack)
    assert any(expected in problem for problem in document_problems(pack, narrative=True))


def test_the_whole_story_document_passes(document):
    assert document_problems(document, narrative=True) == []
    assert [puzzle["mystery"] for puzzle in document["puzzles"]] == [1] * 4 + [2] * 4
    assert document["puzzles"][0]["missing_word"] == "POTTING SHED"
    assert document["puzzles"][4]["clue"] == "The Porter was in the Net Loft."
    assert {size for size, _ in VIDEO_GRIDS} == VIDEO_SIZES
    for puzzle in document["puzzles"]:
        assert {grid["size"] for grid in puzzle["grids"][1:]} == VIDEO_SIZES


def test_each_case_of_the_shared_fixture_has_exactly_its_solution(document):
    for case in document["story"]["cases"]:
        value = case["value"]
        board = Mystery(value["suspects"], value["places"], value["items"])
        facts = [(clue["fact"], *clue["names"]) for clue in value["clues"]]
        solution = value["solution"]
        answer = Answer(solution["culprit"], solution["place"], solution["item"])
        assert solve(board, facts) == {answer}


def test_double_spaces_do_not_hide_a_name_from_the_last_hint(document):
    value = _value(document)
    value["hints"][2] = "The  Gardener did it in the  Orchard with the Spade."
    assert document_problems(document, narrative=True) == []


def _value(document, number=0) -> dict:
    return document["story"]["cases"][number]["value"]


def _puzzle(document, number=0) -> dict:
    return document["puzzles"][number]


def _fill_unused(document):
    grid = _puzzle(document)["grids"][0]
    grid["rows"] = ["Q" * len(row) for row in grid["rows"]]


def _write_missing_word(document):
    grid = _puzzle(document, 1)["grids"][0]  # its missing word is ROPE
    grid["rows"][-1] = grid["rows"][-1][:-4] + "ROPE"


def _figure(document) -> dict:
    return document["assets"]["characters"][0]


def _part(document, name) -> dict:
    return next(part for part in _figure(document)["parts"] if part["part"] == name)


def _drop_part(document, name):
    _figure(document)["parts"].remove(_part(document, name))


def _add_cycle(document):
    _part(document, "arm_left")["parent"] = "forearm_left"  # forearm_left already names arm_left


BREAKS = {
    "missing part": (lambda d: _drop_part(d, "forearm_left"), "required part forearm_left"),
    "unknown part": (
        lambda d: _figure(d)["parts"].append({**_part(d, "torso"), "part": "tail", "z": 90}),
        "part tail is not a known part",
    ),
    "flat viewbox": (lambda d: _figure(d).update(viewbox=[0, 0, 0, 150]), "viewbox"),
    "bad name source": (lambda d: _figure(d).update(name_source="guess"), "name_source"),
    "unknown parent": (lambda d: _part(d, "head").update(parent="neck"), "names no part"),
    "two roots": (lambda d: _part(d, "head").update(parent=None), "exactly one root"),
    "parent cycle": (_add_cycle, "cycle"),
    "pivot outside": (lambda d: _part(d, "head").update(pivot=[500, 10]), "outside the viewbox"),
    "swap without rest": (lambda d: _part(d, "eyes_open").update(rest=False), "no rest part"),
    "swap with two rest": (lambda d: _part(d, "eyes_closed").update(rest=True), "2 rest parts"),
    "alone but not rest": (lambda d: _part(d, "torso").update(rest=False), "no swap group"),
    "eyes not a group": (lambda d: _part(d, "eyes_open").update(swap=None), "swap group eyes"),
    "parts not sorted": (lambda d: _figure(d)["parts"].reverse(), "sorted by z"),
    "same part path": (
        lambda d: _part(d, "head").update(path=_part(d, "torso")["path"]),
        "appears twice",
    ),
    "bad hash": (lambda d: _part(d, "head").update(sha256="abc"), "sha256"),
    "no licence path": (lambda d: _part(d, "head").update(licence=None), "licence"),
    "two characters alike": (
        lambda d: d["assets"]["characters"].append(copy.deepcopy(_figure(d))),
        "character id test-figure appears twice",
    ),
    "no cover_pdf": (lambda d: d["assets"].pop("cover_pdf"), "cover_pdf is missing"),
    "null cover_art": (lambda d: d["assets"].update(cover_art=None), "must be an object"),
    "no licence key": (lambda d: d["assets"]["cover_pdf"].pop("licence"), "no licence key"),
    "null art licence": (
        lambda d: d["assets"]["case_art"][0].update(licence=None),
        "needs a licence path",
    ),
    "same path": (
        lambda d: d["assets"]["case_art"].append(d["assets"]["case_art"][0]),
        "appears twice",
    ),
    "same position": (lambda d: _puzzle(d, 1).update(position=1), "position 1 appears twice"),
    "same grid_id": (
        lambda d: _puzzle(d)["grids"][1].update(grid_id="p1-print"),
        "grid_id p1-print appears twice",
    ),
    "skipped and present": (
        lambda d: d["skipped"].append({"grid_id": "p1-print"}),
        "both present and skipped",
    ),
    "two print grids": (
        lambda d: _puzzle(d)["grids"][1].update(source="print"),
        "exactly one print grid",
    ),
    "odd video size": (lambda d: _puzzle(d)["grids"][1].update(size=14), "size 14"),
    "same word": (lambda d: _puzzle(d)["words"].append("FIG-TREE"), "FIGTREE appears twice"),
    "no clue": (lambda d: _puzzle(d).pop("clue"), "are required"),
    "missing word not listed": (
        lambda d: _puzzle(d).update(missing_word="Potting Shed"),
        "not one of its words",
    ),
    "word not placed": (
        lambda d: _puzzle(d)["grids"][0]["placements"].pop(),
        "needs a placement",
    ),
    "clue not spelled": (_fill_unused, "do not spell the clue"),
    "missing word in grid": (_write_missing_word, "reads in the grid"),
    "no story": (lambda d: d.pop("story"), "needs a story"),
    "finale not an object": (lambda d: d["story"].update(finale=[]), "are required"),
    "case order": (lambda d: d["story"]["cases"].reverse(), "must run 1 to 2"),
    "unknown mystery": (lambda d: _puzzle(d).update(mystery=3), "no case has mystery 3"),
    "empty port": (lambda d: _value(d).update(port=" "), "port is empty"),
    "no reveal": (lambda d: _value(d).pop("reveal"), "narrative pack needs"),
    "blank board name": (lambda d: _value(d)["items"].append(" "), "is blank"),
    "board repeat": (lambda d: _value(d)["items"].append(" potting  SHED"), "appears twice"),
    "solution off board": (
        lambda d: _value(d)["solution"].update(item="spade"),
        "solution's item",
    ),
    "counts differ": (lambda d: _value(d)["clues"].pop(), "differ"),
    "not consecutive": (
        lambda d: [_puzzle(d, 3).update(mystery=2), _puzzle(d, 4).update(mystery=1)],
        "not consecutive",
    ),
    "other missing word": (
        lambda d: _value(d)["missing_words"].reverse(),
        "not the mystery's",
    ),
    "missing word off board": (
        lambda d: _value(d)["places"].remove("Potting Shed"),
        "not a board name",
    ),
    "unknown fact": (lambda d: _value(d)["clues"][0].update(fact="saw"), "not a known fact"),
    "name off board": (
        lambda d: _value(d)["clues"][0].update(names=["gardener", "Orchard"]),
        "is not a suspect",
    ),
    "name not in sentence": (
        lambda d: _puzzle(d).update(clue="The Gardeners were in the Orchard."),
        "does not name 'Gardener'",
    ),
    "rules out the answer": (
        lambda d: _value(d)["clues"][1].update(names=["Spade"]),
        "names the solution",
    ),
    "two hints": (lambda d: _value(d)["hints"].pop(0), "needs 3 hints"),
    "vague last hint": (lambda d: _value(d)["hints"].__setitem__(2, "Guess."), "hint 3"),
}


@pytest.mark.parametrize("name", BREAKS)
def test_each_rule_refuses_the_document_that_breaks_it(document, name):
    damage, expected = BREAKS[name]
    damage(document)
    assert any(expected in problem for problem in document_problems(document, narrative=True))


def test_narrative_fields_are_refused_in_a_pack_without_narrative(document):
    assert any("no narrative" in problem for problem in document_problems(document))
    for case in document["story"]["cases"]:
        for key in ("opening", "beats", "reveal"):
            del case["value"][key]
    assert document_problems(document) == []
