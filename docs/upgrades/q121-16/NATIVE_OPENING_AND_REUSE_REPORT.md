# Native Opening Boundary And Retained Witness Reuse

24 November 2026 UTC. **Five selected requirement profiles qualified;
Q121-16.7/16.8 and final handoff remain OPEN.**
[Result](native_opening_reuse_result.json),
[register](effective_requirement_register_native_opening.json),
[plan](../../../upgrade/implement.md#q121-16-8).

## Actual Opening Decision

Two new complete public `event_driven` static-order accounts use the existing
native `financial_ohlc_controller_v1`, not a newly introduced callback or
matcher. Both start with 1,000 modeled USD, fee 0.0004, tick 0.01, lot 0.001,
gross initial margin 10% and maintenance margin 0.5%. Only the later completed
RANGE changes: H/L/C/capacity 125/85/100/200 lots becomes 105/99/103/500 lots.
The opening price 100, prior signal, distance, opening capacity 600, all IDs,
clocks, second neutral OPEN and full horizon stay identical.

| Measurement | Base | Future RANGE Mutation |
|---|---:|---:|
| Opening actual position, lots |600|600|
| Opening cash and NAV |999.976|999.976|
| Opening fee |0.024|0.024|
| Stop / take-profit from actual fill |90 / 120|90 / 120|
| Terminal position, lots |0|600|
| Terminal net NAV |997.9528|999.976|
| Total fees |0.0472|0.024|

One lot is 0.001 unit. Base fills 600 at 100, stops 200 at 90, then exits the
latched residual 400 at the next open 100. The mutation touches neither stop
nor TP; a neutral next OPEN does not create a reversal or implicit flatten.
These outcomes prove the changed suffix was actually exercised, rather than
comparing two inactive runs. They are not competing alpha recipes.

At the internal opening frontier, all 24 observation fields across 13 snapshots,
including ragged account/wallet/position/price rows and invalid reasons, match
byte-for-byte. Every order-report field/mask/reason, fee, controller audit row
and posting through that frontier also matches. Cold stdlib decoding independently
checks all 139 native buffers per account, complete posting continuity, actual
fills, fees, inventory and NAV. Complete native/public output was saved before
assertions; no terminal forced-close comparison or truncated replay was used.

## Information Rights And Limits

Native OPEN receives only its typed opening price, supplied prior signal and
distance, and finite modeled capacity. It has no final H/L/C/V fields; RANGE is
a separate later action. Source admission may inspect future event kinds/counts
for capacity and authority validation, not future RANGE values for this decision.
This is not a physical sandbox against arbitrary future source changes.

CAU-02 combines this actual native opening actor with the already executed
public numeric closed-bar/earliest-next-open witness: its order fills at 110,
quantity 1, final equity 10,020. Eight reached Python members remain identical;
that account was not rerun. The structural Python profile remains close-only:
there is no claimed Python `on_bar_open` API. Opening capacity is modeled, not
completed bar volume. Caller-supplied prior signals must themselves be causal.
No observed tick-path or venue-calibration claim is added.

## Reused Original Evidence

Main authentication verifies 62 retained references, nine original source
preimages and 12 named successful JUnit outcomes, retaining failed enclosing
suites. Changed source files are joined by the selected reachable branches,
not by an assertion that the entire financial engine is unchanged.

| Requirement | Qualified Selected Scope | Important Limit |
|---|---|---|
|T27|Post-only amendment becomes marketable during latency; rejected command reports `POST_ONLY_WOULD_TAKE`, no taker fill|The earlier accepted order remains working; rejection must not falsely terminalize it.|
|T48|Client received-bar-liquidity view hides completed volume before close and exposes it afterward|Declared bar-conditional/participation profile, not a raw opening OHLCV callback.|
|T68|Actual exception and liquidation owners reset to fresh-equivalent results, including the qualified typed replacement|Selected scalar owners; no blanket all-worker/RNG/funding guarantee. Old failed typed capture remains uncertified.|
|T69|Independent financial candidate accounts remain distinct from one continuous deployment account|Seven retained mode/schedule cells and three retentions use no-callback passive accrual controls; not every strategy/family.|

The future RANGE pair and those four exact joins move the register from
147 to **152 selected profiles**, retaining **3 accepted limits /155 OPEN**.
Original 310 IDs, 734 fields, 96 work packages and five manifest identities are
unchanged. This is not whole-requirement/all-profile or whole-guide acceptance.

## Work, Failures And Next Steps

Current qualification has one prospective pure node and two actual financial
nodes: three distinct current PASS nodes. An earlier constructor-only execution
of the pure node also passed; it is historical, not another distinct test.
The first public harness failed before native construction because it passed
`report_level` instead of facade `profile`; its successor fixes the call and
adds a constructor gate. The financial requests did not change. Read-only main
joins also retained two verifier-schema failures and one archive-command quoting
failure. Exact before-images, all FAILs and costs remain; no account was retried.

Core 1.2.1 `5fd2a1ea` and native 0.4.4 `d8f8c07a` remain unchanged. No optimizer,
fit, build, download, old account replay, CI dispatch or default promotion.
Native and full public output caps are unchanged. Terminal host-owner checks,
two complete protected reads and exact scratch/target cleanup are separately
required by the result index.

CAU-13 still needs the actual generated-decision/terminal-score/economics/state
owner join, not a speculative permission API on immutable input interning.
Remaining requirement dispositions, final manifests/docs/privacy/migration and
handoff remain open. R05 stays numerical INCONCLUSIVE; 16.6 is not reopened.
