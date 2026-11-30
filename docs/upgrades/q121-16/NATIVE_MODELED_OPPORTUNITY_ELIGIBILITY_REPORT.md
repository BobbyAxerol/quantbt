# Native modeled opportunity freshness and quote FOK accounting

A modeled quote FOK for 350 took two lots at 100 and left 150 affordable
quote units. The order cap had already been reached. Both lots belonged to
a shared opportunity, leaving the subsequent account with no
eligible liquidity. The same defect reached the native journal after
restoring a pending order.

The matcher now checks whether the quote remainder can fund another lot at
the eligible price. It uses the remaining budget independent of the lot cap
and inspects the fee tier earned by the tentative fill. If the remainder
can fund another fill, the order releases its reserve with no fill, fee,
committed volume or capacity used. An IOC can still take a partial fill.

| Control | Verified native outcome |
| --- | --- |
| Quote FOK 350, lot cap two, price 100 | A books zero. B takes one preserved lot. |
| True dust after two lots | FOK books two at 100 and keeps the unspendable budget. |
| Exact budget and IOC partial | Each books the permitted two lots at 100. |
| Lower fee tier reached only in the tentative FOK | The affordable remainder refuses the FOK. A earns zero fee volume. B pays its own fee. |
| Post-only at the age limit | Fresh taker opportunity rejects the crossing order. |
| Post-only past the age limit | The order can wait and fill one lot on the later fresh maker opportunity, with exactly one fee. |

Post-only previously subtracted two signed nanosecond timestamps in 64 bits.
An elapsed interval wider than the signed range stopped the runtime before
the order reached the later maker opportunity. The shared freshness rule
uses exchange availability and a wider integer for elapsed time. The age
limit stays inclusive. The account and order clocks use their original units.

The new native process read seven predecessor packets. It restored two
pending FOKs and one post-only prefix with fresh matching in the suffix.
Two valid dust checkpoints retained their original fills. Two static FOK
packets with an affordable remainder failed restore and retain their
original audits. The mixed core/native control refused the older binary
on the typed envelope, typed component and initially empty stream routes.
Source passed 158 regressions. The direct wheel and sdist-derived wheel
each passed 16 controls. The Rust engine passed 1,035 tests with 12
ignored. Product accounting passed 47 tests. Local scratch is absent.
Both verified wheel paths retain identical bytes after reclaiming
2,363,392 duplicate disk bytes.

The profile qualifies authored native synthetic opportunities. The separate
depth route retains its own book and queue authority. Broader outcome,
restore, native margin, arbitrary partial liquidity, async, FX and hedge
remain open. Nautilus remains opt-in for owned stops. The historical Rust
boundary still lacks evidence. OHLC and OLHC are declared simulation paths.
CI and release await approval.
[Structured result](native_modeled_opportunity_eligibility_result.json)
