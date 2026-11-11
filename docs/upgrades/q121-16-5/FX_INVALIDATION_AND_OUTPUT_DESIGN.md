# FX Invalidation And Full Output: Implementation Contract

**DESIGN_COMPLETE / IMPLEMENTATION_NOT_AUTHORIZED.** No runtime, Rust, API,
request or cap is changed by this document. Current cases remain HELD. Owner
approval covers this cold design, not automatically its proposed feature.

[Admission](FX_OUTPUT_DESIGN_ADMISSION.md),
[historical execution](NORMALIZED_READ_EXECUTION_REPORT.md),
[planned witnesses](fx_output_design_cases.json) and
[design reconciliation](fx_output_design_result.json), and
[phase](../../../upgrade/implement.md#q121-16-5).

## 1. Source Reconciliation

| Finding | Source authority | Consequence |
|---|---|---|
| Valuation supports missing FX, but carry only installs positive FX | [valuation](../../../rust/crates/quantbt-engine/src/account/native_currency/valuation.rs), [price observations](../../../rust/crates/quantbt-engine/src/account/carry/income.rs), [carry reader](../../../rust/native_event/src/carry_request.rs) | Add explicit invalidation; do not invent zero/negative FX |
| Liquidity gap invalidates matching, not the separate FX frame | [book invalidation](../../../rust/crates/quantbt-engine/src/orders/liquidity_v1/events.rs), [lowering](../../../tools/q121_runtime/limited165/adapter.py) | Keep both source validity and valuation validity; one cannot stand in for the other |
| Native valuation skips entirely zero balances and uses validity masks | [valuation](../../../rust/crates/quantbt-engine/src/account/native_currency/valuation.rs), [public output](../../../rust/native_event/src/financial_output.rs) | Missing base FX need not invalidate a cash-only account; numeric0 with false mask is not NAV0 |
| Current event estimate is heuristic, not a whole-output certificate | [capacity](../../../tools/q121_runtime/limited165/capacity.py), [packet admission](../../../tools/q121_runtime/limited165/packets.py) | Retain HOLD_OUTPUT_BOUND until an emitter/byte proof exists |
| Native retains tombstones/inaccessible rows beyond accessible400levels | [retained cap](../../../rust/crates/quantbt-engine/src/orders/liquidity_v1/types.rs), [snapshot output](../../../rust/crates/quantbt-engine/src/orders/liquidity_v1/book.rs) | Accessible depth is not retained-output cardinality |
| Quote principal and fee may touch the same bucket in one operation | [spot postings](../../../rust/crates/quantbt-engine/src/account/native_currency/operations.rs), [fees](../../../rust/crates/quantbt-engine/src/account/native_currency/fees.rs), [cold uniqueness rule](../../../tools/q121_runtime/limited165/cold.py) | Replace the false unique-bucket rule with ordered continuity and independent fee reconciliation |
| Current cold money oracle expressly omits source/liquidity validation | [cold result](../../../tools/q121_runtime/limited165/cold.py) | Money PASS alone will not qualify source-depth/price execution |

Readback of existing plain JSON confirms W0/W1:10,629/11,387rows, two complete
reads,8,010,156expanded bytes and zero outstanding reservation. BASE/COMPETE
holds109/109/191/191; negative GAP holds21/24. These are metadata counts, not
an independent recount of payload events. No compressed payload was opened.
Exact invalidation causes, retained key counts and timestamp-density witnesses
are absent from the compact summaries; they stay UNKNOWN in this design.

## 2. Explicit FX Invalidation

### 2.1 Additive Wire And Capability

Proposed feature: `financial_fx_invalidation_v1`, default absent. Reuse the
existing immutable `CarryEvent`/financial envelope, not a new endpoint or
Python valuation engine. New kind `fx_invalidate`, payload `(asset, reason_code)`;
rate/reference remain literal0, law`per_period`, fees empty. Proposed reason
codes distinguish reference unavailable, stale reference, source gap, conflict
and explicit revocation; preserve original reason text/source lineage sidecars.
Unknown codes/currency, numeraire invalidation or nonzero unused fields reject.

Required capability must be derived from event content in Python and checked
again by the compiled reader before constructing/mutating an account. Existing
capabilities/schema/API0.4/ABI0.5 and positive-only requests remain unchanged.
The current exact wheel is not certified for this feature; package version
alone cannot activate it. Old readers fail with the documented capability
error, never ignore the event or silently choose a different backend.

### 2.2 State, Timing And Knowledge

- Invalidation clears `frame.fx_to_reporting[asset]` to`None`; retain a typed
  validity/provenance tombstone for audit. No balance/posting/fee/reservation,
  position, debt, cashflow, margin policy or order quantity is changed.
- Propagate missing underlying FX through the existing share-value dependency
  rule. Preserve native valuation issues and valid masks. Do not replace missing
  prices with0, USD/stablecoin assumptions, the last close or future marks.
- Unchanged held inventory or debt requires valid FX for a valid account NAV.
  Entirely zero exposure may leave cash-only NAV valid, as the existing engine
  permits. Raw financial facts remain available even when NAV is null.
- Set invalidation effective at its **available** frontier. Keep economic,
  available and client-received clocks distinct; late information cannot rewrite
  prior snapshots. A client cannot observe it before receive time.
- For this pilot, invalidation is an Exchange/Observation event after the exact
  last book row in the closed source timestamp group, by explicit cause. No
  signal/action inside a tied group; no millisecond rounding or fake timestamp
  shift. Same-timestamp arrival tests must prove observation-before-execution.
- Valid and invalid observations use one monotonic source/revision lane. Keep
  tombstone identity after clearing the numeric value; an old positive retry
  cannot resurrect it. Fresh restoration requires a genuinely later permitted
  source witness, not merely a newer publication timestamp for old data.
  A held invalidation record is not removed to reduce work/counts.
- Identical retry is idempotent; conflicting identity rejects. Observation/state/
  trace commit or rollback together, including any derived share refresh. Owner
  reset/checkpoint must retain source/validity identity without cross-run leakage.
- A GAP remains quarantined through the cell; new FX alone cannot reset book
  validity. No new source epoch, liquidity replenishment or gap recovery here.
- Cash-funded spot admission remains governed by actual quote spendability and
  native book constraints. Invalid reporting FX is not a license to invent
  credit or tighten/relax margin predicates. Do not extend committed order-risk
  observation V1 to liquidity: its existing [guard](../../../src/quantbt/core/order_risk_observations.py)
  explicitly excludes that combination.

Natural age expiry still uses `now-economic_at > maximum_age_ns`; equality
remains valid. Explicit revoke is effective immediately even inside that age
window. Age expiry and revocation are different evidence, not replacement clocks.

### 2.3 Actual Bridge And Identity

Future lowering must preserve all invalidation witnesses/causes, closed groups,
oldest quote age, input ordinals and GAP labels in a new descriptor identity.
Valid/invalid FX IDs and source_sequence share a collision-free allocator;
renumbering requires new request hashes, never relabeling an old seal. Bind
every new event to its book dependency, not just a matching timestamp. The
compact summary lacks those causes: no runnable request is built from it now.

The existing parsed-row checkpoints can later avoid raw/normalized rereads.
Their raw sizes are5,875,250+6,492,658 =12,367,908B. **Reading/decompressing
these is not authorized in this design.** A future explicitly bounded derived-
checkpoint admission can verify both identities and publish the required
cause/key/density manifest once; source decoder budget need not be reset.

## 3. Full Output Bound Contract

### 3.1 What Is Known, What Is Not

The packet has limits4MiB,256arrays,256KiBheader and reserve9,175,040B
(`2*4MiB+3*256KiB`). These limits are not evidence that any source case fits.
Current request uses `observation_plan=None`: no NAV history is collected.
Do not enable history silently or infer a path from terminal NAV.

Known component facts, **not a complete result bound**:

| Component | Safe scope statement |
|---|---|
| Input source | R=10,629/11,387; <=800levels in one row; declared accessible L=400/side |
| Static probes | P<=4, no callbacks/parents/recorded reports; partial/no-fill branches remain |
| Committed depth fills | Loose F<=P*L=1,600; this does not promise a400-level sweep succeeds |
| Retained depth output | K<=65,536; numeric layout `(3*u64)+(1*i8)+(5*i64)+(1*bool)` =66Kbytes |
| Worst allowed retained depth | 65,536*66=4,325,376B, exceeding4MiB **before** other output |
| Existing report budget | maximum_orders8*maximum_reports512=4,096 combined capacity, not a full byte bound |
| FX invalidation | Adds observation/trace/clock records; include them in new bounds, do not reuse positive-only counts |
| Journal | A fill can emit quote principal, base credit and separate quote fee; reservation transfers also count |

Actual K, complete getter cardinalities, per-timestamp shifted feedback, error
strings, archive/header overhead and future invalidation rows are not proven
from current summaries. A maximum above4MiB means **the generic bound cannot
certify fit**, not that the actual W0/W1 output is measured oversized.

Native depth staging also rejects more than62operations in a sweep; with one
reservation-release operation, at most61nonzero fills fit that staging packet.
Earlier acceptance/reservation can already be committed. Keep a targeted
61/62boundary proof/preflight obligation; do not truncate prices/quantity,
change recipe or raise native capacity in this design.

### 3.2 Certificate And Pre-Mutation Gate

Proposed `quantbt.q121165.full_output_bound.v1` certificate binds request hash,
compiled artifact/descriptor, all component versions, retention, result/getter
roster and writer/decoder versions. Every included field has:

`path, dtype/shape or string schema, count_upper, derivation, validity mask,
alias multiplicity, byte_upper, required/optional status`.

Budget the complete declared public result and required provenance sidecars:
balances/positions, journal/fees, orders/reservations, exchange/account reports,
delivery flags, carry/product traces, final liquidity including tombstones,
scalar counters, definitions, metadata/issue strings and requested history.
Zero-length arrays still have container overhead. Getter aliases/history copies
count separately unless a versioned lossless codec preserves references.
`full public result` does not imply an exported full internal scheduler/source
trace: mark unavailable trace coverage explicitly; never fabricate it from
final arrays or counters.

Prove array count/bytes, expanded NPY members, NPZ members/directory/headers,
JSON header and manifest, encoded blobs and emergency reserve separately.
No favorable compression-ratio assumption. Bind the exact packing libraries
and derive a verified worst-case encoding overhead before execution. Unknown
term ->`HOLD_OUTPUT_BOUND`; proven exceeded term ->explicit non-admission.
Do not raise the old cap or reduce requested audit fields to make it green.

The existing [admit_output_bound](../../../tools/q121_runtime/limited165/packets.py)
checks caller-supplied integers; it does not derive them or enforce native
pre-mutation admission. New static/emitter checks must establish completeness
before any pilot. Optional native byte-budget support, if needed, is a separate
versioned implementation decision, not granted here.

### 3.3 Error And Observation Limits

The current reflective writer captures getter failures and arbitrary Python
message/args/attributes/traceback. A universal4MiB bound for arbitrary exceptions
is not established. Admission therefore needs a closed, artifact-bound native
result/error schema. Unexpected getter/extension/schema failure remains an
uncertified failure with retained intent/available state, not full-output PASS.
No traceback truncation or omitted arrays disguised as successful capture.

Snapshot/cell caps are not whole-output byte caps. Existing observation budget
exhaustion after dispatch may produce `CommittedOutputIncomplete`; it is not
whole-request rollback. Required future error tests must distinguish no-mutation
preflight, atomic current-event rejection and earlier committed financial state.
If complete failure custody cannot be guaranteed within the proposed profile,
that profile remains unadmitted. No retry of a committed account to obtain a
cleaner packet. Existing score/compact/audit economics stay identical.

## 4. Cold Ledger And Source Acceptance

Replace false uniqueness of `(operation,currency,bucket)` with native posting
ordinal/order, exact before->after continuity for each bucket, operation clock/
identity joins and independently expected principal/fee/base totals. Preserve
all raw postings. A duplicated debit must fail continuity or expected cost/
multiplicity, not be silently deduplicated; unrelated corruption must still fail.

Exact tiny example, quote quantum0.01/base lot1: cash100,000counts, buy1base
at100quote, fee0.0004. One operation legitimately contains quote100000->90000,
base0->1, then quote90000->89996. Principal10,000counts, fee4counts, final
quote89,996counts and base1. The two quote postings have the same current
uniqueness key. This is an independent expected-value example, **not a new
executed native control or proof that native accounting is wrong**.

Source/depth acceptance must independently reconcile each actual native fill
against its permitted arrival prefix, eligible per-price age/depth, exact limit,
and session-shared consumption. Reuse request/lineage sidecars when they suffice;
missing output join fields remain a named proof gap, not guessed from money.
No Python hypothetical fill/account engine or alternate matching authority.

## 5. Ordered Handoff And Exit

1. After separate approval: implement narrow FX capability/transport and native
   observation action plus source tests, and fix the cold ledger continuity
   rule with fee/duplicate negative tests. Preserve positive-only requests and
   all numerical economics; no pilot/read/build grant follows automatically.
2. Separately admit bounded derived-checkpoint read/count export. Reuse the
   two saved checkpoints, never repeat normalized/raw decoding. Inventory exact
   causes, retained keys, fill-depth bounds and shifted timestamp fanout.
3. Complete emitter/result/error/writer byte certificate and independent source
   joins; unknown/over-cap remains held. Do not fit the packet by trimming data.
4. Separately approve Rust tests/build/exact-wheel qualification and only then
   fresh staged/handshaken pilots within explicit output/time/call budgets.

Future FX/output/ledger acceptance cases are enumerated with exact expectations
in the witness register. Current checks validate design metadata/arithmetic,
not those future financial tests. Owner's original all-algorithm/task/fill and
observed/calibration requirements are not waived. Six source descriptors remain
HELD, Q121-16.5OPEN, no16.6/CI/push/release.
