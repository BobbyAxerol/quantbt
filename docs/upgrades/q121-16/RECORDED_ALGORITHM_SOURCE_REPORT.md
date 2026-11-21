# Recorded Execution And Bracket Policy Source Qualification

21 November 2026. Baseline `f71a465`.
**SOURCE_QUALIFIED; NATIVE_AND_PUBLIC_EXECUTION_NOT_YET_QUALIFIED.**
[Admission](RECORDED_ALGORITHM_SOURCE_ADMISSION.md),
[machine evidence](recorded_algorithm_source_result.json),
[remaining work](EXECUTION_REMAINING_BURNDOWN.md).
This is an increment within approved P2/16.7, not full P2 or phase acceptance.

## What Changed

Added `quantbt.core.order_recorded_algorithms.RecordedAlgorithmOrderBundleV2`,
an explicit frozen schema-2 variant of the existing order bundle. It combines
caller-recorded original execution facts with existing `ActualFillBracket`
tasks. Task generation, acceptance and cancellation remain modeled; this is
not authenticated venue lifecycle or a live OMS. No second account, matcher,
fee calculator or fill ledger was introduced.

The source combines existing `ObservedReport` accounting/dedup and algorithm
refresh. Publication already normalizes fill delta and detail watermarks;
those engine functions were deliberately not changed. Native tasks see facts
at availability, client tasks at received frontiers. Actual clock, retry,
partial-fill and accounting behavior of this new combination still needs the
native controls listed below; source inspection is not that certificate.

The variant requires `order_recorded_algorithms_v1`. Python direct-component
and envelope preflight request it; Rust cold ingress admits the exact class,
schema and permitted combinations. Schema1 fields, default constructor and
serialized field order remain unchanged. The base native order ABI stays1;
the additional schema-2 reader is separately capability-gated. Existing wheels
without that capability must reject the new request, not ignore the policy.

## Explicit Eligibility

| Input | V2 disposition | Reason |
|---|---|---|
| Original incremental/cumulative reports | Source-admitted | Every quantity-changing execution still needs its actual operation |
| Exact retries/repeated totals | Existing authority retained | No fabricated operation or extra anchor weight; native proof still pending |
| `ActualFillBracket`, native/client | Source-admitted | Existing policy owns activation, frozen basis, quota and commands |
| GTC/GTD placements | Source-admitted | Existing finite lifetime and expiry rules remain |
| IOC/FOK/post-only | Rejected | No liquidity model in this route; no reinterpretation as GTC |
| Synthetic opportunities/liquidity/packages/business responses | Rejected | One execution source, no mixed fill authority |
| Fee-volume or definition revisions | Rejected | Source revision reconciliation has not been qualified |
| Recorded corrections, including price-only/exit corrections | Rejected before execution | An active policy cannot silently rewrite its historical basis |
| Nonzero fees in any declared spot base currency | Rejected | Gross entry lots do not certify net-acquired protection sizing |
| Top-level fill/correction operations | Rejected | Recorded reports are the sole fill ingress |
| Product-managed position lifecycle | Rejected | Separate compatibility qualification required |

These exclusions do not delete or change source facts. The existing standalone
recorded replay remains available under its own contract, including its
previously supported corrections. Unsupported policy replay must not replace
an actual recorded fill with zero, a simulated fill or an invented score.

## Verification

| Witness | Current result |
|---|---|
| New typed request/transport cases |42 PASS |
| Source, legacy field-roster and boundary checks |7 PASS |
| Focused recorded/financial transport/bracket/frontier/expiry regression |317 PASS |
| Total distinct current nodes |366 PASS, no skips |
| Touched new Rust module formatting |PASS |
| Architecture |PASS, no threshold increase |
| New Rust unit tests |3 authored, **NOT_RUN** |
| Native rebuild, financial accounts, optimizer, JIT, network |0 |

Source old-reader tests use a Python descriptor stub, not a loaded extension.
They exercise missing-capability rejection and the retained base-ABI contract;
actual exact-wheel handshake and execution remain required. Earlier356/357/358
node runs are history, not additional distinct coverage. The schema1 field
roster is checked against genuine pre-edit source images, plus copy/pickle
witnesses; this is not installed cross-version acceptance.

Independent reviews identified three preflight exclusions and two boundary
issues. The implementation now rejects V2 subclass/schema downgrade attempts.
It also checks callback-generated commands before native staging, not just
templates/scheduled commands; existing lots and ownership guards remain.
The callback scope is derived from the already-lowered recorded/algorithm
plan, not a mutable Python request. Legacy schema1 detection does not import
the new module on an old core. These fixes are source-qualified, not a claim
that all native failure/rollback paths have been executed.

## Custody And Next Required Gates

Retain 18 initial genuine source/document images plus one additional feedback
image captured before its edit. Context-mismatch patch rejections happened
before mutation; no financial retry or erased FAIL is involved. All source
attempts, reviews and command costs remain in the local ledger. Final host
two-pass source/evidence hashes and exact inactive scratch cleanup are indexed
separately; no build cache, environment, account result or private input is
deleted. Peak guarded source tree RSS was222,314,496bytes.

Next: offline Rust tests and one exact native build/RECORD/origin/capability
qualification under a new resource admission. Then admit original incremental
and cumulative/retry controls, delayed native/client frontiers, frozen anchors,
partial/strict-full/terminal activation, cancel/fill races, corrections and
base-fee rejections, prefix mutation, retention and fault custody. The hand
accounting oracle in the admission remains preregistered (final19,986/net-14
for its stated four fills/fees), not an observed result.

Current native artifacts do not certify these source changes. Preserve their
historical scopes; requalify affected native/core artifacts and installed
consumers in16.8. Venue-attached binding, Close-All ownership, generic/financial/
async closed-action authority, R04/R05 and remaining16.7/16.8 still require
completion. No CI, release, default promotion or new research study occurred.
