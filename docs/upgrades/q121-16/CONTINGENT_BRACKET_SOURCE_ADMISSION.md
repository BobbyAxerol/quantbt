# P1 Actual-Fill Basis And Shared Contingent Bracket Source

19 November 2026 UTC; baseline `22ef29c`. Continue the
[approved P1](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[ownership](../../architecture/execution-plan.md) and
[completion contract](COMPLETION_EXECUTION_CONTRACT.md).
This source integration is a required part of the full P1 implementation, not
its replacement or a claim that a new public endpoint already exists.

## Frozen Resolution Contract

1. Share pure typed resolution, not a new ledger. A positive tick anchor is an
   exact numerator/denominator (first actual fill or actual terminal VWAP chosen
   by the caller's declared activation policy). Price specs distinguish absolute
   ticks, distance ticks and positive fractional distance. Long/short and
   stop/profit determine direction; rounding is explicit using existing numeric
   modes. Reject nonpositive resolved prices, off-grid exact requests and checked
   symmetric-i128/int64 overflow. Do not infer a fill from a price interval.
2. Quantity specs are positive fixed lots or a share numerator/denominator in
   (0,1]. At most64 targets. Every share is independently floor-rounded from
   actual eligible Q0, not requested demand or progressively shrinking residual.
   Fixed-lot oversubscription and total shares above1 reject; no silent clipping
   or renormalization. Unallocated/dust lots form the explicit residual runner.
   The resolved stop covers actual Q0 before exits; these are quotas, not twice
   reserved working orders. Runtime commitment/arbitration integration remains
   required before any continuously protected-runner claim.
3. Python oracle and Rust domain resolver use existing exact numeric/count and
   rounding primitives. No new account mode, tick inference or fee/sizing
   relaxation. Keep resolvers internal to the shared contracts until actual
   route integration and capability/installed qualification; no top-level export.
4. Extend the existing generic session's accepted-revision parent facts with
   opt-in actual-fill basis: first fill price, cumulative actual quantity,
   cumulative price*quantity and fill count. This owner has floating contract
   quantities, not the exact-lot native-currency account. Facts use actual
   accepted fills after slippage, independent of report retention. No extra
   basis column allocation or fill arithmetic when disabled. Alias replacement
   starts a new basis; retry/abort/checkpoint/reset preserve the declared owner.
   Capture may change only before any accepted order/execution/transaction.
5. The native-currency AlgorithmBracket already has actual-lot/commitment state;
   specialized IntrabarIntentTape has a single TP. They are not interchangeable
   financial owners. Later integration must reuse these pure level/allocation
   contracts while preserving each route's actual accounting/clock. Generic
   OCO must not cancel TP2--4 merely because TP1 fills. Full multi-TP tape,
   lifecycle, partial/cancel races, public/Numba/Rust/WFO and P2/P3 stay required.

## Expected Values And Tests

- Actual anchor110, not signal100: long stop10%/profit20% =>99/132;
  short =>121/88. Fractional VWAP and explicit rounding have independent cases.
- Requested10, eligible actual7, four20% targets =>1/1/1/1 plus runner3.
  Total shares/fixed lots cannot oversubscribe, including mixed specifications.
- Actual4@100 +6@110 =>quantity10, first100, weighted sum1060, VWAP106;
  rejected/unfilled orders must not create this basis. Side, fee and contract
  multiplier do not redefine a quantity-weighted execution price.
- Core source tests cover actual slippage, partial/reduce-clipped quantity,
  terminal/replacement aliases, zero-retention, transaction retry/abort,
  checkpoint/fresh/reset and disabled-path equivalence.
- Existing parent/chronology/accounting Rust regressions must pass unchanged.
  Exact compiled rosters are required; authored tests are not executed evidence.

## Execution And Resources

Opening read03:28:01UTC; two-hour wall ceiling, not reset by successor. Source
commands<=600seconds, offline Rust library compile/tests<=1800seconds with
<=900seconds/command. Disjoint writers then serial source/pure/format/architecture
and exact library binaries. One worker/thread, sourceRSS512MiB/native2GiB,
RAMavailable>=512MiB, scratch<=2GiB, retained<=96MiB+16MiBpublication;
disk reserve>=5GiB pluswholeforecast. No external Python native account/session,
wheel producer, optimizer, study, JIT, network, CI, push or release in this lane.
Retain failures/inputs/binaries and test outcomes. Host ownership/protected hash
readback precedes deletion of exact inactive scratch only and local commit.

## Exit And Remaining Scope

Exit requires typed arithmetic, actual-fill source integration, named Python
and compiled Rust evidence, compatibility/rollback/reset and cleanup receipts.
It does not close P1 or substitute for public multi-TP accounting controls.
Full P0/backend/WFO, P1 multi-TP execution, P2 profiles, P3 official closed-net
outcomes and original16.7/16.8 remain open. No performance or release claim.
