# Native close reserve verification /38

The native orders endpoint uses the existing order lifecycle, causal market
observations and physical currency ledger. This work advances R4, R5, R8 and
R10 in the [general requirements](GENERAL_COMPLETION_REQUIREMENTS.md).

The cross-margin reference has A long four and B short one, both filled at
100. The committed mark becomes 60. Maintenance is 150 and eligible collateral
is 143. A one-lot reduce-only sell limit at 60 can settle a loss of 40 and
pay fee 1. Before a fill, this needs 41 reserved on A. A transfer of 210 must
leave that reserve intact. An actual fill at 60 leaves A with three lots
and 183 cash. B keeps minus one lot and 39 cash. After the fill the pool has
142 eligible collateral and 120 maintenance.

The comparison also covers a working order with no eligible liquidity, two
one-lot partials under isolated and pooled gross margin, and an expiry with
an ineligible lower price and post-expiry liquidity. The independent control
checks all seven native cash buckets, native operation and matcher joins,
committed price, settlement PnL, fees and observed maintenance. Any reference
failure retains its complete native book.

The local lane uses one numeric worker and one offline native wheel build.
The Python source and exact wheel/sdist consumers from /37 are reused after
hash verification. The bound is 1,152 MiB scratch and 256 MiB retained with
5 GiB filesystem reserve. The approved disposable root is this lane's
`pooled-maintenance-closeout-38/scratch`. Exact archives, evidence, previous
failed books and the active extracted consumers are retained. The local
receipt records observed space, verified source and protected hashes.

Automatic liquidation requires its own command authority and remains OPEN.
CI, release and default promotion require separate approval.
