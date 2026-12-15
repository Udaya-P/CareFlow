"""Celery tasks. Arguments are only IDs, because brokers store them."""

import logging
import time

from celery import shared_task

from apps.ai_assistant import services
from apps.ai_assistant.adapters import LLMUnavailable, get_adapter
from apps.ai_assistant.agent import DocumentationAgent
from apps.ai_assistant.models import AISummary

logger = logging.getLogger(__name__)

Failure = AISummary.Failure
RETRY_DELAY = 15


@shared_task(bind=True, max_retries=services.MAX_RUNS - 1)
def write_summary(self, summary_id):
    """Run the agent for one summary. Repeated deliveries do nothing."""
    job = services.Job.claim(summary_id)
    if job is None:
        return
    started = time.monotonic()
    try:
        failure = DocumentationAgent(get_adapter(), job).run()
    except services.JobLost:
        logger.warning("Summary %s was taken over.", summary_id)
        return
    except services.RecordChanged:
        failure = Failure.RECORD_CHANGED
    except services.ACCESS_LOST:
        failure = Failure.NOT_AUTHORIZED
    except LLMUnavailable:
        if job.can_run_again:
            job.release()
            raise self.retry(countdown=RETRY_DELAY, exc=None) from None
        failure = Failure.LLM_UNAVAILABLE
    except Exception as error:
        # The message could contain clinical text, so log only its type.
        logger.error("Summary %s failed: %s.", summary_id, type(error).__name__)
        failure = Failure.INTERNAL
    if failure:
        job.fail(failure)
    logger.info(
        "Summary %s: %s after %.0f s.",
        summary_id,
        failure or "generated",
        time.monotonic() - started,
    )


@shared_task
def recover_summaries():
    services.recover()
