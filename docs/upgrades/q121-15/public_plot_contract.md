# Canonical Domain Views

This is an unreleased Q121 source contract. Installed artifact certification
belongs to Q121-16; no published-package or venue-calibration claim follows.

## Public Calls

Completed `QuantBTEndpoint`, `BacktestResult`, and `BacktestResultV2` expose keyword-only `view`,
`preset`, and `export` on their existing `quick_plot` / `tearsheet` methods.
Legacy `BacktestEngine` / `MultiSymbolPortfolio` expose the same opt-in through
`analyze` / `tearsheet`. Their canonical branch requires an already completed
result and never implicitly runs a backtest. Existing no-option calls retain
their original display/return behavior.

`view="canonical"` returns a headless Matplotlib Figure. Presets are `account`,
`target`, `portfolio`, `event`, `intrabar`, `reactive`, `arbitrage`, `options`,
`financial`, `replay`, `wfo`, and `apf`. The preset chooses a projection, not an
execution engine. Incompatible financial/APF result types fail explicitly.
Matplotlib is optional and lazy on the canonical path; no new dependency is
added. An explicit new PNG/SVG/PDF target is atomically published; existing
files are not overwritten. APF protected input roots cannot be export targets.
The first Figure exposes every page as `figure.quantbt_pages`; exact output
names are returned in `figure.quantbt_export_paths`. A multipage PNG/SVG uses
numbered `.page-001` siblings, while PDF retains all pages in one file. Each
file is atomically published; a numbered set is not a filesystem-wide atomic
transaction, and publication failure rolls back only this call's own links.

## Authority And Scope

The immutable typed `DomainView` snapshot copies retained observations and
validity masks. Header changes are detected and bytes-backed arrays remain
read-only after deepcopy/pickle. Gaps, negative NAV and drawdown above 100% are
retained. Account drawdown uses the existing observed-mark law with explicit
initial capital, not the first post-fee mark. No engine, objective, fit, report
reduction or missing trade reconstruction is invoked by a view adapter.
Absolute equity, unit NAV and physical-funds lines autoscale to all retained
observations rather than being forced to include zero. No values or extrema
are clipped or rebased. Exact nanosecond clocks remain in the snapshot; only
redundant all-zero fractional seconds are omitted from whole-second tick labels.

Each currency/instrument quantity has its own panel. Financial replay currently
retains terminal NAV rather than a historical NAV path: its view therefore
shows terminal financial facts and raw integer native balances/lots. Counts
are not converted using a possibly stale instrument/currency definition.
Explicit effective-as-of unit qualification is required for conversion.

Q121-16.6 adds explicit native-financial `arbitrage`, `portfolio` and `replay`
research views when canonical observation history was retained. They preserve
the original NAV validity masks/commit clocks, all seven wallet buckets per
account/currency and raw native lots. Sparse keys are not filled with zero;
counts outside exact float display range use integer tables. Original fee
records stay separate by currency and are not deducted a second time. Package
views validate the fixed V1 schema before reporting; sweep value and specified
mask are both retained, and per-leg demand counts, filled lots and resources
remain distinct units. No spread/leg PnL or investment return is inferred from
these fields. Default financial/account projection remains a terminal snapshot.
Cold saved-data public wrappers are not restored live native owners or installed
artifact proof. Current source scope: [qualification](../q121-16/DOMAIN_VISUAL_SOURCE_REPORT.md).

APF projects the existing canonical unit NAV, investment drawdown and separate
physical-funds panel; terminal snapshots cannot acquire TWR from plotting.
WFO projects original selected candidate/params and producer IS/forward/decay
metrics. A matched R/Q contrast requires the authorized research report and is
not inferred from a single selected series. Fold diagnostic accounts are not
stitched into equity, and Mode 5 full-development calibration is not OOS.
Native-currency financial requests do not currently have a certified WFO
window/scorer/continuity adapter. WFO rejects that tuple before expensive work
with `WFO_NATIVE_CURRENCY_UNSUPPORTED`; existing bars/commands/intent WFO
routes remain separate supported contracts. Terminal NAV is not a Sharpe path.

An existing `ResearchDecisionReport` also exposes
`report.plot(access=the_original_access_policy, theme="light")`. It checks the
same authorization again and projects retained native/proposed/applied R, Q and
IS contribution on their original validity masks. Mode 5 projects the selected
dictionary's retained environment facts instead. It never recomputes R/Q from
an incomplete account or grants a broader cutoff/data role.

The renderer does not infer missing audit, wake, policy or settlement facts.
Each panel is AVAILABLE, PARTIAL or UNAVAILABLE with a reason. Unsupported or
omitted facts remain visible, not zeros. These limitations are separate from
financial engine correctness and private-alpha qualification.

Intrabar, event and reactive presets retain the available actual quantity,
fees, funding and margin paths. Intrabar rejection bits are decoded from the
producer enum as boolean flags; the original rejection counter remains separate,
not reconstructed by summing flags. Zero stop/TP slots have no independent
active-validity witness in the current producer: they are not certified zero
prices, and the projection reports PARTIAL where ambiguity remains. Original
diagnostics are not rewritten. Options use the timestamped margin timeline,
not untimed instrument-margin detail. Financial views retain original carry
shortfalls/outstanding obligations, product/risk/order observations and valuation
issues as separate facts in their producer units, without summing mixed counts
or creating a historical NAV path.

## Evidence

Run [the public synthetic example](public_example.py) only within the registered
serial qualification owner. The tests compare artists against snapshot arrays,
check both themes and static formats, and retain numeric and image evidence.
Performance receipts distinguish legacy rendering, canonical rendering and
execution without rendering. No render speed is attributed to the engine.
