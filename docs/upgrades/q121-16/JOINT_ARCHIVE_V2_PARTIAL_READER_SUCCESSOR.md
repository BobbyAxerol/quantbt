# Archive V2 - Preserve Existing Partial-Custody Reader

The second pure command stopped at 52 PASS / 1 FAIL. The dialect refactor made
the private reader require `manifest["schema"]`, whereas the existing V1 failure
custody test intentionally supplies only completed segment references and array
count. The test correctly caught a compatibility regression introduced by this
change, not an invalid financial fixture.

Restore the private reader's explicit V1 default schema parameter. The complete
public reader still validates the exact expected schema before constructing it,
and passes that validated dialect explicitly; neither public reader gains an
auto-upgrade/fallback. No money, expected values, native code or caps change.

Preserve both FAILs, all 52 historical PASS and additive command costs. Snapshot
the changed archive/controller source, clean the closed source-02 scratch with
host checks, seal source-03 and recertify the whole affected archive roster;
the earlier 52 are not added as fresh current qualification. The new helper
constructor needs both legacy partial-custody and explicit V2 tests.

Keep 22:21 UTC and the same combined 600 seconds, 180 seconds/command, RSS
512 MiB, scratch 64 MiB and retained 16 MiB. Native/account/build remain zero.
