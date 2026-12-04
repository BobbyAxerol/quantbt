# Native Event Net Outcomes: Public Qualification

19 November 2026 UTC. Baseline `c9ea9cb`; one narrow Python reporting-registry
repair is included. [Admission](EVENT_OUTCOMES_NATIVE_ADMISSION.md),
[source contract](EVENT_OUTCOMES_CONTRACT.md),
[machine index](event_outcomes_native_result.json).

## Result And Scope

Twelve original public Rust chronological V4 accounts and twelve complete cold
readbacks PASS on one new default native0.4.4 wheel. The actual endpoint return
now carries native fill/cost-basis/funding facts into official
`full_report()["closed_outcomes_v1"]`. No account is re-executed for rendering
or cold audit; no optimizer, private alpha or old research study ran.

These are six-bar synthetic execution/accounting controls, not evidence that
an alpha is profitable, robust across market regimes or venue-calibrated.
Full P0--P3, Q121-16.7/16.8 and installed core/native-pair qualification remain
open. No default promotion, CI, push or release is authorized by this result.

## Actual Financial Results

Every account starts at1,000 USDT with leverage2, one-way fee0.0004, no
slippage and explicit V4/OLHC clocks. Funding is enabled only in its two cases.
The multiplier case uses10; all other instrument multipliers are1. Every
intermediate equity, inventory, fee, funding, IM/MM, fill and native fact is
checked, not only final equity.

| Control | Final Equity | Fees | Funding Cost | Closed Net PnL | Closed / Wins |
| --- | ---: | ---: | ---: | ---: | --- |
| Long | 1009.916 | .084 | 0 | 9.916 | 1 / 1 |
| Short | 1009.924 | .076 | 0 | 9.924 | 1 / 1 |
| Gross break-even | 999.920 | .080 | 0 | -.080 | 1 / 0 |
| No fill | 1000.000 | 0 | 0 | 0 | 0 / 0; rate undefined |
| Scale-in / partial exits | 959.680 | .320 | 0 | -40.320 | 1 / 0 |
| Reversal | 1029.748 | .252 | 0 | 29.748 | 2 / 2 |
| Multiplier10 | 1099.160 | .840 | 0 | 99.160 | 1 / 1 |
| Two symbols / open residual | 1049.712 | .288 | 0 | 19.832 | 1 / 1; one still open |
| Positive funding | 1098.160 | .840 | 1 | 98.160 | 1 / 1 |
| Negative funding | 1100.160 | .840 | -1 | 100.160 | 1 / 1 |
| Prior winner then liquidation | 0 | .844 | 0 | Unavailable | Whole trade report unavailable |
| Score retention | 1009.916 | .084 | 0 | Unavailable | Audit source not retained |

The gross break-even is a **net loss**, not a win or net break-even. Four
scale-in/reduction fills form one losing position episode. Reversal splits the
single actual fill fee between its closing and opening quantities, producing
two correct episodes rather than three fill-based trades.

The two-symbol account retains a short3 B position: open realized net is-.12
and open unrealized is30. Closed net19.832 plus that residual gives total
account profit49.712. It is not silently flattened or counted as a closed win.

Liquidation retains three actual fills, not an invented fourth exit. Its final
open inventory loses1881 at the actual gap price1; pre-liquidation equity is
-871.844 and the native zero-equity convention separately adjusts+871.844.
The initial winner is not selected as a biased whole-scope100% win rate. Account
money reconciles while the whole closed-trade report remains unavailable.

Audit and score have identical full equity, positions, fees, funding and margin
paths in the matched control. Score does not acquire fabricated closed outcomes
from those paths. No exact intrabar holding instant or closed-action roster is
invented; units are net **closed position episodes**, not orders or bars.

## Source, Artifact And Output Proof

- 330 current affected Python source/reporting tests PASS, including four new
actual-source official-report tests; earlier326 is not added again.
- 37 current harness/cold-oracle tests PASS; earlier34/35 rosters are not summed.
- 697 engine and211 FFI nodes are dependency-reused only after exact unchanged
Rust hashes. Their test binaries/rosters remain in the source qualification.
- One offline non-profiling default wheel, SHA-256
`c65aeaecdc1cd169f9bbb69b4354e67d68f636501f7de3fe6a96cec9c8eee2a2`.
RECORD, source/output seals, extension origin, capability and three versioned
class methods PASS before finance. The main environment is not overwritten.
- Complete native payloads and public returns are stored before assertions;
the cold audit checks their hashes and unchanged native/public output caps.
The machine index records measured maxima and final custody/cleanup.

## Findings And Retained Failures

The source-only producer tests had missed a real integration defect: the
official report registry recognized FillReplay/intrabar but not the new event
source. A failing no-account reproducer is retained; the one-line registry
addition plus four real-source report tests closes that gap. Accounting,
native execution, objectives and estimators are unchanged by this repair.

Harness recovery corrected a public config field lookup and normalized relative
source-manifest paths; the latter prelaunch failure spawned no producer. The
first public request was correctly refused before any native owner because the
fixture redundantly set generic `NEXT_OPEN` instead of using only the named
V4 clock. Its complete failed packet/debit remains. Only that generic override
was removed, with explicit config preflight and a new sealed surface before
execution; prices, quantities, fees, margin and financial expectations stayed.

Totals are **13 attempted public requests, 12 actual native accounts, one
retained no-account preflight failure**. The twelve completed accounts were not
rerun. Original FAIL receipts are not converted into PASS. Historical source
custody failures and conservative charges also remain in their parent evidence.

## Cleanup And Remaining Work

Only this lane's ignored inactive compiler/extracted-consumer scratch is
eligible for removal, after host PID/FD/maps inspection and two full protected
hash passes. Exact wheel, packets, receipts, source versions and all failures
remain. See the machine index for actual freed bytes and terminal custody.

This qualifies the bounded source capability on the original public route,
not every execution family, whole WFO, current performance/mature meta/soak,
final installed core artifact, or release. Older wheels and unsupported,
partial or truncated sources still report unavailable explicitly.
