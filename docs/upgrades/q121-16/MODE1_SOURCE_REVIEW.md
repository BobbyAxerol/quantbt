# Q121-16.7 - Mode1 Regression Source Review

## Observed Result, Not Yet A Cause

Retained N04 B2/B0median750.992ms ->831.017ms,ratio1.10656,95%CI
[1.06660,1.15329]. This exceeds the1.05p50gate. Overall evidence remains
INCONCLUSIVE because callback/command/fill work was not captured in all twenty
pairs. B1median838.732ms is already close to B2; B2/B1 does not establish a new
latency change. Wrapper232.389seconds is not engine latency.

Exact retained evidence is under
`.maturin/q121-16-7/attempt-001/night-n04-010/benchmarks/wfo_mode1/`,
with `arms-final.json` and `commands/benchmark-wfo-mode1/receipt.json` in the
same lane. The workload is4096daily bars/globalMode1/signal-notional,16TPE
attempts/funding enabled/prepared-native reuse off/meta off. This small timing
fixture is not a substitute for the required mature WFO study.

## Reachable Hypotheses

| Source path | Review result |
|---|---|
| `core/preprocessor.py::prepare_funding`, `core/funding_clock.py` | Stricter clock/rate checks and interval mapping are on public preparation paths. Repeated index validation is a candidate; contribution unmeasured. |
| `core/market_calendar_v2.py::_readonly` | Immutable bytes-backed sealing adds real copies versus setflags-only. Mainly per-public-call preparation; preserve ownership guarantees. |
| `walkforward.py::optimize_params` | New financial-policy import/checks are reachable but warmed/outside the score loop; weak explanation of80ms steady-state difference. |
| `backends/native_vectorized.py` scalar scoring | Repeated capability/request/market preparation is a reachable existing hotspot, not yet a demonstrated source regression. |

The N04 identity encoder is not executed on this legacy path. Inspected
reuse-runtime/sampler/prepared-adapter/reducer hashes match across arms;
vectorized arbitrage changes are outside the fixture. Rust target/target-WFO
kernel hashes match v1.2.0 and retained B2pins, so a changed target kernel is not
an established explanation. Native binary/toolchain differences remain hypotheses.

## Next Diagnostic, Before Timing Qualification

Admit a zero-account helper comparison on exact fixture clocks/rates for funding
preparation and calendar sealing; compare complete outputs and allocations/call
counts. Determine whether their aggregate difference can explain80ms. If not,
one exploratory frozen-arm diagnostic pair should retain existing
performance-profile/scoring-cache evidence and separate probe/preparation/native
execute/reduction spans. Keep profiling out of qualified timing samples.

Existing proposal-state counts16=7COMPLETE+9duplicatePRUNED, fallback11batches/
60rows and disabled-subpath zero counters are not whole-call work counts.
The six-counter sidecar has been authored separately but is not yet integrated
or measured. No source cause, speedup or closed performance gate is claimed.
This independent review made no edits/imports/tests/native/accounts/builds or
benchmarks; the parent records its findings without changing old receipts.
