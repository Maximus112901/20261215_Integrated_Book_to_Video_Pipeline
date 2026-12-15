"""PreToolUse guardrail: deny destructive shell commands, and ask before a push.

Claude Code runs this before every Bash and PowerShell call, in the main session and in subagents.
It reads the hook JSON from stdin and prints a permission decision:

- ``deny``: the call is blocked and the reason is returned to the agent.
- ``ask``: the user is prompted, even in auto mode.
- no output: no opinion; the normal permission mode decides (so commits, single deletes, and
  other ordinary commands are not interrupted).

It is a second layer behind the rules in ``.claude/settings.json``. The rules match
the command text Claude writes; this hook also sees wrappers such as ``bash -c "..."``, path
prefixes such as ``/bin/rm``, and PowerShell aliases. File edits are not checked here: protected
paths are covered by ``Edit`` deny rules in settings. It is text matching, not a sandbox (native
Windows has none), so an obfuscated command can still get past it. It fails closed: malformed
input or an internal error exits with code 2, which blocks the call.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

# The hook runs as a script, so its own folder is on the path; tests load it by file location.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from research_log import has_search  # noqa: E402

DENY = "deny"
ASK = "ask"

SHELL_TOOLS = frozenset({"Bash", "PowerShell"})


@dataclass(frozen=True)
class Verdict:
    decision: str
    reason: str


@dataclass(frozen=True)
class Rule:
    decision: str
    pattern: re.Pattern[str]
    reason: str


# Patterns are anchored to command position (after a separator, a subshell, a wrapper, or inside
# `bash -c "..."`). That way a commit message or echoed text that merely mentions a dangerous
# command does not trip the guard.
_RUNNER = r"(?:(?:bash|sh|zsh|pwsh|powershell|cmd)(?:\.exe)?\s+(?:-\S+\s+|/[ck]\s+)*[\"']?)"
_WRAPPER = r"(?:(?:sudo|command|exec|time|nohup|env|xargs|call)\s+(?:-\S+\s+)*|[a-z_]\w*=\S*\s+)*"
_START = rf"(?:^|[;&|({{\n]|\$\(|-exec\s|{_RUNNER})\s*{_WRAPPER}(?:\S*[/\\])?"
# Rest of the current command segment, so a flag must belong to the same command.
_SEG = r"[^;&|\n]*"

_GIT = rf"{_START}git(?:\.exe)?(?:\s+-C\s+\S+|\s+-c\s+\S+|\s+--[\w-]+(?:=\S+)?)*\s+"

# Delete commands across bash, cmd, and PowerShell (including aliases).
_DELETE_CMDS = r"(?:rmdir|remove-item|erase|del|rm|ri|rd)(?![\w-])"
# Recursive or forced: unix clusters (-rf, -fr), PowerShell -Recurse/-Force and their short
# forms, and cmd /s and /f. The 1-4 letter limit keeps -Verbose and -Confirm:$false out.
_DESTRUCTIVE_FLAG = (
    r"(?:-(?=[a-z]{1,4}(?![\w:-]))[a-z]*[rf][a-z]*|-recurse|-force|--recursive|--force|/[sf])"
    r"(?![\w-])"
)

# Paths agents must not change (CLAUDE.md domain rules: secrets, owner notes, the local database).
_PROTECTED = (
    r"(?:session_log|(?<![\w.-])\.git[/\\]"
    r"|(?<![\w.-])\.env(?!\.example)(?![\w-])|\.(?:db|sqlite3?)(?![\w-]))"
)
_MUTATORS = (
    r"(?:rmdir|remove-item|rename-item|set-content|add-content|clear-content|out-file|new-item"
    r"|move-item|erase|truncate|touch|tee|del|rm|ri|rd|mv|move|mi|rni|ren|sc|ac|ni"
    r"|sed\s+-i\S*|git\s+(?:add|rm|mv|stash))(?![\w-])"
)
_COPIERS = r"(?:copy-item|robocopy|xcopy|copy|cpi|cp)(?![\w-])"
_REDIRECT = r"(?<![\d&])>{1,2}\s*[\"']?\S*"
_SHELL_READERS = r"(?:get-content|select-string|findstr|cat|type|head|tail|more|less|grep|rg|gc|sls)(?![\w-])"


def _rule(decision: str, pattern: str, reason: str) -> Rule:
    return Rule(decision, re.compile(pattern, re.IGNORECASE | re.MULTILINE), reason)


SHELL_RULES: tuple[Rule, ...] = (
    # --- Deletion ---
    _rule(DENY, rf"{_START}{_DELETE_CMDS}\s+(?:{_SEG}?\s)?{_DESTRUCTIVE_FLAG}",
          "Recursive or forced delete is blocked. Delete specific files one at a time."),
    _rule(DENY, rf"{_START}find\b{_SEG}\s-delete(?![\w-])|-exec\s+(?:\S*[/\\])?rm(?![\w-])",
          "Bulk delete through find is blocked."),
    _rule(DENY, r"shutil\.rmtree|os\.removedirs|\[io\.directory\]::delete",
          "Recursive delete through a script is blocked."),
    # --- Git: rewriting or discarding work ---
    _rule(DENY, rf"{_GIT}push{_SEG}\s(?:-[a-z]*[fd][a-z]*|--force\S*|--delete|--mirror|--prune|\+\S|:\S)",
          "Force-push, branch deletion, and mirror pushes are blocked."),
    _rule(DENY, rf"{_GIT}reset{_SEG}--hard", "git reset --hard discards work and is blocked."),
    _rule(DENY, rf"{_GIT}clean{_SEG}\s(?:-[a-z]*f[a-z]*|--force)",
          "git clean -f deletes untracked files and is blocked."),
    _rule(DENY, rf"{_GIT}branch{_SEG}\s(?-i:-[a-zA-Z]*D[a-zA-Z]*)(?![\w-])",
          "git branch -D force-deletes a branch and is blocked."),
    _rule(DENY, rf"{_GIT}checkout{_SEG}\s(?:-f|--force|--\s+\S|\.(?:\s|$))",
          "git checkout that overwrites working-tree files is blocked."),
    _rule(DENY, rf"{_GIT}restore(?![\w-])(?!{_SEG}\s(?:--staged|-S)(?![\w-]))",
          "git restore of the working tree discards changes and is blocked."),
    _rule(DENY, rf"{_GIT}stash\s+(?:drop|clear)", "Dropping stashes is blocked."),
    _rule(DENY, rf"{_GIT}(?:filter-branch|filter-repo)", "History rewriting is blocked."),
    _rule(DENY, rf"{_GIT}reflog\s+(?:expire|delete)", "Expiring the reflog is blocked."),
    _rule(DENY, rf"{_GIT}gc{_SEG}--prune", "Pruning git objects is blocked."),
    _rule(DENY, rf"{_GIT}update-ref\s+-d", "Deleting refs is blocked."),
    _rule(ASK, rf"{_GIT}push(?![\w-])", "git push publishes commits."),
    # --- System, data, and publishing ---
    _rule(DENY, rf"{_START}(?:format(?:\.com)?\s+[a-z]:|format-volume|diskpart|clear-disk"
                rf"|initialize-disk|remove-partition|mkfs(?:\.\w+)?|fdisk|bcdedit)",
          "Disk formatting and partitioning are blocked."),
    _rule(DENY, rf"{_START}dd\s{_SEG}\bof=", "dd writing to a target is blocked."),
    _rule(DENY, rf"{_START}(?:shutdown|restart-computer|stop-computer|logoff)(?![\w-])",
          "Shutting down or restarting the machine is blocked."),
    _rule(DENY, rf"{_START}(?:reg\s+delete|set-executionpolicy)(?![\w-])",
          "Registry deletes and execution-policy changes are blocked."),
    _rule(DENY, rf"{_START}docker{_SEG}\s(?:system|volume|image|container|network|builder)\s+prune",
          "Docker prune commands are blocked."),
    _rule(DENY, rf"{_START}docker{_SEG}\svolume\s+rm", "Removing Docker volumes is blocked."),
    _rule(DENY, rf"{_START}docker(?:\s+compose|-compose)?{_SEG}\sdown{_SEG}\s(?:-v|--volumes)(?![\w-])",
          "docker compose down -v deletes the data volume and is blocked."),
    _rule(DENY, rf"{_START}(?:uv|npm|pnpm|yarn|poetry|twine)\s+(?:publish|upload)(?![\w-])",
          "Publishing packages is blocked."),
    _rule(DENY, rf"{_START}gh\s+repo\s+(?:delete|archive)|{_START}gh\s+api{_SEG}-X\s*DELETE",
          "Deleting or archiving GitHub resources is blocked."),
    _rule(DENY, r"(?:curl|wget)\b[^\n]*\|\s*(?:sudo\s+)?(?:ba|z)?sh(?![\w-])"
                r"|(?:iwr|irm|invoke-webrequest|invoke-restmethod)\b[^\n]*\|\s*(?:iex|invoke-expression)"
                r"|(?:iex|invoke-expression)\b[^\n]*(?:iwr|irm|invoke-webrequest|invoke-restmethod|downloadstring)",
          "Running downloaded scripts directly is blocked."),
    _rule(ASK, r"\bsqlite3\b[^\n]*\b(?:drop|delete|truncate)\b", "This SQL removes data."),
    # --- Protected paths: writes are blocked, reads stay allowed ---
    _rule(DENY, rf"{_START}{_MUTATORS}{_SEG}{_PROTECTED}",
          "Changing session_log, .git, .env, or the local database is blocked."),
    _rule(DENY, rf"{_REDIRECT}{_PROTECTED}",
          "Redirecting output into a protected path is blocked."),
    _rule(DENY, rf"{_START}{_SHELL_READERS}{_SEG}(?<![\w.-])\.env(?!\.example)(?![\w-])",
          "Reading secret files through the shell is blocked."),
    _rule(ASK, rf"{_START}{_COPIERS}{_SEG}{_PROTECTED}", "This copies into or out of a protected path."),
)


# The hand-typed door records `human`. An agent saving its own lists there would give a false "no"
# on the AI disclosure (CLAUDE.md domain rules, ADR 0013). `--db` means a scratch database, which
# the run-app skill uses, so it is allowed. Whether `--db` is present is a negative test per
# command segment, which is clearer as code than as one regex.
_TYPE_LIST_CALL = re.compile(
    r"(?<![\w-])puzzlebook(?:\.cli|\.exe)?(?![\w-])[^;&|\n]*?(?<![\w-])type-list(?![\w-])",
    re.IGNORECASE,
)
_DB_OPTION = re.compile(r"(?<![\w-])--db(?![\w-])", re.IGNORECASE)
_LINE_CONTINUATION = re.compile(r"(?:`|\\)[ \t]*\r?\n")
_SEGMENT_SPLIT = re.compile(r"[;&|\n]")
TYPE_LIST_REASON = (
    "An agent must not save lists it wrote through the hand-typed door: type-list records them as "
    "human and the AI disclosure would wrongly say no. Save through the reply door "
    "(save-reply --chatbot 'Claude Code (<model id>)'). For a scratch check, spell out "
    "--db <scratch database> (ADR 0013)."
)


def check_type_list(command: str) -> Verdict | None:
    """Deny `puzzlebook type-list` in a command segment that has no `--db` option."""
    joined = _LINE_CONTINUATION.sub(" ", command)
    for segment in _SEGMENT_SPLIT.split(joined):
        if _TYPE_LIST_CALL.search(segment) and not _DB_OPTION.search(segment):
            return Verdict(DENY, TYPE_LIST_REASON)
    return None


# A research brief that Claude Code writes needs a web search in the session first (ADR 0013, 0039).
# A reply the owner carried back from claude.ai was searched there, so its writer name says so.
# Later steps are guarded in code: content/llm.py makes no prompt without a stored brief.
# `--db` does not exempt a save: a scratch book is still written from the web, not from memory.
# The sub-command is the first word after `puzzlebook` that is not an option.
_PUZZLEBOOK_CALL = re.compile(
    r"(?<![\w-])puzzlebook(?:\.cli|\.exe)?(?![\w-])([^;&|\n]*)", re.IGNORECASE
)
# argparse accepts a shortened option, so every prefix of --file counts as it.
_FILE_OPTION = re.compile(r"(?<![\w-])--f(?:i(?:le?)?)?(?![\w-])")
_CHECK_OPTION = re.compile(r"(?<![\w-])--check(?![\w-])")
_WRITER_OPTION = re.compile(r"""(?<![\w-])--chatbot(?:\s+|=)(?:"([^"]*)"|'([^']*)'|(\S+))""")
RESEARCH_REASON = (
    "Research the niche first. No web search ran in this session, so you cannot save a brief you "
    "wrote. Use WebSearch and WebFetch on the niche (the query holds the niche only, no owner "
    "details). If the owner brought this reply from claude.ai, say so in --chatbot, for example "
    "'claude.ai (<model>)' (ADR 0013, 0039)."
)


