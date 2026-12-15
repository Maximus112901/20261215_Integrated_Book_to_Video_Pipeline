"""The contract imports the standard library and itself only (ADR 0002)."""

import ast
import sys
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "pack_contract"


def test_the_contract_imports_only_the_standard_library_and_itself():
    foreign = []
    for path in sorted(PACKAGE.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                modules = [node.module]
            else:
                continue
            for module in modules:
                top = module.split(".")[0]
                if top != "pack_contract" and top not in sys.stdlib_module_names:
                    foreign.append(f"{path.name}: {module}")
    assert not foreign, "\n".join(foreign)
