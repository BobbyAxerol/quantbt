# Interactive Work - Source And Offline Proof Admission

17 November 2026 UTC. Prospective source lane after `b8cbad8` under
[completion authority](COMPLETION_EXECUTION_CONTRACT.md) and
[Q121-16.7](../../../upgrade/implement.md#q121-16-7). Planning starts 15:11 UTC;
hard stop 17:11 UTC. This does not renew any earlier lane or authorize release.
Read guide Q121-03/15 and chapter 42, execution-plan/strategy-boundary/schedule
ADRs and the cleanup runbook. Preserve all original evidence and owner changes.

## Goal And Ownership

Complete actual Python callback-dispatch observations and a distinct opt-in
interactive FullSession physical-work owner through existing APIs. No second
account, scheduler or bridge. Typed metric-calendar work remains unchanged;
interactive execution attempts/commits are not scored bars. Numeric reactive,
process and full WFO joins remain required until their actual owners qualify.

Main owns Rust FullSession source/tests and native export. An independent agent
owns `strategies/driver.py`, the legacy callback helper in `native_event.py`,
and focused callback tests only. A read-only sidecar may map remaining numeric
reactive call sites; no overlapping source writers, imports or finance. Seal
after writers close, not while they mutate dependencies.

## Contracts Before Expected Outputs

- Callback count/span begins only after context/writer is ready and immediately
  before calling the user function. Suppressed/missing callbacks and projection
  failures are not dispatched callbacks. A callback that raises is counted and
  retains its original error/staging semantics. No callback or RNG order changes.
- Interactive capture is opt-in on a pristine existing FullSession. First valid
  execution entry observes an account execution start; attaching alone is zero
  execution. Existing typed probe and interactive owner cannot overlap.
- Observe execution attempts, successful attempts, committed steps, real command
  ingestion and committed fills. Transaction attempts/commands are physical work
  and survive retry/abort; tentative fills do not enter committed-fill totals
  until transaction commit. Retry/abort clears only tentative work. Rejected
  commands count after actual ingestion; planning previews do not count.
- Failed/uncertain prefixes, overflow and pending transactions stay explicit.
  Snapshot reads never advance state. Frozen values survive subsequent steps,
  reset/release. Reset starts a new independent measurement lifetime.
- Use a separate versioned physical-work snapshot, not a new scoring unit on
  the existing target/FullSession-metric capsule. Scored bars, strategy generation
  and full six-counter closure stay unavailable without their own authority.
- Additive native methods/schema marker must reject invalid identity before
  financial mutation. No old wheel may silently claim the new surface. No
  accounting, fees, risk, clocks, output retention or default behavior changes.

## Verification And Resources

Freeze exact preimages/source pins before edits; preserve the 56-control wheel
and outputs. Pure callback tests cover skip/missing/context/writer failure,
success/raise, lifecycle, nested parentage and unchanged returned commands.
Rust tests cover literal entry/commands/fills, rollback/retry/commit, rejection,
failure/reset, fresh-equivalence and frozen snapshots; existing typed work and
financial regression suites must remain valid. Native source compiles/offline
unit tests follow source gates; no Python financial account or release wheel
is authorized by this source admission.

One test/compiler worker and one numeric thread. Source RSS <=512 MiB; offline
compiler/test RSS <=2 GiB, available RAM >=512 MiB. Commands <=1,800 s cumulative,
each <=900 s, plus 600 s conservative planning; wall hard stop above. Scratch
<=768 MiB, retained <=64 MiB; require disk >=5 GiB plus the remaining full forecast
and >=10,000 free inodes before every command. Use offline caches, no network,
optimizer, JIT, completed study/account replay, CI, push or release.

Disposable inventory is only this new lane's Cargo/test/pytest scratch after
all owners close. Exact preimages, source, test binaries/logs/failures and wheels
remain protected. Host PID/FD/maps, protected hashes, actual free-space delta,
cleanup receipt and local commit are required. New failures are retained and
diagnosed; narrow in-scope successors are recorded before running, never blind
financial retries. Broader native build/runtime/soak needs a later admission.
