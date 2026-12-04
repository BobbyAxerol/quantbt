# Packet B - Native TA Bridge Capability Proposal

**Status: OWNER_APPROVED_SOURCE_CONTRACT / NATIVE_QUALIFICATION_PENDING.**
The owner separately approved grid, modeled timing and the USD/index-point
instrument on2026-11-14. This is not build, pilot or phase-exit authority.

## Why The Existing Callback Is Insufficient

Financial order commands are place/cancel/amend, with point-priced native
opportunities. Brackets use absolute prices/fixed-lot templates and at most64
initial tasks. No callback operation attaches fill-relative protection to an
independently filled entry. A full intrabar session owns a separate account.
Neither facility can be combined by replaying fills or adding equity curves.

Range observations also differ from point events: completed high/low can choose
a conservative bar outcome, but cannot prove the crossing time within that
bar. Creating O/H/L/C events would invent a path; scheduling the resulting
execution behind the current financial frontier would be a backdated fill.

## Recommended Shared-Owner Extension

One persistent, opt-in, versioned bar controller inside the existing financial
session, not a second ledger or one pre-registered bracket per possible trade.
Keep alpha indicators/parameter schedules in Python. Register immutable bars,
signal intents, source revisions and distinct open/range availability clocks.
Use the existing matcher/risk/fees/reservations/financial commit authority.

Proposed timing: previous-close intent acts at the next permitted open;
reversal closes actual exposure before opposite entry. Range exits are resolved
only when the range is available, using the original conservative stop-first
selection and gap prices, and committed at that frontier, never backdated.
Funding/valuation/risk events keep their existing session ordering. Consequently
inventory remains open until the committed range exit; funding/collateral and
interaction with carry can differ from the original standalone bar engine.
This is **owner-approved modeled timing**, not exact original economics.
Hourly range publication is end+1ms, next opening reference/action start+2ms;
the previous signal can be known at start+1ms. Funding at the exact boundary
runs before these executions. Zero modeled order latencies allow range commits
before the next open; native must still retain partial/residual commitments.

Keep entry protection fill-relative using the approved exact grid helper.
Do not create a mutable Python account, feed requested fills back as truth,
relax the financial-WFO unsupported-algorithm guard or promote a public default.
An engine-level pure hit-selector can be shared with the old intrabar kernel;
`quantbt-execution` already depends on `quantbt-engine`, so avoid the reverse
dependency. Reusing that selector is not reusing the standalone account.

## Units Must Be Explicit

The historical recipe labels account capital USD while using an ETHUSDT tape.
Its original nominal-price convention must not become an observed ETH/USD
quote claim. Before native admission, name the TA instrument's price-index,
settlement currency and multiplier explicitly. The owner chose the modeled
USD-per-index-point instrument, multiplier1. An FX-converted price variant
would be different economics and is not selected. Do not assume USD=USDT, rewrite
historical receipts or mix those two price conventions.

## Expected Traces Before Qualification

| Control | Required behavior |
| --- | --- |
| Actual-fill gap | Signal close100, distance0.1, actual next-open entry110 gives raw SL99/TP132, not90/120. |
| Partial entry |20lots at2000 and30 at1999 imply50actual lots, VWAP1999.4 and actual notional99.97; protection covers actual fills only. |
| Grid projection |For that long VWAP and distance0.03, SL1939.42/TP2119.37; retain raw1939.418/2119.364 and rounding errors. |
| Dual touch |Long SL90/TP120 with O125/H130/L85/C125 chooses STOP90 despite opening above TP, matching the original conservative resolver. |
| Stop gap |Long SL90, open80 closes at80; short SL110, open120 closes at120 under zero slippage. |
| Reversal partial |Close request50, actual close20 leaves30; do not open the opposite side until actual flat. |
| Shared capital |USD receivable/unpaid conversion is not available cash; native can reject entry without hidden top-up. |
| Ownership |TA derivative does not create carry spot backing; commands/tasks/orders are disjoint, account/risk/liquidity remain common. |
| Outstanding commitments |Working/cancel-pending protection remains committed; no double close, oversell or erased residual. |
| Source clock |Future range/FX/parameters cannot alter earlier decisions; stale FX has explicit invalid/reject evidence, not zero/peg. |
| Terminal |Keep open position/reservations/debt/claims in the result; no implicit flatten. |

The current completed-bar golden tests only hit selection and input rounding.
It is not evidence for these unexecuted native lifecycle traces. Quantization
versus original float and modeled-timing versus original clock need separate
controls, not a combined unexplained difference.

## Subsequent Admission

After the timing/product-unit contract is agreed, implement the focused native
controller/typed transport/capability guard and source tests. Rust compile,
one candidate build/exact-wheel checks and tiny native accounting/prefix/
retention/ownership controls need a separately reviewed resource/output grant.
Only after those gates pass, forecast and admit the five frozen long requests.
No optimizer or already-completed account needs to be rerun for this design.
