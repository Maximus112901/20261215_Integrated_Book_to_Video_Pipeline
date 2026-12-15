"""Run the command guard for agent tools other than Claude Code.

Usage: agent_adapter.py <antigravity|kiro|kilo>, with the tool's hook payload as JSON on stdin.

Claude Code calls guard_commands.py directly and covers file access with the rules in
``.claude/settings.json``. Other tools cannot read those rules, so this script translates their
payloads, reuses the shell rules from guard_commands.py and repeats the file rules for them.

How each tool hears the answer:

- antigravity: always exit 0 with a JSON ``decision`` (its hooks fail open on any other result).
  ``{}`` means no opinion, so the normal permission flow still applies.
- kiro: exit 2 with the reason on stderr blocks the call. Its hooks cannot prompt, so an "ask"
  also blocks and tells the agent to hand the action to the user.
- kilo: exit 2 blocks. An "ask" passes, because .kilo/kilo.jsonc holds the prompting rules.

It is text matching, not a sandbox. It fails closed: malformed input, a known tool whose argument
cannot be found, or an internal error blocks the call.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import guard_commands as guard  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PLATFORMS = ("antigravity", "kiro", "kilo")

SHELL = "shell"
READ = "read"
WRITE = "write"

# Tool name -> (kind, argument names that may hold the command or path). A tool that is not listed
# gets no opinion. Kiro and Kilo leave most argument names undocumented, hence the alternatives.
_PATH_KEYS = ("path", "Path", "filePath", "file_path", "targetFile")
_TOOLS: dict[str, dict[str, tuple[str, tuple[str, ...]]]] = {
    "antigravity": {
        "run_command": (SHELL, ("CommandLine",)),
        "read_file": (READ, ("Path",)),
        "write_file": (WRITE, ("Path",)),
        "edit_file": (WRITE, ("Path",)),
    },
    "kiro": {
        **{name: (SHELL, ("command",))
           for name in ("execute_bash", "execute_pwsh", "execute_cmd", "shell")},
        **{name: (READ, _PATH_KEYS) for name in ("read_file", "read", "fs_read", "fsRead")},
        **{name: (WRITE, _PATH_KEYS)
           for name in ("fs_write", "fs_append", "str_replace", "delete_file", "write", "fsWrite")},
    },
    "kilo": {
        "bash": (SHELL, ("command",)),
        "read": (READ, _PATH_KEYS),
        "edit": (WRITE, _PATH_KEYS),
        "write": (WRITE, _PATH_KEYS),
        "apply_patch": (WRITE, ("patchText",)),
    },
}

_PATCH_PATH = re.compile(
    r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)$", re.MULTILINE
)
_SECRET_NAME = re.compile(r"(?:\.env(?:\..+)?|.+\.(?:pem|key))", re.IGNORECASE)
_ENV_NAME = re.compile(r"\.env(?:\..+)?", re.IGNORECASE)
_DATABASE_NAME = re.compile(r".+\.(?:db|sqlite3?)", re.IGNORECASE)
# Editing these changes the guardrails or the dependencies, so the user decides.
_GUARDED = re.compile(
    r"(?:(?:\.claude|\.agents|\.kiro/hooks|\.kiro/skills|\.kilo|\.opencode|\.githooks)(?:/|$)"
    r"|(?:pyproject\.toml|uv\.lock)$)",
    re.IGNORECASE,
)
_DEPENDENCY = re.compile(
    rf"{guard._START}(?:uv\s+(?:add|remove)|pip\s+install)(?![\w-])", re.IGNORECASE | re.MULTILINE
)


def relative_path(path: str) -> str:
    """The path relative to the project root with forward slashes; unchanged when outside it."""
    text = path.replace("\\", "/")
    root = str(ROOT).replace("\\", "/")
    full = os.path.normpath(text if os.path.isabs(text) else f"{root}/{text}").replace("\\", "/")
    if full.lower().startswith(root.lower() + "/"):
        return full[len(root) + 1:]
    return full


def check_path(kind: str, path: str, protected: tuple[str, ...]) -> guard.Verdict | None:
    relative = relative_path(path)
    segments = [segment.lower() for segment in relative.split("/")]
    name = segments[-1]
    if kind == READ:
        if name != ".env.example" and (_SECRET_NAME.fullmatch(name) or "secrets" in segments):
            return guard.Verdict(guard.DENY, "Reading secret files is blocked.")
        return None
    if name != ".env.example" and _ENV_NAME.fullmatch(name):
        return guard.Verdict(guard.DENY, "Changing .env files is blocked.")
    if ".git" in segments:
        return guard.Verdict(guard.DENY, "Changing .git is blocked.")
    if _DATABASE_NAME.fullmatch(name):
        return guard.Verdict(guard.DENY, "Changing a database file is blocked.")
    for entry in protected:
        bare = entry.replace("\\", "/").strip("/").lower()
        if f"{relative.lower()}/".startswith(f"{bare}/"):
            return guard.Verdict(guard.DENY, f"{entry} is a protected path.")
    if _GUARDED.match(relative):
        return guard.Verdict(guard.ASK, f"{relative} is a guardrail or dependency file.")
    return None


def check_command(command: str, protected: tuple[str, ...]) -> guard.Verdict | None:
    verdict = guard.check_shell_command(command, protected)
    if verdict is None and _DEPENDENCY.search(command):
        return guard.Verdict(guard.ASK, "This changes the project's dependencies.")
    return verdict


def parse(platform: str, payload: dict) -> tuple[object, object]:
    """Return (tool name, arguments) from a platform's payload."""
    if platform == "antigravity":
        call = payload.get("toolCall")
        if not isinstance(call, dict):
            raise ValueError("toolCall is missing or not an object")
        return call.get("name"), call.get("args")
    if platform == "kiro":
        return payload.get("tool_name"), payload.get("tool_input")
    return payload.get("tool"), payload.get("args")