def _subcommand(arguments: str) -> str | None:
    skip_next = False
    for token in arguments.split():
        if skip_next:
            skip_next = False
        elif token.lower() == "--db":
            skip_next = True
        elif not token.startswith("-"):
            return token.strip("\"'").lower()
    return None


# A segment can run puzzlebook only if it starts with a launcher or with puzzlebook itself.
_LAUNCHERS = frozenset(
    "uv uvx python python3 py pwsh powershell bash sh cmd env call sudo time nohup exec command"
    .split()
)


def _runs_a_program(segment: str) -> bool:
    words = segment.strip().lstrip("\"'(").split()
    if not words:
        return False
    first = words[0].strip("\"'").replace("\\", "/").rsplit("/", 1)[-1].lower()
    return first.removesuffix(".exe") in _LAUNCHERS or first.startswith("puzzlebook")


def _saves_an_unsearched_brief(arguments: str) -> bool:
    if _subcommand(arguments) != "research-brief":
        return False
    if not _FILE_OPTION.search(arguments) or _CHECK_OPTION.search(arguments):
        return False  # showing or checking a brief stores nothing
    writers = _WRITER_OPTION.findall(arguments)
    name = "".join(writers[-1]) if writers else ""  # argparse keeps the last one given
    return "claude.ai" not in name.lower()


