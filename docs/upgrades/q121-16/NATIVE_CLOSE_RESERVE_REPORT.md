# Native cash reservation for a modeled linear close

28 November 2026 UTC. [Admission](NATIVE_CLOSE_RESERVE_ADMISSION.md),
[machine result](native_close_reserve_result.json) and
[general requirements](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

The public `event_driven` orders route reproduced a missed matching opportunity.
A held four long at 100 and had 224 native settlement cash. B held one short.
A submitted a one-lot reduce-only sell at 60 after a committed mark of 60.
The original engine reserved zero because its preview valued the sell as if it
could fill at the 1,000 price ceiling. The competing transfer took 210 and
left 14 available. Eligible liquidity later appeared at 60, but A's accepted
order canceled with `INSUFFICIENT_NATIVE_CURRENCY`. It still held four lots
and the maintenance deficit grew from 7 to 217.

In the corrected artifact, the reserve for A uses the lowest eligible sell
price on the effective grid for linear settlement cash and the independent
upper price bound for role-specific fees. This preview leaves 41 reserved.
The competing transfer is refused. Native matching executes one lot at 60,
posts the 40 loss and fee 1, leaves 183 cash and reduces the maintenance
deficit to zero. B retains its separate position and money. The position
remaining after an actual partial fill determines the reduce-only reserve cap.

| Control | Actual observed result |
|---|---|
| Limit stays open without matching liquidity | Two opening fills only. A still holds four lots and reserve 41. Pool deficit stays 7. |
| Two partials with pooled cross margin | A holds reserve 82 before the first fill and 41 after it. Two one-lot fills at 60 realize −80 and pay two closing fees. A ends with two lots and 142 cash. B keeps its short and 39 cash. |
| Two partials with isolated margin | The same match prices and A's settlement agree on the same native artifact. A has isolated deficit 27 after the first fill and zero after the second. B's inventory and margin stay independent. |
| Limit and GTD expiry | The price 59 is ineligible for the 60 sell limit. The later eligible opportunity arrives after expiry. With two opening fills only, expiry releases all 41. |
| Fresh-process restore from a working partial | The exact 1 MiB caller and reserve 41 survive in each isolated/cross target. The suffix adds one fill per restore, and open inventory stays out of the closed-action count. |

## Local verification

Source, installed wheel, and installed wheel rebuilt from sdist each passed
five public endpoint controls and both isolated and cross fresh-process
restores. The cold readback covers 27 candidate books and four reference
books. It links 96 retained fill observations to order clocks and the cash,
position and fee journals, including 18 inherited observations from
restored prefixes. The candidate books contain 69 original executions.
The full Rust engine suite passed 1,032 tests with 12 marked ignored.
The unchanged exact Python core wheel/sdist and their 3,183 pure tests per
target carry forward from /37. The exact local replacement native wheel and
consumer hashes are in the machine result. This is a local native artifact.

The original competing transfer failure and original no-liquidity reserve
mismatch are retained with their input, original native book and command
receipt. The new candidate controls use separate native books. The cold
reader reproduces the original cancellation without executing finance again.
The first cold stream reader expected zero inherited fills on original roots.
The corrected reader preserves the original null sentinel and reuses the same
books, checkpoints and work receipts.

Automatic liquidation and general asynchronous replacement, native cash
settlement, fractional principal rounding under split fills, cross-currency
settlement and broader hedge/outcome/restore stay OPEN. The old Rust boundary
evidence gaps stay recorded. Nautilus remains opt-in owned stop and OHLC/OLHC
are declared simulated paths. CI, release, push and default promotion await
separate approval.

## Terminal custody and scratch cleanup

The terminal host check removed only this run's inactive scratch.
Observed available space increased by 352,555,008 bytes. Exact current artifacts,
installed consumers, original books and offline tooling remain available.
The second full protected read matched 476,311 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `pooled-maintenance-closeout-38/exit-custody.json` links the receipt.
