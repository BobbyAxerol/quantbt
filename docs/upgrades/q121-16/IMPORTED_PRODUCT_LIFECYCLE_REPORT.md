# Native V6 imported product trading boundaries

The incumbent V6 history accepted a later independent owner that omitted the
settled linear future's lifecycle profile. Instrument 0 last traded before
15 and expired at 16. The later owner recorded an opening buy at 37 and a
reducing sale at 40 under the same instrument ID. The joined outcome added 9
to net PnL and 1 to fees. Repeating the run with the original product declared
caused native to refuse the entry before the position or fee posted. The
earlier spot collateral purchase remains in that stopped ledger.

The V6 history joins each original native product profile and each closed
account/instrument key across all contiguous owners. It refuses a fill after
its trading cutoff or for a previously closed account/instrument pair. A
successor with a changed definition for that instrument is invalid. A fill
under an inherited, still-live instrument requires the same local product
profile. Missing live lifecycle authority requires full-state restore.

| Evidence | Isolated and pooled cross outcome |
| --- | --- |
| Original settled expiry | Two closed actions, net PnL 39, fees 2, win rate 50% |
| Incumbent joined the same expired instrument | Net PnL 48 and fees 3, retained as erroneous evidence |
| Current join with the expired instrument | Invalid native product trading boundary |
| Current join with a distinct live instrument | Two closed actions, net PnL 48, fees 3, win rate 50% |

An intermediate owner without the original product profile does not erase
the cutoff. The audit preserves the two original independent books and each
actual control. The post-execution V6 history refuses the false merged
outcome. Providing the original profile to the trading owner enforces the
boundary before native posting. General live imported state, package
settlement, hedge and venue execution remain OPEN. CI and release await approval.

Source, wheel and the wheel rebuilt from sdist each pass 115
native integration and 3,319 strict checks. The native archive
keeps the preceding 1,035-test Rust evidence. Local build and test
scratch was reclaimed.
