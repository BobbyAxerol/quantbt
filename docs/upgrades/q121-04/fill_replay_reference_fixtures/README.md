# Canonical Reference Fixtures

The single source of each public synthetic input is
`tests/accounting_q12104/fixtures/`: `debt_fx.json`, `spot_reservations.json`,
`scoped_capital.json` and `linear_replay.json`. No duplicate financial dataset
is retained here. [The data manifest](../acceptance_data_manifest.json) pins
each file, case and ordered-event count to final execution evidence.

`tests/accounting_q12104/reference_oracle.py` uses independent Decimal posting
accumulation and pro-rata cohort depletion for linear cost basis. Native tests
compare each executable financial prefix to the oracle; nonfinancial reject/
fault controls are tested through actual Rust fault hooks, not fake fills.

Fixture metadata records the original hand-expectation registration. Execution
status belongs to the immutable command receipt and [report](../phase-report.md),
not a rewrite of historical fixture labels. These are conformance witnesses,
not observed venue matching or independent alpha-economics studies.
