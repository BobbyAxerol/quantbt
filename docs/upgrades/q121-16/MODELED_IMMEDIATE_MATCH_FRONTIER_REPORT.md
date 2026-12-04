# Native IOC and FOK with replaced liquidity at arrival

An IOC sent at time 9 reached the modeled native exchange at time 11. The
initial sell opportunity at 50 was replaced at the next microstep by
45, below the IOC's limit of 48. The previous matcher discarded the
scheduled execution for the superseded opportunity and left the IOC
working. At time 13 a new price of 51 incorrectly filled one lot. In
pooled cross the outstanding IOC also suppressed the other account's
maintenance check at time 12.

The arrival-generated match now reads the latest eligible opportunity for
its side and instrument at the execution microstep. With a price below
the limit or insufficient eligible quantity, it resolves the IOC or FOK
under the existing order rules and releases its reserve. Eligible
replacement lots remain shared. A GTC control keeps the right to match a
later opportunity. With a two-lot FOK and only one eligible lot the
matcher books no partial fill.

| Audited maintenance case | Long account A | Independent short account B |
|---|---|---|
| Isolated, withdrawn opportunity | Keeps four long lots. Cash 177. | Keeps one short lot. Foreign cash 56. |
| Pooled cross, withdrawn opportunity | Keeps four long lots. Cash 177. | Its own authorized buy closes at 60 at time 14. Foreign cash 95. |
| Either margin law, eligible replacement at 49 | Sells one lot at 49 at time 11, realizes −51 and pays one fee. Three long lots and cash 125. | Same isolated or pooled-cross behavior as above. |
| Either margin law, original quote at 50 | Sells one lot at 50 at time 11, realizes −50 and pays one fee. Three long lots and cash 126. | Same isolated or pooled-cross behavior as above. |

The two accounts keep separate cash and position journals. The source FX
update commits at time 10 even though the client receives it at 13. The
two foreign funding postings remain −40 and +10. Each actual fill costs
one settlement-currency count. No long-side fee or realized PnL is posted
for the withdrawn opportunity.

Durable restore checks that a modeled immediate order still has its arrival
match pending or is already settled inside its original matching window.
Earlier valid pending packets continue with two inherited entry fills.
Earlier packets with the leaked working order or late matched fill are
refused before publication. Current compatible binaries expose
`order_modeled_immediate_match_frontier_v1`.

These controls use the existing modeled native position route, literal
gross maintenance policies, foreign funding and explicit observation
clocks. General imported outcomes, durable restore, native margin, partial
liquidity, asynchronous venue authority, FX and hedge remain open beyond
the tested scope. Nautilus remains opt-in for owned stops. The older Rust
boundary still lacks evidence. OHLC and OLHC are declared simulation paths.
CI, release and default promotion await approval.

Source, wheel and sdist-derived wheel each passed 122 affected tests and read six earlier checkpoints. The source passed 3319 additional strict tests. Rust passed 1035 unit and 47 product tests, with twelve unit tests ignored. The local ownership check passed. Build and test scratch is empty.
