# Regime Intelligence Quick Preflight

`QuantBTDiagnostics.preflight_quick` is an opt-in, read-only qualification step
for one completed account and one caller-published regime axis. It returns an
immutable `Record` describing which requested outputs have the evidence they
need. Metric calculations use the canonical account owner,
`QuantBTDiagnostics.prepare_returns`. Use [Quick metrics](RI_QUICK_METRICS.md)
to compute the supported state views. Use the [Quick dossier](RI_QUICK_DOSSIER.md)
to render and export them with their coverage. [RI-02 plan](../../upgrade/implement.md#ri-02)

## Inputs And Rights

Use an exact APF `RunKey`, `APFPlan`, one `QuickContextV1` and a current
`AccessPolicy`. For a completed-close trend-efficiency context, use the
[Quick tape producer](RI_QUICK_EFFICIENCY_TAPE.md). Built-in in-memory,
directory and trusted resolver sources
authorize the pinned account manifest and its declared source revisions before
loading its tables, including duplicate archive copies. Both plan and policy
must permit the account at the requested cutoff. Quick accepts descriptive
and independent-validation use. Account evidence roles remain in the plan
metadata. `strict_OOS` requires independent-validation access, and `holdout`
requires its own holdout access.

The permissions registry should grant the actual sealed account manifest
identity and one `QuickSourceAccessV1.bind(...)` identity for each of its
declared source revisions. The revision binding includes the account identity,
source ID/revision, role, interval and readiness. A source-revision
correction requires the corresponding current grants. Each published
`QuickStateV1` declares its registered dependency witnesses. The publisher
provides the complete dependency closure. `QuickContextV1.witness(row)`
binds the state to its axis and scope as well as to the dependency identities.
Grant only the matching publications and source dependencies. A hash is a
content reference and requires a grant from the existing policy owner.

```python
from quantbt.diagnostics import DirectoryEvidenceSource, QuantBTDiagnostics

# plan, run, current_access, account_source_access and published_context
# come from the registered evidence and access configuration.
service = QuantBTDiagnostics(DirectoryEvidenceSource(archive_root))
preflight = service.preflight_quick(
    run=run,
    plan=plan,
    access=current_access,
    source_dependencies=account_source_access,
    context=published_context,
    path_kind="CONTINUOUS_ACCOUNT_ATTRIBUTION",
    outputs=("QUALIFICATION", "STATE_NET_PNL", "EPISODES", "CLOSED_ACTION_RECOVERY"),
)
decisions = preflight.data["outputs"]
```

The content identity binds the pinned account, plan and selected state
publications. The usage identity binds the current policy and cutoff to the
dependencies used. Call preflight with the current policy after a reload or
before reuse. A stored or displayed preflight record cannot authorize a
consumer on its own. Existing non-Quick diagnostics keep their own usage
contracts.

## Timing And Output Scope

A state observation has a start, end, revision-known time, delivery time and
sequence, and an exclusive expiry. Use a shared producer microstep order when
the state delivery and account mark occur at the same instant. The
`START_ASOF` binding admits delivery keys strictly earlier than each period's
opening mark key. A completed 4h or 8h observation first becomes eligible
after its recorded delivery. Corrections apply at later eligible openings
and preserve the underlying observation interval and expiry. Before delivery
or after expiry the label can be `UNKNOWN`. No earlier state is restored when
the latest one expires.

The approved tuple uses a sealed continuous physical account, an explicit
no-external-flow attestation, a single currency/numeraire and capital
segment, and the complete observed UTC valuation grid. Unsupported
flow-enabled, FX, reset and incomplete valuation cases have reason codes.
Score-only evidence cannot supply an account path. Missing closed-action
rosters affect the action output only.

`compute_from_existing` indicates that the input meets the structural
preflight. The canonical panel still owns row-level validity. For example,
with NAV `100→0→0`, the terminal simple return is −1 and the monetary loss
is −100. The terminal log return and the following zero-denominator return
are unavailable. Preflight leaves those distinctions to the canonical owner.
It never creates interim valuations, runs a strategy or changes retention.

## Original Reporting Populations

For one eligible no-flow account, `freeze_quick_report_populations` binds a
completed `BacktestResultV2` and its explicit `ReportingRequest` to the
authorized APF bundle. The reporting request can carry original typed
execution observations. The existing completed-outcome owner supplies the
closed trade and closed action groups. Set `ready_ns` to the actual earliest
publication of the derived inventory, including the readiness of its sources.

Register the resulting record in an `EvidenceCatalog`, bind its exact digest
to the account role and publication clock with `bind_regime_evidence_source`,
then supply `population_catalog` and `population_ref` to `preflight_quick`.
The opt-in outputs are `REPORT_ACCOUNT_PERIOD`, `REPORT_EXECUTION`,
`REPORT_CLOSED_TRADE` and `REPORT_CLOSED_ACTION`. Their metrics carry
separate reporting contracts, input identities and sample counts. Missing or
invalid populations receive their own disposition. A closed action count
certifies its reporting population. Recovery analysis still requires its own
eligible action and valuation evidence. The inventory supports descriptive
preflight at its registered cutoff. [Phase evidence](../../upgrade/implement.md#ri-follow-on-p01-populations)

An audited, complete `NativeFinancialReplayResult` can supply the closed
action group for the V4 owned native spot cash profile. Provide a reviewed
no-flow bundle for one physical account with its exact opening and closing NAV
marks, account, currency and original result revision. The action owner supplies
the predeclared package roster, completion receipts, signed integer cash amounts
and native currency quantum. Pending and rejected packages stay in the roster.
Signed closed-action cash becomes available at the original receipt cutoff.
The inventory distinguishes audited posted fees from fees allocated to closed
actions. Posted fees and pending obligation identifiers are diagnostic ledger
facts. The delivered-fill roster uses the client receipt clock. The same
inventory and cutoff apply to the registered archive.

For a finalized native V2 stream, pass its exact original request tuple as
`original_stream_requests` to `freeze_quick_report_populations`. Use
`(request,)` for one admission and `(root, suffix, ...)` in admission order
after append or cold restore. The reader verifies each admitted request against
the native witness and uses the restored owner's own result identity. It
publishes the same inventory schema and keeps physical postings and client
receipts at their separate clocks.

This profile only provides `REPORT_CLOSED_ACTION`. Its archive grant binds the
exact bytes, role and clocks approved by the custodian. A grant for a different
artifact requires a new custody decision. Use only the reviewed archive digest
when asking Quick to reproduce this evidence. All reads operate on the retained
result and archive. [Qualification scope](../upgrades/CONVERGENCE_ACCEPTANCE.md)

## Mechanism evidence

Request any of the following output IDs to inventory evidence on the same
authorized account. `analysis.qualification.mechanism` in a Quick dossier, or
`mechanism` directly in the preflight record, contains the requested inventory
and its scoped `ABSTAINED` disposition.

| Output | What the sealed Quick bundle can show | Readiness blocker on the admitted account |
| --- | --- | --- |
| `PARTICIPATION` | Total marks and marks carrying event references | `PARTICIPATION_EVENT_ROSTER_REQUIRED`. Attempt, acceptance and fill rates require the eligible decision population and the recorded lifecycle. |
| `REALIZED_EXPOSURE_TIME` | Opening mark sample counts and the presence and row count of any detached exposure table | `REALIZED_EXPOSURE_INTERVALS_REQUIRED`. Exposure-time requires effective intervals, a declared measure and unit, and coverage. |
| `COST_ATTRIBUTION` | Declared fee, carry and settlement revision counts | `RECONCILED_COST_POSTINGS_REQUIRED`. Component economics require reconciled postings with economic and availability clocks and a bridge to net NAV. |

The exposure inventory distinguishes missing, reported zero and reported
nonzero samples. `late_reported` is the subset of reported samples whose
availability follows their mark. The closing mark is outside the opening
population. Detached exposure rows are counted as retained evidence without
qualifying their content as effective intervals. Event references and
revision declarations identify evidence to look for. Zero references or
declarations describe the archive's coverage. Account-level inventory uses
no state alignment of its own.

Each inventory pointer is relative to the sealed bundle identified by
`binding.evidence_id`. When requested with existing Quick metrics, the
mechanism blockers remain independent of PnL, returns and episode coverage.
An out-of-scope account retains its account blocker and an empty inventory.
[RI-05 plan](../../upgrade/implement.md#ri-05)

### Registered opportunity lifecycle

Use the existing mechanism reader for a catalog-bound
`quantbt.ri.opportunity_lifecycle.v1` source with a current diagnostic grant.
The producer registers the account, profile, price basis, per-leg units,
reference and common horizon. It assigns immutable source event IDs and a
sequence to lifecycle facts, and declares environment and policy eligibility
independently.

```python
result = diagnostics.analyze_regime_mechanism(
    access=access,
    context=None,
    catalog=catalog,
    evidence_ref=catalog.ref("opportunities"),
    opportunity_as_known_ns=decision_cutoff_ns,
)
```

The report includes an event-availability view at the requested cutoff and
a matured view at the current grant's cutoff. It counts registered roots
once and preserves revisions, cancellations, replacement orders, fills and
unwinds. Each leg retains its own unit. A fresh root can reopen a registered
predecessor after expiry. Opportunity maturity and remaining financial
obligations occupy separate fields. Missing or censored outcomes stay in
the roster, with an explicit scored completion denominator.

The producer supplies signed fee and carry amounts, authoritative net and
cash settlements at the common horizon. The reader checks the economic
residual and publishes a full-cohort net only when every origin reconciles.
Arrival and decision estimates remain visible, with a decomposition blocker
for the quote-to-cash difference. The registered comparison uses one
declared currency, profile and horizon. The current development qualification
and native source gaps are recorded in the [phase report](../upgrades/ri/ri-next-local-p03-opportunity-lineage.md).

### Completed native close-ingress accounts

For one completed, no-flow, single-symbol linear account on the modeled
Rust close-ingress route, use `native_close_account_bundle` to seal the
original account marks. Bind the account manifest's valuation revision
to the original native trace fingerprint. Seal the independent opportunity
population with `register_native_opportunities` before executing the
registered orders. Include opportunities with no order and identify
reduce-only lifecycle orders separately.

`freeze_native_close_mechanism` in
`quantbt.diagnostics.regime_native_mechanism` joins the original completed
account to that roster and the exact regime context. Authorize its bytes,
interval and availability through the existing catalog, then call
`QuantBTDiagnostics.analyze_regime_mechanism`. Modeled `CLOSE` events and
booked position checkpoints certify interval exposure, while the original
accounting ledger supplies gross PnL, fees and recognized funding. The
scope requires immediate market order dispositions and one continuous
account. Profiles with intrabar fills, active borrowing, liquidation or
separate settlement economics need their own witnesses.
[Original native witness and limits](../upgrades/ri/ri-native-capture-custody.md)

### Native close transition and recovery

Use `register_native_transitions` from
`quantbt.diagnostics.regime_transition` to register the ordered event
roster, account key, axis, role and common horizons before the first
lookback. Retain the original V5 lifecycle fill facts with
`freeze_native_close_mechanism(..., include_transition_facts=True)`.
Grant the registration and the mechanism source by their exact digests
and availability clocks. Pass the registration reference as
`transition_plan_ref` to the existing
`QuantBTDiagnostics.analyze_regime_mechanism` method.

The reader uses the existing Quick state vintages, APF account marks
and native recognition postings. It includes fees and funding once
on `(opening, closing]`, preserves fill, fee and funding identities,
and distinguishes overlapping windows, late states, competing exits,
censored follow-up and missing marks. The recovery threshold is the
account's high-water mark strictly before the anchor. Calendar time and
close states use the original mark and delivery ordering.
The calculation is descriptive. The report abstains from a
counterfactual claim. [Qualified fixture](../upgrades/ri/ri-native-transition.md)

Set the optional `transition_cost_model_ref` to compare booked fee and
carry components with a pre-event model on that same post window. The
separate catalog record `quantbt.ri.native_transition_cost_model.v1`
binds the exact `transition_plan_id`, `model_id`, `currency`, and cost
`basis="NET_RECOGNIZED_FEE_AND_CARRY"`. Its `rows` retain each
`transition_id` in registered order, with `starts_ns`, `ends_ns`,
`available_ns` and a signed `expected_cost` or null.

The report uses the negative sum of the signed owner fees and carry as
observed cost. It records that amount, the model estimate, and a
difference only for supported matched windows. Stopped, overlap-excluded
and censored windows keep their original dispositions. This comparison
leaves account PnL, the recovery cohort and policy conclusions intact.

### Age and competing recovery

Pass `recovery_as_known_ns` and the current grant to
`QuantBTDiagnostics.analyze_regime_mechanism` for an exact
`quantbt.ri.recovery_cohort.v1` catalog reference. The evidence declares
one account, regime axis and raw or confirmed onset clock. It carries
the episode window, fixed mark cadence, registered price and cash targets
and source references for each campaign and competing terminal event.

The age summary conditions on the prior observed survivors at the known
age. It reports empty and sparse cohorts, lower bounds for unknown onset,
and descriptive probability bounds with censored support. Campaign recovery
retains pending, missing, competing and censored outcomes. Market price can
cross its reference after a campaign stops. A cash recovery crossing uses the
original cost-adjusted path before the competing terminal event. Excursions
require a qualified continuous campaign-mark source.
[RI recovery qualification](../upgrades/ri/ri-next-local-p06-recovery-cohorts.md)

### Retained funding and terminal closeout

`freeze_regime_funded_lifecycle` accepts an original paid linear native
result with retained carry chronology and funding cash operations.
`freeze_regime_liquidation_lifecycle` accepts an original completed Rust
event result with terminal account facts. Pass the registered scope and
publication clocks to the freezer, bind the saved record's exact bytes
with `bind_regime_evidence_source`, and grant that source through an
`EvidenceCatalog`.

Use the existing mechanism reader with the matching regime context and
the current diagnostic grant.

```python
report = diagnostics.analyze_regime_mechanism(
    catalog=catalog,
    native_lifecycle_ref=catalog.ref("owner-lifecycle"),
    context=published_context,
    access=current_access,
)
```

The funding view retains entitlement, booking and cash settlement clocks.
The entitlement view allocates the amount eventually paid for the original
episode. Booked PnL records it once at settlement. The state lookup is
strictly earlier than each event because the retained carry and state
tapes have no shared intra-timestamp sequence. The report records exact
native counts and unit quantum.

An eligible forced-closeout source returns the validated completed
liquidation episode. A non-fill termination retains actual fill count,
terminal equity and an unavailable outcome reason. Participation and
continuous exposure require their respective original rosters.

### Matched exposure reference

Pass a `RegimeExposureReferenceV1` as `exposure_plan` to
`QuantBTDiagnostics.analyze_regime_mechanism` with an exact registered
`EvidenceCatalog` reference. The plan names the mechanism, comparator,
falsification criterion and optional original reference run with its
valuation grants. The artifact binds both account evidence IDs, the
plan, axis, scope and a common authoritative net cost basis. The
reference comparison requires a common account clock, currency,
opening capital and execution profile. Candidate observations remain
visible when the reference is unavailable.

Retain each position, cash, debt and claim as a separate series with
its original units. The opening snapshot provides causal activity at
the first period. Realized quantity-time integrates the covered
intervals and records the missing duration. A positive
`step_mark` declares an owner-observed quote mark that applies to a
position interval. Use null for uncovered marks. PnL per quote-hour
requires complete marked position coverage and an allocated canonical
PnL amount. A period with multiple elapsed labels retains its full
amount under unallocated PnL.

`RegimeFeatureBinsV1` admits a separate development-only prefix. The
median and support boundaries come from its retained feature values.
Each evaluation feature must be available strictly before the period
opens. The report retains sparse, stale, missing and out-of-range
observations. This route reports an observational comparison and an
explicit abstention for causal or deployment claims.
[Phase plan and evidence](../../upgrade/implement.md#ri-follow-on-p04-exposure-reference)
