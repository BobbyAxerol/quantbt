# Queue, Output And Economic Admission

Status: **FORECAST_RECONCILED / CARRY_ECONOMICS_NOT_ADMITTED**.
This is the historical pre-integration round. The subsequently owner-approved
[risk-observation integration](RISK_OBSERVATIONS_REPORT.md) closes its stale-risk
blocker within the bounded contract; output/command and long-study gates remain
open. Keep the original measurements and failures below as historical evidence.
This is a local Q121-16.3 continuation, not phase completion or release approval.
Follow the [registration](queue_output_admission_registration.md) and
[unchanged study protocol](public_study_protocol.md). No optimizer was started.

## What Ran

`queue-output-fixed-controls-02` completes in 139.91s under its original 900s
guard, with exact non-profiling native candidate 004 and unchanged source pins.
There are 112 preparation-only windows (28 folds x IS/forward x two recipes),
all with original calendars and required source facts present. This is not
112 financial executions or data-provider/venue calibration.

The fixed roster has 24 new actual executions, plus reuse of two unchanged TA
first-fold receipts. It covers original first/middle/late windows, three forward
windows per recipe, full-development controls and one original 730D carry audit.
Preparation/control errors and old failed receipts are retained. No private
alpha, new data, Rust build or primary-environment replacement was involved.

## Accounting Comes Before Runtime Admission

Read-only review and literal controls reproduced two public sample policy gaps:
missing spot open could still close its matched hedge; a residual short after
spot exit had no recovery command. The owner approved a narrow correction.
Commit `b0af1ba` sells actual spot before reducing only excess actual short,
latches exit/retry state, retains unavailable/partial/rejected residuals and
prevents duplicate IOC requests at the same frontier. No engine, sampler,
Ridge, ranges, fee, sizing or financial accounting rule changed.
Commit `fdb6113` binds explicit recipe/provider/strategy version
`q121-public-carry-actual-exit-v2`, invalidating old history compatibility.
The bounded control economics below were measured after the exit correction,
before this metadata-only identity amendment. They remain retained original
measurements, not relabeled as a final-source full-study certificate.

Native tests then expose a distinct integration limit: the order-risk frame is
the explicit initial snapshot. Fresh financial NAV marks/FX do not refresh this
separate risk snapshot. After its 8-hour age limit, later exit orders are rejected
with `order risk valuation/profile unavailable`. A full-development carry
control has zero fills because its funding predictor is not ready until after
that risk snapshot expires. Do not interpret this as a valid carry calibration.

The core is enforcing its stale-input contract; this is not a demonstrated
arithmetic error or permission to enlarge age limits. Positive native exit and
partial-fill unit controls use an explicitly declared constant-price model
(price 100) with its own 8-day risk validity. They do not qualify the real-data 8-hour
profile. The separate original-profile test preserves its rejected-exit outcome.
An opt-in/versioned supported risk-observation source is required before carry
economics admission; its contract/implementation needs separate owner approval.

### Independent Original-Account Bridge

The real first 730D control is audited without generating another fill or adding
a balancing cashflow. Exact fill units/quote fees, 2,190 funding entitlements and
rounded payments, 2,201 posting rows and all 730 daily NAVs reconcile. Maximum daily
NAV difference is 0.0; integer counts match exactly. The independent check uses
original decimal source prices/rates, actual native fill quantities and the
declared 1e-8 currency quantum, not requested hedge quantities.

| Component | Quote Units |
|---|---:|
| Opening NAV | 20,000.00000000 |
| Funding | +14,386.69069814 |
| Actual quote fees | -1.59897240 |
| Spot appreciation plus short-perp unrealized PnL | +2.44800000 |
| Terminal NAV | 34,387.53972574 |

Terminal quote wallet is 32,385.99372574; remaining spot value is 56,246.319 and
short-perp UPL is -54,244.773. The remaining 15.3 ETH spot / -15,300 perp lots stay on the
account. Neither unclosed positions nor funding income is a closed-trade count.
This bounded bridge has no realized-close basis certification and is not proof
of strategy edge or a complete study's economics. In particular, correct
accounting of a held position does not fix the stale-risk trading limitation.

