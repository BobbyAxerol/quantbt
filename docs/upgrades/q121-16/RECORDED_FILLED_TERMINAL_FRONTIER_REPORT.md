# Native recorded fills at a corrected terminal boundary

A native linear reduce-only fill originally completed its order at economic
time 5. An authorized bust at availability time 8 reversed its money and
reopened the position. The order still retained the original Filled boundary.
The previous engine accepted an independent fill with economic time 5 and
availability time 14. The available input established neither an earlier
execution nor its order within time 5. Both margin modes booked operation
260, one fee and an extra closed action. Final net closed PnL was 9, with
two closed actions and a 100% win rate.

The recorded-order owner now checks the original Filled boundary before booking
a new independent execution. If the reported economic times tie, a comparable
native ordinal must place the execution strictly before the original completion.
The same fill's authorized correction still refers to its original report.
A separate fill at economic time 4 continues to post when it arrives at time
14. The existing refusal of the time-6 fill continues. Invalid reports leave
the original bust in place, with one long lot on account A, zero lots on B,
and native available balances 100 and 105. No fee for operation 260 posts.

The original checkpoints retain both alternatives before and after execution.
The cold reader checks pending same-time reports when they dispatch and checks
committed same-time reports before publishing a restored owner. It identifies
the original terminal transition from the retained native order publication,
including a completion caused by an accepted amendment. Valid older checkpoints
retain their money, native count and closed outcome. A processed valid book
restores with zero additional fills.

Current Python acquisition requires the native capability
`order_recorded_filled_terminal_frontier_v1` on the recorded execution and
stream routes. A mixed-package control confirms that the current core refuses
the preceding native wheel on direct recorded orders and an empty recorded
stream. Current direct and durable reports use both native boundary checks. The other entry points preserve their established semantics.
[Revision acceptance frontier](RECORDED_REVISION_FRONTIER_REPORT.md).

The controls use isolated gross and pooled cross gross margin on one linear
instrument. General outcome, restore, native margin, partial liquidity,
asynchronous venue authority, FX and independent hedge remain OPEN. The older
Rust boundary still lacks evidence. Nautilus remains opt-in for owned stops.
OHLC and OLHC are declared price paths. CI, release and default promotion
await approval.

Source, wheel and sdist-derived wheel each passed 121 affected tests and read eight earlier checkpoints. The source passed 3319 additional strict tests. Rust passed 1035 unit and 47 product tests, with twelve unit tests ignored. The local ownership check passed. Build and test scratch is empty.
