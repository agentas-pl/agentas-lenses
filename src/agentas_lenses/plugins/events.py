"""Publish/subscribe event system for plugin communication."""

from collections.abc import Callable
from typing import Any


class EventBus:
    """Simple publish/subscribe event bus for plugin communication."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[Callable[[Any], None]]] = {}

    def subscribe(self, event: str, callback: Callable[[Any], None]) -> Callable[[], None]:
        """Subscribe to an event.

        Args:
            event: Event name to subscribe to
            callback: Function to call when event is published

        Returns:
            Unsubscribe function - call it to remove the subscription
        """
        self._subscribers.setdefault(event, []).append(callback)

        def unsubscribe() -> None:
            try:
                self._subscribers[event].remove(callback)
            except (KeyError, ValueError):
                pass  # Already unsubscribed or event removed

        return unsubscribe

    def publish(self, event: str, data: Any = None) -> None:
        """Publish an event to all subscribers.

        Args:
            event: Event name
            data: Optional data to pass to subscribers
        """
        for callback in self._subscribers.get(event, []):
            try:
                callback(data)
            except Exception:
                pass  # Don't let one bad subscriber break others
