"""Deterministic hashing helpers shared by the sims.

Python's built-in hash() is salted per process for str/bytes, so it can't produce
stable numbers across runs. These helpers use blake2b, which is deterministic — so
`make` reproduces the exact tables in the README every time.
"""

from __future__ import annotations

import hashlib

_RING = 1 << 32  # hash space: [0, 2^32)


def h(key: str, seed: int = 0) -> int:
    """Stable 32-bit hash of a key, on the ring [0, 2^32)."""
    data = f"{seed}:{key}".encode()
    return int.from_bytes(hashlib.blake2b(data, digest_size=4).digest(), "big")


def hash_shard(key: str, shards: int, seed: int = 0) -> int:
    """Hash partitioning: which of `shards` a key lands on."""
    return h(key, seed) % shards


def skew(counts: list[int]) -> float:
    """Load-imbalance factor: busiest bucket / perfectly-even share.

    1.0 = perfectly balanced; 2.0 = the hottest bucket carries twice its fair share.
    """
    total = sum(counts)
    if total == 0 or not counts:
        return 0.0
    ideal = total / len(counts)
    return max(counts) / ideal
