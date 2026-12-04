# P1 Multi-TP Integration In The Existing Intrabar Owner

19 November 2026 UTC; baseline `1197c94`. Continue
[approved P1](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[shared resolution](CONTINGENT_BRACKET_SOURCE_REPORT.md),
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan)
and [completion authority](COMPLETION_EXECUTION_CONTRACT.md).

## Financial Contract Before Source

Extend `IntrabarRequestV1` with an explicit immutable `with_multi_tp(plan)`
builder. Default None keeps the old scalar-TP contract, paths, fingerprints and
financial transitions. This lane implements/executes the Rust core before public
transport; no new Python endpoint, wheel capability or installed claim yet.
Full P1/public/Numba/generic partial-parent/venue/WFO gates remain required.

- One existing `IntrabarStateV1` remains the account authority. No controller
  posts independently calculated PnL. Next-open market entry, sizing/fee/leverage/
  constraints remain native. The specialized profile remains full-eligible,
  single-campaign gross-cross/netting, not a partial-liquidity or venue model.
  New multi-TP entry admission checks initial margin after its entry fee.
  Source review found the legacy Python/Numba/Rust specialized predicate uses
  pre-fee equity. Preserve/reproduce that frozen None path here rather than
  silently changing it; shared legacy/default alignment remains an explicit
  P0 account-capacity obligation before final qualification. Register the
  1000capital/1x/10@100/fee0.0004 boundary and a smaller admitted control.
- Multi-TP plans have1..64 typed targets per signal row: shared `LevelSpecV1`,
  `QuantitySpecV1` and explicit existing rounding. Resolve only from the admitted
  fill price/quantity before entry commit; preserve those resolved quotas/levels
  during the campaign. Future signal rows cannot retune an open campaign.
- Require positive explicit lot/tick grids. Float-owner bridges must have exact
  float round-trip to integer grid counts no greater than2^53; otherwise reject,
  not epsilon-repair or saturate. This is a declared float-grid owner, not exact
  native-currency accounting. Shared tick/lot resolution remains checked integer
  arithmetic. Quotas use the same actual Q0; zero-floor targets emit no fill.
- Initial stop must be finite, positive and adverse to entry; target limits must
  be favorable or at entry. Unsupported/minimum-infeasible child allocations
  fail closed before that entry commit, not invented fills or clipped quotas.
  Partial target limits obey submitted quantity/notional minima. Whole-residual
  stop/liquidation/technical closes retain the specialized owner's existing
  minimum exemption, so a gap or small runner is not stranded; this modeled
  full-close convention is not a universal venue rule. No runner-minimum entry
  rejection is invented from a hypothetical future gap price.
  Existing generic/native-currency child-rejection/partial-fill profiles still
  require their own integration and cannot be claimed covered by this guard.
- Only explicit modeled OHLC/OLHC paths in this core stage. Process earliest
  price/risk crossing on each segment, not all targets then whole-bar risk.
  Opening maintenance failure precedes ordinary exits; margin is rechecked after
  each fill/carry. Ties choose risk first, then stop, then stable target index.
  Stop exits all actual residual; TP1 never cancels TP2--64 or runner protection.
- Target fills are resting limits: use declared conservative-limit or opening
  improvement gap policy. Stops use native market/slippage. Reversal/technical/
  session/terminal closes keep existing behavior and report actual remaining
  exposure; no additional forced flatten unless requested.
- Funding uses actual residual exposure at declared open/close settlement.
  Funding precedes fills tied to its boundary and triggers an immediate margin
  recheck. Close-bar path events before the boundary remain before settlement;
  an event exactly at close is processed after settlement. Legacy None is not
  silently redefined. Whole-bar dual-touch ambiguity remains visible even when
  a named modeled path resolves the execution order.
- Retain campaign/target provenance on native audit fills and a terminal residual
  summary. Score/compact/audit economics must match; no dropped requested data
  or callback replay. Audit truncation remains explicitly counted by existing
  retention policy, not a full-output claim. Public error/output custody awaits
  transport qualification; library tests are not public accounts.
  Expose the existing zero-equity liquidation convention with pre/post-fill
  equity, maintenance and the explicit terminal adjustment; fills/fees alone
  must not be reported as explaining that write-off. Autonomous liquidation
  counts as an actual fill, not a submitted order command, matching current work
  units. TP/SL-generated exits retain their distinct command/fill counts.

## Independent Controls

Capital1000/leverage2, zero fees: long10@100, four2-lot targets110/120/130/140,
runner2 stopped90 =>1180. Reverse path stop first =>900. Mirror short targets
90/80/70/60 and runner110. Fee0.0004 gives long1179.128/short1179.272 on the
target-first cases. Actual7 with four20% quotas keeps1each/runner3. Single-bar
and cross-bar ladders, duplicate target ties, empty-floor quotas, gap policies,
reversal/technical/final residual and immutable future-plan rows are required.

High-leverage adverse-first must liquidate at the first maintenance crossing,
not a later stop; profit-first may reduce risk before the same later wick.
Solvent long19 exit gap80 retains618.632 with fee0.0004, while genuine opening
maintenance failure still liquidates. Preserve canonical funding-before-fill
ties, but static SL/TP on coherent OHLC/OLHC ordinarily reaches H/L before C;
do not fabricate an invalid candle or claim an unreachable close-only-target
runtime witness. Actual funding controls use residual after an earlier target,
opening pre-entry exposure, and settlement-driven maintenance failure. Repeat-run
and score/compact/audit financial/metric equality plus legacy regressions required.

## Work And Resources

Opening read03:53:08UTC; three-hour wall ceiling, source600commandseconds,
offline library compile/tests1800seconds, <=900seconds/command. Disjoint source
writers then serial format/architecture/core binaries and complete named rosters.
Oneworker/thread, sourceRSS512MiB/native2GiB, RAMavailable>=512MiB,
scratch<=2GiB, retained<=96MiB+16MiBpublication, diskreserve>=5GiBplusforecast.
Zero external Python financial/session calls, wheel producers, optimizer/study,
network/JIT/CI/push/release. Preserve all FAILs and costs. Host ownership and
protected hashes precede exact inactive scratch cleanup and local commit.

Verification reuse is dependency-scoped: the preceding305Python contract tests
and616engine/48domain units may be reused only after exact source/corpus/binary
hash checks. Execute the entire changed execution-crate roster fresh, including
all existing67tests and the newly authored multi-TP controls. Reused counts are
reported separately, not as new executions or public accounts.

This does not reduce full P1 scope. Public/FFI/capture bounds, Python/Numba,
other supported activation/partial/cancel profiles and Mode4/5/holdout continuity
are mandatory downstream. P0remaining/P2/P3 and original16.7/16.8 stay open.
