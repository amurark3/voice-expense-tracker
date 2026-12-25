"""Makes a re-sent recording wait for the first one, so it can return the same result."""
import threading
from weakref import WeakValueDictionary


class Turns:
    def __init__(self):
        self._guard = threading.Lock()
        self._locks = WeakValueDictionary()

    def of(self, key) -> threading.Lock:
        """The lock for this key. It disappears once nobody holds it."""
        with self._guard:
            return self._locks.setdefault(key, threading.Lock())
