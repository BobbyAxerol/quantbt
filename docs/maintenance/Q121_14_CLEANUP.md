# Q121-14 Cleanup Receipt

Status: **PASS / HOST_VERIFIED / EXACT_REGISTERED_SCRATCH_ONLY**.
This is operational evidence, not a profitability, venue or public-release
certificate. See the [phase report](../upgrades/q121-14/phase-report.md) and
[terminal qualification](../upgrades/q121-14/local_qualification.json).

## Admission And Owners

The [pre-run registration](../upgrades/q121-14/test_execution_plan.json)
declares one numeric thread/runtime owner,2GiB owned RSS,4GiB scratch,
64MiB retained and at least5GiB free. No new environment or native build.
All command owners exited; all three static delegates are CLOSED.

The cleanup runs under `.maturin/q121-runtime-owner.lock`, with actual host
PID1`systemd`,151host PIDs reviewed and no busy owner. Command lines,cwd,FDs
and memory maps are checked before removal. Sandbox-only visibility is not
used to certify inactivity.

## Exact Inventory

Eight registered roots were checked. Three existed and were removed:

- `.maturin/q121-14/attempt-001/scratch/pytest`
- `.maturin/q121-14/attempt-001/scratch/numba`
- `.maturin/q121-14/attempt-001/scratch/native-import`

The registered cargo,hypothesis and native-import-v2/v3/v4 roots were absent.
No directory wildcard,whole-cache purge,environment removal or service stop.

## Actual Custody And Space

- 1,359 protected source/input/artifact/log/evidence files verified unchanged;
  no protected mismatch or busy owner.
- Available before:15,472,508,928bytes; after:15,486,545,920bytes.
- Observed recovery:14,036,992bytes,about13.39MiB. This is filesystem free-space
  change, not a directory-size claim or total host cleanup.
- Free inodes after:6,220,537; disk remains above the5GiB reserve.
- All passing/failed receipts,original JUnit/logs,source pins,exact wheels,
  primary environment,borrowed offline test libraries and private data remain.

The machine receipt is
`.maturin/q121-14/attempt-001/cleanup.json`; custody hashes are in
`cleanup-protected-pins.json` beside it. The terminal qualification copies the
cleanup result without rewriting that receipt. New summaries/public synthetic
exports are generated afterward without changing protected producer files.

The removed private native extraction and test caches require fresh extraction/
preparation before a later replay. The exact original wheel remains available.
Terminal readback also verifies eight Markdown files/anchors, canonical JSON/
Markdown/Parquet copy hashes, exact final source pins and all three retained
failure receipts. Combined lane/doc evidence is12,812,288unique allocated bytes
(12,532,416logical bytes),below64MiB. After summary writes,available space is
15,484,719,104bytes; scratch remains absent and no private alpha is tracked.
No Q121-15/16,CI,push,merge,tag,version activation or publication is authorized
by this cleanup.
