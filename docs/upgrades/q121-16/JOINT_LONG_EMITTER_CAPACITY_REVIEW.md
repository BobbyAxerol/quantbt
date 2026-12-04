# Joint Long Accounts - Emitter And Storage Capacity Review

## Status And Scope

**SOURCE REVIEW ONLY / LONG CAPACITY NOT CERTIFIED / NO LAUNCH AUTHORITY.**

This sidecar supports the existing Q121-16.6 work, not a new phase. The starting
evidence is the [four-pilot report](JOINT_FOUR_PILOT_REPORT.md), supplied at commit
`4227d87`. Source references below describe the inspected emitter paths; they
must be rechecked against the parent's final source seal. No imports, decoding,
account execution, tests, build or qualification commands were performed here.
Only this document was authored. The parent owns the five full-input censuses.

The target stays January 1, 2022 through January 1, 2024: **730 complete days**,
one continuous account per arm, full event history and audit, unchanged policies,
prices, clocks, fees and economics. Neither a shorter horizon nor an account
reset is a storage solution. A pilot density extrapolation is not a count proof.

## Conclusions Before Launch

1. The exact successful-run snapshot identity is `S = 2 + G + D + F` with full
   event capture: opening, grids, dispatched nodes, additional pre-capital-flow
   rows, and closing. Here `F=0`; conversion is not external capital. The full
   input census gives a **lower bound**, not all generated dispatches.
2. All five arms declare three currencies, two instruments and one account.
   Cell charge is `6 + wallet_keys + position_keys` **per snapshot**, not the
   number of present prices or the number of scalar array elements.
3. Current V2 permits 200,000 snapshots and 2,000,000 cells. These are independent
   guards. At 11 cells/row, the cell guard can bind at 181,819 rows, before the
   snapshot ceiling. The existing source preflight does not prove either total.
4. There is a separate **root-header obstacle**: the current archive traverses
   both native and public history, retaining two per-row `issues` lists in JSON.
   At **43,691 snapshots**, even two all-empty issue lists exceed 256 KiB before
   other root/manifest fields. Observation-budget expansion alone cannot fix it.
5. Keep long launch HELD until all five censuses, generated-work bounds/admission,
   root encoding, complete-output size, RSS and failure-custody forecasts agree.
   This review does not establish that an actual long run exceeds V2, or that a
   proposed larger budget would be sufficient for the complete output.

## Actual Source Path

