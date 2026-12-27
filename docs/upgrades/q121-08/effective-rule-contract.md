# Q121-08 Effective Rule Contract

Status: native component/runtime and candidate-v3 public controls pass at their
recorded identities; final08 qualification remains open. No venue or release
capability is promoted by these files. See [journal](work-journal.md).

Authority: detailed guide sections 12/13, 30.1, Q121-08 and E121-21/E121-23;
`docs/adr/ADR-Q121-008-order-acceptance-and-feedback.md`. This is a bounded
deterministic modeled profile, not invented historical venue rules. The wider
guide requirements remain applicable; this component alone does not close them.

## Ownership And Inputs

`effective_rules.rs` owns rule validation/selection, a committed-volume metadata
counter and definition transition proposals. It neither posts finance nor
mutates holdings, working orders, reservations, liquidity or feedback. The
existing `FinancialAccountV1`, order arena and Q121-03 dispatcher retain authority.

Minimal native inputs:

| Type | Contract |
| --- | --- |
| `RuleFrontierV1` | Current effective and actor-availability cutoffs, in owner clock nanoseconds. |
| `EffectiveRuleStampV1` | Revision ID, effective time and availability time; announcement before effectiveness is permitted. |
| `FeeVolumeScopeV1` | One account and one native quote currency. |
| `EffectiveFeeScheduleV1` | Stamp plus ordered whole-volume tiers, each with optional maker/taker rule-list overrides. |
| `CommittedFeeVolumeV1` | Qualified opening committed count, current count and next native execution ordinal. |
| `EffectiveOrderDefinitionV1` | Stamp, display alias and existing instrument binding. |
| `WorkingDefinitionOrderV1` | Order ID, last validated definition revision, style, accepted demand and actual filled lots. |

Rule revisions and effective times strictly increase. Schedules are implicit
intervals: the latest eligible revision continues until superseded. A revision
is eligible only when BOTH stamp times are at or before the corresponding
frontiers. No eligible schedule is an explicit error, not a zero fee. Availability
need not increase with effective time. Future announcements cannot activate early;
unavailable revisions cannot displace available ones. Corrections do not rewrite
earlier selections or historical fills. Same-effective-time superseding revisions,
explicit retirement/gaps and rolling volume windows are not implemented.

## Fees And Committed Volume

At most 64 schedules, 64 tiers per schedule, and 16 fee rules per role override.
Thresholds strictly increase from zero and are inclusive lower bounds. Selection
uses ONLY the pre-execution committed count. The threshold-crossing execution
uses the old tier; only a subsequent execution can use the new tier. Acceptance,
intended demand, reserve, preview, future fills and client receipt earn no volume.

For a partial execution, preview the working remainder with the volume
that would result from committing the fill. A depth walk includes all
staged price levels. Select the same fee binding for the remainder’s
affordable lot count and its split-fee reserve. The candidate volume stays
private until the financial packet commits. If funding the new hold fails,
the modeled match fails, releases the canceled order’s prior hold and
leaves the consumed quantity at zero. Other working orders retain their
existing holds until their own revalidation. See the [cash and volume
examples](../../../tests/q12116/test_fee_tier_working_cash.py).

Volume is cumulative gross executed quote-notional in the scope currency's
existing native quantum, excluding fees/rebates. Only bindings whose quote or
settlement currency matches that scope may select from it. No implicit FX,
cross-currency aggregation, rolling/reset convention, volume discount token or
net-position volume is inferred. Opening counts require independently qualified
prior committed history. Scope membership across instruments is an owner-declared
modeled policy; do not construct a separate counter per order.

`None` for a role override inherits that role's binding fees; `Some([])` explicitly
waives them. Overrides replace the entire role list. `OrderFeeRuleV1` is retained
unchanged, including currency, basis, exact decimal rate, signed maker rebates
and native minimum counts. The owner copies the selected list into the existing
role binding used by `fill_math`/`fill_operation`; native currency rounding,
fee-inclusive budget and spending/risk admission stay with existing owners.
Per-fill role comes from the actual opportunity, not order type or price intent.
Split fills need not equal aggregate fees because rounding/minima apply per fill.

`commit_execution(ordinal, actual_notional_count, closure)` validates the ordinal,
positive delta and count/ordinal overflow BEFORE invoking the closure. It advances
metadata only when the closure returns successful real financial commit. Failure
leaves count/ordinal unchanged. Duplicate, stale and skipped ordinals are errors
and never invoke the closure. Ordinals start at one and are contiguous native
executions within this volume scope, not source IDs or financial operation IDs.

The callback is an integration boundary, not proof by type that a new fill
committed. The owner must deduplicate executions first and must not wrap a no-op
financial retry, reserve-only transaction, simulation or cumulative notice in it.
Corrections/busts require an explicitly qualified volume policy; do not count a
correction as a new fill or silently subtract/restate earlier tier decisions.
Actual recorded fee facts remain authoritative; do not overwrite them with this
selector. Unsupported correction/volume combinations must fail explicitly.

