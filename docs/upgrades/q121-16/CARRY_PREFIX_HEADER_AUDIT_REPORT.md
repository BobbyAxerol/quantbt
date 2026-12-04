# Carry Journal Prefix: Header Audit

16 November 2026, UTC. **HEADER_PREFIX_PASS_NOT_COMPLETE_STUDY**.
This is a read-only structural census, not recovered financial state, economic
inference or permission to resume the optimizer. See the
[admission](CARRY_PREFIX_HEADER_AUDIT_ADMISSION.md),
[machine evidence index](carry_prefix_header_audit_result.json) and
[original terminal audit](CARRY_TERMINAL_RECOVERY_COLD_AUDIT.md).

## What Was Actually Checked

The original Carry process is terminal: its receipt remains `FAIL_RETAINED`,
exit -15, with 27/28 origin receipts through March 2024. The exact failed
resource predicate remains unknown. Neither this audit nor later free RAM/disk
changes that disposition. No account, optimizer, model fit, native/JIT call,
build or network request was executed here.

A new reader in isolated worktree commit
`ff974721f8c54634c78ecccf34dde51b26646be5` checks the original intent, contiguous
filenames, exact record schema/ordinal, raw-byte SHA-256 chain, declared object
descriptors and request/account/native/supplement/table ordering. It never opens
blobs or native/account payloads. The complete reader still requires the absent
final manifest/COMMIT; none was forged. Canonical runtime source is unchanged.

| Measurement | Actual Result |
|---|---:|
| Original journal record headers | 32,354 |
| Record-header file sizes | 29,177,780 B |
| Reader-delivered bytes, including intent | 29,178,148 B |
| Additional intent read for observed seal | 368 B |
| Cumulative original header input | 29,178,516 B / 64 MiB |
| Complete header/hash index | 4,770,608 B / 12 MiB |
| Observed roster, lossless gzip | 511,602 B |
| Guarded audit command | 14.284346 s / 180 s |
| Audit command sampled tree RSS | 89,796,608 B / 512 MiB |

The observed head is
`42cb76ca893c6d69722f45999c8d99e2c0dc643427fda6cbd0258adf403bcee4`.
Original file identities and roster were compared before/after the scan.
The index was independently read back for order, count, kinds, final head and
digest. A seal created now authenticates this observation, not a missing
original terminal publication or the unexamined object contents.

## Exact Declared Coverage

These are **header declarations**, not verified financial invocations or
decoded row contents. Each listed table chunk declares one row.

| Declaration | Count | Interpretation And Limit |
|---|---:|---|
| Request records | 55 | Declared byte-identity references; request bodies unread. |
| Account intents | 2,536 | Not an actual-start counter. |
| Native packets and supplements | 2,535 each | Referenced packets exist in declarations; contents not audited here. |
| Pending account intent | ID 2,535 | No native-packet/supplement declaration follows it. |
| `proposal_intent` | 3,569 | One more than terminal declarations; no invented terminal outcome. |
| `proposal_terminal` | 3,568 | Status/params/value contents remain unread. |
| `returned_trials` | 3,456 | Equals 27 x 128 declared returned-trial rows. |
| `returned_candidates` | 240 | Not a candidate-eligibility or economics certificate. |
| `returned_selection` | 27 | Not a verified winner/result report. |
| `window_intent` / `native_dispatch` | 2,536 each | Dispatch declarations do not establish completion. |
| `window_complete` / `native_retained` | 2,535 each | Require subsequent payload/work/accounting reconciliation. |
| `objective_returned` / `objective_raised` | 2,063 / 1,505 | Do not equate raised with a particular Optuna prune/fail state. |
| `meta_origins` / `meta_decisions` / `meta_task_revisions` | 27 each | Causal contents, maturity and decisions remain to be checked. |
| `meta_models` / `meta_snapshots` | 13 / 28 | Not proof of 13 valid fits or a restorable final model. |

There are 24,692 table chunks and 29,819 unique object descriptors, declaring
4,059,845,532 raw bytes and 466,172,934 encoded bytes. These sums exclude the
unread referenced native-packet payloads and do not measure total evidence size,
future decode cost, financial work or remaining runtime. They are not another
storage allocation or a reason to delete evidence.

Arithmetic `27 x 128 + 112 = 3,568` is now consistent with terminal-row
declarations. It does **not** prove a valid resumable frontier: one subsequent
proposal/account was declared and its state is unexamined. Do not promise
exactly 16 new financial executions or recover by seed alone.

## Recovery Implications

The durable prefix is substantial enough to justify targeted cold recovery
before considering a financial rerun. The next bounded admission should decode
the necessary original proposal/terminal, fold/pool, meta and work payloads;
join their identities and exact statuses; and identify incomplete accounts.
Any accounting validation must then read the corresponding original packets.
No trial should be rerun merely to reconstruct a report already present.

The separate [TPE transition audit](CARRY_TPE_STATE_TRANSITION_SOURCE_AUDIT.md)
supports a conditional possibility, not certified recovery: the same complete
initializer and ordered deterministic API transitions could reconstruct
state-equivalent evolution using archived objective outcomes. It still needs
authentic complete inputs, exact dependency closure, partial-call/error handling
and negative tests. Matching proposals alone does not prove hidden RNG-state
equality. Adding old trials to a fresh seeded study is not exact continuation.

Header-only evidence cannot certify those prerequisites. Original payloads,
accounting, authoritative work, full optimizer/session hydration and final
continuous deployment remain unqualified. No economic/R/Q/robustness conclusion
can be derived from these counts. Carry and Q121-16.7/16.8 remain open.

## Tests, Resources And Cleanup

89 current distinct cold nodes qualify the new reader plus affected complete
reader: 19 unchanged nodes reused after exact prior-source reconstruction and
70 remaining nodes passed. The initial assertion-message failure is retained,
not relabeled PASS. Architecture passed; native/execution/IO boundary denials
were empty. Actual captured output fits the registered caps.

Recorded commands/host checks/cleanup total 40.791673 s. Including the original
80 s booking and an additional conservative 120 s allowance for unmetered
setup/seals/readback/report commands gives 240.791673/600 s. This is conservative
grant accounting, not a benchmark or proof that all dependency IO was metered.
The original 16:16:51 UTC hard stop was not reset.

Host cleanup checked 174 PIDs, 13,114 protected files and all 7,977 original
Carry pins. It removed only 964 synthetic files, two links without following
them, and 385 directories. Failed fixtures remain in a lossless 8,028 B archive
with full member/hash readback. No original evidence was removed.

Last-link file allocation removed was 3,481,600 B; observed filesystem free
increase was 4,820,992 B. Final sampled free space was 9,248,526,336 B with
5,944,451 free inodes. Scratch is zero; proof retained 79,724,544 B / 100 MiB,
inclusive worktree 154,103,808 B / 180 MiB before the small final index/docs.
All original failures, artifacts, data, environments and offline cache remain.

The local source commit succeeded; its automatic Git housekeeping separately
reported an existing `gc.pid.lock`. That warning is retained, not a failed source
commit or authorization to remove a possibly owned lock. No push/CI/release.
