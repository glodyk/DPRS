"""UUIDv7 identifiers (RFC 9562).

Implemented locally (A-12) to avoid a dependency; Python's stdlib only gains ``uuid.uuid7``
in 3.14. IDs are monotonic within this process: when several IDs are generated in the same
millisecond, the 74 random bits are incremented so ordering by string still follows creation
order.
"""

from __future__ import annotations

import secrets
import threading
import time
import uuid

_RAND_BITS = 74  # 12 bits rand_a + 62 bits rand_b
_RAND_MAX = (1 << _RAND_BITS) - 1

_lock = threading.Lock()
_last_ms = 0
_last_rand = 0


def _build(unix_ms: int, rand74: int) -> uuid.UUID:
    rand_a = (rand74 >> 62) & 0xFFF
    rand_b = rand74 & ((1 << 62) - 1)
    value = (unix_ms & ((1 << 48) - 1)) << 80
    value |= 0x7 << 76  # version 7
    value |= rand_a << 64
    value |= 0b10 << 62  # RFC 9562 variant
    value |= rand_b
    return uuid.UUID(int=value)


def uuid7() -> uuid.UUID:
    """Return a new, time-ordered UUIDv7."""
    global _last_ms, _last_rand
    with _lock:
        now_ms = time.time_ns() // 1_000_000
        if now_ms > _last_ms:
            # Leave headroom in the top bit so in-millisecond increments rarely overflow.
            rand = secrets.randbits(_RAND_BITS - 1)
        else:
            now_ms = _last_ms
            rand = _last_rand + 1 + secrets.randbits(16)
            if rand > _RAND_MAX:
                now_ms += 1
                rand = secrets.randbits(_RAND_BITS - 1)
        _last_ms, _last_rand = now_ms, rand
        return _build(now_ms, rand)


def new_id() -> str:
    """Return a new UUIDv7 as the canonical lowercase string used across the API."""
    return str(uuid7())


def is_uuid7(value: str) -> bool:
    """True if ``value`` is a canonical lowercase UUIDv7 string."""
    try:
        parsed = uuid.UUID(value)
    except (ValueError, AttributeError, TypeError):
        return False
    return parsed.version == 7 and parsed.variant == uuid.RFC_4122 and str(parsed) == value


def uuid7_timestamp_ms(value: str) -> int:
    """Return the Unix timestamp (ms) embedded in a UUIDv7 string."""
    return uuid.UUID(value).int >> 80
