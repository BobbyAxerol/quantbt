# Missing Intrabar And Options Inputs - Bounded Codec Audit

Read-only delegated audit; no edits/tests/account/native/build/network calls.
This is implementation preparation, not new financial/visual qualification.

## Exactly Two Missing Producers

Reuse only intrabar/options branches of
`tests/q12115/test_actual_route_rendering.py:actual_result`:
intrabar has three UTC hourly100OHLC bars from2025-01-01, middlehigh110/low94,
volume1, one long entry,5%stop/8%TP, capital10000/leverage3/fee0.0004,
fundingoff/audit/terminalclose. Options uses `public15_cases.make_case("options")`
with only its local roster size changed to32snapshots:4instruments,16packages,
seed731/USDopening100000. Factory source remains
`benchmarks/run_options_engine.py` registry/chain/packages. Do not run the whole
parametrized test, benchmark roster, optimizer, parity suite or research study.

## Complete Result State, Not Just Chart Extraction

New finite safe decoder must cover four trusted records:
`quantbt.core.results.BacktestResultV2`, `OptionBacktestResult`,
`quantbt.core.intrabar_reference.IntrabarFill`, `quantbt.core.orders.Fill`.
Enums are only IntrabarFillReason/OrderSide/LiquiditySide and their source
members. Preserve17base fields,13options subclass fields, all typed-fill fields,
metadata-only reports, integer clocks/flags, original per-column dtypes and
naive versus UTC indexes. No arbitrary class import or executable pickle.

FullCodec captures graph IDs/references: restore alias identity within a decode,
distinct-equal objects separately and fresh mutable ownership across decodes.
Options diagnostics/packages_report and margin/margin_report share their
metadata objects; subclass report aliases and run_manifest/symbols must survive.
Do not silently recreate fields via result normalization or __post_init__ repair.

The current APF/WFO reader is not this decoder: it excludes these classes,
erases tuple/list/type identity, lacks graph memoization and cannot restore all
tick-unit/timezone/object-array/enum cases. `night168_consumer.full_value` is a
leaf codec, not a complete graph/type/alias restorer. FullCodec itself does not
capture pandas frequency/RangeIndex start-stop-step, array stride/writeability
or shared storage between distinct objects; define the preserved wire state and
add bounded producer custody sidecar for extra properties before the two calls.
Never call that missing original information losslessly reconstructed.

Before account admission, pure goldens cover complete hand-built V2/intrabar
and thirty-field options results, signedzero/NaN/inf/largeinteger arrays,
all three enums, list/tuple/mapping/object-cell aliases, empty/named/naive/UTC
pandas state and independent decodes. Negative cases include unknown classes,
fields, duplicate/dangling IDs, invalid enum/dtype/shape/hash, incomplete capture,
trailing/multimember gzip and budget bounds. Forbid engines/reducers/native.

Retain each original result before assertions/view/render, using existing
`runtime_installed.retain_full` and explicit finite metadata. Test writer/error
custody/limits and exact-wheel staging/handshake first. No successful finance
rerun to repair serialization. These two missing producers are not launched or
admitted by this audit; register source/writer/output and runtime budgets first.
