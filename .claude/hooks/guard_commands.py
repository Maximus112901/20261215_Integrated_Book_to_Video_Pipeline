"""PreToolUse guardrail: deny destructive shell commands, and ask before a push.

Claude Code runs this before every Bash and PowerShell call, in the main session and in subagents.
It reads the hook JSON from stdin and prints a permission decision:

- ``deny``: the call is blocked and the reason is returned to the agent.
- ``ask``: the user is prompted, even in auto mode.
- no output: no opinion; the normal permission mode decides (so commits, single deletes, and
  other ordinary commands are not interrupted).

It is a second layer behind the rules in ``.claude/settings.json``. The rules match the command
text Claude writes; this hook also sees wrappers such as ``bash -c "..."``, path prefixes such as
``/bin/rm``, and PowerShell aliases. File edits are not checked here: protected paths are covered
by ``Edit`` deny rules in settings. It is text matching, not a sandbox, so an obfuscated command
can still get past it. It fails closed: malformed input, an unreadable config, or an internal
error exits with code 2, which blocks the call.

The book member's gates (type-list, research before a brief, backup before cases) are in
``book_gates.py``.

Protected paths: ``.git/``, ``.env`` (not ``.env.example``) and database files are always
protected. Add more in
``protected_paths.json`` next to this file, a JSON list such as ``["templates", "data/raw"]``.
Shell writes to them are denied; reads stay allowed.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

# The hook runs as a script, so its own folder is on the path; tests load it by file location.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import book_gates  # noqa: E402

DENY = "deny"
ASK = "ask"

SHELL_TOOLS = frozenset({"Bash", "PowerShell"})
CONFIG_PATH = Path(__file__).resolve().parent / "protected_paths.json"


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

_ENV_FILE = r"(?<![\w.-])\.env(?!\.example)(?![\w-])"
_DATABASE_FILE = r"\.(?:db|sqlite3?)(?![\w-])"
_ALWAYS_PROTECTED = (r"(?<![\w.-])\.git[/\\]", _ENV_FILE, _DATABASE_FILE)
_MUTATORS = (
    r"(?:rmdir|remove-item|rename-item|set-content|add-content|clear-content|out-file|new-item"
    r"|move-item|erase|truncate|touch|tee|del|rm|ri|rd|mv|move|mi|rni|ren|sc|ac|ni"
    r"|sed\s+-i\S*|git\s+(?:add|rm|mv|stash))(?![\w-])"
)
_COPIERS = r"(?:copy-item|robocopy|xcopy|copy|cpi|cp)(?![\w-])"
_REDIRECT = r"(?<![\d&])>{1,2}\s*[\"']?\S*"
_SHELL_READERS = (
    r"(?:get-content|select-string|findstr|cat|type|head|tail|more|less|grep|rg|gc|sls)(?![\w-])"
)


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
    # --- Git: staging and hooks (commit skill) ---
    _rule(DENY, rf"{_GIT}add{_SEG}\s(?:(?-i:-A)|--all|\.(?=[\s\"']|$))",
          "Stage files by explicit path; git add -A and git add . are blocked."),
    _rule(DENY, rf"{_GIT}(?:commit|push|merge|rebase|cherry-pick|am){_SEG}\s--no-verify(?![\w-])"
                rf"|{_GIT}commit{_SEG}\s-[a-z]*n[a-z]*(?![\w-])",
          "Skipping git hooks (--no-verify, commit -n) is blocked. Fix the cause instead."),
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
    # --- Secrets: reading a .env through the shell is blocked ---
    _rule(DENY, rf"{_START}{_SHELL_READERS}{_SEG}{_ENV_FILE}",
          "Reading secret files through the shell is blocked."),
)


def _path_pattern(path: str) -> str:
    """Regex for one protected path; `/` and `\\` both match so Windows spellings are caught."""
    segments = [segment for segment in re.split(r"[/\\]+", path) if segment]
    if not segments:
        raise ValueError("protected path is empty")
    body = r"[/\\]".join(re.escape(segment) for segment in segments)
    return rf"(?<![\w.-]){body}(?![\w-])"


def protected_rules(extra_paths: tuple[str, ...] = ()) -> tuple[Rule, ...]:
    """Rules for writes into protected paths: the built-in ones plus the configured ones."""
    alternatives = _ALWAYS_PROTECTED + tuple(_path_pattern(path) for path in extra_paths)
    protected = "(?:" + "|".join(alternatives) + ")"
    return (
        _rule(DENY, rf"{_START}{_MUTATORS}{_SEG}{protected}",
              "Changing .git, .env, a database, or a path listed in protected_paths.json is blocked."),
        _rule(DENY, rf"{_REDIRECT}{protected}",
              "Redirecting output into a protected path is blocked."),
        _rule(ASK, rf"{_START}{_COPIERS}{_SEG}{protected}",
              "This copies into or out of a protected path."),
    )


def load_extra_paths(config_path: Path = CONFIG_PATH) -> tuple[str, ...]:
    """Read the configured paths. A missing file means none; a malformed one raises (fail closed)."""
    if not config_path.exists():
        return ()
    paths = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(paths, list) or not all(isinstance(path, str) for path in paths):
        raise ValueError("protected_paths.json must be a JSON list of strings")
    return tuple(paths)


def check_shell_command(
    command: str, extra_paths: tuple[str, ...] | None = None, session_id: object = None
) -> Verdict | None:
    """Return the strictest verdict for a command: a deny beats an ask."""
    reason = (
        book_gates.type_list_reason(command)
        or book_gates.research_reason(command, session_id)
        or book_gates.backup_reason(command)
    )
    if reason:
        return Verdict(DENY, reason)
    if extra_paths is None:
        extra_paths = load_extra_paths()
    first_ask: Verdict | None = None
    for rule in SHELL_RULES + protected_rules(extra_paths):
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
        return check_shell_command(command, session_id=payload.get("session_id"))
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
