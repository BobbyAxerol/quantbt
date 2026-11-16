# Carry Terminal Recovery: Cold Audit

16 November 2026 UTC. **Disposition: retained evidence is substantial, but exact
full-WFO continuation is NOT CERTIFIED and is not an existing admitted operation.**
The objective remains 28 x 128 attempted proposals, original chronology and
outputs, one continuous deployment and four selected replays. No execution,
retry, cleanup, source change, reduced scope or publication is authorized here.

## Authority And Bounds

Read `AGENTS.md` first, then the terminal admission and original full-runtime
admission. This is the disjoint sidecar authorized by
[CARRY_TERMINAL_COLD_AUDIT_ADMISSION.md](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/CARRY_TERMINAL_COLD_AUDIT_ADMISSION.md).
PID absence (444917/445001) is the supplied host observation, not rechecked here.

Inspection opened at 14:11:28 UTC; source/retained-evidence reads ended at
14:19:20 UTC. Source-read commands were bounded text reads, with cumulative
tool-reported command wall time below 60 seconds. Sole write: this report via
`apply_patch`. No Python/repository import, test, build,
account/native/optimizer execution, runtime/reconcile command, process control,
lock operation, packet decode, download, cleanup or commit was performed.

Metadata allowance accounting: **63 distinct pre-existing text/metadata files,
2,109,992 bytes by file sizes**, including the 504,409-byte command log and
1,525,364-byte seal. Directory/name/stat censuses did not inspect the contents
of other members. This is distinct-file accounting, not cumulative physical
I/O: repeated excerpts rescanned the seal, so a 4 MiB cumulative-I/O limit is
not certified. No compressed object/native segment/blob was opened or decoded;
references and blob existence do not certify readback.

Path notation below is exact, with these absolute prefixes:

- `Q = /root/bobby/pool_alpha/quantbt`
- `R = Q/.maturin/q121-16-7/attempt-001/carry-full-runtime-01`
- `E = R/study/evidence`

**OBSERVED** means inspected bytes, names or stat/hash results. **SOURCE** means
the inspected writer/reader contract implies the statement, conditional on
unaltered and complete retained objects. **UNKNOWN** means not established by
this bounded inspection; it is not a negative economic result.

## Terminal Facts And Frozen Identity

**OBSERVED:** `R/commands/study-carry-mode4/receipt.json` is `FAIL_RETAINED`,
exit code `-15`, stop reason
`ValueError: FULL_CARRY_CAPACITY_OR_RESOURCE_GUARD`, wall time
21,804.063627829077 seconds, `source_unchanged: true`, automatic retry false,
and `observed_native_invocations: null`. It debits 4,121 admission slots, not
4,121 actual starts. Recorded peak tree RSS is 695,988,224 bytes and peak
scratch is 6,062,080 bytes. The entry timeout was 72,000 seconds.

**SOURCE:** the resource exception is one OR over free bytes plus remaining
forecast, free inodes, available RAM, scratch, retained allocation and global
retention. It does not identify the failed predicate. See
[full_lane.py:214](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_full_lane.py).
The controller's exception path terminates its child and saves the generic
failure, but does not save the triggering resource state; see
[full_run.py:125](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_full_run.py)
and [full_run.py:144](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_full_run.py).
**UNKNOWN:** failed predicate, instantaneous host state, and in-flight native
completion. Generic reason and recorded peaks prove neither RAM nor disk
exhaustion. No cleanup/root-cause experiment is authorized here.

**OBSERVED identities:**

| Identity | Retained value and location |
|---|---|
| Run | `q121-16-7-current-carry-20261116-01`; `R/seal.json:8099` |
| Python producer | `ee0b29c43e09e7c361d0cbd325e4720ea6ab0b119d1a53c3936f74aac94d7b56`; seal line 8090, sampled native bindings |
| Native wheel | `legacy-target-public-01/wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl` under the same attempt root; SHA256 `1913a40caa649dfc866c134e4dad055bf95e3d5007ddc9c2f676d3e3fb43f4f0`; `R/candidate.json` and seal line 126 |
| Market | `c59c564f7583f42faf96b2211f85768883bebba843a8973b07eb42ca4c7dfbd7`; `R/study/manifest.json` |
| Custody | `82d170a38fb1669db733cf5aee96f7a70dbfe16ec9b838661e04f4177dee371f`; study manifest |
| Facts/source | `4b6f4dc1494040a3d1934ef363a0f622cc6972bc19b9a1768d25b7942456e75f`; study manifest; distinct from the Python producer revision |
| Dependencies | Python 3.12.13, NumPy 2.2.6, pandas 2.3.3, Optuna 4.8.0; seal lines 60--84, 8103--8105; optimizer closure lines 96--108. Metadata only, no imports. |
| Storage dialect | `native_refs_v1`; seal line 10187; `E/intent.json` agrees with 6,308,233,216 encoded bytes, 201,326,592 raw bytes/object, 65,536 records and 4,121 account intents |

