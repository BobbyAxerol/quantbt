# Native V6 outcomes for recorded amendments

The previous V6 outcome entry point refused scheduled amendments even when
the native matcher already executed the amended position correctly. Six
comparisons on the preceding wheel reproduce that restriction. The paired
V2 action route retained three native reductions, zero terminal lots and
available balances 114 and 92 under both isolated gross and pooled cross
gross margin.

V6 now accepts a lot-denominated amendment to the same order as an earlier
declared reduce-only placement. The native owner still resolves the command,
chooses the accepted revision, checks the limit and reserve, books actual
fills and dispatches client receipts. Unknown orders and commands submitted
before their placement are refused during input validation.

The control reduces the original position in two fills. The second executes
at 107 on the amended revision at economic time 12. Both accounts are flat
before the amendment receipt arrives. The account and outcome observations
are separate.

| Observation horizon | Closed actions | Net closed PnL | Allocated fees | Win rate |
|---|---:|---:|---:|---:|
| 16, amendment receipt pending | 0 | 0 | 0 | Undefined |
| 17, amendment receipt delivered | 1 | 14 | 3 | 100% |
| 35, both actions received | 2 | 6 | 6 | 50% |

A requested price outside the native band produces a rejection and retains
the prior revision. The actual second fill still uses that revision, and
the action waits for the native rejection receipt. Both margin modes
preserve the same accounting.

Fresh restores cover a pending amendment and a separate pending receipt.
An additional cold reader restores original predecessor checkpoints taken
before amendment. It appends the amendment and two remaining fills, then
restores the pending receipt and delivers both outstanding client reports.
The receipt-only continuation adds zero fills.

The current core uses the exact native binary that passed the recorded
revision frontier controls. It retains that runtime capability requirement.
[Recorded revision frontier](RECORDED_REVISION_FRONTIER_REPORT.md).

General imported ownership, product and funding combinations, cross-strategy
package authority, arbitrary venue transport, native margin, partial
liquidity, async, FX and hedge remain open beyond their named controls.
The old Rust boundary still lacks evidence. Nautilus remains opt-in for
owned stops. OHLC and OLHC remain declared paths. CI, release and default
promotion await approval.

Source, wheel and sdist-derived wheel each passed 108 affected tests and read two earlier checkpoints. The source passed 3319 additional strict tests. The local ownership check passed. Build and test scratch is empty.
