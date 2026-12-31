"""Standalone one-shot scheduler cycle entrypoint for cron jobs or workers.

Runs exactly one distributed-locked `run_scheduler_cycle()` and exits 0.
Ideal for Render Cron Jobs or GitHub Actions schedules when free-tier web
services sleep after inactivity.

Usage:
    python -m app.run_scheduler_cycle
"""

import json
import logging
import sys

from app.automation.scheduler import run_scheduler_cycle
from app.core.database import SessionLocal

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def main() -> int:
    try:
        with SessionLocal() as db:
            summary = run_scheduler_cycle(db)
        print(json.dumps(summary, default=str))
        return 0
    except Exception as exc:
        logger.error("Scheduler cycle CLI failed: %s", type(exc).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
