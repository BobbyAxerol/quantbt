# Actual-Fill Temporal Lifecycle Qualification

21 November 2026; baseline `440936e`. Seven once-only public accounts on the
exact060028d6wheel PASS account/transition/report oracles and complete cold
readback under the [admission](FILL_BRACKET_LIFECYCLE_ADMISSION.md). This is
generic modeled lifecycle qualification, not venue-attached execution, live
OMS, profitable strategy evidence or full Q121-16.7/16.8acceptance.

## Actual Results

| Case | Required distinction | Actual result |
|---|---|---|
|T01 client |6entry, TP1fills1,4late entry, TP1supplement only1; partialTP2then stop; TP2fills its last1during cancel transit |7fills;10entry/10exit, quote/NAV19,980, frozen100anchor,2lots/target and runner2|
|T02 native |Same physical opportunities, but local cancel is immediate |7fills, same19,980; final135fill is a new market Stop1, **not TP2**|
|T03 terminal partial |Cancel dispatched5,late3fill6,terminal ack7 |7actual entry, activation7/anchor730/7, stop94, TP114/124/134/144;quote19,270/base7/NAV19,970|
|T04 strict-full |Same7actual entry lots/ack, but10requested not met |Activation0/anchor null, no false protection; same account money|
|T05 reject |Actual-fill policy on G01physical fixture; rejected stop and working TP |At5open10,pending stop10,allocatable6,TP4committed;quote1000/base10/NAV2000|
|T06 cancel reject |Actual-fill policy on G03; rejected TPcancel and corrective stop cancel |At6open5,committed5,allocatable0,pending stop2;stop3held until8,then base available3/reservedTP2;terminal quote1502/base5/NAV2002|
|T07 future |Only facts available from20change; compare through19 |All24retained actor/account frontiers plus command/report prefixes identical;later TP2fills at120/21;quote1742/base3/NAV2042|

There are **26actual fills across7accounts**, not26accounts. T01andT02show why
terminal money alone is insufficient: identical prices/quantities produce the
same PnL but different permitted cancellation/child lineage. The native market
stop receives the actual135opportunity, not a fictitious fill at trigger90.
T03/T04distinguish dispatched cancel from terminal acknowledgment and strict-full
from terminal-with-fill. No extra fill, fee, position or capital is synthesized.

Every physical exit is bounded by cumulative actual entry at its own clock.
Each report/watermark/child role joins to canonical principal/reservation/position
journals; TP0has only one supplemental lot after its first fill. Anchor100and
prices125/135/145/155stay frozen despite lateentry120and cumulative basis1080.
Quota runner2is unallocated cumulative entry, not a claim of remaining open
inventory after all exits. Full terminal inventories are preserved, not forced
flat where the fixture still holds spot.

## Histories, Reports And Source Checks

The three business-response cases retain **46/57/62NAV snapshots (165total)**.
All requested grids/closing times and every native/public buffer's dtype, shape
and bits are checked; each snapshot NAV reconciles its own retained wallet,
not interpolation from final NAV. Independent G01/G03boundary assertions are
reused; the original full-request oracle/fingerprint guard is not removed or
changed. New exact successor request identity is checked before those boundary
assertions. Old source/financial receipts keep their original scope.

Official `full_report`/`show_metrics` and cold reconstruction agree. Native
sidecar/report policy identity, activation, frozen exact anchor, current quotas
and runner match. Performance remains
`UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL`; generic asynchronous
closed-action win rate is not invented from terminal flatness or bar hit rate.

24current pure/negative tests and architecture PASS. The first source execution
had17PASS/1FAIL due to tuple/list wire representation, retained with full diff;
only its assertion changed under the
[bounded recovery](FILL_BRACKET_LIFECYCLE_WIRE_ASSERTION_RECOVERY.md), with a
negative scalar mutation. No codec/production/tolerance/cap was weakened.
Those initial17executions are not additional current definitions.

Independent source review also caught two invalid pre-execution assumptions:
TP110crossed a working parentbuy120under STP; native local cancel does not use
the client's transport delay. The archived first design was amended before
seal/outcomes: taker/STP unchanged, targets125+, and explicit distinct native
lineage. These were fixture issues, not reproduced production defects.

## Output And Resources

Seven zero-account fresh-envelope/origin/capability checks passed before finance;
required capability was regenerated after policy replacement. There was one
account per case, no account/study/optimizer retry, no rebuild/JIT/network.
Full raw return and callable sidecar precede public adaptation/assertions;
requested public history, metadata, JSON/text, failure records and inputs remain.

Observed maxima:169arrays,52,584Bnative header,37,334Braw array archive,
89,918Bcombined raw packet and83,932Bfinancial JSON. No field/audit omission or
truncation. The prospective1MiBfinancial allowance for onlyT05--T07was not
needed by these actual JSON sizes, which also fit256KiB; the default never
changed. These point sizes are not universal output/error upper bounds.

All guarded command time through initial cold64.417412seconds includes the
failed source attempt; publication/cleanup and120metadata seconds are additional
in the final index. This is verification cost, not a backtest speedup benchmark.
Keep all FAILs/negative money/old scientific evidence and exact artifacts.

## Remaining Requirements

These cases close the registered relative-policy temporal/reject/cancel-race
controls. They do not turn prior library tests into public/installed proof for
every profile. Relative child-expiry composition still needs a named public
witness or exact dependency-scoped disposition of existing expiry evidence.
Full supported P0matrix reconciliation, venue attached activation/Close-All,
recorded+algorithm ingress, generic asynchronous closed-action authority,
R04/R05and final artifacts/installed consumers remain open.

Read-only P2inventory confirms source boundaries: OKX attached payloads remain
translation-only/`NOT_QUALIFIED`; modeled lowering rejects them. Nonempty
recorded reports with algorithms are rejected at Python and native ingress;
removing guards without correction/dedup/knowledge contracts is not a solution.
Close-All has limited payload authorization, not a dynamic execution ownership
mandate. Existing generic controls are not venue lifecycle certificates.

[Result index](fill_bracket_lifecycle_result.json),
[cleanup](../../maintenance/Q121_16_7_FILL_BRACKET_LIFECYCLE_CLEANUP.md) and terminal
custody require two inherited hash passes and host PID/FD/maps checks before
local commit. Keep complete packets/history/source/data/alphas/environments/
offline dependencies; remove only registered inactive staging/synthetic scratch.
No CI, push, release, full-phase PASS or default promotion.
