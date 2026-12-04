# Q121-06 Product Lifecycle And Risk

Date:2026-11-06, Asia/Saigon. Approved scope06 only; baseline `fcc6f05`, same
dev-derived feature branch. **Local supplied-product financial slice qualified;
owner review ready.** This is not a blanket all-route or release PASS.

[Detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-06)
and [unified phase](../../../upgrade/implement.md#q121-06).
The [machine report](phase-report.json), [coverage matrix](acceptance_coverage_matrix.json)
and [scope matrix](certification_scope_matrix.json) distinguish functional,
causal, observed-data, operational and release gates.

## What Changed

Rust's existing financial ledger/causal carry session owns product profiles,
official fixings, variation, expiry, signed pending claims/payments, separate
trade/settlement basis and fixed-state whole-value risk. No second cash book,
Python financial loop, strategy optimizer or per-product FFI function was added.
The existing explicit `fill_replay(native_currency_v1)` route consumes optional
versioned `ProductBundle` and returns read-only typed SoA buffers.

| Work | Qualified Local Slice |
|---|---|
| W01 variation | Linear and fixed-face inverse, cash or pending claim, partial payment, exact native counts, quantity/original trade basis retained |
| W02 dated lifecycle | Last-trade/fixing/publication/expiry/payment boundaries; missing fixing stays unavailable; no last-close substitution |
| W03 options | European cash call/put, long/short/zero, premium-paid/futures-style, linear/inverse payoff and explicit units/currencies |
| W04 risk | Whole wallet/debt/claim/product/FX chain rule; three-step price delta/gamma; vega and elapsed-year theta; local versus finite shock |
| W05 transforms | Halt, guarded early cash termination, retained obligations and append-only fully paid settlement adjustments; unknown transforms refused |
| W06 mixed account | Option plus actual residual hedge, native premium/payoff currencies and FX in one financial owner; not generic package matching |

See [contracts](product_lifecycle_contracts.md), [option matrix](option_conventions_matrix.json),
[Greek units/FD](greek_units_fd_report.md), [native traces](settlement_delta_traces/linear-pending.json)
and [chart-data contract](chart_data_mapping.json). Existing Python Black76 or
supplied marks/derivatives remain cold model inputs; no Rust pricing-model
replacement or universal option convention is claimed.

## Numerical Results

- Linear wallet1000, long1 at100, mark110: NAV1010 before/after settlement;
  pending payment4 then6 changes cash/claim only. Basis110 then mark105 yields
  NAV1005. A distinct fixing110 does not overwrite a current market mark105.
- Inverse wallet1 BASE, quote face-100, basis100 has ideal quote NAV100 and
  full delta0 at80/100/125. Settlement110 books -90909090909 native counts at
  quantum1e-12. Remaining wallet909090909091 has a disclosed tiny rounding
  residual; it is not erased or treated as extra strategy income.
- Options cover eight declared styles, both sides, zero/ITM/OTM, quantity quantum,
  multiplier, separate premium/payoff currencies and third-currency fees.
  Premium is not charged twice; futures-style pays only variation from its basis.
- Future fixing changes leave earlier states equal. Expired but unresolved
  valuation remains unavailable; an actual hedge survives expiry. Risk outputs
  retain their own event/as-of/base-NAV, rather than the later terminal NAV.
- Price risk uses relative bumps1e-3/1e-4/1e-5 with registered delta
  abs1e-6+rel1e-5 and gamma abs1e-5+rel1e-3. No policy is rerun for FD.
  Vega/theta first derivatives are checked; supplied time/vol curvature is an
  aggregation check, not an analytic higher-order Greek certificate.

## Tests And Review

Final local candidate: **363 Python cases PASS,0skip** including55 independent
hand-oracle cases; **255 Rust tests PASS** across seven crates. Affected existing
account, portfolio/package, options, callback/clock and WFO regression:
**1292PASS,0skip,3explicitly deselected**. Sets include shared controls and are
not1655 independent economic studies.

Review counterexamples were reproduced red before fixes: unqualified linear
cross-currency payouts, delayed termination using post-boundary inventory,
and malformed scenario dimensions. They now reject; no account mutation is
invented to repair missing vintage or shape. Earlier boundary testing also fixed
late settlement with a fill exactly on the economic timestamp. Failed build,
fixture, review and regression receipts remain retained, never relabelled PASS.

The three exclusions are **not** green tests:

1. Historical QMS source-certificate test already failed at entry; reconcile16.
2. Two old optional Nautilus quote-surrogate validation tests fail on installed
   native too. Their adapter/backend/test bytes equal `fcc6f05`: see
   [baseline evidence](evidence/legacy-validator-baseline.json). One expected
   fill components absent from the current control; the other references an
   unregistered underlying instrument despite its future-work expectation.
   They are not evidence of real Nautilus engine parity and remain gate16 work.

No source verifier, old receipt or optional adapter was rewritten to manufacture
a passing external-oracle claim. No observed venue or private-alpha test ran.

## Cost And Resource Reconciliation

One120-day/242-event batch,3warmups+20samples per retention, one numeric thread.
Includes Python lowering, native execution and typed output; excludes import,
fixture construction and report rendering. [Raw samples](evidence/product-cost-values.json).

| Retention | p50 ms | p95 ms |
|---|---:|---:|
| score | 3.665 | 4.279 |
| compact | 3.314 | 5.164 |
| audit | 3.850 | 5.156 |

All modes retain identical financial state. Score omits audit trace; it still
retains mandatory obligations. Same-process peak RSS is198.63MiB, not an
incremental-RSS or universal latency promise. No old/new, WFO or callback speedup
is inferred; Q12103 generic/static NOT_MET remains owner-deferred.

One operational deviation is [retained for owner review](evidence/operational-deviation.json):
Rust/regression suites overlapped approximately15.856seconds against the planned
single owner. Functional/source PASS does not make that resource execution
fully conformant. Subsequent cost/trace/check/cleanup commands were serial.
The report wrapper also had a filename collision after tests; its
[narrow renderer recovery](report_renderer_amendment.json) preserves original
source/failed receipt and changes no runtime/test/wheel or scientific result.

Host cleanup checked164PIDs, found no busy owners, verified879protected files,
removed only six existing registered scratch roots and recovered839802880bytes
(800.90MiB). Remaining available disk16076247040bytes (14.97GiB). Primary
environment, offline dependencies, exact wheels, all failed/passing evidence,
private data and unrelated services remain. Re-execution needs fresh candidate
extraction from the retained wheel. [Cleanup receipt](evidence/cleanup.json).

## Artifact And Handoff

Exact local wheel SHA256:
`ee2e906bcc4c08b810373822c013c76712e6ba3c7ebea832651f1ddd2b83df23`.
Extension SHA256:
`9d6bd3dda7b67e85024423f861b23f26f286e45dc0e58bd9c1f32ae986894083`.
Rust build/test manifests match
`2197178d170bb887a2d72888771dad497a849cbf5f5ff92fbc1350c18c7261b1`.
This local0.4.3-named CPython3.12 candidate is not the future0.4.4 release or an
installed/public manylinux certificate. Core/native metadata and locks stay
1.2.0/0.4.3; approved future pair remains1.2.1/0.4.4.

No known unresolved correctness defect remains in the declared supplied-product
slice. Broader margin/matching/family/WFO integration belongs to07/08/11/12/15;
observed data, historical verifier, optional validator and installed/remote/
public release qualification remain explicit16 gates. No push/CI/merge/tag/
publication occurred. Owner reviews06 and separately approves07; no automatic
start of the next phase.
