# Q121-16.5 - Durable Pure Qualification Result

## Disposition

**FAIL_RETAINED: 111 PASS, one FAIL, 55 NOT_RUN.** The owner approved the
[successor](COMBINED_BOUND_QUALIFICATION_SUCCESSOR_PROPOSAL.md) and
[registration](COMBINED_BOUND_QUALIFICATION_REGISTRATION.md) after `5ae5fdb`.
This attempt resolves progress custody, not complete-packet conformance or
whole-phase qualification. The earlier time-guard failure remains unchanged.
See [machine facts](combined_bound_qualification_result.json) and
[host cleanup](../../maintenance/Q121_16_5_COMBINED_BOUND_QUALIFICATION_CLEANUP.md).

No native import/account/engine/financial execution, market-payload read/decode,
build, network, optimizer, CI/push/release or phase16.6. Core/Rust/accounting,
fees, risk gates, layouts, test bodies and all output caps remain unchanged.

## What Ran

Source seal covers 1,283 pins. Seven diagnostic domains and the completed
167-node collection are source-matched, authenticated hardlinks, not new
executions. A new receipt explicitly says REUSED_SOURCE_MATCH. The 138 old
foundation/resolver PASS cases remain separate; no inference from progress dots.

The guarded pure command completes in **14.946696 seconds**, not a time/RSS
stop. Peak owned RSS is **256,233,472 bytes / 512 MiB**; all resource limits
pass. Six small journal-specific positive/negative controls PASS, counted
separately from pytest. Read-only review caught missing directory fsync before
seal; the helper now syncs the file name and parent directories before recording
reports, and syncs the lossless JUnit encoding transition.

| Current fresh roster | PASS | FAIL | NOT_RUN |
|---|---:|---:|---:|
| Actual wire regression | 88 | 0 | 0 |
| Source literals | 11 | 0 | 0 |
| Closure/capture/source invalidation | 9 | 0 | 0 |
| Whole-packet goldens | 3 | 1 | 23 |
| Precise header/text domains | 0 | 0 | 20 |
| Compact manifest codec | 0 | 0 | 12 |
| Total | 111 | 1 | 55 |

Fresh111 plus explicit138 reused PASS are 249 distinct PASS in the 305-node
target union. Reuse does not clear the current failed/unrun obligations.
Architecture and final certificate publication are NOT_RUN after fail-stop.

## Failure And Limits Of Diagnosis

`test_d04_positive_whole_packet_unmocked` fails at `_positive` because
`audit_combined("D04", request, packet)` returns `FAIL_CLOSED`, not PASS.
The source-shaped getter roster, lossless whole-packet roundtrip, literal
reserve/release/partial-cancel checks and separate full-capture test before it
PASS. That is not proof that the full accounting oracle is correct or satisfied.

**Important correction:** `output_admission="HOLD_OUTPUT_BOUND"` is a fixed
base label initialized by `audit_combined`, including for otherwise successful
cold audits. It is **not established as the assertion's root cause**. An initial
chat update over-attributed the failure to that field and was corrected.
Pytest's stored assertion text abbreviates the verdict, so its full `reason`
was not retained. The root cause remains UNKNOWN, not an asserted source-bound
or accounting defect. No oracle weakening, post-failure repair or rerun occurred.

The separately registered transitive report/atomic 128-byte reason source
closure remains unproven. Seven declared wire fits and synthetic packet PASS
would not by themselves authorize native or venue-calibrated claims.

## Evidence, Costs And Cleanup

The journal has **336 setup/call/teardown records** for the 112 attempted nodes,
exactly reconciled to terminal reports. Its header binds the entry, collection
and complete 167-node roster. The incremental journal SHA256 is
`09ce7beb4a1490147db25a3f9344d2b36ec432eaaa5e45b910a23c8a203a2a08`.
Final JUnit has 112 cases, one failure, zero errors/skips. Its 19,203 raw bytes
are retained losslessly in 2,947 gzip bytes with both hashes; the persisted
gzip is read back before removing only its newly generated raw encoding.

Preparation **0.502471s** + pure **14.946696s** + final custody/diagnosis/cleanup
allowance **30s** = successor upper **45.449166 / 90s**. Carried source
766.527373s stays intact; total upper is **811.976539 / 900s**. Native execution
debit is unchanged at 577.6772434144054s. Old costs/guard overrun are not reset.

Host cleanup PASS: 158 PIDs, 1,283 pins, ten current evidence files, zero busy
owners. Exact synthetic scratch removal is 1,036,288 allocated `st_blocks`
bytes; observed free delta +1,712,128 bytes, not an additive second saving.
After its own receipt, combined retained is **2,306,048 / 2,359,296 bytes**;
phase nonraw **64,704,512 / 100,663,296 bytes**, scratch zero. All original
source/data/private alphas/artifacts/environments and PASS/FAIL evidence remain.

## Next Approval

Final read-only custody reconciles all1,283 pins and11 current evidence hashes;
scoped documentation links/anchors and whitespace checks PASS. This does not
execute or replace the 55 unrun cases or architecture. The pre-existing owner
edit in the unified plan remains outside staging.

[Cold verdict diagnosis](COMBINED_COLD_VERDICT_DIAGNOSIS_PROPOSAL.md) is proposed,
not activated: reconstruct the identical pinned synthetic golden solely to
export its complete verdict and compare source, no engine/account/native or
suite rerun, no code/expectation changes. Maximum15s from the remaining current
grant, same resource/output caps. Any actual fix and renewed qualification must
follow that diagnosis and separate approval. **Q121-16.5 remains OPEN.**