def check_research_gate(command: str, session_id: object) -> Verdict | None:
    """Deny saving a brief that Claude wrote in a session where no WebSearch or WebFetch ran."""
    joined = _LINE_CONTINUATION.sub(" ", command)
    for segment in _SEGMENT_SPLIT.split(joined):
        if not _runs_a_program(segment):
            continue  # `echo` or a commit message only mentions the command
        for call in _PUZZLEBOOK_CALL.finditer(segment):
            if _saves_an_unsearched_brief(call.group(1)) and not has_search(session_id):
                return Verdict(DENY, RESEARCH_REASON)
    return None


# A saved case or picture phrase cannot be replaced (provenance is append-only and there is no edit
# command), so the only undo is a database backup taken before it. `--db` means a scratch database,
# as for type-list.
BACKUP_GATED = frozenset({"save-cases", "save-illustrations"})
BACKUP_MAX_AGE_SECONDS = 30 * 60
BACKUP_REASON = (
    "A saved case or picture phrase cannot be replaced, and a database backup is the only undo. No "
    "backup from the last 30 minutes was found in backups/. Run .\\scripts\\backup-db.ps1, then "
    "retry (content skill, Step 3b)."
)


def backup_folder() -> Path:
    # The override is for tests; the real hook looks in the repository's backups/ folder.
    override = os.environ.get("PUZZLEBOOK_BACKUP_DIR")
    return Path(override) if override else Path(__file__).resolve().parents[2] / "backups"