Original source/canonical/native pins remain frozen. No substitution or later
producer relabeling is permitted. The complete pin closure was not rehashed.

## What Actually Survives

### Attempts, Pools And Search State

**OBSERVED:** the evidence directory has 32,354 regular journal files, names
`record-000000.json` through `record-032353.json`, totaling 29,177,780 bytes.
These are lexical endpoints, not a verified contiguous hash chain.

Sampled incremental custody:

| Exact member under `E` | Observed kind/table |
|---|---|
| `record-000001.json:22` | `meta_snapshots` |
| `record-000002.json:22` | `proposal_intent` |
| `record-031182.json:22` | `proposal_terminal` |
| `record-031310.json:22` | `returned_trials` |
| `record-031311.json:22` through sampled `record-031319.json:22` | `returned_candidates` |
| `record-031320.json:22` | `returned_selection` |
| `record-032340.json:2` | supplement for account 2534 |
| `record-032341.json:22` | `window_complete` |
| `record-032342.json:22` | `objective_returned` |
| `record-032343.json:22`, `record-032346.json:22`, `record-032349.json:22` | `proposal_terminal` |
| `record-032350.json:22` | another `proposal_intent` |
| `record-032351.json:22` | `window_intent` |
| `record-032352.json:2` | account intent for account **2535** |
| `record-032353.json:22` | `native_dispatch`, the last journal filename |

**SOURCE fields:** proposal intent precedes sampling with `params=None`.
Terminal callbacks write study/trial/state/values/params, user/system attrs,
distributions, intermediate values and Optuna timestamps, but no sampler/RNG
or duplicate-set state; see
[study_capture.py:258](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_study_capture.py).
Returned trials/candidates/selection are published only after optimizer return
([study_capture.py:222](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_study_capture.py)).
The default returned representation strips fold metrics; full research records
accumulate separately, so returned tuples are not full internal checkpoints;
see [walkforward.py:2128](/root/bobby/pool_alpha/quantbt/src/quantbt/walkforward.py).

**OBSERVED chronology:** 27 origin receipt filenames `origin-00.json` through
`origin-26.json` exist, with no `origin-27.json` in the study listing. The first
receipt is January 2022 (75 candidates, 16 outcomes); the last is March 2024
(71 candidates, 17 outcomes). The last revision ID is
`96ae6b00ff34a5be832a1513a12212776b8e52c949af55dc0fc79f4bf8eb9312`.
Log line 3509 records that origin's trial 127; line 3510 records its receipt.
The final five log lines end at trial 111, pruned as a duplicate at
13:42:04.348 UTC. The last successful displayed account corresponds to trial
109, parameters `funding_lookback=30`, `entry_bps=1.3`.

**SOURCE implication, not census:** 27 x 128 plus trials 0--111 would mean
3,568 terminal attempts and 16 remaining dispositions, including the interrupted
next proposal. Tail headers support an extra proposal/dispatch, but rows were
not decoded. Exact trial assignment, trial-112 params, totals and completeness
remain unverified; arithmetic is not an authoritative attempted-trial ledger.

**Search continuation gap:** the actual engine creates local `records` and
`seen_params`, creates a fresh Optuna study with no persistent storage/name/load
argument, and deletes the study on normal completion. See
[walkforward.py:1891](/root/bobby/pool_alpha/quantbt/src/quantbt/walkforward.py),
[walkforward.py:1923](/root/bobby/pool_alpha/quantbt/src/quantbt/walkforward.py)
and [walkforward.py:2002](/root/bobby/pool_alpha/quantbt/src/quantbt/walkforward.py).
No sampler/RNG checkpoint is written by the inspected Carry capture path.
Trial history is useful evidence, but importing it into a newly seeded sampler
does not establish the original next draw. The inspected generic study metadata
even labels resume `owned_in_process_study_only` at
[wfo_study.py:322](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/wfo_study.py).
**UNKNOWN:** whether an independently retained state artifact exists outside
this bounded tree/source inspection. None was identified here.

