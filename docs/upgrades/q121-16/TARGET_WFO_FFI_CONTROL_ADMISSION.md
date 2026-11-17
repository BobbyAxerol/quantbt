# Target-WFO Actual FFI, Reset And Capture Controls

17 November 2026 UTC. Prospective continuation of Q121-16.7 under the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[phase plan](../../../upgrade/implement.md#q121-16-7) and
[detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
Base `d042dac`, same production source as9fe2ac0. Prior goal turn PROGRESS:
one native producer and40compiled Numbaroute controls qualified within scope.
No old study/account replay, native build, sampler/objective/default change.

## Frozen Inputs And Purpose

Use the existing qualified native wheel SHA796637c2b25773981833f2a0fdb51d05e03e83397c5eea525b94dc0ab128c393,
fresh-stage after source/codec/pure gates. Eight hourly synthetic rows from
2025-01-01UTC; prices100+bar+17*symbol, high/low +/-2, volume1. Capital10000,
leverage3, multiplier1, fee0.0005, slippage0.0002, maintenance0.005, funding on.
Funding0.0001atbar4/-0.0002atbar7 exercises carried positions, not flat entry.
No claim of observed data or venue fidelity. One numeric/native worker.

Two immutable plans: one-symbol direct target and two-symbol shared account
`reduce_first_then_increase`, `target_kind=weight`, same-close timing. Folds
IDs20/10 with OOS slices2:5/5:8, fresh account per candidate/fold. Candidate IDs
[uint64max,11,2**53+1], selected[2**53+1,uint64max]. Direct weights0.01/-0.01/0.02
frombar2. Shared second leg-0.75x and second fold0.5x. Shared-tape preparation
across folds is not shared-account execution; those contracts stay distinct.

Failure fixture changes only first candidate/globalbar4to finite1e308, after
one normal fill. Expected first-fold row: three entered/two completed local
scoring bars including opening, one account/opening, prior direct1command/1fill
or shared2/2; failed metric row inside completed capture. No filled zero or
successful metric is invented for failure. Other rows retain their own status.

## Exact Runtime Roster

| Attempts | Scope |
|---|---|
|1--4 |Direct shared-tape score and selected audit, convenience/off vs prepared/on |
|5--8 |Shared-account per-fold score and selected audit, convenience/off vs prepared/on |
|9--10 |Reset each runtime, same prepared inputs/fresh capture, compare prior economics |
|11--14 |Direct/shared failed-prefix off/on pairs |
|15 |Raw native capture capacity5for six rows: reject before any account |
|16 |Raw native reused capture: reject without replacing retained snapshot |
|17 |Cancelled direct score: all six rows explicitly queued-cancelled, no accounts |
|18 |Clear cancellation, same prepared direct input/fresh capture and parity |

Maximum18score/audit FFI attempts,15executing batches/82candidate-fold rows,
two native preexecution rejections and one cancelled zero-account batch.
Preparation/constructors/getters/reset/close are separately recorded setup,
not falsely included in execution-FFI counts. Additional facade capacity/reuse
negatives must show zero execution crossings, not successful financial calls.
No optimizer, alpha or causal OOS claim follows from this counter/control tape.

## Assertions And Custody

Qualify full lossless numeric-array/scalar codec and mutation/roundtrip tests
without finance. Capture raw matrix before Python adaptation, then save complete
public matrix, all metadata/error fields, native/parsed/matrix work snapshots
before assertions. Never infer financial success from complete capture.

Compare every financial/status/error/fingerprint column within each off/on
pair, complete metadata within equivalent passes, and selected audit rows
against score economics, not just terminal hashes. Check exact large IDs,
input/output ordinal maps, fresh call IDs/stable runtime IDs, generation+1 on
reset, detached as_dict mutation, and retained snapshots across later calls,
reset, batch/runtime close. Cancel preserves known-zero nonexecution separately.
Independent Decimal accounting equations check direct rows' NAV, fees, funding,
turnover and counts within1e-8currency units, without executing another account.

Output admission uses complete measured packets with fixed caps, not an
unproved static-bound claim: <=256arrays/256KiB JSON header/4MiB raw arrays per
packet, financial JSON<=256KiB; all native/public fields retained. A packet or
capture error keeps the raw owner/available output and stops; never truncate,
strip audit, relax epsilon, replace error with zero or rerun successful finance.
Any in-scope recovery needs a prospective retained-data diagnosis and successor.

## Resource And Exit Gates

First read **2026-11-17 10:42:05UTC**; wall45minutes, hard stop **11:27:05UTC**.
Commands<=900seconds total; pure/cold<=180seconds/command, runtime<=180seconds,
each short batch<=120seconds. One worker/thread, sourceRSS512MiB/runtime2GiB,
RAMavailable>=512MiB, scratch<=64MiB, newretained<=32MiB, disk>=5GiB plus remaining
scratch/retained forecast, >=10000inodes. Forecast18small packets<=2MiB plus
logs/source/custody; actual overrun retained and stopped, not a cap change.

Source/codec/expected/pure gates precede exact wheel/origin handshake; runtime
precedes cold/accounting/readback/architecture and host cleanup. Keep all FAILs,
receipts, source, distributions, financial packets and offline dependencies.
Disposable inventory is only this lane's exact scratch native stage/temp/cache.
Do not delete active environments, private data/alphas or old evidence.

This can close target invocation/capsule boundaries in its fixed direct/shared
scope, not the full six-counter public WFO/source-generation ledger or long
plateau soak. Those, matched Mode1/affected routes and16.8remain mandatory.
No CI, network, push, merge, tag, activation, release or publication.