def evaluate(
    platform: str, payload: dict, protected: tuple[str, ...] | None = None
) -> guard.Verdict | None:
    name, arguments = parse(platform, payload)
    if not isinstance(name, str):
        raise ValueError("the tool name is missing")
    if name not in _TOOLS[platform]:
        return None
    kind, keys = _TOOLS[platform][name]
    if not isinstance(arguments, dict):
        raise ValueError(f"the arguments of {name} are missing")
    value = next((arguments[key] for key in keys if isinstance(arguments.get(key), str)), None)
    if value is None:
        raise ValueError(f"{name} has none of the expected arguments: {', '.join(keys)}")
    if protected is None:
        protected = guard.load_extra_paths()
    if kind == SHELL:
        return check_command(value, protected)
    paths = _PATCH_PATH.findall(value) if name == "apply_patch" else [value]
    if not paths:
        raise ValueError("the patch names no file")
    verdicts = [check_path(kind, path.strip(), protected) for path in paths]
    found = [verdict for verdict in verdicts if verdict is not None]
    return next((v for v in found if v.decision == guard.DENY), found[0] if found else None)


def respond(platform: str, verdict: guard.Verdict | None) -> int:
    """Answer in the platform's own protocol and return the exit code."""
    if platform == "antigravity":
        answer = {}
        if verdict is not None:
            decision = "deny" if verdict.decision == guard.DENY else "force_ask"
            answer = {"decision": decision, "reason": f"Guardrail: {verdict.reason}"}
        print(json.dumps(answer))
        return 0
    if verdict is None or (platform == "kilo" and verdict.decision == guard.ASK):
        return 0
    advice = ""
    if verdict.decision == guard.ASK:
        advice = " This needs the user's approval: ask them to do it themselves."
    print(f"Guardrail: {verdict.reason}{advice}", file=sys.stderr)
    return 2


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in PLATFORMS:
        print(f"usage: agent_adapter.py <{'|'.join(PLATFORMS)}>", file=sys.stderr)
        return 2
    platform = argv[0]
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("hook input is not a JSON object")
        verdict = evaluate(platform, payload)
    except Exception as error:  # Fail closed.
        verdict = guard.Verdict(guard.DENY, f"could not evaluate the call ({error})")
    return respond(platform, verdict)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
