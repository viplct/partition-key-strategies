"""Hash vs key-range partitioning: load balance, hot spots, and range-query cost.

The partition key + scheme is the hardest-to-reverse decision in a sharded system.
The two classic schemes trade the same thing in opposite directions:

  - key-range: contiguous ranges per shard. Range scans hit one shard (cheap) —
    but a monotonically-increasing key (a timestamp, an auto-increment id) sends
    ALL new writes to the last range: one hot shard while the rest sit idle.
  - hash:      hash(key) % N. Spreads writes evenly even for monotonic keys —
    but destroys ordering, so a range scan must scatter across EVERY shard.

The escape hatch: a compound key — hash on a prefix (user_id), sort on the rest
(timestamp). Per-user time-range scans hit one shard AND stay balanced.

Run:  python sim/distribution.py   (or: make distribution)
"""

from __future__ import annotations

from _hashing import hash_shard, skew

SHARDS = 8
SPACE = 2_000_000     # provisioned key space the ranges are cut over
RECENT = 200_000      # a burst of writes happening "now" (current load)


def key_range_shard(seq: int, total: int, shards: int) -> int:
    """Contiguous ranges: the key space [0, total) split into `shards` blocks."""
    return min(seq * shards // total, shards - 1)


def distribution_table() -> None:
    """Where the CURRENT write load lands — the hot spot is about writes happening now,
    not the lifetime total. Uniform keys spread; monotonic keys (a timestamp / auto-id)
    all sit at the top of the space, so a fixed range puts them on one shard."""
    print(f"{SHARDS} shards, a burst of {RECENT:,} writes happening now. Busiest-shard "
          f"share (fair = {100 / SHARDS:.1f}%) and skew:\n")
    print(f"  {'workload':<24}{'scheme':<12}{'busiest shard':>15}{'skew':>9}")
    print(f"  {'-' * 60}")

    scenarios = [
        ("uniform keys", "uniform"),
        ("monotonic (timestamp)", "monotonic"),
    ]
    for label, workload in scenarios:
        for scheme in ("key-range", "hash"):
            counts = [0] * SHARDS
            for i in range(RECENT):
                if workload == "uniform":
                    seq = hash_shard(f"k{i}", SPACE, seed=7)   # scattered across the space
                else:
                    seq = SPACE - RECENT + i                    # newest ids, all near the top
                if scheme == "key-range":
                    counts[key_range_shard(seq, SPACE, SHARDS)] += 1
                else:
                    counts[hash_shard(f"k{seq}", SHARDS, seed=1)] += 1
            busiest = max(counts) / RECENT * 100
            print(f"  {label:<24}{scheme:<12}{busiest:>14.1f}%{skew(counts):>9.2f}")
    print("\n  Key-range + a monotonic key = one shard takes ~100% of current writes")
    print("  (the hot spot) while the rest sit idle. Hash stays even — at the cost below.")


def range_query_cost() -> None:
    """Shards a range scan must touch — the price hash pays for even writes."""
    print("\nRange-query cost — a scan over a contiguous 1% slice of the key space:\n")
    print(f"  {'scheme':<28}{'shards touched':>16}")
    print(f"  {'-' * 44}")

    slice_lo, slice_hi = 0.40, 0.41  # a 1%-wide contiguous range of keys
    lo, hi = int(slice_lo * SPACE), int(slice_hi * SPACE)

    # key-range: only the block(s) the slice falls in.
    kr = {key_range_shard(s, SPACE, SHARDS) for s in range(lo, hi)}
    # hash: consecutive keys scatter everywhere → every shard.
    hs = {hash_shard(f"k{s}", SHARDS, seed=1) for s in range(lo, hi)}
    print(f"  {'key-range':<28}{len(kr):>16}")
    print(f"  {'hash':<28}{len(hs):>16}")
    print(f"\n  Hash turns a range scan into a scatter/gather across all {SHARDS} shards;")
    print("  tail latency is the slowest shard, and it doesn't scale with more shards.")


def compound_key() -> None:
    """The escape hatch: hash the partition key, sort the rest."""
    print("\nCompound key — partition by user_id (hash), sort by timestamp within:\n")
    users, events_per_user = 5_000, 40
    counts = [0] * SHARDS
    for u in range(users):
        counts[hash_shard(f"user{u}", SHARDS, seed=2)] += events_per_user

    # "events for user U in a time window" → one shard, scanned in sort order.
    shards_for_user_query = 1
    print(f"  write balance across shards (skew)      {skew(counts):>8.2f}")
    print(f"  shards touched by a per-user time scan  {shards_for_user_query:>8}")
    print("\n  Balanced writes AND single-shard range scans — you just can't scan")
    print("  ACROSS users by time cheaply. Pick the partition key for your read path.")


def main() -> None:
    distribution_table()
    range_query_cost()
    compound_key()


if __name__ == "__main__":
    main()
