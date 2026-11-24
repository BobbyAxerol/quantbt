# Typed Callback Activation And Continuous Account Qualification

24 November2026UTC. Under [16.7/16.8](../../../upgrade/implement.md#q121-16-8),
[admission](WFO_ACTIVATION_BINDING_ADMISSION.md) and the
[continuing contract](COMPLETION_EXECUTION_CONTRACT.md). 16.6 is not reopened;
R05 remains numerical INCONCLUSIVE. No CI/push/release/default promotion.

## Actual Capability

The new opt-in [callback activation plan](../../wfo_callback_activation.md)
joins existing DecisionHandoff to WfoExecutionWindow, final assembly and the
existing callback scheduler. Initial params must be eligible at account start;
pending params are not read by the strategy or instantiated before the first
eligible callback. Ready, effective and actual activation remain separate.
The original task's backtest first-action time is provenance, not an invented
live activation bound. Existing strict handoff/model/snapshot permissions stay.

The engine retains one account and its orders/positions at policy changes.
Factories returning an already-live actor in the run reject before switching;
ordinary actors are tracked weakly, slot-only actors by finite-run strong
identity retention. Legacy unbound calendars keep their existing behavior,
including the covered SimpleNamespace wrappers. No new account engine, native
ABI, objective, sampler, model ranking or financial formula is introduced.

## Actual Account Results

Four new installed Rust accounts, five hourly synthetic bars each, opening
1,000, leverage1, one-way fee0.0004, fundingoff, v3 next-open execution:

| Control | Actual activation/fills | Terminal result |
|---|---|---|
| Base | Initial qty1 command00:00 fills01:00 at105; pending ready01:30 activates02:00, qty3 fills03:00 at115 | Position4; equity1,029.82; fees0.18 |
| Future pending mutation | Same entire actor prefix and equity before pending effect; later qty7 fills03:00 | Position8; equity1,049.636; fees0.364 |
| Delayed readiness | Initial remains active00:00--03:00; pending ready03:30 activates04:00; no later bar exists to fill its new order | Position1; equity1,014.958; fees0.042; complete terminal order/state retained |
| Unbound old calendar | Same commands/next-open fills as base, no new activation metadata claim | Complete equity/positions/fees/funding/fills match base |

All four are full saved public results plus native construction ingress,
immutable market lineage, before/after runtime state, callback tapes and source
IDs. The independent stdlib oracle verifies full buffer hashes, continuous PnL,
one-way costs, no forced terminal flatten, clock trace, unchanged earlier actor
and financial prefix, and old-versus-opt-in account/fill parity. These are
deterministic software controls, not alpha profitability, venue calibration or
evidence that Ridge beats another model.

## Source, Models And Artifacts

Current applicable contracts comprise38 unchanged default/cursor/final-assembly
nodes plus19 typed activation/clock/ownership nodes; two no-refit fixture nodes
and four actual account nodes bring the current distinct set to63. The19 typed
nodes pass on the separately installed sdist-derived target, with no second
execution of the four already-qualified accounts. Initial57-source qualification
and later focused corrections are preserved separately, not double-counted as
new unique coverage.

The tiny synthetic reference-Ridge fits exist only to supply genuine immutable
model artifacts with explicit readiness. They use three synthetic historical
origins and are not production mature-meta qualification or hyperparameter
research. The financial controls restore exactly the two source model artifacts
through the strict decoder, with independent observation witnesses and reviewed
revision IDs; no fit occurs in the four financial controls. Historical schedule
custody is not actor knowledge before ready_at. No field, including model
wall_generated_at, is dropped to manufacture identity.

Qualification logs capture20 actual fit calls across source/installed checks.
Two earlier harness paths lack durable fit counters: their source-derived
upper bounds are one and two calls. Retain those as unmeasured, not zero;
whole qualification upper bound23 remains below the admitted32. Financial
account/construction counts are exact. No optimizer or old study is repeated.

Core1.2.1 wheel and sdist-derived wheel SHA-256:
`bddcd3ad3b5f1e47623788410a072f0ee1063ddbcf704dc45ef28c2259f9a4a1`.
Sdist SHA-256:
`3bf3bd660eee66e07139fe0612bd2dadb5a08041e3d4fd7c102f4621f11cdf49`.
Native0.4.4 d8 is unchanged. Compared with core6a4c, one existing member changes
(`wfo_execution.py`), one typed helper is added,638 other Python members are
identical. One offline core producer/three hooks and two exact RECORD/origin
targets qualify this scope, not remote portability or all public workloads.

## Failures And Remaining Work

Preserve the first scratch-parent setup FAIL, initial source-review findings,
source results invalidated by the actual guard corrections, the model-refit
identity preflight FAIL and its blocked-runtime guard FAIL, missing explicit
revision-review authorization FAIL, and cold object-array reader FAIL. All are
separate from the four completed financial accounts; none was rerun to repair
instrumentation. Full saved packets precede every financial assertion.

CAU-09 is now qualified for this declared bar/callback host profile. The native-
currency WFO deadline remains unchanged and no automatic bridge is claimed.
CAU-02 full bar-open visibility and CAU-13 typed producer/frontier/economics/
state admission remain OPEN. Read-only CAU-13 review distinguishes genuine
producer-admission gaps from already-tested content hashing; no financial
leakage or broad cache qualification is inferred from a source finding.

The [register](effective_requirement_register_activation.json) now contains
145selected profiles /3 accepted limits /162 OPEN dispositions, preserving
all310 IDs,734 fields,96 work packages and five original manifests. Whole16.7/
16.8 and final docs/privacy/migration/handoff remain OPEN. The
[result index](wfo_activation_binding_result.json) requires its separate full
two-read host cleanup terminal; this report alone is not a custody or CI PASS.
