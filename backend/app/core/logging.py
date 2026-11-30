"""Central logging setup — one format for the whole app."""
import logging

from app.core.config import settings


def setup_logging() -> None:
    logging.basicConfig(
        level=settings.LOG_LEVEL.upper(),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )
    # uvicorn's own access log duplicates our request log, so quieten it
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
