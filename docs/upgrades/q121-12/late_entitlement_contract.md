# Q121-12 Approved Historical Funding Entitlement

Owner approved the four-point contract in chat after the partial Q121-12
receipt. This is a narrow W01 closure, not Q121-13 or a new release approval.

1. Actual lots immediately before the economic funding boundary are projected
   from the declared complete opening state and committed canonical operations.
   Requested lots are trace information only. Available-at-publication is the
   knowledge cutoff; no future operation or correction may enter the projection.
2. Funding precedes position fills at the same economic timestamp. A delayed
   publication does not move the economic entitlement to publication time.
3. The latest already-committed fill revision known at sealing is eligible.
   Once sealed, later fill corrections do not change entitlement or funding
   cash automatically. Only an explicit funding-correction revises that payment.
4. Poisoned/incomplete canonical history, invalid knowledge order or unknown
   account/instrument rejects. The declared opening state is the complete
   pre-run state, not permission to infer an unknown historical snapshot or
   reconstruct missing externally supplied fills. No requested-size/zero guess.

The integer-lot journal lacks settlement-vs-funding subphase rights for a
terminal settlement at the exact boundary, or a backdated terminal settlement.
Those ambiguous mixed-product histories reject explicitly; no phase ordering or
late expiry entitlement is inferred. A local close strictly before the boundary
and a non-closing variation settlement remain queryable. Existing timely
explicit causal/microstep snapshot semantics are unchanged; new historical
requests use the approved before-fill economic boundary, not publication order.

Keep timely funding's existing boundary-first fast path and all fees, native
quanta, rounding, product guards, payment identity/revision and account authority.
The historical query projects integer lots and settlement closes only; it does
not re-run orders, strategy, cash accounting or risk. All output retentions keep
the necessary canonical history. An additive native capability guards old wheels
without changing API0.4/core ABI0.5 or activating package versions.

## Admission And Test Plan

Baseline f7d8128; branch feat/v1.2.1-economics-apf; preserve the unrelated owner
hunk in implement.md. Read Q121-12/W01 and linked guide funding/causality/revision
contracts. Earlier failing/partial records and cleanup remain immutable.

Measured admission:15,607,549,952available bytes and6,221,414free inodes. Reuse
the existing tooling/offline dependencies; one serial OS-flock owner, one CPU
thread, RSS<=2GiB, scratch<=4GiB, retained<=64MiB, reserve>=5GiB, command<=900s.
Same exact registered scratch roots from test_execution_plan.json; native
revision2 is a fresh offline source build because Rust changes invalidate
candidate001 reuse. No new environment, data download, optimizer or private alpha.

Tiny Rust tests: prior fills/partial/reversal; same-timestamp fill exclusion;
opening state; close/variation settlement; corrections before/after seal;
missing/poisoned history; checkpoint and retention. Public Python tests: closed
current position with nonzero past entitlement, maturity/availability frontiers,
future rate/correction mutation, once-only payment/correction, explicit old-wheel
guard and actual spot/perp round-trip. Re-run relevant source regression and
family packets/cost on exact revision2; architecture without raised thresholds.

Retain build/test receipts and exact wheel/extension hashes. A new named cleanup
receipt must preserve the first round's cleanup.json. Host PID/FD/maps checks
precede deleting only registered inactive scratch. Close W01/phase only after
actual late-funding, accounting/chronology, artifact and cleanup gates pass.
