# P0 Boundary And First-Passage Arithmetic

18 November 2026 UTC. **SOURCE_ARITHMETIC_PASS / RUNTIME_INTEGRATION_OPEN**.
Owner approved P0--P3; P0 remains the priority. This is the first source stage
under [admission](EVENT_CHRONOLOGY_P0_SOURCE_ADMISSION.md), not a completed
chronological engine or an additional roadmap phase.

## Implemented

The new Python oracle and Rust engine module compute valuation and gross-cross
IM/MM from actual signed inventory, separate valuation/risk prices, multiplier,
per-symbol leverage and maintenance ratios. Their result distinguishes free
initial margin from maintenance headroom. No account/order state is mutated.

The first-passage helpers solve inclusive order thresholds and E-MM crossings
on a declared constant-inventory linear segment. They retain opening failure
at fraction zero and do not reuse a path prefix from before child activation.
NaN, invalid units, vector mismatch and unrepresentable arithmetic reject.
Flat nonpositive equity remains distinguishable by the account owner; the
helper does not invent a liquidation fill or reset equity.

The Rust helper lives in `quantbt-engine`, so FullSession and specialized
execution can share it without a reverse dependency or second account ledger.
The initial proposed placement in the higher execution-request crate was
corrected before any source edit/compile there. An independent source worker
made no edits; the implementation was completed and reviewed locally.

## Independent Expected Amounts

V1 units: capital 1,000, actual entry 19 contracts at100, multiplier1, leverage2,
fee0.0004 leaves999.24 before the exit bar. Opening calculations give:

| Case | Opening Equity | Maintenance | Disposition Before Any Ordinary Exit |
|---|---:|---:|---|
| Long/short open100 |999.24|9.50|Healthy; exit fee gives998.48 |
| Long open80 |619.24|7.60|Healthy despite negative free IM; exit gives618.632 |
| Short open120 |619.24|11.40|Healthy despite negative free IM; exit gives618.328 |
| Long open47.6 |3.64|4.522|Already below maintenance |
| Short open151.9 |13.14|14.4305|Already below maintenance |
| Long open40 / short open160 |-140.76|3.80 /15.20|Insolvent, no unconditional exit-first rescue |

These are independently specified arithmetic expectations, not new endpoint
backtests. The eight retained V3 public counterexamples are still unresolved
until the actual execution/projection consumers use the corrected phases.

## Executed Verification

- Python: **49 PASS**, isolated source module, no QuantBT/native/Numba imports.
- Rust: exact retained std-only mathematical test binary, **11 PASS**, no
  ignored/filtered nodes. This is not whole-crate Cargo, FFI or wheel proof.
- Architecture PASS; no threshold raised. Source/binary/log hashes sealed.
- Zero account/optimizer/market executions, no full native build or release.

Evidence: `.maturin/q121-16-7/attempt-001/event-chronology-p0-source-01/`.
Full JUnit, Rust collection/output, original source pins and exact binary are
retained. The plan preimage was reconstructed from commit0a7c3b0 plus the exact
unrelated owner hunk and verified against parent SHA-256; this is not a claim
of original filesystem stat metadata. Cleanup/custody are recorded separately.

## P0 Still Required

Wire the shared phases into static/reactive execution, pre-command projection
and margin-cache invalidation; preserve legacy contracts/defaults. Implement
child suffix, trigger/fill and time-in-force ordering, funding/expiry clocks and
original eight counterexample controls, then compiled/backend/WFO qualification.
The provisional V4 is not added to the public registry/capability surface by
this stage. P1/P2/P3, original16.7/16.8 and release gates remain open.
