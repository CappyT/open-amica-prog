"""Write lock (DIRECTION decision 2): locked by default, relocks after a time limit."""

import time
from collections.abc import Callable


class WriteLock:
    """The expiry is checked when read, so no timer runs. Issue 9 calls `lock()` after a write."""

    def __init__(self, seconds: float, clock: Callable[[], float] = time.monotonic) -> None:
        self._seconds = seconds
        self._clock = clock
        self._until: float | None = None

    @property
    def remaining(self) -> float | None:
        """Seconds until the lock closes again, or None while it is locked."""
        if self._until is None:
            return None
        left = self._until - self._clock()
        if left <= 0:
            self._until = None
            return None
        return left

    @property
    def locked(self) -> bool:
        return self.remaining is None

    def unlock(self) -> None:
        """An unlock while unlocked keeps the first expiry. Lock and unlock again to restart."""
        if self.remaining is not None:
            return
        self._until = self._clock() + self._seconds

    def lock(self) -> None:
        self._until = None
