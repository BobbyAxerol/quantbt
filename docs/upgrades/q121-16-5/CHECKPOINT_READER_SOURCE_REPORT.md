# Checkpoint Reader And Scanner Source Report

12 November 2026, Asia/Saigon. **SYNTHETIC_GATE_FAIL_RETAINED.**
[Registration](CHECKPOINT_READER_SOURCE_REGISTRATION.md),
[machine facts](checkpoint_reader_source_result.json),
[cleanup](../../maintenance/Q121_16_5_CHECKPOINT_READER_SOURCE_CLEANUP.md),
[phase](../../../upgrade/implement.md#q121-16-5).

## 1. Status And Actual Scope

Reader/scanner source is implemented, but this task is **not qualified complete**.
Seal and collection PASS; pure run stops at its first failing test assertion.
Architecture NOT_RUN. All source and failed evidence are retained; no repair or
test retry after failure. Actual W0/W1 decode and native remain unauthorized.
Six actual source cases/output bounds stay HELD/UNKNOWN; phase16.5 OPEN.

## 2. Baseline And Protection

Baseline53e912e, existing core1.2.1/native0.4.4. No native artifact was opened,
installed or rebuilt. Seal binds1,226source pins,118predecessor/metadata hashes,
942historical stat identities and four stat-only actual payload references.
Historical receipts and unrelated owner edit in implement.md are preserved.

## 3. Planned Versus Actual

| Work | Actual disposition |
|---|---|
| Bounded bytes-only reader/bootstrap | Implemented;8new reader cases PASS, further cases unrun |
| Source scanner | Implemented;19cases collected, all NOT_RUN |
| Complete prior pure roster | Fresh485primary +16subtests PASS; not added twice |
| New reader/scanner roster |86collected:8PASS,1FAIL,77NOT_RUN |
| Architecture | NOT_RUN after first failure |
| Host cleanup/custody | PASS within operational scope only |

## 4. Source And Authority Mapping

`limited165/checkpoint_reader.py` takes supplied bytes and immutable
CheckpointPlan; it has no filesystem opener, command runner or native import.
It reuses strict JSON, CheckpointPlan/preflight and original row validation.
`limited165/checkpoint_scan.py` reuses source-invalidation lowering and cold
SourceEvent/_Prefix without debit/matching. A closed research context authenticates
the predecessor and carries the existing source/pure budget. No new public
endpoint or package export, account engine, default or Rust change.

## 5. Contract And Static Review

Implemented contracts: encoded identity before bounded zlib; single member,
CRC/EOF/no trailing bytes, exact raw identity, strict schema/cursor/clock/lineage;
exact bootstrap schema, positive retained quantities, unknown individual ages.
Pair preflight includes two one-byte rejection probes inside16MiB; cap-sized
inputs without that headroom reject. There is no durable real-read grant here.

Scanner exports source/group/retained/tombstone/dependency/arrival inventory;
its displayed capacity is not a fill prediction or additive competition budget.
Internal scheduler fanout/getter bytes remain UNKNOWN. Caps:65,536keys,4slots,
2MiB JSON inventory, fail closed without truncation. These source contracts
are not all verified yet.

Static reviewer found numeric-exponent allocation and missing-snapshot/empty-
history conflation before seal. Both were corrected before execution, with
new tests. Update-only bootstrap levels retain unknown ages. Numeric strings
are bounded before Fraction conversion. Those added tests remain NOT_RUN after
the earlier assertion failure; static review does not replace their execution.
Reviewer closed before seal; no payload access/tests/imports by reviewer.

## 6. Tests And First Divergence

Guarded fresh collection:571primary cases across14files PASS.
Execution: **493primary PASS +16subtests PASS;1FAIL;77NOT_RUN;0SKIP**.
There are509passed call records, not509distinct primary tests. First failure:

`test_checkpoint_reader.py::test_gzip_identity_crc_eof_and_exact_lengths[trailing-TRAILING_MEMBER_OR_BYTES]`

- Expected regex: `CHECKPOINT_TRAILING_MEMBER_OR_BYTES`.
- Actual rejection: `CHECKPOINT_GZIP_TRAILING_MEMBER_OR_BYTES`.
- Decoder rejects the trailing bytes; test fails because its expected name
  omits `GZIP_`. This assertion error is the implementation author's mistake.
- The following concatenated-member case has the same expected-name spelling;
  it was not executed. Do not count that branch PASS by inspection.

Eight new PASS cases cover filesystem-free valid decoding/immutability and
encoded size/hash, raw hash/short/long, CRC corruption and truncation rejection.
Scanner goldens, remaining bootstrap/JSON/expansion/pair/decimal gates and
architecture remain unverified. No source/test modification after failure.
Exact commands use the registered Q121165_ACTUAL_CONTEXT and the existing
actual165_control seal/collect/tests/cleanup chain; architecture was not invoked.

## 7. Economics And Evidence Limits

No market backtest, actual source read/decode, financial result or calibration.
The witnessed trailing-byte rejection is not complete reader/scanner proof,
observed liquidity certification or a full-output bound. Existing economic,
source-sequence/receive-clock and observed-calibration limits remain unchanged.

## 8. Resources And Cost

Collection2.264373s; pure20.072915s (pytest18.01s). Peak sampled owned RSS
245,538,816B, below512MiB. Preparation0.443985s; pre-cleanup225.479982s carries
202.698709s. Reserve30s cleanup/static/metadata: **255.479982/600s upper debit**,
not a product-speed benchmark or measured total elapsed time. Full cleanup
elapsed time was not instrumented. All old costs remain charged.

At cleanup: scratch0, six lanes combined retained4,018,176B, phase nonraw
49,614,848B, diskfree12,180,258,816B, inodes6,203,047, RAMavailable7,173,992,448B.
Later compact metadata adds a few blocks; guards remain binding. No cap raise.
Old real-read556.990146s, expanded1,806,944,841B and bounded-native45/64 unchanged.

## 9. Usability And Compatibility

Research-only functions; caller cannot acquire decode/native authority through
their return values. Real read intents/reservation remain0; original sealed
admission flags remain false. No wheel/installed-consumer/public endpoint claim.

## 10. Defect And Remaining Work

Known defect: expected error spelling for two synthetic gzip-negative cases.
This is not a demonstrated financial/accounting error.77cases and architecture
remain unrun, not waived. Real-source inventory and internal/output bounds are
separate held work. Do not promote unexecuted synthetic checks or unknown terms.

## 11. Next Minimal Evidence

[Narrow assertion successor proposal](CHECKPOINT_READER_ASSERTION_SUCCESSOR_PROPOSAL.md):
correct only the two expected strings; preserve the decoder, inputs and FAIL;
fresh sealed synthetic qualification, architecture and cleanup after approval.
The next retained-cap proposal is explicit; no extra capacity is consumed now.
Actual checkpoint/bootstrap decode and native stay separately approved.

## 12. Cleanup And Rollback

Host review158PIDs,0busy;1,226source pins and11current evidence files protected
before/after exact synthetic scratch deletion. Historical hashes/stats reconcile.
Observed filesystem free delta+6,778,880B. Legacy removed_logical_bytes3,817,472
is allocated st_blocks, not logical length or a second reclaimed-space measure.
No data/artifact/source/environment/cache/service deleted. No active workers.
No production feature is enabled; reverting research source is not permission
to delete failure evidence. Local commit only; no CI/push/release or16.6.

## 13. Artifact Index

Create-only lane `.maturin/q121-16-5/attempt-001/checkpoint-reader-source-01` holds
entry, collection/test intent/log/JUnit/results/receipts, cleanup and budget.
Machine facts bind every current evidence hash and the final metadata binds
those facts. Failed collection/execution counts are reconciled by node ID;
source/payload custody is checked again after cleanup and commit.
