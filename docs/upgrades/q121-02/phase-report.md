# Q121-02 Phase Report

## Disposition

`LOCAL_SOURCE_BOUNDARY_QUALIFIED / PHASE_REVIEW_READY / NO_NEW_FINANCIAL_CAPABILITY_PROMOTED`.
Owner-approved scope and candidate pair **core1.2.1/native0.4.4** are frozen.
Implemented source: `15c6a7e`. Native API0.4 and core ABI0.5 remain distinct
legacy axes. Package metadata and installed baseline remain1.2.0/0.4.3; no new
extension, wheel or sdist was built. The next phase requires separate approval.

Authoritative references: [Q121-02.A-I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-02),
guide4-6/26-27/30/37-38, [data companion](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md).
Both guide hashes and the historical plan body remain unchanged.

## Work Packages

| WP | Implemented and verified | Boundary of conclusion |
|---|---|---|
| W01 | Stable asset/instrument/account IDs; aliases and dense bindings; physical position separate from attribution. Tick/definition revisions do not change physical keys. | Keys do not implement hedge inventory, isolated collateral or a financial transformation event. |
| W02 | Typed base/quote/contracts/shares/debt quantities; explicit multiplier/settlement, signed/zero/bounded price domains, inverse/quanto prerequisites, budget distinctions. | Nonlinear products and fee-inclusive non-quote spending cannot silently lower to linear accounting. |
| W03 | Exact18-decimal grids, checked int64 counts/i128 intermediates, rational common lots, purpose rounding, per-event currency posting and unit-specific analytical tolerances in Python and pure Rust. | No full fixed-point rewrite, actual posting engine or fill guarantee. |
| W04 | Immutable definition/profile revisions, effective/knowledge lookups, applicability and explicit current-rules counterfactual consent. | Dynamic definition changes require a later scheduler; static lowering rejects them. |
| W05 | Bounded checksummed mini consumer, actual row coverage/clocks/sequence/staleness/visible size, units/asset/scale joins and financial opening modes. | Synthetic mini pack only. Rate is not capacity; observed depth is not queue priority. Restore/prefix schemas do not implement restoration. |
| W06 | Independent request/result/data/instrument/numeric/API/ABI handshake, actionable failures, known legacy snapshot readers and typed chart field contract. | Negotiation is not a new native execution implementation or APF renderer. Old0.4.3 cannot acquire Q121 capability by version label. |

Existing endpoint names/default call forms remain. Keyword-only catalog/cutoff/
handshake options extend the existing `prepare_instruments`/`prepare_execution_plan`;
`prepare_market` accepts a verified mini bundle. No new account engine, provider,
per-method endpoint, strategy code or WFO/sampler/selector/Ridge change was added.

## Numerical And Execution Witnesses

- Allocation100 at price100 with multiplier10 gives0.1contracts; a10-point move
  produces10settlement units, not100. The actual public rename witness has one
  fill:0.1contracts at110, terminal mark105, equity1000 -> 995 with no fee/funding.
  Renaming alias/assets/venue and changing a compatible tick preserves equity,
  positions and fees. This is a single-instrument witness, not multi-venue priority proof.
- Steps0.06/0.10 imply common step0.30. With capacity0.50,0.30 is feasible and0.40
  is not. Unequal native/package ratios, negative counts, zero prices under the
  appropriate domain, overflow and exact boundaries have independent controls.
- The shared125-case finite corpus runs in Python and Rust. Enumeration and
  rational inequalities independently check grids/budgets; sharing expected data
  does not make the two language runs independent economic studies.
- Per-event rounding is preserved: two tiny fees need not equal one aggregated fee.
  Analytical tolerances never relax exact lattice/identity comparisons.
- The mini ADP-CORE consumer subset contains13rows/two market instruments. It
  includes explicit zero capacity, distinct borrow rate/debt/claim/fee/FX roles,
  hashes and expected arithmetic. It is **not** a13-row financial ledger certificate.

## Correctness Review Closure

