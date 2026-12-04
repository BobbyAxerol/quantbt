# Native Ambiguity: Actual Public Controls Admission

20 November 2026 UTC, baseline6f5c396. Under the continuing owner's
[completion authority](COMPLETION_EXECUTION_CONTRACT.md),
[Q121-16.7](../../../upgrade/implement.md#q121-16-7) and
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
Previous turn is PROGRESS: current full libraries and one exact wheel qualified,
host cleanup/103052protected paths/two full hashes/local commit complete.

## Frozen Roster Before Outcomes

All ordinary V3 cases use the literal five-bar input/schedule in
`tests/native_event/test_order_ambiguity_history.py`: capital20000, leverage3,
one-way fee0.0004, zero slippage/funding, one unit, symbolBTC. Capture is opt-in;
None remains the old default. No Python financial reference account is rerun.

| ID | Public route, case and expected first observation | Independent money |
|---|---|---|
|PA01 |Orders/backtest,V3 long fill,audit,None; history unavailable |1@102,fee0.0408,final19999.9592 |
|PA02 |Same typed0.5,limit1;code2/bar1 remains after fill |Same full money asPA01 |
|PA03 |Orders score,V3 short fill,limit65536;code2/bar1 |1@98,fee0.0392,final19999.9608; discarded fills not invented |
|PA04 |Backend public static,prepared market,ABI0.4,long cancel,limit1;code2/bar1 |No fills/fees,20000; cancel adds no creation |
|PA05 |Unprepared public callback,short expiry,standard,limit1;code2/bar1 |No fills/fees,20000 |
|PA06 |Prepared run,audit,waiting child,limit2 |Parent observed0/null,child unobserved/null;20000 |
|PA07 |Same prepared runner,fresh untouched strategy,limit2 |Observed0/null,20000; prior result detached |
|PA08 |Same prepared runner,dense score,long fill,limit2 |Code2/bar1;19999.9592,fee0.0408 |
|PA09 |Same prepared runner,scalar score,long fill,limit2 |Same history/scalar money; no invented dense paths |
|PA10 |Prepared window on shifted eight-bar tape,[2,7),limit2 |Code2/bar3,fill absolute4@102;final19999.9592 |
|PA11 |Same window,mutate only absolute5:7 to112.2 |Same earlier history/fill/first3window equity;final20010.1592 |
|PA12 |Orders,V4OLHC,long returning stop-limit,limit1 |Observed0/null,fill1@90,fee0,capital1000->1010 |
|PA13 |Prepared callback scalar,V4OHLC,short counterpart,limit1 |Observed0/null,fill1@110,fee0,1000->1010 |
|PA14 |Orders/public score,explicit empty commands,limit1 |Available complete empty history;20000,no fills/fees |
|PF01 |Typed static waiting parent+child,limit1 |Explicit capacity failure,not a successful history or whole-bar rollback claim |
|PF02 |V4callback waiting parent+child,limit1 |Explicit capacity failure; keep actual available error/partial owner,not certified history0 |

PA06--09 share immutable preparation in one worker, never a strategy/account/order
owner. PA10/11 also capture a read-only actual intermediate history after
absolute bar4:raw executed length3/public end5/completeFalse,source window[2,7).
Final raw length5/public end7/completeTrue. No future extrema or fill inference.
Cross-producer history compares explicit semantics/IDs, not native creation
sequence against Python command slots. Full same-profile financial paths,
fills/fees and available lifecycle fields are compared separately.

## Ordered Gates And Custody

1. Source-only roster/oracle/writer/negative gates and architecture; no native
   account during pure collection. Freeze source/test/fixture identities and
   complete prior library/wheel custody. Tests are not invocation counts.
2. Fresh-stage only exact retained wheelb3215511; RECORD/origin/API0.4/ABI0.5,
   unchanged financial descriptor and all three capture capabilities. Prepare
   input/config fixtures without financial calls; no stale cleaned target reuse.
3. Exactly the16calls above, serial by registered group, each unique intent
   written before the call. Full returned public output/raw observed snapshots
   saved before assertions; expected errors retain trace/available partials.
   Capacity failure does not imply earlier creations were rolled back. No
   financial retry/replacement; unexpected failure stops subsequent groups.
4. Cold readback and independent literal/accounting/prefix/parity/ownership
   checks without native imports or account rerun. Keep discarded paths missing.
   Historical Numba/primary-Python controls may be read by exact hash only.
5. Report/status/plan/journal, host ownership, two protected full hashes and exact
   ignored inactive scratch cleanup; local commit. Preserve every FAIL and cost.

Fixed-fixture measured-output/failure-custody admission: complete public archive
<=2MiB, native snapshot<=4MiB/256arrays/256KiBheader, full data before assertion.
No field/audit truncation or cap increase to obtainPASS. Unknown/unserializable
producer data remains an explicit unsupported custody gap,not fabricated output.

## Budget And Non-Goals

Lane `order-ambiguity-public-controls-01`, opened15:25UTC, hardstop17:00UTC.
New1800commandseconds including180final custody;120seconds/source/cold command,
60seconds/stage/surface/individual group. One worker/numeric thread,
sourceRSS512MiB/runtime2GiB,scratch128MiB,retained64MiBplus16publication,
diskreserve5GiBplus208MiBwholeforecast,RAMavailable>=512MiB,10000inodes.
No build/JIT/optimizer/research study/network/global install/service change,
completed account rerun, CI/release, default/matcher/accounting/Ridge change.
This is not a performance benchmark or complete16.7/P0--P3/16.8qualification.
All old scope limitations and INCONCLUSIVE results remain unchanged.
