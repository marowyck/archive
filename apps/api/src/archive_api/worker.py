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
        from .services import discovery, evaluation, graph
        from .services.pipeline import recover

        logging.getLogger("archive.worker").info("recovered", extra={"versions": recover()})
        graph.recover()
        discovery.recover()
        evaluation.recover()


broker = RedisBroker(url=get_settings().redis_url)
broker.add_middleware(Recovery())
dramatiq.set_broker(broker)
logs.configure()


@dramatiq.actor(max_retries=0, time_limit=get_settings().pipeline_seconds * 1000)
def process_version(version_id: str) -> None:
    from .services.pipeline import execute

    execute(uuid.UUID(version_id))


@dramatiq.actor(queue_name="graph", max_retries=0, time_limit=900_000)
def read_passage(version_id: str) -> None:
    """One passage, then back to the end of the queue, so documents never wait for a graph."""
    from .services.graph import read_next

    if read_next(uuid.UUID(version_id)):
        read_passage.send(version_id)


@dramatiq.actor(queue_name="graph", max_retries=0, time_limit=900_000)
def compare_passages(workspace_id: str) -> None:
    from .services.discovery import compare_next

    if compare_next(uuid.UUID(workspace_id)):
        compare_passages.send(workspace_id)


@dramatiq.actor(queue_name="graph", max_retries=0, time_limit=3_600_000)
def evaluate(evaluation_id: str) -> None:
    from .services.evaluation import step

    if step(uuid.UUID(evaluation_id)):
        evaluate.send(evaluation_id)