Cross-review found and closed exact-input float coercion, mid-run newly known
rules, missing bundle/catalog asset-scale joins, ignored canonical tick/max-order
constraints, stale rule/binding replacements and missing legacy slot defaults.
Canonical fields are now checked before lossy conversion. Off-grid command
values reject before compilation; callers can explicitly quantize by purpose.
Commands are not silently rewritten by the new guard.

Trusted snapshot restore re-seals market/calendar buffers against immutable bytes;
ordinary `setflags(write=True)` cannot invalidate their hashes after copy/pickle.
Known legacy registry/plan states migrate with explicit defaults; unknown schema
or field counts reject. Canonical pickle writers use a versioned restore entry
so an older reader cannot silently discard the new binding. The JSON consumer
never imports or loads external pickle payloads.

Extra ingress guards reject unconsumed profile fields, wrong settlement/venue,
account numeraire mismatch, multiple settlement assets, advanced financial layers
on a legacy bar executor and uncertified partial-fill volume conversion.
The historical static path cannot use knowledge learned after run start.
An old open-ended definition does not hide a replacement known during the run.

## Tests

Final source-pinned receipt `source003`:

| Gate | Result |
|---|---|
| New Python contracts |385PASS,0failures/errors/skips |
| Calendar/instrument, ACC and baseline-manifest regression |381PASS,0failures/errors/skips |
| Pure Rust domain, debug |18PASS,0ignored |
| Pure Rust domain, release |same18PASS,0ignored; not18additional independent cases |
| Module ownership/import boundary and whitespace |PASS |

The final source hash inventory stayed unchanged during execution. It is linked
from [source qualification](evidence/source-qualification.json). Debug/release
unit compilation is not an extension rebuild. No optimization study was rerun.

Failed intermediate fixture/harness receipts remain: funding not disabled in an
initial control, execution-tape/bar-zero expectations, missing pytest scratch parent,
test construction before a guard and old fixture assumptions after stricter bindings.
The final gate uses meaningful nonzero fills, not two flat accounts as parity proof.
An exploratory broader Phase59 suite could not collect because the existing parent
environment lacks `hypothesis`; it is NOT_RUN, not waived or reported as passing.
Required Q121-02 numerical/property controls and the affected381-case regression pass.

## Preparation Cost

Twenty alternating repetitions after three warmups, two instruments/two bars,
one numeric thread,9,481JSON bytes and258prepared array bytes:

| Surface | p50 ms | p95 ms |
|---|---:|---:|
| Existing frame preparation |3.179 |4.328 |
| Verified bundle, fresh |20.574 |22.334 |
| Verified bundle, cache hit |6.653 |8.535 |

This is cold-path validation cost, **not** a WFO/kernel speedup benchmark. Cache
hits reuse the market allocation and avoid frame/array packing; bounded byte
verification remains. Independent isolated B0 and source default registry
fingerprints/metadata match; source-process egg-info must not identify B0.
The first cost receipt's distribution label was corrected in a new retained
receipt, not overwritten. No new Python/Rust FFI crossing was introduced.

## Resources And Handoff

Admission: one numeric/test worker,1GiB working RSS,600s/suite,32MiB retained,
384MiB own scratch and5GiB free-space reserve. Final source gate reports child
high-water RSS331,784,192bytes, approximately316.4MiB. This is not host-wide RSS.
[Cleanup](cleanup.md) records exact terminal scratch removal and protected hashes;
source, primary environment, public synthetic fixtures, guide, failures and receipts stay.

No known unresolved **in-scope boundary correctness** finding remains. This is
not certification of all cross-product requirements in the guide: the
[coverage matrix](acceptance_coverage_matrix.json) keeps shared financial/hedge/
matching/APF requirements partial or assigned to later phases. Observed market
integration, new financial semantics, native0.4.4 artifact qualification, CI and
publication remain unrun. No empirical alpha/live-performance claim is made.

Next owner decision: review this handoff and approve **Q121-03** separately.
