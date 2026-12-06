import argparse
import json
import logging
from pathlib import Path

import httpx

from src.config import settings
from src.database import init_db
from src.pipeline import drain_redis_queue, run_ingestion_batch
from src.seed_data import generate_seed_raw_items
from src.sources import collect

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("ingestion_main")


def main() -> None:
    parser = argparse.ArgumentParser(description="Idea Validator Ingestion Job")
    parser.add_argument(
        "--seed",
        type=int,
        default=0,
        help="Ingest N synthetic items. For tests only: these are not real evidence",
    )
    parser.add_argument(
        "--collect",
        action="store_true",
        help="Fetch real items from the official APIs through the tool layer",
    )
    parser.add_argument("--snapshot", help="Write the items of this run to a JSON-lines file")
    parser.add_argument("--from-snapshot", help="Read items from a JSON-lines file")
    parser.add_argument(
        "--queue-limit",
        type=int,
        default=1500,
        help="Maximum items to drain and process from Redis queue 'raw_items'",
    )
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="Initialize database tables and pgvector extension",
    )
    args = parser.parse_args()

    logger.info("Initializing database schema and pgvector extension...")
    try:
        init_db()
    except Exception as exc:
        logger.warning(
            f"Database initialization note (may be running on SQLite during testing): {exc}"
        )

    items_to_process = []

    # 1. Drain from Redis queue 'raw_items'
    if args.queue_limit > 0:
        logger.info(
            f"Draining items from Redis queue 'raw_items' (max: {args.queue_limit})..."
        )
        queue_items = drain_redis_queue(max_items=args.queue_limit)
        items_to_process.extend(queue_items)
        logger.info(f"Retrieved {len(queue_items)} items from Redis queue.")

    # 2. A saved snapshot, so that a run can be repeated
    if args.from_snapshot:
        lines = Path(args.from_snapshot).read_text(encoding="utf-8").splitlines()
        items_to_process.extend(json.loads(line) for line in lines if line.strip())

    # 3. Real items from official APIs. This is also the default when nothing else gave items.
    if args.collect or not (items_to_process or args.seed):
        items_to_process.extend(collect())
        logger.info(f"Have {len(items_to_process)} items after collection.")

    if args.snapshot:
        text = "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in items_to_process)
        Path(args.snapshot).write_text(text, encoding="utf-8")

    # 4. Synthetic items, only on request
    if args.seed > 0:
        logger.warning(f"Adding {args.seed} SYNTHETIC items. Do not use them as evidence.")
        items_to_process.extend(generate_seed_raw_items(count=args.seed))

    logger.info(f"Starting ingestion pipeline for {len(items_to_process)} raw items...")
    results = run_ingestion_batch(items_to_process)
    logger.info(f"Ingestion finished successfully: {results}")

    try:
        report = httpx.post(f"{settings.AGENTOPS_URL}/drift", json={}, timeout=30.0)
        report.raise_for_status()
        logger.info(f"Drift report: {report.text}")
    except httpx.HTTPError as exc:
        logger.warning(f"No drift report: {exc}")


if __name__ == "__main__":
    main()
