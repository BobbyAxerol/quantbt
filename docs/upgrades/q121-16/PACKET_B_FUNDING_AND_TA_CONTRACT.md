# Packet B - USD Funding And TA Bridge Contract

## Approved Funding Amendment

Owner approved this source contract after F0/F1, before any joint outcome:
one native account opens with20,000USDT and zeroUSD. No external capital flow,
USD credit line, hidden peg or independent policy wallet. Five unique requests
remain; Preplace10 aliases Pnew10, not another replicate.

| Case | USDT converted once | Carry entry cap, USDT | TA entry cap, USD |
| --- | ---: | ---: | ---: |
| P0 | 0 | 2,000 | 0 |
| Pcash5 | 1,000 | 1,900 | 0 |
| Pnew5 | 1,000 | 1,900 | 100 |
| Pcash10 | 2,000 | 1,800 | 0 |
| Pnew10 | 2,000 | 1,800 | 200 |

This is an explicit **matched-USD-reserve amendment** to the old proposal,
not a retroactive description of old N03 results. Cash/new arms have identical
conversion terms. Currency allocation versus P0 must be reported separately;
neither the control change nor lower TA entry size is called original
standalone same-economics. Signals/protection must remain matched under the
subsequently accepted TA execution profile.

Use one opening quote available by opening, valid through the conversion,
explicit USD/USDT direction/source revision and native currency quantum1e-8.
The modeled quote uses qualified reference prices, fee0, request at opening+2ms,
accept+3ms, payment+4ms, expiry+1second, minimum one input count and finite
capacity equal to the reserve. These are **modeled terms**, not evidence of a
real FX venue, observed settlement or free real-world conversion.

Existing native `redeem_request` locks USDT, `redeem_accept` consumes accepted
input and creates a USD receivable, `redeem_payment` makes only the paid USD
available. Pending claims are not spendable. Unaccepted locked input remains
owned until an explicit cancel; no terminal flatten, debt deletion or hidden
top-up. Reusing a new request ID cannot recreate exhausted source capacity.
Native carry/account code, not Python, owns all actual balances and postings.
Input builders may supply declared amounts using the existing independent
exact-quantum fixture equation; native execution must validate them separately.

## Coordinator And Approved TA Grid Variant

Use distinct instrument/command/task IDs for TA and carry, deterministic
priority, own actual-fill inventory and working/cancel-pending commitments.
Carry must not count TA inventory as spot backing. Native account remains the
only matcher, reservation, risk and PnL authority. Financial WFO's unsupported
algorithm/package guard stays intact; this is a separate APF replay.

TA's original intrabar authority computes actual-fill-relative ATR protection,
next-open entry, stop-first ambiguity, gap behavior and reversals with no
terminal flatten. Its quantities/prices are not forced onto a grid, whereas
the native financial owner uses integer lots/ticks. An existing absolute-price
generic bracket therefore does not establish parity.

**Owner choice approved (2026-11-14):** opt-in research grid variant, not exact
same-economics or a default change. Profile `packet_b_ta_grid_v1` fixes .01 USD
price ticks and .001 ETH lots. Entry lots floor the declared 100/200 USD
notional cap (fees remain separate). Stop rounds toward actual entry; TP rounds
away from entry. Long uses ceil for both levels, short floor for both. Errors
are retained as exact rationals, less than one tick per level. Actual partial
fill VWAP can remain rational; requested price/quantity is not a filled entry.
Nonpositive, collapsed or unrepresentable levels reject; source OHLC off-grid
reject rather than snap. No hidden source-price rounding or inferred peg.

The completed-bar helper is an independent golden, not a callback that sees
future high/low or supplies fill facts. Grid approval does not authorize a
different synthetic OHLC path. The existing absolute-price bracket still does
not implement actual-fill-relative native TA protection; source capability
and shared-account timing must be resolved before native admission. There is
no authority yet for a new native build or financial pilot in this continuation.

Once that choice is recorded: finish source/expected traces for TA long/short,
next-open/gaps/dual-touch/reversal/partial fills/rounding/terminal exposure;
carry actual-fill/unwind and USD-shortfall controls; prefix rights, received
facts and full output custody. Admit a tiny exact-artifact pilot before
forecasting/freezing five long shared accounts. Remaining presets use retained
data without rerunning completed engines or metrics.
