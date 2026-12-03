import logging

logger = logging.getLogger(__name__)


def health() -> dict:
    logger.info("health endpoint checked")
    return {"ready": True}
