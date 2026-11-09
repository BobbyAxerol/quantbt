# Stage 2 Pure Inventory

Scope: [approved contracts](STAGE2_PURE_PROPOSAL.md); zero native operations,
restorations, builds, network requests, optimizer work or phase transitions.

Before execution: source tree and original/successor financial evidence stay
protected; reuse existing Python tooling and immutable source archives. No new
environment, production/native module or dataset mirror is needed.

- Retained output: `.maturin/q121-16-4/attempt-001/stage2-pure`.
- Only reproducible scratch: `.maturin/q121-16-4/attempt-001/scratch/stage2-pure-pytest`.
- Native staging must remain absent, including `scratch/observation-v2-import`.
- Entry free bytes: 13,942,497,280; free inodes: 6,211,099. Recheck live admission
  and every command: reserve 5 GiB plus 512 MiB, available RAM at least 512 MiB.
- One test/qualification worker and one numeric thread. RSS ceiling 2 GiB,
  scratch ceiling 64 MiB, whole-phase retained ceiling 128 MiB. Forecast new
  retained outputs at most 16 MiB, not an allowance to drop requested evidence.
- Aggregate 600 seconds counts every command/failure, readback and cleanup.
  Test roster must be frozen before execution. Unchanged Stage 1 proofs are
  source-bound reuse, not repeated tests counted as new coverage.

Retain complete canonical requests, decisions/source rows and descriptors,
packet hand fixtures, all command/source/test/boundary/log/JUnit receipts and
every failure. Lossless dedup/compression may reduce physical duplication, not
omit principal/interest, account rows, invalid masks or requested histories.

At exit, after delegates and command owners are terminal, review host PID/FD/
maps/cwd references and protected hashes. Delete only the exact ignored inactive
scratch root above. Recheck source/data/artifact/evidence hashes, bytes and
inodes, record observed free-space delta and cleanup cost. Preserve the primary
environment, offline dependencies, all market data and old exact artifacts.
