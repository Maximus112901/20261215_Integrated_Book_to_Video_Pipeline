"""The book member's command gates, run by guard_commands.py. Each returns a deny reason or None.

They came from book/.claude/hooks/guard_commands.py. That copy stays, so a session opened inside
book/ is still guarded. Change both together.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path

from research_log import has_search

_LINE_CONTINUATION = re.compile(r"(?:`|\\)[ \t]*\r?\n")
_SEGMENT_SPLIT = re.compile(r"[;&|\n]")
_DB_OPTION = re.compile(r"(?<![\w-])--db(?![\w-])", re.IGNORECASE)

# The hand-typed door records `human`. An agent saving its own lists there would give a false "no"
# on the AI disclosure (domain rules, book ADR 0013). `--db` means a scratch database, which the
# run-app skill uses, so it is allowed. Whether `--db` is present is a negative test per command
# segment, which is clearer as code than as one regex.
_TYPE_LIST_CALL = re.compile(
    r"(?<![\w-])puzzlebook(?:\.cli|\.exe)?(?![\w-])[^;&|\n]*?(?<![\w-])type-list(?![\w-])",
    re.IGNORECASE,
)
TYPE_LIST_REASON = (
    "An agent must not save lists it wrote through the hand-typed door: type-list records them as "
    "human and the AI disclosure would wrongly say no. Save through the reply door "
    "(save-reply --chatbot 'Claude Code (<model id>)'). For a scratch check, spell out "
    "--db <scratch database> (book ADR 0013)."
)


def type_list_reason(command: str) -> str | None:
    """Deny `puzzlebook type-list` in a command segment that has no `--db` option."""
    joined = _LINE_CONTINUATION.sub(" ", command)
    for segment in _SEGMENT_SPLIT.split(joined):
        if _TYPE_LIST_CALL.search(segment) and not _DB_OPTION.search(segment):
            return TYPE_LIST_REASON
    return None


# A research brief that Claude Code writes needs a web search in the session first (book ADR 0013,
# 0039). A reply the owner carried back from claude.ai was searched there, so its writer name says
# so. `--db` does not exempt a save: a scratch book is still written from the web, not from memory.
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
    "'claude.ai (<model>)' (book ADR 0013, 0039)."
)
# `uv run --package puzzlebook puzzlebook <sub-command>` names the package before the program.
_PROGRAM_NAMES = frozenset({"puzzlebook", "puzzlebook.exe", "puzzlebook.cli"})
# Options whose next word is their value: the book's `--db`, and uv's options that name a folder
# or a package.
_VALUE_OPTIONS = frozenset({"--db", "--directory", "--project", "--package", "--with", "--python"})


def _subcommand(arguments: str) -> str | None:
    """The first word after `puzzlebook` that is neither an option nor the program name again."""
    skip_next = False
    for token in arguments.split():
        word = token.strip("\"'").lower()
        if skip_next:
            skip_next = False
        elif word in _VALUE_OPTIONS:
            skip_next = True
        elif not word.startswith("-") and word not in _PROGRAM_NAMES:
            return word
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


def research_reason(command: str, session_id: object) -> str | None:
    """Deny saving a brief that Claude wrote in a session where no WebSearch or WebFetch ran."""
    joined = _LINE_CONTINUATION.sub(" ", command)
    for segment in _SEGMENT_SPLIT.split(joined):
        if not _runs_a_program(segment):
            continue  # `echo` or a commit message only mentions the command
        for call in _PUZZLEBOOK_CALL.finditer(segment):
            if _saves_an_unsearched_brief(call.group(1)) and not has_search(session_id):
                return RESEARCH_REASON
    return None


# A saved case or picture phrase cannot be replaced (provenance is append-only and there is no edit
# command), so the only undo is a database backup taken before it.
BACKUP_GATED = frozenset({"save-cases", "save-illustrations"})
BACKUP_MAX_AGE_SECONDS = 30 * 60
BACKUP_REASON = (
    "A saved case or picture phrase cannot be replaced, and a database backup is the only undo. No "
    "backup from the last 30 minutes was found in book/backups/. Run .\\book\\scripts\\backup-db.ps1, "
    "then retry (content skill, Step 3b)."
)


def backup_folder() -> Path:
    # The override is for tests; the real hook looks in book/backups/.
    override = os.environ.get("PUZZLEBOOK_BACKUP_DIR")
    return Path(override) if override else Path(__file__).resolve().parents[2] / "book" / "backups"


def _has_recent_backup(now: float) -> bool:
    folder = backup_folder()
    if not folder.is_dir():
        return False
    return any(
        now - backup.stat().st_mtime <= BACKUP_MAX_AGE_SECONDS for backup in folder.glob("*.db")
    )


def backup_reason(command: str, now: float | None = None) -> str | None:
    """Deny `save-cases` or `save-illustrations` on the real database when no backup is fresh."""
    joined = _LINE_CONTINUATION.sub(" ", command)
    for segment in _SEGMENT_SPLIT.split(joined):
        if not _runs_a_program(segment) or _DB_OPTION.search(segment):
            continue
        for call in _PUZZLEBOOK_CALL.finditer(segment):
            if _subcommand(call.group(1)) in BACKUP_GATED and not _has_recent_backup(
                time.time() if now is None else now
            ):
                return BACKUP_REASON
    return None
