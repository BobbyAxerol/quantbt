# Financial Reuse Source Validation

20 November 2026 UTC, baseline `b01b849`. This closes the finite reader findings
in the [original review](FINANCIAL_LEDGER_ALIAS_SOURCE_REVIEW.md), under the
[admission](FINANCIAL_REUSE_VALIDATION_ADMISSION.md). It is source/record
reconciliation, not a new account, backtest, causal study or performance result.
The [machine-readable index](financial_reuse_validation_result.json) requires
its linked final host custody receipt before this lane is closed.

## Findings And Corrections

Ten typed original-reader counterexamples were retained before patching. All
previously reported complete source coverage incorrectly. They are literal
roster mutations, not evidence of ten faulty financial executions.

| Case | Current disposition |
|---|---|
| Unbound ALIAS/CACHE_HIT generations | HELD; original account counters retained, aggregate totals unavailable |
| Supplied foreign alias key or attempt, foreign alias/cache request | Rejected with an explicit identity error |
| Duplicate present physical attempt ID | Rejected; absent optional IDs remain valid |
| Physical row claiming reuse, or reuse row not marked REUSED | HELD |
| Reuse row claiming a fresh financial window/account/bridge | HELD |

Five cases now reject and five remain explicitly incomplete. No missing input
is replaced with zero and no financial output is edited. The MET reader also
rejects contradictory observed reuse rows; an incomplete base roster cannot
silently turn such a row into `BOUND_REUSED_TASK_READ`.

A separate valid case previously failed because its cache reader belonged to a
different strategy generation. That restriction is removed: distinct genuine
generations may produce the same exact request/execution key. The reader still
must name the completed original physical task and match supplied identities.
Tests cover both ALIAS/CACHE_HIT and the existing prebuilt selected-replay
contract without a strategy-generation dispatch.

Only two small identity predicates are shared with the neutral validator.
Financial windows are not passed through its intentionally nonfinancial policy.
Allocator/cache decisions, accounting, native counters, metric equations,
sampler/RNG order, V1 classes and pickle layout are unchanged. The old positive
reuse fixtures now declare the bindings emitted by the actual allocator.

## Verification

| Evidence | Result |
|---|---|
| Focused source tests | 65 PASS |
| Existing financial, MET, neutral, lineage and Numba regressions | 393 PASS |
| Cold source comparisons/checks | 114 PASS |
| Original default V1 vectors | 12 exact metadata matches |
| Routed source/work/ledger scopes | 1,022 exact matches: 870 complete, seven disabled, 145 held |
| Actual saved portfolio caller scopes | Eight exact source/work/ledger matches |
| Actual saved financial scopes | Eight boundary V1 plus one metric V2 exact match |

The 1,039 saved scopes are not 1,039 new accounts. Original artifacts and
producer revisions remain original; missing historical source is not recreated.
The nine saved financial scopes also match the pre-patch V1 reader on valid
inputs. Canonical return samples remain separate from native scored bars.

All source commands prohibit native/JIT/account/optimizer/network execution.
The original registration-name collision is retained as an operational failure
in the [seal successor](FINANCIAL_REUSE_VALIDATION_SEAL_SUCCESSOR.md), not changed
to PASS. The architecture gate and final protected-hash/host cleanup receipts
are separate mandatory exit gates recorded in the index.

## Limits And Next Work

This closes the registered reuse-reader defects, not producer authentication,
information-cutoff proof, complete metric-population coverage or whole-WFO
qualification. The previous physical financial caller stays a single original
static-window witness, not a feedback or sustained-lifetime study. Financial
controller scored-bar authority, remaining R04/R05/R07 work, final installed
artifacts and Q121-16.8 remain open. No CI/release or default promotion.

Only the exact ignored inactive scratch registered for this lane may be removed
after host PID/FD/maps checks and two full protected hash passes. Historical
outputs, FAILs, source preimages, data/alphas, artifacts, environments and needed
offline dependencies are retained. Measured cleanup bytes/resources are in the
index and final custody receipt, not a claimed performance improvement.
