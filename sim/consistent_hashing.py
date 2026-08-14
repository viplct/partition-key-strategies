"""Consistent hashing: virtual nodes fix key skew — but not load skew.

Consistent hashing places nodes on a ring; a key belongs to the next node clockwise.
Its headline property (it minimizes data movement on membership change) is measured in
the sibling `shard-rebalancing-and-routing` lab. Here we measure two things it is often
wrongly assumed to give for free:

  1. Even KEY distribution. With one point per node the ring is lumpy (some arcs are
     much longer). Giving each node V *virtual nodes* averages the arcs out — skew
     falls toward 1.0 as V grows.

  2. Even LOAD. Even a perfectly even key split does NOT give even request load, because
     real access is skewed (a few keys are red-hot). One popular key can pin one node at
     several times its fair share no matter how good the ring is.

Run:  python sim/consistent_hashing.py   (or: make consistent)
"""

from __future__ import annotations

import bisect
import random

from _hashing import h, skew

NODES = 10
KEYS = 100_000
RING = 1 << 32


def build_ring(vnodes: int) -> list[tuple[int, int]]:
    """(position, node_id) sorted around the ring, vnodes points per physical node."""
    ring = []
    for node in range(NODES):
        for v in range(vnodes):
            ring.append((h(f"node{node}#{v}", seed=99), node))
    ring.sort()
    return ring


def owner(ring: list[tuple[int, int]], point: int) -> int:
    """First node clockwise from `point` (wrapping past the end of the ring)."""
    lo, hi = 0, len(ring)
    while lo < hi:                       # binary search for the first position >= point
        mid = (lo + hi) // 2
        if ring[mid][0] < point:
            lo = mid + 1
        else:
            hi = mid
    return ring[lo % len(ring)][1]


def vnode_table() -> None:
    """Key-distribution skew as virtual nodes per physical node increases."""
    print(f"{NODES} physical nodes, {KEYS:,} keys. Key-distribution skew vs virtual "
          f"nodes per node:\n")
    print(f"  {'vnodes/node':>12}{'ring points':>13}{'key skew':>11}")
    print(f"  {'-' * 36}")
    for vnodes in (1, 4, 16, 64, 256):
        ring = build_ring(vnodes)
        counts = [0] * NODES
        for k in range(KEYS):
            counts[owner(ring, h(f"key{k}", seed=3))] += 1
        print(f"  {vnodes:>12}{len(ring):>13}{skew(counts):>11.2f}")
    print("\n  One point per node = a lumpy ring (a node can own 2-3x its share).")
    print("  More virtual nodes average the arcs out; skew converges toward 1.0.")


def load_vs_keys() -> None:
    """Even keys != even load: a skewed access pattern makes one node hot anyway."""
    print("\nEven keys != even load — 256 vnodes/node, so keys ARE balanced:\n")
    ring = build_ring(256)

    key_counts = [0] * NODES     # how many distinct keys each node owns
    for k in range(KEYS):
        key_counts[owner(ring, h(f"key{k}", seed=3))] += 1

    # Zipf-ish access: request popularity ~ 1/rank, so a handful of keys dominate.
    # Precompute the cumulative distribution once, then sample with bisect (O(log n)).
    rng = random.Random(42)
    cum, running = [], 0.0
    for r in range(1, KEYS + 1):
        running += 1.0 / r
        cum.append(running)
    total_w = cum[-1]
    node_of_key = [owner(ring, h(f"key{k}", seed=3)) for k in range(KEYS)]
    load_counts = [0] * NODES
    for _ in range(500_000):
        k = bisect.bisect_left(cum, rng.random() * total_w)
        load_counts[node_of_key[k]] += 1

    print(f"  key-distribution skew (how many keys each node owns)   {skew(key_counts):>6.2f}")
    print(f"  request-LOAD skew (skewed/Zipf access to those keys)   {skew(load_counts):>6.2f}")
    print("\n  Keys are split ~evenly, yet request load is lopsided: a few hot keys land")
    print("  on one node and pin it well above its fair share. The ring can't fix that —")
    print("  see sim/hot_key.py for the fix (isolate or split the hot key).")


def main() -> None:
    vnode_table()
    load_vs_keys()


if __name__ == "__main__":
    main()
