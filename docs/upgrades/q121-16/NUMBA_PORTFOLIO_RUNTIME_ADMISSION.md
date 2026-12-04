# Numba Portfolio - Compiled And Public Actual Controls

17November2026UTC, after source commit3a9cec5/945current pure tests/architecture/
host cleanup. In-scope recommendation under the completion contract. This is
a new runtime admission, not renewal of a source-only or previous runtime grant.
No production/financial/recipe changes are authorized by this control lane.

## Exact Roster And Oracle

TINY_DOMAIN correctness, not alpha research or a throughput benchmark. Twelve
literal fixtures for EACH of fixed/equity kernels. For each run the preserved
preimage dispatcher, current capture-off dispatcher, current capture-on
dispatcher, fresh inputs/output buffers/account each: **72financial calls**.
Old source comes from the exact source-preimage archive, loaded independently;
no alternate simulator. All8/9financial return members plus output side effects
must match bitwise across arms before any numerical oracle assertions.

Base price100/capital1000, no fee/slippage/funding unless stated, multiplier1.
Equity fixture uses explicit allocation/signals to express the same initial
target; subsequent live-equity behavior is not forced equal to fixed sizing.
Every expected row/work is sealed before opening outcomes.

| Fixture | Independent expected finance/work |
|---|---|
| Opening only |1row, nonzero demand not traded; opening1/steps0/evaluations0/legs0/NAV1000 |
| Flat |3rows, steps2/evaluations2/legs0/NAV1000 |
| Post-rebalance liquidation |capital100,price100,qty1,leverage1/MM1,3rows; equality admitted then liquidation1/tail1,steps2/evaluation1/submitted1/executed1/NAV0 |
| Round trip |4rows, qty0/1/1/0,steps3/evaluations3/submitted2/executed2/NAV1000 |
| Reversal |4rows, qty0/1/-1/-1,one signed-delta reversal; submitted2/executed2/NAV1000 |
| Basket reject then accept |2symbols/3rows,lev1;6+6reject then4+4accept; submitted4/executed2/NAV1000 |
| Untradable leg |2symbols/2rows,requested1+1,one untradable: fixed rejects both; equity target generation zeroes untradable leg and may accept the tradable leg. Seal distinct expected positions/counters. |
| Minimum rejection |2symbols/2rows,1+1 versus second min_qty2; submitted2/executed0/NAV1000 |
| Exact delta threshold |capital/price1024,2rows,delta1e-12; strictgreater comparison means submitted/executed0/NAV1024 |
| Fee and slippage |2rows,qty1,fee0.01/slip0.01;turnover101/fee1.01/slip1/NAV997.99 |
| Intrabar liquidation |capital100,qty10,lev20/MM0.005,4rows,bar2low10; one prior execution/liquidation1/tail1/NAV0, funding at liquidation bar skipped |
| After-funding liquidation |same capital/qty/lev,flatprice,bar2funding0.1;funding100/liquidation1/tail1/NAV0 |

Public caller controls add **18financial calls** on the same eight hourly bars:
NativePortfolioBackend fixed and equity, each full/standard/minimal/scalar,
capture-off/on; legacy MultiSymbolPortfolio fixed off/on (constructor executes
once, no extra explicit run). Capital1000,price100,leverage5/MM0.005,fee0.001,
slippage/funding0,qty-step0.001; entry1at bar1, flat from4, final999.8/fees0.2.
Native equity uses10% live-equity allocation, including actual quantized small
reductions; do not force path parity with fixed. Off/on must preserve each full
public object/metadata/requested retention. Compare all raw original tuples and
full returned public objects via a closed lossless typed transport, no repr or
field omission. Source-only transport/negative gates precede all finance.

Maximum total **90financial invocations**,0optimizer/fit/native/build calls.
Expected capture-on starts33 (24raw+9public);57other accounts work unmeasured,
not zero. Record entered financial calls separately from actual owner starts,
compilation and successful dispatcher returns. Never infer work from row counts.
No additional replacement/financial retry without a recorded diagnosis/successor.

Source-derived total predictions, NOT measurements:107completed executable steps,
97rebalance evaluations,53submitted leg changes,43committed leg executions,
six liquidation transitions and six tail steps, plus33opening writes. Public
equity predicts three leg changes (entry/small quantized reduction/exit) versus
two for fixed. Verify each owner before reducing these separate units.

## Gates, Resources And Custody

Fresh hard stop22:00UTC17November. One financial worker/numeric thread,
RSS<=2GiB, source/cold<=512MiB, RAM available>=512MiB. Commands<=900s each and
<=1,800s cumulative; financial call<=120s including initial compilation. No
isolated latency claim from compiled-control timings. Forecast one baseline
and off/on specializations plus retained-output variants; no new environment.

Scratch<=128MiB (only extracted original engine, dedicated Numba cache and
synthetic test/temp), additional retained<=64MiB; disk>=5GiB+remaining192MiB
forecast/inodes>=10,000. Native-like numeric packets<=256arrays/256KiBJSON/4MiB
raw arrays; financial JSON<=256KiB/public<=2MiB. Save complete raw/public output
before assertions, enforce actual caps after preservation, reject overflow and
unknown types without stripping or rerunning an account. Per-case debit before
dispatch; expected financial errors are not metric0. Save source versions and
compiled signatures, input/output hashes, accounting/work oracles and failure
custody. Native wheel is not used/substituted for these Numba routes.

Only launch after source/codec/oracle/negative/architecture and zero-account
Numba/source-origin startup PASS; close source writers before sealing. Stop on
unexpected failure, keep raw/error/debit, diagnose cold then register successor.
No network, private alpha, optimizer, old research replay, Rust build, site
installation, CI/push/release/phase promotion. Host-clean only this lane's
inactive scratch after protected hash/inventory/PID/FD/maps checks. Keep all
sources/preimages/exact artifacts/data/env/offline dependencies and every FAIL.
Full WFO ledger/scored-calendar/remaining owners/soak/performance/16.8 remain.
