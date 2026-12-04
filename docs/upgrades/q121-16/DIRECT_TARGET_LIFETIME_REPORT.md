# Direct Target Output Lifetime Qualification

20 November 2026 UTC. **RC01 six-route scope qualified; Q121-16.7/16.8 open.**
[Admission](DIRECT_TARGET_LIFETIME_ADMISSION.md),
[pure successor](DIRECT_TARGET_LIFETIME_PURE_SUCCESSOR.md),
[arithmetic/owner successor](DIRECT_TARGET_LIFETIME_ARITHMETIC_SUCCESSOR.md),
[machine index](direct_target_lifetime_result.json).
The index requires its final host custody/cleanup receipt before lane closure.

## Actual Public Routes

Each route uses the ordinary `NativeVectorizedBackend`, explicit Rust authority,
one backend/cache lifetime and two independent accounts. The retained first
native/public output and source/work snapshots remain unchanged after the second
request, cache clear and backend release.

| Route | Complete two-call lifetime evidence |
|---|---|
| `run_target_units` | Original pair retained, no rerun |
| `run_target_notionals` | Original pair retained, no rerun |
| `run_target_weights` | New successor pair; original single account retained separately |
| `run_equity_fraction_targets` | Successor pair, first execution |
| `run_pct_equity_transition_targets` | Successor pair, first execution |
| `run_static_dca_schedule` | Successor pair, actual direct-target lowering observed |

There are **13 actual accounts**, not 12: five original accounts plus eight
successor accounts. Six complete owner pairs use 12 accounts; the extra original
weights-A account is financially qualified by cold audit but is not called a
complete lifetime. Its process ended at an oracle error, so no exact owner
continuation was claimed. Native call IDs are unique within each process/run;
process-local numbers are not incorrectly deduplicated across the two runs.

No production source, Rust, accounting, target policy, quantity constraint,
fee/default or optimizer changed. The exact `c02dc97b...` native wheel and all
404 Rust source pins were verified; retained isolated staging was reverified
before the successor handshake. No build/reinstall, optimizer or old-study replay.

## Independent Accounting

All inputs are synthetic: eight hourly bars, constant price 64, multiplier 2,
capital 1,000, leverage 5, maintenance 0.005, one-way fee 1/128, no funding or
slippage and lot step 0.5. Entry at bar 1, exit at bar 4. Successor clocks shift
two days explicitly; no economic input or relative event order changes.

| Family | A quantity | A entry/exit fee | A final equity | B quantity | B final equity |
|---|---:|---:|---:|---:|---:|
| Units / notional / static DCA | +1 | 1 each | 998 | -0.5 | 999 |
| Weight / capped fraction / transition | +1.5 | 1.5 each | 997 | -0.5 | 999 |

The initial independent oracle incorrectly expected one contract from weight
0.2. Exact rational arithmetic gives
`floor((0.2 * 1000 / 128) / 0.5) * 0.5 = 1.5`. Engine output was correct.
The original failed assertion and wrong goldens remain retained; only the
derived oracle was corrected, never the inputs or financial outputs. All five
old packets were audited without rerunning their accounts. The incomplete
weights lifetime received a separately admitted new pair, not fabricated resume.

Every full equity, accepted-position, fee, funding, turnover, return, initial
margin, maintenance-margin and price path matches its independent expectation.
Terminal positions are flat; no liquidation or rejected orders. This is a
fee-bearing lifetime fixture, not evidence of profitability or market edge.

## Work, Ownership And Output

Observed across both original runs: **13 account starts, 13 strategy-dispatch
scopes, 13 execution crossings, 26 submitted commands, 26 committed nonzero
fills and 104 native metric-calendar steps**, including 13 opening observations.
These are actual producer rows, not counts derived from the request ceiling.
Target callbacks are N/A. The explicit unit remains
`target_metric_calendar_steps_including_opening_v1`, not canonical return samples.

The first successor account passes source/task linkage, native completeness,
actual work and independent money checks before the next seven. Original
native and complete public outputs precede accounting assertions; open-prefix
source/work snapshots remain immutable through capture close. Public and native
buffers remain stable, A/B numeric buffers do not alias, all six cache lifetimes
clear entries/resident bytes, and all backend weak references clear after normal
test-owned reference release. Retained output owners deliberately remain live.

Cold audit uses the complete inert numeric/public codec, verifies file hashes
and never executes the saved pickle. Original pickles remain additional custody.
Full native/public fields, dtypes, axes, nonfinite bits and error evidence are
retained within unchanged caps; no rendering or financial replay repairs them.

## Verification And Resources

227 distinct current pure tests, architecture, exact-wheel surfaces, original
five-account cold recovery, eight successor accounts and full 13-account cold
readback PASS. Historical 218-PASS/one-FAIL and earlier 223-PASS rosters remain
separate, not added into the current distinct count. The first harness failure
was an AST matcher confusing `json.loads` with unpickling; both original FAILs
and all command costs remain retained.

The successor sequence retains FD count 5, one thread and no children before
and after every route. Sampled RSS goes from 181,542,912 to 185,106,432 bytes
while outputs and allocator capacity remain retained. This is a bounded
two-call lifetime observation, **not a sustained RC12 memory-plateau or Rust
Arc-deallocation proof**. Timings/pilot forecasts are resource observations,
not a speedup or matched latency certificate. Exact cleanup bytes, peak owned
RSS, cumulative time and full protected-hash counts are in the machine index.

Only registered ignored inactive scratch is eligible for host-checked cleanup.
Source, original/failing packets, artifacts, data/alphas, environments and needed
offline dependencies remain. Fresh staging is required after cleanup.

## Remaining Scope

RC01 is closed only for the six declared immutable direct routes. It does not
inherit prepared cancellation, reactive/process lifetimes, intrabar, portfolio,
financial/package owners, checkpoint/output-cache obligations or sustained
resource measurements. Remaining R04/R05/R07, final installed artifacts and
Q121-16.8 stay open. No CI/release or default promotion.
