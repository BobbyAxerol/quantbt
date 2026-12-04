# Native physical action interval at an actual observation

V6 now supports `closed_outcomes(start_ns=..., end_ns=...)` for its
single-currency recorded linear physical accounts. The closing time remains
the registered client's actual terminal receipt. The start and end bounds
are inclusive for receipt selection. Net PnL and fees represent each selected
action's accounting over its complete lifetime. The original reconciled
Available cash immediately before the interval start supplies the baseline.

The end must equal the result's original observation horizon. In the matched
earlier snapshot Beta is still open. A result observed at 35 returns an
unavailable closed-action interval when asked to supply the earlier observation
at 17. Legacy V2 preserves existing behavior.

| Interval and actual horizon | Closed actions | Net PnL | Fees | Win rate | Open at end |
| --- | --- | --- | --- | --- | --- |
| [14, 17] | Alpha | 8 | 2 | 100% | 1 |
| [15, 17] | None | 0 | 0 | undefined | 1 |
| [15, 35] | Beta | −8 | 3 | 0% | 0 |
| [31, 35] | Beta | −8 | 3 | 0% | 0 |
| [32, 35] | None | 0 | 0 | undefined | 0 |

Both margin laws give these same results. Their Available-cash baseline
is 190 at start 8, 198 at starts 9 and 12, and 200 at start 13. The boundary
checks distinguish the actual reserved cash and exclude postings at start. The original order exits remain
one lot at 110 and one lot at 95. Original terminal cash remains 108 and
92, with fee postings of 2 and 3. The incumbent interval had no available
action report though the full-lifetime report and original journals were
already present. Under cross, the retained candidate audit, actual clock
and receipt records equal the incumbent observations exactly.

The scope applies to V6 physical recorded action results at a matching
observation end. General earlier-end reconstruction, imported ownership and
restore, multi-currency and package action populations remain OPEN.

## Local qualification and custody

Source, installed wheel and wheel rebuilt from sdist each pass 3,319 strict
regressions and 22 maintained native cases. This lane reuses the exact native
wheel already qualified with 1,035 Rust tests and 12 ignored. The cold readback
validates 12 candidate books, two incumbent books and 30 interval reads, with
zero owner construction and zero fills replayed.

Exact cleanup removed 37,366,228 logical bytes of scratch
and 16,961,626 logical bytes from inactive previous core
extractions. Original wheels, admitted books and the current installed
consumers remain available. The inherited custody gaps retain OPEN status.
