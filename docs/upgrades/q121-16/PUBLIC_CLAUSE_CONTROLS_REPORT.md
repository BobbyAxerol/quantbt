# Public Clause Controls And Base Mode 5 Caller Qualification

23 November 2026 UTC. Existing Q121-16.8 completion, not a new phase.
[Admission](PUBLIC_CLAUSE_CONTROLS_ADMISSION.md),
[source amendment](PUBLIC_CLAUSE_LINEAGE_SOURCE_AMENDMENT.md),
[structured result](public_clause_controls_result.json).
Guide: [Q121-16](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16).

## Actual Installed Execution

Five once-only public financial controls ran on a fresh outside-checkout target:
core1.2.1 wheel `8eeb1d3f`, native0.4.4 wheel `d8f8c07a`, API0.4/ABI0.5.
Complete member/RECORD/origin/request hashes were verified before and after use.
The sdist-derived core is byte-identical but was not separately executed here.
No artifact build, optimizer proposal, model fit, external data or native retry.

| Control | Actual result | Meaning |
|---|---|---|
| C01Q, equal contract quantities | Lots+5/-3; gross PnL-6; fees1.98; cash/NAV992.02; flat | Multipliers1/2 make equal quantity economically non-neutral. |
| C01E, equal underlying exposure | Lots+10/-3; gross PnL0; fees2.64; cash/NAV997.36; flat | Multiplier-aware quantities neutralize this common price move, not transaction costs. |
| C02, incomplete TWAP | One of five lots filled; completion20%; Incomplete/DEADLINE_INCOMPLETE; quote19,900/base1/NAV20,000 | No late fill, hidden reserve/debt or undeclared market escalation; owned residual asset is retained. |
| C03, delayed receipt | Fill at10, receipt12; earlier base knowledge0, later5; quote19,500/base5 | The actual public callback/getter respects its received frontier. |
| C04, future-price mutation | Price100 to101; quote19,495/base5; exactly identical callback prefix before12 | This fixed getter's earlier projection does not depend on the future fill-price change. |

The two package accounts use opening1,000 quote and currency quantum0.01.
Their per-fill fees in currency counts are `[30,60,36,72]` and `[60,60,72,72]`;
all eight signed position transitions and both18-row monetary journals
reconcile. These are literal synthetic linear-contract/accounting controls,
not profitable-arbitrage evidence, a new sizing policy or exchange calibration.
The1% one-way fee is deliberately modeled for exact arithmetic.

For capacity0.50, steps0.06/0.10 and contract-quantity ratio1, the public exact
numeric preflight produces common0.30, lots5/3 and residual0.20. Sequential
independent flooring produces0.40, which fails the first leg's exact0.06 grid
before an account is constructed. An invalid fractional order was not submitted
and then relabeled as a native business rejection.

Equal economic exposure instead requires contract ratios1/0.5 and common
exposure step0.60. Capacity0.50 is infeasible and starts no account. C01E
separately admits capacity0.60. No automatic ratio/beta fitting or new planner
was introduced. This distinction is the requested unequal-multiplier
composition, not an assumption that equal contracts mean a hedge.

The public route is the existing native-currency financial order endpoint and
package DAG. No independent Python account or requested-quantity PnL proxy.
All eleven actual fills,62 monetary posting rows, fees, final buckets and
eight position transitions were retained. C02 leaves one owned spot unit,
not a forced close or a closed-trade win. Terminal NAV does not create Sharpe
or a canonical return panel; public performance remains unavailable without one.

## Saved Output And Causality

Full public/native/input/error-capable custody precedes oracle assertions.
Cold audit decoded the complete saved numeric buffers and callback/summary
graphs without recreating a native account; saved/live projections match.
Ten distinct cold mutations of cash, fee, false completion or early knowledge
are rejected. They are not ten extra financial experiments.

Both callback controls actually record base knowledge0 at times4/9/11 and5
at12/12/13. Duplicate receipt-clock callbacks are not duplicate fills. The
entire recorded prefix before12 matches between the two saved controls.
This proves the fixed public getter/caller slice, not every context field,
arbitrary user callback or universal no-leakage. The separate native actor-clock
witness remains complementary; no venue-latency claim is inferred.

Maximum complete native output is134 arrays,38,231 header bytes and5,859
numeric bytes, within unchanged256-array/256KiB-header/4MiB limits. Financial
and public JSON caps also passed without dropping fields. Observed maximum
financial worker RSS189,009,920 bytes and approximately5.3--5.6 seconds per
guarded command include interpreter/bootstrap/capture/oracle work, not a
matching-speed benchmark or a native-only latency distribution.

## Correct Mode 5 Caller, Without Repeating The Wrong Study

The existing installed cross-mode example dispatches the continuous override;
it cannot establish base reset-flat `_observe_point` forwarding merely by being
run again. Seven named runtime/scoring/lineage/endpoint/evaluation module bytes
match retained core3d7fce69, current8eeb1d3f and source. Existing continuous
consumer evidence remains reusable in that stated scope; the source identity
comparison does not retime an old binary or invent an enabled-lineage run.

27 new source-only cases execute the pinned actual base method and generation
owner function with recording preparation/strategy/scoring doubles. They check
three configured windows in intentionally nonchronological order, each window's
own ordered generation tuple, inclusive cutoff/reset-flat folds, and search,
local-probe and selected-audit scoring scopes. Missing/inactive/foreign owners
produce empty generations. Mutation and failure-propagation controls also pass.

The current base contract uses candidate_is for these three calibration
observations; selected audit is not silently relabeled selected_replay. This
qualifies the specific caller/plumbing assertion, not a new financial study,
Ridge result, sampler superiority claim or entire Mode5 procedure.

## Qualification Counts And Limits

38 current pure cases PASS:seven request/grid/economics checks, four current
writer/custody checks and27 base-caller cases. Three earlier writer checks and
their source bytes remain historical, not added to38. Source review caught a
plain-request hash versus full graph hash mismatch before staging or finance;
the writer now preserves both representations and tests canonical identity and
overflow retention. No failed financial account was retried.

The five native controls ran through the once-only harness, not by rerunning
the authored native pytest wrapper. That wrapper is a future regression command,
not four additional claimed pytest PASS nodes. All current production640/Rust463
members and exact artifacts are unchanged. Tests add evidence, not a new engine.

Named T03/E121-03/T40/CAU-04 public slices and the ECO-07 base-caller gap are
now evidence-backed in these scopes. Whole-row310-record/734-field/96-work-package/
five-manifest acceptance, remaining current applicability and final handoff
still require reconciliation. Preserve R04 historical UNKNOWN, strict R05
INCONCLUSIVE, old failures and accepted observed/calibration limits.16.6 is
not reopened;16.7/16.8 remain open. No CI, push, release or default promotion.

Final architecture/docs/privacy/source readback and host custody are indexed by
the result. Two complete inherited protected hash reads bracket exact inactive
scratch/target cleanup; source/artifacts/all receipts/data/alphas/environments/
offline tooling remain. A removed target requires fresh staging for future use.
