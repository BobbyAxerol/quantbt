# Q121 Runtime Controller Cleanup

13November2026; owner-approved exact inventory, after both consumers PASS.
Machine receipt:
`.maturin/q121-16-8/attempt-001/runtime-actual-05/cleanup.json`.

Host176PIDs checked, zero busy cwd/fd/maps owners. Current935source pins,
five exact artifact references and immutable predecessor receipts/packets
reconcile;433current retained files have unchanged hashes after cleanup.
No other process, environment, private data, cache tree or source was removed.

Removed only registered ignored inactive roots:

- `.maturin/q121-16-8/attempt-001/scratch/runtime-actual-03`
- `.maturin/q121-16-8/attempt-001/scratch/runtime-actual-04`
- `.maturin/q121-16-8/attempt-001/scratch/runtime-actual-05`
- `/tmp/quantbt-q121-runtime-actual-03/wheel`
- `/tmp/quantbt-q121-runtime-actual-03/sdist`

53620736allocated bytes removed; observed filesystem free increase53624832B,
not a hardlink-directory size claim. Scratch remaining0; cleanup0.738004791s.
Before cleanup disk10844028928B/free inodes6193012/RAMavailable5863571456B;
combined successor retained16850944B and measured scratch53624832B, within
the unchanged64MiB/512MiB caps. Every full output, image, artifact, original
source, entry, failure and successful receipt remains retained. The targets
were certified before deletion and are not claimed currently installed.

See [scope and result](../upgrades/q121-16/RUNTIME_CONTROLLER_REPORT.md).
Cleanup does not change old FAILs or authorize finance, CI, publication or
whole-guide acceptance.
