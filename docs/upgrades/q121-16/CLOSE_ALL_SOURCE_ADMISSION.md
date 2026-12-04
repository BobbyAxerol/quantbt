# Account-Position Close-All Source Admission

22 November2026 UTC, baseline `1013a77`. Previous continuing turn made concrete
progress: attached binding source and eight actual accounts committed; both
host-custody exits PASS. Continue approved P2/P3 under the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3) and
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13).
No completed account/optimizer rerun, native build, financial run or CI/release
is admitted by this source lane.

## Contract Frozen Before Implementation

Add quantity-free `AccountPositionCloseAllTaskV1` and explicit whole-net-position
mandate. No dummy place template, guessed lots or campaign ownership inference.
Versioned algorithm bundle V2 carries a separate close-all task tuple alongside
unchanged V1shape. First executable V2scope is close-all-only; legacy policies,
recorded reports, packages, product-managed orders and carry controllers cannot
silently mix. Existing ordinary commands/demand and all old DTOs keep their
schema/layout/default behavior. New content-specific native capability must
reject the old wheel before account construction on direct/enveloped routes.

Mandate explicitly covers ALL net inventory for one account/instrument,
including unrelated opening inventory. Bind revision/window, numeric account,
symbol/instrument, native profile/definition revision and declared venue/
definition fingerprints. Native ingress validates mandate scope/bindings, not
only result metadata; source authentication is not claimed. Initial profile:
linear positive-price Binance-style net/cross positions, last/mark observations,
standalone conditional market. Hedge/isolated/index/spot/attached reject.
Translation may emit `closePosition=true`; internal close-only enforcement
must never be serialized as a forbidden Binance `reduceOnly` field.
The financial request must explicitly choose `admission="model_proposal"`;
caller-recorded fill admission does not silently acquire this modeled task.
Pre-seal source review also requires rejecting physical account/instrument
aliases, reserved task-ID collisions and every external position-mutation
ingress, in addition to the command/order ranges. A multi-file manual patch
was rejected for stale document context; inspect/reapply only missing edits,
not a test/financial retry. No account/build/test was running.

| Boundary | Explicit modeled convention |
|---|---|
| Arming |Decision starts_at; dispatch submit_at; native arm=submit_at+declared submit latency. Deadline must be later. Observations before arm are not cached/replayed. |
| Trigger |First eligible available last/mark observation at/after arm and strictly before deadline. Already-crossed eligible price triggers; this is an explicit modeled policy, not venue immediate-trigger-rejection equivalence. Stop SELL<=,BUY>=; TP SELL>=,BUY<=. |
| Quantity |Read committed native account position during the trigger transition, latch the opposite-side absolute lots once BEFORE any later wake/microstep. Overflow errors before child publication. No client-received quantity. |
| Empty/wrong side |Retain explicit terminal NO_OPPOSITE_POSITION, no child/fill/fee; not measured zero performance or a closed action. |
| Child |Exactly one ordinary fixed-lot market IOC child after resolution, existing matching/admission/fees/risk/ledger. Partial liquidity/zero liquidity/rejection/remaining quantity are retained. No automatic retry, quantity enlargement or market conversion. |
| Competing exits |Reject trigger when same account/symbol has an unrelated executable or pending/cancel-pending reducing commitment. Do not cancel it automatically. While child is active, reject new competing reducing placement/amend; additions do not enlarge the latched child. |
| Flatten/reopen |No retry into later inventory. Existing close-only fill check prevents reversal; competing-exit guard prevents an unrelated flatten/reopen path from borrowing this child's mandate. Unsupported external/product/recorded position mutations reject before execution. |
| Clock ties |Observation at deadline cannot trigger; cancellation/expiry is not completion. Existing event ordering and funding-before-fill convention remain unchanged. |
| Filters |Do not relax minima, fees, spendable or margin predicates. Native rejection/dust is an explicit outcome, not clipped quantity or a PASS fill. |

Native owns the current-position getter, transaction, scheduling, child admission
and canonical money. Add only focused task state and bounded transition output:
mandate/task identity, arm/trigger/source event and signed position snapshot,
latched quantity, child/command IDs, fill/terminal quantities/status/reason.
Do not invent financial PnL or infer action completion from flat inventory.
Audit transition retention is bounded; score/compact keep required status/counts,
not an unrequested historical journal. Unsupported combinations fail before
mutation; capability presence is not account/runtime qualification.

## Work And Tests

Disjoint writers permitted: main owns Python contracts/transport/FFI/docs;
one delegate owns focused Rust engine types/state/runtime and Rust source tests.
No source seal until all writers terminate. Read guide/ownership/cleanup first.
Source tests cover immutable exact types, absent/mismatched/expired/campaign-only
mandates, quantity/flag rejection, unit/profile and ID conflicts, time bounds,
duplicate observations, source/direction predicates, current5versusreceived2,
pre-trigger reduction, partial/late growth, flat/wrong side, pending exits,
overflow and transactional no-partial-child publication. Author Rust tests and
record NOT_RUN until separate offline compile/test/native admission.

Pure/negative/architecture/format before native producer; actual tiny public
controls and final16.8installed artifacts remain mandatory. No new endpoints,
engine/account, private alpha or market download. Other action/R04/R05/16.7/
16.8targets are not waived by this source increment.

## Budget And Custody

New lane `close-all-source-01`, hard stop22November03:00UTC; source command
subtotal600seconds/180each, metadata120/custody360 within1,200all-costseconds.
One numeric/test worker; sourceRSS512MiB, RAMavailable512MiB, scratch64MiB,
retained96MiB+8publication, disk>=5GiB+168MiBwholepeak, inodes10,000. Opening
disk11.91GB. No native import/account/optimizer/build/network. Source writing
and read-only delegation may overlap, timing/financial work may not.

Genuine pre-edit source/documents captured before mutation. Only new ignored
synthetic scratch is disposable. Preserve all source, Git, artifacts, receipts,
FAILs, market/private data and offline dependencies. Host PID/FD/maps and
protected hashes twice, exact inactive cleanup/receipt and local commit close
this source lane. New failure: preserve first, diagnose cold and register a
narrow successor; no blind financial/build retry or retrospective PASS claim.
