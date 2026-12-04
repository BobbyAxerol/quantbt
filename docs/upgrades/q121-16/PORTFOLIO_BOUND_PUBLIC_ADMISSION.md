# Portfolio Bound Public Caller Admission

Registered 2026-11-20 UTC against `50c947a`, under the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[16.7 plan](../../../upgrade/implement.md#q121-16-7) and its linked guide.
This qualifies the new source-to-portfolio ledger on actual ordinary SDK callers;
it does not repeat the 92 historical controls or certify whole WFO or soak.

## Frozen Requests And Expected Values
Eight serial callers: fixed/full; equity/full; equity/scalar; legacy/full;
fixed/preflight error; fixed/recovery; fixed/post-account report fault;
fixed/recovery. Exactly seven kernel invocations maximum, six successful public
returns, two registered expected exceptions. Same fixed backend instance is
retained across failures. Only the original Numba dispatchers execute finance.

Each independent account starts with USD 1,000, leverage 5, maintenance .005,
one-way fee .001, zero slippage/funding, multiplier 1, quantity step .001.
Eight hourly bars have constant M0=100/M1=50, high=low=close. Signals are
`[0,1,1,1,0,0,0,0]`. Fixed quantities are (signal,-2*signal);
equity/legacy weights are (signal,-signal). Fixed/legacy allocation is explicitly
100; equity allocation is .1. No market/venue/alpha-benefit claim.

Expected final equity 999.6, total fees .4, terminal flat for all seven accounts.
Fixed/legacy have four submitted/committed leg changes; equity has six because
fee-adjusted targets reduce to (.999,-1.999) on bar two. Each account has seven
opening-exclusive completed steps/rebalances and no liquidation/tail. Aggregate
work is 49 steps/rebalances and 32 submitted/committed legs, not closed trades.
Money/quantity tolerance is 1e-9. Full/scalar original equity tuples must match;
optional retained sidecars are reported separately. Shift recovery calendars
without changing prices/economics, and require distinct request identities.

Preflight error is exactly mismatched raw signal shape (8,3) against (8,2)
market arrays: no kernel dispatch. Post-account fault is a dedicated exception
in the instance report builder after durable original tuple capture; restore
the builder before the final recovery. Save every available view before asserts.
Unexpected errors stop; no blind financial retry or fabricated success.

Each caller binds one real strategy generation to one `selected_replay` task.
Capture uses lineage and portfolio producer, then the explicit
`numba_portfolio_opening_exclusive_calendar_steps_v1` ledger unit. Rust FFI and
callbacks remain N/A for this execution route, not measured zero. Historical
source populations are not reconstructed or invented.

## Gates And Resources
Pure/negative harness and architecture before one actual JIT worker. Public SDK
imports normally from exact current source, not projected namespaces. Record
module origins, signatures, all tuple members, funding/attribution, full public
objects, source plan, owner words, ledger and errors. No production edits.

Fresh hard stop 2026-11-20 09:15 UTC; commands <=1,800 seconds cumulatively,
each <=120 seconds (whole eight-case worker <=600 seconds, with each case
<=120 seconds). One numeric thread/worker; source RSS<=512 MiB, actual<=2 GiB,
RAM available>=512 MiB. Scratch<=256 MiB, retained<=64 MiB plus16 MiB
publication/Git forecast; disk>=5 GiB plus remaining336 MiB, >=10,000 inodes.
Financial JSON<=256 KiB, raw<=256 arrays/4 MiB, public<=2 MiB; retain overflow
as failure without truncation. Measured-output admission, not a static-bound
certificate. No optimizer/build/network/CI/release/default change.

Exact disposable inventory is only ignored inactive
`.maturin/q121-16-7/attempt-001/portfolio-bound-public-01/scratch`, including new
Numba/Matplotlib caches. Keep interpreter, offline dependencies, exact artifacts,
all old evidence and owner changes. Host owners/FD/maps and two full protected
hash passes precede exit, with actual free-space delta and cleanup receipt.
Parent custody is `numba-portfolio-ledger-01/publication/final-protected-delta.json`.
