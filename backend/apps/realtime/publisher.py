"""The subject in the Observer pattern. See docs/design-patterns.md."""

import logging

from django.db import transaction

logger = logging.getLogger(__name__)


class EventPublisher:
    """Tells every subscriber about events, once their transaction commits.

    Whoever publishes does not know who is listening. A failing subscriber is
    logged and never affects the caller, whose changes are already saved.
    """

    def __init__(self):
        self._subscribers = []

    def subscribe(self, subscriber):
        """`subscriber` is called with a list of events."""
        if subscriber not in self._subscribers:
            self._subscribers.append(subscriber)

    def unsubscribe(self, subscriber):
        self._subscribers.remove(subscriber)

    def publish(self, *events):
        # Locks are released and a rollback discards the events.
        transaction.on_commit(lambda: self._notify(list(events)), robust=True)

    def _notify(self, events):
        for subscriber in self._subscribers:
            try:
                subscriber(events)
            except Exception as error:
                # The message could contain an address, so log only its type.
                logger.error(
                    "Could not deliver %d events: %s.",
                    len(events),
                    type(error).__name__,
                )


publisher = EventPublisher()
