"""Container entrypoint. Reads config from env, builds storage, runs the pipeline.

Env:
  DATA_ROOT     ./data or gs://bucket
  DELIVERY_SET  name under landing/, or "latest" (default)
  SCORECARD_ENV local | dev | prod
"""
from __future__ import annotations

import argparse
import logging
import os
import sys

from scorecard.pipeline import run
from scorecard.worker.storage import from_env

log = logging.getLogger("scorecard")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="scorecard")
    ap.add_argument("--data-root", default=None)
    ap.add_argument("--delivery-set", default=os.environ.get("DELIVERY_SET", "latest"))
    args = ap.parse_args(argv)
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(levelname)s %(message)s")

    storage = from_env(args.data_root)
    try:
        key = run(storage, args.delivery_set, env=os.environ.get("SCORECARD_ENV", "local"))
    except Exception as e:  # non-zero exit fails the Cloud Run Job
        log.error("run failed: %s", e)
        return 1
    log.info("report written: %s", key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
