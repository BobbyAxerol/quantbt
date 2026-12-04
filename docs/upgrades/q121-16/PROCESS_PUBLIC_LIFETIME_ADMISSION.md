# Persistent Reactive Process Worker: Scalar Pool Lifetime

Prospective18November2026UTC,baseline0b22275,under[completion authority](COMPLETION_EXECUTION_CONTRACT.md)
and existing[16.7](../../../upgrade/implement.md#q121-16-7). Prior goal turn PROGRESS:
numeric R1 audit/scalar qualified; distinct process/Python/callback owners and
fullWFO/performance/16.8remain required. Read guide[03](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03),
[09](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-09),
[15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42),
owner/WFO/strategy ADRs and cleanup. Bounded opening read charged to planning;
no tests/accounts/native imports/builds yet. No old grant or deadline reset.

## Scope And Frozen Fixture

The real `ForkReactiveWfoWorkerV1` with its existing scalar session pool,
metric_executor=None,max_inflight_tasks1,one kernel-visible parent thread at
every fork. Actual score()/discard()/close() implementations remain unchanged.
Use the current public endpoint's prepared reactive market, inherited COW;
no serialized market/account curves as task input or fingerprint. No new
endpoint/engine/ledger/production patch/native build or model/optimizer.
Exact12f85765wheel/ELF2d2fe5ef reused after fresh RECORD/origin/capability gates.

Reuse the128UTC-hourly constant100ETH fixture economics:capital1000,leverage5,
MM.005,multiplier1,fee1/128,no funding/slippage/flows,next-openV3. Normal decisions
0/3fill1/4,final998.4375/twofills;churn64alternatingfills,final950. Factory creates
fresh numeric strategies and returns a bounded digest of full state,not callback
paths over IPC. Keep full original callbacks/native buffers child-local.

Before fork install only test-owned wrappers around existing pool.score and the
native-output consume delegate: save original raw/capture/error before IPC and
adaptation, one real delegation only. No replacement finance or engine method.
Per-request identity derives from an allowed case token already in marker.params,
not arbitrary paths transported by IPC. Capture actual serialized Connection
send/receive buffers without changing the packet or default protocol; verify no
market arrays/frames or full account paths cross the certified scalar transport.

## Exact Roster And Cancellation Rights

1. Source/negative/ownership/codec/architecture gates, exact staging, safe-fork
   startup with0financial tasks. No fork in a multithreaded notebook/service.
2. Five separately debited financial pilots:normaloff/on,churnon,callbackerroron,
   activecancelon. Error stages an exit atbar2then raises LookupError; preserve
   original child error/args/fulltrace,expected parent ReactiveWfoWorkerError
   wrapping and known native prefix. Active cancel blocks a test callback at
   bar2after saving actual context; parent sees matching live PID/start_ticks
   and ready witness before returning canceled=True. Parent uses real discard,
   no child native terminal snapshot is fabricated after SIGTERM.
3. One additional pre-dispatch score cancellation: child may exist but no task
   message crosses the channel. Record no financial dispatch; native probe not
   applicable,not an invented zero counter. Caller attempt separate from finance.
4. Pilot-based whole-queue time/storage forecast before main.144calls on one
   persistent parent worker object:oddnormal/evenchurn,except16/64callbackerror
   and32/96activecancel. Each following scheduled invocation is recovery,not a
   replay. Five expected child generations are explicit,not one Core144times.
   Retain parent scalar result/work across future child reuse/discard/close and
   child-local escaped raw outputs through pool resets where that child survives.
5. Real close/join plus normal reference release; no remaining child/Pipe/FD.
   Then one independent fresh normal worker/account. No invented prepared-runner
   close API; release caller-owned immutable preparation normally.

At most150financial task dispatches=5pilot+144main+1postrelease;one additional
pre-dispatch caller attempt,151score calls total. Expected144normal parent
returns,three callback-error responses,three active-cancel errors and one
pre-dispatch cancel. Source-predicted captured terminal prefixes:146starts,
4,567commands/fills,18,313committed steps/online metric observations. One off
and three killed-active tasks have unavailable native work,not zero. Killed
callback context is a separately typed financial witness,not a native counter.
Physical scored_bars/fullsixcounter/automatic whole-study lineage stay unavailable.

## Resource And Failure Gates

Lane `.maturin/q121-16-7/attempt-001/process-public-lifetime-01`;hardstop11:00UTC.
One financial child and parent,one numeric thread each;sourceRSS512MiB/runtime
combined ownedRSS2GiB,RAMavailable512MiB,inodes10000. Source<=600commandseconds,
total<=1800plus180planning/closeoutbooking;source<=120s/command,runtime<=600s/
command/120s percall. New retained64MiB/scratch16MiB,disk>=5GiBpluswhole80MiB
forecast. Native256arrays/256KiBheader/4MiB;financialJSON256KiB/public2MiB;
full trusted-local wire/public binary<=2MiB/case packet. Overflow saved,not cut.
No external pickle decoder or arbitrary local-path ingress. No speedup claim.

Sample0/1/4/8/16/17/32/33/64/65/96/97/128/144/close/released. Keep postfault
no-child observations explicit; warm comparable plateau points65/97/128/144
must have a live recovered child. Freeze range<=max8MiB/5%RSS65,positive slope
<=64KiB/cycle,root/child FD/thread and actual owner references stable within a
generation;no test-owned strategy after successful GC. Record combined RSS and
PSS/shared/private separately,COW RSS sum is not unique physical memory. Record
all generations and current/peak counters,never subtract native work across
resets or generations. Afterclose/release parentFD/thread not above baseline,
no owned children. Parent preparation refs measured,not null placeholders.

New failure persists packet/error/debit then stops; in-scope narrow successor
documented before unused work,no blind finance retry or spliced resource pass.
Host PID/cwd/FD/maps and exact inactive scratch cleanup plus protected readback
before exit. Preserve every oldFAIL/data/alpha/env/offline dependency and exact
wheel. No completed optimizer/study replay,network,CI/release or phase transition.
Metric-witness executor variant,Python/Rustcallback/batch owners,staticrefs,
financial/package/checkpoint/sink/fullWFO/scoring/performance/16.8remain separate.
