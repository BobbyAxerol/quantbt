# Q121-16.4 Observation V2 Cleanup

Status: PASS, local operational scope only. See the
[qualification report](../upgrades/q121-16-4/OBSERVATION_BUDGET_V2_REPORT.md).

The terminal host check inspects 160 PIDs and 6,584 protected files, with zero
busy owners or hash mismatches. Both delegates are closed; all build/test/proof
owners are terminal before deletion. Only the three registered ignored roots
are removed: `observation-v2-cargo`, `observation-v2-import` and
`observation-v2-pytest`, under `.maturin/q121-16-4/attempt-001/scratch/`.

Immediate available bytes increase from 13,958,258,688 to 14,146,039,808:
**187,781,120 bytes / 179.083 MiB observed recovery**. Available inodes after
cleanup are 6,212,607. Retained Q121-16.4 evidence is 25,190,400 bytes /
24.023 MiB, below 64 MiB. These are actual filesystem observations, not summed
apparent hard-linked sizes or a claim that all remaining free space was reclaimed.

All source, prior data/artifacts and passing/failed evidence remain. The new
native wheel and original V5 wheel hashes are unchanged. No primary environment,
shared dependency cache, service or notebook is removed/stopped. Exact wheel
extraction needs a fresh, hash-verified restoration before another native run;
the cleaned staging is not silently replaced by an installed wheel.

Receipts: `.maturin/q121-16-4/attempt-001/cleanup-observation-v2.json` and
`cleanup-observation-v2-protected.json`. Final metadata-only documentation
validation passes and its empty fixture directory is removed in a second host
check: 163 PIDs / 6,591 protected files, zero mismatch/busy, 4,096 bytes observed
recovery. `cleanup-observation-v2-handoff.json` records that final removal;
`observation-v2-final.json` confirms all three registered roots are absent.
Final retained evidence is 26,243,072 bytes / 25.027 MiB, including additional
custody manifests. No further build, financial session or long campaign occurs.

The restoration-helper followup then proves exact re-extraction without
overwriting the sealed candidate. Its terminal successor
`cleanup-observation-v2-restoration.json` checks 157 host PIDs / 6,608 protected
files, zero mismatch/busy, removes only the restored import and test fixtures,
and observes 6,152,192 additional bytes recovery. Final evidence is 27,553,792
bytes / 26.277 MiB. `observation-v2-final-v2.json` supersedes the earlier final
view and confirms all registered roots absent; the earlier receipts remain.

Operational PASS does not admit long campaigns, certify all Q121-16.4 families,
activate Q121-16.5, run CI, or grant publication. Historical source/pilot receipts
are not overwritten or relabeled.
