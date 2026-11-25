# DCA cycle safety and general portfolio continuation

25 November 2026 UTC, after local checkpoint `dd4b681`. Owner explicitly asks
to address remaining legacy/DCA execution limitations and inspect a general
portfolio upgrade. Continue on the authorized feature branch; preserve the
owner's unrelated plan hunk and regime guide. No CI/release/push/default change,
new account engine, private-strategy replay, optimizer or arb/book/FFI work.

Implement an opt-in `cancel_pending_on_exit_v1` static DCA cycle on the existing
Python V4 owner: explicit predeclared reference price, same activation boundary,
GTC protection, reduce-only exits, and atomic group closure when an actual exit
fill makes the symbol flat. Cancel pending group members before another match;
refuse later placements in the closed symbol/group. Other symbols/groups stay
independent. No inferred actual-average TP, partial liquidity, campaign-level
inventory segregation or observed venue chronology. Frozen legacy defaults stay
explicitly unsafe for chronology. Unsupported backend/clock/policy combinations
must fail before static account construction; no silent fallback.

Expose the lifecycle policy as a typed command field, include it in request
identity, and reject unsupported compilers. A close callback is too late to own
this cancellation. General portfolio work is capability inventory and an
implementable shared-contract upgrade plan, not a claim that close targets
already support conditional orders. Reuse the existing V4 multi-symbol owner;
do not precompute target deltas from requested rather than accepted inventory.

Private lane `.maturin/q121-16-8/attempt-002/dca-cycle-portfolio-01`.
Before editing capture genuine source/docs/plan before-images, parent protected
delta and terminal, append-only late fill/custody and post-commit pins. Initial
scope: pure regression, independent explicit fill/account controls and current
core wheel/sdist-installed joins. No native source change or native build.
Register literal financial requests and expected fills before accounts; cap64
whole public calls, no retries of completed accounts. Save full raw returns
before assertions; preserve every failure and debit, diagnose cold, then admit
only invalidated or unstarted successors. No long strategy/data replay.

One worker/numeric thread. Source<=600s/command and1800s cumulative including
120s preparation and<=360s final host custody; runtime<=120s/command,1200s total;
one offline core producer/sdist-wheel rebuild<=900s/command,1800s total.
RSS512MiB source/2GiB runtime-build, RAMavailable>=512MiB. Hardstop21:00UTC
25November applies only to this lane. Whole forecast160MiB: scratch80MiB,
isolated targets40MiB, retained40MiB. Keep5GiB plus the remaining whole forecast;
check bytes/inodes and source seals before commands. Native packet256arrays/
256KiBheader/4MiB, public/log2MiB; overflow retained, never truncated.

Only disposable roots: this lane's `scratch` and
`/tmp/quantbt-q121-dca-cycle-portfolio-01`. Keep source/Git/private alpha/data,
all original raw results/FAILs/logs/work, exact wheel/sdist/ELF, existing evidence,
active environment and offline dependencies. Two complete inherited SHA reads
around exact host-PID/FD/maps-reviewed inactive scratch deletion precede exit
and local commit. No historical evidence rewrite; current applicability must
identify changed Python lifecycle dependencies. Register181/3/126,16.6closed,
R05INCONCLUSIVE and wider16.7/16.8OPEN remain unchanged.