## Work Forecast

The shared original planner yields 28 monthly folds, 730D IS, and the original
2022-01 through 2024-04 OOS horizon. No shortened window, discarded flat day,
reduced trial budget, enqueued candidate or alternative route is used.

| Work | Per Recipe | Two-Recipe Planning Total |
|---|---:|---:|
| Mode 4 attempt slots | 3,584 | 7,168 |
| Logical full-IS plus one full-IS shard | 7,168 | 14,336 |
| Physical IS upper bound after certified exact-shard alias | 3,584 | 7,168 |
| Selected forward | 28 | 56 |
| Observer forward, cap 16 plus winner-union conservative bound | 504 | 1,008 |
| Native/meta continuous accounts plus selected audit replays | 4 | 8 |
| Mode 5 formal proposal upper budget | 256 | 512 |
| Mode 5 final account/audit | 2 | 4 |
| Physical account planning upper bound | 4,378 | 8,756 |

Total proposal planning ceiling is 7,680 if both representative Mode 5 controls are
chosen; this is not new authorization for extra optimizers. Actual attempts,
duplicate/feasibility prunes, evaluations, auxiliary work and labels remain
separate counters. Medoid selection requires no centroid auxiliary account;
there is no cross-candidate/fold account/RNG reuse or observer quota reduction.
The physical bound prices every slot as executed even though some actual
attempts may prune before execution. It excludes separately pending mutation/
source/qualification campaigns and failed-command retries.

With reporting lag, the calendar-only maximum is 15 fit-possible origins, first
at fold 13. This is not 15 valid/mature model fits. Eligibility/activity and complete
labels must still satisfy >=12 mature origins and >=12 paired evaluation origins
spanning >=365 days; no support is inferred from a monthly calendar alone.

## Runtime And Memory

Timing includes fixed control preparation, original execution and reduction.
The measurements are not adaptive search/model/reporting throughput benchmarks.

| Recipe | IS730D, Measured Range | Forward, Measured Range | Full Development Control |
|---|---:|---:|---:|
| TA | 0.117--0.217s | 0.042--0.085s | 0.192s |
| Carry | 4.39--8.80s | 0.222--0.245s | 15.606s, ZERO_VARIANCE/no fills |

The complete current fixed-profile extrapolation is retained in
`queue-output-forecast-final-v1.json`, not promoted into a target-study ETA.
TA work is about 493--873s account execution, with a predeclared 1.5 operational
headroom factor giving about 22 minutes planning allowance. Sampler/model/export
costs and unrelated qualification are not measured here. Carry's numerical
extrapolation is **unusable as the intended economic-study ETA** until risk
observations are fixed and representative controls are rerun. Current rejected
orders/zero-fill behavior understates the intended strategy workload.

Peak measured process RSS is 515,182,592 bytes (491.32 MiB), below 2 GiB. One financial
worker/numeric thread was used. This is not a full-WFO residency bound: pools,
history, models, trial/prune evidence and final accounts must also be budgeted.
The existing 900s command cap is not silently raised or bypassed with uncertified
full-WFO recovery. At the fixed current carry profile, even the conservative
per-fold work estimate is about 1,131s; it already exceeds that cap.

## Output Forecast

Lossless measurement preserves the complete undefined daily evidence:

| Payload | JSON | Gzip With Exact Roundtrip |
|---|---:|---:|
| One 730D undefined financial outcome | up to 43,006 bytes | up to 3,426 bytes |
| One 1,582D undefined full-development outcome | 92,423 bytes | 6,629 bytes |

