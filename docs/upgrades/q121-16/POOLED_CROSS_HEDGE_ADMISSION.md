# Native cross margin with separate strategy inventories

The existing native financial orders endpoint admits an explicit gross collateral
pool through `CrossMarginRiskProfileV1` and committed-price V2. Each strategy
uses its own physical account ID. A pool ID binds the risk aggregation. Native
positions, actual fills, cash, reservations and cost attribution retain their
physical owner. Each native currency debit must still be funded in the
account that incurs it.

The isolated reference and pooled candidate use the same prices, timestamps,
opportunities and scheduled orders. A has 90, B has 410. At price 100, A buys
two lots and B sells three. The configured initial and maintenance margin rates
are 50% and 25%. Test both modes before and after the exit at 70.

| Control | Independent expected result |
|---|---|
| Isolated, opening scope | A stays flat with 90. B is short three with cash 409. |
| Isolated, terminal scope | B earns gross 90 and pays two units of fees. Cash ends at A 90, B 498. |
| Shared collateral, opening scope | A holds +2 and B holds −3. Gross exposure is 500, initial margin is 250 and maintenance margin is 125. Total collateral is 498 after two native fees. |
| Shared collateral, terminal scope | A earns gross −60 and net −62. B earns gross +90 and net +88. Their two closed actions have net +26 and win rate 50%. |
| Shared collateral, insufficient capital | With 225 opening capital A can enter. B's concurrent proposed exposure would require 250, so its order is refused. |
| Fresh process restore and suffix | Restore both owners and 1 MiB of caller bytes from the original prefix. The suffix adds two actual fills. Each retains its original fee, PnL and action membership. |

Run exact source, wheel and wheel rebuilt from sdist with the new native
candidate. Seal literals and input requests before account execution. Preserve
the isolated reference original whose first audit reader exceeded its page
bound, and check its correct book cold. Preserve failed build or readback
attempts and publish only evidence for the active artifact pair.

One numeric worker, 256 MiB retained, 1,152 MiB scratch and 5 GiB available
beyond the admitted peak. Native RSS limit 2 GiB and 600 seconds per
command. The isolated reference, native wheel, core wheel/sdist and original
books remain available after review. The disposable root is the exact inactive
scratch under `pooled-cross-hedge-37`.

General liquidation and cross-currency settlement facilities still require
their own native execution laws. The account matcher and risk model do not
imply arbitrary exchange cross margin or arbitrary same-account hedge slots.
Legacy V2/V3, missing Rust boundaries, opt-in Nautilus owned stop and declared
OHLC/OLHC retain their scoped dispositions. No CI, release, push, default
promotion or main arbitrage/orderbook/FFI work.
