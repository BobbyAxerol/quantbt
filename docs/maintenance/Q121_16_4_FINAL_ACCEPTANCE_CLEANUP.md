# Q121-16.4 Final Acceptance Cleanup

11 November 2026, UTC. PASS_HOST_REGISTERED_SCRATCH_CLEANUP.

Canonical receipt:
`.maturin/q121-16-4/attempt-001/final-acceptance-01/cleanup.json`.
It binds1307 source files,3363 older evidence files and63 original intents;
new122 attempted requests are separately retained. All source/artifact/history
and current-lane pins checked before/after removal; zero mismatches.

- Host view verified;162PIDs scanned through cmdline/cwd/fd/maps, zero busy.
- Only `.maturin/q121-16-4/attempt-001/scratch/final-acceptance-01` removed.
- Reviewed one internal pytest-current symlink; no external link followed.
- Scratch allocation5828608bytes to zero; observed free-space gain5697536bytes.
- Available disk after removal12917723136bytes; no environment/service changed.
- Package retained11509760bytes before receipt allocation; phase133398528bytes.
  Final metadata is checked again below the approved11MiB/128MiB limits.
- New charged589.180414743s; prior290.550928009s; cumulative879.731342752s.

Identical immutable history manifests were hard-linked after full byte/hash
checks; all original paths remain. No raw scientific evidence, failure, wheel,
source, Git data, active environment, user data or service was deleted.
Staging no longer exists and cannot silently authorize a rerun.

[Acceptance report](../upgrades/q121-16-4/FINAL_ACCEPTANCE_REPORT.md) and
[machine result](../upgrades/q121-16-4/final_acceptance_result.json) separate
operational cleanup from accounting/causal coverage and owner-accepted limits.
