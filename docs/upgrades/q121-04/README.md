# Q121-04 Account Financial Foundation

This phase qualifies explicit native-currency financial facts, not a venue
matching/risk engine or a new default for public backtest endpoints.

## Read In Order

1. [Phase report](phase-report.md): results, measured work and limitations.
2. [Operation contract](financial_operation_spec.md) and
   [posting catalogue](posting_catalog.json): actual supported financial laws.
3. [Exposure](actual_projected_exposure_contract.md),
   [capital/attribution](capital_attribution_contract.md) and
   [correction dependency](correction_dependency_adr.md): authority and boundaries.
4. [Coverage matrix](acceptance_coverage_matrix.json),
   [reconciliation](account_reconciliation_report.json),
   [trace schema](native_account_trace_schema.json) and
   [fault matrix](financial_transaction_fault_matrix.json).
5. [Data manifest](acceptance_data_manifest.json),
   [certification scope](certification_scope_matrix.json),
   [pilot registry](real_strategy_pilot_registry.json) and
   [resource registration](test_execution_plan.json).

## Reproduce Locally

Use the exact retained candidate wheel and source manifests in the report. It
is a local CPython3.12 build under the existing0.4.3 filename, not publication of
the approved future0.4.4 pair. Recreate a fresh isolated import after cleanup;
do not assume the removed scratch extension remains installed. Never overwrite
old immutable command receipts; use a new attempt and registered inventory.

The tests are `tests/accounting_q12104`, the Rust tests
`q121_currency_ledger`/`q121_correction_regressions`, and the affected regression
paths recorded by `regression-final`. The fixed-operation example is
`q121_account_witness`; it does not run strategies or an optimizer.

No private alpha, new environment, network download, CI, push, package version
promotion or public release is part of this phase. Q121-05 requires separate
owner approval.
