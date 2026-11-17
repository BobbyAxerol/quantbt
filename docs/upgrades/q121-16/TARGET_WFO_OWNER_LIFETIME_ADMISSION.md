# Target WFO Persistent Owner - RC04 And RC12 Admission

Prospective 17 November 2026 UTC under the owner
[completion contract](COMPLETION_EXECUTION_CONTRACT.md), after `ebefe69`.
The [original finite roster](REMAINING_RESET_CANCEL_SOAK_MAP.md#minimum-finite-future-public-roster)
names two RC04 owners. This admission qualifies only the existing public
`NativeTargetWfoRuntimeV2` lifetime, not signal WFO, generic prepared workers,
Numba or every RC12 lifetime. Read guide Q121-03/09/15.A-I and tests42 alongside
the existing ownership, strategy boundary and WFO schedule ADRs. No production,
financial-method, optimizer, native build, network, CI or release change.

## Fixed Inputs And Financial Oracle

One immutable market/template, two candidates and two folds on one persistent
target runtime. Full tape 131,073 hourly synthetic bars at price 100; folds
test `[1,65537)` and `[65537,131073)`, each 65,536 native metric-calendar steps
including its opening. Long flat tails permit a real cancellation frontier
without adding an engine hook or guessing progress from tape length. This is
a software fixture, not long-horizon economic evidence.

Capital 1,000, leverage 5, maintenance .005, multiplier 1, fee 1/128, zero
funding/slippage. Each local account opens with flat target, enters on local
bar1, holds through local bar3 and exits at local bar4. Variant A candidates
11/22 request +1/-1; B requests -.5/+.5. Each active row has two submissions and
two fills, turnover 200/100, fee 1.5625/.78125, final equity
998.4375/999.21875, terminal flat, no rejection/liquidation/funding. These
literal expectations are independent of native output. Preserve every returned
metric, fingerprint, metadata field and work row; no alternate accounting.

One preparation cache/template and two immutable prepared batches are reused.
Account/order state remains fresh per candidate/fold. Audit always selects
candidate11 and debits two additional accounts, not cached scoring or an alias.
Pilot and main lifetime run in separate processes: the pilot owner is closed,
then the independently admitted main process prepares one fresh owner used for
all frontier/reset/144-cycle checks. Report the two distinct owner identities;
no account output or mutable state is transferred between them. Forecast
includes the main preparation/import cost and exact same complete retained work.

## Ordered Gates And Exact Roster

1. Source/pure fixtures, lossless codec/oracles/fault custody and negative tests;
   architecture; verify complete native producer/source/hash identity. Fresh
   stage exact wheel `a678b03a7011ae9c0ae936a634cdec942992c6fea92ee97af1ef982681984e0c`,
   RECORD/ELF/origin/capability and zero-account startup before finance. No rebuild.
2. Pilot: A/B x score/audit x capture off/on = eight public batch calls, 24
   account input slots. Full original native output precedes fallible public
   encoding/assertions; complete public and individual work goldens/parity.
3. Reforecast the whole remaining queue from actual pilot max time and retained
   bytes, with 2x runtime plus 120 seconds headroom. Admit only within caps;
   do not treat this pilot as a speedup or silently drop a branch.
4. One precancel score call: four explicitly queued/nonexecuted rows, zero
   starts only if the original native capture attests it. Clear/reset next.
5. One actual in-flight cancellation attempt on the same fixed batch: a single
   observer thread is notified immediately before the existing native dispatch,
   waits a fixed 5 ms and calls existing `cancel()`. Preserve call/cancel clocks
   and complete output. Require both native-success and queued-canceled rows
   and cancel inside the execution interval for a positive frontier witness.
   Native cancellation is between candidate/fold accounts, not a per-bar abort:
   the running account may finish. If the frontier is not witnessed, retain
   NOT_ESTABLISHED, do not retry or manufacture active-cancel support.
6. Reset and one separately debited full same-input score recovery. Verify
   generation/session/plan identities and previously escaped output/work.
7. Same persistent runtime, 128 cycles plus16 settling. Every cycle scores four
   rows and audits two. Alternate A/B. At16/32/64/96 inject a declared public
   adaptation failure after committed native output for score and audit; save
   raw/work/error, never a fake success. The next ordinary cycle is independent
   fresh-equivalent recovery, not a telemetry/account replay. Reset at32/64/96/128,
   retain both prepared tapes and only bounded escaped first output/work witnesses.
8. Cold full-roster/accounting/work/retention checks, explicit close and detached
   snapshot survival, host ownership/protected-hash scratch cleanup and report.

Maximum299 execution crossings /900 candidate-fold input slots, at most896
started accounts (24 pilot +4 active-cancel +4 recovery +864 soak). The precancel
four rows are not starts; actual work must come from native probes. This finite
ceiling prospectively supersedes only the old unadmitted 600-start sketch for
this owner. Failed adaptation calls stay in their original slots. Zero optimizer
proposals/fits, zero account replacements or automatic financial retries.

## Resources And Output

Fresh hard stop 00:00 UTC 18 November, not renewal of previous grants. Source
commands <=600 seconds; all commands <=1,800 seconds including failures,
cleanup/publication allowances; <=900 seconds/command, <=120 seconds/account.
One financial/numeric worker/thread. Exactly one nonnumeric cancellation
observer thread only for the declared cancel control, joined before soak.
Source/cold RSS<=512 MiB; runtime<=2 GiB; RAM available>=512 MiB. Retained<=96 MiB,
scratch<=128 MiB; disk>=5 GiB plus remaining224 MiB whole forecast, >=10,000 inodes.
No main-environment installation. Every input and emitted output is bound before
assertion; original 256 arrays/256 KiB header/4 MiB numeric, 256 KiB financial
JSON/2 MiB public caps remain. Lossless gzip may reduce storage, never output
coverage. Overflow/error/prefix is preserved and stops the lane.
The fixed complete ingress archive has a separate 16 MiB uncompressed numeric
ceiling, exact field/dtype/shape/byte hashes and lossless NPZ readback; it is not
an output-cap waiver or permission to omit original inputs.

Sample process-tree current/peak RSS, FDs, threads/children, cache/request/native
buffer ownership at0/1/4/8/16/32/64/96/128/144/close; include descendants spawned
by nonleader threads. One GC per completed cycle and after close is explicit;
no allocator trim. Cycles64+ plateau range<=max(8 MiB,5%RSS64), positive fitted
slope<=64 KiB/cycle; after close no unexplained FD/thread/child increase from
the initial post-preparation baseline. Requested audit/capture objects are
released per invocation except the fixed escaped witnesses; do not hide growth.
These are resource gates, not the unchanged matched1.05/1.10/1.10 performance gates.

Only the new lane's ignored, inactive synthetic/test/staging scratch is
disposable. Verify host PID/FD/maps and inherited source/artifact/evidence hashes
before/after deletion. Keep every old/new FAIL, output, original source, exact
distributions, data/alphas/environments and offline cache. On a failure diagnose
from retained data and document a bounded in-scope successor; never blindly
retry finance. Q121-16.7/16.8, all other owner/counter/performance requirements
remain open. Final core artifacts are not qualified by this source consumer.
