---
name: commit-message
description: Draft a concise git commit message from the actual changes and the conversation that produced them. Use when the user asks for a commit message, or to summarize the work so far for a commit.
disable-model-invocation: true
model: haiku
---

# Commit Message

Write one commit message for the current uncommitted changes, then commit it without asking for confirmation. Invoking this skill is the user's request to commit. Never push.

## Steps

1. Run `git status --short` and `git diff HEAD --stat`, then read the diff for anything the stat does not explain. Include untracked files, since `git diff` omits them.
2. Update the roadmap status first, following "Roadmap status" below, so the update is part of the diff and of the commit.
3. Run `git log -8 --format=%s` and match the subject style in use.
4. Use the conversation only to learn **why** the change was made and what was decided. The diff is the source of truth for **what** changed. If they disagree (a change discussed but not made, or made but not discussed), follow the diff and mention the mismatch.
5. Separate unrelated changes. If the diff holds more than one logical change, make one commit per change, with its own message and its own files, instead of one vague umbrella message.
6. Draft the message in the Format below, then run the Length check and fix anything it reports.

## Roadmap status

Before drafting the message, make sure `docs/ROADMAP.md` (the Status section) matches the work being committed. The status is the next session's resume point, so a commit that changes what is built, verified or next must not leave it stale.

- **Update it when** the change builds, removes or changes something a reader of the roadmap would look for: a feature, command, schema version, ADR, test count, a known gap, or the next step. Edit the existing bullet for that work if there is one; otherwise add one bullet. Keep it short; do not rewrite other bullets.
- **Write only what is true.** Describe what is built, and what was checked in this session, and list what was not verified or not done. Never record a test or check as passed unless it ran in this session. Do not describe planned work as done.
- **Leave it alone when** the diff is a pure tweak with no status impact (typo, formatting, a refactor with no behaviour change), or already contains a `docs/ROADMAP.md` change that covers the work. Then say "Roadmap: no change needed" in the notes below the message.
- **Commit it together** with the work it describes: add `docs/ROADMAP.md` to the files staged in "Commit", and mention in the notes below the message that the roadmap was updated and what the bullet says. If the user wants the roadmap in its own commit, split it as in step 5.
- Do not touch `session_log/`.

## Format

- **Subject:** imperative mood, capitalized, no trailing period. Aim for 50 characters or fewer; 72 is a hard ceiling, not a target. Say what the change does, not how (`Add ...`, `Fix ...`, `Replace ...`). If it runs past 50, cut words: drop articles, file and function names, and any second clause ("... and ..."). A second clause belongs in a body bullet, or in a separate commit.
- **Body:** optional. Skip it for a small change the subject fully explains. Otherwise, after one blank line:
  - At most one short lead-in sentence (two lines at most) giving the reason, when the reason is not obvious.
  - Then bullet points (`- `), one change or consequence per bullet, one or two lines each. Indent continuation lines by two spaces. Two to six bullets is normal; needing more suggests splitting the commit.
  - Optionally, a closing line for a limitation or anything unverified (`Not verified: ...`, `No behavior change.`).
  - Hard-wrap every line at 72 characters. Never write a prose paragraph of three or more lines. Never list files one by one. Do not write internal sequence labels such as "Step 3".
- **Attribution:** end the message with the attribution line given in the session's system reminder, when there is one. Do not invent one.

Example:

```text
Record provenance with each LLM word list

A wrong AI disclosure can get a book blocked, so the answer must come
from a record, not from memory.

- llm.py writes a ProvenanceEvent in the same transaction as the
  pasted list.
- A later human edit adds an event but never changes the first source.
- disclosure.py answers "yes" when any text item's first event is llm.

Not verified: the KDP question wording against the live upload form.
```

## Length check

Before showing the message, save it to a file in the scratchpad and check it. The check must print nothing; if it prints anything, shorten the message and check again:

```powershell
$lines = Get-Content $msgFile
if ($lines[0].Length -gt 50) { "subject: $($lines[0].Length) chars" }
$lines | Select-Object -Skip 1 | Where-Object { $_.Length -gt 72 -and $_ -notmatch '^Co-Authored-By:' } | ForEach-Object { "too long ($($_.Length)): $_" }
```

If the commit changes `docs/ROADMAP.md`, also check the Status section stays within its 15-line limit (blank lines not counted). The check must print nothing:

```powershell
$status = (Get-Content docs/ROADMAP.md -Raw) -split '(?m)^## ' | Where-Object { $_ -like 'Status*' }
$count = @($status -split "`n" | Select-Object -Skip 1 | Where-Object { $_.Trim() }).Count
if ($count -gt 15) { "roadmap status is $count lines; trim it to 15" }
```

A subject of 51 to 72 characters is acceptable only when no shorter wording keeps the meaning. Say so in the notes below the message.

## Guidelines

- Name only what is in the diff. Never claim tests passed, a bug is fixed, or behavior is verified unless that was actually run in this session. Put unverified behavior in the body as a limitation.
- Do not describe the conversation itself ("as discussed", "per the user").
- Never include secrets, credentials, or `.env` contents. If the diff appears to contain any, do not commit: flag it and stop.
- Mention documentation changes only when they are part of the point (a new ADR, a changed contract). Do not list every touched file.

## Output

Show the message in a single fenced block, then commit it. Below the block, in one or two lines, note anything the user should know: files that look unintentional, a subject over 50 characters, or unverified behavior.

## Commit

Do not ask for confirmation. Commit straight after the Length check passes. If the diff holds files that look unintentional (build output, caches, `.env`, `session_log/`), leave them out of the commit and say so in the notes; stop without committing only when a secret may be in the diff.

1. Run `git rev-parse --show-toplevel` to confirm the repository root.
2. Stage only the files that belong to the message, by explicit path. Never use `git add -A` or `git add .`, and never stage `session_log/`, secrets, or files flagged in the notes above.
3. Commit with the message, passing it through a single-quoted PowerShell here-string (or `git commit -F` with the scratchpad file) so `$` and backticks are not expanded.
4. Report with one short line: the short hash and subject. Say nothing more on success, with no recap of the message, file list, or push reminder. Only if the commit fails or a hook fails, report the failure and fix the cause; do not use `--no-verify`.
5. Do not push.
