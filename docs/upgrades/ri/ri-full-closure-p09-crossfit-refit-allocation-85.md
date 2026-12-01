# RI Phase 9 — Cross-fit refit allocation

Sensitivity refits reuse the existing fit logic and skip allocating the
per-origin ledger that their caller discarded. The main fit still
publishes its complete ledger. The report bytes, fit counts and numeric
results match the exact source preimage through the public cross-fit
report entry point on both synthetic profiles.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p09) ·
[Machine receipt](ri-full-closure-p09-crossfit-refit-allocation-85.json)

| Synthetic profile | Main-fit rows retained | Refits | Discarded rows before → after | Exact report bytes |
| --- | ---: | ---: | ---: | ---: |
| 36 origins, 6 market blocks | 180 | 40 | 732 → 0 | 27,185 |
| 240 origins, 12 market blocks | 7,140 | 444 | 72,420 → 0 | 434,376 |

The three uninstrumented runs per side give medians of about 9.0 ms on
the short profile and 360.6 ms before and 349.9 ms after on the many-block profile.
The single traced peak per side is essentially unchanged. This scope
establishes the allocation reduction on the synthetic reports. Wider
performance and statistical qualification require their declared
producer inputs and permissions.

Twelve focused source tests passed. Cleanup reverified 18 pins, reviewed
179 host process entries and left zero scratch. Exact synthetic inputs,
report hashes and logs are retained. RI owns this reducer change. Q121
owns the independent `/86` opening-frontier contract. RI-12 needs to
requalify the installed source on the next exact tuple. This work runs
zero native accounts or optimizers and books zero independent looks.