def _has_recent_backup(now: float) -> bool:
    folder = backup_folder()
    if not folder.is_dir():
        return False
    return any(
        now - backup.stat().st_mtime <= BACKUP_MAX_AGE_SECONDS for backup in folder.glob("*.db")
    )


def check_backup_before_cases(command: str, now: float | None = None) -> Verdict | None:
    """Deny `save-cases` or `save-illustrations` on the real database when no backup is fresh."""
    joined = _LINE_CONTINUATION.sub(" ", command)
    for segment in _SEGMENT_SPLIT.split(joined):
        if not _runs_a_program(segment) or _DB_OPTION.search(segment):
            continue
        for call in _PUZZLEBOOK_CALL.finditer(segment):
            if _subcommand(call.group(1)) in BACKUP_GATED and not _has_recent_backup(
                time.time() if now is None else now
            ):
                return Verdict(DENY, BACKUP_REASON)
    return None


def check_shell_command(command: str, session_id: object = None) -> Verdict | None:
    """Return the strictest verdict for a command: a deny beats an ask."""
    for verdict in (
        check_type_list(command),
        check_research_gate(command, session_id),
        check_backup_before_cases(command),
    ):
        if verdict is not None:
            return verdict
    first_ask: Verdict | None = None
    for rule in SHELL_RULES:
        if not rule.pattern.search(command):
            continue
        if rule.decision == DENY:
            return Verdict(DENY, rule.reason)
        first_ask = first_ask or Verdict(ASK, rule.reason)
    return first_ask


def evaluate(payload: dict) -> Verdict | None:
    tool_name = payload.get("tool_name")
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        raise ValueError("tool_input is missing or not an object")
    if tool_name in SHELL_TOOLS:
        command = tool_input.get("command")
        if not isinstance(command, str):
            raise ValueError("tool_input.command is missing or not a string")
        return check_shell_command(command, payload.get("session_id"))
    return None  # Other tools, including file edits, are covered by settings.json rules.


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("hook input is not a JSON object")
        verdict = evaluate(payload)
    except Exception as error:  # Fail closed: an unreadable call is not allowed through.
        print(f"guard_commands: blocked, could not evaluate the call ({error})", file=sys.stderr)
        return 2
    if verdict is not None:
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": verdict.decision,
                "permissionDecisionReason": f"Guardrail: {verdict.reason}",
            }
        }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
