"""
Background scheduler for incremental re-indexing.

Can be started alongside the API or as a separate process.
"""

from __future__ import annotations

import logging
from pathlib import Path
import sys

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
import yaml

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from indexer.run import run_index

logger = logging.getLogger("scheduler")


def load_config(path: str = "config.yaml") -> dict:
    cfg_path = ROOT / path
    if not cfg_path.exists():
        cfg_path = ROOT / "config.example.yaml"
    with open(cfg_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def start_scheduler(config_path: str = "config.yaml") -> BackgroundScheduler | None:
    cfg = load_config(config_path)
    sched_cfg = cfg.get("scheduler", {})
    if not sched_cfg.get("enabled", False):
        logger.info("Scheduler disabled in config")
        return None

    cron = sched_cfg.get("cron", "0 */6 * * *")
    scheduler = BackgroundScheduler()
    # Parse simple 5-field cron
    parts = cron.split()
    if len(parts) == 5:
        trigger = CronTrigger(
            minute=parts[0],
            hour=parts[1],
            day=parts[2],
            month=parts[3],
            day_of_week=parts[4],
        )
    else:
        trigger = CronTrigger(hour="*/6")

    scheduler.add_job(
        lambda: run_index(full=False, config_path=config_path),
        trigger=trigger,
        id="incremental_index",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Scheduler started with cron: %s", cron)

    if sched_cfg.get("run_on_startup"):
        logger.info("Running incremental index on startup…")
        run_index(full=False, config_path=config_path)

    return scheduler
