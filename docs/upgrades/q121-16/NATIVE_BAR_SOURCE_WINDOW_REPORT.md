# Native V4 and V5 callback streams in source windows

28 November 2026 UTC. [Admission](NATIVE_BAR_SOURCE_WINDOW_ADMISSION.md),
[machine result](native_bar_source_window_result.json) and
[general requirements](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

The prior windowed callback could execute on fixed inputs. Its input stream
refused a nonzero source start and its completed-outcome report was
unavailable. Two original fixed books show identical net accounting with
flat or hostile price and funding inputs outside the window. Their original
report status is preserved.

The existing callback owner accepts an explicit bar input policy at
construction. Its streaming configuration uses the native prepared window.
The callback, retained fills and order events use absolute source bars.
The matcher, checkpoint inspection and work counters use local financial
bars. The checkpoint checks the origin and retained path length before
admitting the restored result.

| Declared path and exact authority | Fill sequence | Fees and net |
|---|---|---|
| V4 OHLC, with restore on either side of entry | Buy 1 at 95 on source bar 4, sell 1 at 106 on bar 5 | Fees 2.01, net +8.99, final equity 1,008.99 |
| V4 and V5 OLHC, with restore before entry | Buy 1 at 95 and sell 1 at 104.5 on source bar 4, in that order | Fees 1.995, net +7.505, final equity 1,007.505 |
| V4 OHLC with a future row already loaded | Attempt to step source bar 4 before admission is rejected. After append, fill at 95 and 106 in the normal sequence. | Net +8.99 and zero inherited fills |
| V4 OHLC with native account liquidation | Buy 1 at 95, then liquidate on source bar 4, which is result bar 2. The native book records one fill and zero terminal equity. | Fee 0.95. The outcome remains unavailable without an actual closing fill. |

An OHLC checkpoint after entry holds the native position and pending TP,
inherits one fill, and adds only the exit fill. The checkpoints before
entry add both fills. Each fresh restore preserves the complete caller
packet. Mutated source prefixes are refused. Loaded prices and funding before the window create no in-window postings. Finalized
streams bind local native outcome bars to the exact source range, with
closed count one and win rate one in these controls.

The opening guard correctly rejected the first fixed comparator. Its
successor observes the opening before placing the order. The initial
nonzero checkpoint validation indexed a local retention path with an
absolute cursor. The corrected graph binds the source origin and validates
the local position. Seven earlier stub failures reproduce on the prior
wheel and the refreshed fixtures supply fields required by the current
test contract.

An actual liquidation exposed a second coordinate error in the history
audit. The previous wheel had the correct fill, cash and public liquidation
index, then refused checkpoint export because the history reducer received
an absolute bar. The successor binds the local liquidation bar. The restore
retains the original fill and adds zero new fills on the terminal suffix.
Independent accounting tests also reject shifting fees between bars while
keeping their total unchanged.

The exact source, wheel and rebuilt sdist wheel agree on 39 original
reference and final books, 38 physical fills, six inherited fill
observations and 18 restores. The 30 successful earlier candidate books
remain retained as a distinct comparison. Final readers verify their
native snapshots against the successor and perform zero financial
replays. The first final cold reader stopped at an existing predecessor
receipt filename. Its successor records the unchanged inputs in a new file.

This scope covers audited fresh-flat V4/V5 windows under these owned-order
profiles. Explicit liquidation closeout on these source windows, arbitrary
imported inventory, shared action settlement and general native
margin/partial/async/FX/hedge remain OPEN. Historical missing Rust
boundaries, opt-in Nautilus owned stop and declared OHLC/OLHC assumptions
retain their own qualification. CI, release, push and default promotion
await approval.

## Terminal custody and scratch cleanup

The terminal check removed 74,396,508 logical bytes in
7,004 inactive scratch files. It also retired
4 superseded core-only extractions,
covering 33,748,946 logical bytes in
3,040 verified files. Their exact wheel
archives remain available for reinstalls. Filesystem-wide available space
changed by -12,943,360 bytes during the measured interval. This observation includes
concurrent filesystem activity. Exact current artifacts, installed consumers,
original books and offline tooling remain available.
The second full protected read matched 500,569 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `nonzero-bar-stream-48/exit-custody.json` links the receipt.
