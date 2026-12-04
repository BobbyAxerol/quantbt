# Native maintenance checks with configured submit latency

28 November 2026 UTC. [Admission](NATIVE_MAINTENANCE_LATENCY_ADMISSION.md),
[machine result](native_maintenance_latency_result.json) and
[general requirements](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

The existing orders endpoint can opt into a bounded native maintenance
reduction with modeled submit latency. A qualifying check submits one ordinary
reduce-only IOC. The request clock records when that order was sent. At the
actual arrival the engine checks current committed risk, available position
lots and the original mandate. A healthy pool rejects that order with
`MAINTENANCE_MANDATE_CHANGED`. For delayed pooled cross checks, a submitted
mandate blocks a second maintenance check for its own pool while its order is
pending or working. The native matcher uses liquidity eligible at arrival.

| Paired scenario | Endpoint result |
|---|---|
| Cross with eligible liquidity | Request at 9, accept and fill one lot at 60 at 11. Gross realized PnL −40, fee 1 and available cash 183. Three long lots remain and pool maintenance deficit is 0. |
| Cross with expired liquidity | The IOC ends at 11 with `NO_ELIGIBLE_IMMEDIATE_LIQUIDITY`, before fresh liquidity at 12. Four long lots, cash 224 and pool deficit 7 remain. |
| Cross mark recovery before arrival | The mark recovers at 10. The maintenance order is rejected at 11. Four long lots and cash 224 remain. The ordinary-order control still fills at 60. |
| Two checks in one cross pool | The pending order from the first check reaches the matcher at 11. The other member's check at 10 produces no second request or fill. |
| Independent isolated checks | Requests at 9 and 13 fill at 11 and 15. Each matches one lot at 60 and charges fee 1. Gross realized PnL is −80, and available cash is 142. The other owner's cash is 69. |

The source, wheel and rebuilt sdist wheel each exercise five static candidates
and three fresh-process restores. An order saved at 9 has its original
request identity and no acceptance report or reserve for that order yet.
The suffix inherits both entry fills without replaying them. The eligible
suffix adds one actual closing fill, the healthy suffix adds zero, and the
isolated suffix adds two. Each restore returns the full 1 MiB caller state.
The finalized controls have zero closed actions because the positions remain
open.

Readback on each software target independently recomputes realized PnL and
joins all seven cash buckets, fee rows, actual fills and original clocks
across 36 books. These record 77 original fills and 18 inherited fill
observations. The older native rejects the additive capability before it
constructs an owner. Each target passes 3,193 strict pure tests. Rust engine
tests report 1,035 passed and 12 ignored. The exact local artifacts and
retained controls are indexed in the machine result.
The initial cold readers failed while comparing serialized report collections
and serialized work counters. Their receipts are retained. The corrected readers
used the unchanged ledger and work files and started zero financial owners.

The qualification covers static modeled limits, committed gross V2 risk and a
configured ordinary submit delay. External exchange acknowledgments, reactive
maintenance business authority, general partial liquidity, FX settlement,
hedge liquidation and generalized outcome/restore remain OPEN. Nautilus stays
opt-in owned stop. Legacy reproduction and the missing historical Rust
boundaries retain their stated scope. OHLC/OLHC are declared simulation paths.
CI, release, push and default promotion await approval.

## Terminal custody and scratch cleanup

The terminal host check removed only this run's inactive scratch.
The removed inventory contained 449,429,124 logical bytes in
3,938 files. Filesystem-wide available space
changed by 372,260,864 bytes during the measured interval. This observation includes
concurrent filesystem activity. Exact current artifacts, installed consumers,
original books and offline tooling remain available.
The second full protected read matched 489,401 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `native-maintenance-latency-42/exit-custody.json` links the receipt.