### History, Labels, Models And Decisions

**OBSERVED:** the following are durable object descriptors, not decoded payload
certificates:

| Member under `E` | Retained declaration |
|---|---|
| `record-031321.json:22` | `meta_models`, one row; raw 69,194 bytes, encoded 16,883 bytes |
| `record-031322.json:22` | `meta_decisions`, one row; raw 350,233 bytes, encoded 61,837 bytes |
| `record-031443.json:5` | `meta_task_revisions`, revision ID equal to the last origin receipt; raw 109,260 bytes |
| `record-031444.json:22` | `meta_origins`, raw 376,693 bytes |
| `record-031452.json:70` | next `meta_snapshots` descriptor, raw **7,210,802 bytes**, in seven parts; not decoded within the small-metadata grant |

Model/decision/revision blobs exist at declared encoded sizes:

- `E/objects/7c/55abecf719c6a345933c26204c562a1a3b62547b80323aba33f063e094f6e60f.blob`
- `E/objects/88/fa70c09217ed77dac1f5ea6088b0d1c87469f348d06c721f3e3147d0d58edb4f.blob`
- `E/objects/48/ee3c837a1c481e07caae5720d424fb6796171cd507e5006f8303ee949fac75b0.blob`

**SOURCE:** `ArchivedHistory.append` first archives a full retention chunk, then
writes the small origin receipt. The receipt itself contains only IDs, counts
and availability, not the pool or labels. See
[wfo163_study.py:32](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/wfo163_study.py).
The retention chunk stores `checkpoint_json`; a sealed revision contains the
typed task, candidate IS observations, roles, frozen panel and forward outcomes.
See [persistence.py:26](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/persistence.py)
and [persistence.py:123](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/persistence.py).
Thus completed origins have a real source-supported history recovery surface,
not merely candidate/outcome counts. It is not an all-attempt optimizer ledger.

The meta tap writes each begin-fold snapshot; each new original model bundle;
decision record, decision bundle, typed task and frozen panel; then revision
and completed record after observation. See
[study_provenance.py:312](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_study_provenance.py).
Model fields include schema, scaler, settings, coefficients, reference Gram/b,
diagnostics/backend, snapshot/revision/fit-row references and clocks, not just
a model name; see
[model.py:144](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/model.py).

**Coverage:** March revision then next snapshot support origins 0--26 and a
begun final fold. Model/pool/label/witness/snapshot/decision counts are not
exhaustively checked. No completed April pool/decision/origin is established.
The current partial pool remains engine-local until optimization returns;
per-attempt events/accounts are not a complete saved pool.

**Chronology is a hard recovery gate:** the March revision's receipt says
`available_at=2024-04-01T00:00:11.583358841+00:00`. Physical presence does not
authorize April training. Snapshots filter verification, permissions, publication
order, revision and individual label availability at the original cutoff; see
[history.py:350](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/history.py).
Elapsed decision completion must remain monotone and before first forward
action, with no automatic target shift/backdating; see
[runtime.py:188](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/runtime.py).
Saved timestamps cannot justify zero new elapsed cost or a reset decision clock.

### Requests And Original Native Outputs

**OBSERVED:** `E` has 2,535 native directory names, `native-000000` through
`native-002534`; 2,535 manifest filenames and 2,535 COMMIT filenames were
enumerated. This is a name census, not 2,535 certified successful accounts.

Two sampled manifests declare `state=SEALED`, complete capture/output true,
117 arrays, actual-native provenance, score retention, and
`financial_qualification=NOT_PERFORMED`. Their SHA256s agree with the inspected
COMMIT files:

- `E/native-000000/manifest.json`:
  `1a3144e6180fc6e9f6435ca5f31469933d9d59a6b35f2142045d1d294f6e06d8`;
  window/invocation 1, source span 2, 15,678,937 raw bytes.
- `E/native-002534/manifest.json`:
  `5c3e67b505b5f85561f04bb43d2b985e137edea7072a0316b6a7c178b5b00d0d`;
  window/invocation 2535, source span 5070, 13,826,107 raw bytes.
  `E/record-032338.json:6` binds account 2534 to that manifest hash;
  `record-032340.json` and `record-032341.json` retain supplement/completion
  descriptors. It is an independent IS window, not the continuous deployment.

