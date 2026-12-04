# Zero-Maintenance Opening Insolvency

19 November 2026 UTC, follow-up to `f8f8a63`.
[Admission](INTRABAR_ZERO_MM_ADMISSION.md) /
[machine evidence](intrabar_zero_mm_result.json) /
[main ordered-risk report](INTRABAR_ORDERED_RISK_REPORT.md).

## Confirmed And Fixed

The chronological Python reference inherited an opening predicate that required
positive maintenance. At maintenance ratio0, an insolvent opening could therefore
receive a funding credit before its risk check. The actual saved counterexample:

| Item | USD |
|---|---:|
| Initial capital |1,000 |
| Long19 at100, opening40: MTM loss |-1,140 |
| Equity before settlement |-140 |
| Modeled opening funding credit |+152 |
| Incorrect old reference terminal equity |12 |
| Corrected reference/native terminal equity |0 |
| Funding applied after true opening insolvency |0 |

Only the new chronological reference predicate changes: nonpositive equity is
an opening failure even with zero maintenance. The legacy contract is unchanged.
The Rust owner already used this rule; no Rust edit or rebuild was necessary.
This preserves genuine opening liquidation, not unconditional exit priority or
a relaxed initial/maintenance gate.

## Qualification

- 452 current Python tests PASS, superseding the earlier451-source count, not
  added to it. Five complete reference accounts include the new zero-MM case
  and four deliberate regressions after changing their reference owner source.
- One actual new public native account PASS, plus complete cold readback and
  accounting/outcome reconciliation. Liquidation occurs at40 before credit or
  technical exit. Trading loss-1,140 and account adjustment+140 remain separate.
- Exact existing native0.4.4 wheel9cea3280... reused after fresh staging and
  RECORD/origin/source checks. Zero wheel producers, optimizers or old native
  account reruns. The previous13native accounts and204FFI/156execution-node
  qualification remain within unchanged Rust/adapter dependency scope.
- The complete pre-fix reference counterexample is retained. No failed finance
  was retried or relabeled. Source snapshots, inputs/outputs, resource receipts
  and two host custody passes are linked in the index; inactive scratch only
  is removed.

This supersedes the affected opening-reference predicate, not the old scoped
report's other numbers or receipts. P0--P3, Numba/new-policy support, whole WFO,
remaining16.7performance/work and final16.8installed artifacts remain OPEN.
No default promotion, venue fidelity, CI, push or release is claimed.
