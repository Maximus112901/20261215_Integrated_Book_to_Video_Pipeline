@AGENTS.md

## Claude Code

Shared project rules live in [AGENTS.md](AGENTS.md). Put a rule there unless only Claude Code can use it.

- A SessionStart hook prints the ROADMAP status section.
- `.claude/settings.json` denies destructive commands and secret reads and asks before a push or a dependency change. `.claude/hooks/guard_commands.py` is a second layer that reads shell commands before they run. `guard_commit.py` denies a commit that stages a secret.
- When finishing a Slice that changed code, run `/simplify`. Run `/code-review` before a merge, and `/security-review` if untrusted input, secrets, sign-in or permissions changed.
