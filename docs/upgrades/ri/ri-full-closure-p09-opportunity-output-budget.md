# RI Phase 9 — Opportunity report byte admission

The public opportunity reader previously validated its canonical report
as an immutable Record before it applied the output byte cap. A retained
synthetic case uses 13,596 source bytes and produces 25,915 report bytes.
With a cap of 25,914 bytes, the case reproduced an unnecessary Record
validation after the source admitted.

The reader now measures the canonical UTF-8 payload before constructing
the Record. The one-byte-short case raises the existing typed
`ResourceLimit` before validation. At 25,915 bytes the report remains
byte-identical and retains SHA-256
`02074d92d29b5b415284f8f80a34dabbd1a7d8027d20496eca4f4f7b3961a4f2`.
Accepted reports continue using the existing Record validation. The
fix removes the second parse on over-budget results. View construction
and the first serialization still require route-level memory bounds.

The related source suites pass 63 cases at a peak RSS of 193,184 KiB.
The red failure remains retained. Cleanup removes 88 temporary files
and 37 internal links across the two exact test roots, verifies nine
hashes, observes 958,464 additional free bytes and leaves zero scratch.
All tests use synthetic or retained diagnostic fixtures. No native
financial execution or holdout reads occurred.

RI owns opportunity report admission. Q121 and OMA own native receipt
and policy behavior within their scopes. The new limit case is ready
for the next installed-reader roster.
[Machine receipt](ri-full-closure-p09-opportunity-output-budget.json) ·
[Catalog shape measurements](ri-full-closure-p09-catalog-parsed-memory-120.md)
