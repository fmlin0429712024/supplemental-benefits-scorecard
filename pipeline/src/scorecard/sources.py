"""Source-system schemas, loaded from pipeline/sources/<system>.yaml.

Schemas are configuration, not data: they live with the code and describe what each
raw/<set>/<system>/ folder must contain. Adding a column or a table is a YAML change.
"""
from __future__ import annotations

from pathlib import Path

import yaml

SOURCES_DIR = Path(__file__).resolve().parents[2] / "sources"
_TYPES = {"string": str, "number": float}


def load_sources(directory: Path = SOURCES_DIR) -> dict[str, dict[str, dict[str, type]]]:
    out: dict[str, dict[str, dict[str, type]]] = {}
    for f in sorted(directory.glob("*.yaml")):
        doc = yaml.safe_load(f.read_text())
        out[doc["system"]] = {
            tb: {col: _TYPES[spec["type"]] for col, spec in t["columns"].items()}
            for tb, t in doc["tables"].items()
        }
    return out


def load_contracts(directory: Path = SOURCES_DIR) -> dict[str, dict]:
    """Per source: its plain-language promises (contract) and any expected values."""
    out = {}
    for f in sorted(directory.glob("*.yaml")):
        doc = yaml.safe_load(f.read_text())
        out[doc["system"]] = {"contract": doc.get("contract", []),
                              "expected_markets": doc.get("expected_markets"),
                              "owner": doc.get("owner"), "business_contact": doc.get("business_contact")}
    return out


SOURCES = load_sources()
CONTRACTS = load_contracts()
