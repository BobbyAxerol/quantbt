# Q121-07 Cleanup

Executed 2026-11-06 after terminal qualification owners; host PID1 was `systemd`.
All four author/review delegates were closed. The host scan checked148 PIDs and
found no scratch owner via command line, memory maps, cwd or open descriptors.

Removed only the registered ignored inactive phase07 scratch: Cargo target,
pytest, Numba/Hypothesis caches and native-import candidates1-3. Candidate4 did
not exist. No whole-cache, environment, source, Git, evidence-lane or service
removal occurred.

- Protected hashes:893 checked,0 mismatches.
- Available disk before:15,230,201,856bytes.
- Available disk after:16,032,440,320bytes.
- Observed recovery:802,238,464bytes; not an apparent-directory-size claim.
- Free inodes after:6,224,567.
- Retained evidence:6,642,477bytes at report reconciliation, below64MiB.

All logs, failed/passing receipts, source pins and exact three native wheels
remain. Primary tooling, retained test libraries/offline dependencies, prior
scientific/private inputs and the owner's unrelated worktree hunk remain.
Deleted consumer import roots are not installed environments and cannot be run
until freshly extracted again. The shared runtime-owner lock inode remains;
stale metadata is not ownership and the file must not be replaced/unlinked.

Machine evidence: [cleanup receipt](../upgrades/q121-07/evidence/cleanup.json).
Qualification: [phase07 report](../upgrades/q121-07/phase-report.md).
