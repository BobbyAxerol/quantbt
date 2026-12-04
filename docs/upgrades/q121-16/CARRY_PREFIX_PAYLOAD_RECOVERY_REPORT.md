# Carry Prefix Payload Recovery

16 November 2026 UTC. **PASS_COLD_DATA_NOT_CHECKPOINT_OR_ACCOUNTING**.
This recovers data from the interrupted Q121 financial WFO study, not the older
private-alpha studies and not a new strategy experiment. Authority and details:
[admission](CARRY_PREFIX_PAYLOAD_RECOVERY_ADMISSION.md),
[machine index](carry_prefix_payload_recovery_result.json),
[previous header census](CARRY_PREFIX_HEADER_AUDIT_REPORT.md),
[original full-study contract](CARRY_FULL_RUNTIME_ADMISSION.md).

## Actual Work And Scope

The original study remains ETHUSDT 1h, rolling IS 730D, 28 monthly origins from
January 2022 through April 2024, 128 attempts/origin, seed 731, legacy TPE and
Ridge V1. Its original terminal receipt stays `FAIL_RETAINED/-15`, with 27/28
origin receipts. The exact failed resource predicate remains unknown.

Isolated worktree commit `03403b306f5ea170ba8a311f0fb34b05b77891a2` adds metered
read-only object recovery and shares file-read accounting with the header reader.
It reuses the existing logical codec and research-chunk identity checks. The
wrapper now seals restored ndarray buffers without changing dtype/shape/bytes;
raw-object caps remain distinct from the original codec's logical-value budget.
Canonical financial source, accounts, requests, sampler and native wheel did
not change. No native/JIT/optimizer call, model fit, account rerun or build ran.

All selected object descriptors were sealed before any blob decode. The reader
then verified compressed-part, raw-part and full-object SHA-256, exact chunk
identity and logical digest. The original absent final manifest/COMMIT was not
invented. Class names stayed data, not import instructions or live objects.

| Measurement | Result |
|---|---:|
| Selected objects successfully decoded |14,551 |
| Selected source header reads |24,693 /22,251,343 B |
| Compressed object bytes delivered |24,781,340 B |
| Total original delivered input |47,032,683 B /384 MiB |
| Raw object bytes restored |157,007,264 B |
| Decode debit, including one overflow byte/part |157,021,894 B /1 GiB |
| Sealed selected manifest, gzip |2,668,809 B |
| Complete small-table census, gzip /expanded |2,460,386 /31,383,390 B |
| Guarded decode command |70.540271 s /300 s |
| Sampled main-command tree RSS maximum |268,619,776 B /512 MiB |

The 28 large meta snapshots were decoded/identity-checked, but only their source
references and field/type inventory were retained anew. Their complete original
bytes remain intact. This is not another 157 MB disk copy. Generated small-table
output was independently read back, and all four own-output passes together
expanded 125,533,560 B within the 128 MiB readback cap; they read no original blobs.

## Verified Trial Frontier

The census now establishes original Optuna terminal **states and values**, not
just the number of header declarations.

| Item | Verified Result |
|---|---:|
| Terminal proposal records |3,568 |
| COMPLETE |2,063 |
| PRUNED |1,505 |
| FAIL terminal records |0 |
| Returned records from complete folds |3,456 = 27 x 128 |
| Matching COMPLETE objective bits versus original returns |2,063 /2,063 |
| Returned COMPLETE objective/params checks |1,983 |
| Returned PRUNED disposition/params checks |1,473 |
| Study 27: COMPLETE / PRUNED |80 / 32 |
| Intent without objective/terminal |study 27, trial 112 |

Every returned record was joined by its actual trial ID, not merely its position
in a list. All 27 complete folds retain 128 original records. The final study has
terminal IDs 0--111; 112 has an archived intent but no terminal outcome; 113--127
have not been proposed in the archive. Thus 15 slots are not yet intended and one
is unfinished. This is **not** a claim that exactly 16 financial accounts remain.
The missing packet/supplement for account 2535 still needs separate inspection.
No FAIL terminal records does not make the interrupted full study a PASS.

## Candidate Coverage Insight

1,504 of the 1,505 PRUNED terminals repeat an identical canonical parameter dict
already seen in that study. The one nonrepeated PRUNED is study 23/trial 97, with
original recorded reason `ZERO_DAILY_RETURN_VARIANCE`; it was not assigned score 0.
This is an archived reason, not an independently recomputed financial metric.

