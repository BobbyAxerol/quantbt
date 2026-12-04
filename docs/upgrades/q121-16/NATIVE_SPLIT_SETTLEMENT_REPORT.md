# Native cash reservation for rounded partial fills

28 November 2026 UTC. [Admission](NATIVE_SPLIT_SETTLEMENT_ADMISSION.md),
[machine result](native_split_settlement_result.json) and
[general requirements](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

Four original native books reproduce the same missed closing executions.
The order reserves one native settlement count by pricing a hypothetical
two-lot fill. A subsequent transfer consumes the remaining available balance.
The first one-lot liquidity opportunity then cancels the order with
`INSUFFICIENT_NATIVE_CURRENCY`; the position stays open.

The corrected native modeled order calculates the lowest possible settled
cash across fill partitions, using the actual position basis, the adverse
eligible cash price and the ledger's rounding function. It uses exact
partition enumeration up to 32 closing lots and a conservative constant-time
bound for larger quantities. The bound includes any remaining loss
or insufficient rounded credit after the actual partial fill. Fees retain
their independent native bounds. A reserve is an availability hold. The
matching and financial journals record each observed fill and its own
settled PnL and fee.

| Independent control | Actual corrected result |
|---|---|
| Two losing closes on a long | Both fill at 99.4 after a 100 entry. PnL posts −1 per close. Native cash ends at 3 and inventory is flat. |
| Two losing closes on a short | Both fill at 100.6 after a 100 entry. PnL posts −1 per close. Native cash ends at 3 and inventory is flat. |
| Two favorable closes on a long | Both fill at 100.4. PnL rounds to zero for each and each pays fee 1. Cash ends at 2 after the entry fee and both closing fees. |
| Two favorable closes on a short | Both fill at 99.6. PnL rounds to zero for each and each pays fee 1. Cash ends at 2 after the three total fees. |

Each order reserves two counts at acceptance. The competing transfer is
refused and the first partial leaves reserve one. The final fill releases
it. Both long and short keep separate settlement and trading attribution.

## Local verification

The unchanged Python source, wheel and wheel rebuilt from sdist each pass
the four exact endpoint cases with the new native artifact. The source
also passes five related integer-price cases and four process stages
for two isolated/cross fresh-process restores. The 21 candidate native
books contain 59 original fills. The four older counterexample books
contain four fills. The cold witness joins 69 retained fill observations
including six inherited through checkpoint restore. Closed-action counts
continue to exclude open inventory in the integer restore controls.
The full Rust engine suite passes 1,035 tests, with 12 marked ignored.
The 3,183 strict pure tests per unchanged core target carry forward by
exact hashes. Native and core SHA-256 values are in the machine result.
The first five integer controls stopped before constructing a native
account because the new harness resolved the reference provider from the
wrong folder. The initial passive reader stopped on those missing returns.
The successor ran the five controls and reused all four successful stream
stages for cold readback. The original command receipts are retained.

These public financial controls cover fixed-lot linear orders, an explicit
price path and the declared native quantum. General automatic liquidation,
async order and settlement composition, cross-currency conversion, hedge
and broader financial outcome/restore remain OPEN. The old Rust boundary
gaps stay recorded. Nautilus remains opt-in owned stop and OHLC/OLHC are
declared simulated paths. CI, release, push and default promotion await
separate approval.

## Terminal custody and scratch cleanup

The terminal host check removed only this run's inactive scratch.
Observed available space increased by 402,305,024 bytes. Exact current artifacts,
installed consumers, original books and offline tooling remain available.
The second full protected read matched 478,334 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `split-linear-reserve-39/exit-custody.json` links the receipt.

The exact superseded native19 extraction was removed. Its original wheel remains available for reconstruction.
