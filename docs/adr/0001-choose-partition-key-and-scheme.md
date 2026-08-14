# ADR-0001 — Choose the partition key and scheme by the read path

**Status:** Accepted · **Context:** picking a partition key and hash vs key-range

## Context

Sharding a dataset forces two coupled choices: **which attribute is the partition key**,
and **how keys map to shards** (key-range vs hash). Both are very hard to reverse once data
exists — changing either moves most of the data. Chosen by habit ("hash everything" or "just
range on the id"), they produce either hot spots that no capacity fixes or range queries
that scatter across every shard.

## Decision

Choose the partition key from the **query that must be fast**, then pick the scheme:

- **Key-range** when the dominant read is a **range scan** over the key (time windows,
  alphabetical ranges) *and* the key is not monotonic in write time. Scans hit one shard.
- **Hash** when writes use a **monotonically increasing key** (timestamps, auto-increment)
  or when even write distribution matters more than range scans. Accept that range scans
  become scatter/gather across all shards.
- **Compound key** (hash a prefix, sort by the rest) when you need both — balanced writes
  and a range scan *within* a prefix (e.g. one user's events by time). This is the default
  for event/time-series data keyed by an entity.

## Rationale

- A **monotonic key under key-range** puts 100% of current writes on one shard (measured:
  skew 8.00 on 8 shards) while the rest idle — a hot spot capacity can't cure.
- **Hash** keeps writes even (skew ~1.01) but a range scan touches every shard (measured: 8
  of 8), so its tail latency is the slowest shard and doesn't improve with more shards.
- A **compound key** recovers single-shard range scans (1 shard) while staying balanced
  (skew ~1.06) — at the cost that you can't scan across the prefix cheaply.

## Consequences

**Positive**

- The hot request path maps to a single shard; the system scales by adding shards instead
  of fighting a hot spot or a fan-out.
- The irreversible decision is made deliberately, against the actual workload.

**Negative / trade-offs**

- Optimizing the key for one access pattern makes the *other* pattern a scatter/gather. If
  two access patterns both need to be fast, that pushes toward a secondary index (its own
  local-vs-global trade-off, in the sibling lab) or a second denormalized copy.
- The choice is durable; a workload shift can leave you with the wrong key and an expensive
  migration.

## Notes

Before sharding at all: confirm a single node truly can't hold the data or the write rate.
A read bottleneck is solved by a **read replica**, not a shard — sharding adds cross-shard
transactions, routing, and rebalancing you otherwise avoid entirely.
