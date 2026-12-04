# Current TP/limit matching counterexample audit

25 November 2026 UTC, baseline7ba6f33. The supplied report identifies a real
execution-assumption risk that is still reachable in current **V2 and V3**:
unordered candle matching can reuse extrema from before a limit entry for a
same-bar TP. Current Python and Rust reproduce it, including parent/OCO and
independent reduce-only orders. This is not fixed by correct PnL arithmetic or
an episode win-rate reducer. The account books the fills it receives; an
unsupported temporal sequence can still create an unwarranted profit.

The existing V4 owner respects its explicit OHLC/OLHC path. This lane adds
visible legacy warnings/refusal support and report assumptions, qualifies the
caller migration and current artifact consumers. It **does not rewrite V2/V3
numerics or certify observed history from candles**. See the
[structured result](tp_limit_matcher_audit_result.json),
[admission](TP_LIMIT_MATCHER_AUDIT_ADMISSION.md),
[current matrix](OHLCV_EXECUTION_MATRIX.md) and
[usage/refusal](../../ohlcv_execution.md#limit-entry-and-a-tp-in-the-same-candle).
The private final custody terminal is mandatory before exit.

## Minimal counterexample and cause

Qty1,fee/slippage0,initial10000; buy limit100,SL98,TP103;
entry candle O102/H103.5/L99.5/C100.5. Both paths below fit exactly that candle:

| Model/path | Entry-candle result | Interpretation |
|---|---|---|
| Current V2/V3, Python/Rust | Buy100 then sell103; flat,realized+3 | Slots process entry then exits against the whole range, without evidence that the high follows entry |
| V4 OHLC | Buy100;still open,entry-candle MTM+0.5,closed net0 | High103.5 occurred before entry; cannot reuse it for TP |
| V4 OLHC | Buy100 then sell103;closed net+3 | TP lies after entry in this declared scenario |

The short mirror gives the corresponding reversal of path outcomes. Parent
activation ensures logical membership, but V2/V3 still apply a whole-bar price
range after activation. OCO does not recover intrabar time. A per-fill NONE
ambiguity value is not proof of the joint entry/exit sequence. Smaller bars can
still be ambiguous; a chosen path is not a reconstruction of actual trades.

The attached adapter explicitly hardcodes V3. Its objectPython/objectRust/
numericRust/sparseRust variants reproduce this risk on the synthetic request.
Changing the core/native version alone does not migrate it. Numeric/sparse V4
is unsupported and still rejects; the qualified migration uses object callbacks
with explicit opening/closing clocks and a typed V4 path. It returns the full
audit result before an optional caller projection. Original ZIP,source and
historical reference outputs remain unchanged and private.

## Repairs and visibility

- Exported `UnorderedOHLCVWarning` before execution on configured legacy event
  models. `warnings.simplefilter("error", UnorderedOHLCVWarning)` lets callers
  refuse them before any account execution. Set the filter before constructing
  the endpoint/backend. Valid V4 emits no legacy warning.
- Added `ohlcv_execution_assumptions_v1` to event provenance and default full
  reports; default text output displays the assumption. It labels unresolved
  legacy sequences, declared modeled paths and market-entry bracket capability.
  It never claims observed intrabar order. Explicit legacy text reproduction
  remains available.
- Kept legacy matching unchanged for reproducibility. The execution correction
  is the existing chronological factory, selected explicitly. The private
  adapter example was actually exercised on eight long/short/path/backend cells.
  `profile="audit"` owns report_level/reactive_kernel_mode; the facade must not
  receive duplicate low-level overrides.

Four existing packaged files change only warning/provenance/reporting behavior;
one focused helper is added. All other658 existing package sources and all Rust
pins remain unchanged. The exact AST applicability receipt isolates the four
changed function bodies; numeric matching/accounting functions are unchanged.
No new engine, financial replay, native build, default router promotion or
private indicator implementation enters the package.

## Actual controls and outcome checks

548 current pure Python nodes and architecture PASS. The earlier899engine/
340bridge unit receipts are **scoped reuse on unchanged Rust pins**, not new
unit executions. Source tests deny native imports. Cold reductions reuse78
genuine original public returns without financial execution; the migrated
audit results are additionally checked from their saved returns.

| Cohort | Actual public financial calls | Purpose |
|---|---:|---|
| Primary static V3/V4 |24|2sides×2wirings×3contracts×2backends |
| Supplied caller and V4 price/stop-limit |36|16caller runtime/path cells and20limit/gap/slippage/trigger cells |
| Market-entry bracket |18|reference/compiledNumba/Rust,legacy/OHLC/OLHC,long/short |
| Explicit private object migration |8|2sides×2paths×2backends,actual SDK entry measured |
| Default legacy V2 |8|2sides×2wirings×2backends;unsafe sequence diagnosis |
| Installed core wheel |13|warning,provenance,score refusal,caller,price,Numba and path controls |
| Installed sdist-derived wheel |13|same named current installed roster |
| Total |**120/192**|tiny conformance calls,not independent strategy replications |

Full readback checks **188 retained fills and480 equity/position marks**, plus
fees and available net-outcome counts/PnL/win rates. Two score cells intentionally
omit fills; their financial paths pass, their missing fill audit is not invented.
Eight Numbarows entail16internal count/audit passes; both installed Numbarows
retain actual nopython signatures. Other native constructor/pass counts are not
instrumented and are not asserted to be zero. No optimizer/model fit or long
historical strategy replay was dispatched.

Limit tests verify buy fills never exceed the limit and sell fills never fall
below it under V4, including100bps adverse slippage and favorable gap handling.
Stop-limit tests distinguish a limit touched before trigger from a later eligible
touch; long/short and Python/Rust agree. Bracket tests enter at the eligible open
and validly take TP afterwards; that family has no limit-entry input. Its
market-entry proof cannot stand in for the supplied strategy's limit entry.

Audit outcomes must reconcile to recorded fills/costs. The supplied standard-
retention V4 adapter lacks the required automatic audit source and correctly
reports unavailable; legacy and score outputs also cannot acquire a complete
episode population from equity. Those are explicit negative authority checks.

## Preserved failures and actual-work corrections

Seven guarded FAIL receipts remain: first capture helper called nonexistent
summary after saving a complete public return; an invalid pure red fixture
omitted required initial capital; corrected red tests exposed absent legacy
warnings; a cold helper incorrectly expected audit outcomes from standard
retention; two private migration constructors rejected duplicate profile-owned
options; and the installed helper confused retention score with public profile
optimize. All originals,preimages,raw outputs and costs stay.

The first completed financial return was checked cold; it was not rerun. The
eleven completed wheel cells preceding its final helper failure were reused;
only the unstarted score cell executed in the successor. Two migration
constructor refusals and one installed profile refusal started **zero** SDK
simulations/accounts; their three original intended debits stay with explicit
corrections. Eight stubbed configuration preflights are separately labeled
zero-financial checks.120counts genuine public financial executions, not planned
debits, config stubs or evidence rereads. No tolerance or matcher rule was
weakened to turn a financial counterexample into PASS.

One additional host custody FAIL occurred before inventory/reads/deletion: the
seal helper pinned its own still-writing log. All financial/source/artifact pins
matched. Its original failure,source/publication before-images and costs remain;
the successor pins the complete seal log/receipt only after the command exits.
No completed account is replayed for this recovery.

## Exact local artifact pair and limits

Core1.2.1 wheel/sdist-derived wheel:
`581887a7ae046b6f16f42e87cb0432aa195c07a521c9da1c39b41a21d6f8d177`.
Sdist: `1e7ef4ef358d4cdb6c8624769af9d9a697c9195b8c3322a78d40cad793be97c3`.
Unchanged native0.4.4 wheel:
`496e22f3589a4e3d0fc9c940a10443b303b4885ee3f8d6da156295d4e9261fa9`;
actual loaded ELF:
`86ed2710ac65ccd7384db199e7c14809b839c4776d0a00c15f796c635a136a0f`.
All663package sources/RECORD/privacy and outside-checkout origins are checked.
Only actual local Linux x86_64 CPython3.12 is qualified. Changed warning/report
payloads legitimately change serialized report identities; old whole-output
claims are not blindly reissued. Financial paths in this roster are preserved.

Private evidence lives in
`.maturin/q121-16-8/attempt-002/tp-limit-matcher-audit-01`; its
`closure/final-validation.json` must bind this result and two complete protected
reads around host-owner-reviewed exactS/Xcleanup. Preserve original attachment,
private source/reference data,all FAILs and exact artifacts. Cleaned installed
targets need fresh exact installation before reuse.

The attachment does not include `ict_v13_data_snapshot.zip`. Its342historical
adjudications,18full strategy runs,lookahead cuts,Sharpe and false-TP percentages
are **not independently requalified here**. Its resolver can fall back on missing
finer data and interpolate crossed levels between prints; those assumptions do
not certify observed fills/queue/available size. Real-history acceptance needs
the original bars/trades,complete coverage and explicit unresolved-case policy.

V2/V3 remain unsafe for new intrabar-causality claims. V4 is qualified for the
declared scenarios, not arbitrary caller strategy or observed venue execution.
Whole16.7/16.8 and original181selected/3limits/126OPEN remain;16.6notreopened,
R05numericalINCONCLUSIVE. No CI/push/merge/tag/release/index upload,unrelated
arb/orderbook/FFI work or automatic endpoint promotion occurred.
