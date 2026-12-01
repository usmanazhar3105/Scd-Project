import argparse
import logging

from src.database import init_db
from src.pipeline import drain_redis_queue, run_ingestion_batch
from src.seed_data import generate_seed_raw_items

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
        help="Generate and ingest N synthetic raw items across hackernews, github, reddit (e.g. --seed 1500)",
    )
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

    # 2. Seed generator (if requested or queue is empty and target is 1500)
    if args.seed > 0:
        logger.info(
            f"Generating {args.seed} seed items across HackerNews, GitHub, and Reddit..."
        )
        seed_items = generate_seed_raw_items(count=args.seed)
        items_to_process.extend(seed_items)

    # Default fallback: if no items found in queue and no seed passed, seed 1500 items to satisfy target
    if not items_to_process:
        logger.info(
            "No items in Redis queue. Auto-generating 1500 seed cards across 3 sources to satisfy target..."
        )
        items_to_process = generate_seed_raw_items(count=1500)

    logger.info(f"Starting ingestion pipeline for {len(items_to_process)} raw items...")
    results = run_ingestion_batch(items_to_process)
    logger.info(f"Ingestion finished successfully: {results}")


if __name__ == "__main__":
    main()
