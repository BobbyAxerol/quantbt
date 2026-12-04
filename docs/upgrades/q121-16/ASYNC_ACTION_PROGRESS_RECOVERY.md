# Publication Progress: Cold Recovery

22 November 2026 UTC. The final host audit stopped before inherited hashing or
cleanup because publication fixtures monkeypatch `driver.L`; the pytest progress
plugin looked that variable up during setup/call and wrote some genuine progress
records into each fixture's scratch tree. All 20 tests and JUnit passed. No
account, native runtime or cleanup ran in the failed exit attempt.

Preserve the failure and complete scratch preimages. Recover only exact original
node/phase progress records already present under the admitted scratch, matching
the sealed collection, JUnit and original progress content. Preserve path/hash
lineage and original archive bytes. Never synthesize a missing PASS from JUnit;
missing or conflicting original progress remains a failure.

Freeze the progress root in the plugin for future invocations and add a source
guard test. Do not retroactively relabel the incomplete telemetry generation:
retain its complete scratch archive and inventory original progress. Reuse all
265 unchanged production/report tests; requalify the affected custody helper
tests on a successor registration with fresh complete progress. Record every
old/new command and failed custody cost,
same 600-source-command/04:42 deadline and resource caps, no finance/build/retry.
Only after gates PASS may a fresh host custody attempt remove exact inactive
scratch. Original logs and FAIL remain retained, never relabeled PASS.
