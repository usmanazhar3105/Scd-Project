import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from src.clusterer import cluster_cards_by_niche
from src.config import settings
from src.database import AsyncSessionLocal
from src.trends_engine import compute_niche_trends

logger = logging.getLogger("analyst_scheduler")

scheduler = AsyncIOScheduler()


async def scheduled_clustering_job() -> None:
    """
    Weekly automated background task that re-clusters cards and updates trends.
    """
    logger.info("Executing scheduled weekly clustering and trend analysis...")
    try:
        async with AsyncSessionLocal() as db:
            cluster_res = await cluster_cards_by_niche(db)
            trends_res = await compute_niche_trends(db)
            logger.info(
                f"Weekly clustering complete: {cluster_res.total_clusters} clusters, "
                f"{trends_res.total_niches} niche trends evaluated."
            )
    except Exception as exc:
        logger.error(f"Error in weekly scheduled clustering job: {exc}", exc_info=True)


def start_scheduler() -> None:
    """Initialize and start the weekly clustering scheduler."""
    if not settings.ENABLE_WEEKLY_SCHEDULER:
        logger.info("Weekly scheduler is disabled via configuration.")
        return

    if not scheduler.running:
        trigger = CronTrigger(
            day_of_week=settings.SCHEDULE_DAY_OF_WEEK,
            hour=settings.SCHEDULE_HOUR,
            minute=0,
        )
        scheduler.add_job(
            scheduled_clustering_job,
            trigger=trigger,
            id="weekly_clustering_job",
            replace_existing=True,
            name="Weekly Card Clustering & Trends Analysis",
        )
        scheduler.start()
        logger.info(
            f"Weekly clustering scheduler started (Trigger: Day={settings.SCHEDULE_DAY_OF_WEEK}, Hour={settings.SCHEDULE_HOUR}:00)."
        )


def stop_scheduler() -> None:
    """Gracefully shutdown the scheduler."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Weekly clustering scheduler shutdown.")
