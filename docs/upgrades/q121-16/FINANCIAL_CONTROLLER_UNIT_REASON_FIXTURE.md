# Controller Unit Reason Fixture Correction

The new-unit successor retained37PASS/one fixture FAIL. Its native-missing
fixture replaces the native record without adding a collector-level lineage
reason, but expected `bridge_capture_incomplete:1` anyway. The reducer correctly
retained the actual `work_capture_incomplete:cold/account/1` and new unit guard.

Correct only the assertion: require the real work-unit incomplete marker and
preservation of every supplied base reason. Do not invent a bridge observation,
relax a reducer guard or change production. Reuse37 unchanged PASS nodes; run
the corrected/unexecuted nodes, architecture and cold saved-data gates only on
PASS. Original FAILs/source caps/costs/11:02:59UTC deadline remain. Independent
review follow-up may finish by10:39UTC within its original32MiB/60s totals;
the previous P2 receipt remains unchanged. No native/account/build now.