Both `CommittedFeeVolumeV1` and `EffectiveFeeRulesV1` implement `Clone` for
same-session checkpoint/staging only. Stage bounded order/rule/volume metadata,
perform the real financial commit, and retain the staged metadata only on success.
Do not create a second financial account or reuse mutable volume across independent
candidates/folds. After irreversible commit, required-output failure must stop the
session with the existing incomplete/poisoned contract; it must not retry an actual
fill or restore an earlier volume checkpoint to continue. Publish output outside
the commit closure. Selection and financial preview must use one frozen rules,
volume and clock snapshot; stale owner previews require rejection/replanning.

## Definition Transitions

`plan_definition_transition` accepts old/new compiled snapshots and a bounded
working-order slice. Numeric `symbol`, instrument kind and position `InstrumentId`
must be unchanged. Display aliases are nonempty, bounded metadata, never account
or holding keys. Renaming does not create another position, cash balance or fill.
Historical definitions/fills remain immutable; late reports keep their execution
revision. Main must retain the historical lookup rather than use the latest
definition to interpret an older report.

The explicit policies are:

- `CancelAll`: propose cancellation of each supplied working order, including
  quote-budget demand; release reservations only at the owner's effective action.
- `RevalidateOrCancel`: propose unchanged physical price/quantity with exact new
  tick/lot counts, or cancellation for off-grid amounts/new size or price bounds.
  It never rounds 1.01 onto a 0.05 tick. Quote-budget revalidation is an explicit
  unsupported error; callers may explicitly choose `CancelAll` instead.

Revalidation proposals are NOT admission. Main still checks minimum notional,
remaining budgets, fees, risk, post/reduce-only eligibility, reserve sufficiency,
pending command races and priority. Total/filled counts are representation proposals;
they never replace historical execution counts or mutate immutable accepted-demand
history. Duplicate order IDs, stale validation revisions, malformed demand,
non-increasing revisions and unavailable transitions fail before a plan is returned.
The supplied slice must cover the affected working set in deterministic owner order;
the function cannot discover omitted working orders. Its capacity comes from the
already bounded execution profile, not an untrusted unconstrained input.

Changed economic identity, product, multiplier, settlement currency, price domain,
currency units/policies, account membership or unrelated financial instrument
definitions return explicit unsupported errors. These require Q121-06 or their
existing domain owner, not an order-side finance reducer. The pure planner permits
the affected instrument's quantity quantum to differ and marks position-count
rebase as required. That flag is NOT permission to reinterpret existing position
counts: Q121-06 must preserve exact physical holdings before coordinated activation.

**Runtime and pure planner have distinct capability scopes:** runtime supports
explicit `CancelAll`, stable symbol/product IDs and immutable canonical price/
quantity encoding. A new tradable tick uses `price_tick_multiple`, not a changed
meaning for an integer command already in flight. Quantum rebase and
`RevalidateOrCancel` reject until separately qualified. Pure planning tests do
not promote those capabilities. Tick change and rename E121-23 have actual
public controls; unsupported broader migrations are not relabeled as certified.

With fee profiles, reservation reflects currently applicable rules and possible
roles; every actual match recomputes finance/risk and remainder reservation.
Unknown future fee increases are not looked up to alter earlier admission.
Consequently an accepted order is NOT a guarantee of future execution: if a
later eligible fee increase cannot be funded, matching cancels the remainder
with an explicit reason, releases its reserve and earns no fill/volume credit.
This is the declared modeled policy, not an exchange promise to grandfather
fees or an initial reserve that secretly knows future schedules. The no-funds
transition and future-fee-prefix mutation have actual public controls.

## Main Integration And Evidence

1. Declare/export the module in `execution_v1/mod.rs`; add versioned typed action
   fields, input validation, capabilities and FFI mappings separately. Legacy static
   bindings remain reproducible; do not silently opt them into new rules.
2. Own immutable rules and one scoped volume counter in the existing session.
   Dispatch rule/definition activation at explicit Q121-03 frontiers and tie policy;
   keep exchange truth separate from client-received knowledge.
3. Select per actual fill before shared financial/risk/budget preview. Reserve and
   admission bounds must remain conservative across possible roles/rule changes;
   revalidate/re-reserve at activation without optimistic future-tier credit.
4. Stage cloned bounded metadata; credit only a genuinely committed new execution
   with actual native quote notional. Atomically retain metadata after finance
   succeeds; do not release, consume liquidity or emit phantom feedback on failure.
5. For initial definition support, reject changed quantity quantum, then plan/apply
   `CancelAll` at the declared effective boundary through existing order/reserve
   owners. Keep symbol/instrument IDs and historical revisions. Alias updates must
   not allocate another financial instrument or duplicate physical holdings.
6. Sole-owner qualification must compile the module, run authored unit tests,
   add runtime/public E121-21/E121-23 tests (including FOK noncommit and delayed
   feedback), verify stale-preview/activation races and checkpoint parity, and
   record actual source/artifact identities. No execution evidence is claimed here.

Authored independent expectations include actual native commit crossing 9,900
to 10,000 quote cents; one-cent fee on the crossing fill; failed precommit leaves
both account and volume unchanged; duplicate/stale/overflow nonmutation; future
versus available schedules; signed quote/base/third-currency fee units; split-fill
minimum/rounding differences; off-grid cancellation; stable rename IDs; explicit
quote revalidation rejection and invalid product/multiplier/settlement/domain plans.
All remain NOT_RUN until the sole owner executes them.
