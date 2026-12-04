# Partial-Parent Fill-Anchored Bracket Source Admission

21 November 2026; baseline `e8d061c`. Continuing approved P1/P2/P3 within16.7,
not a new phase or waiver of outstanding requirements. Follow the
[plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide10](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-10),
[architecture](../../architecture/execution-plan.md) and
[completion contract](COMPLETION_EXECUTION_CONTRACT.md).

## Gap And Preserved Boundaries

Existing AlgorithmBracket handles absolute encoding-count levels/fixed ordered
quotas, actual partial lots, virtual protection and outstanding commitments.
The exact shared LevelSpecV1/QuantitySpecV1 resolvers and canonical actual-fill
details exist, but are not composed into that financial algorithm lifecycle.
Do not relabel the specialized full-eligible OHLC MTP profile as partial-parent
support, reconstruct requested-price VWAP or create another account engine.

Add one opt-in policy `bracket_actual_fill_v1` on the existing algorithm task,
request, CarrySession/controller, reducer and result surfaces. Preserve all old
policy constructors/defaults and financial quantities/fee/margin predicates.
New capability `order_contingent_bracket_v1` is required only for this policy;
old wheels reject before mutation, not fall back to absolute V1 behavior.

## Frozen Mathematical Contract

- Activation is explicit `first_fill`, `full_fill` or
  `parent_terminal_with_fill`; terminal-with-fill is not strict-full.
- Anchor is explicit `first_fill` or `activation_vwap`, from the actor-eligible
  complete prefix of canonical actual execution details. Never use requested
  limit, last quote, signal or inaccessible native account state.
- Exact integer fill deltas/encoding prices accumulate in checked i128. Dedup
  uses canonical report/detail identities; report retries cannot increase Q0.
  Missing price/detail support stays unresolved and visible, not a zero VWAP.
  Contradictory/regressive correction basis is unsupported and rejects without
  mutating the policy; recorded+algorithm ingress remains separately guarded.
- Freeze price anchor and resolved levels at activation. Later actual parent
  fills increase cumulative quota-basis lots and reapply shared target allocation;
  do not retroactively reprice already triggered/working children. Expose both
  activation lots and cumulative quota basis, not one ambiguous Q0 field.
- LevelSpec uses venue grid ticks. Normalize the exact actual price-count ratio
  by the declared immutable price-tick multiple, resolve/round once with the
  shared numeric rules, then scale back to encoding counts. A later incompatible
  grid cannot silently reprice an existing campaign.
- TP quantities use the shared fixed/share resolver. Incremental/terminal-partial
  activation requires shares; fixed or mixed targets are supported with
  strict-full activation where actual lots equal the registered target. Existing
  absolute/fixed AlgorithmBracket remains available under its original contract.
  Reject invalid combinations before account creation; never clip a fixed quota
  against an unknown partial actual quantity and call it the same quantity rule.
- Each share is independently floored from cumulative actual entry; dust stays
  with the runner. Late fill increases cannot reissue already filled/committed
  quota. Total exits/working/submit-pending/cancel-pending keep the existing
  actual-entry ceiling. Stop/TP OCO/rearm/expiry/deficit logic is reused, not a
  second reservation/accounting engine. Child reject/cancel race remains visible.

New typed immutable input records use existing LevelSpecV1, QuantitySpecV1,
RoundingMode and explicit activation/anchor. Rust owns the mutable basis/resolved
state in existing AlgorithmState; Python only validates/transports it. A bounded
native output sidecar reports complete exact anchor, lots, target quota/runner,
resolution/support/revision and price-grid provenance. Old table widths stay
unchanged; any additive metadata has explicit source/artifact invalidation.

## Required Independent Witnesses

1. Long/short actual first4at100 then6at110: first anchor100 versus full/terminal
   VWAP106; stop/TP distances and fractions agree with independent ratios.
2. First-fill4with four1/5targets gives0each/runner4; later cumulative10gives
   2each/runner2, with prices frozen. Filled/pending targets are not reissued.
3. Terminal partial7gives1each/runner3; requested10 is not the denominator.
4. Partial/full/terminal activation and out-of-order/duplicate/missing details,
   huge integer IDs/products, grid multiple5, rounding and overflow reject paths.
5. Reuse old OCO/cancel/partial TP/stop commitments; add composition tests for
   late parent fill, stop protection deficit and closed/rejected children.
6. Python strict type/immutability/pickle/expiry/quantity/policy guards and
   envelope/direct capability checks. Old constructors/handshake requirements
   remain unchanged when the new policy is absent.
7. No future fill/observation affects an earlier resolved/committed bracket;
   a permitted actual-fill change must change subsequent anchor/quantity.

Source-only ladder first: disjoint workers, genuine existing-file preimages,
frozen source, pure/negative/old contract/architecture/touched-format checks.
Rust tests are authored NOT_RUN in this source lane. Separately admit full
affected Rust/FFI tests, one default wheel and finite actual public partial-entry
controls after source gates; do not substitute source tests for runtime proof.

## Budget, Custody And Exit

Hardstop21November16:00UTC. One source test worker/thread,RSS512MiB,
scratch64MiB, retained128MiB plus16MiB publication/Git; diskreserve5GiBplus
entire208MiBremaining peak, RAMavailable512MiB/inodes10000.
2400commandseconds including120metadata/360custody; inherited controller also
caps measured commands1800seconds; source commands180seconds maximum.
No Rust compile/build/native/Python account/optimizer/JIT/network/CI/release in
this lane. No guarded command while a source writer is live.

Retain all exact preimages/FAILs/artifacts/scientific evidence/source/data/env/
offline dependencies. Host PID/FD/maps twice,two full inherited hashes, exact
inactive scratch archive/readback/cleanup and local commit required. Current
affected native/public/installed/performance claims invalidate until qualified.
Full partial-parent/venue/generic-financial action,16.7and16.8requirements remain
in scope; these are increment boundaries, not easier replacement exit gates.
