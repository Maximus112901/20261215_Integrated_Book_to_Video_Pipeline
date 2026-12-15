"""The Dependency Rule, enforced: source dependencies point only inward.

Layers, innermost first. A layer may import itself and anything listed for it, nothing else.
main.py is the composition root and may import every layer.
"""

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
ALLOWED = {
    "domain": {"domain"},
    "application": {"domain", "application"},
    "adapters": {"domain", "application", "adapters"},
    "infrastructure": {"domain", "application", "adapters", "infrastructure"},
}


def _imports(path: Path, package_parts: list[str]) -> list[list[str]]:
    """Return each imported module as a list of dotted parts, relative imports resolved."""
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found += [alias.name.split(".") for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package_parts[: len(package_parts) - (node.level - 1)]
                module = base + (node.module.split(".") if node.module else [])
            else:
                module = node.module.split(".") if node.module else []
            found.append(module)
            found += [[*module, alias.name] for alias in node.names]
    return found


def test_dependencies_point_inward():
    roots = [p for p in SRC.iterdir() if (p / "__init__.py").exists()]
    assert len(roots) == 1, "Expected exactly one package under src/"
    package = roots[0].name
    violations = []
    for path in roots[0].rglob("*.py"):
        relative = path.relative_to(SRC)
        if len(relative.parts) < 3:  # package root files, e.g. main.py: the composition root
            continue
        layer = relative.parts[1]
        assert layer in ALLOWED, f"{relative}: unknown layer '{layer}'. Add it to ALLOWED."
        for module in _imports(path, list(relative.parts[:-1])):
            inner_layer = module[1] if len(module) > 1 and module[0] == package else None
            if inner_layer in ALLOWED and inner_layer not in ALLOWED[layer]:
                violations.append(f"{relative}: {layer} must not import {inner_layer}")
    assert not violations, "\n".join(sorted(set(violations)))
