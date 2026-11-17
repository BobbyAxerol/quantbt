# Carry Original History And Model Restoration

17 November 2026, UTC. **ORIGINAL_HISTORY_AND_MODELS_RESTORED /
NOT_FULL_WFO_CONTINUATION**. Scope follows the
[admission](CARRY_HISTORY_MODEL_RESTORATION_ADMISSION.md),
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[Q121-16.7](../../../upgrade/implement.md#q121-16-7) and detailed guide
Q121-15.W04/I. [Machine evidence](carry_history_model_restoration_result.json).

## Actual Result

| Check | Result |
|---|---:|
| Exact original revisions reviewed and restored | 27/27 |
| Full original model bundles loaded | 13/13 |
| Complete observation occurrences / distinct output refs | 2,427 / 2,125 |
| Saved model revision references / training-row role joins | 247 / 2,381 |
| Original observation dispositions | 2,302 VALID; 125 NO_VARIANCE |
| Before/equal/after publication-clock witnesses | 27 triples |
| Actual models rejected before their fit-ready timestamp | 13/13 |
| Original model snapshots unchanged by excluding future revisions | 13/13 |
| Current source tests / subtests; architecture | 20 / 38; PASS |
| New fits / predictions / optimizer proposals / financial accounts | 0 / 0 / 0 / 0 |

All original IDs, serialized payloads, coefficients, numerical sufficient
statistics, permissions and timestamps remain unchanged. Independent plain-
document readback confirms the complete original revision/model roster, not
just matching counts. The earlier bulk proof supplied complete independent
financial observations; a serialized `verified` checkbox did not authorize the
import. Every observation, including undefined Sharpe, was joined by its
complete digest before supplying the original reviewed revision ID to the
existing public loader.

The restored permission is exactly the original family/corpus and
`historical_counterfactual` / `research_only` exposure. It is not production
authorization. Undefined observations stay null and are excluded by the
unchanged training-row contract; they are not labels equal to zero.

## Causal And Mathematical Meaning

Each saved model is loaded through the existing strict artifact loader.
Its original training snapshot is rebuilt with the saved information cutoff,
corpus/cohort/exposure permissions and publication order. Every referenced
revision, candidate, anchor-derived training row and origin weight is joined.
Saved Gram/coefficient consistency checks execute, but this round does **not**
recompute the Gram matrix from labels or train a new model.

The first saved model has 12 matured origins and 118 fit rows at
2023-03-01 00:00 UTC; it becomes fit-ready at 00:12:14.603520745.
The last has 23 matured origins and 256 fit rows at 2024-03-01 00:00 UTC;
fit-ready is 00:12:20.448078576. Their 13 and 25 revision references respectively
are not the same quantity as matured origins: some retained revisions have no
eligible training rows.

The final revision is available at **2024-04-01
00:00:11.583358841 UTC**, not midnight. Its ID is absent from the midnight
snapshot. All 27 revisions are excluded just before and exactly at their
publication time when no explicit within-timestamp order is supplied, and
included just after. Synthetic equal-clock ordered-publication controls also
preserve the saved order; no timestamp is rounded or backdated.

These are restoration and causal-permission results, **not new economics**,
proof that Ridge improves forward performance, or authority to load future
labels at an earlier cutoff.

## Source Review And Retained Failure

Worktree commits `e20852c` then `80188fc` add only research restoration helpers,
finite pure-import/execution guards and their tests. Financial/core/Rust,
sampler, Ridge settings, recipe, objective and account implementation did not
change. Explicit denials cover native/optimizer imports and preloaded modules,
model fitting, prediction/ranking and runtime IO.

Independent review identified two wrapper limitations: native module checks
needed to complement the already installed NoNative guard, and saved non-null
publication ordering needed preservation. Both were addressed before closeout.
One successor source test then failed because its fixture used the worktree
root while pure imports intentionally came from canonical source. The source-
origin guard correctly rejected it. Only that fixture metadata was corrected;
the FAIL, partial source PASS nodes, preimages and all costs remain retained.
The final 20-test gate passed. Cold revalidation confirms all original artifact
identities and role joins equal the earlier successful restoration. No account
was rerun for any recovery.

## Resources And Custody

Registration was 01:40:41--03:10:41 UTC; it was not reset. Latest guarded
restoration took 8.354 seconds including controller overhead, with owned RSS
120,401,920 B. Cumulative expanded retained metadata reads, including inspection,
both cold validations and readbacks, were 49,340,961 B / 64 MiB. No original
market/native account body was decoded again in this lane. Source/artifact
hashing for custody remains a separate read, not a financial evaluation.

Host custody checked 152 PIDs, 22,876 protected files and all 7,977 original
pins. No scratch was created; files/links/directories deleted and observed
cleanup free-space change were all zero. Retained allocation at custody was
1,220,608 B / 16 MiB; free disk was 8,857,841,664 B and 5,931,244 inodes.
Source/data/evidence/artifacts/environments/offline caches were preserved.
The machine ledger keeps measured command times separately from a conservative
180-second whole-lane booking within 600 seconds. This is not a speed benchmark.

## Remaining Work

Carry is still **27/28 origins with the original invocation FAIL_RETAINED**.
Restoring history and models does not restore optimizer closure locals,
in-flight observer state or actual elapsed readiness. Trial 112's original
account completion remains UNKNOWN. Loaded models are evidence, not a new
April model or a supported live model injection.

The [continuation audit and next design](CARRY_FINAL_ORIGIN_REPLACEMENT_DESIGN.md)
recommend preserving all 27 completed optimizers and replacing only the
incomplete final origin's 128-attempt study, after separate source/runtime
admission. This is not exact original-call recovery. Fresh continuous accounts
must use the saved/new policy schedule through the existing financial owner;
never concatenate diagnostic equity curves. Observer labels, accounting,
actual-work census and final score/audit parity remain mandatory.

Mode 1 matched/performance, other owners/reset/cancel/soak and final 16.8
integration/artifacts/installed consumers remain open. Existing local driver-
dependent test portability is still a separate pre-CI obligation. No CI, push,
release, publication or phase promotion occurred.
