# Q121-16.5 Regression Guard Cleanup

12 November 2026, Asia/Saigon. **Operational PASS.**
[Report](../upgrades/q121-16-5/FX_REGRESSION_GUARD_REPORT.md) and
[machine facts](../upgrades/q121-16-5/fx_regression_guard_result.json).

Host PID1/systemd view, the shared runtime-owner lock and PID/cwd/FD/maps
checks precede deletion:145hostPIDs,0busy.1418protected source/evidence/artifact
files and all historical stat identities matched before/after;0mismatch.
The disjoint pure-test worker was closed before cleanup.

Only these registered ignored inactive reproducible roots were removed:

- `.maturin/q121-16-5/attempt-001/scratch/fx-guard-import`
- `.maturin/q121-16-5/attempt-001/scratch/fx-guard-pytest`

Observed disk free12288561152to12300197888B, increase11636736B (about11.10MiB).
Scratch0; phase nonraw45572096B/current lane970752B at cleanup, below96MiB/
16MiB. Final metadata added later is counted separately. No hardlink/logical
directory-size estimate is substituted for actual free-space change.

Preserve42actualFXcontrols/N13coldPASS,2709reused/107new regressionPASS, all old
FAILs and missing owner output, source/Git, exact wheel, logs/JUnit/packets,
private data/alphas, active environments and offline cache. No service was
stopped. Cleaned staging is not reusable without fresh installation/handshake.

Operational charge591.441535s includes573.534881s carried, registration,
commands and0.932050s cleanup. Cold/static/metadata charges are additional in
the final facts. Narrow guard/regression/architecturePASS does not promote six
source cases/full-output bounds or Q121-16.5/16.6/release scope.
