# Dtype Boundary Successor Result

12 November 2026, Asia/Saigon. **DTYPE_WITNESSES_PASS / PURE_FAIL_RETAINED.**
[Approved registration](ACTUAL_OUTPUT_DTYPE_SUCCESSOR_REGISTRATION.md),
[machine facts](actual_output_dtype_successor_result.json),
[cleanup](../../maintenance/Q121_16_5_ACTUAL_OUTPUT_DTYPE_SUCCESSOR_CLEANUP.md)
and [phase](../../../upgrade/implement.md#q121-16-5).
The narrow dtype repair is verified; the full pure gate is not complete.

## Change And Authority

Exactly seven registered names map to canonical declarations: bool->|b1,
int8->|i1, uint8->|u1, uint32-><u4, uint64-><u8, int64-><i8, float64-><f8.
Layout construction and getter/roster comparison share this boundary. No NumPy
array is cast or repaired. Runtime arrays must still match the declared dtype,
shape and bounds exactly; immutable capture owns the original bytes.

Canonical layouts/plan identities are representation-independent. Unsupported
primitive aliases, endian changes, object/structured/non-string declarations
remain rejected. Frozen actual_roster.json and its SHA remain unchanged.
No src/quantbt, Rust, matching, account, risk, fee, funding, clock, alpha, model,
metric, endpoint, wheel or default change. The exact wheel is a historical
binding only; it was not opened, staged, imported or executed in this lane.

The successor harness authenticates original logs/JUnit/receipts against the
committed facts and fixed exit hashes, rather than trusting freshly calculated
hashes alone. It carries the old budget and enforces combined retention.
Resource admission/monitoring stays enforced; terminal failure/cleanup may
inspect breached-resource snapshots without permitting more execution.
Eight new synthetic custody/resource/debit tests were collected, **NOT_RUN**
because the earlier wire fixture stopped execution. Static review and successful
seal/custody checks are not substitutes for those unexecuted tests.

## Planned And Actual Tests

Fresh native-denied collection: **375 primary cases across nine files, PASS**.
This includes the original332 cases,35 focused dtype cases and8 harness cases.
No oldPASS count is represented as a new execution.

| File / gate | Actual result |
|---|---|
| Source FX lowering |22primary +7additional subtests PASS |
| Independent source/depletion oracle |58primary PASS |
| Actual wire/codec |87primary PASS,1FAIL |
| Sparse zero-base policy |5NOT_RUN |
| Legacy adapter/packet/ledger/bound pure regressions |194NOT_RUN |
| New harness custody/resource/debit tests |8NOT_RUN |
| Architecture |NOT_RUN: prerequisite pure gate failed |

Total: **167 distinct primaryPASS +7subtestsPASS,1FAIL,207primaryNOT_RUN**,
zero skips. Report hooks contain174passed call records because seven subtests
repeat their parent's nodeid; this is not174distinct primary tests.

All35 dtype cases passed: seven alias/canonical layout, fingerprint and plan
identity equivalences with byte/header/ownership checks;22 unsupported
declaration negatives; five runtime mismatch/no-cast negatives; one wrong-
primitive roster negative. All six synthetic native-class getter cases passed,
covering the frozen274getters plus risk_summary callable. These are synthetic
objects, not live native or actual-source cardinality proof.

WirePASS also covers null versus empty, signed-alias failure custody, duplicated
history/alias budgets, NPZ/gzip/JSON/NPY bounds, Fortran/incompressible bytes,
row-validity masks, immutable ownership, unknown/oversized domains, partial
operation markers, exception rejection, post-return/manifest-link failures,
serialized depth and mask preflight. The missing-COMMIT case passed.

## First New Failure And Stop

Node `test_actual_wire.py::test_closed_commit_seal_is_required_and_caller_pinned[wrong]`:
the synthetic fixture opens the published COMMIT file for overwrite. Publication
deliberately gives that file mode0444; write_bytes raises PermissionError before
the reader's wrong-hash assertion executes. This is a test-fixture setup error,
not evidence that the reader accepted a wrong hash or that accounting failed.
No fallback, production permission relaxation or root-only rerun was used.

The failed source, logs, JUnit, receipt and all costs remain unchanged. No source
or test edits/retries occurred after this failure. Architecture was not run.
[A test-only successor is proposed](ACTUAL_COMMIT_FIXTURE_SUCCESSOR_PROPOSAL.md),
not executed or authorized by this report. It must not weaken create-only/read-
only production publication or modify retained historical packets.

## Source, Costs And Cleanup

Successor baseline23278ab; seal1,208source files. Only three existing research
files changed, plus the registered context/tests/registration. Production/Rust
agree with the predecessor. Fourteen old lane files plus the committed old
facts are hash-authenticated; all historical phase stat identities reconcile.
Original81PASS/7subtests/dtypeFAIL and historical qualification remain intact.

Collection1.746458s; tests3.957247s. Peak sampled owned RSS82,612,224B
(78.79MiB), not a matched product benchmark or speedup claim. Pre-cleanup ledger
**40.608864s** includes the carried34.467906s upper debit and source sealing.
Reserve30s for cleanup/static/metadata gives **70.608864/600s upper debit**,
not elapsed benchmark time. The observed cleanup command wall was0.930604s.
All prior read/decompression/native-attempt ledgers remain unchanged.

Host cleanupPASS:157PIDs,0busy owners,1,208source pins and11current evidence
files checked; old evidence hashes/stat identities remain unchanged. Remove
only registered synthetic scratch:450,560logical bytes, observed free delta
+819,200B. Scratch0; old+new source-package retained1,134,592B, phase nonraw
46,731,264B and free disk12,216,152,064B at cleanup. Later compact metadata is
additional and must remain within the unchanged caps. Reviewer closed.

## Limits And Next Gate

No retained payload/checkpoint decode, native import/account, staging, Rust
test/build, HTTP, optimizer, CI/push/release or16.6. This is not a financial,
observed-liquidity or calibration certificate. All six source cases remain
NOT_RUN and their actual full-output bounds UNKNOWN_HOLD. Q121-16.5 staysOPEN.
Next approval is the narrow synthetic COMMIT fixture successor, then fresh
pure/architecture/cleanup gates; source-read/native admissions remain separate.
