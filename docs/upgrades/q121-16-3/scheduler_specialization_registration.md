# Q121-16.3 Scheduler / Transaction Performance Registration

Owner approved this continuation on 2026-11-08 (Asia/Saigon). Entry commit:
`3f3052d`; branch `feat/v1.2.1-economics-apf`. Scope is local profiling and
performance-only changes to the existing Rust scheduler/transaction path.
Q121-16.3 remains open; no later subphase, CI, push or publication is authorized.

## Frozen Scientific And Runtime Contracts

Keep public recipes, source data, 730-day windows, 128 attempts/fold, sampler,
Ridge, fees, sizing, clocks, account boundaries and requested outputs unchanged.
Keep the original 300-second carry pilot guard. Do not hide a failure, drop
observations, relax chronology, invent zero labels or substitute a target route.
Reuse existing causal scheduler/session; no new account authority or bridge.

## Ordered Work

1. Add opt-in, non-default Rust profiling of clock dispatch, scheduler clone /
   graph validation, carry lifecycle/frame staging, observation capture and
   callback-view preparation. Profile fixed real-input controls, not an optimizer.
   Timings may nest; never sum overlapping spans as exclusive attribution.
2. Optimize the measured hot path, using focused helper modules. Preserve exact
   admission errors/order, per-source dependencies, actor knowledge, microsteps,
   dispatched history, atomic failed-batch rollback, checkpoints and reset.
3. Differential-test against the original full scan/clone/graph algorithm,
   including generated batches, malformed/cyclic/out-of-order inputs, source
   insertion between retained events, capacity and same-time boundaries.
4. Build a non-profiling native candidate; compare all native/score fields across
   score/compact/audit and cold restoration. Reuse baseline candidate002, not an
   optimizer rerun. Repeat one warm-up and five 30-day score measurements per
   artifact; retain prior negative results. A 90-day profile is diagnostic only.
5. Repeat the same three registered 730-day carry controls under the original
   guard; only then assess long-study admission. No blind long queue launch.

## Artifact Roles And Resource Inventory

Candidate003 is **PROFILING_ONLY**, built with the explicit `runtime-profiling`
Cargo feature. Candidate004 is the default-feature, non-profiling final local
candidate. Both remain native0.4.4 / core1.2.1; no public API/ABI/version change.
Each build has its own exact source/build/wheel/member binding. A profile build
must not be mislabeled as a non-instrumented release candidate.

Current available bytes: 14,660,960,256; free inodes: 6,215,680. Keep one serial
build/test owner and one numeric/compiler job, RSS <=2 GiB, scratch <=4 GiB,
retained <=64 MiB, incremental forecast <=4 GiB plus >=5 GiB free reserve.
The existing offline environment/cache is retained; no downloads or installs.

Extend only the registered ignored scratch children with `native-import-v3` and
`native-import-v4`; `cargo` is shared serial build scratch. Exact wheels under
`native-wheel-v3/v4`, profile logs, original failures and scientific/data inputs
are protected. Host PID/cwd/fd/maps checks precede removal; verify preservation
and exact-wheel restoration before terminal cleanup. This round's cleanup does
not certify the parent phase or public distribution.
