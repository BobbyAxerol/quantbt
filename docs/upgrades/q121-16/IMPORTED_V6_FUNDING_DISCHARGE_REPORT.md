# Recovering the original funding discharge in imported V6 actions

The predecessor stored Alpha's completion at its exit receipt time, 14. The
owner discharged the rounded-zero funding obligation at exchange time 24.
With Beta's final receipt at 49, a successor report over [24, 50] counted
only Beta. The issue affected isolated and pooled cross even though the
checkpoint restored successfully.

The updated reporting core checks the prior payment against the audited
entitlement and account operations. For a payment without an account
operation, it reads the actual dispatch from the original predecessor clock
sealed into the import. The reporting view leaves the bytes and identities
used by native checkpoint restore intact. A payment with a cash booking or a
fee still waits for the actual client account receipt. New prefix exports
carry the discharge evidence directly and support reporting without an FX
view. A detached old prefix without dispatch evidence gives unavailable
closed-action metrics and requires the original native evidence.

| Measurement | Pre-fix core | Updated core |
| --- | ---: | ---: |
| Alpha and Beta completion times | 14, 49 | 24, 49 |
| Closed actions in [24, 50] | 1 | 2 |
| Net PnL in [24, 50] | −8 | 0 |
| Fees in [24, 50] | 3 | 5 |
| Win rate in [24, 50] | 0% | 50% |
| Final available cash, Alpha and Beta | 108, 92 | 108, 92 |
| Position fills in the restored suffix | 0 | 0 |

The cold control wrote the original prefix and checkpoint with the /99
wheel. The /101 sdist-derived wheel restored those exact bytes in a new
process for each margin law. Both restored streams received only the
pending Beta receipt. Source regression covered the two-owner route, direct
terminal clocks, posted funding, fee-only payments and related corrected
fill, product and FX controls. The source passed 94 tests. The direct wheel
and sdist-derived wheel each passed the 10 imported funding tests.

Host checks confirmed the temporary paths were absent. Both verified wheel
paths retain their exact contents after reclaiming 2,363,392 duplicate disk
bytes.

This qualifies the named two-owner linear-contract cases on the explicit
native recorded-orders V6 audit route. General outcome, durable restore,
native margin, arbitrary partial liquidity, async, FX and hedge still
require broader evidence. The older Rust boundary remains unresolved.
Nautilus remains opt-in for owned stops. OHLC and OLHC are declared
simulation paths. CI and release await approval.
[Structured result](imported_v6_funding_discharge_result.json)
