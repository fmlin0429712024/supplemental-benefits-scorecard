"""Stage 2: replace member identifiers with salted tokens. Raw IDs never leave this stage."""
from __future__ import annotations

import hashlib
import os


def token(member_id: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{member_id}".encode()).hexdigest()[:16]


def tokenize(tables: dict[str, list[dict]], salt: str | None = None) -> dict[str, list[dict]]:
    salt = salt or os.environ.get("TOKEN_SALT", "local-dev-salt")
    out = {}
    for name, rows in tables.items():
        new = []
        for r in rows:
            r = dict(r)
            if "member_id" in r:
                r["member_token"] = token(r.pop("member_id"), salt)
            new.append(r)
        out[name] = new
    return out
