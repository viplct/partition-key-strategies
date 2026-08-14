# ADR-0002 — Handle hot keys and load skew deliberately

**Status:** Accepted · **Context:** even key distribution still leaves load skew

## Context

A common assumption is that a good hashing scheme — consistent hashing with enough virtual
nodes — gives even load. It gives even *key distribution*. Request load follows a skewed
(Zipf-like) access pattern, so a handful of hot keys, or a single celebrity key, can pin one
shard far above its fair share no matter how balanced the ring is. This is a distinct
failure mode with its own fixes.

## Decision

Treat key balance and load balance as **separate problems**:

- Use **virtual nodes** (dozens to hundreds per physical node) so *key* distribution is even
  and adding/removing a node moves a fair slice. This is the default, always on.
- For **load** skew, do nothing extra until a shard is measurably hot — then identify the
  responsible key(s) and apply the smallest fix that works:
  - **Cache** the hot key's reads (a read-heavy celebrity key often needs nothing more).
  - **Split** a hot key into `K` sub-keys with a random suffix, fanning its writes across
    shards — accepting that reads must gather all `K` sub-keys, plus bookkeeping of which
    keys are split. Apply to **known-hot keys only**.
  - **Isolate** a persistently hot key onto its own dedicated shard/node.

## Rationale

- Measured: at 256 virtual nodes/node keys are even (skew 1.12) yet request load is skewed
  (1.84), and a single key taking 30% of traffic pins one shard at ~34% (~5x fair share on
  16 shards). The ring cannot touch load that lives inside one key.
- Splitting is measured to drop the busiest shard from 34.3% (K=1) toward ~8–12% (K=4–32),
  with **diminishing returns and collisions** past K=4 — so K is chosen small and per-key,
  not applied globally.
- Read fan-out grows linearly with `K`, so a blanket split would tax every read to fix a few
  keys — the reason splitting is targeted, not default.

## Consequences

**Positive**

- Common case stays simple (vnodes only); complexity is added only where a real hot shard is
  measured.
- Each fix's cost is explicit: caching (staleness), splitting (read fan-out + bookkeeping),
  isolation (a bespoke shard to operate).

**Negative / trade-offs**

- Split keys need application-level bookkeeping and gather-on-read logic — a correctness
  surface that must be maintained.
- Hot keys are often dynamic (today's viral post); detecting and reacting to them is an
  operational capability, not a one-time config.

## Notes

A hot key can also be a hot *write* on an invariant (a single stock counter) — splitting the
counter across sub-keys means the true total is the sum of sub-counters, which trades exact
real-time reads for write throughput. Whether that's acceptable is a product decision.
