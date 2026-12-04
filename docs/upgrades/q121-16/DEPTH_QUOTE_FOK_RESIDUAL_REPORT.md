# Native quote FOK and depth residuals

The previous depth matcher used only the last eligible price and the
remaining order lot cap to decide whether a quote balance was unspendable.
A FOK with quote budget 200 took one lot at 100 and left 100, while the
next eligible level cost 101. It treated the 100 as dust and committed
the first fill. The next order could no longer use the lot at 100.
When an order hit its two-lot cap, a zero remaining lot bound could
also turn an affordable residual into dust.

The native owner now checks the remaining quote against all eligible
prices from the matching attempt. It uses the native currency rounding,
lot lattice and the applicable fee rules. It tests affordability without
the already consumed capacity or the reduced order lot bound. The order
still observes both capacity and lot bounds when it actually matches.
The journal, fee volume and shared depth commit only when the FOK
satisfies the budget or the remainder cannot fund a valid fill.

| Control | Expected and verified ledger |
|---|---|
| Quote 200, one lot at 100 and four at 101 | FOK books zero. The next IOC buys the preserved lot at 100. Cash 19900, base 1, total depth used 1. |
| Fee-inclusive 202, minimum fee 1 | FOK books zero. The next IOC buys one lot at 100 and pays one fee. Cash 19899, base 1, total depth used 1. |
| Two-lot cap, budget 350 before fee adjustment | FOK books zero when the unused budget could fund another lot. The next IOC books one fill. |
| Budget sufficient for 100 and 101 | FOK books both levels with exact native cash and fees. With a genuinely unspendable balance it retains that balance. |
| IOC with the same depth shortage | The ordinary IOC can book the eligible partial fill and cancel the remainder. |

The restore validator rejects a historical depth quote FOK balance when
its own retained execution prices and invariant fee and definition
terms prove that the unspent quote was affordable. Earlier valid
true-dust checkpoints keep their fills and depth depletion. Pending
checkpoints resolve with the current matcher before accepting a fill.
Historical books with changing fee tiers or definition epochs require
their own source evidence for the old matching decision. Live execution
checks the staged-effective fee table.

The existing direct and streaming depth routes require a native binary
advertising `order_depth_quote_fok_residual_v1`. A mixed-package control
confirms refusal with the older native wheel before account construction.

These are exact depth execution and accounting controls for lot and fee
budgets, subsequent shared depletion, and named restore cases. General
outcome/restore and native margin, partial liquidity, async, FX and
independent hedge remain open in the completion register. The older Rust
boundary still lacks evidence. Nautilus stays opt-in for owned stops.
OHLC/OLHC are declared simulation paths. CI and release await approval.

Source, wheel and sdist-derived wheel each passed 105 affected tests and read eight earlier checkpoints. The source passed 3319 additional strict tests. Rust passed 1035 unit and 47 product tests, with twelve unit tests ignored. The local ownership check passed. Build and test scratch is empty.
