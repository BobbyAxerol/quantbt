# Nautilus owned execution: source checkpoint

26November2026, Asia/Saigon. **SOURCE_VERIFIED / ARTIFACTS_NOT_BUILT**.
[Admission](OWNED_NAUTILUS_COMPLETION_ADMISSION.md) follows615411a. Private
`nautilus-owned-03` retains requests, dependency pins, source generations,
original returns, errors and costs. All six broad groups remain OPEN.
No CI/release/default promotion, private strategy or optimizer replay.

## Contract and actual owner

Explicit `NautilusCandleExecutionV1` routes orders/DCA to the existing
Nautilus1.230.0 NETTING/MARGIN owner. Other optional versions refuse pre-owner.
`OwnedProtectionV2` derives native TP/SL from actual strategy VWAP/quantity,
retires safety/cycle orders and isolates owner reductions and parent/OCO scope.
Shared lots/outcome journals observe that one account, without another matcher
or cash/equity ledger. Policy amendments, adoption and reversal are explicit.

The OHLC/OLHC feed has four discrete quote vertices with gaps, zero quoted
spread and native tick/lot/fee rules. Eight predeclared identical-quote pulses
per vertex are the default;2–64 is bounded and every pulse enters the vertex
forecast. Commands enter on the first open pulse, marks on the final close.
An eligible order remaining at a final pulse causes a captured failure.
Native bid-before-ask snapshot ordering is explicit; repricing cancels with
actual ACK then replaces and loses old priority. No interpolation, observed
ticks, venue queue calibration or future observed volume is claimed.

Native1.230 skips general margin risk checking. A predeclared `price_ceiling`
and conservative lifetime loss/fees/native margin financing are mandatory.
Future prices do not choose the capital requirement. Outside the envelope,
execution refuses before creating an account. General margin/liquidation,
async and partial-capacity products are unqualified. Generic native-bar routes
keep their historical timing; selecting the backend does not select this model.

## Repairs and evidence

- Actual `OrderFilled` facts replace cumulative per-order reporting. Intrabar
  executions map to their first following close while retaining actual ns and
  native raw reports. Generic signal/order facades also use the execution tape.
- Crossed SL amendments now cancel/replace and execute through the native owner.
  Repricing also repairs native stale price ordering. Settlement pulses address
  native maker-price rewinds that otherwise skip another eligible TP.
- Native blanket reduce resizing is disabled. Actual owner leaves clamp submits
  and amendments; every fill retires/shrinks stale pending owner reductions.
  Quantity amendments enter the full-quote forecast.
- Native GTD checks follow matching. Exact native-clock cancellation now requires
  actual ACK before later quotes (`GTD_CANCEL_ACK`); equal-quote deadlines refuse
  pre-owner. No fabricated native `OrderExpired` is reported.
- Instrument-lattice normalization closes .1+.2-.3 correctly. That completed
  original was corrected cold with fills/positions/costs/NAV unchanged, no replay.
- Native8-decimal money exposed a1e-8USDT difference. Actual Decimal wallets
  before/after fills plus commission provide gross. Each gross/mark is checked
  independently within half a currency unit plus floating ULPs. Global NAV
  checks stay strict; account-owner quantization adjustments never absorb an
  arbitrary NAV residual. Outcomes use actual native money, not equity signs.
- STOPPING suppresses callbacks despite real cached cancel events. Only the
  actual `OrderCanceled` can supply the ACK. Cleanup attempts reset/dispose,
  retaining original errors/prefixes or completed returns and cleanup errors.
- Accepted parent revision holds deferred children across old cancellation.
  Triggered stop-limit repricing preserves its committed trigger as a limit;
  rearming needs explicit REPLACE.

1176 affected pure controls PASS.48 public invocations comprise45 actual native
accounts and3preflight refusals:43 complete returns and2partial failures.
40 complete originals pass their oracles; one separate cold lattice projection
brings accepted originals/projections to41. Three original complete failures
remain failures, including the one supplying that cold-only correction.

Coverage includes long/short paths, same-quote safety/SL, two safety levels,
multiple owners/TPs, stop-limit chronology/amendment, parent revision, policy,
cancel/replace, owner amendments, IOC/FOK, GTD, lot/money, repeated cycles,
future mutation and audit/score.14 owned-profile plus2generic reporting accounts
have current financial-branch applicability.25 earlier accepted owned controls
retain their original generations; cold PASS does not relabel them current.
Generic flat round trips certify reporting/native wallets, not TP chronology
or closed-outcome authority. Score/action authority remains unavailable as scoped.

The first crossed-stop failure has **NOT_CAPTURED** prefix because cleanup
masked it; original entry/log/error/cost remain. The later money failure retains
four actual fills/native reports and four completed marks. Nothing was invented.
Earlier1173/1174/1175 gates retain logs/source seals/costs; their shared XML pathname
was superseded, so only final1176 XML is the authoritative final roster. No
financial return was overwritten. The zero-account duplicate-name refusal stays.

Cold readback covers41 accepted native originals/projections, failures/prefixes
and53 inherited Python originals with execution disabled. Exact source/cold/
custody receipts govern exit. Rust, legacy repair/migration, the flagged Python
fractional-quantity audit, current wheel/sdist/installed consumers and final
composition remain pending.181/3/126,16.6closed,16.7/16.8OPEN,R05INCONCLUSIVE stay.

## Explicit selection

```python
from quantbt import QuantBTEndpoint
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.nautilus_candle import NautilusCandleExecutionV1

profile = NautilusCandleExecutionV1(
    ChronologicalOHLCV1(opening_ns=opening_timestamps_ns, path="OLHC"),
    quote_size=1000., price_ceiling=250., settlement_pulses=8,
)
endpoint = QuantBTEndpoint.orders(
    backend="nautilus", execution_contract=profile, initial_capital=2000.,
    leverage=10., use_funding=False, slippage_bps=0., report_level="audit",
)
result = endpoint.simulate(data=frames, symbols=list(frames), order_commands=commands)
```

Use aligned OHLCV/UTC closes, typed strategy owners/protection and prices within
the declared ceiling. Discover the profile through `nautilus_support_matrix()`.

The final two current-source controls exercise jointBTC/ETH ordering, distinct native fees, per-symbol wallet/MTM and two closed episodes. Long/long ends2008.8402; long/short ends2008.8426 from2000. Both actual version-gated accounts pass.
