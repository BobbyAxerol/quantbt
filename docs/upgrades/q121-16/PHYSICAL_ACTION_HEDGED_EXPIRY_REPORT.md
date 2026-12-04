# Opposite physical native expiry and durable settlement

The native recorded-gross V6 endpoint retains separate long and short
positions on the same instrument. In the paired isolated and pooled cross
runs Alpha holds four long lots and Beta one short lot. At entry their gross
exposures are 800 and 200. Cross initial margin is 100 and maintenance 50.

At the official fixing of 105, every owner closes its own position. The
long claim brings in 20 and the short payable spends 5 in settlement
currency. Alpha has revised funding of −8 in that currency. The two
accounts convert 112 at 3 and 95 at 1, each with a fee of 1. Terminal
reporting cash is 1,335 and 1,094, with no foreign cash or position left.
Cross eligible collateral is 2,429 after conversion.

| Actual observation | Completed receipts | Net PnL | Fees | Funding cost | Win rate |
| --- | --- | ---: | ---: | ---: | ---: |
| 29 | Alpha 29, Beta pending | 135 | 1 | 18 | 100% |
| 35 | Alpha 29, Beta 33 | 29 | 2 | 18 | 50% |

The terminal append delivers the original Beta expiry and FX feedback at
33 and books zero new fills. Every reconstructed owner starts with the
original checkpoint and verifies the same 1 MiB caller payload. No matcher
orders occur in this contract. The early-finalized branch is a separate
original execution with its own sign, cash and feedback evidence.

Cold readback compares four intact static and 14 durable books, with 12
fresh restores, 12 new physical fills including conversions in the early
branch, and 28 inherited fill observations. It compares account and product
journals, verifies the payable and receivable separately, and starts no
owner. Four maintained cross/isolated endpoint tests pass on source, wheel
and wheel rebuilt from sdist. The predecessor's exact production artifacts
retain 70 maintained native cases, 3,319 strict cases per target, and 1,035
Rust passes with 12 ignored. Local scratch was reclaimed at exit.

This qualifies a named contractual expiry path. Automatic hedge
liquidation under arbitrary venue liquidity, collateral and async rules,
shared-package ownership and general imported lifetimes remain OPEN. CI
and release require approval.
