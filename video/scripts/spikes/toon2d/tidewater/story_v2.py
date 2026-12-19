"""The tagged story (ChatGPT) -> checks and a storyboard. Spike code, see ADR 0029.

Every narration line carries its scene, who the camera is on, a pose and a face, so the storyboard is
built from the story and not hard-coded to line ids. A bad story is rejected with every error listed;
nothing is repaired silently.
"""
import re

SCENES = ["open", "suspects", "clue1", "clue2", "clue3", "lineup", "vote", "reveal", "finale"]
SET_AND_MOOD = {"open": ("shop_counter", "dawn"), "suspects": ("kitchen", "interior"), "clue1": ("shop_counter", "day"),
                "clue2": ("kitchen", "interior"), "clue3": ("street", "night"), "lineup": ("shop_counter", "golden"),
                "vote": ("kitchen", "interior"), "reveal": ("ship_deck", "golden"), "finale": ("shop_counter", "golden")}
FOCUS = {"detective", "marla", "oscar", "delia", "all"}
POSES = {"stand", "point", "think", "shrug", "present", "hands_on_hips", "startled", "wave"}
EXPRESSIONS = {"neutral", "happy", "sad", "angry", "surprised", "scared", "disgusted", "thinking", "suspicious"}
SEARCH_SECONDS = 10.0
TIMER_SCENES = ["clue1", "clue2", "clue3"]
MAX_LINE_WORDS = 25
RIGS = {
    "detective": {"folder": "auburn-curls"},
    "marla": {"kit": "kit", "body": "kit-b", "head": "kit-b"},
    "oscar": {"kit": "kit", "body": "kit-a", "head": "kit-a"},
    "delia": {"kit": "kit", "body": "kit-d", "head": "kit-d", "colour": "blue"},
}


def validate(story: dict) -> list[str]:
    errors = []
    words = story.get("words", [])
    if not (8 <= len(words) <= 14) or any(not re.fullmatch(r"[A-Z]{4,8}", w) for w in words) or len(set(words)) != len(words):
        errors.append("words: 8 to 14 unique uppercase words of 4 to 8 letters, A-Z only")
    clues = story.get("clues", [])
    if len(clues) != 3 or any(c.get("answer_word") not in words for c in clues):
        errors.append("clues: exactly 3, each answer_word one of words")
    lines = story.get("narration", [])
    ids = [line.get("id") for line in lines]
    if len(set(ids)) != len(ids):
        errors.append("narration: duplicate ids")
    order = []
    for line in lines:
        tag = line.get("id", "?")
        if line.get("scene") not in SCENES:
            errors.append(f"{tag}: scene must be one of {SCENES}")
        elif not order or order[-1] != line["scene"]:
            order.append(line["scene"])
        if line.get("focus") not in FOCUS:
            errors.append(f"{tag}: focus must be one of {sorted(FOCUS)}")
        if line.get("pose") not in POSES:
            errors.append(f"{tag}: pose must be one of {sorted(POSES)}")
        if line.get("expr") not in EXPRESSIONS:
            errors.append(f"{tag}: expr must be one of {sorted(EXPRESSIONS)}")
        text = line.get("text", "")
        if not text.strip() or len(text.split()) > MAX_LINE_WORDS:
            errors.append(f"{tag}: text must be 1 to {MAX_LINE_WORDS} words")
    if order != SCENES:
        errors.append(f"scenes must appear once each, in this order: {SCENES}; got {order}")
    for scene in TIMER_SCENES:
        scene_lines = [line for line in lines if line.get("scene") == scene]
        timers = [i for i, line in enumerate(scene_lines) if line.get("timer")]
        answers = [i for i, line in enumerate(scene_lines) if line.get("answer")]
        if len(timers) != 1 or len(answers) != 1 or (timers and answers and answers[0] != timers[0] + 1):
            errors.append(f"{scene}: one line with timer true, and the next line with answer true")
    vote = [line for line in lines if line.get("scene") == "vote"]
    if not vote or vote[-1].get("pause_after_s") != SEARCH_SECONDS:
        errors.append("vote: the last line needs pause_after_s 10")
    if story.get("culprit", "").split(" ")[0].lower() not in {"marla", "oscar", "delia"}:
        errors.append("culprit must name Marla, Oscar or Delia")
    return errors


def build(story: dict, first_word: dict, word_count: dict, line_end: dict, puzzle: dict) -> dict:
    lines = story["narration"]
    total_words = sum(word_count.values())
    culprit = story["culprit"].split(" ")[0].lower()

    def entry(role, **fields):
        base = {"id": role, "type": "rig", "rig": RIGS[role], "scale": 1.0, "expr": "neutral", "pose": "stand"}
        base.update(fields)
        return base

    def three():
        return [entry("marla", x=300, y=1620, face=0.3), entry("oscar", x=560, y=1620), entry("delia", x=820, y=1620, face=-0.3)]

    detective = entry("detective", x=560, y=1760, z=0.9, scale=1.1, face=-0.2)
    clue_by_scene = dict(zip(TIMER_SCENES, story["clues"]))
    board = []
    for scene_id in SCENES:
        scene_lines = [line for line in lines if line["scene"] == scene_id]
        if scene_id in TIMER_SCENES:
            cast = [dict(detective, x=520)]
        elif scene_id in ("suspects", "lineup", "vote"):
            cast = three()
        elif scene_id == "reveal":
            cast = [entry(culprit, x=720, y=1700, z=1.0, face=-0.3), entry("detective", x=330, y=1700, z=1.0, face=0.3)]
        else:
            cast = [dict(detective, x=500 if scene_id == "finale" else 560)]
        ids = {c["id"] for c in cast}
        keys, acts, last_focus = [], [], None
        for line in scene_lines:
            w = first_word[line["id"]]
            focus = line["focus"]
            frame = "all" if focus == "all" or focus not in ids else focus
            if len(ids) == 1:
                frame = next(iter(ids))
            if frame != last_focus:
                keys.append({"w": w, "frame": frame})
                last_focus = frame
            if focus in ids:
                acts.append({"w": w, "who": focus, "pose": line["pose"], "expr": line["expr"]})
            if "detective" in ids:                       # the detective's mouth moves while she narrates
                acts.append({"w": w, "who": "detective", "talk": True})
                acts.append({"w": min(w + word_count[line["id"]], total_words - 1), "who": "detective", "talk": False})
        scene = {"id": scene_id, "start_word": first_word[scene_lines[0]["id"]], "set": SET_AND_MOOD[scene_id][0],
                 "mood": SET_AND_MOOD[scene_id][1], "cast": cast, "keys": keys, "acts": acts}
        if scene_id in ("lineup", "reveal", "finale"):
            scene["calm"] = True
        if scene_id in clue_by_scene:
            clue = clue_by_scene[scene_id]
            order = [c["answer_word"] for c in story["clues"]]
            found = [{"word": word, "w": 0} for word in order[: order.index(clue["answer_word"])]]
            answer = next(line for line in scene_lines if line.get("answer"))
            timer = next(line for line in scene_lines if line.get("timer"))
            found.append({"word": clue["answer_word"], "w": first_word[answer["id"]]})
            start = line_end[timer["id"]]
            scene["shift"] = 0.24
            scene["grid"] = {"clue": clue["text"], "found": found, "timer": [round(start, 3), round(start + SEARCH_SECONDS, 3)]}
        board.append(scene)
    return {"title": story.get("title", "Tidewater"), "fps": 30, "end_pad": 1.0, "lowercase": False, "puzzle": puzzle, "scenes": board}
