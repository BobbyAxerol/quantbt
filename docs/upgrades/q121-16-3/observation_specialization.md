# Q121-16.3 FX/Mark Specialization Registration

Owner approval2026-11-08UTC authorizes only the FX/mark observation path in
`CarrySession.process`. Candidate002 remains local native0.4.4 with the same
API/ABI. Other economic operations retain their existing transaction path.

## Correctness Before Timing

- Do not clone lifecycle/funding state for a read-only observation. Stage the
  valuation frame and perform all existing checks before commit. Account,
  postings, fees, clocks, package checks and retention must remain identical.
- Compare the original cloned path with the specialization in Rust, including
  shares, invalid observations, precommit rollback and postcommit behavior.
- Build offline after source freeze. Candidate002 must bind the passing build,
  current Rust source pins, exact wheel and extension. Candidate001 remains a
  historical artifact; it cannot pass the current-source candidate check after
  Rust changes. Never replace site-packages or rewrite either old receipt.
- Compare native outputs and physical/daily observations across score, compact
  and audit using separate subprocesses and verified artifact hashes. A paired
  fixed30D real-input control measures bounded end-to-end cost, not full-study
  acceleration. Re-run the original730D carry controls only after parity.
  For timing, predeclare one warm-up and five score repeats per artifact in
  separate serial processes; compare every fresh-account output, report p50/p95
  and process high-water RSS. Compact/audit each have one differential run.

## Resource Admission And Custody

Before build, available14,665,957,376bytes and6,214,330inodes; owned scratch
about15MiB. Incremental forecast remains at most4GiB, plus5GiB reserve. Reuse
offline Cargo registry; one serial owner, one compiler/numeric thread, RSS2GiB,
scratch4GiB, retained64MiB. No new environment or network dependency install.

Retain `native-wheel-v2`, build/test receipts, source pins and comparison outputs.
The amended cleanup inventory adds only `scratch/native-import-v2`; the existing
`scratch/cargo` is the new build target. Delete these reproducible children only
after host ownership checks and custody verification. Exact wheels, failed pilot
receipts, raw/normalized inputs and scientific results are not scratch.

The original730D pilot remains RESOURCE_GUARD/FAIL_RETAINED at300seconds.
This approval does not change study windows, attempts, methods, data or the
long-study admission requirement. No CI, push, publication or later subphase.
