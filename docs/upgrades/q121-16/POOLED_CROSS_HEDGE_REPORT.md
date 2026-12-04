# Native cross gross margin with separate long and short books

28 November 2026 UTC. [Admission](POOLED_CROSS_HEDGE_ADMISSION.md),
[machine result](pooled_cross_hedge_result.json) and
[full requirement register](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

Use the existing native financial orders endpoint and declare
`CrossMarginRiskProfileV1` on each physical account in the pool. The matching
and financial owner keeps independent cash, reservations, positions and cost
records by account. Gross exposure sums separately valued member positions,
including opposite positions in the same instrument. Eligible collateral and
the initial and maintenance requirements sum across the explicit group.
Pending commitments use the same group. Currency spendability stays local to
the account paying the fee or settling the trade. Stale or missing FX in a
contributing book makes the pooled value unavailable.

The exact request and bounded nominal study identity both bind the pool ID.
The actual prior native18 wheel refuses the new capability before opening an
owner. Native risk details expose the group and label each member's standalone
margin numbers. Existing opt-in and default endpoint routes retain their
prior contracts without a pool profile.

| Market scenario | Terminal or open native result |
|---|---|
| Isolated at the opening horizon | A cannot fund initial margin and stays flat. B holds −3 at 100. B pays one fee. |
| Cross gross at the opening horizon | A holds +2 at 100 and B holds −3 at 100. Gross exposure 500, initial margin 250 and maintenance margin 125. Collateral after fees is 498. |
| Isolated after the exit at 70 | A cash 90. B realizes 90 gross, pays two fees and ends at 498. |
| Cross gross after the exit at 70 | A realizes −60 and B +90 before fees. Their net results are −62 and +88. Cash ends 28 and 498. The finalized action report shows net +26 and win rate 50%. |
| Cross gross with 225 opening capital | A enters. B's additional short cannot meet joint initial margin and never fills. |

In each fresh-process restore on the source and two installed core targets,
both physical owners and the original pool survive with the full 1 MiB caller
payload. The successor admits the untouched suffix and executes exactly two
new closing fills. It retains the original two entry fills as inherited
evidence. Reports use the finalized action scope and actual cash journals.

## Verification

The named source and installed profiles produce 17 native books and 36 actual
fills. Readback links the 42 retained fill observations to native order clocks,
prices, the independent Decimal position basis and PnL, cash and each fee.
The larger read count includes inherited fills. It does not indicate a
successful book was replayed to repair capture or reporting.

Source, wheel and wheel rebuilt from sdist each pass 3,183 pure regression
tests. Native risk and order-risk pass 26 and 92 tests, respectively. One local
native wheel, one core wheel/sdist pair and the wheel rebuilt from its sdist
are retained. Core wheel SHA-256 `cfe8baea359158b3125d9f8c4446709bf2f2e74bc753635e757ea488f71f30b0`.
Sdist SHA-256 `451de619444866a8be8e24ddbbe77bfac339c6e62ac0a88d2ced8d9582fa9a54`.
Native wheel SHA-256 `0d857cc6def0b233b9011344836924cddb6a30902b36f2ea409c4b9d01013bcc`.

The initial isolated opening reader exceeded its page row bound. The saved
first native book passed the same oracle cold. The initial compile caught
the native capability table shape, the initial source guard used an advanced
WFO fixture for a bounded nominal contract and the first stream launch
rejected a stale local source pin before creating an owner. All original
statuses remain retained. The corrected nominal identity includes the pool.

General liquidation, automatic position transfer, arbitrary native
async/partial/FX/product and same-physical-account hedge execution still need
their own implementations and proofs. Broader outcome and durable lifetimes
stay OPEN. Legacy V2/V3 reproduction remains available with the recorded
artifact. Old Rust boundary gaps stay visible. Nautilus remains opt-in owned
stop and OHLC/OLHC are declared simulated paths. No CI, release, push or
default promotion.

## Terminal custody and scratch cleanup

The terminal host check removed only this run's inactive scratch.
Observed available space increased by 429,146,112 bytes. Exact current artifacts,
installed consumers, original books and offline tooling remain available.
The second full protected read matched 474,225 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `pooled-cross-hedge-37/exit-custody.json` links the receipt.
