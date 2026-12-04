# Bar input native driver binding

This checkpoint advances R1B/R2/R8/R10 through the existing
`FullReactiveSessionCore`. It exposes the30bar owner through the existing
chronological step/batch transports and durable driver state. The candidate
745core/native16c pair is local and opt-in. High-level
`RustReactiveSessionAdapter` input extension/report lifecycle integration remains
required. Ordinary endpoints retain their recorded contracts/defaults; this is
not general outcome/restore or native margin/partial/async/FX/hedge acceptance.

See [admission](BAR_STREAM_DRIVER_ADMISSION.md),
[requirements](GENERAL_COMPLETION_REQUIREMENTS.md),
[ADR31](../../adr/ADR-Q121-031-bar-input-native-driver.md) and
[machine result](bar_stream_native_binding_result.json). The private evidence
root is `.maturin/q121-16-8/attempt-002/bar-stream-driver-31`.
Adoption additionally requires its `exit-custody.json` and terminal/delta there.

## Input and driver lifetime

`from_prepared_window_v1` uses the shared immutable prepared market and an
explicit nonempty source window. The native owner uses local bar coordinates;
its timestamps and source offset remain explicit. Configure economics,
chronology/path/ingress, quantities/capacity and retention before
`begin_bar_inputs_v1`. `append_bar_inputs_v1` checks the complete old prefix
and immutable settings, then publishes an admission without applying a bar.
`BarInputPolicyV1` bounds bars and backing market cells. Exact-integer native
arguments refuse booleans. `BarInputStatusV1` validates receipts and inherited/
physical/cumulative work; unknown overflow counters never become zero.

Armed typed steps and the existing admitted batch profile use the same native
input owner, including scoped cancels and committed-boundary errors. Batch
admission remains V4/mask7 without native owned execution; V5/owned/capacity
work uses typed steps. This checkpoint does not broaden that batch contract.
Configuration changes after arming refuse before mutation. Reset detaches the
old stream. Input finalization requires all admitted bars but can leave inventory
open and grants no episode/action completion.

QBTBS001 stores the actual committed financial state and the existing driver
projection/cursors/last step/batch in independent metadata4MiB, with caller1MiB
separate inside the32MiB packet body. Restore starts from only the known
original root, validates off-target, rotates authority and restores both financial
and driver state without replay. `bar_input_columns_v1` explicitly copies input
columns without mutable aliases. Inspection constructs no financial account;
`driver_scalar_fields_valid` checks scalar fields only and does not grant original
root, full projection, action or restore authority. QBTSC003 remains an immutable
input contract with the older combined driver/caller codec budget.

## Defects found and fixed

Two valid-digest counterexamples exposed the same missing scalar validation:

| Route | Original failure | Repair and evidence |
|---|---|---|
| New QBTBS001 driver restore | A NaN initial-margin readout entered the driver; a later snapshot failed after publication. Financial state remained the saved987/position2; no new bar/fill ran | Common driver scalar validation now runs before publication. NaN, positive/negative infinity and negative margin refuse atomically; the original valid partial owner still restores |
| Existing QBTSC003 driver restore | A NaN equity readout entered the driver; a later snapshot failed. The real saved account remained1000/position0 | The same shared validator protects both byte APIs and export. The original valid immutable packet restores; the invalid packet refuses before mutation |

The two original accepted-invalid owners, complete packets, raw runtime/snapshot
errors and exact exercised libraries stay failed evidence. They are not corrected
by replay or relabeled PASS. The shared guard checks finite/signed scalar bounds
and cursor arithmetic while preserving wire field layouts and legitimate
financial execution. The30extended-audit-window repair is also retained.

The first native compile failed on boxed-array projection types; one cold guard
failed on list/tuple representation; the third native artifact command built its
complete wheel but used the old consumer directory. Recovery reused that exact
wheel with the correct extraction path, adding no compiler/producer. Five failed
commands remain FAIL. No successful financial account was replayed to repair
capture, readers or packaging.

