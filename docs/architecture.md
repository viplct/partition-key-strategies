# Architecture walkthrough

Sharding (horizontal partitioning) splits one dataset across many nodes so the system can
hold more data and absorb more writes than a single machine. It is expensive machinery:
reach for it only when one node genuinely can't cope with the **data volume or write
throughput** — a read bottleneck wants a read replica, and modern hardware holds far more
than teams assume. Once you shard, one decision dominates all others: the **partition
key**. This lab measures the three trade-offs that decision turns on.

## 1. The partition key is the architecture (context)

Every request either **knows the partition key** — and goes straight to one shard — or it
**doesn't**, and must fan out to every shard (scatter/gather). The scheme is very hard to
change after data exists, because changing it moves most of the data. So the key is chosen
for the access pattern you must serve fast, and lived with.

## 2. Hash vs key-range — balance vs range scans

`distribution.py`: the two classic schemes trade the same property in opposite directions.

- **Key-range** — contiguous ranges per shard. A range scan hits one shard (cheap). But a
  **monotonically increasing key** (timestamp, auto-increment id) sends every new write to
  the top range: **one hot shard at 100% of current writes** while the rest idle.
- **Hash** — `hash(key) % N` scatters writes evenly even for monotonic keys, but destroys
  ordering, so a range scan becomes a **scatter/gather across all N shards** — tail latency
  is the slowest shard, and it doesn't improve as N grows.
- **Compound key** — hash a prefix (`user_id`), sort by the rest (`timestamp`). Writes stay
  balanced (skew ~1.06) **and** a per-user time-range scan hits one shard. The limit: you
  can't scan *across* the prefix cheaply. Choose the prefix for the query that must be fast.

## 3. Consistent hashing — key skew vs load skew

`consistent_hashing.py`: consistent hashing's headline property is minimal data movement on
membership change (measured in the sibling rebalancing lab). Here we isolate two properties
it is wrongly assumed to give for free:

- **Even keys** — one ring point per node is lumpy (skew 3.20); **virtual nodes** average
  the arcs and drive skew toward 1.0 (1.12 at 256 vnodes/node).
- **Even load** — an even key split is *not* an even request split. Real access is skewed
  (Zipf), so a few hot keys pin one node above its share (load skew 1.84 vs key skew 1.12).
  The ring cannot fix this; the imbalance lives inside individual keys.

## 4. The hot key — the failure the ring can't touch

`hot_key.py`: a single celebrity key (viral post, a top-seller's stock counter, a status
row) is indivisible — all its traffic hashes to one shard, pinning it at ~5x fair share
while the rest idle. The mitigation is to **split the key** into `K` sub-keys with a random
suffix (`post42#0..post42#{K-1}`), fanning its traffic across shards. The trade-off is
asymmetric: it splits **writes** cleanly but forces a **read** to gather and merge all `K`
sub-keys (read fan-out = K), plus bookkeeping of which keys are split. So it's applied to
**known-hot keys only** — never as a blanket policy. Alternatives for a persistently hot
key: give it its own dedicated shard/node (isolation), or absorb its reads in a cache.

## 5. What to take to an interview

- **Shard only when a single node can't hold the data or the write rate.** Read-bound →
  replica. Don't shard early.
- **The partition key is a near-irreversible decision** — choose it for the read path that
  must be fast; changing it later moves most of the data.
- **Hash vs key-range is range-scans vs hot spots.** A monotonic key + key-range = one hot
  shard; hash fixes writes but scatters scans. A **compound key** buys back locality.
- **Virtual nodes even out keys, not load.** A **hot key** survives every balancing trick;
  isolate it or split it with a random suffix, accepting the read fan-out.
