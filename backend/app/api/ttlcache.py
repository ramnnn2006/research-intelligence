"""Short in-process cache for identical searches and generator inputs.

Each server process has its own copy. A repeat of the same request within
two minutes is a cache read. A new result for the same key replaces the old one.
"""
import time

TTL_SECONDS = 120.0
_store = {}


def get(key):
    item = _store.get(key)
    if item is None:
        return None
    saved_at, value = item
    if time.monotonic() - saved_at > TTL_SECONDS:
        _store.pop(key, None)
        return None
    return value


def put(key, value):
    _store[key] = (time.monotonic(), value)
    return value


def clear():
    _store.clear()
