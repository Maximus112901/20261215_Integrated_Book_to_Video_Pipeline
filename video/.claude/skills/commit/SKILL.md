---
name: commit
description: Update the roadmap and other status documents, then commit the current changes with a concise message drawn from the actual diff and the conversation. Use when the user asks to commit, or to summarize the work so far for a commit.
disable-model-invocation: true
model: haiku
---

# Commit

Update the status documents the change affects, write one commit message for the current uncommitted changes, and commit them without asking for confirmation. Never push.

## Steps

0. Update status documents first, so they land in the same commit. Edit only what the change actually affects:
   - `docs/ROADMAP.md`: rewrite the "Status and resume point" section per its own header (date, done, next, open questions, not verified), and tick or move any phase or milestone the change completes.
   - `docs/BACKLOG.md`: move an item to the roadmap when it was planned, or remove it when done. Add ideas that surfaced.
   - `README.md`, `docs/ARCHITECTURE.md`, `docs/RISKS.md`, an ADR: only when the change alters usage, a component or stored format, a risk, or a decision.
   Skip any file that does not exist. Never invent progress: state only what the diff and the session show.
1. Run `git status --short` and `git diff HEAD --stat`, then read the diff for anything the stat does not explain. Include untracked files, since `git diff` omits them.
2. Run `git log -8 --format=%s` and match the subject style in use.
3. Use the conversation only to learn **why** the change was made and what was decided. The diff is the source of truth for **what** changed. If they disagree (a change discussed but not made, or made but not discussed), follow the diff and mention the mismatch.
4. Separate unrelated changes. If the diff holds more than one logical change, say so and offer one message per change, with the files for each, instead of one vague umbrella message.
5. Draft the message in the Format below, then run the Length check and fix anything it reports.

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
Scope records to a user with a migration

Another user's record must be invisible, not just hidden in the UI.

- records get user_id; a content hash is unique per user.
- A composite foreign key stops a child row pointing at another
  user's record.
- An old database is copied to <db>.bak first, then rebuilt in one
  transaction and rolled back if a check fails.
```

## Length check

The commit-msg hook rejects a subject over 72 characters, a lowercase or period-ended subject, a body line over 72, and "Step N" labels, but only warns above 50. Still check before committing: save it to a file in the scratchpad and check it. The check must print nothing; if it prints anything, shorten the message and check again:

```powershell
$lines = Get-Content $msgFile
if ($lines[0].Length -gt 50) { "subject: $($lines[0].Length) chars" }
$lines | Select-Object -Skip 1 | Where-Object { $_.Length -gt 72 -and $_ -notmatch '^Co-Authored-By:' } | ForEach-Object { "too long ($($_.Length)): $_" }
```

A subject of 51 to 72 characters is acceptable only when no shorter wording keeps the meaning. Say so in the notes below the message.

## Guidelines

- Name only what is in the diff. Never claim tests passed, a bug is fixed, or behavior is verified unless that was actually run in this session. Put unverified behavior in the body as a limitation.
- Do not describe the conversation itself ("as discussed", "per the user").
- Never include secrets, credentials, or `.env` contents. If the diff appears to contain any, flag it before suggesting a commit.
- Mention documentation changes only when they are part of the point (a new ADR, a changed contract). Do not list every touched file.

## Output

Commit first, then report only the one-line result below. Mention anything the user should know in one or two extra lines: files left out, status documents changed, or unverified behavior.

## Commit

Do not ask for confirmation; commit directly. If the diff holds several logical changes, make one commit per change. If it appears to contain secrets, do not commit that file; flag it instead.

1. Run `git rev-parse --show-toplevel` to confirm the repository root.
2. Stage only the files that belong to each message, by explicit path (including the status documents you updated). Never use `git add -A` or `git add .`, and never stage secrets, personal notes, or files flagged in the notes above.
3. Commit with the message, passing it through a single-quoted PowerShell here-string so `$` and backticks are not expanded.
4. Report with one short line: the short hash and subject. Say nothing more on success, with no recap of the message, file list, or push reminder. Only if the commit fails or a hook fails, report the failure and fix the cause; do not use `--no-verify`.
5. Do not push.
