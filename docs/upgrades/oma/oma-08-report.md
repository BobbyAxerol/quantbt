# OMA-08 bracket, grid and hard slots

**Entry.** `APPROVED / IN_PROGRESS`. OMA-06 scoped closeout and OMA-07
closeout `fe7b37b` admit the same `/112` producer
`320cc4a80213502a13287531f893ad76754d2fe2`. Run the first actual-account
controls with the OMA-07 wheel and ELF named in its sealed receipt. Use
Q121-10 algorithm and Q121-11 package reports for their existing scopes.
The OMA guide SHA-256 is
`931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`.
[Approval](../../../upgrade/QUANTBT_OMA_06_08_GOAL_APPROVAL_V1_2_VI.md#goi-oma-08) · [Guide §11](../../../upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma11) · [Guide §13](../../../upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma13) · [Unified plan](../../../upgrade/implement.md#oma-08) · [OMA-06 receipt](oma-06-closeout.json) · [OMA-07 receipt](oma-07-closeout.json) · [Q121-10](../q121-10/phase-report.json) · [Q121-11](../q121-11/phase-report.json)

| Guide and WP | Public route and source | Owner and clock/capability | Evidence, exit test and gap |
| --- | --- | --- | --- |
| ALG-01, W1 | Static/feedback `simulate` and financial stream, `ActualFillBracket`, `AlgorithmStateV1`, `FillBracketStateV1` | OMA owns activation policy. Q121 owns entry report frontier, child admission and account postings. `order_contingent_bracket_v1` gates the typed fill-anchored policy. | Existing first/full/terminal-with-fill typed contracts and Q121-10 policy traces. Add actual parent fill, cancel with remaining lots and zero-fill cancel cases. Exact venue attachment keeps its separate qualification. |
| ALG-02/03, W2 | Native bracket output, parent and child reports, `protection.rs` and business response route | Q121 owns fill basis, reserve, stop/sibling commitments and effect/receipt clock. OMA provides literal allocation and failed protection oracles. | Parent 100 with actual 40, four ten-lot TP quotas and a 40-lot alternate stop. After actual TP10 prove position 30. Keep missed/slipped/late outcomes and explicit unprotected residual when a child fails. |
| ALG-05/06, INT-03, W3 | Existing order intent/strategy route, `OrderExecutionScheduledCommand`, `FinancialOrderContext`, native admission and checkpoint | OMA owns the voluntary campaign slot cap and fixture. Q121 owns actual resources and order state. Gate before send with live and as-known frontier evidence. | Exercise a cap of two across 15 opportunities and a valid uncoordinated overshoot. One campaign with fills and live leaves occupies one slot, and pending cancel or unknown outcome remains a commitment. Native exclusivity for unrelated external conditions is source-gated. |
| ALG-07, W4 | `AlgorithmSlicing`, `AlgorithmChase`, native child commitments and Q121-11 parent controls | Q121 owns accepted/live/terminal transitions. OMA qualifies synthetic bounded retry and changes at effective or received clock. | Target100, actual40 and live30 permits 30 new lots. Rerun after late fill and at deadline. Record original demand, matched quantity and remaining obligations. |
| DG-E0…E7 and DG-R0…R3, W5 | Existing policy/factory, financial result, candidate registry and synthetic first divergence | OMA owns conformance fixtures and registered treatments. Alpha/data owner supplies exact Original authority and logs. | Register all guide arms with inputs held fixed, actual route and support. Carry the existing `OMA-01/original-grid` decision for D0/DG-E0 and the corresponding Original DG-R0; synthetic controls carry their own identities. |
| ALG-04/08, EX1-08 and W6 | Native ledger and event grids, ordered opportunities and `ActualFillBracket`; physical reduce-only and separate campaign policy | Q121 owns physical long/close posting, OMA owns attributed parent budget and minute path rule. | A10+B10 then two protective closes at 90 and 89 gives physical zero and loss210 before fees. Test alternative parent cap and additional late entry, plus explicit competing same-minute paths. |
| COR-09/10/12/15, W7 | `MinuteResolutionV1`, fixed-fact reporting, native admission and existing controller | OMA owns D0–D5 controls, Q121 owns producer and correct financial account clocks, RI reads eligible incidents and scopes. | Keep D1 fixed facts, D2 admission, D3 modeled execution and D4 policy separated on matched fixture identities. D5 registers literal feasibility controls. Larger research or new capital needs its own authorization. |

Initial source admission uses one worker, a 20-minute lane cap, 2 GiB test
RSS, 512 MiB scratch and 5 GiB reserve beyond expected growth. Phase
ceilings remain six hours, 2 GiB peak scratch, 4 GiB offline build RSS and
144 MiB retained. Inventory only `oma-08/attempt-N/scratch/{site,tmp,cache,pytest,predecessor}`
for source, with build and installed scopes admitted separately. Seal node
IDs, fixture hashes, origins, exact artifact lineage, then retire eligible
scratch after PID/FD/maps and custody checks. [Cleanup](../../../upgrade/implement.md#oma-resource-cleanup)

At each shared change, pin the latest Q121 and RI working diffs in addition
to their committed tips. Q121 `/122` working-order handoff and RI installed
readback are impact references. Shared action indices, parent/cancel
identity, inherited reports, reserve and client cutoff require compatible
producer/consumer regression before a separately approved integration.

`OMA-08/venue/native-hard-slots` stays open for exact native exclusivity.
Owner is Q121 with the venue/profile authority. Closure needs an authorized
concurrent-activation source, a before-send cap witness, accepted working
commitments, cancel reconciliation and original fill counts. The voluntary
synthetic slot case has a separate mandatory exit within this phase.

## Actual-fill activation and four-target source evidence

The existing public native bracket activates on the first actual fill,
effective parent termination with a fill, or full actual entry according
to the selected policy. With demand 100 and actual entry 40 at 100, the
native resolved tape contains TP levels 110/120/130/140 with ten lots
each and an alternate stop threshold of 90. The first-fill policy exits
ten lots at clock 6. The terminal-with-fill policy waits beyond the
effective cancel and exits the same ten at clock 10. Both retain 30 open
lots and 17,100 quote after the TP. The alternate stop closes exactly
those 30 at 90, leaving zero base and 19,800 quote. A canceled parent
with zero fills produces zero protection. A full-fill policy waits for
all 100 actual entry lots and resolves four 25-lot quotas.

All seven new scenarios passed on the exact OMA-07 native. The first
source attempt kept two inherited mock failures. The liquidity mock
needed the existing depth descriptor before exercising missing
algorithm schema. The recorded-order mock needed the inherited
cumulative-confirmation and working-correction checks in addition to its
existing revision and terminal guards. The updated tests assert each
refusal and final compatible admission. The rerun passed all 485 source
nodes. Both scratch inventories are discharged with source, native, core,
failure XML and logs intact. [Source receipt](oma-08-bracket-activation-source.json)

## Rejected stop, bounded retry and late parent fill

On the same 40-lot entry, the first TP sells 10. The second TP keeps 10
reserved while a stop for the remaining 20 is rejected at 14. The native
frontier carries 20 available and 10 reserved until the rejection reaches
the client at 16. The retry creates one new 20-lot order at receipt and
keeps the TP live. It has no fill at the test horizon.

The delayed-cancel fixture has actual entry 40 at 3, actual profit exit
10 at 6, and another actual entry 20 at 9 before cancel takes effect at
12. The actual remainder is 50. The activation basis stays at 40 and the
price anchor remains frozen. Cumulative entry basis grows to 60 and each
target's quota rises from 10 to 15.

Source passed 487 cases. Earlier runs exposed the fixture horizon guard
and the difference between the rejection frontier and terminal cash
after retry. Both original failures, correction, roster and cleanup
hashes remain linked. [Race evidence](oma-08-bracket-races-source.json)

## Campaign slots, close entitlement and parent lot budget

`CampaignEntryOrderBundleV1` extends the existing financial order bundle
with `maximum_entry_slots` and `entry_side`. Use it with one modeled
account and a single position instrument, empty opening position and
ordinary scheduled or callback orders. Every place on that symbol uses
`task_id` as the campaign key. A reducing child uses the same key and
the opposite side. The Q121 envelope and native descriptor negotiate
`order_campaign_entry_slots_v1`.

The existing native submission stage checks all commands in a batch in
order. The preview derives occupancy from native order state and received
fill reports. An entry in flight or live holds its slot. After effective
cancel, reconciliation keeps the slot until the terminal and earlier
fill reports arrive. If a campaign still owns received open lots, it
keeps the slot through a close order until that fill is received. The
same native account engine checks margin and records all actual effects.
Pending close demand consumes campaign close entitlement through its
receipt. Price-only changes preserve that obligation. A close quantity
amend has its own explicit refusal. [Exact setup, tests and rollback](oma-08-campaign-slots-source.json)

The 15-level tape produced three actual campaign fills on the ordinary
route and two with the cap. The same bound holds when the competing
proposals arrive in a single callback. In the other control, 10 filled
and 15 still working belong to one campaign, and its next eligible child
uses that same slot. The cancel tape rejected the third campaign both
before cancel effect and while the terminal receipt was pending. A cold
restore reproduced the first admissible send after receipt. For a partial
fill, even the cancel receipt leaves the slot occupied until the remaining
position closes and the closing fill is received.

The physical reduce-only race opens A10 and B10 at 100. Both reducing
children belong to A. On the ordinary route they close 10 at 90 and 10
at 89, reaching physical zero with realized loss 210 and zero fees.
Under entry-order FIFO, A's first 10 are exhausted by the first close and
B's remaining 10 are displaced by the second. The campaign-scoped
control refuses A's second close and preserves B10 with realized loss
100. These controls use separate route guarantees on the same tape.

The TWAP parent asks for 100 and fills 40 with 30 still live during
cancel. It has 30 unreleased and sends no additional child while the
first child remains unresolved. A late 30-lot fill is charged to the
same parent. Upon reconciliation its replacement targets exactly 30,
ultimately filling 20 and leaving the 10-lot deadline remainder.

Source passed 634 tests with the exact native delta. The two exact
predecessor controls refused the optional input at the raw and stream
boundaries and retained the three-fill default control. The build peaked
at 328,622,080 allocated scratch bytes. Build and source/predecessor
cleanup verified 1,348 and 1,385 protected files respectively. Exact
exchange-native parent exclusivity, imported order combinations and
external order-authority reconciliation remain scope gates. [Machine receipt](oma-08-campaign-slots-source.json)

## Registered Dynamic Grid ladder

The OMA registry extends the Q121 pilot index with DG-E0 through E7,
DG-R0 through R3, and D0 through D5. Mapped tests preserve the cohort
inputs, risk owner, decision clocks, negative outcomes and first divergence.
[Dynamic Grid registry](dynamic-grid-pilot-registry.json)

| Synthetic treatment | Actual native result |
| --- | --- |
| E1/D2 and E2/D5 | On the same 15 intents at 25,000 notional, 10k/20k/30k at 20% IM accept 2/4/6. A one-count fee bound admits three at 20k. The untouched book has zero actual fills and posts zero fees. |
| E3 and E5 | On the frozen bounce tape, conditional dispatch at 10 arrives at 12 and misses the earlier opportunity. The hybrid preserves one resting fill at 9 and takes a second at 14. |
| E4/E6 | The rolling subset sends after cancel receipt at 12 and fills at 15. The registered approach threshold sends at 3 and fills both campaigns at 9. |
| E7 guard | The synthetic cap refuses an independent native order-policy scope. The ordinary-route overshoot stays visible. |
| R1/D1 | Fixed execution facts retain identity while fine marking raises sampled MDD from 2% to 11/52 on the declared test tape. |
| R2/R3 and D3 | The explicit minute model spends eligible shared capacity once. A late strategy command uses the eligible suffix. The two same-OHLC paths give different trailing exits. |
| Resource time and carry | One quote hold of 25,000 persists for 7 or 10 ns, yielding 175,000 or 250,000 quote-count·ns. On a separate eight-hour synthetic carry tape, funding −10 and mark 90 produce NAV 19,890, IM 180, MM 45 and ten working lots. |

The final source lane passed 687 cases and two exact predecessor
cases. One retained failure exposed a mismatched terminal reporting
risk mark in the overnight fixture. Its rerun binds reporting risk to
the same available mark as committed valuation and keeps opening
admission at its original mark. Cleanup verified 1,404 protected paths
and removed the source lane's reproducible work.

D0/DG-E0/DG-R0 continue as the approved Original evidence gap. Exact
venue triggers, full external 1m producer coverage and research-size
capital/sizing sweeps retain their documented authority decisions.
The registry tracks each gap by scope and independent success test.

## Scoped exit and installed regression

`COMPLETE_SCOPED_WITH_DEFERRED_EVIDENCE` on tested OMA source
`3af20eaa7647192ec7d6b7db90874fcdd8c43937` and Q121 `/112`. Source, direct
core wheel and wheel rebuilt from sdist passed the identical 1,550-node
combined roster, including all 687 OMA-08 nodes. The two independent
install roles verified 368 loaded modules each and passed two controls
each with the exact OMA-07 native predecessor. These controls cover
typed and raw refusal of the optional cap and the preserved ordinary
three-fill route. The current pair shares native ELF digest
`0ec44ec8c790c3f274564f09e4801ea394a5191b4a3ede00550d5606f4da7781`.
Cold restore checks cover the received-report frontier, halt, STP and
reconciled campaign cancel. Both core wheel roles and the producer sdist
are hash-bound in the [OMA-08 receipt](oma-08-closeout.json).

On the fixed ordinary 15-intent tape, both native builds produced the
same outcomes and clocks. Median process measurements over 12 executions
per group are in milliseconds. The optional two-slot tape has two actual
fills and its timings describe that workload separately.

| Installed role | Ordinary predecessor new / reused request | Ordinary current new / reused request | Two-slot policy new / reused request |
| --- | ---: | ---: | ---: |
| Direct | 173.70 / 157.33 | 184.50 / 178.57 | 90.87 / 71.76 |
| Sdist-derived | 169.25 / 153.07 | 175.91 / 163.04 | 89.03 / 73.79 |

The final offline lane ran one worker. Cleanup checked 177 host processes,
rehashed 2,319 protected files and observed 285,392,896 more available
bytes and 10,404 more available inodes. The goal audit checked all 47
owned attempt inventories and found zero remaining scratch roots.
The candidate evidence and both wheel roles remain available for fresh
offline installation. [Goal receipt and cleanup](oma-06-08-goal-closeout.json)

The exact native hard-slot gate needs Q121/venue evidence for correlated
activation, accepted commitments and cancel/fill reconciliation. D0,
DG-E0 and DG-R0 need the alpha/data owner's exact source and matched
Original run. Full lower-bar execution needs authorized producer,
price-role and feedback manifests. Independent venue and Nautilus review
retain their designated gates. The Q121 `/123` and RI checks identify
source and consumer overlap for a separately admitted integration.
[Per-gate dispositions and overlap](oma-08-closeout.json)
