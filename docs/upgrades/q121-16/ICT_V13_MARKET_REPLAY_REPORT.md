# ICT V13 limit and TP market readback

Two BTCUSDT brackets show that V3 can record a take-profit before the position
exists. Two further brackets close correctly when the market reaches the target
after entry. The controls freeze an actual signal leg from the supplied ICT V13
source, use 0.01 BTC and charge the strategy's 0.04% fee per side. Times are UTC.
The cash results use simulated quote units.

| Binance candle (open UTC) | First TP before entry | First entry | First TP after entry | V3 candle net closed PnL | V4/V5 trade-order scenario |
|---|---|---|---|---:|---|
| spot 5m short, 2024-12-14 19:30 | 19:30:07.145 | 19:30:43.774 | — | +0.841413 | Open -0.01, closed PnL 0 |
| perp 15m short, 2024-12-12 20:30 | 20:30:00.138 | 20:37:45.633 | — | +5.296318 | Open -0.01, closed PnL 0 |
| spot 15m long, 2024-12-14 15:15 | — | 15:15:38.113 | 15:22:46.170 | +1.198216 | Closed +1.202818 |
| perp 15m short, 2024-12-10 15:30 | — | 15:32:44.562 | 15:39:45.862 | +5.109794 | Closed +5.113543 |

V4 and V5 preserve the declared sequence. On the 14 December spot short, the
OHLC path passes the entry first and exits at its modeled target. OLHC passes
TP first and leaves the position open at the chart close. The observed spot
trade sequence supports the latter result for this bracket. For the same
open result the executed-outcome report has zero closes and undefined win rate.
The futures short on 12 December also exposes a migration error. The unchanged
callback submitted independent reduce-only orders alongside the pending entry.
In V4 OHLC its TP was marketable at the opening price while the account was
flat. The matcher canceled that orphan TP, and the later decline could no
longer close the new short. The original complete Python return is retained.
Both backends reproduce this callback behavior. Binding the same absolute TP
and SL to the actual entry as parent/OCO children preserves the declared
bracket. On OHLC it now executes the later eligible TP. On OLHC it stays open.
See the [explicit protection migration](../../ohlcv_execution.md#own-the-tp-and-sl-when-migrating-a-callback).

The two post-entry controls have one close, net PnL after both execution fees,
and a 100% win rate for the single positive episode. Frozen V3 publishes no
executed-outcome win rate. Its observed fill rows and fee ledger reproduce the
historical matching assumption.

## Data and test scope

The supplied exports identify V3 next-open as the strategy caller's legacy
contract. The exact supplied presets on Binance December 2024 candles generated
the limit, stop and target control levels one chart bar before execution. Each
case's levels were checked again with the signal-generation prefix ending at
the selected candle. An independent reader scanned the whole affected candle
and compared its 1m and chart extrema and open/close to official candles. Spot
uses sorted contiguous aggregate IDs. Futures uses raw trade IDs in strictly
increasing order and matches each minute's trade count and base volume. One
futures `aggTrades` series had a source OHLC discrepancy and was discarded as a
chronology oracle. The official ZIP checksums identify the inputs. [Binance public market-data documentation](https://github.com/binance/binance-public-data).

The replay presents the trade prices needed to distinguish limit eligibility
before and after entry, using flat price points and configured gap-price
matching. It treats market prints as observations and the simulated user fills
as model outputs. Exchange queue priority, available size, order arrival
latency, actual strategy fills and market impact remain outside the proof.
The spot tape supplies market observations to the same linear matcher used by
the paired control. The tested static brackets keep SL beyond the observed range.
These selected cases are separate from the unavailable 342 historical case inputs.

Each exact package role (source, wheel and rebuilt sdist wheel) runs 56 public
static bracket calls across V3, V4 and V5 on Python and Rust. The supplied V3
object caller and its explicit V4 migration run 28 further calls on source, including four owned-bracket controls.
The preserved unowned migration result is a diagnosed failure of the caller's
protection assumption.
Cold readback checks 308 fills and 768 equity/position/fee marks with no
financial replay. Build and test scratch is empty. Two unused public ZIP copies
were removed and released 74,821,632 bytes including bytecode/metadata changes.
The ZIP identities, used source data and the rejected futures aggregate source
are retained. No CI, release or default promotion was performed.

General outcome, restore and native margin/partial/async/FX/hedge stay OPEN.
Nautilus keeps its separately qualified opt-in owned-stop scope. The older Rust
case with a missing boundary still lacks evidence.