`E/record-000004.json` contains an original request descriptor: raw 8,676,949
bytes, nine gzip parts, full raw SHA256
`3ffa0d838d0fdb2f7cbd7ed7985c80165455a0fd93e858ecf7b463008fdec079`,
request contract
`9853eaa6711c139ee74688a047fcd59a7baa0f5a534549f29dea9f5e4f398404`.
Its first declared part exists at the stated 63,820 encoded bytes. This audit
did not read that part or verify the other eight parts.

The last intent (account 2535, distinct from invocation 2535/account 2534)
references raw request SHA256
`cf563fc781f42df86c0147055822203a0194dbbc0bf2e77b53ff3366226d5544`
and contract
`45fd55913d5b821b85879cd4bb78e2bb22a3ed22e529f85102b47072d59a778c`.
No `native-002535` directory is present in the complete top-level name census.
The last journal event says dispatch **intent**, not actual native success.

**SOURCE:** canonical original request bytes are content-addressed before
account intent/dispatch; native output is published and read back before its
score supplement. All declared result dataclass fields other than `native` are
supplemented, including score; native-reference encoding binds exact array
bytes to the original native manifest. See
[study_capture.py:144](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_study_capture.py),
[study_archive.py:249](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_study_archive.py)
and [study_archive.py:290](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_study_archive.py).
Supplement decode returns a cold declared tree, not an executable live result
instance; see
[score_supplement.py:282](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_score_supplement.py).
No saved fields here provide a live account continuation checkpoint.

**UNKNOWN:** full request/segment/blob coverage, every score's validity,
account-2535 outcome and lost in-flight counters. Manifest flags are not money
proofs. Reuse requires exact request/window/retention/source/output bindings,
not similar parameters or filenames.

### Work Ledger And Terminal Public Result

**OBSERVED absent at the expected locations:**
`R/study/result.json`, `R/study/result.unqualified.json`, `R/study/archive.json`,
`E/manifest.json`, `E/COMMIT`, `R/study/failure.json`,
`R/study/failure-work`, and `R/reconciliation.json`.
The root study manifest is an opening scope declaration, not a terminal result.

**SOURCE:** the coordinator calls the public endpoint once; only after it
returns does it export the public artifact, check all attempts, execute four
selected replays, export closed actual work, perform the source census, render
reports, seal/read back the archive and publish `result.json`. See
[coordinator.py:130](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_coordinator.py).
The failure handler can export available work on a caught exception, but its
absence here cannot be replaced with a fabricated successful failure export;
see [coordinator.py:90](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_coordinator.py).

Source/financial/lineage owners are process-local collections. Their snapshots
are detached reductions, not independently durable journals; see
[work_capture.py:175](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/work_capture.py)
and [work_capture.py:269](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/work_capture.py).
`StudySink.export_work` requires a closed capture, then writes actual source,
financial, lineage and work collections. The incremental research writer is
not that closed ledger. See
[study_provenance.py:200](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_study_provenance.py).

No complete original actual-work ledger or terminal public result was found.
Slots, directory/trial counts and intent/span IDs cannot replace actual leaf
counters and task/span/physical-account joins. Full attempts, nine public
tables, deployment, parity/oracles, reports and exhaustive readback remain
unqualified. Source order places final deployment/four replays after the
unfinished fold queue; diagnostic NAV concatenation cannot replace them.

## Existing Recovery Methods And Their Limits

| Existing method | Actual recovery authority |
|---|---|
| `meta_selection.persistence.loads_revision` / `restore_chunk` | Restore typed sealed task/pool/panel/outcomes after schema/content/logical digest checks. Verified import additionally requires original output-to-observation digest witnesses and reviewed revision IDs; otherwise verification is downgraded to `unverified`. A serialized verified flag is insufficient. See persistence lines 60--116 and 141--187. |
| `MetaHistory.append` / `snapshot` | Rebuild bounded history indices and availability-filtered snapshots from approved revisions, preserving correction chains/order/permissions. Not optimizer, account or full runtime restoration. See history lines 311--400. |
| `artifacts.loads_model` / `loads_decision` | Restore portable typed model/decision bundles with expected IDs and explicit availability cutoffs. No refit is needed for a valid retained model. No sampler, schedule cursor or account state is restored. See artifacts lines 59--101. |
| `carry167_packed_archive.read_output` | Cold reconstruction of retained native output via the shared reader; original manifest/intent/COMMIT/segments/arrays/orphans/aggregate budgets must all validate. No finance or financial PASS. See packed_archive line 243 and joint166_archive lines 367--428. |
| `carry167_study_archive.iter_records` | Requires the final archive manifest and COMMIT, verifies the entire chain/objects/account lifecycle/source roster and final census to exhaustion. Those terminal files are absent here, so the existing complete reader cannot simply be invoked on this prefix. See study_archive lines 338--363 and 454--476. A separately admitted cold prefix reader is needed, not a forged final seal. |
| `carry167_preparation_recovery.PrefixRecovery` | Authenticated original17/completion110 zero-account prepared-request prefix reuse only. It is not Carry search/account/WFO recovery. See preparation_recovery lines 1, 19--25 and 109--147. |
| `carry167_capacity_recovery` | Immutable dedup custody/authority only, not WFO recovery; source lines 113--165. Not authorized here. |
| Original full controller/coordinator | Used command directory/receipt rejects entry; output must be new and absent, and fresh owner/debit/clock gates apply. No resume parameter. See full_run lines 34--47 and 102--106; coordinator lines 115--118 and 171--200. The current terminal lane cannot be reopened. |

