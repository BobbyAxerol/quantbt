# Q121-16.5 FX Owner Successor Cleanup

12 November 2026, Asia/Saigon. **Operational PASS only.**
[Execution report](../upgrades/q121-16-5/FX_OWNER_SUCCESSOR_REPORT.md) and
[machine facts](../upgrades/q121-16-5/fx_owner_successor_result.json).

Host PID1/systemd view and shared owner lock were checked before deletion.
147hostPIDs were inspected for cwd/FD/maps ownership:0busy. Hashes of1460
protected source/evidence/artifact files and all historical stat identities
matched before/after;0mismatch. The read-only reviewer was closed.

Only these registered ignored inactive reproducible roots were removed:

- `.maturin/q121-16-5/attempt-001/scratch/fx-owner-import`
- `.maturin/q121-16-5/attempt-001/scratch/fx-owner-pytest`

Observed disk free:12318666752to12325482496B, increase6815744B. Scratch0;
phase nonraw40824832B and owner lane2899968B at cleanup, below96MiB/16MiB.
Retained facts/docs added afterwards are accounted in final metadata. No
directory-size estimate is substituted for this observed free-space change.

Preserve both historical FAILs, currentN13FAIL and all intents/outputs/partials,
logs/JUnit, sealed sources, exact wheel, private data/alphas, active environments
and offline cache. Old attempt24still has no terminal output and was not
rewritten. No services were stopped. Cleaned staging cannot be reused without
fresh exact-wheel installation/handshake.

Operational cumulative charge454.838547s includes the preceding438.255989s,
new registration/commands and0.866772s cleanup. Cold/static/metadata costs are
added in the final facts, not reset. Owner+18packagePASS do not convert N13,
unrun regression/architecture, held source cases or Q121-16.5 into PASS.
