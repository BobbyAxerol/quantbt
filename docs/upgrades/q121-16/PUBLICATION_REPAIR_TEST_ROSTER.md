# Diagnostic Publication Repair Test Roster

Frozen before execution, 24 November 2026. Run the new publication file and
existing diagnostic-audit storage tests, excluding the Optuna trial-store test.
All rows are synthetic; no optimizer, financial request or native execution.
Actual process controls are exactly three POSIX fork/SIGKILL barriers:
`completion_renamed`, `completion_durable`, `pending_unlinked`.
They establish process-death behavior, not simulated power-loss fidelity.

Review includes the preserved prepatch late-directory-fsync counterexample.
New tests cover pending durability, file/directory/parent/chunk failures,
post-commit cleanup errors, cancelled/incomplete state, record corruption,
version/legacy behavior and ordered I/O. Existing unaffected storage/backpressure
tests are included, not relabeled as financial evidence. Collect actual named
cases and retain JUnit, source pins and any first failure before successors.

Use the correctness-repair-01 controller: source <=600 seconds including all
prior work, <=60 seconds per command, RSS512MiB, no native/optimizer execution.
