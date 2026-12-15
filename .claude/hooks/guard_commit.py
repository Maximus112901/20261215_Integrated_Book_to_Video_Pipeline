"""PreToolUse guardrail: deny a `git commit` that would commit a secret.

Runs before every Bash and PowerShell call. For a `git commit` it looks at what the commit would
contain (the staged diff, plus tracked changes when `-a` is used) and denies it when a staged
path looks like a secret file (.env, *.pem, *.key, a private key, secrets/) or an added line
looks like a credential (private key block, cloud or API token, quoted password assignment).

With ``--pre-commit`` it runs as a git hook instead, so the same check covers every agent tool and
hand-typed commits: it reads the staged diff and exits 1 on a finding.

It is pattern matching, not a secret scanner: it catches the common, careless cases. It fails
closed: malformed input or a failing `git` exits with code 2, which blocks the call.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

SHELL_TOOLS = frozenset({"Bash", "PowerShell"})

_COMMIT = re.compile(
    r"(?:^|[;&|({\n]|\$\(|\s)git(?:\.exe)?(?:\s+-C\s+\S+|\s+-c\s+\S+|\s+--[\w-]+(?:=\S+)?)*"
    r"\s+commit(?![\w-])",
    re.IGNORECASE,
)
_ALL_FLAG = re.compile(r"\s(?:--all|-[a-zA-Z]*a[a-zA-Z]*)(?![\w-])")

_SECRET_PATHS = re.compile(
    r"(?:^|/)(?:\.env(?!\.example)(?:\.[\w-]+)?|id_(?:rsa|dsa|ecdsa|ed25519)"
    r"|[^/]+\.(?:pem|key|p12|pfx)|secrets)(?:$|/)",
    re.IGNORECASE,
)
_SECRET_LINES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private key", re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("Anthropic or OpenAI key", re.compile(r"\bsk-[A-Za-z0-9_-]{32,}")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    (
        "credential assignment",
        re.compile(
            r"(?:api[_-]?key|secret|token|passw(?:or)?d)[\"']?\s*[:=]\s*[\"'][^\"'\s]{16,}[\"']",
            re.IGNORECASE,
        ),
    ),
)


def is_commit(command: str) -> bool:
    return bool(_COMMIT.search(command))


def commits_all(command: str) -> bool:
    return bool(_ALL_FLAG.search(command))


def find_secrets(paths: list[str], diff_text: str) -> list[str]:
    """Describe each suspicious staged path or added line (never echoing the secret itself)."""
    findings = [f"staged file {path}" for path in paths if _SECRET_PATHS.search(path)]
    for line in diff_text.splitlines():
        if not line.startswith("+") or line.startswith("+++"):
            continue
        for label, pattern in _SECRET_LINES:
            if pattern.search(line):
                findings.append(f"added line that looks like a {label}")
                break
    return findings


def _git(cwd: str, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", cwd, *args], capture_output=True, text=True, encoding="utf-8", check=False
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def evaluate(payload: dict) -> str | None:
    """Return a deny reason, or None when the call is fine."""
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        raise ValueError("tool_input is missing or not an object")
    if payload.get("tool_name") not in SHELL_TOOLS:
        return None
    command = tool_input.get("command")
    if not isinstance(command, str):
        raise ValueError("tool_input.command is missing or not a string")
    if not is_commit(command):
        return None
    cwd = payload.get("cwd") or os.getcwd()
    diffs = [["diff", "--cached"]]
    if commits_all(command):
        diffs.append(["diff"])  # `commit -a` also takes tracked changes not yet staged.
    return blocked_reason(cwd, diffs)


def blocked_reason(cwd: str, diffs: list[list[str]]) -> str | None:
    """Return why these diffs may not be committed, or None when they hold no secret."""
    paths: list[str] = []
    text = ""
    for diff in diffs:
        paths += _git(cwd, *diff, "--name-only").splitlines()
        text += _git(cwd, *diff, "-U0", "--no-color")
    findings = find_secrets(paths, text)
    if not findings:
        return None
    return "Commit blocked, possible secret: " + "; ".join(findings[:5]) + ". Unstage or remove it."


def pre_commit() -> int:
    try:
        # By the time git runs this hook, the index holds exactly what will be committed.
        reason = blocked_reason(os.getcwd(), [["diff", "--cached"]])
    except Exception as error:  # Fail closed.
        print(f"guard_commit: blocked, could not check the commit ({error})", file=sys.stderr)
        return 1
    if reason is not None:
        print(reason, file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    if argv and "--pre-commit" in argv:
        return pre_commit()
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("hook input is not a JSON object")
        reason = evaluate(payload)
    except Exception as error:  # Fail closed.
        print(f"guard_commit: blocked, could not evaluate the call ({error})", file=sys.stderr)
        return 2
    if reason is not None:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": f"Guardrail: {reason}",
                    }
                }
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
