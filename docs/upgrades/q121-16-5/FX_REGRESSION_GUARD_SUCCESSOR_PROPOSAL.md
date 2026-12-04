# FX Regression Guard Successor Proposal

12 November 2026, Asia/Saigon. **PROPOSED_NOT_AUTHORIZED_NOT_EXECUTED.**
[Current report](FX_N13_SUCCESSOR_REPORT.md),
[machine facts](fx_n13_successor_result.json) and
[preceding registration](FX_N13_SUCCESSOR_REGISTRATION.md).

## Recommended Narrow Repair

1. Fix only the qualification consumer's retained-read guard. Resolve relative
   `os.open` through its actual `dir_fd`; permit directory-only traversal of
   ancestors needed to reach the registered lane/staging/pytest roots, while
   still rejecting unregistered files, sibling payloads, symlinks and network.
   Reuse the reviewed scoped-open/ancestor policy already present in
   `tools/q121_runtime/fxoutput165_source.py`, with explicit current roots rather
   than that historical module's fixed lane globals. Do not allow all directories
   or disable payload protection. Use context-safe descriptor attribution.
2. Add pure positive/negative controls: safe descriptor-relative scratch writes/
   reads, directory traversal, denied ancestor payload and sibling file reads,
   relative-FD denial, symlink/no-follow and preserved network denial. No
   financial, packet codec, production or Rust code/expected values change.
3. Authenticate the published2816-node roster and2709complete PASS reports,
   unchanged test/source/request/result identities and exact wheel. Reuse those
   passes and42actual FX controls/N13coldPASS; retain all failures unchanged.
4. Freeze fresh source/argv/paths and the exact107remaining nodeids (one guard
   failure+106NOT_RUN). After pure gates, fresh-stage/handshake the same wheel,
   execute only those107existing cold tests, then architecture/cold cleanup.
   No rerun of the2709passed cases or previously certified account controls.

## Budget And Boundaries

Carry the final charged seconds from current facts in the same1800sledger;
900s/command, one worker/thread, RSS2GiB, scratch512MiB, newlane16MiB,
whole-phase nonraw96MiB, diskreserve5GiB plus forecast/RAMavailable512MiB.
New bounded-control account budget0; the existing ledger stays45/64. Earlier
broad native-regression account invocations remain NOT_INSTRUMENTED, not zero.
New failure retains evidence and stops; no automatic repair or retry.

Keep all source/Git, packets/FAILs/logs/JUnit, exact wheel, private data/alphas,
active environments and offline cache; remove only registered inactive scratch
after host PID/cwd/FD/maps and hash custody checks. Cleaned staging is not reused.

No Rust test/build, financial-policy or metric change, optimizer, market pilot,
retained market/normalized/derived-checkpoint payload decode, HTTP, CI/push/
release or16.6. Six source cases/output bounds stayHELD/UNKNOWN; this proposal
does not authorize a whole-phase PASS.
