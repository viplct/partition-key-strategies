# Partition Key Strategies

Runnable simulations of the hardest-to-reverse decision in a sharded system: the
**partition key and scheme**. How hash and key-range trade range scans against hot
spots, why virtual nodes fix *key* skew but never *load* skew, and how a single
celebrity key melts one shard until you split it.

Pure standard library — no services, no dependencies. Deterministic models, so the
tables below reproduce exactly.

> Part of my [Solution Architect labs](https://longpham.tech). Companion write-up: [The Partition Key Decision You Can't Take Back](https://longpham.tech/blog/partition-key-strategies).

---

## Why this matters (the Solution Architect angle)

Sharding is the heavy-machinery answer to scale — reach for it only when one node
genuinely can't hold the data or the write throughput (a read-only bottleneck wants a
replica, not a shard). Once you do shard, the **partition key** governs everything:
know the key and a request goes straight to one shard; don't, and it scatters across all
of them. The scheme is very hard to change later. This lab measures the three trade-offs
that decision turns on, so "pick a good key" stops being hand-waving.

## Quick start

Requires only Python 3.10+.

```bash
make distribution   # hash vs key-range: load balance, hot spots, range-query cost
make consistent     # virtual nodes fix key skew; a hot key still skews load
make hotkey         # one celebrity key melts a shard; a random-suffix split spreads it
```

## 1. Hash vs key-range — the core trade-off (`make distribution`)

Where the *current* write load lands (8 shards, fair share = 12.5%):

```
  workload                scheme        busiest shard     skew
  ------------------------------------------------------------
  uniform keys            key-range             12.6%     1.01
  uniform keys            hash                  12.6%     1.01
  monotonic (timestamp)   key-range            100.0%     8.00
  monotonic (timestamp)   hash                  12.6%     1.01
```

A **monotonically increasing key** (a timestamp, an auto-increment id) is the classic
trap: with **key-range** every new write lands in the top range, so **one shard takes
100% of current writes** while the other seven idle. **Hash** scatters them and stays
even. But hashing isn't free — it destroys ordering:

```
Range-query cost — a scan over a contiguous 1% slice of the key space:
  key-range                                  1   shard touched
  hash                                       8   shards touched
```

Key-range answers a range scan from **one shard**; hash turns it into a **scatter/gather
across all 8**, whose latency is the slowest shard and doesn't improve as you add shards.

**The escape hatch — a compound key** (partition by `user_id` via hash, sort by
`timestamp` within the shard):

```
  write balance across shards (skew)          1.06
  shards touched by a per-user time scan         1
```

You get **balanced writes and single-shard range scans** — the best of both — as long as
your read path is "one user's rows in a time window", not "all users by time". Pick the
partition key for the query you must serve fast.

## 2. Virtual nodes fix key skew, not load skew (`make consistent`)

Consistent hashing places nodes on a ring. With one point per node the ring is lumpy;
**virtual nodes** average the arcs out:

```
   vnodes/node  ring points   key skew
  ------------------------------------
             1           10       3.20
             4           40       1.96
            16          160       1.56
            64          640       1.19
           256         2560       1.12
```

Skew (busiest node / fair share) falls from **3.20 → 1.12** as virtual nodes rise. But an
even *key* split is not an even *load* split, because real access is skewed:

```
  key-distribution skew (how many keys each node owns)     1.12
  request-LOAD skew (skewed/Zipf access to those keys)     1.84
```

Keys are balanced (1.12) yet **request load is lopsided (1.84)** — a few hot keys pin one
node above its share. The ring can't fix that; the load lives inside the keys.

## 3. The hot key: split it or melt a shard (`make hotkey`)

One celebrity key (viral post, top-seller's stock counter) taking 30% of traffic is
indivisible — it all hashes to one shard. Splitting it into `K` sub-keys with a random
suffix fans the traffic out (16 shards, fair share = 6.2%):

```
   hot-key splits  busiest shard  shards spanned  read fan-out
  ------------------------------------------------------------
                1          34.3%               1             1
                2          19.3%               2             2
                4          12.0%               4             4
                8          12.0%               6             8
               16          11.8%               9            16
               32           8.2%              15            32
```

Undivided, the hot key pins one shard at **~34% — ~5x its fair share** — while 15 shards
idle. Splitting drops the busiest shard back toward fair. **The catch:** a split fans out
*writes* cleanly, but every *read* must now gather all `K` sub-keys (read fan-out = `K`)
and you must track which keys are split. So you split **only known-hot keys**, not
everything. (Note the diminishing returns and collisions past K=4 — random suffixes can
still land two sub-keys on the same shard.)

## What's inside

```
sim/distribution.py        hash vs key-range: balance, hot spots, range cost, compound key
sim/consistent_hashing.py  virtual-node key skew, and why load skew survives it
sim/hot_key.py             a celebrity key on one shard; random-suffix split spreads it
sim/_hashing.py            deterministic hash/skew helpers
docs/architecture.md       Walkthrough
docs/adr/                  Decision records
```

## Design decisions

- [ADR-0001 — Choose the partition key and scheme by the read path](docs/adr/0001-choose-partition-key-and-scheme.md)
- [ADR-0002 — Handle hot keys and load skew deliberately](docs/adr/0002-handle-hot-keys-and-load-skew.md)

## Honest caveats

- These are **models**, not a cluster — they isolate each mechanism and its shape, not
  production latencies. The behaviours (monotonic key → hot range; hash → scatter scans;
  vnodes shrink key skew; a hot key survives all of it) are real and transfer.
- Rebalancing cost (why `mod N` is a trap, and consistent hashing's real payoff — minimal
  data movement on membership change) and request routing live in the sibling lab
  `shard-rebalancing-and-routing`.

## License

MIT — it's a learning lab, take anything useful.
