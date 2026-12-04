# Q121-16.3 Terminal Cleanup

Status: HOST_CLEANUP_PASS / ORIGINAL_EVIDENCE_RETAINED.
See [phase disposition](../upgrades/q121-16-3/phase_report.md) for financial and
software gates; cleanup is not an economic, remote or release certificate.

Both Carry studies, qualifier processes and controller are terminal. Host
`ps` finds none of their registered PIDs. All delegated reviews are closed.
The registered inventory/budgets remain one financial/numeric worker, RSS2GiB,
scratch4GiB, retained128MiB and disk reserve5GiB. Only ignored, reproducible,
inactive native-import-v5, pytest and Numbaroots are removed; no other cache,
market/archive, artifact, environment or service is deleted.

| Receipt, under `.maturin/q121-16-3/attempt-001/` | Host PIDs / protected files | Mismatch / busy | Observed free-byte delta |
|---|---:|---:|---:|
|`cleanup-public-studies-03.json`|149 /5,850|0 /0|+5,050,368|
|`cleanup-phase-final-01.json`|148 /5,867|0 /0|-770,048|

The first follows the completed queue and removes native-import-v5/pytest/Numba.
The second follows cold readback/static gates and removes newly recreated
pytest/Numba only. Both use systemd host PID/FD/maps visibility and protected
before/after hashes. The second's negative net filesystem delta is reported
as measured, not claimed as recovered bytes or blamed on a financial artifact;
its protected manifest/receipts and unrelated host writes affect free space.

After final cleanup, available bytes14,319,431,680, free inodes6,214,259;
retained lane113,242,112bytes remains below134,217,728. No environment/service
is removed. Failed readback01and all earlier financial/test failures stay.
Exact native wheel/build pins, raw/checksummed public pack and all original
account/trial/model evidence remain protected. Deleted native staging is not
still installed: restore and reverify exact bytes before later native work.

Final cleanup SHA256:
`a67f904d17a271255f13266c6f8e6dc132e5b1c6fd2226b509fbab3b9691fbe9`.
No build, optimizer, financial replay, network, CI or publication is added by
this operational closeout. Broader16.4..16.6work remains separately admitted.
