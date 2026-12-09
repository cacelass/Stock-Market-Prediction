from __future__ import annotations

import os


def get_oddsapi_keys() -> list[str]:
    keys = [k.strip() for k in os.environ.get("ODDSAPI_KEYS", "").split(",") if k.strip()]
    if not keys:
        single = os.environ.get("ODDSAPI_KEY", "").strip()
        if single:
            keys = [single]
    # dedupe preserving order
    seen = set()
    out = []
    for k in keys:
        if k not in seen:
            seen.add(k)
            out.append(k)
    return out


def get_oddsapi_key() -> str:
    keys = get_oddsapi_keys()
    return keys[0] if keys else ""
