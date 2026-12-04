# Joint Tape - Causal Source And Distance Representation

Prospective source implementation under the continuing16.6authorization;
no pilot or long outcomes opened. Keep the four-invocation preparation roster,
five730-day accounts, one native owner, existing recipe params and all receipts.

## Signal And Bar Clocks

The retained financial frame labels each original candle by its closing hour.
P-TA intent at labelTuses the candle endingT; in the new controller it acts at
the physical next openT+2ms, after signal availabilityT+1ms. Do not shift that
close-labelled intent again. OHLC for the new bar[T,T+1h)is supplied separately
only in the range event availableT+1h+1ms, never to the entry event.

The account opens at midnight with first action01:00. Configure follows finite
USDconversion payment at opening+4ms. Hourly controller bars remain continuous
after first action. At a later monthly boundary00:00, the old policy has ended
and the new one first acts01:00: emit a neutral entry intent at00:00, retaining
actual position/protection. No account/controller reset or backdated new params.

Closing remains midnight valuation-only. Exclude a last range arriving closing
+1ms; preserve its bar as the terminal open-without-range. Native TA valuation
uses its latest actually available mark, not a fabricated final close. Carry's
existing declared clocks remain unchanged and are reported separately.

## Exact Source Prices And Distance Grid

Keep original CSV decimal OHLC spellings for tick checks; never snap observed
OHLC to a grid. The original public generator remains the signal authority.
Transport requires an int64 numerator and denominator, while shortest decimal
spellings of binary ATR ratios can require denominators above int64. Therefore
declare a fixed1e-16distance grid, half-even from the original binary value's
shortest round-trip decimal spelling. Use denominator10^16and reduce the exact
rational; fail on nonpositive/unrepresentable result, never clip.

Record every active signal's original/transport distance and error. Absolute
decimal distance error is at most0.5e-16; that is not proof final protective ticks
always agree at rounding boundaries. Quantization, modeled range timing and
USD/index-point denomination remain separate differences from original TA.
No exact-same-economics or speedup claim follows from this opt-in research tape.

## FX And Initial State

Only qualified F1 reference points are used. Conversion consumes declared
USD/USDT reference; native risk needs reciprocalUSDT/USD through the existing
explicit binary FinancialPrice boundary. Carry-event decimal reference uses
that binary value's shortest round-trip spelling, with source/age unchanged and
binary error separately reportable. It is not a peg or executable venue quote.

Initial TA mark is an already available prior candle, not the unclosed opening
candle. Keep source gaps and missing/stale masks. No hidden cash, debt, terminal
flattening or source-clock refresh. Source tests cover month boundaries, final
range exclusion, future mutation, distance ties/errors and source off-grid prices.
