---
name: video-flow
description: Run the video side from an imported book to a release kit, stopping only for creative picks, the batch review and the YouTube upload. Use when the owner names a book or case to film, or comments on a video such as "make the hook shorter".
argument-hint: <book slug and case, or a comment>
---

# Video flow

Input: $ARGUMENTS. The owner gives creative picks and comments. You do the rest. Run commands from `video/` unless a command says the root.

## 1. Find the stage

1. Run `uv run factory status --book <slug> --flow video` from the root.
2. If `import` is missing or stale, ask the book flow to run `uv run factory sync --book <slug>`. A held case gets no pack: tell the owner and film another case.
3. A comment names a stage: "hook", "script" or "clue" is the spec, "look" is the theme, "voice" is narration. Re-run that stage and the stale ones after it only.

## 2. Run the stages in order

1. **Package first** ([packaging-procedure.md](../../../video/docs/packaging-procedure.md)): theme, demand check, three titles, thumbnail plan, then the script. Read the [detective bible](../../../video/config/detective-bible.md) before the script.
2. **Plan:** `uv run kdp_longform plan --book <slug> --mystery <n>` drafts the episode spec. Write the clues, hook and narration into it. Every answer is a pack word.
3. **Draft:** `uv run kdp_longform generate <spec> --draft` renders for review. Check the draft yourself first: safe zone, no dead frames, fair play.
4. **Batch review:** one review sheet for new case art and video approvals (see the book flow, section 3). The owner reads the spec and runs `uv run kdp_longform approve <spec>` themselves. Give the exact command. An agent never records that approval.
5. **Render:** `uv run kdp_longform generate <spec>`. Run it in the background and do other work.
6. **Release kit:** `uv run kdp_longform release <slug> <episode>`. Fix every FAIL it reports. It writes `release/` and never uploads.

Choose defaults for small choices. List them in the report. Do not ask.

## Scene edit loop

Use it when the owner comments on a video that has a draft or a render, such as "scene 22, make the hint shorter".

1. Run `generate <spec> --draft` if the draft has no `scenes/` folder. It is in `output/<slug>/<episode>/draft/scenes/`.
2. Give the owner links to the scene files and `scenes.md`. Ask which scenes to edit.
3. For each named scene, read its section in `scenes.md`. It names the spec keys and the spoken lines.
4. Edit only those keys. Pack text stays on screen: change what is said with a `retold` key, and only there.
5. Run `generate <spec> --draft` again. It renders only the clips that the change touches.
6. Report its `scenes changed` line and link each changed scene file. If a scene that the owner did not name changed, say why.
7. A final render still needs a new spec approval. The owner runs `approve`.

Never pass `--fresh` to save doubt about one scene. Pass it only when a clip looks wrong, and report that as a cache fault.

## 3. Stop only here

1. A creative pick that the owner has not made. Ask once, with your recommended answer first.
2. The batch review, and the owner's read of the spec or script before the render.
3. The YouTube upload and the AI-use answer. Only the owner does these. Point to `release/upload.md` and the bundle `release/<episode>-youtube-upload.zip` (video, .srt captions, thumbnails and the text files).

## 4. Finish

Report in the usual four headings. Add the stage table, the defaults you chose and what the owner must watch or read.
