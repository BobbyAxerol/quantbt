# P0 Typed Order Views For Public Rust Integration

19 November 2026 UTC; baseline `661da42`. Continue the
[approved P0--P3 correction](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan)
and [full completion authority](COMPLETION_EXECUTION_CONTRACT.md).

## Required Contract

The public Rust adapter needs actual working-order and command-disposition
facts, not terminal states guessed from requested quantities or a last fill.
Preserve the qualified typed-step V1 envelope and V4 policy hash. Add one
read-only versioned order-view getter on the same `FullReactiveSessionCore`:

- Envelope schema `quantbt.native_event.chronology_order_views.v1`, bundle
  fingerprint, committed bar index, active rows and command dispositions.
- Active row14: order ID,symbol,side,type,remaining quantity,limit,trigger,TIF,
  flags,parent,group,OCO,activation,waiting-parent. Integer fields remain i64;
  numeric fields remain f64; do not materialize legacy float rows first.
- Disposition row10: local command row,source command index,action,order ID,
  target ID,accepted bool,reject code,canceled count,event-start,event-end.
  Capture at native command completion, including early rejection/continue and
  zero-order CANCEL_ALL. Acceptance does not imply a fill. Later order outcomes
  still come from actual events/fills/active state.
- Command capture is opt-in before execution, part of the existing session's
  reset/checkpoint/rollback ownership. It is output state, not a second ledger
  or financial policy. Unsupported/uncertain/tentative/current-bar mismatches
  fail clearly. Getter calls cannot advance finance or cursors.
- Requested absence is `None`, not a fabricated empty ledger. Returned buffers
  are detached; mutation, reset or later failure cannot rewrite saved packets.
- Capability/handshake is separate and versioned; old wheels reject before
  mutation. Existing step V1,legacy descriptors,V2/V3/defaults stay unchanged.

Use this in the existing adapter and report owners next. A second read-only
boundary call is a disclosed initial correctness cost, not a speedup or a new
account. Full public static/callback/report/WFO qualification remains required;
this increment is not permission to declare only minimal/score support complete.

## Verification And Resources

Disjoint Rust/Python source writers first. Seal source after they close; pure
dtype/ownership/clock/row/mask negatives and scoped architecture/format gates.
Offline exact Rust library/FFI units, then at most one default wheel; RECORD,
origin, descriptor and new getter verified before up to8fresh direct accounts
cover PLACE/CANCEL/AMEND/REPLACE/CANCEL_ALL/early rejection/expiry/reset/rollback.
Do not rerun the20qualified accounts or old optimizer/studies. Save full inputs
and outputs before assertions; native256arrays/256KiBheader/4MiB,financial
JSON256KiB/public2MiB, no truncation. Unknown failures remain retained and stop.

Fresh3h from00:46:00UTC, source commands<=600s, build/qualification<=1800s with
<=900s/build, controls<=600s/<=120s/account. One worker/thread; sourceRSS512MiB,
native/build2GiB,availableRAM>=512MiB. Retained128MiB+16MiBpublication,
scratch4GiB;diskreserve5GiB+4240MiBforecast. Register source preimages/fixtures,
retain every FAIL and actual cost; host custody/exact inactive scratch cleanup
before commit. No network,optimizer,JIT,CI,release or default promotion.

## Pre-Seal Review Notes

Keep active-view capture opt-in so callers of the already qualified step V1 do
not acquire an unconditional O(active orders) copy. Command-capture false must
remain distinguishable from the getter not being enabled at all. Retain raw
unsupported action identity only with explicit native rejection reason6; never
normalize it into a valid accepted action.

The historical count-only sink returns0from `last_reject_code`, used by older
terminal projection. This lane uses a separate actual-completion accessor,
without silently changing that legacy report path. P3 must audit the affected
legacy terminal-report behavior before final reporting certification; this is
a source risk, not a newly executed public counterexample or accepted waiver.