| Boundary | Inspected source and consequence |
|---|---|
| Account input composition | [joint166_inputs.py:31](../../../tools/q121_runtime/joint166_inputs.py#L31) builds one carry request and optional continuous TA tape, then composes one envelope. No per-fold account reset is introduced. |
| Census versus limits | [joint166_request.py:338](../../../tools/q121_runtime/joint166_request.py#L338) counts original inputs and two order setup nodes. [Line 404](../../../tools/q121_runtime/joint166_request.py#L404) preserves finite order ceilings and requests 750,000 clock events, 262,144 financial operations and V2 full observations. |
| Envelope and root contract | [financial_transport.py:60](../../../src/quantbt/core/financial_transport.py#L60) recognizes exact V1/V2 observation roots; [line 96](../../../src/quantbt/core/financial_transport.py#L96) requires the V2 capability. [Native transport:39](../../../rust/native_event/src/financial_transport.rs#L39) validates components/capabilities before account construction. |
| Native lowering | [order_request/mod.rs:183](../../../rust/native_event/src/order_request/mod.rs#L183) checks combined inputs; lines 203, 216 and 297 add configuration, committed-risk setup and decision nodes. [financial_observations.rs:6](../../../rust/native_event/src/financial_observations.rs#L6) lowers the observation plan and independently validates its limits. |
| Account clock | [carry/runtime.rs:44](../../../rust/crates/quantbt-engine/src/account/carry/runtime.rs#L44) pads FX/mark vectors to plan dimensions. Lines 59, 76 and 110 admit financial/economic nodes to the same finite clock. |
| Observation emission | [carry/observations.rs:10](../../../rust/crates/quantbt-engine/src/account/carry/observations.rs#L10) emits opening; lines 59, 77, 95 and 113 own grid, closing, pre-flow and post-dispatch emission. [dispatch_node:250](../../../rust/crates/quantbt-engine/src/account/carry/runtime.rs#L250) calls those hooks around the real committed handler. |
| Capture debit | [native_currency/observations.rs:183](../../../rust/crates/quantbt-engine/src/account/native_currency/observations.rs#L183) enforces snapshots and cumulative cells before appending a row. Equal timestamps are allowed; there is no timestamp coalescing. |
| Full-output root | [joint166_archive_columns.py:159](../../../tools/q121_runtime/joint166_archive_columns.py#L159) captures native, metadata, public history, exception and capture errors. [joint166_archive.py:190](../../../tools/q121_runtime/joint166_archive.py#L190) retains segmented arrays plus the complete bounded root/manifest. |

The source proof is about these functions and this request profile. It is not
a claim that every arbitrary financial/algorithm/package request has the same
emitter multiplicity or state dimensions.

## Snapshot Count Formulas

Let `G` be the exact requested grid count, `E0` the unique initially lowered
clock-node count, `D` the nodes actually dispatched through closing, and `F`
the dispatched, not-previously-applied direct `Capital` operations. For a
successful complete history with `capture_events=True`:

```text
S = 1 opening + G grids + D post-dispatch rows + F pre-flow rows + 1 closing
  = 2 + G + D + F
```

A capital node's post-dispatch row is kind 3 rather than kind 1; its additional
pre-flow row is kind 2. Therefore the extra is `+F`, not `+2F` on top of `D`.
Invalid/unpriceable valuation does not remove an emitted row. If a financial
handler or output capture fails, this complete-history equation does not
certify its incomplete prefix as a completed run.

The unchanged joint profile forbids capital operations and adds only finite
internal conversion lifecycle events: [base validation:110](../../../tools/q121_runtime/joint166_request.py#L110)
and [funding_events:61](../../../tools/q121_runtime/apf166_funding.py#L61).
Consequently `F=0`. Grids include closing, and the separate closing row remains:
[daily_grid:31](../../../src/quantbt/core/financial_wfo.py#L31). Thus `G=730`,
including the final daily valuation; do not subtract its same-clock closing row.

### Exact Input Census And Lower Bound

For the supported no-product/no-package/no-algorithm/no-recorded-report profile:

```text
E0 = financial_operations + carry_events
     + 2                           # order setup + committed-risk setup
     + order_opportunities + scheduled_commands + decision_times
     + fee_profiles + definition_events

S_lower = 732 + E0                 # complete run, all these inputs <= closing
```

This matches [source_preflight's count:345](../../../tools/q121_runtime/joint166_request.py#L345),
not merely `len(carry_bundle.events)`. Source identities must be collision-free;
no duplicate-retry discount is assumed. Boundary conditions must prove each
counted node is at/before closing. The current builder rejects merged events
received beyond `as_of` at [line 306](../../../tools/q121_runtime/joint166_request.py#L306).

The base request's census can also be decomposed without replaying money:

```text
base_carry_events = actual_spot_close_observations
                    + unique_daily_or_funding_hour_marks
                    + 2 * exact_funding_records_in_(opening, closing]
                    + actual_available_entry_price_observations
order_opportunities = 2 * actual_available_entry_price_observations
```

See [make_request:82](../../../examples/_q121_carry_inputs.py#L82): actual
missing-hour and exact funding clocks matter. Do not substitute a smooth
three-funding-events/day assumption for the frozen census. Add exact USD FX
event count from [fx_inputs:82](../../../tools/q121_runtime/joint166_facts.py#L82)
and conversion-event count from `funding_events`; P0 has none.

For both Pnew arms, the uninterrupted hourly TA input count is source-exact:
[build_tape:107](../../../tools/q121_runtime/joint166_tape.py#L107) requires every
physical source hour and emits the following, independent of trade outcomes:

```text
H = 730 * 24 = 17,520
TA opens  = H - 1 = 17,519
TA ranges = H - 2 = 17,518
TA events = 1 configuration + opens + ranges = 35,038
controller audit upper = 5*opens + 2*ranges = 122,631 rows
```

The last range becomes available at closing +1 ms and is excluded, not backdated.
The 122,631 audit-row bound is **not** a snapshot or generated-event bound;
[controller setup:92](../../../rust/crates/quantbt-engine/src/account/carry/orders/ta_bar_controller/mod.rs#L92)
uses it only for controller audit admission.

### Generated Nodes And A Finite Upper Bound

`D` also includes nodes absent from the input census:

- CommandArrival and extra controller Opportunity nodes from
  [stage_actor_order_step:138](../../../rust/crates/quantbt-engine/src/account/carry/orders/scheduling.rs#L138).
- Match nodes and later order report Feedback nodes; each fresh report schedules
  feedback at [reports.rs:91](../../../rust/crates/quantbt-engine/src/account/carry/orders/reports.rs#L91).
- Non-order financial AccountFeedback after real effects at
  [account_feedback.rs:14](../../../rust/crates/quantbt-engine/src/account/carry/orders/account_feedback.rs#L14).
- With callbacks enabled, a new Decision after each order/account feedback at
  [dispatch.rs:145](../../../rust/crates/quantbt-engine/src/account/carry/orders/dispatch.rs#L145).

One source event, one order, one report and one fill are therefore not synonyms.
Controller mark updates inside the current handler do not independently call
the snapshot emitter: [observe_bar_mark:92](../../../rust/crates/quantbt-engine/src/account/carry/orders/ta_bar_controller/execution.rs#L92).
Likewise a batch of financial postings inside one dispatch is not one snapshot
per posting. Count the committed clock nodes, not ledger row count.

For an explicit eventual census, partition generated dispatched nodes by action:

```text
D = E0 + A_arrival + O_generated + M_match
        + R_feedback + A_feedback + D_generated + X_other
```

All terms are horizon-clipped; `X_other` must be itemized, not silently set to
zero. Under enabled callbacks the two feedback branches each schedule one
Decision; this still does not reveal how many reports/commands will occur.

A deliberately conservative **source upper bound** already exists:
[CausalClock admission:416](../../../rust/crates/quantbt-engine/src/session/causal_clock.rs#L416)
limits the retained entries, not just pending queue length; [pop_next:391](../../../rust/crates/quantbt-engine/src/session/causal_clock.rs#L391)
marks entries dispatched without deleting them. With the unchanged request's
750,000-event ceiling:

```text
D <= 750,000
S_upper_clock = 732 + 750,000 = 750,732
```

This bounds history for any otherwise successful run under that clock ceiling.
It does not prove the workload itself fits the clock, order, report or operation
caps. It is too loose to certify current V2. A tighter generated-node proof may
reduce the requested storage, but pilot trade frequency is not such a proof.

## Cell Counts And V2 Decision Rules

Native capture charges
[balances + positions + plan.accounts + FX-vector length + mark-vector length](../../../rust/crates/quantbt-engine/src/account/native_currency/observations.rs#L199).
The vectors are padded to the full plan even for missing slots; only exported
price witnesses filter absent values. For row `i` of this joint scope:

```text
c_i = B_i + P_i + 1 + 3 + 2 = 6 + B_i + P_i
C = 6*S + sum(B_i) + sum(P_i)
7*S <= C <= 11*S
```

The opening USDT key exists and ordinary commits insert/update wallet/position
keys rather than dropping flat keys: [transaction.rs:302](../../../rust/crates/quantbt-engine/src/account/native_currency/transaction.rs#L302).
Within these unchanged arms the tighter maxima are 9 cells/row for P0
(USDT/ETH wallets, carry position), 10 for Pcash5/10 (also USD reserve), and 11
for Pnew5/10 (also TA position). Unused declared bindings still occupy the five
FX/mark vector slots. A different financial scope invalidates these maxima.

For each frozen full input, publish the following rules, not a blanket PASS:

| Rule | Meaning |
|---|---|
| `S_lower > 200000` | V2 snapshot overflow is unavoidable for complete output. |
| `7*S_lower > 2000000` | V2 cell overflow is unavoidable under this scope. |
| Proven `S_upper <= 200000` and `c_max*S_upper <= 2000000` | Observation storage is sufficient under that proof only; other gates remain. |
| Lower fits but upper does not | Capacity remains HELD/UNKNOWN; not proof the actual run fails or fits. |

V1/V2 hard bounds and actual capture checks are separate:
[Python plans](../../../src/quantbt/core/financial_observations.py#L79),
[Rust plans](../../../rust/crates/quantbt-engine/src/account/native_currency/observations.rs#L13)
and [capture guards](../../../rust/crates/quantbt-engine/src/account/native_currency/observations.rs#L189).
Current preflight only validates the plan/grid; it does not count these future
emissions. Post-commit overflow can poison the session and return
`CommittedOutputIncomplete`: [capture_observation:39](../../../rust/crates/quantbt-engine/src/account/carry/observations.rs#L39).
Do not launch a long account to discover a source-proven overflow.

## Root Protocol And Bytes: Separate Blockers

The exact five-key archive root remains `native`, `metadata`,
`observation_history`, `exception`, `capture_errors`:
[root traversal:159](../../../tools/q121_runtime/joint166_archive_columns.py#L159)
and [reader:177](../../../tools/q121_runtime/joint166_archive_columns.py#L177).
Both native history and public history are preserved. This is not currently a
deduplicated logical history reference.

The native adapter appends one issues list per snapshot at
[financial_observations.rs:114](../../../rust/native_event/src/financial_observations.rs#L114);
the public header retains the same row cardinality at
[from_native:264](../../../src/quantbt/backends/financial_observations.py#L264).
The [shared walker:50](../../../tools/q121_runtime/limited165/packets.py#L50)
leaves lists/tuples as JSON lists. Only controller audit has a special column
codec; native/public `issues` do not currently have one.

Even using compact JSON as a conservative lower bound, one list of `S` empty
lists occupies `3*S+1` bytes. Two copies require at least `6*S+2` bytes:

```text
S >= 43,691 => 6*S+2 >= 262,148 > 262,144-byte header cap
E0 >= 42,959 => S_lower >= 43,691 for the 730D inputs
```

Actual canonical JSON uses indentation, so real size is larger, not smaller.
The [writer root segment:223](../../../tools/q121_runtime/joint166_archive.py#L223)
and [global header check:234](../../../tools/q121_runtime/joint166_archive.py#L234)
enforce this cap independently of array segmentation/compression. This is a
source-derived impossibility **if the frozen census crosses the threshold**,
not a pilot extrapolation. A streamed JSON implementation can remove a large
temporary copy, but byte-identical streaming cannot make these bytes fit.

For numeric observation buffers alone, the inspected native/Python layouts give:

```text
bytes_history = 106*S + 32
                + 13*sum(account_rows)
                + 64*sum(wallet_rows) + 33*sum(position_rows)
                + 48*sum(present_price_rows)
bytes_history <= 617*S + 32       # 1 account, <=3 wallets, <=2 positions, <=5 prices
```

Widths come from [native SoA adaptation:114](../../../rust/native_event/src/financial_observations.rs#L114)
and [public dtypes/shapes:19](../../../src/quantbt/backends/financial_observations.py#L19).
The fixed 106 includes four offset arrays; the extra 32 is their four opening
offsets. This is buffer payload, not RSS, full archive bytes or a compression
forecast. Where all five initialized price slots remain present, the one-wallet
minimum gives `bytes_history >= 423*S+32`. Two traversed histories then contribute
at least `846*S+64` logical raw bytes before issues, controller audit, postings,
reports, manifests or NPY/ZIP overhead. Verify price-presence assumptions from
the frozen scope before using that stronger lower bound.

The [segmented writer](../../../tools/q121_runtime/joint166_archive.py#L98)
charges logical raw/encoded bytes even when physical blob storage can deduplicate.
Its default aggregate is 128 MiB, and the existing store's hard ceilings are
[192 MiB decoded / 128 MiB encoded](../../../tools/q121_runtime/campaign164_store.py#L13).
Do not infer an admissible archive, RSS or disk forecast from an observation
cell ceiling, or assume gzip reduces the logical raw debit.

## Pilot Evidence: Screening Only

The supplied seven-day measurements are not new measurements in this review.
The following arithmetic deliberately illustrates why admission is needed;
it scales one-time setup/conversion as well, so it is not an exact forecast.

| Metric | P0 pilot | Pnew10 pilot | Linear factor `730/7`, Pnew10 only |
|---|---:|---:|---:|
| Snapshots | 544 | 2,140 | about 223,171 |
| Charged cells | 4,854 | 23,240 | 2,423,600 |
| Full archive raw bytes | 872,818 | 3,269,064 | about 340,916,674 B / 325 MiB |

Neither a successful seven-day prefix nor these projections prove long capacity.
Rates depend on orders/rejections, received feedback, policy changes, retained
keys and one-time costs. They do not justify increasing order counts, changing
signals or promising runtime/speedup. The full-input census supersedes them for
exact source counts; actual successful output is still required for final work.

## Least Bounded Storage Direction

**Recommendation, not implementation or approval:** first reconcile the five
full censuses with the equations above. Reuse V2 if a valid bound really fits;
do not increase capacity merely because the linear projection is large.

If observations genuinely require more, add an explicit new observation-budget
version/capability, not an in-place V1/V2/default change. Keep opening/grid/event/
flow/closing emissions, same-clock rows, output schema V1, all clocks, accounting
and audit unchanged. Request finite per-arm ceilings from a proven bound. The
coarse joint-scope fallback is at most **750,732 snapshots / 8,258,052 cells**
for the current clock limit and 730 grids; a tighter valid bound should request
less. This fallback is an observation-count envelope, not an RSS/archive grant
or evidence the other native capacities fit.

Independently, extend only the opt-in joint archive with a **lossless issues
column/reference representation** for both history paths: row offsets, exact
ordered issue strings, nullable/empty distinctions and immutable round-trip.
The reconstructed root must retain all five keys and all original history
fields. It must not replace errors with summary counts or discard duplicate
requested views. A versioned logical reference to identical buffers may avoid
duplicate storage only with identity/equality, ownership and cold-reader proofs;
do not assume the current writer already does that.

Required before any implementation/long admission:

- Exact five input hashes/counts, dimensions, TA audit bound and expected causal
  node families; no account execution just to obtain the input census.
- Separate finite native-history, archive raw/encoded/header/segment, peak RSS,
  retained and disk-reserve budgets, including incomplete-output custody.
- Versioned Python roots, replay union validation, lowering, native capability
  rejection before mutation, and exact-wheel/source qualification for a new
  native budget. An old V2 wheel must not silently accept it.
- Boundary/overflow, V1/V2 unchanged rejection limits, accounting/output parity,
  same-clock/event completeness, checkpoint ownership and lossless root round-trip
  witnesses. Existing pilot PASS receipts stay historical, not rewritten.

No storage proposal above authorizes dropping event capture, lowering audit,
raising order/report/event/operation caps, shortening 730D, retrying accounts,
or moving to Q121-16.7. **Review complete; long storage qualification remains
with the parent, and no further writes are planned by this sidecar.**
