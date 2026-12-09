#!/usr/bin/env python3
"""Bloquea patrones de ejecución arbitraria en el código de producción.

Se ejecuta desde ``make check``. La lista es deliberadamente pequeña: son
primitivas que el proyecto no necesita usar sin una excepción explícita.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

# (patrón regex, descripción). ``(?<!\.)`` evita confundir ``pandas.eval``
# como la función builtin ``eval``.
BANNED: list[tuple[str, str]] = [
    (r"(?<!\.)\beval\s*\(", "eval() — ejecución arbitraria de código"),
    (r"\bexec\s*\(", "exec() — ejecución arbitraria de código"),
    (r"\bos\.system\s*\(", "os.system() — shell sin saneamiento"),
    (r"subprocess\.\w+\([^)]*shell\s*=\s*True", "subprocess con shell=True"),
]

SCAN_DIRS = ("inversion", "agents")
SCAN_EXTS = {".py"}


def main() -> int:
    violations: list[str] = []
    for directory in SCAN_DIRS:
        base = ROOT / directory
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if path.suffix not in SCAN_EXTS or "tests" in path.parts:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for pattern, description in BANNED:
                for match in re.finditer(pattern, text):
                    line = text[: match.start()].count("\n") + 1
                    line_text = text.splitlines()[line - 1]
                    if "guardrail: allow" in line_text:
                        continue
                    violations.append(f"{path.relative_to(ROOT)}:{line}: {description}")

    if violations:
        print("GUARDRAIL VIOLADO — patrones prohibidos en código:")
        for violation in violations:
            print(f"  x {violation}")
        print(f"\n{len(violations)} violacion(es). Corrígelas antes de continuar.")
        return 1

    print("OK guardrails - sin patrones prohibidos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
