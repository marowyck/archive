"""Background jobs. Start with: dramatiq archive_api.worker"""

from __future__ import annotations

import logging
import uuid

import dramatiq
from dramatiq.brokers.redis import RedisBroker
from dramatiq.middleware import Middleware

from . import logs
from .settings import get_settings


class Recovery(Middleware):
    """When workers start, continue the documents that a crash or a restart interrupted."""

    def after_worker_boot(self, broker, worker) -> None:
        from .services.pipeline import recover

        logging.getLogger("archive.worker").info("recovered", extra={"versions": recover()})


broker = RedisBroker(url=get_settings().redis_url)
broker.add_middleware(Recovery())
dramatiq.set_broker(broker)
logs.configure()


@dramatiq.actor(max_retries=0, time_limit=get_settings().pipeline_seconds * 1000)
def process_version(version_id: str) -> None:
    from .services.pipeline import execute

    execute(uuid.UUID(version_id))