These are payload samples, not complete trial-table or archive-writer sizes.
A declared 8 KiB/attempt lineage reserve plus the largest observed payload gives
241,391,872 bytes planned JSON or 77,511,936 bytes planned lossless storage for
the attempt ceiling. Existing retained evidence at reconciliation adds
25,427,968 bytes: 102,939,904 bytes (98.17 MiB) **before** final audit buffers,
history/model exports, logs and qualification receipts. This conservative
planning model therefore does not fit the current 64 MiB retained limit; it is
not a measured 98 MiB archive or a mathematical worst-case bound.

Do not make it fit by dropping bad/undefined attempts, daily evidence, winners
or required observations. Use existing common revision checkpoints once,
snapshot/model IDs rather than recursively duplicated histories, and one
canonical copy of each exact account array with lossless encoding. Reconcile
complete writer size after the economic profile is correct. Any remaining cap
or timeout amendment needs explicit owner approval; none was applied here.

## Receipt And Gate Status

All local evidence paths are under `.maturin/q121-16-3/attempt-001`.

| Invocation | Disposition |
|---|---|
| `queue-forecast-unit-01/02` | Four tests pass; 01 has narrow TOOLS_ONLY scope, 02 pins full test source. Original policy-gap detection is preserved. |
| `queue-carry-exit-oracles-01` | FAIL_RETAINED: four desired original-profile exits reject on stale order-risk frame; not changed to PASS. |
| `queue-carry-exit-diagnostic-01` | FAIL_RETAINED with explicit rejection reasons, before any optimizer. |
| `queue-carry-exit-oracles-02` | 21 PASS: literal policy plus constant-price native exit/partial accounting and original-profile stale rejection. Not real-profile economic promotion. |
| `queue-output-fixed-controls-01` | FAIL_RETAINED before finance: calendar-only engine construction omitted its required scorer callback. |
| `queue-forecast-tools-03` | Five tests PASS including fail-closed planning-only scorer. |
| `queue-output-fixed-controls-02` | Bounded execution/measurement PASS; 24 actual accounts, 112 preparation windows, no optimizer; economic admission remains blocked. |
| `queue-output-reconcile-01` | Original receipt/log hashes and independent bridge reconciled; output says NOT_ADMITTED. |
| `queue-source-python-regression-01` | 514 PASS / 34.80s pytest, before the explicit recipe identity amendment. |
| `queue-source-python-regression-02` | 515 PASS / 37.56s pytest, current versioned recipe and exact native binding; no Rust source change/rebuild. |
| `queue-source-architecture-02` | Architecture PASS on the same current source pins as regression-02. No threshold increase. |

The current regression and architecture receipts share source-pin SHA-256
`ecf9d624d7a60f6d683c7a5b8dbd8846adfb3116231cc62899d4d542d8711fbe`.
The unchanged native candidate is bound to wheel SHA-256
`40cf9f192d5d0764907917314ef186ce0c4ee435aab408331fcca3d559599576`.
Earlier 382 Rust unit tests are reused unchanged evidence, not new tests added
to the current 515-test count.

## Cleanup

[Terminal cleanup](../../maintenance/Q121_16_3_QUEUE_ADMISSION_CLEANUP.md)
checks 148 host PIDs and 5,118 protected files, with no busy owner or hash
mismatch. It removes only the inactive restored-native staging, pytest scratch
and owned Numba cache. Immediate available-space recovery is 5,251,072 bytes
(5.0078125 MiB). Artifacts, source facts, all failed/passing evidence and the
primary/offline environments remain. No service was stopped. A future native
run must restore the exact wheel staging before execution.

### Required Next Decision

1. Approve and qualify an explicit risk-observation integration, preserving stale/
   missing/future rejection and old fixed-frame behavior; do not fabricate fresh
   timestamps or weaken margin checks. Current pending request is separate from
   the already-approved public exit correction.
2. Reuse completed accounting/source evidence; rerun only controls invalidated
   by the corrected risk profile, then finalize runtime/output admission.
3. Reconcile long command/output budgets before the registered 128-attempt/fold
   studies. Keep initial worker count one; no unsupported whole-WFO checkpoint
   recovery or automatic longer guard. Phase 16.3, later phases and release stay open.
