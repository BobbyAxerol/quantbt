# Carry Import Rights Inventory: Publication Failure

**Disposition: INCOMPLETE / HELD.** The single admitted census read completed,
but the worker failed before publishing the required original observations.
No complete witness inventory, history authorization, model authorization,
financial qualification or checksum-to-verification promotion is claimed.

## Scope And Custody

`C=/root/bobby/pool_alpha/quantbt`;
`W=C/upgrade/local/q121-16-7-owner-followup`;
`P=W/upgrade/local/source-owner-proof`.

The only executed data worker was `P/carry-import-rights-01/worker.py run`,
using the existing isolated `quantbt.core.research_audit._restore_value` and
JSON. Existing common `MetaRecordError`, `utc`, `wire`, `canonical`, and `digest`
definitions were selected unchanged by AST from pinned `common.py`, not imported
through the optimizer package. The entry records their exact source/AST hashes.
No project source, helper, test, plan or status file was changed. No Git command,
network, build, optimizer call, live model load, fit, backend/native or financial
execution was performed. No agent was spawned.

Input: `P/carry-payload-runtime-02/logical-census.ndjson.gz`, previously verified
SHA-256 `f4a9da21811e71382abe44f3bc3c69ed7cb372b857314a0f55fd77b3f244ac2a`.
The worker opened it **once**: **2,460,386 compressed bytes**, **31,383,390
expanded bytes**, **14,523 lines**, under the 33,554,432-byte expanded ceiling.
There was no census reread and no original raw packet/blob IO. This run computed
stream hashes in memory, but failed before persisting them or reaching their
identity assertions. Prior verification is not relabeled as a fresh check.

## Actual Failure

Execution ended at **2026-11-16 21:19:46.422088 UTC**, exit code 1:

`ValueError: output exceeds registered limit: selected-originals.json`

The implementation selected `meta_snapshots`, `meta_origins` and `meta_decisions`
in addition to the required checkpoint/model rows. Those tables contain nested
history; selecting them was unnecessary for the requested bounded inventory.
The serialized selected document exceeded 8,388,608 bytes. Its exact size and
per-table contribution were not retained. The guard rejected it before writing,
so decoded originals were lost when the process exited. The immutable entry,
failed execution receipt, source pin and exact read debit remain preserved.
This is a worker implementation/publication failure, not a census/data failure.

The prior metadata roster says **27 revisions and 13 model bundles**. The run
did not reach its fresh roster assertions. **0 original observations published,
0 independent output witnesses supplied, 0 reviewed revision IDs supplied,
0 fit-row links validated.** Actual IS/forward counts, distinct output refs,
reuse/conflicts, status/sample distributions, all original observation values,
the 13-model linkage inventory and exact April-2024 finalfold clocks remain
**UNKNOWN**, not zero. Expected observation digests were not retained/computed
as a completed inventory. `inventory.json` explicitly records these nulls.

## Required Rights

Pinned source establishes the following requirements, not their satisfaction:

- `persistence.loads_revision` requires
  `verified_output_witnesses[output_ref] == common.digest(whole observation)`
  for every task-candidate IS and forward-outcome observation, plus membership
  of the original revision ID in `reviewed_revision_ids`. Supplied mismatching
  digests reject the import; missing rights downgrade it to `unverified`.
  Serialized `original_result`/`reviewed_import` is not an independent witness.
- `MetaHistory.snapshot` requires explicit family, authorized corpora,
  outcome-origin cohorts and research exposures. Both each revision's actual
  availability and every forward label's availability must precede the chosen
  information cutoff. Equal timestamps require non-null publication and
  snapshot orders with `publication_order < snapshot_order`; equality alone
  is not sufficient.
- `artifacts.loads_model` requires the exact reviewed `expected_model_id` and
  `available_as_of`; `fit_completed_at` and `information_as_of` must not exceed
  that cutoff. The model's corpora/cohorts/exposures/snapshot order and revision
  references bind its training snapshot. A model checksum or successful load
  does not authorize its history.
- Each fit reference is `(task_id, revision_id, candidate_evaluation_id,
  origin_weight)`. Link candidate IS/forward and explicit-anchor IS/forward,
  then review actual statuses, metric/economics contracts, return sample support
  and clocks. Activity counts are not fills/turnover; currency cannot be inferred
  from capital values. No fit or financial reduction is authorized here.

The exact captured April-2024 finalfold cutoff, permission tuples and eligible
original IDs could not be inventoried. Do not substitute month-end, wall clock,
file time or the serialized verification field. Finalfold import stays HELD.

## Resources And Cleanup

The failed data command measured **2.999714499 seconds**, **136,945,664 bytes
peak RSS**, one thread at entry/exit. Address space was hard-limited to
536,870,912 bytes, with a 175-second in-process timer and external 178-second
timeout, before the 21:58:18 UTC hard stop. Source/native/ML/execution/network
and file-IO guards recorded **0 denials**. Guarded source reads were 169,392
bytes; guarded own-output reads 20,283 bytes. No generic module/test was added.

Free bytes: 9,037,492,224 before / 9,037,488,128 after; observed delta **-4,096**,
not reclaimed space. Free inodes: 5,935,404 / 5,935,403. Available RAM:
6,889,705,472 / 6,803,615,744 bytes. Auxiliary shell/source exports were not
comprehensively resource-metered; no whole-admission resource PASS is claimed.

Registered synthetic scratch: **none**. Deletions: **0 files / 0 directories**.
Protect every sidecar output, including the failed worker and receipt. The data
command is terminal, no sidecar worker/session remains active, and no subagent
needs closing. Main owns host-wide PID/FD/maps, protected-chain checks and final
seals; those are not independently certified here. No old FAIL is rewritten.

## Exact New Files

Under `P/carry-import-rights-01/` (ignored by the existing `upgrade/local/` rule):

- `worker.py`: failed one-shot worker, executed SHA-256
  `9bb33dc7da5803adac6796168011d37930c16cf977b69fad44dbf2b9742d78ac`.
- `entry.json`: source/function pins, input declaration, resource/cleanup entry.
- `execution-receipt.json`: original durable FAIL and measured worker resources.
- `census-read-debit.json`: explicit copy of the receipt's actual read debit.
- `inventory.json`: incomplete, typed disposition with unknown counts as null.

The only new canonical file is this report. Existing files were not edited.

## Next Required Admission

The present one-read grant is exhausted. A complete inventory needs a separately
authorized bounded read. Before that read, narrow selection to the 27 original
checkpoint JSON rows and 13 bundle metadata/fit references; publish incrementally
without retaining nested archive snapshots, and persist read/hash/count receipts
before assertions. Then perform exact output-ref conflict and four-observation
fit-row joins using the pinned pure functions. No such successor was run, and
the next native join workload cannot yet rely on a completed witness roster.
