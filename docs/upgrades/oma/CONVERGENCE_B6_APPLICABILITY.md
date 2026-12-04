# OMA scope and remaining acceptance checks for B6

This independent applicability review binds checkout `7971248f9b51259b64c7194e426b317d212a4781`
to the modeled B4 scope and A151/A090. The diff from `1ecd230` leaves
runtime, tests, workflows and packaging unchanged. B4 retains fixed facts,
named feedback and continuation routes, and exact modeled policy profiles.
C1.1 and full BAR1M are excluded. The default remains off.
[B4 and B6 scope](../../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b6--gói-duyệt-một-lần-cho-toàn-bộ-phần-còn-lại-trước-ci) ·
[Guide §§19.4–19.5](../../../upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#194-release-candidate-checklist)

| Gate | Applicability and closing evidence |
| --- | --- |
| A–B · Registry and scope | The immutable 188-row register contains 159 scoped runtime witnesses, four static witnesses, 23 authority rows and two closing tests. The current overlay adds scoped modeled RES-03 and MAR-07 to reach 161 runtime witnesses. All 32 COR/SDK rows have dispositions, comprising 31 scoped runtime witnesses and one static witness. The 23 authority IDs match the union of the ten owner groups. These counts record requirement dispositions. The affected installed test roster follows the guide separately. [Original register](oma-12-acceptance-register.json) · [Current overlay](oma-12-current-pilot-portfolio-risk.json) · [Owner groups](../convergence-owner-evidence-join.json) |
| C · Candidate inputs and clocks | The A151 pair and A090 ELF remain pinned. A151/A152/A153 establish retired-V3 refusal, explicit V4 and the named installed/source routes. Historical V3 stays on its retained roster. A159 verified the offline checkout guard. C1.1's public producer and minute-to-native path remain outside the approved claim. [A151](../q121-16/convergence-a150-a151-v3-retirement.json) · [A152](../convergence-a152-retirement-delta.json) · [A153](../convergence-a153-v3-roster.json) · [A159](../convergence-a159-offline-checkout-guard.json) |
| D · Fixed-fact valuation, feedback and rollback | A152 established same-artifact checkpoint behavior. A161 verifies A151-to-A090 rollback for the named recorded sealed-feedback tape. A162C passes both fixed-fact cases on the same two A162B packets, with zero fresh roots, full admitted-stream/audit-header and observation-buffer parity, and the immutable-policy and off-grid refusals. This adds exact minute-peak and late-mark rollback to the modeled scope. Host cleanup and independent readback verified the retained packets and failure receipts. [Independent review and A161](CONVERGENCE_MODELED_INDEPENDENT_REVIEW.md#a161--sealed-feedback-rollback) · [A162 fixed-fact rollback](convergence-a162-fixed-fact-rollback.json) |
| D · Joint producer/readback | A155/A155B joins actual owned-spot results to RI at horizon 21 and 24 and compares continuous and restored request chains. A163B passes the current installed capped-membership and publication cases plus the foreign-binding control. It preserves a rejected member, delayed publication, denial of changed evidence and zero reader replay. The authentic and adverse archive pairs match across roles. [A163B](../q121-16/convergence-a163-p1-quick-installed.json) Actual signed cash/FX, external census and owner access stay under group 10. [A155/A155B](../ri/convergence-a155-v11-01-installed-readback.json) · [A089 and cross-owner receipts](../ri/convergence-typed-cash-membership-cross-owner-attachments.json) |
| D · Coarse SDK and modeled policy | A156 verifies zero engine and minute calls for the named public-synthetic APF V1 archive on both A151 roles. A164 passes the three SDK-05 coarse guards and all four registered RES-03/MAR-07 literal cases on each A151 role. The guards record eight proposals per role and zero lower-minute preparation on the three named coarse workloads. [A164](convergence-a164-modeled-policy-coarse-sdk.json) Whole-workload performance and venue authority stay separate. [A156](../convergence-a156-acc09-sdk15-installed.json) · [Model policy and native evidence](convergence-policy-rfq-settlement-current-scope.json) |

The authority rows remain with the affected owners. Groups 1–6 and 9
cover Original inputs, dated venue/account or settlement authority and the
pinned Nautilus comparator. Group 7 concerns the excluded public fine
producer and full BAR1M. Group 8 retains representative WFO and performance.
Group 10 retains signed cash/FX, independent membership and actual cutoff
authority. B6's separate RI INT-02 gate still needs four source dispositions
accepted by the guide. Gate E uses the final commit and tree and requires
separate approval. [Owner groups](../convergence-owner-evidence-join.json) ·
[RI intake](../ri/convergence-int02-source-intake.json) ·
[Gate E](../../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit)

## A162 independent artifact readback

The verification rehashed all input seals and both A162B packets, 5,147
bytes for minute-peak and 4,764 bytes for late-mark. Request and caller
seals match A162B. The A162C writer and predecessor outputs have identical
full case objects, including the two admission links and all six
observation-buffer digests, dtypes and shapes. Their native binding
and exact isolated-process origins match the pinned A151/A090 artifacts.
Minute-peak retains `100,120,108,90,110,110` and 25% drawdown. Late-mark
retains `1000,None,990`, with the exact grid and typed refusal controls.

The original A162 import fault and A162B strict identity mismatch stay in
the raw receipts. The V2 identity recomputed from the retained A162C
stream and audit header matches both A162C roles exactly. Replacing
only the explicit owner in the stream, and the account and carry owner
fields in the audit header, reconstructs both A162B writer hashes.
The matched owners are 5 for A162B versus 3 for A162C minute-peak, and
10 versus 6 for late-mark. The remaining header, request and economic
fields agree. The successful A162C comparison uses the complete payload.
The raw commands, JSON, packets, FAIL logs and local input seals live in
`.maturin/convergence-acceptance/attempt-{162,162b,162c}/`. The three
cleanup receipts each record 188 checked host PIDs. Independent readback
verified all 35 retained file seals, disappearance of the registered
scratch paths and the reported 43,716,608 bytes and 923 inodes recovered
across the three removals. [A162 receipt](convergence-a162-fixed-fact-rollback.json)

## Exact selectors for a bounded current delta

A163B completes the three joint readback selectors below. A164 completes
the seven SDK-05, RES-03 and MAR-07 controls on each A151 role. The coarse
runs logged two, four and two proposals by mode on each role. The two
quota variants preserve the borrow and remainder accounting. The two
controlled margin brackets produce maintenance of 250 and 450. The
representative WFO, venue authority and performance gates retain their
separate scope. [A163B](../q121-16/convergence-a163-p1-quick-installed.json) ·
[A164](convergence-a164-modeled-policy-coarse-sdk.json)

- Joint RI/APF readback. Use `tests/diagnostics/test_quick_native_cash.py::test_quick_archive_preserves_cash_capped_member_and_publication_cutoff[static]`
  and `[finalized-stream]`. Package 91 closes at +18 net and two posted
  fees. Package 92 stays registered and rejected with zero fees. The
  archive refuses at cutoff 24 and is readable at 25. Mutated bytes
  and the new inconsistent signed count are rejected. The existing
  `test_native_cash_refuses_other_results_manifests_and_account_routes`
  is the narrower foreign-binding control if an additional denial is
  applicable. [A089 receipt index](../ri/convergence-typed-cash-membership-cross-owner-attachments.json)
- SDK-05 coarse WFO. The registered test
  `tests/q12116/test_oma_sdk_integration.py::test_coarse_public_wfo_does_not_prepare_minute_data`
  has exact IDs `[mode_1_decay-global]`,
  `[mode_4_is_only_robust-per_fold_causal]` and `[mode_5_full_robust-global]`.
  These historical IDs pass the exact older installed roles. The test uses
  366 synthetic daily bars and two Optuna proposals per study. Admit it
  only with its actual allowed optimizer envelope. The historical zero-optimizer
  180-bar fixed workload explicitly uses V3, now retired, and retains
  its predecessor identity. A current zero-optimizer check would need an
  admitted clock-compatible fixture. [Historical installed checks](oma-12-current-installed-compatibility.json) ·
  [Historical fixed workload](oma-12-current-affected-routes-and-fixed-cost.json)
- RES-03. `tests/carry_q12105/test_venue_order_quota.py::test_partial_draw_and_its_working_remainder_share_one_quota_check[False]`
  and `[True]` distinguish one interest and nine pending counts from the
  capitalized case in which the second borrow/fill is refused and pending
  quota is released. Both passed the sealed A002 installed roster.
  [A002 receipt](../convergence-148-receipt.json)
- MAR-07. `tests/risk_q12107/test_venue_maintenance.py::test_guide_mar07_literal_boundary_and_deduction[5000000-250]`
  and `[7000000-450]` check the literal inclusive modeled schedule and
  250/450 maintenance counts. Both passed the sealed A002 installed roster.
  Use one shared runtime lane with the Q121 policy witnesses when these
  named current-impact rows are selected. [A002 receipt](../convergence-148-receipt.json) ·
  [Modeled policy scope](oma-12-report.md#native-res-03-and-mar-07-modeled-closing-tests)
