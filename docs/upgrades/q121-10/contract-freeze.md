# Q121-10 Contract Freeze

2026-11-06 Asia/Saigon. **PHASE_AND_PROFILE_APPROVED / IMPLEMENTATION_IN_PROGRESS**.
This is an admission checkpoint, not an implementation/test certificate.

## Authority And Source

- Approved phase: Q121-10 only, after completed Q121-08/Q121-09.
- Base: `49a73e4`, branch `feat/v1.2.1-economics-apf`.
- [Unified plan](../../../upgrade/implement.md#q121-10) and
  [guide A-I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-10)
  govern six existing work packages; no extra phase or acceptance count.
- Reuse `CarrySessionV1`, its causal clock, `FinancialAccountV1`, exact order
  arithmetic, effective rules, received projection and shared liquidity owner.
  Policy state may own task/child lineage and budgets, never money or fills.
- Existing core/native identities remain `1.2.0 / 0.4.3` private source/artifact
  candidates. The approved future pair `1.2.1 / 0.4.4` is not activated here.
- Protected guide SHA256:
  `436752f1b60877f24bfe8453b9e99f9abdf34bade345839b4cb7ab3f633955bc`.
- Protected data companion SHA256:
  `25dd71769e22a01894c1fe8144bf7b98356994929c06f5d46ed38a97dddf55fa`.
- Preserve the unrelated owner edit near plan line34716. Do not stage/revert it.

## Owner-Approved Semantics

Owner explicitly answered both questions: "Duyet contract khuyen nghi" and
"Duyet cau hinh khuyen nghi". This freezes the following semantics and resource
budget before expected traces and new runtime implementation.

1. BBO same-side buy=bid-k/sell=ask-k, opposite-side buy=ask-k/sell=bid-k;
   general k, not queue rank. Decision-fixed, arrival-resolved and refresh-before-
   submit remain distinct. Missing/stale levels reject; no invented depth.
2. Generic bracket protection follows actual eligible parent fills. Software
   OCO cancels siblings on fill, through actual cancel latency. A native trigger-
   cancel or attached-order profile remains separate and needs pinned source
   rules/eligibility; no venue-exact mapping is inferred from a generic fixture.
3. Trailing consumes ordered, available observations, with explicit trigger
   source, activation, distance and child type. No future-high update followed
   by an earlier-low execution. Stop-limit triggering does not imply a fill.
4. Chase declares cadence, reference/offset, post-only, max distance, attempts
   and deadline. It stops with an honest remainder; no implicit market escalation.
5. Visible slicing/TWAP retains working and cancel-pending commitments. Only
   released quantity can replenish; actual late fills revise budgets exactly
   once. Fixed child sizes by default; randomization requires an explicit seed.
   A native hidden reserve is not silently represented as visible slicing.
6. Horizon expiry explicitly abandons/returns incomplete. No successful task
   completion inferred from accepted children or terminal child states.

Detailed split-TP allocations, protection activation variants, random-size
bounds and per-policy timer/attempt values must be explicit in the test profile,
not new global defaults. Quote-sized tasks preserve original demand units and
trade-notional versus fee-inclusive policy across child revisions.

## Required Work And Evidence After Freeze

| WP | Required executable behavior | Acceptance focus |
|---|---|---|
| W01 | General BBO reference and resolve frontiers | Side/level/age/grid; actual fill role; missing depth |
| W02 | Parent/protection/OCO graph | Partial/cancel/split exits; rejection; reduce-only ceiling; races |
| W03 | Trailing and triggered child orders | Ordered extrema; gaps; triggered but unfilled |
| W04 | Chase using effective revisions | Amend reject/queue loss; max attempts/distance/deadline |
| W05 | Visible slicing/TWAP task budgets | Late fills; pending cancel; release/restore; terminal remainder |
| W06 | Public native financial-order route and output | Actual commands/fills, actor views, costs and bounded resources |

Register tiny independent amount/quantity/event-order oracles first, followed by
targeted state/property, mutation, differential and short public-route pilots.
Cover T33-T40/T66, E121-32..36, R121-03/05/12, HDA-09, LEG-03/10/11,
ATM-10, CAU-04 and ECO-03 at their actual phase-specific scope. Do not imply
Q121-11 package or Q121-15/16 installed/render certification from unit coverage.

Required outputs include the policy catalog, parent/child and budget-race traces,
OCO profiles, completion report, native mapping matrix, actor views, runnable
public examples and canonical chart-ready quantity/time/price data specification.
Report conformance, observed integration and empirical calibration separately.

## Resources And Cleanup

Read-only admission observed15,824,515,072available bytes,6,222,762free inodes
and8,199,643,136available RAM bytes. These are a checkpoint, not future capacity
guarantees. No build/test/import/network owner has been launched in Q121-10.

Approved inherited limits: one OS-flocked MAIN executor and one numeric thread,
RSS2GiB, scratch4GiB, retained64MiB, disk reserve5GiB, per-command timeout900s.
No new environment, private-alpha execution, fresh market download, push, CI,
merge, tag, live action or publication. Register exact scratch paths before any
execution. Preserve lock inode, offline dependencies, all prior receipts and
exact wheels. After execution, close author delegates, review host PIDs/handles,
remove only registered inactive reproducible scratch and retain hash/free-space
cleanup proof. An artifact extracted in Q121-09 was cleaned and is not still an
installed candidate; a new proof needs registered extraction/build as applicable.

## Current Disposition

Reviewed [source inventory](source-inventory.md); its author-only delegate is
closed. It identified reusable APIs and the then-missing financial-route
policy ingress, task conservation and market/timer wakes. Initial admission
created no executable owners or scratch; approved execution now uses only the
registered Q121-10 lane. Terminal cleanup is still required before phase exit.

Admission/freeze complete. Rust source gate `rust-oracles-004` passed352tests;
`cold-contracts-001` passed450Python contracts/owner tests. The first Rust fixture
failure remains retained. Native artifact, performance, public-route validation
and phase exit remain **NOT_RUN** until their own source-bound receipts exist.
