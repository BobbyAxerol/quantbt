# RC06 - Actual Public Market/Package Wrapper Qualification

18November2026UTC,baseline14b4760,under the continuing
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[Q121-16.7](../../../upgrade/implement.md#q121-16-7). Detailed guide
[03](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03),
[15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42)
govern ownership/capture/resource conformance. Previous turn PROGRESS:current
107FFI/66execution/source702and exact default6af46c82wheel qualification; all
old FAILs/costs remain. This is new public-runtime work,not a reset of that lane's
05:00UTCstop or900s grant. No build,network,private alpha,optimizer/study or release.

## Fixed Inputs And Expected Economics

Five hourly observations from2025-01-01UTC,two synthetic symbols A/B,constant
OHLC100/200,volume1000,zero funding,all observed/tradable. Capital1000,multiplier1,
leverage5,one-way fee1/128,maintenance0.005,slippage0,fundingoff. This is the
existing legacy linear/gross-margin contract,not cash-spot/venue fidelity.

- Portfolio/shared-target units:rows[0,0],[1,-0.5],[1,-0.5],[0,0],[0,0];equity
  996.875,fee3.125,turnover400,finalpositions[0,0],four submissions/fills.
- Atomic/bounded:one two-leg package at bar1,quantities[1,-0.5],fixed/full fills,
  sequential+record for bounded;equity998.4375,fee1.5625,turnover200,positions
  [1,-0.5],two submissions/fills. No hidden credit or implicit terminal flatten.
- Scenarios:two independent bounded economic inputs,ordered offsets[0,1,2];
  each has the same account oracle. Batch-global packageIDs[8,9] and orderIDs
  [10,11,12,13] are unique as required by preparation; no duplicate-ID bypass.
  Scenario payload exports scalar economics and request/terminal fingerprints,
  not final_positions. Validate ordinals/fingerprints and scalar economics;
  do not fabricate observed scenario positions or require terminal fingerprint
  equality to a differently identified single request. No score-matrix row count
  is used as work proof.
- V2 uses genuine public market/calendar and instrument-registry factories;
  identical economics,not fake handles or presumed identity fingerprints.

Expected inputs/source/oracles are sealed before runtime. Reuse existing tiny
financial controls only by source/contract identity; no account replay to create
a newer receipt. Actual current public wrappers are new required witnesses.

## Exact Roster And Meaning

| Class | Outer calls | Native crossings | Requested account slots |
|---|---:|---:|---:|
| Four non-scenario families xV1/V2 xscore/audit xoff/on |32 |32 |32 |
| Scenario family xV1/V2 xoff/on |4 |4 |8 |
| Ten branches xone deliberate post-commit adapter error,on |10 |10 |12 |
| Malformed V1targets,V2symbol mismatch,scenario offsets,closedV2handle |4 |0 |0 |
| Total maximum |50 |46 |52 |

Before that roster,zero-account startup prepares the18unique positive branch/
version/profile requests and the4negative inputs through the same public wrappers
with only their final `execute_market_request` boundary replaced by a nonexecuting
request-identity inspector. This is22additional public *preparation-only* calls,
no `core.execute`,capture or account; source AST flow and expected boundary/reject
counts are verified. Overall public caller budget is72,financial/counter roster
remains50/46crossings/52slots. Do not hide preparation costs or call these22
financial executions. Restore original boundary before the real roster.

Fault factory retains the real original payload before raising the declared
synthetic adapter exception. No order/price/fee/engine alteration or extra execute.
Retain all payload fields/NumPy dtypes/bits and original error/work snapshot before
assertions. Native success and public adaptation failure remain separate facts.
Any other error stops; preserve attempted-call debit and all original evidence.

Capture-on:28invocations/32input slots must expose observed starts/openings,
five scoring observations per complete account,last entered/completed index4,
88submitted commands/fills under these exact contracts. Generic FullSession and
shared-target scoring units stay separate,never one interchangeable bar total.
Capture-off:18invocations/20slots remain unmeasured,not inferred zero/work rows.
Inputs/counts are budget/oracle quantities,not observed starts until actual capture.
Standalone wrapper tasks may be unbound:do not fabricate candidate/fold/runtime IDs
or a whole-WFO lineage claim. Scenario ordinals/fingerprints/dtypes validated exactly.

Off/on must preserve the complete same-profile financial output byte-for-byte;
cross-profile/V1/V2 economic projections match declared oracle,not all diagnostic
fields/signatures. Score-to-audit rejection adds zero execution. Detached payload/
closed-work snapshots remain unchanged after later calls,cache clear,V2handle close,
GC and owner release. This is finite wrapper lifetime proof,not144cycle soak.

## Preparation,Output And Resources

Source/pure/negative/writer/output gates first; exact artifact source/signatures/
RECORD/origin freshness and zero-account startup before finance. One current
native wheel6af46c82/ELF97596a89,source core1.2.1. Reuse the qualified lossless
closed numeric/float-bits codec. Packet admission is fixed-fixture forecast plus
actual complete native256arrays/256KiBheader/4MiB,financialJSON256KiB/public2MiB;
overflow retained and stops,never truncation or dropped audit. No arbitrary-error
static bound claimed. All finance outputs saved before downstream rendering/tests.
The original raw owner/error packet is persisted before extracting detached
capture metadata,then the joined packet before the oracle. At unchanged256KiB
per financial packet,the50raw plus50joined packets have a25MiB maximum accepted
payload allocation before filesystem/metadata overhead;64MiBretained reserves
the remaining space for preparation/source/seals/logs/receipts. Unknown output
can exceed a per-packet cap only as retained failure,not a certified bound or
permission to continue;the whole resource guard still applies.

Fresh owner lane `.maturin/q121-16-7/attempt-001/package-public-owner-01`,hardstop
06:15UTC18November2026;source commands<=300s,cumulative commands+cleanup+120s
planning<=600s. Runtime one worker/thread,RSS<=2GiB,source<=512MiB,availableRAM
>=512MiB,scratch<=64MiB/retained<=64MiB,disk>=5GiB plus whole remaining128MiB,
inodes>=10000. Full roster command<=120s,zero-account startup<=60s. No financial
retry/optimizer; reuse certified completed calls if a narrow successor is needed.
No strict OS-thread or speedup claim from this conformance test.

After each lane,host-visible PID/cwd/fd/maps inventory,exact disposable new scratch
only,complete protected source/artifact/evidence hash/preimage readback. Keep all
source/preimages/packets/FAILs/exact wheel/data/alphas/env/offline dependencies;
remove inactive staging/pytest/temp. Final report/index/status/local commit.
Actual whole-WFO joins,remaining owners/scoring/soak/strict performance and16.8
remain mandatory. No CI/push/tag/release/publication or phase promotion.