## Qualification

After the required receipts below are present, source/wheel/sdist each have
3034strict-pure checks and five actual-native inspection regressions. The
synthetic compressed checkpoint fixture is an exact retained original, with
full hashes and provenance; inspection tests deny account entry points.

The main eleven-control matrix per target uses12constructors,39committed steps,
20actual fill executions and3restores. It checks root-only multi-process partial
entry/funding, repeated suffix restore, OHLC/OLHC TP timing and favorable gaps,
scoped cancellation of a partial order, V5/nonzero-window/two-symbol execution,
residual liquidation, mask0 with retained owner facts and explicit finalization
with open inventory. Literal prices, signed units, clocks, allocated fees,
funding and realized PnL are read from complete original outputs before assertions.

| Named control | Independent financial result |
|---|---|
| Partial entry/funding/exit and its durable continuations | Entry prices100/90, exit120; gross50, fees4.3, paid funding1.1, net44.6, final1044.6 |
| OHLC limit entry95 with TP | Pre-entry high110 cannot close the later entry; next opening105 improves the TP limit; net8 |
| Same OHLC values declared OLHC | Entry95 then TP104.5 in the same path; net7.505 |
| Scoped cancel of the remaining partial entry | Canceled quantity does not fill on the later capacity; only entry100/exit120, fees2.2, net17.8 |
| First breach and residual liquidation | First forced price1620/19, later70/60; paid fees12.257894736842106 and funding6.2; separate house insolvency credit63.194736842105264 |
| Two symbols, source window1..5, V5 close ingress | Short2 at50 with multiplier2, exit30; gross80, fees6.4, funding credit1.6, final1075.2 |
| Input finalization with open position | Position1 and equity999 remain; no synthetic close or completed action |

Across three main consumers:36constructors/117steps/60fills/9restores.
Additional completed scalar guards use6constructors/6restores and no new step/
fill. The two failed counterexamples use3constructors, one baseline step and
2accepted restore publications, with zero new fills. Total physical work is
45constructors/118steps/60newfills/17restore publications. Inherited fill facts
are not counted again as executions. No full native unit regression was run by
these commands; unchanged prior economic kernels are joined explicitly.

There is one745core wheel/sdist producer plus its matching sdist-wheel rebuild,
and three retained offline dev native producers:16a(the original source money
controls and bar counterexample),16b(bar scalar repair and immutable-route
counterexample),16c(shared repair/current candidate). Core745bytes remain exact
through native repairs. 743prior Python modules and530of536prior native inputs
remain exact; legacy matcher/accounting bodies and driver wire fields are
unchanged. The new shared scalar admission guard is an intentional stricter
validation on both byte routes. Architecture and scoped documentation links pass.

Required current evidence is `installed-v3.json`, `native16c-artifact.json`,
`source-proof-v3.json`, current source and installed cold receipts,
`bar-scalar-recovery-reuse.json`, scalar guard receipts and terminal custody.
Current source books are read again by16c without finance; the completed16bbar
scalar guard is reused by exact predicate/order proof. The final result gives
the exact artifact hashes and current cold checkpoint counts.

## Remaining program

Finish the high-level callback/controller adapter and outcome/report generation
bindings for newly admitted bars, including before-original/admission provenance
and retention/cancellation lifetimes. General imported/corrected/product outcome
lineage, shared strategy/package async completion, actual isolated/cross native
margin, general partial/async/FX and independent hedge inventory remain OPEN.
Native facts and equity statistics are not automatic closed-outcome certificates.
Keep frozen legacy reproduction and ordinary portfolio close-target allocation
separate. Old Rust missing boundaries remain missing; Nautilus stays opt-in owned
stop; OHLC/OLHC remain declared simulated paths. NoCI/release/push/default or main
arbitrage/orderbook/FFI phase ran.
