# Imported V6 opening mark and maintenance margin

The previous wheel accepted a detached V6 successor that replaced the original
opening mark of 100 with 300. The same long and short positions, account
balances and original FX produced maintenance margin of 30 per owner instead
of 10. The short owner's computed shortfall increased from 0 to 130.
Pooled cross maintenance rose from 20 to 60 while its pool-level shortfall
remained zero. Both openings executed zero new fills.

The V6 import now checks the exact terminal mark against the successor's
initial valuation. It uses the predecessor's original opening mark and commits
only actual native mark dispatches in dispatch order. A later observation
with the same economic timestamp can supersede the earlier value after its
availability. The same guard applies to the public constructor, the direct
native factory, restore and the V6 reporting join.

| Control | Mark | Maintenance per owner | Pooled maintenance | New fills |
| --- | ---: | ---: | ---: | ---: |
| Last observation carried across the boundary | 125 | 12.5 | 25 | 0 |
| New native observation after restore | 160 | 16 | 32 | 0 |

This check preserves native cash and long/short lots in both controls.
Attach a predecessor's original request with `with_action_fx_basis` before
sealing a V6 import, including for single-currency books with instruments.
Carry the committed mark and its original observation metadata in the
successor's opening frame. Supply actual later prices through native
`mark` observations.

General outcome and durable restore, native partial liquidation and liquidity,
shared async action authority, FX lineage and hedging remain open. The
Rust case lacking the original boundary retains its evidence status.
Nautilus remains opt-in owned stop. OHLC and OLHC remain modeled paths.
CI, release, push and default promotion were outside the run.

The source and both exact installed roles each passed 58 affected native tests. The rebuilt sdist wheel has the same SHA-256 as the direct wheel. The source also passed 3319 strict tests. The bounded cleanup inspected 171 host processes and removed all lane scratch. Available disk increased by 24576 bytes during final cleanup.
