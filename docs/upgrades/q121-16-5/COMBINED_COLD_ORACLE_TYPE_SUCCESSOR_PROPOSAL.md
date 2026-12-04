# Q121-16.5 - Cold Oracle Representation Repair Proposal

## Status And Exact Finding

**PROPOSED; no source fix or suite run is authorized by this document.** The
[cold diagnosis](COMBINED_COLD_VERDICT_REPORT.md) identifies a list-versus-tuple
comparison at `combined_oracle.py:478`. The full identical synthetic D04 packet
and existing111PASS/oneFAIL/55NOT_RUN are retained; no financial-engine defect
is inferred from this cold-oracle type bug.

## Proposed Narrow Repair And Proof

1. Normalize only the zero-tail comparison's representation, for example
   `tuple(values[2:]) == _ZERO[2:]`. Keep exact cash equalities and the requirement
   that locked/principal/interest/receivable/payable are zero. Do not skip the
   check or alter request, amounts, fees, clocks, risk, dtypes/masks or tolerance.
2. Add focused regression through the real ledger/whole-packet oracle for
   an all-zero tail and nonzero-tail rejection. A standalone demonstration of
   Python sequence equality is not enough. Keep complete verdict.reason in
   assertion diagnostics before any failure, rather than an abbreviated dict.
3. Review dependencies for source-matched PASS reuse; rerun the failed D04
   control, applicable affected cases, the55 unrun cases and new regression
   controls. Do not relaunch all prior tests without a dependency reason.
   Downstream corruption tests must first establish the positive control and
   assert the actual failed invariant, not just any FAIL_CLOSED status.
4. Fresh seal/admission precedes execution. Architecture, truthful certificates,
   docs/custody and exact cleanup follow only if qualification passes. Keep all
   old FAILs and stop on a new failed sealed gate, no automatic retry. Native
   reason-source closure and actual combined account conformance stay separate.

## Resource Admission Still Required

Current grant upper53.431643/90s and source819.959015/900s leave about36.568s in
the current grant; do not reset or assume another30/90s. Retained2,322,432B leaves
36,864B under2.25MiB. Reuse authenticated metadata/reference/compression rather
than duplicating full tables. Demonstrate an admissible command/evidence/cleanup
forecast before launch; otherwise HOLD and present the exact remaining need.
No cap increase or old evidence removal is implicitly approved.

One worker/thread, RSS512MiB/scratch32MiB/phase96MiB, disk5GiB+512MiB/RAM512MiB
reserve unchanged. No engine/account/native/build/market-decode/network/
optimizer/CI/push/release or phase16.6. No automatic claim that fixing the first
assertion proves all later branches or closes Q121-16.5.
