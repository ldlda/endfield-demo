"""User-facing messages emitted by browser workflows."""

from collections.abc import Callable
from typing import Protocol


class Report(Protocol):
    """Deliver a message using the caller's presentation and logging policy."""

    async def __call__(
        self,
        message: str,
        *,
        title: str,
        on_clicked: Callable[[], object] | None = None,
    ) -> None:
        """Report a message with an optional activation callback."""
