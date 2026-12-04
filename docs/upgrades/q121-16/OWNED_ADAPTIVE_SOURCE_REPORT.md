# Owned adaptive protection and conditional portfolio: source checkpoint

26 November 2026, Asia/Saigon. **SOURCE_VERIFIED / ARTIFACTS_NOT_BUILT**.
[Admission](OWNED_ADAPTIVE_COMPLETION_ADMISSION.md) and private
`adaptive-owned-02` retain exact requests, original returns, failures and costs.
This closes the named Python source implementation/test slice, not the six
broad workstreams or final installed/native acceptance. No CI/release/promotion.

## Implemented behavior

`OwnedProtectionV2` protects the actual strategy/symbol inventory on the existing
NETTING account. Dynamic MARKET/LIMIT/STOP_LIMIT entries and DCA safety fills
reprice percentage TP/SL from actual owner VWAP/quantity before the next price
frontier. Both bracket placeholders are predeclared; a disabled leg can later
be enabled by an explicit policy amendment. Partial TP retains SL protection;
by default it stops adding inventory. Stop arming retires pending entries even
when executable capacity is zero. Flat retirement cancels pending cycle orders
and refuses later placements in a closed group. New cycles need new group IDs.
Explicit adoption/reversal and optional refill-after-partial-TP are versioned.
Manual edits cannot silently remove protection. Ownership is strategy/symbol
netting, not independent hedging accounts or per-campaign segregated capital.

`CandleFillCapacityV1` is immutable exogenous scenario capacity shared by all
orders/symbols at each declared bar. It is **not future observed candle volume**.
Actual accepted quantity consumes it; rejected orders do not. GTC retains leaves,
IOC cancels leaves, FOK fills all or cancels. Quantity steps/minima and cumulative
execution VWAP/fees are explicit. The default full-eligible-quantity model stays
unchanged. Old exclusive `actual_fill_vwap_v1` refuses this partial profile.

The existing portfolio facade accepts explicit `PortfolioConditionalV1` on
Python V4. Close-observed unit/notional/equity-weight targets become next-open
intents. Desired units freeze at first eligible actual price/NAV; residuals use
actual owner inventory. New targets cancel old entry leaves, standing protection
settles at open, then targets are admitted in input symbol order using actual
fees/margin. Limit references freeze at their first eligible point. Re-entry is
explicitly on target change or every bar. Full OHLCV frames/calendar are required.
No separate or hypothetical account computes target sizing. Unsupported native,
allocation transforms, mixed inputs and missing range clocks refuse explicitly.

## Bugs found and fixed

1. Quantity rounding rebuilt OrderCommand and erased strategy ownership,
   actual-fill protection and cycle flags. Dataclass replacement preserves them.
2. Prepared compatibility callbacks bypassed bracket lowering. The matcher
   safely refused the unprotected entry; shared idempotent lowering now runs
   before reactive scheduling. The original failed partial-owner had zero fills.
3. Old TP at open could retire a newly registered portfolio target with the old
   cycle. Target ingress now supersedes entry leaves, settles existing protection,
   then registers a new cycle. The retained failed return has NAV1010; the corrected
   reversal has four literal fills and NAV1013.3.
4. Disabled SL placeholders and old four-slot chronology pickles needed explicit
   preservation. Both are covered; enabling a leg requires an actual amendment.
5. Partial cancel reports now retain canceled leaves and clear executable leaves
   once. Target reports distinguish typed target values/resolved units from a
   compiler placeholder. This final retention-only adjustment has pure controls;
   original returns are preserved with their original projection, not rewritten.

The first red pure gate is retained (5 failures), as are the two real public
behavior failures and the score-fixture spelling error before account execution.
The reversal fixture's initial combined -2 expectation also contradicted the
declared standing-order priority; its corrected successor records old TP -1,
new short -1 separately. Failures and prospective successors are all retained.

## Evidence and current limits

- 1146 affected pure controls, architecture and named documentation links PASS;
  no native/account execution inside that gate.
- 43 public invocations:40 accepted complete accounts (25 owned/adaptive,
  15 portfolio), one retained complete failed behavior, one partial callback
  failure and one pre-account fixture failure. No completed account replay.
- Literal Fraction fill/fee/funding/cash/NAV checks cover both OHLC/OLHC paths,
  long/short, partial entries/safety/TP/SL, FOK/IOC, zero capacity, lot steps,
  margin rejection, multiple owners/symbols, adoption, amendments and reversal.
- Original returns read cold with simulate/backtest disabled:40 accepted plus
  the failed complete return reconcile; the12 prior inventory originals remain
  valid. Future mutations preserve earlier paths; audit/score equity agree.
- Closed-account episodes/counts/wins/net costs are checked from committed fill
  authority against independent literal episodes. Score outcomes remain unavailable.
  Native closed-action authority and per-strategy episode statistics are not
  inferred from owner PnL or equity. Carry/correction/async controls keep their
  earlier named scope; this is not an extension of their authority.
- Exact wheel/sdist/installed consumers and Rust/Nautilus policies remain pending.
  Earlier artifacts do not contain these source changes. Legacy V2/V3/DCA range
  contracts remain historical, with explicit ordered migration still required.

The last account invocation's source generation is SHA-reconstructed exactly for
the three later retention/capability-only module changes. These are reconstructed
content bytes, not claimed original filesystem stat preimages. Account cash,
margin, fills, positions and costs are unchanged by the final projection fixes;
accepted earlier prefixes retain their named conditional-branch applicability.

## Explicit portfolio selection

Given complete aligned symbol frames in `data` and a target DataFrame `targets`
whose timestamps name observed closes:

```python
from quantbt import QuantBTEndpoint
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.owned_protection import OwnedProtectionV2
from quantbt.core.portfolio_conditional import PortfolioConditionalV1

clock = ChronologicalOHLCV1(opening_ns=opening_timestamps_ns, path="OHLC")
policy = PortfolioConditionalV1(
    chronology=clock,
    protection=OwnedProtectionV2(.03, .05, adopt_inventory=True, allow_reversal=True),
    basis="units", reentry="on_target_change", limit_offset_pct=None,
)
endpoint = QuantBTEndpoint.portfolio(
    backend="native_event", native_backend="python", portfolio_execution=policy,
    initial_capital=1000., leverage=10., fee_rate=.001, use_funding=False,
)
result = endpoint.simulate(data=data, positions=targets, symbols=list(targets.columns))
```

The `conditional_execution_v1` attrs on `portfolio_capability_matrix()` identify
this explicit contract. Existing close-target rows retain their own timing and
do not gain conditional execution merely by supplying allocation weights.

Host two-read custody and exact inactive scratch retirement must pass before
the coherent source commit. Resource claims come from that receipt, not this
document. Broader backend/composition/final gates remain OPEN.
