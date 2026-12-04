# Q121-16.4 Stage 3 Native Cleanup

Status: **PASS_EXACT_HOST_CLEANUP / SHARED_BEHAVIOR_CERTIFICATION_STOPPED**.
Scope: [approved calendar/shared native preparation and pilots](../upgrades/q121-16-4/STAGE3_NATIVE_ADMISSION.md).
Cleanup is not an accounting or whole-phase certificate.

## Latest Cleanup 03, Pure Dust Design

The [design-only investigation](../upgrades/q121-16-4/STAGE3_PENDING_DUST_DESIGN.md)
adds no native import, restoration, account, build or network. Final affected
pure roster:649PASS without warnings/errors/skips. Five financial intents and
the shared behavior failure remain unchanged.

`stage3-native/cleanup-03/receipt.json` verifies161hostPIDs and8,111protectedfiles,
zero busy/hash mismatches; manifest SHA-256
`85db8009c303ee0fc3322868a0617ff465a53504c27e9b5d705aaea7616bde76`.
Only registered inactive `scratch/stage3-native-pytest` removed; exact native
extraction stayed absent. Scratch27,852,800bytes ->0. Observed free bytes
13,528,793,088 ->13,570,076,672, **+41,283,584bytes**, with6,209,196freeinodes.
Host filesystem changes are not attributed solely to directory sizes.
Retained100,519,936bytes below128MiB; no source/data/artifact/evidence/environment
loss or service action. Cleanup6.154950seconds; aggregate180.185728/1200through
cleanup, incremental35.158171seconds below300; final docs/metadata additive.
This operational PASS does not implement or qualify the proposed native repair.

## Historical Cleanup 02, 10 November 2026

After [approved cold recovery](../upgrades/q121-16-4/STAGE3_COLD_RECOVERY.md),
591 current pure tests pass; the original calendar account is reconciled without
a rerun and three additional calendar cases complete. Shared/base accounting
passes but its registered two-policy behavior fails; three other cases do not
run. Both original and new failure receipts remain unchanged.

`stage3-native/cleanup-02/receipt.json` verifies 157 host PIDs, 8,084 protected
files, zero busy owners and zero hash mismatches. Protected manifest SHA-256:
`cef148abe8dadbff80134537491715893d1b7c512194e8ff038a0c5185c9796b`.
Only the same two registered inactive roots below are removed; scratch entry
19,730,432 bytes, terminal zero. Observed free bytes:
13,554,905,088 -> 13,581,373,440, **+26,468,352 bytes**. Free inodes: 6,209,253.
The host-filesystem delta is not attributed solely to directory sizes.
Retained at cleanup is 98,050,048 bytes, below 128 MiB. All source/data/artifacts,
failed/passing packets/receipts and environments remain; no service action.
Exact native staging needs verified restoration before reuse.

Cleanup costs 6.235477 seconds; aggregate through cleanup is 141.224017/1,200
seconds including old costs. Final docs/metadata are additive. This operational
PASS does not qualify the shared behavior failure or whole Q121-16.4. See the
[current bounded report](../upgrades/q121-16-4/STAGE3_COLD_RECOVERY_REPORT.md).

## Historical Cleanup 01

Evidence: `.maturin/q121-16-4/attempt-001/stage3-native/cleanup-01/receipt.json`.
The single financial worker was terminal. Host PID 1 was verified as `systemd`;
169 host PIDs were checked through cmdline/cwd/FD/maps. There were zero busy
owners and zero mismatches across 7,934 protected source/data/artifact/receipt
files. Protected manifest SHA-256:
`eea22bfa28b2ce9939dfb13f68f6f6535bcc8e8613ec20a6545753a68fd39fa4`.

Only these ignored, reproducible, registered roots were removed:

- `.maturin/q121-16-4/attempt-001/scratch/stage3-native-pytest`
- `.maturin/q121-16-4/attempt-001/scratch/observation-v2-import`

Scratch occupied 19,410,944 bytes at entry and is now zero. Observed filesystem
free space changed from 13,748,940,800 to 13,776,515,072 bytes:
**+27,574,272 bytes**. This is an observed host-filesystem delta, not a claim
that the directory sizes alone account for it. Free inodes: 6,209,741.

Retained whole-phase evidence at cleanup is 93,552,640 bytes, below 128 MiB.
The exact native wheel/candidate and all original/failed/current packets,
logs, manifests, session ledgers, source and market inputs remain. No environment
or service was removed/stopped; no broad cache/data deletion was performed.
Native staging now requires exact restoration before reuse.

Cleanup took 6.630368 seconds; aggregate charged work through cleanup is
61.002438 / 1,200 seconds. Later docs/metadata have separate additive receipts.
Documentation written after cleanup is checked by final metadata; protected
pins describe the cleanup instant rather than freezing future approved journals.

482 current-source pure tests and preflight passed. One calendar financial
packet was saved, but cold oracle access to immutable `mappingproxy` failed;
the original FAIL receipts remain unchanged. Seven cases were not run.
See the [checkpoint report and required narrow continuation](../upgrades/q121-16-4/STAGE3_NATIVE_REPORT.md).
No financial retry, build, HTTP, optimizer, CI/release or phase transition occurred.
