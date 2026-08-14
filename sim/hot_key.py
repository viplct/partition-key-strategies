"""The hot key: when one key's traffic melts a single shard, and how to split it.

Consistent hashing and virtual nodes spread *keys* evenly, but a single celebrity
key — a viral post, a status page, a top-seller's stock counter — is indivisible:
all of its traffic hashes to exactly one shard. That shard can sit at many times its
fair share while every other shard is bored. No amount of rebalancing helps, because
the load is inside one key.

The fix: split the hot key into K sub-keys with a random suffix — `post42#0`,
`post42#1`, ... `post42#{K-1}` — so its traffic fans out across K shards. The catch:
this splits *writes* cleanly (append/increment go to a random shard), but a *read*
must now gather and merge all K sub-keys. So you only do it for known-hot keys, and
you keep bookkeeping of which keys are split.

Run:  python sim/hot_key.py   (or: make hotkey)
"""

from __future__ import annotations

from _hashing import hash_shard

SHARDS = 16
TOTAL_REQUESTS = 1_000_000
HOT_FRACTION = 0.30      # one celebrity key draws 30% of all traffic
COLD_KEYS = 50_000       # the rest spread over many ordinary keys


def hottest_share(splits: int) -> tuple[float, int]:
    """Busiest shard's traffic share when the hot key is split into `splits` sub-keys.

    Returns (busiest-shard % of all traffic, shards the hot key now spans).
    Read fan-out for the hot key == `splits` (must gather every sub-key).
    """
    load = [0] * SHARDS
    hot = int(TOTAL_REQUESTS * HOT_FRACTION)
    cold = TOTAL_REQUESTS - hot

    # Hot key: each request picks one of `splits` sub-keys round-robin (a random suffix
    # in production); splits=1 means the key is undivided.
    for i in range(hot):
        subkey = f"post42#{i % splits}"
        load[hash_shard(subkey, SHARDS, seed=5)] += 1

    # Cold keys: ordinary evenly-spread traffic.
    for i in range(cold):
        load[hash_shard(f"key{i % COLD_KEYS}", SHARDS, seed=5)] += 1

    spanned = len({hash_shard(f"post42#{s}", SHARDS, seed=5) for s in range(splits)})
    return max(load) / TOTAL_REQUESTS * 100, spanned


def main() -> None:
    print(f"{SHARDS} shards, {TOTAL_REQUESTS:,} requests, one key = {HOT_FRACTION:.0%} "
          f"of traffic (fair share/shard = {100 / SHARDS:.1f}%).\n")
    print(f"  {'hot-key splits':>15}{'busiest shard':>15}{'shards spanned':>16}"
          f"{'read fan-out':>14}")
    print(f"  {'-' * 60}")
    for splits in (1, 2, 4, 8, 16, 32):
        busiest, spanned = hottest_share(splits)
        print(f"  {splits:>15}{busiest:>14.1f}%{spanned:>16}{splits:>14}")
    print("\n  splits=1: the undivided hot key pins one shard at ~34% — ~5x its fair")
    print("  share — while 15 shards idle. Splitting fans its writes out and the busiest")
    print("  shard falls back toward fair. Cost: a hot-key READ must gather all K")
    print("  sub-keys (read fan-out = K), plus bookkeeping of which keys are split.")
    print("  So split only known-hot keys, not everything.")


if __name__ == "__main__":
    main()
