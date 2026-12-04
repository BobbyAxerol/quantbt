# Working linear corrections when the original hold is zero

28 November 2026 UTC. [Admission](WORKING_LINEAR_NO_HOLD_CORRECTION_ADMISSION.md).

The original native provider records a valid profitable partial exit with no
reservation. On both long and short positions it refuses a same-quantity
reprice, an increase in recorded fills and a complete bust with
`InvalidReservation`. The failed original books retain one fill, three
remaining lots, 15 realized settlement counts and 115 available.

The successor recomputes the ordinary reduce-only order's resource requirement
from the corrected position. A zero resource requirement is represented by an
empty hold. If the corrected position needs funds, the engine creates the
actual reservation with the correction and order report in one transaction.
With an existing hold, the engine retains the exact owner and its resource
checks. Unsupported risk, algorithm and liquidity modes stay outside this
capability.

| Recorded correction | Remaining lots | Realized settlement PnL | Available and held |
| --- | --- | --- | --- |
| Increase to two lots | Two on either side | +28 | 128, 0 |
| Reprice the original one lot | Three on either side | +14 | 114, 0 |
| Bust the original fill | Four on either side | 0 | 100, 0 |
| Increase after a raw position addition at 150 | Three long | +28 | 121, 7 |
| Increase with a needed reserve and insufficient cash | Four long from the original facts | +15 | 15, 0 |

The first three controls create no reserve or release operation. The last
refuses the correction and preserves the prior position, cash and original
fill. All tests retain original and revised operation identities.

For each continuation, the original fill is present on both restored
boundaries. The correction commits without adding a physical fill. The final
suffix adds only two orders' real recorded fills. The long sequence realizes
45 net, and the short bust sequence realizes 41 net. Client receipts remain
at 11, 14, 18 and 22, independently of the earlier exchange clocks.

The exact new provider also reproduces both maintained source-window
closeout cases and the prior imported FX action net of +60 at actual client
receipt 29 on all three consumers.

The explicit capability
`order_recorded_working_linear_no_hold_correction_v1` fails before owner
construction with the preceding provider. General configured margin, native
partial and async venue execution, imported ownership and portfolio execution
remain OPEN. CI and release remain held.

## Local qualification and custody

Source, the installed wheel and the wheel rebuilt from sdist each pass
3,319 strict regressions and 18 maintained native cases across the current
and previous affected profiles. Local Rust passes 1,035 tests with 12 ignored.
Cold readback verifies 50 original native books. It starts zero financial
owners. The fresh restores show 12 inherited fill observations with no
replay. The original physical work totals 56 fills.

Exact cleanup removed 109,142,273 logical bytes of scratch
and 16,932,114 logical bytes from inactive previous core
extractions. Original wheels, admitted books and the current installed
consumers remain available. The inherited custody gaps retain OPEN status.
