# Nautilus committed execution facts and owned candle cycles

26November2026Asia/Saigon. Parent615411a/adaptive-owned-02 has1146pure,
40accepted new source accounts plus12prior originals and full two-read custody.
Its source remains unbuilt; all six broad workstreams remain OPEN. Keep every
prior failure/cost/return/artifact. No CI/release/promotion, optimizer/private
strategy replay, arb/book/unrelated FFI work. This is a new finite backend lane,
not a reset of source, runtime or failed invocation history.

## Contracts before implementation/accounts

1. Record actual Nautilus OrderFilled events as a bounded immutable execution
   tape: event/trade/order IDs, actual timestamp, signed last quantity, actual
   last price, commission currency/value and requested owner/group. A final
   per-order cumulative report is not a substitute for individual executions.
   Repair reporting that ignores timestamps between close labels or shifts
   earlier partial fills to the final order timestamp. Preserve raw native
   reports/events and compare native wallet/position/NAV where available.
2. Add explicit `NautilusCandleExecutionV1` to the existing Nautilus adapter,
   structured-DCA/order facade and typed shared policy/lot observer. The actual
   Nautilus matcher/account remains the owner. A modeled four-vertex quote feed
   has declared opening/closing clocks, explicit OHLC/OLHC order, zero spread
   and predeclared full-eligible quantity. Intermediate vertices are discrete
   quote moves, including gaps; this is not Python V4 linear interpolation,
   observed ticks, queue liquidity or that candle's future observed volume.
   Instrument tick/lot rounding and native maker/taker fees are explicit.
3. The profile selects zero-latency synchronous command processing via the
   actual engine (`use_message_queue=False`), so actual fill callbacks resize
   owned TP/SL and retire pending safety/cycle orders before later matching.
   Parent-first activation, actual owner VWAP/quantity, owner-only reduction,
   opposite-entry netting, partial-state handling and cancel/modify completion
   need literal controls. A cancel request alone never becomes an ACK. Capture
   cancellations/rejections/errors; no swallowed exception. Unsupported async,
   partial-capacity/venue products or other compositions refuse explicitly.
4. Use the shared committed-fact outcome observer only after actual engine
   fills/native position marks/costs reconcile. Per-strategy PnL is not an
   authoritative action roster. Missing action, carry or async authority stays
   unavailable. On engine/callback errors retain actual prefix facts/reports
   before reset/dispose, without financial replay.

The installed optional engine was located read-only in the workspace dependency
environment. Seal its actual version/origins/native files before account use.
No dependency installation, native producer or new wheel is admitted here.
Public financial calls remain **NOT_ADMITTED** until exact new requests,
literal oracles and source/dependency roster are frozen. No finance in pytest.

## First actual-owner pilot, prospectively admitted

One named `flat-entry-manual-exit` request is frozen before invocation in
`nautilus-owned-03/public-roster.json`. Five hourly UTC close labels begin
2026-01-01 06:00; all OHLC vertices100, arbitrary input volume unused. BTCUSDT
USDT linear test instrument, actual installed1.230.0 maker.0002/taker.00018,
tick.1/lot.001, capital1000/leverage10. Entry+1 at effective bar1 with strategy
alpha/group cycle and OwnedProtectionV2(.03,.05); manual owner-only MARKET
reduce-1 at bar3. Literal fills1@100 and-1@100, each native taker fee.018;
NAV[1000,999.982,999.982,999.964,999.964], positions[0,1,1,0,0], fees
[0,.018,0,.018,0]. Both protective native orders must have actual cancel ACKs;
one closed losing account episode/net-.036, no inferred closed action.
Quote stops explicitly use native BID_ASK triggers at equal bid/ask vertices.
The account is saved in full before its oracle, per-call120s/1GiB RSS,
cumulative runtime900s and physical cap64 including failures unchanged.
Other conditional/ownership cases remain NOT_ADMITTED until the pilot and
literal successor roster are assessed. No successful account replay is admitted.

## Native margin discovery and prospective applicability successor

