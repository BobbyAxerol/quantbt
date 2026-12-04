# Numeric Visible-Row Ownership Repair

24 November2026UTC. In the approved open-contract completion lane, one
zero-account real StrategyContextView unit reproduced a public ndarray.base
escape: each immutable one-row getter still owns a three-row source array.
The complete arrays/owner chains and FAIL are retained before assertions in
open-contract-finish-01/diagnosis-evidence/bar-visible-row.json. This proves a
context-boundary defect, not that any completed study consumed future data.

## Narrow Source Contract

Each numeric context lazily owns an immutable bytes-backed snapshot per
declared market field. Copy only the currently visible row, preserve exact
dtype/shape/values; no full-source owner is reachable through ndarray.base.
Repeated access inside that context reuses its snapshot. Lease/generation
checks still run before returning a cached row; retained context access after
invalidation fails. No mutable state is shared between contexts/runs. Generic
materialized context and Rust-owned numeric context are unchanged.

Patch only strategies/context.py and focused tests/docs. This changes memory
ownership/copy cost, not market values, clock, orders, fills, fees, account,
sampler, objective, scaler or Ridge. Do not infer unchanged whole-workload
latency from value parity; R05remains INCONCLUSIVE. Existing projection-byte
counters continue to report each declared visible row, not full source bytes.

## Gates And Artifact Invalidation

Capture a genuine protected preimage of the source before patch. Keep the
original source FAIL. Run exact visible-row/dtype/shape/readonly/re-enable/
lease-cache and existing relevant context regressions with0accounts before
runtime. A small public numeric-callback control then observes all H/L/C/V
at the existing CLOSED-bar callback and earliest next-open command phase.
Do not invent an on_bar_open API or certify an unsupported bar-open hook.

The core wheel/sdist are invalidated; native d8 is not. After source gates,
register one offline core producer/derived-wheel and affected installed proof,
including whole-member source parity. No native rebuild or optimizer/study
rerun is justified. Producer admission/cleanup is sealed before build and
exact public request/output/account counts before finance. Existing financial
evidence is reusable only under an explicit dependency/behavior bridge.
All continuing resource/deadline guards remain; preserve FAILs and costs.
