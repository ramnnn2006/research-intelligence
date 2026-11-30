"""In-memory sliding-window rate limits for the single-owner API.

Per process and per client address, so it stops runaway scripts and AI-quota
burn, not a distributed attack. Limits are per minute and can be tuned with
RATE_LIMIT_PER_MIN (all routes) and RATE_LIMIT_EXPENSIVE_PER_MIN (AI generation,
PDF upload and download routes). Set a value to 0 to disable that bucket.
"""
import math
import os
import time
from collections import defaultdict, deque

WINDOW_SECONDS = 60.0
_EXPENSIVE_PREFIXES = (
    "/api/review", "/api/survey", "/api/gaps", "/api/compare", "/api/chat",
    "/api/roadmap", "/api/pdf/upload", "/api/pdf/fetch_arxiv", "/api/pdf/chat",
)
MAX_TRACKED_KEYS = 5000

_hits = defaultdict(deque)


def _limit(name, default):
    try:
        return max(0, int(os.getenv(name, default)))
    except ValueError:
        return default


def bucket_for(path):
    return "expensive" if path.startswith(_EXPENSIVE_PREFIXES) else "general"


def limits():
    return {"general": _limit("RATE_LIMIT_PER_MIN", 240), "expensive": _limit("RATE_LIMIT_EXPENSIVE_PER_MIN", 20)}


def check(client, path, now=None):
    """Return None when allowed, else the seconds to wait before retrying."""
    bucket = bucket_for(path)
    limit = limits()[bucket]
    if limit == 0:
        return None
    now = time.monotonic() if now is None else now
    key = (client, bucket)
    q = _hits[key]
    while q and now - q[0] >= WINDOW_SECONDS:
        q.popleft()
    if len(q) >= limit:
        return max(1, math.ceil(WINDOW_SECONDS - (now - q[0])))
    q.append(now)
    if len(_hits) > MAX_TRACKED_KEYS:
        for k in [k for k, v in _hits.items() if not v or now - v[-1] >= WINDOW_SECONDS]:
            _hits.pop(k, None)
    return None


def reset():
    _hits.clear()
