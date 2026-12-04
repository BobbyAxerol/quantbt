# Committed Order-Risk Observations: Q121-16.3 Amendment

Owner approval: explicit risk-observation integration plus native proof, local
only. Entry is `70f5edb` on `feat/v1.2.1-economics-apf`. The public exit-policy
correction is already approved and committed; this amendment does not approve
an optimizer, later subphase, network, remote CI or publication.

## Contract Frozen Before New Outcomes

Follow [Q121-16.3](../../../upgrade/implement.md#q121-16-3), its linked detailed
guide sections 03/05/07/15, the [financial WFO contract](financial_wfo_contract.md)
and [existing study protocol](public_study_protocol.md).

1. Add optional typed `OrderRiskObservationPlan`, schema 1, source
   `committed_carry_prices_v1`. Absence keeps the fixed initial-risk behavior.
   Require a new explicit native capability; old wheels must reject this opt-in.
2. Only ordinary order opportunities/static commands/callbacks are admitted in
   this bounded version. Recorded facts, package/liquidity/algorithm bundles and
   product-managed marks and advanced risk scenarios/obligations/planner/factor
   bands remain unsupported.
   Do not repurpose package risk updates or invent another account/session.
3. The native preflight reads its own committed carry FX/mark frame, never the
   future tape, callback objects, terminal NAV or reporting-adapter replay.
   Risk numeraire must equal that frame's declared reporting currency; reject
   mismatches instead of reinterpreting FX. Risk collateral/margin/profile
   rules remain those of initial_risk, not display haircuts or NAV buying power.
4. Copy price value, economic_at, available_at and revision from committed facts.
   Maximum age is the minimum of the initial risk-price policy and committed
   observation limit. Missing initial policy/source price stays missing; do not
   fallback to another quote, stablecoin peg or fresh timestamp. Rule/profile
   clocks are never refreshed. Existing valuation rejects future/stale inputs.
5. Invalid or rolled-back observations must not enter order admission. Policy
   configuration belongs to native checkpoint/reset ownership; no mutable risk
   or financial state is shared between candidates. Revalidation at fill remains.
6. Bind the option and age policies into exact request and nominal WFO economics
   identities. Version the sample recipe again so old fixed-risk labels cannot
   be silently carried over. Keep ranges, fee, strategy logic, Ridge, sampler,
   activity/scorer conventions and existing funding/execution clocks unchanged.

## Independent Witnesses And Exit

- Literal controls: fresh permits a feasible late trade; stale/future/missing
  facts, stale risk rules, excessive margin and incompatible numeraire fail.
  A source cannot extend the risk price-age policy. No opt-in keeps old output.
- Native transaction controls: rejected observation leaves committed prices,
  account and orders unchanged; checkpoint/reset reproduces output; suffix
  mutations cannot change earlier acceptance/accounting. Retry identity remains.
- Public sample: late entry, actual-fill full/partial exits and missing-quote
  residual recovery under the original 8-hour limit; exact fees/funding/PnL/NAV.
  Match score/compact/audit accounting, not optional audit row counts.
- Build one new source-bound non-profiling candidate 005 (`0.4.4`, API/ABI
  unchanged). Keep old wheels and failed receipts. Run Rust and focused public
  Python regression/architecture/transport proof. A historical candidate never
  certifies changed Rust source. No global environment replacement.
- Rerun only fixed controls invalidated by this new profile, if budget permits;
  no optimizer. Inadequate activity/data or output/time budgets remain explicit
  NOT_ADMITTED rather than a waived phase gate or an economic success claim.

The fixed real-data post-fix roster is six executions, registered before their
outcomes: three original first-fold 730D controls; the first control at fold 27;
that same control on full development; one first-fold audit of the first control
for independent actual-fill/funding/realized-close/daily-NAV reconciliation.
No TA rerun or full calendar-preparation rerun is needed. The new independent
oracle is recipe-specific and consumes original fills; its unit controls include
weighted adds, partial closes and reversal. It is not an execution engine.
Save each result before rendering; retain failures. These controls do not admit
the long queue or certify mature meta/economic superiority.

## Resource And Cleanup Inventory

One build/test/financial owner, one numeric thread, RSS <=2 GiB, scratch <=4 GiB,
retained <=64 MiB, command <=900s, disk reserve >=5 GiB. Entry available bytes
14,596,284,416 and free inodes 6,215,349; RAM available about 7.56 GiB. Current
retained lane is about 25.16 MiB. Forecast build/test scratch <=1 GiB and added
wheel/log/pins <=8 MiB, within the existing limits; check actual guards.

Use only registered scratch children, adding exact `native-import-v5` for the
new candidate. `cargo` remains serial build scratch. After all owners finish,
host-check cwd/fd/maps, remove inactive registered scratch, verify protected
hashes and record cleanup. Preserve source/data, primary/offline dependencies,
all old/new exact artifacts and every PASS/FAIL receipt. Do not edit pinned
financial/test/tool source while a qualifier is running. Keep unrelated owner
plan edits out of local commits.
