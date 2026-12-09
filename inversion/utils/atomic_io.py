from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def atomic_write_text(path: str | Path, text: str, encoding: str = "utf-8") -> None:
    """Escribe texto de forma atómica (tmp + fsync + replace)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with tmp.open("w", encoding=encoding) as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)


def atomic_write_json(path: str | Path, data: Any, *, ensure_ascii: bool = False, indent: int = 2) -> None:
    """Serializa y escribe JSON de forma atómica. Valida serialización antes de reemplazar."""
    text = json.dumps(data, ensure_ascii=ensure_ascii, indent=indent)
    # Validación mínima: debe ser JSON parseable
    json.loads(text)
    atomic_write_text(path, text)