The first pilot completed with its exact original two fills/native fees/NAV/
cancel ACKs and cold readback. Its complete return is retained unchanged.
Inspection of installed1.230.0 `risk/engine.pyx` shows margin accounts return
True before risk controls (upstream TODO). General margin/liquidation is **not
certified**. A current profile must therefore declare `price_ceiling` before
execution and pass a conservative fully financed scenario envelope. Capital
requirements use only declared ceiling, command quantity bounds, native margin
primitives, worst fees/lifetime loss and currency rounding reserve; future
OHLC prices do not choose the requirement. Market/order quotes outside the
declared domain or capital below this bound refuse before account creation.
This is a bounded safe contract, not a repair or PASS of general native margin.
The old pilot remains an original-engine smoke/accounting proof under its old
request, not proof of current input admission. New conditional controls must
explicitly freeze price_ceiling=250 and their risk-bound expectations. No pilot
account replay merely to refresh metadata. Broader margin/compositions remain
OPEN even if the bounded cycle controls pass.

## Conditional/ownership matrix admission

27 new requests in `grid-roster.json` are frozen prospectively, cap64 physical
intents including the one completed historical pilot and all failures. Native
maker.0002/taker.00018, tick.1/lot.001/USDT8dp, capital1000/leverage10 except
the explicit capital1/leverage1 pre-owner envelope-refusal control. Declared
price_ceiling250 remains fixed under future mutations70/210. Each full raw
return/prefix<=4MiB is saved before oracle. Runtime900s/per-call120s/RSS1GiB,
retained160MiB/scratch64MiB/publication8MiB and all earlier debits stay unchanged.

Exact roster covers long/short OHLC/OLHC DCA, TP/safety retirement, gap SL,
bid-before-ask simultaneous safety/SL, stop-limit/limit after earlier high,
owner-only reduction, opposing netting, same-owner reversal, typed amendments,
protected cancel refusal, scoped cancel-all, unfilled parent cancellation,
GTD expiry, fractional lots, repeated cycles/closed-group refusal, future prefix
and audit/score. Source inspection fixes maker fills at resting limit, gap
stop-market at current quote, and marketable stops executed immediately via
native reject_stop_orders=False. This is explicitly the discrete native model.

Two final literal money controls include a partially closed3-unit position with
99+1/3 physical basis. Independent USDT8dp quantization predicts native gross
increments2.66666667/3.66666667 and terminal unrealized.66666667; finalNAV
1006.90946001 after fees.09054. A final remaining-unit exit100 yieldsNAV
1006.89146001 after fees.10854. These are prospective RED accounting controls
if current owner/episode observers discard native rounding. Preserve any actual
prefix/failure; do not loosen reconciliation tolerances to manufacture PASS.
Only named applicability successors may continue a failed account; completed
accounts are never replayed for receipt refresh. Native dynamic margin,
liquidation/async/partial-capacity and broader installed composition remain OPEN.

## Bounded resources and exit

Private lane `nautilus-owned-03`. Genuine SHA/stat/tar preimages of all Python
source, q12116 tests and exact edited documents were captured before edits.
One worker/numeric thread. Source/cold512MiB RSS, dependency/actual engine1GiB;
RAMavailable1GiB and5GiB disk reserve plus remaining whole232MiB forecast.
Retained160MiB (event/native raw returns capped4MiB each, preimages and logs),
scratch64MiB, publication8MiB. Source1800s includes210s preparation/480s custody;
each command<=600s; actual-engine runtime cumulative900s, per account120s.
Finite stop26November14:30Asia/Saigon (07:30UTC). Source/build/runtime failures
remain charged to this lane and the accumulated program history.

Only disposable roots: `.maturin/q121-16-8/attempt-002/nautilus-owned-03/scratch`
and `/tmp/quantbt-q121-nautilus-owned-03`. All source, private data/alphas,
original/failed outputs, exact old artifacts, active environments/offline deps
and protected Codex archive remain. Host PID/FD/maps, exact ignored inactive
inventory, two full inherited SHA reads and genuine source/document transition
reconciliation precede deletion/commit. Report actual byte/inode delta and
scratch0; no global cache, Docker/service/volume/history cleanup in this lane.

Remaining Rust producer, legacy numerical migration and current installed/final
composition are separately bounded next work. This admission is not a PASS.
