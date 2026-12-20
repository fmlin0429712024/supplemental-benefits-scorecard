"""Local stand-in for the cloud trigger: replay every marker through the gate.

    python -m scorecard.gate          # decide only
    python -m scorecard.gate --run    # and run the pipeline for sets this call claimed
"""
from __future__ import annotations

import argparse
import os

from scorecard.gate.core import on_marker
from scorecard.pipeline import run
from scorecard.worker.storage import from_env


def main() -> None:
    ap = argparse.ArgumentParser(prog="scorecard.gate")
    ap.add_argument("--run", action="store_true")
    args = ap.parse_args()
    storage = from_env()
    for key in [k for k in storage.list("raw") if k.endswith("/_SUCCESS")]:
        d = on_marker(storage, key)
        print(f"{key}: {d.action}" + (f" (missing {', '.join(d.missing)})" if d.missing else ""))
        if d.action == "run" and args.run:
            print("  ->", run(storage, d.delivery_set, env=os.environ.get("SCORECARD_ENV", "local")))


if __name__ == "__main__":
    main()
