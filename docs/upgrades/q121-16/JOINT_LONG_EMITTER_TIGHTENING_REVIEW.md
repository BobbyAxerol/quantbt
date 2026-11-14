# Joint Long Accounts - Tightened Emitter Bound

## Verdict And Information Rights

**SUFFICIENT SOURCE UPPER FOR EXISTING V2 OBSERVATIONS, RELATIVE TO THE
UNCHANGED ORDER CONTRACT / NOT LONG-RUN FINANCIAL ACCEPTANCE.**

The five exact 730D requests have observation upper bounds below both existing
V2 ceilings. There is no source-count justification here to introduce a larger
native observation-budget version. Keep V1/V2, defaults, the native event output
and all accounting unchanged. The parent's lossless archive V2 metadata work is
a separate storage/codec qualification, not a reason to increase native history.

This result has an important qualification: it uses the existing shared
4,096-order lifetime guard. It proves that observation overflow is not the
earlier limiting guard for this request family. It does **not** prove that every
policy action needed to finish the entire 730D horizon fits that order guard.
Section "Remaining Completion Question" gives the precise loose terms. Do not
turn this source review into a blanket long-account admission or financial PASS.

Source anchor supplied for review: `d809979`. Input census:
[joint-long-inputs-04/result.json](../../../.maturin/q121-16-6/attempt-001/joint-long-inputs-04/result.json),
SHA-256 `95bcfd42ee5f2c94e21da56ccfe7d26f0999b1b51708cb19025a7654caba920d`.
Its status is `PASS_FIVE_INPUTS_NO_FINANCE`, not an execution outcome. No Python,
import, tests, decoding, native call, account, download or build was run in this
review. Only this new document is authored. Current source must be reconciled
with the parent's next seal; no existing source, plan or pin was edited here.

## Frozen Request Census

All arms retain opening `1640995200000000000`, closing
`1704067200000000000`, 730 daily grids, full event capture, no forced flatten,
zero original financial operations, 730 original decision nodes and 2,920
external opportunity nodes. There are no scheduled commands, fee revisions,
definition events, recorded reports, business-response plans, liquidity-book
profiles, algorithms or packages in this profile.

| Arm | Request SHA-256 | Original lowered nodes `E` | Conversion events | TA opens / ranges | Full-history lower `E+732` |
|---|---|---:|---:|---:|---:|
| P0 | `bdecb2495489d064e9c84fa5aeab0a34c6053beff170b5099d393a79f19e4077` | 46,719 | 0 | 0 / 0 | 47,451 |
| Pcash5 | `00b00cafcff8d8fcdb749e19c556b324fede0bc07c1d1dc917f0439e381c36ea` | 46,722 | 3 | 0 / 0 | 47,454 |
| Pcash10 | `c101ea520a98729e05285acc273b9aa3b1a65be5bde93a1e72c6a745193452b1` | 46,722 | 3 | 0 / 0 | 47,454 |
| Pnew5 | `5a2230006ba16798b9ea2758637d4fccbfff00101b4bfb7bb755d03a3a6a9616` | 81,760 | 3 | 17,519 / 17,518 | 82,492 |
| Pnew10 | `a3ee2022c999bea0e0703830d10b0cb8399ac1ca7b0de148b7a4fa0e1a99db6a` | 81,760 | 3 | 17,519 / 17,518 | 82,492 |

Each source event census has 2,191 funding entitlements, 2,191 funding payments,
35,764 FX observations and 2,921 mark observations. Pnew adds one controller
configuration. Both Pnew tapes have 495 nonzero signal opens; this is an input
count, not 495 trades. Controller audit upper 122,631 fits its declared 131,072
rows, but that audit count must not be substituted for dispatch or snapshot count.