The 27 complete studies contain 58--89 distinct canonical terminal parameter dicts
each despite 128 attempts. The partial final study contains 80 distinct dicts in 112
terminal attempts. Parameter uniqueness is not behavioral/economic-path
uniqueness or effective dimension. These counts do not justify changing the
registered sampler, adding trials or dropping failures. They do show why the
final work/coverage report must separate attempted slots, distinct params,
successful objectives, counterfactual labels and actual account starts.

## Model And History Data Are Present

The 13 meta-model payloads are complete serialized `qms-model-bundle-v1` JSON,
not just model IDs. All content digests and named model IDs were independently
verified using the existing source-defined canonical digest. Each includes
coefficients, scaler, reference Gram/b, fit-row/revision references and settings.
All 13 have four coefficients/scaler features and the same recorded Ridge V1
settings: lambda 10, minimum 12 matured origins, epsilon 0.10, unchanged target,
weights and selection policy. First/last recorded fit completion is
2023-03-01/2024-03-01. No model was refit during this recovery.

All 27 serialized `qms-history-checkpoint-v1` revision content digests also match;
task and revision IDs are unique. Twenty-seven decision/origin records and 28
snapshots were retained and decoded under the same original references.

This narrows the recovery problem: model weights/history bytes are available.
It does **not** certify live hydration, permissions, output witnesses, causal
availability or future-mutation invariance. Those checks must use the existing
import/authority contracts, not a bypass that trusts a matching checksum alone.
Native financial packets and accounting remain unread/unqualified in this scope.

## What Must Happen Next

1. Qualify exact sampler-state reconstruction and the incomplete trial boundary
   under the [TPE source obligations](CARRY_TPE_STATE_TRANSITION_SOURCE_AUDIT.md).
   Seed/history import or matching proposals alone is not a recovery certificate.
2. Join original window/native/work witnesses, inspect pending custody and prove
   model/history hydration before deciding which suffix executions are necessary.
   Do not rerun 27 complete optimizers merely to assemble their existing records.
3. Finish the required unchanged study and continuous final deployment/accounting
   only after a complete source/artifact/work/resource admission. Never stitch
   diagnostic equity curves into a final account or impute missing outcomes.

Separately, the [Mode 1 wiring audit](MODE1_ACTUAL_DIAGNOSTIC_WIRING_AUDIT.md)
identifies the actual original-call composition still needed. It is source-only,
not a new financial or benchmark result. Other 16.7 owners/reset/cancel/soak and
16.8 final artifacts remain mandatory. No CI/release or scope reduction.

## Tests, Custody And Cleanup

120 current distinct cold nodes qualify this source: 89 unchanged dependency-checked
header/complete-reader nodes plus 31 affected payload nodes. Three earlier payload
PASS were invalidated by fixture/function edits and are not counted as current.
Two pure FAILs remain: writable decoded-array backing, then a corruption fixture
trying to overwrite a read-only synthetic member. Both were fixed without
weakening the assertions. Architecture PASS; actual import/IO denials are empty.

The first manifest startup failed before data reads because the harness resolved
the venv interpreter to its base binary. The exact worker was preserved and
reused with the registered venv path after a zero-data startup check. An auxiliary
inspection parser error and a trailing-newline mismatch in source-preimage
reconstruction are separately retained. Exact failed-source/admission versions
were recovered only when their SHA-256 matched the original sealed entries.
No prior receipt was overwritten or changed from FAIL to PASS.

Host cleanup checked 173 PIDs, 13,617 protected files and all 7,977 original Carry pins.
Only 1,277 synthetic files/five links/568 directories were removed; failed fixtures
remain in a lossless 301,502 B archive with complete member/hash readback. Original
source/data/evidence/artifacts/environments/cache were preserved; scratch is 0.
Last-link file allocation removed 4,493,312 B; observed free increase 6,832,128 B;
sampled final free 9,208,164,352 B and 5,942,818 inodes. Proof retained 89,964,544 B /
144 MiB, inclusive worktree 164,372,480 B / 224 MiB before small final index/preimages.

Recorded commands plus conservative source/metadata/sidecar/failure booking
charge 343.401277/900 s, preserving the 17:30:53 UTC hard stop. Main commands were
RSS-sampled; historical auxiliary readback/inspection child RSS was not captured,
so that maximum is not a whole-grant/global-host RSS certificate. No timing
speedup, full resource qualification, economic benefit, accounting correctness
or checkpoint recovery is claimed from this cold-data result.
