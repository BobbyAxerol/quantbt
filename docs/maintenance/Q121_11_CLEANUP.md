# Q121-11 Cleanup Receipt

Status: PASS. Executed2026-11-06T17:04:44.481651Z after all build/test owners
terminated and all three author-only delegates were closed.

Exact immutable receipt:
`.maturin/q121-11/attempt-001/cleanup.json`; protected manifest:
`.maturin/q121-11/attempt-001/cleanup-protected-pins.json`.

- Host PID1 verified as systemd;157host processes checked through cmdline,
  file descriptors, cwd and memory maps. Busy scratch owners:0.
-1,267protected source/artifact/log/test-library/guide files verified unchanged;
  mismatches:0. The stable runtime lock inode was preserved.
- Nine exact registered ignored roots reviewed. Eight existing roots removed:
  `scratch/cargo`, `scratch/pytest`, `scratch/numba`, and
  `scratch/native-import`, `-v2`, `-v3`, `-v4`, `-v5`, all under
  `.maturin/q121-11/attempt-001/`. The registered Hypothesis root did not exist.
- Available bytes15,408,586,752 ->15,662,723,072; observed recovery254,136,320bytes
  (about242.36MiB). Free inodes after cleanup:6,221,742.
- Preserve every passing/failed receipt, JUnit/source pins, eleven final actual
  public traces, cost samples, all five exact wheels and historical inputs.
  The retained phase evidence/artifacts occupy about17MiB, not the scratch cap.
- No primary environment, offline dependency library, alpha/market data, Git
  history or unrelated service was removed or stopped. No network or new venv.

The removed import roots are disposable wheel extractions. Rerunning native tests
requires exact-artifact re-extraction and a new command receipt, not a claim that
the cleaned environment is still installed. Final report/index generation is
stdlib-only and does not rebuild or recreate test scratch.

This is an operational custody gate, not observed venue, installed artifact,
economic model calibration or release certification. See the
[phase report](../upgrades/q121-11/phase-report.md).