`E` includes original carry events, external opportunities, input decisions and
two setup nodes (orders and committed-price risk). This agrees with
[joint166_request.py:345](../../../tools/q121_runtime/joint166_request.py#L345)
and [native lowering:183](../../../rust/native_event/src/order_request/mod.rs#L183).
It does not yet include generated matches, arrivals or feedback decisions.

## Counting Model

Use these quantities for the one continuous account through the closing clock:

- `C`: fresh carry Place commands actually staged.
- `T`: fresh native-controller Place commands actually staged; zero in P0/Pcash.
- `N = C+T`: total fresh Place commands across the shared owner.
- `O = 2920`: original external opportunities.
- `R`: fresh order reports published, excluding non-order account reports.
- `K`: non-order account reports generated from funding/conversion effects.
- `D`: all dispatched nodes through closing, original plus generated.
- `S`: retained full-history snapshots.

All commands in these two policies are unique-ID, zero-latency limit IOC Place
commands. Neither policy emits amendments, explicit cancellation commands,
GTD expiry, bracket child orders, queue algorithms or native package tasks.
The controller is the sole TA execution authority; Python only owns carry:
[coordinator:84](../../../tools/q121_runtime/apf166_coordinator.py#L84),
[carry intent:40](../../../examples/_q121_carry_policy.py#L40),
[TA child:152](../../../rust/crates/quantbt-engine/src/account/carry/orders/ta_bar_controller/execution.rs#L152).

The complete observation equation remains:

```text
S = 2 + G + D + F = 732 + D
```

`G=730`; direct external Capital operations are absent, so `F=0`. Internal
reserve conversion is not Capital. Opening, event, grid and closing rows are
not merged when timestamps coincide. See
[observation hooks:10](../../../rust/crates/quantbt-engine/src/account/carry/observations.rs#L10),
[dispatch boundary:250](../../../rust/crates/quantbt-engine/src/account/carry/runtime.rs#L250)
and [daily_grid:31](../../../src/quantbt/core/financial_wfo.py#L31).
The equation describes successful complete history; a failed prefix does not
become a complete 730D result.

## Source Lemmas

### Carry Commands: At Most Four Per Daily Frontier

Carry ignores all callbacks except the exact daily 01:00 received frontier at
[on_order_event:73](../../../examples/_q121_carry_policy.py#L73). Repeated
microstep callbacks at that timestamp do not create a new day. Its command
branches are bounded by four persistent per-frontier flags:

| Command branch | Guard and source |
|---|---|
| Spot entry | `primary_day`, set before submitting: [line 112](../../../examples/_q121_carry_policy.py#L112). |
| Short hedge increase | `last_hedge_at`, set before submitting: [line 115](../../../examples/_q121_carry_policy.py#L115). |
| Spot exit | `exit_day`, set when the intent is emitted: [line 65](../../../examples/_q121_carry_policy.py#L65). |
| Short hedge reduction | `last_reduce_at`, set when the intent is emitted: [line 59](../../../examples/_q121_carry_policy.py#L59). |

Thus `C <= 4*730 = 2920`. These branches need not all be reachable together;
the bound deliberately allows them all. Missing source prices can suppress an
intent, not create additional emitted commands. One original CarryPolicy lives
across all monthly policies, not one reset policy per fold:
[joint166_inputs.py:24](../../../tools/q121_runtime/joint166_inputs.py#L24).

### Shared Native Lifetime Cap

Every fresh command has a new order ID; coordinator/controller namespaces are
disjoint. Before submission commits, the native owner checks existing orders
plus new orders against `maximum_orders`:
[submission.rs:75](../../../rust/crates/quantbt-engine/src/orders/execution_v1/submission.rs#L75)
and [line 230](../../../rust/crates/quantbt-engine/src/orders/execution_v1/submission.rs#L230).
Business rejection at later arrival still has its structurally created order;
it does not refund that lifetime slot. Terminal installation removes the active
index but retains the order record:
[metadata.rs:49](../../../rust/crates/quantbt-engine/src/account/carry/orders/metadata.rs#L49).

For this no-reset profile, successfully staged unique Place commands satisfy
`N <= 4096`. This cap is **shared**, not 4,096 carry plus 4,096 TA. Separately,
the TA ID range also has 4,096 slots:
[controller setup:90](../../../rust/crates/quantbt-engine/src/account/carry/orders/ta_bar_controller/mod.rs#L90).
There are no repeated-ID commands in these policies that could emit additional
arrivals without allocating a fresh order. A blocked next submission is a
failure, not evidence that the remaining policy actions were executed.

### Arrivals, Opportunities And Matches

- Each successfully staged fresh Place creates one CommandArrival:
  [scheduling.rs:138](../../../rust/crates/quantbt-engine/src/account/carry/orders/scheduling.rs#L138).
  Arrival count is at most `N`.
- Each controller child additionally creates one finite Opportunity; generated
  opportunity count is at most `T`:
  [controller execution:165](../../../rust/crates/quantbt-engine/src/account/carry/orders/ta_bar_controller/execution.rs#L165).
- Every original or generated fresh Opportunity schedules one Match, even if
  no order is working: [matching.rs:43](../../../rust/crates/quantbt-engine/src/account/carry/orders/matching.rs#L43).
  This contributes at most `O+T`, not zero for unused opportunities.
- An accepted working IOC arrival can schedule another Match for a current
  eligible opportunity: [admission.rs:192](../../../rust/crates/quantbt-engine/src/account/carry/orders/admission.rs#L192).
  `current_liquidity` is keyed by `(symbol, side)` and eligibility requires both
  to match: [quantities.rs:88](../../../rust/crates/quantbt-engine/src/account/carry/orders/quantities.rs#L88).
  There is therefore at most one such additional Match per arrival, or `N`.

Total generated Match count is bounded by `O+T+N`. Multiple queued matches may
be no-ops after terminal state; the bound still counts them. It does not assume
perfect fill or erase stale/depleted opportunity dispatches. Book-based
LiquidityMatch and GTD Expire branches are absent in this exact IOC profile.

### Two Order Reports, Not 128, Per IOC Order

For a fresh Place there is one acceptance or rejection at arrival. Rejection
terminates that Place. An accepted IOC either fills once or terminates without
a tradable fill. A partial IOC fill cancels its own remainder in the same fill
transition; its terminal reason is attached to that single fill report:
[fills.rs:110](../../../rust/crates/quantbt-engine/src/account/carry/orders/fills.rs#L110)
and [emission.rs:113](../../../rust/crates/quantbt-engine/src/account/carry/orders/emission.rs#L113).
Later queued matches use active-order indexes, so a terminal order cannot
publish another fill. Therefore `R <= 2*N`; partial fill does not require a
third separate cancellation report on this route.

Each fresh report publishes one Feedback node:
[reports.rs:91](../../../rust/crates/quantbt-engine/src/account/carry/orders/reports.rs#L91).
With callbacks enabled, each Feedback creates at most one further Decision:
[dispatch.rs:145](../../../rust/crates/quantbt-engine/src/account/carry/orders/dispatch.rs#L145).
Together those contribute at most `2*R <= 4*N` nodes. Same physical time does
not make them one node. The generic 128-reports/order ceiling is not attained
by this restricted IOC lifecycle; multiplying 4096 by 128 is needlessly loose.

### Non-Order Account Feedback

FundingEntitlement only records eligibility; it emits no financial operation:
[income.rs:66](../../../rust/crates/quantbt-engine/src/account/carry/income.rs#L66).
Each of the 2,191 FundingPayment events can emit one cashflow batch:
[line 107](../../../rust/crates/quantbt-engine/src/account/carry/income.rs#L107).
Each of the three conversion events can emit at most one financial batch.
The carry handler commits its operations once per source dispatch at
[runtime.rs:657](../../../rust/crates/quantbt-engine/src/account/carry/runtime.rs#L657).
`commit_account_effects` generates at most one AccountFeedback for that batch:
[account_feedback.rs:14](../../../rust/crates/quantbt-engine/src/account/carry/orders/account_feedback.rs#L14).
Zero effects may emit none; the upper does not assume they are zero.

Thus `K <= 2191` for P0 and `K <= 2194` for the other arms. One subsequent
Decision per AccountFeedback adds at most another `K`. Order reservation/fill
commits do not additionally use this non-order feedback path:
[commit_order_financial:108](../../../rust/crates/quantbt-engine/src/account/carry/orders/financial.rs#L108).
FX/mark observations, controller mark updates and report-frontier capture
neither create capital-flow snapshots nor extra non-order AccountFeedback.

## Closed Dispatch Bound

All generated node families for the exact profile are covered above. There are
no algorithm/package/business-response wakeups. Financial postings within one
handler do not each become clock nodes. Horizon clipping can only lower counts;
the upper includes generated work even if it would fall after closing.

```text
D <= E + N                         # CommandArrival
       + T                         # generated controller Opportunity
       + (O + T + N)               # all Match nodes
       + 2*R                       # order Feedback + callback Decision
       + 2*K                       # AccountFeedback + callback Decision

R <= 2*N
D <= E + 6*N + 2*T + O + 2*K
S <= 732 + E + 6*N + 2*T + O + 2*K
```

For P0/Pcash, `T=0` and `N=C<=2920`. For Pnew, use the shared `N<=4096` and
`T<=N`; the conservative maximum `6*N+2*T` is `8*4096=32768`. This allows
all 4,096 to be TA even though carry could also need slots; it is a safe upper,
not a prediction of the actual split.

| Arm | Arrival upper | Generated opportunity upper | Match upper | Order Feedback upper | AccountFeedback upper | Generated Decision upper |
|---|---:|---:|---:|---:|---:|---:|
| P0 | 2,920 | 0 | 5,840 | 5,840 | 2,191 | 8,031 |
| Pcash5/10 | 2,920 | 0 | 5,840 | 5,840 | 2,194 | 8,034 |
| Pnew5/10 | 4,096 | 4,096 | 11,112 | 8,192 | 2,194 | 10,386 |

The original 730 input Decisions are already in `E`; they are not included a
second time in Generated Decision. Likewise original opportunities are in `E`,
but their generated Match nodes are not.

## Snapshots And Charged Cells

All requests have one account, three currency slots and two instrument slots.
Capture charges `6 + B_i + P_i` at row `i`, including the full FX/mark vector
lengths: [observations.rs:199](../../../rust/crates/quantbt-engine/src/account/native_currency/observations.rs#L199).
It is not a scalar-array-byte count. Under unchanged scope, P0 touches at most
two wallet keys and one position; Pcash adds the USD wallet; Pnew also adds the
TA position. The respective per-row maxima are 9, 10 and 11.

| Arm | Dispatched nodes upper | Snapshots lower / upper | Charged cells upper | V2 ceilings |
|---|---:|---:|---:|---|
| P0 | 71,541 | 47,451 / **72,273** | **650,457** | 200,000 / 2,000,000 |
| Pcash5 | 71,550 | 47,454 / **72,282** | **722,820** | 200,000 / 2,000,000 |
| Pcash10 | 71,550 | 47,454 / **72,282** | **722,820** | 200,000 / 2,000,000 |
| Pnew5 | 121,836 | 82,492 / **122,568** | **1,348,248** | 200,000 / 2,000,000 |
| Pnew10 | 121,836 | 82,492 / **122,568** | **1,348,248** | 200,000 / 2,000,000 |

These are source uppers, not the seven-day pilot density scaled to 730 days.
They improve the previous 750,732-snapshot clock envelope and explain why the
pilot projection above 200,000 is not proof of required capacity. No data,
observations, requested audit, account state or horizon was removed to obtain
these bounds. They also bound observation use before an earlier native capacity
stop, without declaring that failed account complete.

## Remaining Completion Question

The source census alone does not establish the actual number of TA exit
attempts that financial/risk admission will accept. In particular, 495 active
signal opens are not proof that every close succeeds immediately. Rejected
closes can latch/retry on later opens or trigger again on subsequent ranges:
[drive_bar_open:120](../../../rust/crates/quantbt-engine/src/account/carry/orders/ta_bar_controller/execution.rs#L120)
and [range handling:40](../../../rust/crates/quantbt-engine/src/account/carry/orders/ta_bar_controller/execution.rs#L40).

If one deliberately ignores the existing order guard, a pure policy envelope is:

```text
TA entry attempts <= 495
TA opening close attempts <= 17519
TA range close attempts <= 17518
T_policy <= 35532
C_policy <= 2920
N_policy <= 38452

D_policy <= 81760 + 6*38452 + 2*35532 + 2920 + 2*2194 = 390844
S_policy <= 391576
cells_policy <= 4307336
```

This is **not** the executable current-contract upper: it assumes requests can
continue beyond the shared 4,096-order guard. It is included to prevent a
circular full-completion claim. It neither proves 35,532 orders occur nor
justifies raising order/history limits. It shows exactly what extra admission
property would be needed to remove dependence on the earlier order guard.

A more useful loose term is `J`, TA close attempts which do not finish their
position. Entry attempts are at most 495; completed position exits cannot
outnumber successful entries, also at most 495. Hence the policy bound is
`T <= 990 + J`, giving `C+T <= 3910 + J` under the conservative carry bound.
Proving `J<=186` would suffice to keep the total within 4,096; an actual smaller
carry count permits more. This review does not prove that inequality, assume
native reductions always succeed, or infer it from pilot fills. Any state-based
strengthening needs the actual risk/fee/wallet contract, not a favorable return
assumption. The finite online order guard remains authoritative meanwhile.

## Recommendation To Parent

1. Retain native observation V2 **unchanged**. Carry these source bounds and
   their explicit current-order-cap qualification into the next source-only
   package. No native rebuild/capability change is warranted by this review.
2. Qualify the parent's lossless archive V2 separately for metadata, all original
   root fields, issues/masks, buffers, complete/partial output, raw/encoded bytes,
   segment/header limits and cold readback. A snapshot/cell bound is not an
   archive byte, RSS or disk forecast. Streaming alone does not reduce bytes.
3. Keep long launch admission separate. Report the shared-order completion
   uncertainty above, with finite exact guarded execution and honest retained
   failure if the existing cap stops a run; do not automatically retry, truncate,
   reset or raise capacities. If an unconditional full-horizon order guarantee
   is required first, isolate that proof before finance rather than introducing
   a larger observation budget that would not solve the earlier order guard.
4. Revalidate these lemmas if any policy, TIF, latency, liquidity keying, amendment,
   callback, account-reset, product/package/algorithm, report emission or source
   namespace changes. Preserve all current native guards and historical receipts.

The finite count proof does not certify profitable economics, correct final
accounts, resource admission or release. There is no CI/release authorization.
**Review complete; writes stop after this document.**