## Minimum Missing Pieces And Completion Gate

1. **Exact current optimizer state:** trial storage/order, full current records,
   duplicate-pruner state, sampler/RNG/cache state at an identified boundary,
   sampled current proposal and tell/dispatch disposition. None is replaced
   by seed 731, distributions/values, enqueueing params or re-asking old trials.
2. **Scheduler/meta hydration:** completed fold outputs/full records,
   params-by-fold, current partial IS measurements, tasks/pools/panels/revisions,
   models/decisions, snapshot permissions and clock/cursor. No existing full-WFO
   hydrator consumes these. Missing fields require lossless derivation from
   original measurements, not compact-record substitution or account reruns.
3. **Authoritative actual work:** native leaf counters, account dispositions,
   task/span/bridge/reuse joins and interrupted-work accounting. Requests/results/
   events may support cold reconciliation, but absent information cannot be
   invented from slots. Missing coverage stays UNKNOWN.
4. **Qualified successor/admission:** existing APIs accept no full checkpoint.
   Hydrate verified prefix records without their optimizer/account calls;
   preserve original identities and add new work under separate owner/debit/
   resource/clock controls, without mutating the terminal lane or frozen method.

**Lowest-cost route:** cold-validate originals first. If exact sampler state
and authoritative prefix work are located, implement prefix hydration and a
tail-only runner over existing public WFO/selection/execution owners. Remaining
work is final-fold proposals, permitted observer union/selected-forward, then
continuous deployment and four replays. The apparent 16 remaining dispositions
are not an admitted roster or native-account count.

Required admission proof:

- **Source/API:** strict versioned continuation input, full typed hydration,
  dependency invalidation map and prefix-redispatch prevention. New study plus
  old observations alone fails the sampler-state gate. Preserve FAILs/hashes.
- **Chronology:** original task/revision/model/decision IDs, cutoff/publication
  order, exact training snapshot and elapsed search/fit/seal clock before first
  action. No future labels, backdating, restarted clock or warm start.
- **Account:** exact reused request/native/supplement/metric validation; resolve
  last intent without inferring completion. New calls must be incomplete or
  invalidated. One capital/inventory deployment owner, four score/audit replays
  and independent money/parity checks remain mandatory.
- **Work ledger:** join all 3,584 dispositions to full research records, windows,
  unique invocations, source spans, actual leaf counters and observer/reuse.
  Separate original/new costs and interrupted UNKNOWN; reads are not financial
  starts, slots are not work. Terminal publication requires census/readback.

**Hard limit:** absent exact sampler state or original work authority, no exact
no-rerun completion route is established. A separately registered owner decision
on a real recovery/method exception would be needed. Seed/history is not the
original state; full restart violates the standing no-rerun constraint and is
neither recommended nor authorized.

## Practical Next Steps

1. Separately admit a cold prefix reader/census with adequate metadata/output
   bounds. Validate the complete journal/object/native graph, extract the
   attempted-trial/history/model/decision and original-work availability
   matrices, and locate any genuine sampler/RNG checkpoint. Do not decode or
   execute beyond that new admission, and do not fabricate a terminal COMMIT.
2. Only if the missing-state gates pass, admit focused continuation-source
   work: strict prefix hydration, chronological state/clock restoration and
   complete old/new work-ledger joins, with prefix redispatch impossible. Keep
   original frozen source/canonical/native pins as the original evidence set.
3. Admit tail-only finance only after exact roster/resource/accounting proof.
   Otherwise report the irrecoverable state/authority gap for owner disposition;
   retain 28 x 128 scope and original FAILs, without seed replay or reduced study.
