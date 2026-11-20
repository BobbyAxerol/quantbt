# Terminal Scalar Calendar: Actual Runtime Admission

Baseline `061ef81`, [Q121-16.7](../../../upgrade/implement.md#q121-16-7), under
the [completion authority](COMPLETION_EXECUTION_CONTRACT.md) and
[detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
Previous goal turn is PROGRESS: source fix and exact native qualification,
not completed actual runtime or whole-phase qualification.

## Identity And Reuse
Use only the qualified c02dc97b9127374f798e9569167626a5c9bbd962b66f4e3dcc26229516d44f76
default-release native wheel. Fresh stage/RECORD/origin/handshake and zero-account
input ingress before execution. No rebuild. Reuse the saved original 32-hour
every-bar liquidation as a comparison witness only after exact Rust input-map,
legacy reducer production-prefix and narrowly inverted call-site patch checks.
That is bounded cross-artifact evidence, not a claim all old studies remain valid.

## Literal New Work
Eight native dispatches/nine account slots, no optimizer/fit or automatic retry:

| ID | Runtime and purpose | Expected account/metric work |
|---|---|---|
| sparse-off | Scalar, capture default off | 3 account steps; work unmeasured, not zero. |
| sparse-on | Same scalar with capture | 3 account steps, 32 real metric visits. |
| block-on | Block, capture | 3 account steps, 32 real metric visits. |
| batch-mixed | Candidate 0 liquidates; candidate 1 explicitly fails at bar 0 | 3/1 account steps and 32/1 metric visits; failed prefix remains failed. |
| offset | Sparse window [5,14), liquidation at 7 | 3 account steps, 9 metric visits, only requested timestamps. |
| offset-mutation | Same window, change OHLC before/after it | Same decisions, account and metrics; no future/past-window leakage. |
| audit | Sparse public audit, no scalar reducer | 3 account steps; public terminal paths padded to 32, no fictitious metric unit. |
| cancel-tail | Sparse 1,000,000-hour scalar fixture | Liquidation at 2; cancel during metric-only tail, retain exact prefix. |

Economics retain the existing fixture: capital 1,000, quantity 20, next-open
price 100, leverage 5, multiplier 1, one-way fee .001, MM .005, zero slippage/
funding, lot .001. Low 1 at the third executed bar liquidates under the existing
modeled OHLC convention. Expected terminal equity 0/fee 2/turnover 2,000, one
entry fill and flat inventory. No venue liquidation claim. Offset changes only
the declared account window; all other 32-bar fixture prices are 100.

Cancellation uses exactly one auxiliary control thread, not another financial/
numeric worker. An on-liquidation callback starts a 5 ms delayed cancel request
through the dedicated token; the native tail releases the GIL. Timing alone is
NOT a witness: require liquidation observed, physical steps 3, 3 < actual metric
visits < 1,000,000, certified 64-visit check boundary, FAILED/PREFIX owner and no
successful result/coverage. Otherwise retain INCONCLUSIVE/FAIL and do not retry.
Keep a complete calendar receipt (finalized owner) distinct from unfinished
legacy reducer finalization. Cancel/reset must not alter retained snapshots.

## Preparation, Capture And Oracles
Source/pure/negative gates and architecture; exact stage and no-account input
manifest before the first pair. After the off/on pair passes cold accounting/
metric/full-output checks, execute only the six unused cases. Seal exact input
generator, row, declared dimensions and actual input digest before each account.
The large synthetic cancellation market is completely specified by immutable
generator/clock/constants plus actual full input hash; do not serialize it as a
small public output or pretend a small-output cap bounds market inputs.

Save debit and complete raw/public/error/owner/work snapshots before assertions,
then reset once and verify detached output/capture/raw custody. Independent cold
money/calendar/probe checks and hand-derived offset Sharpe, plus all legacy
score fields against the qualified full-calendar reference. Compare full
deterministic off/on and mutation outputs, excluding only predeclared timing/
physical sidecars. Audit retains complete paths; no output stripping or rerun.
Independent writer may edit only local oracle/tests with <=2 MiB source reads;
no tests/accounts/native imports in the worker. Freeze before gates/runtime.

## Budgets And Exit
Lane `.maturin/q121-16-7/attempt-001/terminal-score-calendar-actual-01`.
20 November UTC; hard stop 02:30. <=1,800 command seconds including 180 for
publication; <=120 seconds per account/preparation step. One financial worker/
numeric thread; source RSS<=512 MiB, native/preparation<=2 GiB; scratch<=256 MiB,
retained<=96 MiB, disk>=5 GiB+remaining peak and RAM available>=512 MiB. Main
source analysis<=24 MiB, sidecar<=2 MiB; hash streaming separately accounted.
Native packets keep 256 arrays/256 KiB header/4 MiB raw arrays; public outputs
<=2 MiB, summaries<=256 KiB. Persist overflow/error, never truncate to pass.

Preserve all prior failures/accounts/artifacts and owner plan hunk. Parent custody
is terminal-score-calendar-native-01's final protected delta. Archive exact
preimages; host owners/two protected hash passes and exact inactive scratch
cleanup before local commit. No core/Rust/math/default change, financial study
replay, network, CI or release. Actual direct controls cannot substitute for
process/WFO/whole-six-counter, remaining16.7/16.8/P0--P3 or installed-pair proof.
