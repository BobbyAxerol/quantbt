# Native maintenance checks and immediate reductions /40

The existing event-driven native orders endpoint admits a typed maintenance
check with an explicit physical account, linear position, maximum lot count,
price limit and order identities. The native actor reads the last committed
marks and FX through the V2 gross-risk policy. It rechecks authority on
arrival, then uses the ordinary reduce-only IOC lifecycle and money book.

The controls compare independent and pooled gross margin, old versus
current mark availability, stale member FX, an already working owned order,
insufficient immediate matching liquidity and two partial reductions on
separately authorized checks. The required financial oracle uses actual
fill price, quantity, signed PnL, fees, cash, native execution clock and
maintenance. No-liquidity and unavailable-risk cases keep the real inventory.

Use the exact same authored requests on source, installed wheel and the
wheel rebuilt from sdist. For continuation, restore the exact pre-check
root and 1 MiB caller in a different process before appending the newly
known events. Require actual suffix work and full cash readback. Retain
failed original attempts and read completed native books without replay.

One numeric worker, offline builds, general disk reserve 5 GiB, scratch
ceiling 1,152 MiB and retained ceiling 256 MiB. The exact disposable build
and test root is `native-maintenance-ioc-40/scratch`. The first extracted
candidate sites may be retired after a qualified successor, wheel member
checks and host owner review. Keep exact archives, the current installs,
all financial books and all failed receipts.

This is an opt-in modeled IOC. General liquidation with outstanding order
handoff, asynchronous venue actions, debt or cross-currency settlement
needs its own qualification. CI, release and defaults await approval.
