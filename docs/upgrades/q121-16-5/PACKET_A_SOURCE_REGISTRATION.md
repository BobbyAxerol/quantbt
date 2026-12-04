# Packet A Source Registration

**AUTHORIZED_SOURCE_ONLY / IN_PROGRESS.** Owner approved the contract and source
portion of [Packet A](../q121-16/REMAINING_ACCEPTANCE_COMPLETION_PACKAGE.md#packet-a---exact-parent-report-and-lifecycle-boundaries).
This is child work of Q121-16.5, not a new phase or renewed runtime grant.

## Scope And Authority

Implement identified, explicitly modeled business responses for selected place
and cancel commands, independent protective-stop expiry and immutable report /
post-dispatch observations using the existing order/account/scheduler owners.
Preserve default behavior, recorded-report mixing guard, risk/price checks,
canonical postings and bounded retry. Exact P04/P05/P06 literals remain frozen
in [the original manifest](parent_package_expected_traces.json).
The [frozen source contract](PACKET_A_RESPONSE_CONTRACT.md) spells out response
outcomes, clock limitations, selected-command preflight and frontier layouts.

Source entry: commit `8b077f9`; the unrelated owner edit in `upgrade/implement.md`
is excluded. Old artifact receipts remain historical, not certification of new
source. New capability must fail closed against an old native wheel.

## Budget And Execution

Start 2026-11-13 18:54:01 UTC; hard stop 19:54:01 UTC (02:54:01 Vietnam on
14 November). At most 600 command seconds / 60 minutes wall, one qualification
worker, RSS 512 MiB, new retained 32 MiB, scratch 64 MiB. Disk reserve is 5 GiB
plus 96 MiB incremental forecast. Entry check: approximately 11 GiB available,
6,195,226 inodes free, 5,688 MiB RAM available. Register actual command costs
and retained size at exit; no deletion or reclaimed-space claim at entry.

Pure constructor/schema/codec/negative/architecture tests are permitted. Write
Rust tests but **do not compile or run Rust**, stage a wheel, import native,
run accounts, pilot, benchmark, optimizer, network, CI, push or release.
Rust compilation and exact public/runtime tuples remain NOT_RUN and require
separate admission even when source tests pass.

## Cleanup Inventory

Only new ignored paths `.maturin/q121-16-5/attempt-001/packet-a-source-01/`
(retained receipts/source custody) and its `scratch/` child are eligible outputs.
Keep all logs, failures, source-before hashes, exact artifacts and private data.
Prefer no scratch; if tests generate scratch, remove only reviewed inactive
reproducible files after host PID/cwd/fd/maps and protected-hash checks. Record
the inventory, actual sizes and cleanup result before closeout. Never sweep
old `.maturin`, caches or environments.

## Exit

Report implemented interfaces, transition rules, pure tests actually executed,
authorized source deltas and explicit compile/native gaps. No G01--G03 exact
runtime PASS, economic-fidelity promotion or whole-phase closure by source tests.
