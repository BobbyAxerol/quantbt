# Traded Financing: Four Bounded Native Controls

Status: **PASS_FOUR_BOUNDED_TRADED_LOAN_CONTROLS**, local conformance only.
Protocol: [approved controls](TRADED_FINANCING_CONTROL_PROPOSAL.md),
[machine admission](traded_financing_admission.json),
[capture envelope](CAPTURE_ENVELOPE_SOURCE_REVIEW.md).
No long campaign, alpha promotion, whole-phase or release certificate is issued.

## What Actually Ran

Exactly four fresh native executions: full/adverse, each through the actual
`arbitrage("spot_perp_cash_carry", ...)` and generic `event_driven(...)` facades.
Each uses a fresh account/policy/liquidity owner and the same request within its
pair. The original pilot ledger stays **16/18**, hash-checked unchanged; these
four are a separate grant, not retries or relabeled inactive pilot outcomes.

Retained official ETHUSDT spot/perpetual prices and exact funding timestamps
cover the fixed Jan 3..10, 2022 week. Opening equity is 20,000 USDT, prescribed
entry budget 2,000, finite credit 5,000 and one draw 1,000. Fees are one-way
0.0004; credit/risk/execution/publication are explicitly modeled. Loan law is
noncapitalizing simple 5% Actual/365, rounded to the declared 1e-8 quantum.
No new HTTP, data download, build, environment, optimizer or ML fit occurs.

Entry is **forced conformance**, not the original positive-basis alpha (which
was inactive this week). The policy waits for received principal, buys spot,
and hedges only actual received spot. Exit releases actual spot before reducing
its corresponding hedge. The adverse profile supplies half entry liquidity,
no hedge-exit opportunity, and a prescribed 500-USDT repayment budget.

## Results Per Request

Both facades produce these same values; the table is not eight runs.

| Measurement | Full | Adverse |
|---|---:|---:|
| Actual fills / submitted orders | 4 / 4 | 3 / 4 |
| Spot entry ETH | 0.5253 | 0.2626 |
| Perpetual entry ETH | -0.5253 | -0.2626 |
| Remaining spot ETH | 0 | 0 |
| Remaining perpetual ETH | 0 | **-0.2626** |
| Independent observations checked | 1,103 | 1,098 |
| Fees USDT | 2.91735861 | 1.12907496 |
| Funding received USDT | 2.56512428 | 1.28231798 |
| Accrued interest USDT | 0.95890410 | 0.95890410 |
| Loan repayment USDT | 1,000.95890410 | 500.00000000 |
| Remaining principal USDT | 0 | **500.95890410** |
| Remaining booked interest USDT | 0 | 0 |
| Terminal available quote USDT | 19,998.52601857 | **20,324.30577902** |
| Terminal NAV USDT | **19,998.52601857** | **19,999.11293292** |

Adverse is not flat or debt-free: interest-first servicing consumes 0.95890410
of the 500 budget and repays 499.04109590 principal. The remaining principal is
not forgiven. Cash includes loan proceeds and is not profit/NAV. Its surviving
short has terminal UPL 175.766058 USDT; cash minus principal plus UPL equals NAV.
The missing hedge-exit IOC receives no fill, not a fabricated rejection/fill;
native rejected-count is zero in both profiles.

The account bridge, without removing debt from the original observation path:

| Net-account component, USDT | Full | Adverse |
|---|---:|---:|
| Realized spot proceeds minus cost | -351.76189200 | -175.84746400 |
| Realized perpetual PnL | +351.59904900 | 0 |
| Remaining perpetual UPL | 0 | +175.76605800 |
| Funding less fees less interest | -1.31113843 | -0.80566108 |
| Net NAV change | **-1.47398143** | **-0.88706708** |

These negative outcomes are retained. The cases prove ledger/lifecycle behavior,
not alpha profitability, superiority of borrowing, or reduced WFO decay.

## Independent Checks And Terminal Disposition

The cold combined checker uses original fill reports, original source prices/
rates and an independent exact-rational loan law. It checks cash, base inventory,
position/basis, fees, funding, principal, interest, posting before/after chains,
price provenance and every retained NAV; it never replays account execution or
derives expected economics from native posting deltas. **4,402 observations**
and 14 actual fills across four runs reconcile. Maximum float NAV difference
is **3.637978807091713e-12 USDT**; integer quantum amounts reconcile exactly.

Two family/generic pairs have exact numeric-buffer and policy equality. Their
NPZ bytes/hashes also match within each pair. A matching facade is not used as
the independent accounting oracle.

Both native accounts report `status=COMPLETE` and complete observation histories.
Full is `NO_OUTSTANDING_OBLIGATIONS`; adverse is `OUTSTANDING_OR_CENSORED`, with
both debt and short listed. Both financial nodes are `APPLIED`, while the
client coordinator stops at its declared **`PACKAGE_DEADLINE`**. This report
does not relabel that coordinator reason as natural package completion or claim
that applied repayment means the remaining account obligations are cleared.

