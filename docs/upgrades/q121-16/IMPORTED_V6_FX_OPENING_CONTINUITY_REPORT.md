# Imported V6 opening FX continuity

The previous installed build let a detached recorded V6 successor change a
predecessor's terminal foreign quote from 1 to 10 while keeping the same
economic and availability timestamps (27), revision (4) and age limit (100).
The same sealed predecessor, fill, native fee and final cash then gave
different reporting fees and scope opening equity under both isolated and
pooled cross margin.

| Result | Inherited quote at 1 | Changed opening quote at 10 on old build | Explicit later native observation at 2 |
| --- | ---: | ---: | ---: |
| Native exit fee (foreign units) | 1 | 1 | 1 |
| Reporting value of exit fee | 1 | 10 | 2 |
| Allocated fee across closed actions | 13 | 22 | 14 |
| Opening equity, scope 37–55 | 2364 | 2814 | 2364 |
| Closed net PnL | -27 | -27 | -27 |
| Closed actions and win rate | 2 and 50% | 2 and 50% | 2 and 50% |

The successor now checks the original committed quote value, economic and
availability times, revision and maximum age before opening the native
owner or restoring a checkpoint. The same check guards the V6 reporting
join and earlier links in a sealed chain. Multicurrency opens require the
predecessor's original FX source even with zero opening foreign cash.
An invalidated quote requires full-state durable restore so its invalidation
authority survives. A valid newly dispatched FX observation at 39 changes
the FX used by the exit at 40. The before-exit opening equity is 2359 at the
inherited quote and 2404 at the newer quote, after the order locks five of
the fifty foreign units at 38.

Original funding is 14. Alpha and Beta close at their corresponding
receipts (49 and 33), with net outcomes of 69 and -96. Native terminal
available balances are [1269, 0, 1104, 0]. The tests check that a changed
initial FX on append leaves the owner generation and checkpoint unchanged.

The source, wheel and wheel built from the source distribution each pass
186 maintained tests and 3319 strict source and reporting regressions.
Each cold role refuses eight changed-root reopens and four original
product violations, and restores four valid original checkpoints.
Processed checkpoints execute zero physical suffix fills. The native
archive is unchanged, with the previous 1035 Rust passes and 47 targeted
product passes. The previous Rust roster has 12 ignored tests.
Two development runs retain their failures. The corrected checks use the
original available-cash postings after the reservation and compare the
checkpoint before and after a failed append within the same restored owner.

General FX observation lineage across detached authorities, general
outcome/restore, native margin, partial liquidity, asynchronous action
authority and hedging remain open. Historical Rust cases without the
boundary retain their evidence status. Nautilus remains opt-in owned stop.
OHLC and OLHC remain declared price paths. Current custody verifies this
lane and retains the inherited global custody exceptions. CI, release,
push and default promotion were outside the run.

The bounded final cleanup inspected 172 host processes. It removed 6 empty scratch directories, leaving zero bytes in lane scratch. The observed free disk change was 24576 bytes.
