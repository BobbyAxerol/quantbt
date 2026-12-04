# Q121-16.5 N13 Cold Successor Cleanup

12 November 2026, Asia/Saigon. **Operational PASS only.**
[Execution report](../upgrades/q121-16-5/FX_N13_SUCCESSOR_REPORT.md) and
[machine facts](../upgrades/q121-16-5/fx_n13_successor_result.json).

Host PID1/systemd visibility, the shared runtime-owner lock and PID/cwd/FD/maps
ownership checks precede removal:145hostPIDs,0busy.1416protected source,
evidence and artifact files plus historical stat identities matched before/
after;0mismatch. The disjoint pure-test worker was closed before cleanup.

Only registered ignored inactive reproducible roots were removed:

- `.maturin/q121-16-5/attempt-001/scratch/fx-n13-import`
- `.maturin/q121-16-5/attempt-001/scratch/fx-n13-pytest`

Observed disk free12295856128to12305846272B: increase9990144B (about9.53MiB).
Scratch0, phase nonraw44589056B and current lane3751936B at cleanup; the caps
remain96MiB/16MiB. Later final metadata is counted separately. No inferred
directory-size saving is substituted for the actual free-space delta.

Preserve source/Git, exact wheel,42actual FX PASS witnesses, five original N13
packets, new coldPASS and native/regressionFAIL receipts, JUnit/logs, private
alphas/data, active environments and offline cache. Historical missing owner
output stays missing; old failed pytest receipts are not rewritten. No service
was stopped. Future native use requires fresh staging and handshake.

Operational cumulative charge542.319002s includes485.817691s carried forward,
new registration/execution and0.992262s cleanup. Final cold/static/metadata
costs are additional in the machine facts, never reset. N13coldPASS and2709
regressionPASS do not promote the failed guard case,106unrun cases, unrun
architecture or Q121-16.5 into PASS.
