"""
app/utils/brake.py
==================
A simple limit "at most N times in M seconds" for one address, in the memory of the worker (a brake, not a protection by itself).
"""
import time
from collections import deque


def blocked(tries, key, limit, seconds, now=None):
    """True when `key` has used up its attempts; otherwise this attempt is counted. tries: a dict kept by the caller."""
    now = now if now is not None else time.time()
    q = tries.setdefault(key, deque())
    while q and q[0] <= now - seconds:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(now)
    return False