The final targeted pure suite is **72 distinct passing cases** (the earlier
67-case receipt is retained, not added again). Review closed headroom, parent-
failure continuation, failed-callback policy persistence and timing-accounting
gaps before the first financial run. No native control failed or was retried.
Cold metadata verifies **781 production hashes**, including **295 Rust source
members**, both exact wheels and the original 16 pilot intents; AST and module
architecture pass. No core/alpha/pilot execution implementation changed.

## Actual Work And Output

| Work, four controls combined | Seconds |
|---|---:|
| Input/request preparation | 0.531218 |
| Public simulate, including policy/callback/adaptation | 0.209308 |
| Numeric packet persistence | 0.125813 |
| Inline cold independent oracle | 1.038841 |
| Additional four-packet cold readback/pair comparison | 1.251117 |

These are single observed controls, not repeated performance benchmarks,
isolated kernel timings or two-year throughput claims. Interpreter startup is
outside child stage timers. Wrapper receipts through cold metadata record
26.623436 seconds; two early preparation-only commands lacked whole-wrapper
timing, so the budget conservatively charges each its full 120-second ceiling.
The resulting charge is **261.730498 / 900 seconds** at that checkpoint, not
261.7 seconds claimed as actual CPU/runtime. Later docs/cleanup are recorded
separately and must remain within the same grant.

Observed tree RSS peak is 228,597,760 bytes (pure tests); child financial peak
is 217,464,832 bytes. Peak registered scratch is 5,910,528 bytes. Both remain
below 2 GiB RSS / 64 MiB scratch. One worker and one numeric thread are used.

Full packet has 60,262 NPZ bytes, 26,826 header bytes and 145,373 entry JSON bytes;
adverse has 60,083 / 26,927 / 144,757 respectively for family output. Generic
entry JSON is two bytes larger; complete per-file/group inventories are retained.
Full numeric groups before compression: history 463,884; native 32,704; orders
4,786; packages 852 bytes. Group row sums are not event/snapshot counts.
There is no duplicate removal or evidence deletion in this tranche.

## Next Admission, Not Automatic Launch

New signal-bearing studies are owner-approved to use decision **00:00 +1 ms**,
execute **01:00**, and only eligible close/rate facts. Old pilot +1 ns inputs
and receipts remain untouched; these forced controls do not execute that signal
change. Nine two-year campaign sessions still need their own recipe/resource
admission and a frozen writer/constructor before any financial launch.

One concrete long-consumer prerequisite remains: the shared cold primitive
`family164_oracle._history` still imposes a 100,000-observation guard. A V2-aware
row admission plus pure boundary tests and reused-packet parity are needed for
the proposed larger histories. This does not change the accounting math or
invalidate these 1,103/1,098-row controls; do not silently remove the old guard,
claim long readiness, or rerun completed finance to cover it.

Naively scaling the full NPZ's bytes/observation to the proposed 180,732-row
envelope gives about 9.87 MB/packet, or **84.75 MiB for nine NPZs alone**, before
current evidence, requests, headers and checks. This is a warning projection,
not a compression guarantee or a measured long-run size. Byte-identical pair
outputs may be deduplicated only after exact comparison; complete requests and
headers may be losslessly compressed with lineage preserved. The earlier
proposed 96-MiB retained ceiling is not safely established by these measurements.

Recommended next proposal: retain at most **128 MiB** for the entire phase,
target <=96 MiB using verified lossless sharing/compression, and keep hard
output/time/source/account guards. Neither ceiling is current authority: the
approved short-control cap remains 64 MiB. See the updated
[long proposal](LONG_CAMPAIGN_PROPOSAL.md). Do not rerun completed optimizers or
old pilots. Pair/basket/triangle/cross-venue/calendar and owner-reviewed blocked
option/receipt targets still require their own scope/disposition; 16.4 stays open.

## Evidence And Cleanup

Ignored retained evidence root:
`.maturin/q121-16-4/attempt-001/traded-financing/`.
Each case has canonical request/facts identity, original buffers/header, policy,
independent oracle and financial receipt. Command receipts include source
manifests, actual resource costs and no-retry session intents.
`commands/cold-01/cold-receipt.json` is the four-control reconciliation;
`commands/metadata-01/details.json` binds sources/artifacts and output inventory.
Terminal host cleanup receipts and disposition follow.
No CI/push/release/publication or Q121-16.5 activation occurs.

Terminal [host cleanup](../../maintenance/Q121_16_4_TRADED_FINANCING_CLEANUP.md)
now passes: 176 PIDs / 6,687 protected files, zero busy/mismatch, both registered
roots absent, 6,090,752 bytes recovered. Retained at cleanup is 30,003,200 bytes,
below 64 MiB. A premutation wrapper-ordering refusal is retained separately
(`cleanup-01`, no deletion/native run); the corrected manual successor passes
as `cleanup-02`. Its unknown full time is conservatively charged 120 seconds,
not converted into an invented measured runtime. Subsequent docs-only readback
must preserve production/data/artifact/finance hashes and the original failure.
