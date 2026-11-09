# Stage 1 Native Pilots: Separate Approval Required

Current status: **OWNER_APPROVED_THEN_STOPPED_NOT_ACCEPTED**.
The original proposal below followed the [pure-only proof](STAGE1_PURE_REPORT.md).
Remain in [Q121-16.4](../../../upgrade/implement.md#q121-16-4).

The original proposal was subsequently approved in the separate
[native grant](stage1_native_admission.json). Current result is
[STOPPED_NOT_ACCEPTED after two inactive native cases](STAGE1_NATIVE_REPORT.md),
not eight-run PASS. Six cases remain NOT_RUN; a changed request needs its own
[prospective amendment](STAGE1_BAND_SUCCESSOR_PROPOSAL.md).

## Exact Scope

Eight fresh native runs: basket/triangle x base/adverse x family/generic.
Reuse the four full canonical requests and fixed Jan 3-10/2022 source from the
passing pure preflight. No additional parameter search, alpha, horizon, fees,
rules, capacities or outcome-selected fault/week changes. The family route is
`arbitrage("index_basket"|"triangular", spec, ...)`; comparison is existing
generic `event_driven` with the same native-currency request and audit retention.
No Python live account/matching engine; native package execution owns resources.

Before any financial session: implement and pure-test the cold actual native
report-to-independent-oracle mapping, complete packet roundtrip (including no
derivative positions), per-snapshot source/FX/wallet reconciliation and guarded
writer/session ledger. Literal arithmetic is reused, not replaced by engine
outputs. Same-clock ambiguity must reject rather than invent fill causation.
Independently compare actual fee/resource/debit counts, not requested orders.
Verify the exact qualified wheel/native source identity and restore only its
registered import staging. No rebuild or dependency installation is proposed.

Then execute up to eight sessions once, recording intent before entry and full
finance output before rendering; cold readback must cover all requested buffers,
integer currencies/fees, reservation continuity, native NAV at each observation,
package actual-output ceilings, dust/residual inventory and actual dispositions.
Family/generic comparison uses the exact same requests and full arrays/policy,
not just equal terminal NAV. Rejections/partial/no-fill outputs remain visible.
These short conformance pilots cannot prove profitable arbitrage, observed
liquidity calibration or long-horizon robustness/activity.

## Proposed Resource Budget

- One financial worker and one numeric thread; RSS <=2 GiB, available RAM >=512 MiB.
- <=120 s per financial run; <=1,200 s aggregate preparation/tests/restoration/
  finance/readback, including failures. At most eight new native sessions;
  no automatic retry or reallocation of historical pilot budget.
- Scratch <=64 MiB with exact inventory before use; entire phase retained
  <=128 MiB (target96). Incremental retained **forecast**, not guarantee:64 MiB.
  Existing retained at cleanup is59,314,176 bytes; plus64 MiB is126,423,040 bytes,
  below134,217,728 cap. Guard actual whole-phase footprint before/during writes.
- Eight numeric histories alone have conditional upper bound40,921,136 bytes;
  order/package buffers, canonical requests, headers/logs and copies are extra.
  This is not a compressed-size or peak-RSS guarantee. Admission must inventory
  complete writer groups; if outputs cannot fit, stop for review, never truncate.
- Free disk >=5 GiB +512 MiB and >=10,000 inodes. Reuse current environment,
  source preparation and qualified native artifact. Cleanup only exact inactive
  test/import roots after host PID/FD/maps/cwd and protected-hash verification.
- Zero HTTP, optimizer, native build, new dependency, CI, push, release or16.5.
  Any new correctness/capacity/source issue stops with evidence retained.

Prior basis/carry insufficient activity, accepted options/receipt blockers and
all other remaining-family protocols are unchanged. Approval is for this bounded
pilot scope only, not whole16.4 or sequential next-phase activation.
