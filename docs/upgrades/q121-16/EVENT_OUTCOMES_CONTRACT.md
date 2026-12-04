# Native Event Executed Outcomes V1

19 November 2026 UTC. Approved P0--P3 / EXM-04--05 continuation, not a new
research phase or release permission. Baseline `e6dedf9`.

## Ownership And Meaning

The existing Rust `FullSession` owns fills, funding, inventory, equity and risk.
Add an optional passive audit journal at its actual accepted-fill/funding/
non-fill-liquidation mutations. Reuse `account::positions::preview_position_delta`
for average-cost attribution. The journal never admits/rejects orders, changes
money, matches prices, settles a second account or replays a simulation.
Python only validates detached native facts and uses `PositionEpisodesV1` plus
the existing official net reporting reducers. Bar returns are not trade PnL.

The first admitted execution authority is chronological V4 gross-cross/netting,
linear quote-settled products. Capture is audit-only and optional; score/compact,
old wheels, Python/Numba and unsupported authorities remain visibly unavailable,
not reconstructed from grouped public traces. No old clock/default is redefined.

## Native Capture

Configure only a pristine, already configured V4 owner before any step or bar
transaction. Capture limit is explicit, 1..16,384 rows; zero disables capture.
Disabled owners allocate no journal/basis buffers. Reset retains the opt-in
configuration but clears facts/basis/totals. Retry/abort restore current basis,
totals/counters and truncate tentative rows; never clone historical rows for
each checkpoint. Snapshot rejects tentative, poisoned, stale/closed owners and
never advances/finalizes a session. Returned arrays/header are detached.

Capability: `native_event_executed_outcomes_v1`. Existing ABI/default contracts
remain unchanged. A missing capability does not claim new reporting authority.
The new exact wheel and actual public controls are required before qualification.

Snapshot has exactly `header`, `integers`, `financial`. Header schema is
`quantbt.native_event.executed_outcomes.v1`, with:

`capture_limit`, `bar_count`, `processed_bar`, `complete`, `initial_equity`,
`terminal_equity`, `terminal_positions`, `terminal_unrealized`, `total_realized`,
`total_fee`, `total_funding`, `total_account_adjustment`,
`total_terminated_unrealized`, `fill_count`, `event_count`, `retained_rows`,
`dropped_rows`, `invalid`, `non_fill_liquidation`, `native_scope_identity`,
`native_calendar_identity`.

Review amendment before first FFI compilation: native scope identity is the
existing `NativeChronologicalTemplateV2` fingerprint computed from the actual
owner's market window, opening clocks, quantities, fees, leverage and account
policy, not an echoed Python string. Setup retains the native getter identity;
the final getter recomputes it from that owner. The calendar identity uses the
existing domain dual-FNV evidence hash over domain
`QBT-EVENT-OUTCOME-CALENDAR-V1\0`, u64 little-endian count and all exact i64
little-endian close timestamps. Python independently verifies the full calendar.
These are deterministic integrity identities, not cryptographic authentication
against a malicious process. Header remains bounded: no full calendar vector.
Native non-fill liquidation prices, quantities and zero-equity adjustment must
also agree with the existing chronological liquidation witness and its clocks.

`integers`: exact i64 `(rows,5)`:
sequence, local bar, kind, symbol index, original global fill index.
`financial`: exact f64 `(rows,8)`:
position before, position after, signed fill quantity, execution/reference price,
realized delta, actual fee, funding cost, account adjustment.
No implicit numeric casts. Source keeps immutable bytes and typed header tuples.

Kinds:
- 0: actual accepted fill; contiguous fill index, quantity/price/fee reconcile
  with the actual public fill population. Reversal remains one actual fill,
  while its exit/entry fees are allocated by actual quantities in the reducer.
- 1: funding for actual entitled symbol quantity; no fill index or fee/PnL.
- 2: actual non-fill inventory termination during the engine's liquidation
  convention; no invented exit quantity/fill/fee/realized trade. Its native
  marked unrealized amount moves to `total_terminated_unrealized` separately.
- 3: account zero-equity adjustment, symbol/fill index -1, no trade economics.

The terminal native identity is:

`initial + realized - fee - funding + terminal_unrealized_sum
 + terminated_unrealized + account_adjustment == terminal_equity`.

Finite values, all symbol positions, complete row/sequence/fill populations,
per-bar fees/funding, result paths and market/policy/full-calendar identities
must reconcile. Truncation, missing authority or partial scope is unavailable;
invalid arithmetic/provenance is invalid. Preserve both rather than score zero.

## Reporting And Liquidation

Report flat-to-flat **net position episodes**, not each fill/TP or bar as a
trade. Scale-in and partial exits stay in one episode; reversal closes the old
episode and opens a new one. Costs/funding and open residuals remain explicit.
Supported closed-order IDs are None/str/int with exact type/large-int identity;
unsupported public provenance is unavailable, never stringified into a guess.

Full scope includes all actual opened episodes and remaining open inventory.
Bar-path fills have only a modeled bar label, so do not invent exact holding
instants. Keep existing scientific metric keys and explicit legacy formatting.
Official net report defaults use this source only after complete validation.

Non-fill liquidation remains fully reconciled as account economics, but is
**not** an executed closing trade. If present, the automatic closed-trade report
is unavailable for the whole scope, with an explicit reason; do not report only
the profitable/fully closed subset or fabricate a liquidation fill. This is a
correctness boundary of the current modeled liquidation convention, not a
waiver of account reconciliation or a claim that liquidation is venue-realistic.

## Required Witnesses

Literal long/short wins and losses, break-even, scale-in/partial exits, reversal
fee allocation, contract multiplier, multiple symbols/open residuals, positive/
negative funding and liquidation adjustment. Off/on paths/fees/fills/policy
must agree. Empty/missing/truncated/nonfinite/mutated rows, wrong source/scope/
path/fill identity, unsupported authority and large IDs fail explicitly.
Rollback/retry/abort/reset must not duplicate or leak tentative facts. Source,
Rust/library/FFI, exact wheel/public account, cold full-output, retention and
installed proofs remain distinct. No source-only/full-P3/phase PASS.
