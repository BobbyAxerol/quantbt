# Observation Budget V2 Local Admission

Status: OWNER_APPROVED / IMPLEMENTATION_PENDING. This grant is separate from
the frozen 18-session pilot and does not admit long campaigns.

The owner approves a separate opt-in input plan with at most 200,000 snapshots
and 2,000,000 conceptual cells. V1 remains 100,000 / 1,000,000; legacy defaults,
canonical request identity, observation output schema 1, accounting and clocks
remain unchanged. The cell definition remains balance rows + position rows +
account count + FX slots + instrument-mark slots per snapshot, not bytes.

The existing collector receives an explicit per-owner budget. Unsupported
wheels reject V2 before financial mutation. No truncation, account splitting,
zero-filling, output dropping or new financial engine is permitted.

## Commands And Exit Gates

Run serially through `tools/q121_runtime/observation164_qualify.py`:

1. Python contracts: V1 literal serialization/lowering, V2 ranges/clocks,
   immutable copy/pickle, unsupported-wheel preflight without execution.
2. Offline Rust observation and affected account/carry suites: cap boundaries,
   more than 100,000 retained rows, exact cell limit, precommit rejection,
   postcommit incomplete-output/poisoning, checkpoint/fork/new-owner isolation.
3. Offline release native build from pinned Rust source into the separate
   `native-wheel-observation-v2` directory; stage only exact wheel members.
4. Focused public Python/native tests: V1/V2 score/compact/audit parity, exact
   clocks/flows/fees/funding, immutable outputs, feedback owner and clean reset.
   The new artifact must expose budget schema 2 and observation output schema 1.
5. Source/doc/architecture checks, terminal custody and host-verified cleanup.

Every command gets a fresh immutable receipt/log and source pins. An actual
failure is retained; there is no automatic retry. Corrective commands require
an explicit changed-source rationale, not a hidden retry loop. No optimizer,
long campaign, extra HTTP, CI, push, release or site-packages replacement.

## Resource And Cleanup Inventory

One numeric/build/test thread; owned RSS <=2 GiB, scratch <=4 GiB, total retained
Q121-16.4 <=64 MiB. Require >=5 GiB free plus 1 GiB incremental forecast and
10,000 free inodes before each command. Each command <=900 seconds; sum of
correctness/build command wall times <=1,800 seconds, including failures.

Initial available disk 14,171,049,984 bytes / 6,212,711 inodes and available RAM
7,513,448,448 bytes. Recheck admission at launch; these are not future guarantees.
Preserve every prior artifact, raw input, receipt/failure and environment.
Registered reproducible cleanup roots only:

- `.maturin/q121-16-4/attempt-001/scratch/observation-v2-cargo`
- `.maturin/q121-16-4/attempt-001/scratch/observation-v2-import`
- `.maturin/q121-16-4/attempt-001/scratch/observation-v2-pytest`

Native wheel, source pins, command logs/JUnit and qualification receipt remain.
Host PID/FD/maps/cwd checks precede exact inactive scratch removal; preserved
hashes and actual free-byte delta follow it. Operational PASS does not close
the traded-loan or family/long-campaign gate.
