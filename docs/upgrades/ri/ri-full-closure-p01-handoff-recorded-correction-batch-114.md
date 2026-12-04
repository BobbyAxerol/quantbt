# RI Phase 1 — Q121 /114 multi-order recorded correction handoff

RI authenticated Q121 `293c9db` from sealed /113 `44d21cc`. The
33 committed paths include six packaged Python paths, 16 Rust paths
and one new test source. Core sdist, both core wheels, native wheel
and ELF reverify. All 461 case IDs match across the three producer
roles, including the 446 predecessor cases and all 15 focused batch
cases. The eight initial fixture failures retain their exact
assertions and source.

Four current checkpoint packets and the inherited /113 packet match
their stored and raw digests and logged restore roles. The spot
controls retain two correction receipts at 29 and later fills at
34 and 36. The linear controls retain both correction receipts at
37 with no suffix fills. The /113 predecessor refuses the new batch
in typed ingress, component ingress and append. RI ran zero new
accounts, restore sessions or independent reads.

`OrderExecutionRecordedCorrectionBatchV1` and its leg schema
introduce `order_recorded_correction_batch_v1`. The producer joins
monetary roots by source event and order. The APF projection
still joins events and fees by the engine-assigned report ID.
The native report-column schema is byte-identical. The affected
consumer exit must preserve both per-order receipts at one clock,
apply the account delta once per physical account and keep distinct
fees and knowledge times. Q121 owns the batch, order and journal.
RI owns the projection and will qualify the exact installed pair.
OMA owns applicability to venue profiles.

The custody layer adds 121 paths, changes 30 and removes zero.
RI verifies its 541,042-entry projection, 128 input digests twice
and all 33 committed path identities with zero scratch. The Q121–RI
and Q121–OMA plan previews pass. The RI–OMA plan retains one append
hunk. Custody owners, broader profiles, independent review and
release retain their gates.

[Machine receipt](ri-full-closure-p01-handoff-recorded-correction-batch-114.json) ·
[Prior /113 handoff](ri-full-closure-p01-handoff-recorded-single-spot-reduction-113.md)
