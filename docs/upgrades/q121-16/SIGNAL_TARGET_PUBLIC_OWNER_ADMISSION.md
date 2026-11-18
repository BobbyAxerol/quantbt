# Current Signal And Target WFO - Public Owner Admission

Prospective 18 November 2026 UTC, source baseline `4e0653c`, under the owner
[completion contract](COMPLETION_EXECUTION_CONTRACT.md). This is the next
Q121-16.7 recommendation, not renewal of an expired grant. Read guide
[03](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03),
[15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42).
The [current native units/surface](SIGNAL_WFO_NATIVE_QUALIFICATION_REPORT.md)
are prerequisites, not substitutes for these actual public lifetimes.

## Scope And Identities

Freshly stage the existing default native wheel SHA256
`f2fcb0a0b8254fb84bc7e1484787d0be3fc7db1ab7b4b9eaea7c9e568d254812`,
ELF `6429aeacee8d7efe804a0d9cb104eec1d98ede104ea7f6a1eb4cdc877a60fd23`.
Verify original producer/source pins, RECORD, all staged members, origins,
handshake and typed capture surfaces. Core is current `src`, not an installed
core wheel. No production/native/accounting/method/default change or rebuild.

Two distinct existing public owners: `NativeWfoRuntimeV2` signal-IR and
`NativeTargetWfoRuntimeV2` direct target. Each route has separate pilot and main
process-scoped owners; main stays persistent through its complete sequence.
Prepared immutable inputs are reused within that lifetime, never mutable account,
orders or RNG between independent candidate/fold executions. Signal and target
retain distinct clocks, schemas, capture types and metric-calendar units.
Earlier target144-cycle evidence remains valid for its old artifact; this lane
requalifies the affected current artifact rather than silently promoting it.

## Fixed Fixture And Oracle

Synthetic constant price100,131,073hourly bars; two65536-step test intervals
`[1,65537)` and `[65537,131073)`, fold IDs10/20, candidates11/22. The long flat
tails are a bounded-resource/cancellation fixture, not long economic OOS.
Capital1000, leverage5, maintenance.005, multiplier1, fee1/128, funding/slippage0.
A has opposing signs and quantity1; B reverses signs and quantity.5. Signal
magnitude is not sizing: explicit signal parameter rows set quantity. Each
local tape signals entry at1, stays active through3 and returns flat at4.
Signal's existing next-bar-close execution differs from same-close target;
constant prices make the money expectations identical without claiming clocks
equivalent. No forced terminal close or invented cash movement.

Each completed account: two commands/two fills, flat terminal; A turnover200,
fee1.5625/equity998.4375; B turnover100,fee.78125/equity999.21875; funding0,
no reject/liquidation. Independent literal/Decimal checks precede runtime.
Opening-inclusive native completed steps65536, opening observation1, not daily
return sample count. Preserve undefined Sharpe/Sortino and every raw field.

## Exact Ordered Work

1. Close delegated writers; seal source/artifact/input/codec/oracle roster;
   pure/negative/architecture and zero-account origin/ingress gates first.
2. Target pilot: eight calls A/B x score/audit x capture off/on,24input slots.
   Signal pilot additionally crosses shared/per-fold/prepared ingress:24calls/
   72slots. Every mode retains its own exact reference because ingress identity
   differs. Audit candidate11 executes two independent accounts, not aliases.
3. Reforecast complete remaining291calls/route from actual pilot max time/output
   with2x time plus120seconds headroom. If it cannot fit900seconds/soak and total
   retained, HOLD and report before further execution; no reduced roster.
4. Precancel score, one in-flight cancel attempt notified at native dispatch
   with fixed5ms observer, then reset and one complete recovery. Positive active
   frontier needs cancel inside call plus both success and queued-canceled rows.
   Otherwise NOT_ESTABLISHED, no retry. Running native account may finish;
   cancellation is between accounts, not a per-bar interrupt.
5. Per route128cycles plus16settling: score four rows and audit two per cycle,
   alternate A/B; reset32/64/96/128. Signal rotates shared/per-fold/prepared
   public forms to cover six hooks. At16/32/64/96 deliberately fail public
   adaptation after native output for both score/audit, preserve original
   raw/work/error and continue the registered independent next cycle, not replay.
6. Every call debited before execution, output saved before assertion. Preserve
   escaped first result/work through reset/close and fresh-equivalent reference
   parity. Full cold census joins route/process/runtime/generation/call/request/
   input/output ordinals and every raw/public field; no inferred account counts.
   Same-input comparisons exclude only declared cumulative coordinates, whose
   exact values are independently checked: target `worker_tasks` counts all
   returned scheduler rows, whereas signal `worker_tasks` counts dequeued
   completed worker tasks and `worker_pool_batches` counts dispatched batches.
   Queued cancellation is not a signal worker task or an account start. No
   economic scalar/array/fingerprint is excluded from reference parity.
7. Resource checkpoints0/1/4/8/16/32/64/96/128/144/close, release/host cleanup,
   exact protected source/artifact/evidence readback and scoped report/commit.

Signal315calls/948input slots; target299/900; combined614/1848. Actual starts
must come from original native work. Capture-off48slots across both routes
remain unmeasured. Maximum1840starts is admission only, not measured work. Zero
optimizer proposals/model fits/research-study replays or financial replacements.
No previously completed P-TA/P-EXEC/Carry science is rerun.

## Resources And Cleanup

Fresh hard stop04:00UTC18November; <=1800commandseconds cumulative including
failures, source<=600seconds; <=900seconds/command, <=120seconds/account.
Pure/architecture commands<=120seconds; the complete two-route cold census
has<=300seconds, sized from the earlier94.84second target-only census.
Book120seconds planning and120seconds final cleanup/publication inside total.
One financial/numeric worker/thread, routes sequential. One nonnumeric observer
only during each declared cancellation, joined before resource samples.
RSS source/cold<=512MiB, runtime<=2GiB; RAMavailable>=512MiB,10,000free inodes.
Scratch<=64MiB, retained<=96MiB for both routes combined; disk>=5GiB plus whole
remaining160MiB forecast. Forecasts are not proved output upper bounds.

Output caps unchanged:256arrays/256KiBheader/4MiB numeric per native packet,
256KiB financial JSON/2MiB public. Complete ingress separately<=16MiB decoded
per route with field/dtype/shape/bytes/hash/readback; compression never omits
fields. Overflow/unknown error is retained and stops, never truncation/retry.
Current/peak process-tree RSS,FD/thread/children/native/cache/request references
sampled. Explicit GC once/cycle, no allocator trim. Cycles64+ range<=max8MiB or
5%RSS64, positive fitted slope<=64KiB/cycle; no unexplained FD/thread/child
growth after close. This is not the strict matched performance certificate.

Disposable only new lane `scratch`: inactive exact native staging, synthetic
pytest/cache/temp. Preserve all old/new FAILs, wheels/source/receipts/binaries,
private alphas/data/env/offline cache. Host PID/cwd/FD/maps and protected hashes
before/after cleanup. Any failure gets append-only diagnosis/successor under
existing auto-approval, never blind finance retry.16.7/16.8 remain OPEN; full
WFO mixed-route lineage, other owners/scoring/performance and final artifacts
are not certified by this bounded owner lane. No network/CI/release.
