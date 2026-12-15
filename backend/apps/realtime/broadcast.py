"""Sends messages to connected clients through the channel layer."""

import asyncio
import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

from apps.realtime.groups import user_group

logger = logging.getLogger(__name__)

# A request waits at most this long for Redis, and only after its commit.
SEND_TIMEOUT = 2


def broadcast_events(events):
    """Subscriber that forwards events to their groups' WebSocket consumers."""
    _send(
        [
            (group, {"type": "event.message", "payload": event.payload()})
            for event in events
            for group in event.groups
        ]
    )


def request_session_check(sender, instance, created, **kwargs):
    """Ask a changed user's connections to check that they are still allowed."""
    if created:
        return

    def send():
        try:
            _send([(user_group(instance.pk), {"type": "session.check"})])
        except Exception as error:
            # Every connection also checks itself regularly.
            logger.error("Could not request a check: %s.", type(error).__name__)

    transaction.on_commit(send, robust=True)


@async_to_sync
async def _send(messages):
    layer = get_channel_layer()
    async with asyncio.timeout(SEND_TIMEOUT):
        for group, message in messages:
            await layer.group_send(group, message)
