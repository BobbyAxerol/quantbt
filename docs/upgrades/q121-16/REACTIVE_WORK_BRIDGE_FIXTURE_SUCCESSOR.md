# Reactive Work Bridge - Exact Batch Fixture Successor

17 November 2026 UTC; in-scope recovery under the completion contract.
`pure-01` retains 49 PASS/1 FAIL, 5.782710640 seconds, no guard error and no
native/account/process/build execution. The exact batch adapter's existing
scalar-retention assertion correctly requires `retain_metric_paths`; the
injected owner omitted that attribute. Production and expected work unchanged.

Set only this fixture's explicit retention flag to false, matching its empty
metric paths. The common fixture participates in the earlier 49 nodes, so run
the affected suite anew; do not call those old nodes current-source reuse.
Continue the previously unexecuted pure suites, architecture and cleanup only
after PASS. Preserve the old JUnit/log/receipt/source seal and exact fixture
preimage. No native/account retry, Rust change, cap or deadline reset: original
19:00 UTC, 1,800 command seconds/512 MiB RSS/64 MiB scratch/32 MiB retained.

The following `source-gate-02` verified unchanged Rust, then failed creating an
already-existing create-only reuse index (0.757070443 seconds). Preserve both
receipts. Successor `seal-03` accepts the existing index only after exact value
equality; otherwise fail, never overwrite. This is publisher idempotence, not a
test/native retry or a waiver. Production/fixture remain as already specified.
